"""Tests for T3 (environment context block) and T4 (unified sandbox config)."""

import json
import tempfile
from pathlib import Path
from unittest.mock import patch

# ---------------------------------------------------------------------------
# T3: Environment context block
# ---------------------------------------------------------------------------


def test_detect_environment_keys():
    from picobot.agent.context import ContextBuilder

    with tempfile.TemporaryDirectory() as tmp:
        cb = ContextBuilder(workspace=Path(tmp))
        env = cb._detect_environment()
        assert "mode" in env
        assert "os" in env
        assert "python" in env
        assert "shell" in env
        assert "pkg_manager" in env
        assert "python_version" in env
        assert "os_version" in env


def test_detect_environment_default_mode():
    from picobot.agent.context import ContextBuilder

    with tempfile.TemporaryDirectory() as tmp:
        cb = ContextBuilder(workspace=Path(tmp))
        with patch.dict("os.environ", {}, clear=False):
            # Ensure PICOBOT_CONTAINER is not set
            import os
            os.environ.pop("PICOBOT_CONTAINER", None)
            env = cb._detect_environment()
            assert env["mode"] == "local"


def test_detect_environment_container_mode(monkeypatch):
    from picobot.agent.context import ContextBuilder

    monkeypatch.setenv("PICOBOT_CONTAINER", "1")
    with tempfile.TemporaryDirectory() as tmp:
        cb = ContextBuilder(workspace=Path(tmp))
        env = cb._detect_environment()
        assert env["mode"] == "container"
        assert env["pkg_manager"] == "apt"


def test_system_prompt_contains_execution_environment():
    from picobot.agent.context import ContextBuilder

    with tempfile.TemporaryDirectory() as tmp:
        cb = ContextBuilder(workspace=Path(tmp))
        prompt = cb.build_system_prompt()
        assert "Execution Environment" in prompt
        assert "Mode:" in prompt
        assert "OS:" in prompt
        assert "Package manager:" in prompt
        assert "Python:" in prompt
        assert "Shell:" in prompt
        assert "Scratch: tmp/" in prompt


# ---------------------------------------------------------------------------
# T4: Unified sandbox config
# ---------------------------------------------------------------------------


def test_sandbox_config_defaults():
    from picobot.config.schema import SandboxConfig

    sc = SandboxConfig()
    assert sc.mode == "local"
    assert sc.exec.enabled is True
    assert sc.exec.persistent_shell is True
    assert sc.exec.timeout_seconds == 60
    assert sc.exec.deny_patterns == []
    assert sc.filesystem.restrict_to_workspace is False
    assert sc.filesystem.allow_paths == []
    assert sc.filesystem.block_paths == []
    assert sc.filesystem.tmp == "session"
    assert sc.network.enabled is True
    assert sc.network.egress_allowlist == []
    assert sc.network.block_domains == []
    assert sc.budget.max_tokens_per_session is None
    assert sc.budget.max_cost_usd_per_session is None
    assert sc.budget.max_tool_iterations == 200
    assert sc.budget.soft_limit == 20
    assert "AGENTS.md" in sc.write_policy.protected_files
    assert "SOUL.md" in sc.write_policy.protected_files
    assert "IDENTITY.md" in sc.write_policy.protected_files


def test_config_has_sandbox_attribute():
    from picobot.config.schema import Config, SandboxConfig

    config = Config()
    assert hasattr(config, "sandbox")
    assert isinstance(config.sandbox, SandboxConfig)
    assert config.sandbox.mode == "local"


def test_migrate_config_exec_timeout():
    from picobot.config.loader import _migrate_config

    data = {"tools": {"exec": {"timeout": 30}}}
    result = _migrate_config(data)
    assert result["sandbox"]["exec"]["timeout_seconds"] == 30


def test_migrate_config_restrict_to_workspace():
    from picobot.config.loader import _migrate_config

    data = {"tools": {"restrictToWorkspace": False, "restrict_to_workspace": True}}
    result = _migrate_config(data)
    assert result["sandbox"]["filesystem"]["restrict_to_workspace"] is True


def test_migrate_config_allow_and_block_paths():
    from picobot.config.loader import _migrate_config

    data = {
        "tools": {
            "allow_paths": ["/tmp"],
            "block_paths": ["/etc"],
        }
    }
    result = _migrate_config(data)
    assert result["sandbox"]["filesystem"]["allow_paths"] == ["/tmp"]
    assert result["sandbox"]["filesystem"]["block_paths"] == ["/etc"]


def test_migrate_config_max_tool_iterations():
    from picobot.config.loader import _migrate_config

    data = {"agents": {"defaults": {"max_tool_iterations": 100}}}
    result = _migrate_config(data)
    assert result["sandbox"]["budget"]["max_tool_iterations"] == 100


def test_migrate_config_skips_when_sandbox_present():
    from picobot.config.loader import _migrate_config

    data = {
        "sandbox": {"mode": "container"},
        "tools": {"exec": {"timeout": 30}},
    }
    result = _migrate_config(data)
    # sandbox should not be modified since it was already present
    assert result["sandbox"] == {"mode": "container"}
    assert "exec" not in result["sandbox"]


def test_load_config_with_old_exec_timeout(tmp_path):
    from picobot.config.loader import load_config

    config_data = {"tools": {"exec": {"timeout": 45}}}
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps(config_data))

    config = load_config(config_file)
    assert config.sandbox.exec.timeout_seconds == 45


def test_load_config_with_old_restrict_to_workspace(tmp_path):
    from picobot.config.loader import load_config

    config_data = {"tools": {"restrictToWorkspace": True}}
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps(config_data))

    config = load_config(config_file)
    assert config.sandbox.filesystem.restrict_to_workspace is True


def test_load_config_with_existing_sandbox_section(tmp_path):
    from picobot.config.loader import load_config

    config_data = {
        "sandbox": {"mode": "container"},
        "tools": {"exec": {"timeout": 999}},
    }
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps(config_data))

    config = load_config(config_file)
    # sandbox.mode came from the explicit section
    assert config.sandbox.mode == "container"
    # exec.timeout_seconds was NOT migrated since sandbox was already present
    assert config.sandbox.exec.timeout_seconds == 60  # default
