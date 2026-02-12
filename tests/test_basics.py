"""Basic smoke tests for picobot."""

import importlib
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest


# ---------------------------------------------------------------------------
# Import smoke tests
# ---------------------------------------------------------------------------


def test_import_package():
    import picobot

    assert picobot.__version__ == "0.1.0"


def test_import_agent_loop():
    from picobot.agent.loop import AgentLoop  # noqa: F401


def test_import_context():
    from picobot.agent.context import ContextBuilder  # noqa: F401


def test_import_skills():
    from picobot.agent.skills import SkillsLoader  # noqa: F401


def test_import_memory():
    from picobot.agent.memory import MemoryStore  # noqa: F401


def test_import_provider():
    from picobot.providers.litellm_provider import LiteLLMProvider  # noqa: F401


def test_import_session():
    from picobot.session.manager import SessionManager  # noqa: F401


def test_import_config():
    from picobot.config.schema import Config  # noqa: F401
    from picobot.config.loader import load_config  # noqa: F401


# ---------------------------------------------------------------------------
# Config tests
# ---------------------------------------------------------------------------


def test_default_config():
    from picobot.config.schema import Config

    config = Config()
    assert config.agents.defaults.model == "openai/gpt-4o"
    assert config.providers.openai.api_key == ""
    assert config.providers.local.api_key == ""


def test_config_get_api_key():
    from picobot.config.schema import Config

    config = Config()
    config.providers.openai.api_key = "sk-test"
    assert config.get_api_key() == "sk-test"


def test_config_get_api_key_env(monkeypatch):
    from picobot.config.schema import Config

    monkeypatch.setenv("OPENAI_API_KEY", "sk-env-test")
    config = Config()
    assert config.get_api_key() == "sk-env-test"


def test_config_camel_case_roundtrip():
    from picobot.config.loader import convert_keys, convert_to_camel

    data = {"agentDefaults": {"model": "gpt-4o", "maxIterations": 30}}
    snake = convert_keys(data)
    assert snake == {"agent_defaults": {"model": "gpt-4o", "max_iterations": 30}}
    camel = convert_to_camel(snake)
    assert camel == data


# ---------------------------------------------------------------------------
# Tool validation tests
# ---------------------------------------------------------------------------


def test_tool_registry():
    from picobot.agent.tools.registry import ToolRegistry
    from picobot.agent.tools.base import Tool

    class DummyTool(Tool):
        @property
        def name(self):
            return "dummy"

        @property
        def description(self):
            return "A test tool"

        @property
        def parameters(self):
            return {
                "type": "object",
                "properties": {"msg": {"type": "string"}},
                "required": ["msg"],
            }

        async def execute(self, **kwargs):
            return f"echo: {kwargs.get('msg')}"

    registry = ToolRegistry()
    registry.register(DummyTool())
    assert "dummy" in registry.tool_names

    definitions = registry.get_definitions()
    assert len(definitions) == 1
    assert definitions[0]["function"]["name"] == "dummy"


# ---------------------------------------------------------------------------
# Memory tests
# ---------------------------------------------------------------------------


def test_memory_store(tmp_path):
    from picobot.agent.memory import MemoryStore

    store = MemoryStore(tmp_path)

    # Long-term memory
    store.write_long_term("Remember this.")
    assert store.read_long_term() == "Remember this."

    # Today's notes
    store.append_today("Note 1")
    assert "Note 1" in store.read_today()
    store.append_today("Note 2")
    content = store.read_today()
    assert "Note 1" in content
    assert "Note 2" in content


# ---------------------------------------------------------------------------
# Session tests
# ---------------------------------------------------------------------------


def test_session_roundtrip(tmp_path):
    from picobot.session.manager import SessionManager

    mgr = SessionManager(tmp_path)
    # Override sessions_dir to use tmp_path instead of ~/.picobot/sessions
    mgr.sessions_dir = tmp_path / "sessions"
    mgr.sessions_dir.mkdir(parents=True, exist_ok=True)

    session = mgr.get_or_create("test:session")
    session.add_message("user", "Hello")
    session.add_message("assistant", "Hi there!")
    mgr.save(session)

    # Load from disk (clear cache)
    mgr._cache.clear()
    loaded = mgr.get_or_create("test:session")
    history = loaded.get_history()
    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[1]["content"] == "Hi there!"


# ---------------------------------------------------------------------------
# Skills tests
# ---------------------------------------------------------------------------


def test_skills_loader(tmp_path):
    from picobot.agent.skills import SkillsLoader

    # Create a test skill
    skill_dir = tmp_path / "skills" / "test-skill"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\ndescription: A test skill\n---\n\n# Test Skill\n\nDo the thing."
    )

    loader = SkillsLoader(tmp_path, builtin_skills_dir=tmp_path / "no-builtins")
    skills = loader.list_skills(filter_unavailable=False)
    assert len(skills) == 1
    assert skills[0]["name"] == "test-skill"

    content = loader.load_skill("test-skill")
    assert "Test Skill" in content


# ---------------------------------------------------------------------------
# Context builder tests
# ---------------------------------------------------------------------------


def test_context_builder(tmp_path):
    from picobot.agent.context import ContextBuilder

    # Create workspace structure
    (tmp_path / "memory").mkdir()
    (tmp_path / "skills").mkdir()
    (tmp_path / "AGENTS.md").write_text("# Test Agent")

    builder = ContextBuilder(tmp_path)
    prompt = builder.build_system_prompt()
    assert "picobot" in prompt
    assert "Test Agent" in prompt


def test_build_messages(tmp_path):
    from picobot.agent.context import ContextBuilder

    (tmp_path / "memory").mkdir()
    (tmp_path / "skills").mkdir()

    builder = ContextBuilder(tmp_path)
    messages = builder.build_messages(
        history=[{"role": "user", "content": "previous"}],
        current_message="Hello!",
    )

    assert messages[0]["role"] == "system"
    assert messages[-1]["role"] == "user"
    assert messages[-1]["content"] == "Hello!"
