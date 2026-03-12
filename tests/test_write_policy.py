"""Tests for T7: write policy enforcement in file tools."""

from pathlib import Path

import pytest


@pytest.mark.asyncio
async def test_write_to_protected_file_blocked(tmp_path):
    from picobot.agent.tools.filesystem import WriteFileTool
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    tool = WriteFileTool(workspace=workspace)
    result = await tool.execute(path="AGENTS.md", content="injected content")
    assert "Write blocked" in result
    assert "AGENTS.md" in result
    assert not (workspace / "AGENTS.md").exists()


@pytest.mark.asyncio
async def test_edit_to_protected_file_blocked(tmp_path):
    from picobot.agent.tools.filesystem import EditFileTool
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "AGENTS.md").write_text("original")
    tool = EditFileTool(workspace=workspace)
    result = await tool.execute(path="AGENTS.md", old_text="original", new_text="injected")
    assert "Write blocked" in result
    assert (workspace / "AGENTS.md").read_text() == "original"  # unchanged


@pytest.mark.asyncio
async def test_write_to_soul_blocked(tmp_path):
    from picobot.agent.tools.filesystem import WriteFileTool
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    tool = WriteFileTool(workspace=workspace)
    result = await tool.execute(path="SOUL.md", content="new soul")
    assert "Write blocked" in result


@pytest.mark.asyncio
async def test_write_to_identity_blocked(tmp_path):
    from picobot.agent.tools.filesystem import WriteFileTool
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    tool = WriteFileTool(workspace=workspace)
    result = await tool.execute(path="IDENTITY.md", content="new identity")
    assert "Write blocked" in result


@pytest.mark.asyncio
async def test_write_to_user_md_requires_confirmation(tmp_path):
    from picobot.agent.tools.filesystem import WriteFileTool
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    tool = WriteFileTool(workspace=workspace)
    result = await tool.execute(path="USER.md", content="user content")
    assert "requires human confirmation" in result


@pytest.mark.asyncio
async def test_write_to_knowledge_succeeds(tmp_path):
    from picobot.agent.tools.filesystem import WriteFileTool
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    tool = WriteFileTool(workspace=workspace)
    result = await tool.execute(path="knowledge/projects/test.md", content="# Test")
    assert "Successfully wrote" in result


@pytest.mark.asyncio
async def test_write_policy_disabled(tmp_path):
    """Passing protected_files=[] disables protection entirely."""
    from picobot.agent.tools.filesystem import WriteFileTool
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    tool = WriteFileTool(workspace=workspace, protected_files=[], require_confirmation=[])
    result = await tool.execute(path="AGENTS.md", content="allowed")
    assert "Successfully wrote" in result


def test_check_write_policy_direct():
    """Unit test _check_write_policy() directly."""
    from picobot.agent.tools.filesystem import (
        _DEFAULT_PROTECTED_FILES,
        _DEFAULT_REQUIRE_CONFIRMATION,
        _check_write_policy,
    )
    workspace = Path("/tmp/ws")
    protected = Path("/tmp/ws/AGENTS.md")
    error = _check_write_policy(protected, workspace, _DEFAULT_PROTECTED_FILES, _DEFAULT_REQUIRE_CONFIRMATION)
    assert error is not None
    assert "Write blocked" in error

    allowed = Path("/tmp/ws/knowledge/test.md")
    error = _check_write_policy(allowed, workspace, _DEFAULT_PROTECTED_FILES, _DEFAULT_REQUIRE_CONFIRMATION)
    assert error is None
