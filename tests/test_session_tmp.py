"""Tests for session-scoped tmp/ directory routing (T2)."""

from pathlib import Path

import pytest


def test_resolve_path_tmp_routes_to_session_tmp(tmp_path):
    from picobot.agent.tools.filesystem import _resolve_path
    session_tmp = tmp_path / "sessions" / "test" / "tmp"
    workspace = tmp_path / "workspace"
    result = _resolve_path("tmp/foo.txt", workspace=workspace, session_tmp=session_tmp)
    assert str(result).startswith(str(session_tmp))
    assert "foo.txt" in str(result)


def test_resolve_path_non_tmp_unchanged(tmp_path):
    from picobot.agent.tools.filesystem import _resolve_path
    session_tmp = tmp_path / "sessions" / "test" / "tmp"
    workspace = tmp_path / "workspace"
    result = _resolve_path("data/foo.txt", workspace=workspace, session_tmp=session_tmp)
    assert str(result).startswith(str(workspace))


def test_resolve_path_no_false_intercept(tmp_path):
    """Path starting with 'tmpother' should NOT be routed to session_tmp."""
    from picobot.agent.tools.filesystem import _resolve_path
    session_tmp = tmp_path / "sessions" / "test" / "tmp"
    workspace = tmp_path / "workspace"
    result = _resolve_path("tmpother/foo.txt", workspace=workspace, session_tmp=session_tmp)
    assert str(result).startswith(str(workspace))


def test_resolve_path_tmp_exact(tmp_path):
    """Path exactly 'tmp' (no subpath) resolves to session_tmp root."""
    from picobot.agent.tools.filesystem import _resolve_path
    session_tmp = tmp_path / "sessions" / "test" / "tmp"
    workspace = tmp_path / "workspace"
    result = _resolve_path("tmp", workspace=workspace, session_tmp=session_tmp)
    assert result == session_tmp.resolve()


def test_resolve_path_no_session_tmp_uses_workspace(tmp_path):
    """Without session_tmp, tmp/ goes to workspace as before (no regression)."""
    from picobot.agent.tools.filesystem import _resolve_path
    workspace = tmp_path / "workspace"
    result = _resolve_path("tmp/foo.txt", workspace=workspace)
    assert str(result).startswith(str(workspace))


def test_resolve_path_absolute_unaffected(tmp_path):
    """Absolute paths bypass session_tmp routing entirely."""
    from picobot.agent.tools.filesystem import _resolve_path
    session_tmp = tmp_path / "sessions" / "test" / "tmp"
    workspace = tmp_path / "workspace"
    abs_path = str(tmp_path / "absolute" / "foo.txt")
    result = _resolve_path(abs_path, workspace=workspace, session_tmp=session_tmp)
    assert str(result) == str(Path(abs_path).resolve())


@pytest.mark.asyncio
async def test_write_to_tmp_goes_to_session_tmp(tmp_path):
    from picobot.agent.tools.filesystem import WriteFileTool
    session_tmp = tmp_path / "session_tmp"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    tool = WriteFileTool(workspace=workspace, session_tmp=session_tmp)
    result = await tool.execute(path="tmp/scratch.txt", content="hello")
    assert "Successfully wrote" in result
    written = session_tmp / "scratch.txt"
    assert written.exists()
    assert written.read_text() == "hello"
    # Must NOT appear in workspace
    assert (workspace / "tmp" / "scratch.txt").exists() is False


@pytest.mark.asyncio
async def test_write_without_session_tmp_uses_workspace(tmp_path):
    """No regression: without session_tmp, tmp/ goes to workspace as before."""
    from picobot.agent.tools.filesystem import WriteFileTool
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    tool = WriteFileTool(workspace=workspace)
    result = await tool.execute(path="tmp/scratch.txt", content="hello")
    assert "Successfully wrote" in result
    assert (workspace / "tmp" / "scratch.txt").exists()


@pytest.mark.asyncio
async def test_read_from_tmp_routes_to_session_tmp(tmp_path):
    from picobot.agent.tools.filesystem import ReadFileTool
    session_tmp = tmp_path / "session_tmp"
    session_tmp.mkdir(parents=True)
    (session_tmp / "data.txt").write_text("content")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    tool = ReadFileTool(workspace=workspace, session_tmp=session_tmp)
    result = await tool.execute(path="tmp/data.txt")
    assert result == "content"


@pytest.mark.asyncio
async def test_list_dir_tmp_routes_to_session_tmp(tmp_path):
    from picobot.agent.tools.filesystem import ListDirTool
    session_tmp = tmp_path / "session_tmp"
    session_tmp.mkdir(parents=True)
    (session_tmp / "a.txt").write_text("a")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    tool = ListDirTool(workspace=workspace, session_tmp=session_tmp)
    result = await tool.execute(path="tmp")
    assert "a.txt" in result


@pytest.mark.asyncio
async def test_edit_file_in_tmp_routes_to_session_tmp(tmp_path):
    from picobot.agent.tools.filesystem import EditFileTool
    session_tmp = tmp_path / "session_tmp"
    session_tmp.mkdir(parents=True)
    (session_tmp / "edit_me.txt").write_text("old content")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    tool = EditFileTool(workspace=workspace, session_tmp=session_tmp)
    result = await tool.execute(path="tmp/edit_me.txt", old_text="old content", new_text="new content")
    assert "Successfully edited" in result
    assert (session_tmp / "edit_me.txt").read_text() == "new content"


@pytest.mark.asyncio
async def test_exec_tool_working_dir_tmp_routes_to_session_tmp(tmp_path):
    from picobot.agent.tools.shell import ExecTool
    session_tmp = tmp_path / "session_tmp"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    tool = ExecTool(working_dir=str(workspace), session_tmp=session_tmp)
    result = await tool.execute(command="pwd", working_dir="tmp")
    assert str(session_tmp) in result
    assert session_tmp.exists()


@pytest.mark.asyncio
async def test_exec_tool_no_session_tmp_uses_working_dir_as_is(tmp_path):
    """Without session_tmp, tmp/ working_dir is passed through unchanged."""
    from picobot.agent.tools.shell import ExecTool
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "tmp").mkdir()
    tool = ExecTool(working_dir=str(workspace))
    # This should NOT raise and should use workspace/tmp as cwd
    result = await tool.execute(command="pwd", working_dir=str(workspace / "tmp"))
    assert str(workspace / "tmp") in result
