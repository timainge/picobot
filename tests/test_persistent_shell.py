"""Tests for PersistentShell and ExecTool with persistent shell."""

import pytest


@pytest.mark.asyncio
async def test_persistent_shell_basic():
    """Single command returns output."""
    from picobot.agent.tools.shell import PersistentShell

    shell = PersistentShell(cwd="/tmp", timeout=10)
    result = await shell.run("echo hello")
    assert "hello" in result
    await shell.close()


@pytest.mark.asyncio
async def test_persistent_shell_state_persistence():
    """cd persists across calls."""
    from picobot.agent.tools.shell import PersistentShell

    shell = PersistentShell(cwd="/tmp", timeout=10)
    await shell.run("cd /tmp")
    result = await shell.run("pwd")
    assert "/tmp" in result
    await shell.close()


@pytest.mark.asyncio
async def test_persistent_shell_env_persistence():
    """export persists across calls."""
    from picobot.agent.tools.shell import PersistentShell

    shell = PersistentShell(cwd="/tmp", timeout=10)
    await shell.run("export TEST_VAR_PICOBOT=hello123")
    result = await shell.run("echo $TEST_VAR_PICOBOT")
    assert "hello123" in result
    await shell.close()


@pytest.mark.asyncio
async def test_exec_tool_with_persistent_shell():
    """ExecTool routes through PersistentShell when provided."""
    from picobot.agent.tools.shell import ExecTool, PersistentShell

    shell = PersistentShell(cwd="/tmp", timeout=10)
    tool = ExecTool(timeout=10, shell=shell)
    result = await tool.execute("echo persistent")
    assert "persistent" in result
    await shell.close()


@pytest.mark.asyncio
async def test_exec_tool_without_shell_still_works():
    """ExecTool fallback (no shell) still works."""
    from picobot.agent.tools.shell import ExecTool

    tool = ExecTool(timeout=10)
    result = await tool.execute("echo fallback")
    assert "fallback" in result
