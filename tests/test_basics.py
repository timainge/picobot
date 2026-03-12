"""Basic smoke tests for picobot."""

from unittest.mock import MagicMock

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


def test_import_knowledge():
    from picobot.agent.knowledge import KnowledgeBase  # noqa: F401


def test_import_provider():
    from picobot.providers.litellm_provider import LiteLLMProvider  # noqa: F401


def test_import_session():
    from picobot.session.manager import SessionManager  # noqa: F401


def test_import_config():
    from picobot.config.loader import load_config  # noqa: F401
    from picobot.config.schema import Config  # noqa: F401


# ---------------------------------------------------------------------------
# Config tests
# ---------------------------------------------------------------------------


def test_default_config():
    from picobot.config.schema import Config

    config = Config()
    assert config.agents.defaults.model == "openai/gpt-5.2-mini"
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
    from picobot.agent.tools.base import Tool
    from picobot.agent.tools.registry import ToolRegistry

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
# Knowledge base smoke test
# ---------------------------------------------------------------------------


def test_knowledge_base_write_read(tmp_path):
    from picobot.agent.knowledge import WorkspaceIndex
    from tests.kb_helpers import read_kb_entry, write_kb_entry

    kb = WorkspaceIndex(workspace=tmp_path)
    kb.ensure_structure()

    result = write_kb_entry(kb.base, "user", "Test note", "Some content.", tags=["test"])
    assert result.startswith("Stored:")

    path = result.split("Stored: ")[1]
    content = read_kb_entry(kb.base, path)
    assert "Some content" in content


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

    loader = SkillsLoader(tmp_path)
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
    from picobot.agent.knowledge import KnowledgeBase

    # Create workspace structure
    (tmp_path / "skills").mkdir()
    (tmp_path / "AGENTS.md").write_text("# Test Agent")
    KnowledgeBase(workspace=tmp_path).ensure_structure()

    builder = ContextBuilder(tmp_path)
    prompt = builder.build_system_prompt()
    assert "picobot" in prompt
    assert "Test Agent" in prompt


def test_build_messages(tmp_path):
    from picobot.agent.context import ContextBuilder

    (tmp_path / "skills").mkdir()

    builder = ContextBuilder(tmp_path)
    messages = builder.build_messages(
        history=[{"role": "user", "content": "previous"}],
        current_message="Hello!",
    )

    assert messages[0]["role"] == "system"
    assert messages[-1]["role"] == "user"
    assert messages[-1]["content"] == "Hello!"


# ---------------------------------------------------------------------------
# Cron tests
# ---------------------------------------------------------------------------


def test_import_cron():
    from picobot.cron.service import CronService
    from picobot.cron.types import CronJob, CronSchedule, CronStore

    assert CronService is not None
    assert CronJob is not None
    assert CronSchedule is not None
    assert CronStore is not None


def test_cron_add_list_remove(tmp_path):
    from picobot.cron.service import CronService
    from picobot.cron.types import CronSchedule

    store_path = tmp_path / "cron" / "jobs.json"
    svc = CronService(store_path=store_path)

    # Add a job
    job = svc.add_job(
        name="test-job",
        schedule=CronSchedule(kind="every", every_ms=60_000),
        message="Do something",
    )
    assert job.name == "test-job"
    assert job.payload.message == "Do something"

    # List
    jobs = svc.list_jobs()
    assert len(jobs) == 1
    assert jobs[0].id == job.id

    # Remove
    assert svc.remove_job(job.id) is True
    assert svc.list_jobs() == []


def test_cron_persistence(tmp_path):
    from picobot.cron.service import CronService
    from picobot.cron.types import CronSchedule

    store_path = tmp_path / "cron" / "jobs.json"

    # Create and add a job
    svc1 = CronService(store_path=store_path)
    svc1.add_job(
        name="persist-test",
        schedule=CronSchedule(kind="every", every_ms=5000),
        message="hello",
    )

    # Load from fresh instance
    svc2 = CronService(store_path=store_path)
    jobs = svc2.list_jobs()
    assert len(jobs) == 1
    assert jobs[0].name == "persist-test"


def test_cron_enable_disable(tmp_path):
    from picobot.cron.service import CronService
    from picobot.cron.types import CronSchedule

    store_path = tmp_path / "cron" / "jobs.json"
    svc = CronService(store_path=store_path)

    job = svc.add_job(
        name="toggle-test",
        schedule=CronSchedule(kind="every", every_ms=60_000),
        message="test",
    )

    # Disable
    result = svc.enable_job(job.id, enabled=False)
    assert result is not None
    assert result.enabled is False

    # Should be hidden from default list
    assert svc.list_jobs() == []
    assert len(svc.list_jobs(include_disabled=True)) == 1

    # Re-enable
    result = svc.enable_job(job.id, enabled=True)
    assert result.enabled is True
    assert len(svc.list_jobs()) == 1


def test_cron_tool():
    from picobot.agent.tools.cron import CronTool
    from picobot.cron.service import CronService

    svc = MagicMock(spec=CronService)
    tool = CronTool(cron_service=svc)
    assert tool.name == "cron"
    assert "action" in tool.parameters["properties"]


def test_cron_service_status(tmp_path):
    from picobot.cron.service import CronService

    store_path = tmp_path / "cron" / "jobs.json"
    svc = CronService(store_path=store_path)
    s = svc.status()
    assert s["enabled"] is False
    assert s["jobs"] == 0
