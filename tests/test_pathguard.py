"""Tests for PathGuard access control."""

from pathlib import Path

from picobot.agent.tools.pathguard import PathGuard

# ---------------------------------------------------------------------------
# Unrestricted mode (default)
# ---------------------------------------------------------------------------


def test_unrestricted_allows_everything():
    guard = PathGuard()
    assert guard.check("/any/path") is None
    assert guard.check("/etc/passwd") is None


def test_unrestricted_with_block_list():
    guard = PathGuard(block_paths=["/secrets", "/private"])
    assert guard.check("/home/user/file.txt") is None
    assert guard.check("/secrets/key.pem") is not None
    assert guard.check("/secrets") is not None
    assert guard.check("/private/data/thing.txt") is not None


def test_block_list_children_blocked():
    guard = PathGuard(block_paths=["/secrets"])
    assert guard.check("/secrets/deep/nested/file") is not None


# ---------------------------------------------------------------------------
# Workspace-restricted mode
# ---------------------------------------------------------------------------


def test_restricted_allows_workspace(tmp_path):
    guard = PathGuard(workspace=tmp_path, restrict_to_workspace=True)
    assert guard.check(tmp_path / "file.txt") is None
    assert guard.check(tmp_path / "sub" / "deep" / "file.txt") is None


def test_restricted_blocks_outside(tmp_path):
    guard = PathGuard(workspace=tmp_path, restrict_to_workspace=True)
    assert guard.check("/etc/passwd") is not None
    assert guard.check("/tmp/other") is not None


def test_restricted_with_allow_list(tmp_path):
    guard = PathGuard(
        workspace=tmp_path,
        restrict_to_workspace=True,
        allow_paths=["/data/shared"],
    )
    # Workspace — allowed
    assert guard.check(tmp_path / "file.txt") is None
    # Allow-listed path — allowed
    assert guard.check("/data/shared/report.csv") is None
    # Neither workspace nor allow-listed — blocked
    assert guard.check("/etc/passwd") is not None


def test_restricted_allow_list_children(tmp_path):
    guard = PathGuard(
        workspace=tmp_path,
        restrict_to_workspace=True,
        allow_paths=["/data"],
    )
    assert guard.check("/data/a/b/c.txt") is None


# ---------------------------------------------------------------------------
# Block overrides allow
# ---------------------------------------------------------------------------


def test_block_overrides_allow(tmp_path):
    """If a path matches both allow and block, block wins."""
    guard = PathGuard(
        workspace=tmp_path,
        restrict_to_workspace=True,
        allow_paths=["/data"],
        block_paths=["/data/secret"],
    )
    assert guard.check("/data/public/file.txt") is None
    assert guard.check("/data/secret/key.pem") is not None


def test_block_overrides_workspace(tmp_path):
    """Block list can restrict paths even within the workspace."""
    sensitive = tmp_path / ".env"
    guard = PathGuard(
        workspace=tmp_path,
        restrict_to_workspace=True,
        block_paths=[str(sensitive)],
    )
    assert guard.check(tmp_path / "file.txt") is None
    assert guard.check(sensitive) is not None


def test_unrestricted_block_overrides_allow():
    guard = PathGuard(
        allow_paths=["/data"],
        block_paths=["/data/secret"],
    )
    assert guard.check("/data/public/file.txt") is None
    assert guard.check("/data/secret/key.pem") is not None


# ---------------------------------------------------------------------------
# Tilde expansion
# ---------------------------------------------------------------------------


def test_tilde_expansion_in_paths():
    guard = PathGuard(block_paths=["~/secrets"])
    home = Path.home()
    assert guard.check(home / "secrets" / "file.txt") is not None
    assert guard.check(home / "other" / "file.txt") is None


# ---------------------------------------------------------------------------
# Integration with filesystem tools
# ---------------------------------------------------------------------------


async def test_read_file_with_guard(tmp_path):
    from picobot.agent.tools.filesystem import ReadFileTool

    # Create a file inside workspace
    (tmp_path / "ok.txt").write_text("hello")

    guard = PathGuard(workspace=tmp_path, restrict_to_workspace=True)
    tool = ReadFileTool(guard=guard)

    result = await tool.execute(path=str(tmp_path / "ok.txt"))
    assert result == "hello"

    result = await tool.execute(path="/etc/hostname")
    assert "Access denied" in result


async def test_write_file_with_block(tmp_path):
    from picobot.agent.tools.filesystem import WriteFileTool

    guard = PathGuard(block_paths=[str(tmp_path / "protected")])
    tool = WriteFileTool(guard=guard)

    # Allowed
    result = await tool.execute(path=str(tmp_path / "ok.txt"), content="hello")
    assert "Successfully" in result

    # Blocked
    result = await tool.execute(path=str(tmp_path / "protected" / "file.txt"), content="nope")
    assert "Access denied" in result


async def test_filesystem_backward_compat(tmp_path):
    """Old allowed_dir kwarg still works."""
    from picobot.agent.tools.filesystem import ReadFileTool

    (tmp_path / "ok.txt").write_text("hello")

    tool = ReadFileTool(allowed_dir=tmp_path)
    assert await tool.execute(path=str(tmp_path / "ok.txt")) == "hello"
    assert "Access denied" in await tool.execute(path="/etc/hostname")


# ---------------------------------------------------------------------------
# Workspace-relative path resolution
# ---------------------------------------------------------------------------


def test_resolve_path_relative_with_workspace(tmp_path):
    """Relative paths resolve against workspace when workspace is set."""
    from picobot.agent.tools.filesystem import _resolve_path

    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "config.json").write_text("{}")

    result = _resolve_path("data/config.json", workspace=tmp_path)
    assert result == (tmp_path / "data" / "config.json").resolve()


def test_resolve_path_absolute_ignores_workspace(tmp_path):
    """Absolute paths bypass workspace resolution."""
    from picobot.agent.tools.filesystem import _resolve_path

    result = _resolve_path("/etc/hostname", workspace=tmp_path)
    assert result == Path("/etc/hostname").resolve()


def test_resolve_path_tilde_ignores_workspace(tmp_path):
    """Tilde paths bypass workspace resolution."""
    from picobot.agent.tools.filesystem import _resolve_path

    result = _resolve_path("~/something.txt", workspace=tmp_path)
    assert result == Path("~/something.txt").expanduser().resolve()


def test_resolve_path_no_workspace_uses_cwd():
    """Without workspace, relative paths resolve against cwd (backward compat)."""
    from picobot.agent.tools.filesystem import _resolve_path

    result = _resolve_path("file.txt")
    assert result == Path("file.txt").resolve()


async def test_read_file_relative_workspace(tmp_path):
    """ReadFileTool resolves relative paths against workspace."""
    from picobot.agent.tools.filesystem import ReadFileTool

    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "test.txt").write_text("workspace content")

    tool = ReadFileTool(workspace=tmp_path)
    result = await tool.execute(path="data/test.txt")
    assert result == "workspace content"


async def test_write_file_relative_workspace(tmp_path):
    """WriteFileTool resolves relative paths against workspace."""
    from picobot.agent.tools.filesystem import WriteFileTool

    tool = WriteFileTool(workspace=tmp_path)
    result = await tool.execute(path="output.txt", content="hello")
    assert "Successfully" in result
    assert (tmp_path / "output.txt").read_text() == "hello"


def test_guard_command_blocks_relative_escape(tmp_path):
    """Shell tool blocks relative paths that escape the workspace."""
    from picobot.agent.tools.shell import ExecTool

    guard = PathGuard(workspace=tmp_path, restrict_to_workspace=True)
    tool = ExecTool(working_dir=str(tmp_path), path_guard=guard)

    result = tool._guard_command("cat ../../etc/passwd", str(tmp_path))
    assert result is not None
    assert "safety guard" in result
