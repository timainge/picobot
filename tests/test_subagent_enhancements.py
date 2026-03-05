"""Tests for Phase 4 sub-agent enhancements: depth tracking, status listing, context anchoring."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from picobot.agent.registry import SubagentRegistry
from picobot.agent.tools.spawn import SpawnTool
from picobot.agent.tools.subagent_status import CheckSubagentsTool

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_mock_provider():
    """Create a mock LLM provider."""
    provider = MagicMock()
    provider.get_default_model.return_value = "test-model"
    return provider


def _make_registry(tmp_path: Path) -> SubagentRegistry:
    """Create a SubagentRegistry backed by tmp_path."""
    reg = SubagentRegistry(registry_dir=tmp_path / "subagents")
    return reg


def _make_manager(tmp_path: Path, max_depth: int = 2):
    """Create a SubagentManager with tmp_path workspace."""
    from picobot.agent.subagent import SubagentManager

    provider = _make_mock_provider()
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "skills").mkdir(exist_ok=True)

    mgr = SubagentManager(
        provider=provider,
        workspace=workspace,
        max_depth=max_depth,
    )
    # Override registry to use tmp_path
    mgr.registry = _make_registry(tmp_path)
    return mgr


# ===========================================================================
# 1. Depth Tracking
# ===========================================================================


class TestDepthTracking:
    """Tests for sub-agent depth tracking."""

    def test_config_default_max_depth(self):
        """Config has max_subagent_depth default of 2."""
        from picobot.config.schema import AgentDefaults

        defaults = AgentDefaults()
        assert defaults.max_subagent_depth == 2

    def test_config_custom_max_depth(self):
        """Config accepts custom max_subagent_depth."""
        from picobot.config.schema import AgentDefaults

        defaults = AgentDefaults(max_subagent_depth=5)
        assert defaults.max_subagent_depth == 5

    def test_spawn_tool_stores_depth_params(self):
        """SpawnTool stores current_depth and max_depth."""
        manager = MagicMock()
        tool = SpawnTool(manager=manager, current_depth=1, max_depth=3)
        assert tool._current_depth == 1
        assert tool._max_depth == 3

    @pytest.mark.asyncio
    async def test_spawn_tool_rejects_at_max_depth(self):
        """SpawnTool returns error when current_depth >= max_depth."""
        manager = MagicMock()
        tool = SpawnTool(manager=manager, current_depth=2, max_depth=2)

        result = await tool.execute(task="do something", label="test")
        assert "Maximum sub-agent depth" in result
        assert "Error" in result
        manager.spawn.assert_not_called()

    @pytest.mark.asyncio
    async def test_spawn_tool_allows_below_max_depth(self):
        """SpawnTool allows spawning when current_depth < max_depth."""
        manager = MagicMock()
        manager.spawn = AsyncMock(return_value="Spawned OK")
        tool = SpawnTool(manager=manager, current_depth=0, max_depth=2)

        result = await tool.execute(task="do something", label="test")
        assert result == "Spawned OK"
        manager.spawn.assert_called_once_with(task="do something", label="test", depth=1, expected_duration=None, timeout=None, extra_tools=None)

    @pytest.mark.asyncio
    async def test_spawn_tool_increments_depth(self):
        """SpawnTool passes depth + 1 to manager.spawn()."""
        manager = MagicMock()
        manager.spawn = AsyncMock(return_value="OK")
        tool = SpawnTool(manager=manager, current_depth=1, max_depth=3)

        await tool.execute(task="deep task")
        manager.spawn.assert_called_once_with(task="deep task", label=None, depth=2, expected_duration=None, timeout=None, extra_tools=None)

    def test_registry_stores_depth(self, tmp_path):
        """Registry entries include the depth field."""
        reg = _make_registry(tmp_path)
        reg.register("abc123", "test task", "do stuff", "session:1", depth=1)

        entries = reg.get_status()
        assert len(entries) == 1
        assert entries[0]["depth"] == 1

    def test_registry_depth_defaults_to_zero(self, tmp_path):
        """Registry depth defaults to 0 when not specified."""
        reg = _make_registry(tmp_path)
        reg.register("abc123", "test task", "do stuff", "session:1")

        entries = reg.get_status()
        assert entries[0]["depth"] == 0

    def test_manager_max_depth_stored(self, tmp_path):
        """SubagentManager stores max_depth."""
        mgr = _make_manager(tmp_path, max_depth=3)
        assert mgr.max_depth == 3

    def test_manager_default_max_depth(self, tmp_path):
        """SubagentManager defaults to max_depth=2."""
        mgr = _make_manager(tmp_path)
        assert mgr.max_depth == 2


# ===========================================================================
# 2. Sub-agent Status Listing
# ===========================================================================


class TestCheckSubagentsTool:
    """Tests for the check_subagents tool."""

    def test_tool_name(self, tmp_path):
        """Tool name is check_subagents."""
        reg = _make_registry(tmp_path)
        tool = CheckSubagentsTool(registry=reg)
        assert tool.name == "check_subagents"

    def test_tool_parameters_schema(self, tmp_path):
        """Tool has proper parameter schema."""
        reg = _make_registry(tmp_path)
        tool = CheckSubagentsTool(registry=reg)
        params = tool.parameters
        assert "action" in params["properties"]
        assert params["properties"]["action"]["enum"] == ["list", "check", "cancel"]
        assert "id" in params["properties"]
        assert params["required"] == ["action"]

    @pytest.mark.asyncio
    async def test_list_empty(self, tmp_path):
        """List returns 'no sub-agents' when registry is empty."""
        reg = _make_registry(tmp_path)
        tool = CheckSubagentsTool(registry=reg, session_key="test:session")

        result = await tool.execute(action="list")
        assert "No sub-agents found" in result

    @pytest.mark.asyncio
    async def test_list_shows_entries(self, tmp_path):
        """List shows sub-agents for the current session."""
        reg = _make_registry(tmp_path)
        reg.register("abc123", "research task", "do research", "test:session", depth=0)
        reg.register("def456", "code task", "write code", "test:session", depth=1)

        tool = CheckSubagentsTool(registry=reg, session_key="test:session")
        result = await tool.execute(action="list")

        assert "abc123" in result
        assert "research task" in result
        assert "def456" in result
        assert "code task" in result
        assert "running" in result

    @pytest.mark.asyncio
    async def test_list_filters_by_session(self, tmp_path):
        """List only shows sub-agents for the current session."""
        reg = _make_registry(tmp_path)
        reg.register("abc123", "my task", "do stuff", "session:A")
        reg.register("def456", "other task", "other stuff", "session:B")

        tool = CheckSubagentsTool(registry=reg, session_key="session:A")
        result = await tool.execute(action="list")

        assert "abc123" in result
        assert "def456" not in result

    @pytest.mark.asyncio
    async def test_list_shows_depth(self, tmp_path):
        """List shows depth for non-zero depth entries."""
        reg = _make_registry(tmp_path)
        reg.register("abc123", "deep task", "do stuff", "test:session", depth=2)

        tool = CheckSubagentsTool(registry=reg, session_key="test:session")
        result = await tool.execute(action="list")

        assert "depth=2" in result

    @pytest.mark.asyncio
    async def test_check_specific_subagent(self, tmp_path):
        """Check shows detailed info for a specific sub-agent."""
        reg = _make_registry(tmp_path)
        reg.register("abc123", "research task", "do research", "test:session", depth=1)
        reg.complete("abc123", "Found 5 results about topic X.")

        tool = CheckSubagentsTool(registry=reg, session_key="test:session")
        result = await tool.execute(action="check", id="abc123")

        assert "abc123" in result
        assert "research task" in result
        assert "completed" in result
        assert "Found 5 results" in result
        assert "Depth: 1" in result

    @pytest.mark.asyncio
    async def test_check_missing_id(self, tmp_path):
        """Check without ID returns error."""
        reg = _make_registry(tmp_path)
        tool = CheckSubagentsTool(registry=reg, session_key="test:session")

        result = await tool.execute(action="check")
        assert "Error" in result
        assert "'id' is required" in result

    @pytest.mark.asyncio
    async def test_check_not_found(self, tmp_path):
        """Check with unknown ID returns not found."""
        reg = _make_registry(tmp_path)
        tool = CheckSubagentsTool(registry=reg, session_key="test:session")

        result = await tool.execute(action="check", id="nonexistent")
        assert "not found" in result

    @pytest.mark.asyncio
    async def test_check_failed_subagent(self, tmp_path):
        """Check shows failure details for a failed sub-agent."""
        reg = _make_registry(tmp_path)
        reg.register("abc123", "broken task", "fail please", "test:session")
        reg.fail("abc123", "Connection timeout")

        tool = CheckSubagentsTool(registry=reg, session_key="test:session")
        result = await tool.execute(action="check", id="abc123")

        assert "failed" in result
        assert "Connection timeout" in result

    @pytest.mark.asyncio
    async def test_unknown_action(self, tmp_path):
        """Unknown action returns error message."""
        reg = _make_registry(tmp_path)
        tool = CheckSubagentsTool(registry=reg, session_key="test:session")

        result = await tool.execute(action="invalidaction")
        assert "Unknown action" in result


# ===========================================================================
# 3. Context Anchoring (TODO.md)
# ===========================================================================


class TestContextAnchoring:
    """Tests for sub-agent TODO.md context anchoring."""

    def test_add_todo_anchor_creates_file(self, tmp_path):
        """_add_todo_anchor creates TODO.md if it does not exist."""
        mgr = _make_manager(tmp_path)
        mgr._add_todo_anchor("abc123", "research task")

        todo_path = mgr.workspace / "TODO.md"
        assert todo_path.exists()
        content = todo_path.read_text(encoding="utf-8")
        assert "[subagent:abc123]" in content
        assert "research task" in content
        assert "awaiting result" in content

    def test_add_todo_anchor_appends(self, tmp_path):
        """_add_todo_anchor appends to existing TODO.md."""
        mgr = _make_manager(tmp_path)
        todo_path = mgr.workspace / "TODO.md"
        todo_path.write_text("# TODO\n\n- [ ] Existing task\n", encoding="utf-8")

        mgr._add_todo_anchor("abc123", "new task")

        content = todo_path.read_text(encoding="utf-8")
        assert "Existing task" in content
        assert "[subagent:abc123]" in content

    def test_add_todo_anchor_includes_timestamp(self, tmp_path):
        """_add_todo_anchor includes spawned timestamp."""
        mgr = _make_manager(tmp_path)
        mgr._add_todo_anchor("abc123", "test task")

        content = (mgr.workspace / "TODO.md").read_text(encoding="utf-8")
        # Should contain ISO-ish timestamp
        assert "spawned 20" in content  # year prefix

    def test_update_todo_anchor_completed(self, tmp_path):
        """_update_todo_anchor marks completed sub-agents."""
        mgr = _make_manager(tmp_path)
        todo_path = mgr.workspace / "TODO.md"
        todo_path.write_text(
            "# TODO\n\n- [ ] [subagent:abc123] research — awaiting result (spawned 2025-01-01T00:00:00Z)\n",
            encoding="utf-8",
        )

        mgr._update_todo_anchor("abc123", "research", "completed", "Found 5 interesting results")

        content = todo_path.read_text(encoding="utf-8")
        assert "- [x] [subagent:abc123]" in content
        assert "completed:" in content
        assert "Found 5 interesting results" in content
        assert "awaiting result" not in content

    def test_update_todo_anchor_failed(self, tmp_path):
        """_update_todo_anchor marks failed sub-agents."""
        mgr = _make_manager(tmp_path)
        todo_path = mgr.workspace / "TODO.md"
        todo_path.write_text(
            "# TODO\n\n- [ ] [subagent:abc123] broken — awaiting result (spawned 2025-01-01T00:00:00Z)\n",
            encoding="utf-8",
        )

        mgr._update_todo_anchor("abc123", "broken", "failed", "Connection refused")

        content = todo_path.read_text(encoding="utf-8")
        assert "- [x] [subagent:abc123]" in content
        assert "FAILED:" in content
        assert "Connection refused" in content

    def test_update_todo_anchor_truncates_result(self, tmp_path):
        """_update_todo_anchor truncates long results to 200 chars."""
        mgr = _make_manager(tmp_path)
        todo_path = mgr.workspace / "TODO.md"
        todo_path.write_text(
            "# TODO\n\n- [ ] [subagent:abc123] task — awaiting result (spawned 2025-01-01T00:00:00Z)\n",
            encoding="utf-8",
        )

        long_result = "A" * 500
        mgr._update_todo_anchor("abc123", "task", "completed", long_result)

        content = todo_path.read_text(encoding="utf-8")
        # The replacement line should have at most 200 chars of result
        for line in content.splitlines():
            if "[subagent:abc123]" in line and "completed:" in line:
                # Extract the result portion after "completed: "
                idx = line.index("completed: ") + len("completed: ")
                result_part = line[idx:]
                assert len(result_part) <= 200

    def test_update_todo_no_file_is_noop(self, tmp_path):
        """_update_todo_anchor is a no-op when TODO.md does not exist."""
        mgr = _make_manager(tmp_path)
        todo_path = mgr.workspace / "TODO.md"
        assert not todo_path.exists()

        # Should not raise
        mgr._update_todo_anchor("abc123", "task", "completed", "done")
        assert not todo_path.exists()

    def test_update_todo_preserves_other_items(self, tmp_path):
        """_update_todo_anchor only changes the matching sub-agent line."""
        mgr = _make_manager(tmp_path)
        todo_path = mgr.workspace / "TODO.md"
        todo_path.write_text(
            "# TODO\n\n"
            "- [ ] Regular task\n"
            "- [ ] [subagent:abc123] research — awaiting result (spawned 2025-01-01T00:00:00Z)\n"
            "- [ ] Another task\n",
            encoding="utf-8",
        )

        mgr._update_todo_anchor("abc123", "research", "completed", "Done")

        content = todo_path.read_text(encoding="utf-8")
        assert "- [ ] Regular task" in content
        assert "- [ ] Another task" in content
        assert "- [x] [subagent:abc123]" in content

    def test_update_todo_multiline_result_flattened(self, tmp_path):
        """_update_todo_anchor flattens multi-line results to a single line."""
        mgr = _make_manager(tmp_path)
        todo_path = mgr.workspace / "TODO.md"
        todo_path.write_text(
            "# TODO\n\n- [ ] [subagent:abc123] task — awaiting result (spawned 2025-01-01T00:00:00Z)\n",
            encoding="utf-8",
        )

        mgr._update_todo_anchor("abc123", "task", "completed", "Line 1\nLine 2\nLine 3")

        content = todo_path.read_text(encoding="utf-8")
        for line in content.splitlines():
            if "[subagent:abc123]" in line:
                assert "\n" not in line.strip()
                assert "Line 1 Line 2 Line 3" in line


# ===========================================================================
# 4. Integration tests
# ===========================================================================


class TestIntegration:
    """Integration tests combining multiple features."""

    @pytest.mark.asyncio
    async def test_spawn_creates_todo_anchor(self, tmp_path):
        """spawn() creates a TODO anchor for the new sub-agent."""
        mgr = _make_manager(tmp_path)

        # Mock _run_subagent to avoid actually running
        with patch.object(mgr, "_run_subagent", new_callable=AsyncMock):
            result = await mgr.spawn("research topic X", label="research", depth=1)

        assert "research" in result
        todo_content = (mgr.workspace / "TODO.md").read_text(encoding="utf-8")
        assert "awaiting result" in todo_content

    def test_registry_depth_in_entries(self, tmp_path):
        """Registry entries show depth when spawned with depth."""
        reg = _make_registry(tmp_path)
        reg.register("id1", "root task", "task", "s:1", depth=0)
        reg.register("id2", "child task", "task", "s:1", depth=1)
        reg.register("id3", "grandchild", "task", "s:1", depth=2)

        entries = reg.get_status("s:1")
        depths = [e["depth"] for e in entries]
        assert depths == [0, 1, 2]

    @pytest.mark.asyncio
    async def test_spawn_at_max_depth_rejected_by_tool(self):
        """SpawnTool at max depth rejects spawn without touching manager."""
        manager = MagicMock()
        tool = SpawnTool(manager=manager, current_depth=2, max_depth=2)

        result = await tool.execute(task="should fail")
        assert "Maximum sub-agent depth" in result
        assert manager.spawn.call_count == 0

    @pytest.mark.asyncio
    async def test_check_subagents_after_complete(self, tmp_path):
        """check_subagents shows completed result after registry.complete()."""
        reg = _make_registry(tmp_path)
        reg.register("t1", "analysis", "analyze data", "s:1", depth=0)
        reg.complete("t1", "Analysis complete: 42 items processed")

        tool = CheckSubagentsTool(registry=reg, session_key="s:1")

        # List should show completed status
        list_result = await tool.execute(action="list")
        assert "completed" in list_result

        # Check should show full result
        check_result = await tool.execute(action="check", id="t1")
        assert "42 items processed" in check_result

    def test_subagent_prompt_leaf_no_spawn(self, tmp_path):
        """Sub-agents at max depth get 'do not spawn' in preamble."""
        mgr = _make_manager(tmp_path, max_depth=2)
        prompt = mgr._build_subagent_prompt(depth=2)
        assert "Do not spawn further sub-agents" in prompt

    def test_subagent_prompt_mid_depth_can_spawn(self, tmp_path):
        """Sub-agents below max depth are told they can spawn."""
        mgr = _make_manager(tmp_path, max_depth=3)
        prompt = mgr._build_subagent_prompt(depth=1)
        assert "You can spawn further sub-agents" in prompt

    def test_loop_registers_check_subagents_tool(self, tmp_path):
        """AgentLoop registers the check_subagents tool."""
        from picobot.agent.loop import AgentLoop

        provider = _make_mock_provider()
        workspace = tmp_path / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)
        (workspace / "skills").mkdir(exist_ok=True)

        from picobot.session.manager import SessionManager
        session_mgr = SessionManager(workspace)
        session_mgr.sessions_dir = tmp_path / "sessions"
        session_mgr.sessions_dir.mkdir(parents=True, exist_ok=True)

        loop = AgentLoop(
            provider=provider,
            workspace=workspace,
            session_manager=session_mgr,
        )
        assert loop.tools.has("check_subagents")
        assert loop.tools.has("spawn")

    def test_loop_passes_max_depth_to_manager(self, tmp_path):
        """AgentLoop passes max_subagent_depth to SubagentManager."""
        from picobot.agent.loop import AgentLoop

        provider = _make_mock_provider()
        workspace = tmp_path / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)
        (workspace / "skills").mkdir(exist_ok=True)

        from picobot.session.manager import SessionManager
        session_mgr = SessionManager(workspace)
        session_mgr.sessions_dir = tmp_path / "sessions"
        session_mgr.sessions_dir.mkdir(parents=True, exist_ok=True)

        loop = AgentLoop(
            provider=provider,
            workspace=workspace,
            session_manager=session_mgr,
            max_subagent_depth=5,
        )
        assert loop.subagents.max_depth == 5
        assert loop.max_subagent_depth == 5

    def test_spawn_tool_schema(self):
        """SpawnTool schema is valid for OpenAI function calling."""
        manager = MagicMock()
        tool = SpawnTool(manager=manager, current_depth=0, max_depth=2)
        schema = tool.to_schema()
        assert schema["type"] == "function"
        assert schema["function"]["name"] == "spawn"
        assert "task" in schema["function"]["parameters"]["properties"]

    def test_check_subagents_tool_schema(self, tmp_path):
        """CheckSubagentsTool schema is valid for OpenAI function calling."""
        reg = _make_registry(tmp_path)
        tool = CheckSubagentsTool(registry=reg)
        schema = tool.to_schema()
        assert schema["type"] == "function"
        assert schema["function"]["name"] == "check_subagents"
        assert "action" in schema["function"]["parameters"]["properties"]
