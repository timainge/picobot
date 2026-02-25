"""Tests for workspace change tracking (tool call logger + git)."""

import json

from picobot.agent.events import ToolCallDone, ToolCallStart
from picobot.providers.base import LLMProvider, LLMResponse, ToolCallRequest
from picobot.workspace.tracker import ToolCallLogger, WorkspaceGit

# ---------------------------------------------------------------------------
# ToolCallLogger
# ---------------------------------------------------------------------------


def _read_log(logger_instance: ToolCallLogger) -> list[dict]:
    return [json.loads(line) for line in logger_instance.log_path.read_text().splitlines()]


async def test_logger_lifecycle(tmp_path):
    """Session start, tool events, session end all produce correct JSONL."""
    tcl = ToolCallLogger("test:session", tmp_path)
    tcl.write_session_start()
    tcl.set_turn(1)

    await tcl.handle_event(ToolCallStart(id="c1", name="read_file", arguments={"path": "a.md"}))
    await tcl.handle_event(ToolCallDone(id="c1", name="read_file", result="file contents"))

    tcl.write_session_end(commit_sha="abc1234")

    entries = _read_log(tcl)
    assert len(entries) == 3
    assert entries[0]["type"] == "session_start"
    assert entries[0]["session_key"] == "test:session"
    assert entries[1]["type"] == "tool_call"
    assert entries[1]["tool_name"] == "read_file"
    assert entries[1]["turn"] == 1
    assert entries[1]["arguments"] == {"path": "a.md"}
    assert entries[1]["result"] == "file contents"
    assert entries[2]["type"] == "session_end"
    assert entries[2]["commit_sha"] == "abc1234"
    assert entries[2]["tool_calls"] == 1
    assert entries[2]["turns"] == 1


async def test_logger_duration(tmp_path):
    """Duration is recorded between start and done events."""
    tcl = ToolCallLogger("test:dur", tmp_path)
    tcl.set_turn(1)

    await tcl.handle_event(ToolCallStart(id="c1", name="exec", arguments={"command": "ls"}))
    await tcl.handle_event(ToolCallDone(id="c1", name="exec", result="ok"))

    entries = _read_log(tcl)
    assert len(entries) == 1
    assert "duration_ms" in entries[0]
    assert isinstance(entries[0]["duration_ms"], int)
    assert entries[0]["duration_ms"] >= 0


async def test_logger_truncation(tmp_path):
    """Large argument values and results are truncated."""
    tcl = ToolCallLogger("test:trunc", tmp_path)
    tcl.set_turn(1)

    big = "x" * 5000
    await tcl.handle_event(ToolCallStart(id="c1", name="write_file", arguments={"content": big}))
    await tcl.handle_event(ToolCallDone(id="c1", name="write_file", result=big))

    entries = _read_log(tcl)
    assert len(entries[0]["arguments"]["content"]) <= 2003  # 2000 + "..."
    assert entries[0]["arguments"]["content"].endswith("...")
    assert len(entries[0]["result"]) <= 2003
    assert entries[0]["result"].endswith("...")


def test_logger_summary(tmp_path):
    """get_summary returns human-readable text."""
    tcl = ToolCallLogger("test:sum", tmp_path)
    tcl._turn = 2
    tcl._tool_call_count = 3
    assert tcl.get_summary() == "3 tool calls in 2 turns"

    tcl._turn = 1
    tcl._tool_call_count = 1
    assert tcl.get_summary() == "1 tool call in 1 turn"


# ---------------------------------------------------------------------------
# WorkspaceGit
# ---------------------------------------------------------------------------


def test_git_init(tmp_path):
    """init creates .git directory and is idempotent."""
    git = WorkspaceGit(tmp_path)
    assert git.init() is True
    assert (tmp_path / ".git").is_dir()
    assert (tmp_path / ".gitignore").exists()
    # Second call returns False (already initialized)
    assert git.init() is False


def test_git_commit_with_changes(tmp_path):
    """Commit returns short SHA when there are changes."""
    git = WorkspaceGit(tmp_path)
    git.init()
    (tmp_path / "test.txt").write_text("hello")
    sha = git.commit("add test file")
    assert sha is not None
    assert len(sha) >= 7


def test_git_commit_no_changes(tmp_path):
    """Commit returns None when there are no changes."""
    git = WorkspaceGit(tmp_path)
    git.init()
    sha = git.commit("nothing changed")
    assert sha is None


# ---------------------------------------------------------------------------
# Integration: process_direct logs tool calls
# ---------------------------------------------------------------------------


async def test_process_direct_logs_tool_calls(tmp_path):
    """process_direct creates a JSONL log file with tool call entries."""
    from picobot.agent.loop import AgentLoop

    call_count = 0

    class TwoTurnProvider(LLMProvider):
        async def chat(self, messages, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return LLMResponse(
                    content=None,
                    tool_calls=[ToolCallRequest(id="call_1", name="kb", arguments={"action": "topics"})],
                )
            return LLMResponse(content="Done.", finish_reason="stop")

        def get_default_model(self):
            return "mock/model"

    provider = TwoTurnProvider()
    loop = AgentLoop(provider=provider, workspace=tmp_path)

    # Monkey-patch the logs dir so it writes to tmp
    import picobot.agent.loop as loop_mod
    orig_home = loop_mod.Path.home

    class _FakeHome:
        """Route Path.home() / '.picobot' / 'data' / 'logs' to tmp."""
        def __truediv__(self, other):
            return tmp_path / other

    loop_mod.Path.home = staticmethod(lambda: _FakeHome())
    try:
        response = await loop.process_direct("list topics", "test:log")
    finally:
        loop_mod.Path.home = orig_home

    assert str(response) == "Done."

    # Find the log file
    log_dir = tmp_path / ".picobot" / "data" / "logs"
    log_files = list(log_dir.glob("*.jsonl"))
    assert len(log_files) == 1

    entries = [json.loads(line) for line in log_files[0].read_text().splitlines()]
    types = [e["type"] for e in entries]
    assert "session_start" in types
    assert "tool_call" in types
    assert "session_end" in types

    tool_entry = next(e for e in entries if e["type"] == "tool_call")
    assert tool_entry["tool_name"] == "kb"
    assert tool_entry["turn"] == 1


# ---------------------------------------------------------------------------
# SubagentRegistry
# ---------------------------------------------------------------------------


def test_registry_lifecycle(tmp_path):
    """Register, complete, get pending, mark delivered."""
    from picobot.agent.registry import SubagentRegistry

    reg = SubagentRegistry(registry_dir=tmp_path)
    reg.register("t1", "Task One", "do something", "session:a")
    reg.register("t2", "Task Two", "do another", "session:a")

    # Both are running — no pending results yet
    pending = reg.get_pending_results("session:a")
    assert len(pending) == 0

    # Complete one, fail the other
    reg.complete("t1", "result one")
    reg.fail("t2", "boom")

    pending = reg.get_pending_results("session:a")
    assert len(pending) == 2
    labels = {p["label"] for p in pending}
    assert labels == {"Task One", "Task Two"}

    # Completed entry
    t1 = next(p for p in pending if p["id"] == "t1")
    assert t1["status"] == "completed"
    assert t1["result"] == "result one"

    # Failed entry
    t2 = next(p for p in pending if p["id"] == "t2")
    assert t2["status"] == "failed"
    assert "boom" in t2["result"]

    # Mark delivered
    reg.mark_delivered(["t1", "t2"])
    assert len(reg.get_pending_results("session:a")) == 0


def test_registry_session_isolation(tmp_path):
    """Pending results are scoped to parent session."""
    from picobot.agent.registry import SubagentRegistry

    reg = SubagentRegistry(registry_dir=tmp_path)
    reg.register("t1", "Task", "task", "session:a")
    reg.register("t2", "Task", "task", "session:b")
    reg.complete("t1", "done a")
    reg.complete("t2", "done b")

    pending_a = reg.get_pending_results("session:a")
    pending_b = reg.get_pending_results("session:b")
    assert len(pending_a) == 1
    assert pending_a[0]["id"] == "t1"
    assert len(pending_b) == 1
    assert pending_b[0]["id"] == "t2"


def test_registry_result_truncation(tmp_path):
    """Results are truncated to 2000 chars."""
    from picobot.agent.registry import SubagentRegistry

    reg = SubagentRegistry(registry_dir=tmp_path)
    reg.register("t1", "Task", "task", "s")
    reg.complete("t1", "x" * 5000)

    pending = reg.get_pending_results("s")
    assert len(pending[0]["result"]) == 2000


def test_registry_get_status(tmp_path):
    """get_status returns all entries, optionally filtered."""
    from picobot.agent.registry import SubagentRegistry

    reg = SubagentRegistry(registry_dir=tmp_path)
    reg.register("t1", "A", "a", "s1")
    reg.register("t2", "B", "b", "s2")

    assert len(reg.get_status()) == 2
    assert len(reg.get_status("s1")) == 1
    assert reg.get_status("s1")[0]["id"] == "t1"
