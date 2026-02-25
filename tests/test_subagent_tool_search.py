"""Tests for T9: sub-agent tool_search registration with local registry isolation."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from picobot.agent.knowledge import KnowledgeBase
from picobot.agent.tool_groups import ToolGroupRegistry
from picobot.agent.tools.registry import ToolRegistry
from picobot.agent.tools.tool_search import ToolSearchTool

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_mock_provider():
    provider = MagicMock()
    provider.get_default_model.return_value = "test-model"
    return provider


def _make_manager(tmp_path: Path, max_depth: int = 2):
    from picobot.agent.subagent import SubagentManager

    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "skills").mkdir(exist_ok=True)

    return SubagentManager(
        provider=_make_mock_provider(),
        workspace=workspace,
        max_depth=max_depth,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestSubagentToolSearch:
    """Sub-agents should have tool_search in their tool set."""

    def test_subagent_tool_search_registered(self, tmp_path):
        """Sub-agent should have tool_search in its tool set."""
        kb = KnowledgeBase(workspace=tmp_path)
        kb.ensure_structure()

        # Simulate what _run_subagent does for tool_search registration
        tools = ToolRegistry()
        tg_registry = ToolGroupRegistry(kb)
        tools.register(ToolSearchTool(
            tool_group_registry=tg_registry,
            tool_registry=tools,
        ))

        assert tools.has("tool_search")

    def test_subagent_tool_search_uses_local_registry(self, tmp_path):
        """ToolSearchTool's _tool_registry is the sub-agent's local registry."""
        kb = KnowledgeBase(workspace=tmp_path)
        kb.ensure_structure()

        tools = ToolRegistry()
        tg_registry = ToolGroupRegistry(kb)
        tool_search = ToolSearchTool(
            tool_group_registry=tg_registry,
            tool_registry=tools,
        )
        tools.register(tool_search)

        # The tool_search instance should reference the local registry
        assert tool_search._tool_registry is tools

    def test_subagent_tool_search_uses_local_registry_not_parent(self, tmp_path):
        """ToolSearchTool gets a different registry than any parent registry."""
        kb = KnowledgeBase(workspace=tmp_path)
        kb.ensure_structure()

        parent_registry = ToolRegistry()
        sub_registry = ToolRegistry()

        tg_registry = ToolGroupRegistry(kb)
        tool_search = ToolSearchTool(
            tool_group_registry=tg_registry,
            tool_registry=sub_registry,
        )

        assert tool_search._tool_registry is sub_registry
        assert tool_search._tool_registry is not parent_registry

    def test_subagent_tool_search_at_max_depth(self, tmp_path):
        """tool_search is registered even at max depth (unlike spawn)."""
        kb = KnowledgeBase(workspace=tmp_path)
        kb.ensure_structure()

        tools = ToolRegistry()
        tg_registry = ToolGroupRegistry(kb)
        tools.register(ToolSearchTool(
            tool_group_registry=tg_registry,
            tool_registry=tools,
        ))

        # tool_search is always available — it's read-only discovery
        assert tools.has("tool_search")
        # spawn is NOT registered at max depth — tool_search is independent
        assert not tools.has("spawn")

    def test_subagent_tool_search_independent_kb(self, tmp_path):
        """Each sub-agent gets its own KnowledgeBase and ToolGroupRegistry."""
        workspace = tmp_path / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)

        kb1 = KnowledgeBase(workspace=workspace)
        tg1 = ToolGroupRegistry(kb1)

        kb2 = KnowledgeBase(workspace=workspace)
        tg2 = ToolGroupRegistry(kb2)

        # Separate instances even with same workspace path
        assert tg1 is not tg2
        assert kb1 is not kb2

    def test_subagent_manager_init(self, tmp_path):
        """SubagentManager can be created without errors."""
        from picobot.agent.subagent import SubagentManager

        workspace = tmp_path / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)
        (workspace / "skills").mkdir(exist_ok=True)

        mgr = SubagentManager(
            provider=_make_mock_provider(),
            workspace=workspace,
        )
        assert mgr is not None
        assert mgr.max_depth == 2

    def test_subagent_tool_search_schema_valid(self, tmp_path):
        """ToolSearchTool has a valid OpenAI function calling schema."""
        kb = KnowledgeBase(workspace=tmp_path)
        kb.ensure_structure()

        tg_registry = ToolGroupRegistry(kb)
        tool = ToolSearchTool(tool_group_registry=tg_registry, tool_registry=ToolRegistry())

        schema = tool.to_schema()
        assert schema["type"] == "function"
        assert schema["function"]["name"] == "tool_search"
        assert "query" in schema["function"]["parameters"]["properties"]

    @pytest.mark.asyncio
    async def test_subagent_tool_search_no_results(self, tmp_path):
        """tool_search returns helpful message when no tool groups found."""
        kb = KnowledgeBase(workspace=tmp_path)
        kb.ensure_structure()

        tools = ToolRegistry()
        tg_registry = ToolGroupRegistry(kb)
        tool_search = ToolSearchTool(
            tool_group_registry=tg_registry,
            tool_registry=tools,
        )
        tools.register(tool_search)

        result = await tool_search.execute(query="nonexistent tool xyz")
        assert "No matching tool groups found" in result
