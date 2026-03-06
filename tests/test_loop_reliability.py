"""Tests for Phase 4 Agent Loop Reliability features."""

from picobot.agent.budget import TokenBudget, truncate_tool_result
from picobot.providers.base import LLMProvider, LLMResponse, ToolCallRequest
from picobot.session.manager import SessionManager, generate_session_id, trim_history

# ===========================================================================
# 1. Token Budget Management
# ===========================================================================


class TestTokenBudget:
    """Tests for TokenBudget class."""

    def test_estimate_tokens_simple(self):
        budget = TokenBudget(budget=128000)
        messages = [
            {"role": "system", "content": "You are helpful."},  # 16 chars -> 4 tokens
            {"role": "user", "content": "Hello world"},  # 11 chars -> 2 tokens
        ]
        estimated = budget.estimate_tokens(messages)
        # (16 + 11) / 4 = 6 (integer division)
        assert estimated == 6

    def test_estimate_tokens_multimodal(self):
        budget = TokenBudget()
        messages = [
            {"role": "user", "content": [
                {"type": "text", "text": "Describe this image"},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64,abc"}},
            ]},
        ]
        estimated = budget.estimate_tokens(messages)
        assert estimated == len("Describe this image") // 4

    def test_estimate_tokens_with_tool_calls(self):
        budget = TokenBudget()
        messages = [
            {
                "role": "assistant",
                "content": "Let me check",
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": "read_file",
                            "arguments": '{"path": "/tmp/test.txt"}',
                        },
                    }
                ],
            },
        ]
        estimated = budget.estimate_tokens(messages)
        text_chars = len("Let me check") + len("read_file") + len('{"path": "/tmp/test.txt"}')
        assert estimated == text_chars // 4

    def test_should_compress_under_threshold(self):
        budget = TokenBudget(budget=1000)
        # Small messages: well under 80% of 1000 = 800 tokens
        messages = [{"role": "user", "content": "Hi"}]
        assert budget.should_compress(messages) is False

    def test_should_compress_over_threshold(self):
        budget = TokenBudget(budget=100)
        # 400 chars -> 100 tokens, threshold is 80 tokens
        messages = [{"role": "user", "content": "x" * 400}]
        assert budget.should_compress(messages) is True

    def test_compress_history_small_noop(self):
        budget = TokenBudget(budget=128000)
        messages = [
            {"role": "system", "content": "system prompt"},
            {"role": "user", "content": "hello"},
            {"role": "assistant", "content": "hi"},
        ]
        compressed = budget.compress_history(messages)
        assert compressed == messages

    def test_compress_history_keeps_system_and_first_pairs(self):
        budget = TokenBudget(budget=200)
        messages = [
            {"role": "system", "content": "system"},
        ]
        # Add many conversation turns
        for i in range(20):
            messages.append({"role": "user", "content": f"user message {i}" + " padding" * 5})
            messages.append({"role": "assistant", "content": f"assistant reply {i}" + " padding" * 5})

        compressed = budget.compress_history(messages)

        # Should have system + some conversation messages
        assert compressed[0]["role"] == "system"
        assert len(compressed) < len(messages)
        # First pair should be preserved
        assert compressed[1]["content"].startswith("user message 0")
        assert compressed[2]["content"].startswith("assistant reply 0")

    def test_compress_history_preserves_recent(self):
        budget = TokenBudget(budget=500)
        messages = [{"role": "system", "content": "s"}]
        for i in range(10):
            messages.append({"role": "user", "content": f"u{i}"})
            messages.append({"role": "assistant", "content": f"a{i}"})

        compressed = budget.compress_history(messages)

        # Last message should always be preserved
        assert compressed[-1]["content"] == "a9"

    def test_compress_empty(self):
        budget = TokenBudget()
        assert budget.compress_history([]) == []


class TestTruncateToolResult:
    """Tests for truncate_tool_result."""

    def test_short_result_unchanged(self):
        assert truncate_tool_result("hello", max_chars=8000) == "hello"

    def test_long_result_truncated(self):
        long_text = "x" * 10000
        result = truncate_tool_result(long_text, max_chars=100)
        assert len(result) == 100 + len("\n[truncated]")
        assert result.endswith("\n[truncated]")

    def test_exact_boundary(self):
        text = "x" * 8000
        assert truncate_tool_result(text) == text

    def test_one_over_boundary(self):
        text = "x" * 8001
        result = truncate_tool_result(text)
        assert result.endswith("\n[truncated]")
        assert len(result) == 8000 + len("\n[truncated]")


# ===========================================================================
# 2. Error Recovery in loop.py
# ===========================================================================


class ErrorProvider(LLMProvider):
    """Provider that raises exceptions for testing error recovery."""

    def __init__(self, responses=None, errors=None):
        super().__init__()
        self._responses = list(responses or [])
        self._errors = list(errors or [])
        self._call_count = 0

    async def chat(self, messages, **kwargs):
        self._call_count += 1
        if self._errors:
            err = self._errors.pop(0)
            if err:
                raise err
        if self._responses:
            return self._responses.pop(0)
        return LLMResponse(content="default response", finish_reason="stop")

    def get_default_model(self):
        return "mock/model"


class StuckProvider(LLMProvider):
    """Provider that returns the same tool call repeatedly, then stops."""

    def __init__(self, repeat_count=3):
        super().__init__()
        self._call_count = 0
        self._repeat_count = repeat_count
        self._saw_stuck_msg = False

    async def chat(self, messages, **kwargs):
        self._call_count += 1
        # Check if a stuck message was injected
        for m in messages:
            if m.get("role") == "system" and "You appear stuck" in m.get("content", ""):
                self._saw_stuck_msg = True
        if self._call_count <= self._repeat_count and not self._saw_stuck_msg:
            return LLMResponse(
                content=None,
                tool_calls=[ToolCallRequest(
                    id=f"call_{self._call_count}",
                    name="read_file",
                    arguments={"path": "/tmp/same.txt"},
                )],
            )
        return LLMResponse(content="I'll try something different.", finish_reason="stop")

    def get_default_model(self):
        return "mock/model"


async def test_tool_execution_error_recovery(tmp_path):
    """Tool execution errors are caught and returned to the LLM."""
    from picobot.agent.loop import AgentLoop

    call_count = 0

    class ToolErrorProvider(LLMProvider):
        async def chat(self, messages, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return LLMResponse(
                    content=None,
                    tool_calls=[ToolCallRequest(
                        id="call_1",
                        name="kb",
                        arguments={"action": "topics"},
                    )],
                )
            # After tool result (even error), return final response
            return LLMResponse(content="Handled the error.", finish_reason="stop")

        def get_default_model(self):
            return "mock/model"

    provider = ToolErrorProvider()
    loop = AgentLoop(provider=provider, workspace=tmp_path)
    response = await loop.process_direct("test error recovery", "test:error")
    assert str(response) == "Handled the error."


async def test_stuck_detection(tmp_path):
    """Same tool+args called twice in a row triggers stuck detection message."""
    from picobot.agent.loop import AgentLoop

    provider = StuckProvider(repeat_count=3)
    loop = AgentLoop(provider=provider, workspace=tmp_path)

    response = await loop.process_direct("do something", "test:stuck")

    # The loop should have completed without crashing
    assert response is not None
    # Provider should have been called multiple times (at least tool call + stuck recovery)
    assert provider._call_count >= 2


async def test_llm_transient_error_retry(tmp_path):
    """Transient LLM errors trigger a single retry with backoff."""
    from picobot.agent.loop import AgentLoop

    provider = ErrorProvider(
        errors=[ConnectionError("connection reset"), None],
        responses=[LLMResponse(content="Recovered!", finish_reason="stop")],
    )
    loop = AgentLoop(provider=provider, workspace=tmp_path)
    response = await loop.process_direct("test retry", "test:retry")
    assert str(response) == "Recovered!"
    assert provider._call_count == 2  # initial + 1 retry


async def test_llm_non_transient_error_fails(tmp_path):
    """Non-transient LLM errors are not retried and break the loop."""
    from picobot.agent.loop import AgentLoop

    provider = ErrorProvider(
        errors=[
            ValueError("invalid model"),
            ValueError("invalid model"),
            ValueError("invalid model"),
        ],
    )
    loop = AgentLoop(provider=provider, workspace=tmp_path)
    response = await loop.process_direct("test fail", "test:fail")
    # Should get error message after max consecutive errors
    assert "error" in str(response).lower() or "invalid model" in str(response).lower()


async def test_max_consecutive_errors_breaks_loop(tmp_path):
    """3 consecutive LLM errors break the loop with an error message."""
    from picobot.agent.loop import AgentLoop

    # Each _call_llm retries once for transient errors, so we need 2 errors
    # per "consecutive error" from the loop's perspective (initial + retry).
    # 3 consecutive errors = 6 transient errors total.
    errors = [
        ConnectionError("timeout"), ConnectionError("timeout"),  # consecutive 1
        ConnectionError("timeout"), ConnectionError("timeout"),  # consecutive 2
        ConnectionError("timeout"), ConnectionError("timeout"),  # consecutive 3
    ]
    provider = ErrorProvider(errors=errors)
    loop = AgentLoop(provider=provider, workspace=tmp_path)
    response = await loop.process_direct("test max errors", "test:maxerr")
    assert "consecutive" in str(response).lower() or "error" in str(response).lower()


# ===========================================================================
# 3. Context Window Management
# ===========================================================================


class TestTrimHistory:
    """Tests for trim_history function."""

    def test_under_limit_unchanged(self):
        messages = [
            {"role": "system", "content": "system"},
            {"role": "user", "content": "hello"},
            {"role": "assistant", "content": "hi"},
        ]
        result = trim_history(messages, max_messages=50)
        assert result == messages

    def test_trims_middle(self):
        messages = [{"role": "system", "content": "system"}]
        for i in range(30):
            messages.append({"role": "user", "content": f"u{i}"})
            messages.append({"role": "assistant", "content": f"a{i}"})

        result = trim_history(messages, max_messages=10)
        assert len(result) == 10

        # System message preserved
        assert result[0]["role"] == "system"

        # First exchange preserved
        assert result[1]["content"] == "u0"
        assert result[2]["content"] == "a0"

        # Most recent messages preserved
        assert result[-1]["content"] == "a29"

    def test_keeps_system_plus_first_exchange(self):
        messages = [
            {"role": "system", "content": "s"},
            {"role": "user", "content": "first user"},
            {"role": "assistant", "content": "first assistant"},
            {"role": "user", "content": "second user"},
            {"role": "assistant", "content": "second assistant"},
        ]
        result = trim_history(messages, max_messages=4)
        assert len(result) == 4
        assert result[0]["role"] == "system"
        assert result[1]["content"] == "first user"
        assert result[2]["content"] == "first assistant"
        # Most recent should be included
        assert result[3]["content"] == "second assistant"

    def test_no_system_message(self):
        messages = [
            {"role": "user", "content": "u0"},
            {"role": "assistant", "content": "a0"},
            {"role": "user", "content": "u1"},
            {"role": "assistant", "content": "a1"},
            {"role": "user", "content": "u2"},
            {"role": "assistant", "content": "a2"},
        ]
        result = trim_history(messages, max_messages=4)
        assert len(result) == 4
        # First exchange preserved
        assert result[0]["content"] == "u0"
        assert result[1]["content"] == "a0"


class TestSessionManagerTrimming:
    """Tests for session save trimming."""

    def test_save_trims_messages(self, tmp_path):
        mgr = SessionManager(tmp_path, max_history_messages=4)
        mgr.sessions_dir = tmp_path / "sessions"
        mgr.sessions_dir.mkdir(parents=True, exist_ok=True)

        session = mgr.get_or_create("test:trim")
        for i in range(10):
            session.add_message("user", f"msg {i}")
            session.add_message("assistant", f"reply {i}")

        mgr.save(session)

        # Reload and check
        mgr._cache.clear()
        loaded = mgr.get_or_create("test:trim")
        assert len(loaded.messages) <= 4


# ===========================================================================
# 4. Episodic Sessions
# ===========================================================================


class TestGenerateSessionId:
    """Tests for generate_session_id."""

    def test_format(self):
        sid = generate_session_id()
        # Should have UUID prefix + timestamp
        parts = sid.split("-")
        assert len(parts) >= 2
        # First part is 8 hex chars
        assert len(parts[0]) == 8
        # Should contain date-like string
        assert any(p.isdigit() for p in parts)

    def test_uniqueness(self):
        ids = {generate_session_id() for _ in range(100)}
        assert len(ids) == 100


class TestEpisodicSessions:
    """Tests for episodic session features."""

    def test_multiple_sessions_per_channel(self, tmp_path):
        mgr = SessionManager(tmp_path)
        mgr.sessions_dir = tmp_path / "sessions"
        mgr.sessions_dir.mkdir(parents=True, exist_ok=True)

        # Create multiple sessions under cli channel
        s1 = mgr.get_or_create("cli:session-001")
        s1.add_message("user", "first session")
        mgr.save(s1)

        s2 = mgr.get_or_create("cli:session-002")
        s2.add_message("user", "second session")
        mgr.save(s2)

        sessions = mgr.list_sessions(channel="cli")
        assert len(sessions) == 2

    def test_get_latest_session(self, tmp_path):
        import time

        mgr = SessionManager(tmp_path)
        mgr.sessions_dir = tmp_path / "sessions"
        mgr.sessions_dir.mkdir(parents=True, exist_ok=True)

        s1 = mgr.get_or_create("cli:old-session")
        s1.add_message("user", "old")
        mgr.save(s1)

        time.sleep(0.01)  # ensure different timestamp

        s2 = mgr.get_or_create("cli:new-session")
        s2.add_message("user", "new")
        mgr.save(s2)

        latest = mgr.get_latest_session(channel="cli")
        assert latest == "cli:new-session"

    def test_get_latest_session_no_sessions(self, tmp_path):
        mgr = SessionManager(tmp_path)
        mgr.sessions_dir = tmp_path / "sessions"
        mgr.sessions_dir.mkdir(parents=True, exist_ok=True)

        assert mgr.get_latest_session(channel="cli") is None

    def test_session_metadata_tracks_counts(self, tmp_path):
        mgr = SessionManager(tmp_path)
        mgr.sessions_dir = tmp_path / "sessions"
        mgr.sessions_dir.mkdir(parents=True, exist_ok=True)

        session = mgr.get_or_create("cli:meta-test")
        assert session.metadata.get("start_time") is not None
        assert session.metadata.get("message_count") == 0

        session.add_message("user", "hello")
        assert session.metadata["message_count"] == 1

        session.add_message("assistant", "hi")
        assert session.metadata["message_count"] == 2

    def test_list_sessions_filters_by_channel(self, tmp_path):
        mgr = SessionManager(tmp_path)
        mgr.sessions_dir = tmp_path / "sessions"
        mgr.sessions_dir.mkdir(parents=True, exist_ok=True)

        s1 = mgr.get_or_create("cli:s1")
        s1.add_message("user", "cli msg")
        mgr.save(s1)

        s2 = mgr.get_or_create("api:s2")
        s2.add_message("user", "api msg")
        mgr.save(s2)

        cli_sessions = mgr.list_sessions(channel="cli")
        assert len(cli_sessions) == 1
        assert cli_sessions[0]["key"] == "cli:s1"

        all_sessions = mgr.list_sessions()
        assert len(all_sessions) == 2

    def test_resume_specific_session(self, tmp_path):
        mgr = SessionManager(tmp_path)
        mgr.sessions_dir = tmp_path / "sessions"
        mgr.sessions_dir.mkdir(parents=True, exist_ok=True)

        session = mgr.get_or_create("cli:resume-me")
        session.add_message("user", "remember this")
        session.add_message("assistant", "I will remember")
        mgr.save(session)

        # Clear cache and reload
        mgr._cache.clear()
        resumed = mgr.get_or_create("cli:resume-me")
        history = resumed.get_history()
        assert len(history) == 2
        assert history[0]["content"] == "remember this"


# ===========================================================================
# Config additions
# ===========================================================================


def test_config_has_token_budget():
    from picobot.config.schema import Config

    config = Config()
    assert config.agents.defaults.token_budget == 128000


def test_config_has_max_history_messages():
    from picobot.config.schema import Config

    config = Config()
    assert config.agents.defaults.max_history_messages == 50


# ===========================================================================
# Integration: budget wired into loop
# ===========================================================================


async def test_budget_wired_into_loop(tmp_path):
    """TokenBudget is active in the agent loop and compresses when needed."""
    from picobot.agent.loop import AgentLoop

    class SimpleProvider(LLMProvider):
        async def chat(self, messages, **kwargs):
            return LLMResponse(content="ok", finish_reason="stop")

        def get_default_model(self):
            return "mock/model"

    provider = SimpleProvider()
    loop = AgentLoop(
        provider=provider,
        workspace=tmp_path,
        token_budget=1000,
    )
    assert loop.budget.budget == 1000

    # Normal processing should work
    response = await loop.process_direct("hello", "test:budget")
    assert str(response) == "ok"


async def test_tool_result_truncation_in_loop(tmp_path):
    """Oversized tool results get truncated in the loop."""
    from picobot.agent.loop import AgentLoop

    call_count = 0

    class LargeToolProvider(LLMProvider):
        async def chat(self, messages, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return LLMResponse(
                    content=None,
                    tool_calls=[ToolCallRequest(
                        id="call_1",
                        name="kb",
                        arguments={"action": "topics"},
                    )],
                )
            # Verify the tool result in messages was truncated
            for msg in messages:
                if msg.get("role") == "tool":
                    # Tool result should have been processed through truncation
                    assert len(msg.get("content", "")) <= 8000 + len("\n[truncated]")
            return LLMResponse(content="done", finish_reason="stop")

        def get_default_model(self):
            return "mock/model"

    provider = LargeToolProvider()
    loop = AgentLoop(provider=provider, workspace=tmp_path)
    response = await loop.process_direct("test truncation", "test:trunc")
    assert str(response) == "done"


# ===========================================================================
# _is_transient_error
# ===========================================================================


def test_is_transient_error():
    from picobot.agent.loop import _is_transient_error

    assert _is_transient_error(ConnectionError("connection reset")) is True
    assert _is_transient_error(TimeoutError("timed out")) is True
    assert _is_transient_error(Exception("rate limit exceeded")) is True
    assert _is_transient_error(Exception("429 Too Many Requests")) is True
    assert _is_transient_error(Exception("service unavailable")) is True
    assert _is_transient_error(ValueError("invalid model")) is False
    assert _is_transient_error(TypeError("wrong type")) is False


def test_args_hash_stable():
    from picobot.agent.loop import _args_hash

    h1 = _args_hash({"path": "/tmp/test.txt", "mode": "r"})
    h2 = _args_hash({"mode": "r", "path": "/tmp/test.txt"})
    assert h1 == h2  # order-independent

    h3 = _args_hash({"path": "/tmp/other.txt"})
    assert h1 != h3


# ===========================================================================
# Progress Gate
# ===========================================================================


class TestHasRecentProgress:
    """Tests for AgentLoop._has_recent_progress()."""

    def test_empty_log(self):
        from picobot.agent.loop import AgentLoop
        assert AgentLoop._has_recent_progress([]) is False

    def test_all_success(self):
        from picobot.agent.loop import AgentLoop
        log = [
            {"tool": "read_file", "args": {}, "result": "file contents here"},
            {"tool": "write_file", "args": {}, "result": "Written OK"},
            {"tool": "exec", "args": {}, "result": "exit code 0"},
        ]
        assert AgentLoop._has_recent_progress(log) is True

    def test_all_errors(self):
        from picobot.agent.loop import AgentLoop
        log = [
            {"tool": "read_file", "args": {}, "result": "Error executing read_file: file not found"},
            {"tool": "write_file", "args": {}, "result": "Error executing write_file: permission denied"},
            {"tool": "exec", "args": {}, "result": "Error executing exec: timeout"},
        ]
        assert AgentLoop._has_recent_progress(log) is False

    def test_mixed_recent(self):
        from picobot.agent.loop import AgentLoop
        log = [
            {"tool": "read_file", "args": {}, "result": "Error executing read_file: not found"},
            {"tool": "exec", "args": {}, "result": "Error executing exec: timeout"},
            {"tool": "write_file", "args": {}, "result": "Written OK"},
        ]
        assert AgentLoop._has_recent_progress(log) is True

    def test_lookback_parameter(self):
        from picobot.agent.loop import AgentLoop
        log = [
            {"tool": "exec", "args": {}, "result": "success"},  # old
            {"tool": "read_file", "args": {}, "result": "Error executing read_file: fail"},
            {"tool": "read_file", "args": {}, "result": "Error executing read_file: fail"},
        ]
        # lookback=2 should only see the last 2 (both errors)
        assert AgentLoop._has_recent_progress(log, lookback=2) is False
        # lookback=3 should see the success too
        assert AgentLoop._has_recent_progress(log, lookback=3) is True


async def test_progress_gate_nudges_when_not_done(tmp_path):
    """When the LLM stops past soft_limit and objective isn't done, inject a nudge."""
    from picobot.agent.loop import AgentLoop

    call_count = 0

    class GateProvider(LLMProvider):
        async def chat(self, messages, **kwargs):
            nonlocal call_count
            call_count += 1
            # Check call: "is objective complete?" → NO
            if kwargs.get("max_tokens") == 20:
                return LLMResponse(content="NO", finish_reason="stop")
            if call_count <= 1:
                # First call: stop without tool calls (triggers gate)
                return LLMResponse(content="I think I'm done", finish_reason="stop")
            # After nudge: finish for real
            return LLMResponse(content="Actually finished now", finish_reason="stop")

        def get_default_model(self):
            return "mock/model"

    provider = GateProvider()
    loop = AgentLoop(
        provider=provider,
        workspace=tmp_path,
        max_iterations=200,
        soft_limit=1,  # fire gate immediately
    )
    response = await loop.process_direct("do something complex", "test:gate")
    assert str(response) == "Actually finished now"
    # Should have had at least 3 calls: initial stop, objective check, continue
    assert call_count >= 3
