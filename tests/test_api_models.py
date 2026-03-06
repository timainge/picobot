"""Tests for API Pydantic response models."""

from __future__ import annotations

from datetime import datetime

from picobot.api.models import (
    AgentStatus,
    ConfigResponse,
    CronCreateRequest,
    CronJobInfo,
    CronScheduleSpec,
    CronSummary,
    DaemonStatus,
    ErrorResponse,
    KBEntryFull,
    KBEntryInfo,
    KBSearchRequest,
    KBSearchResponse,
    KBSearchResult,
    KBStoreRequest,
    KBSummary,
    KBTopicInfo,
    ObserveEvent,
    SessionDetailResponse,
    SessionInfo,
    SessionListResponse,
    SessionMessage,
    SessionsSummary,
    StatusResponse,
    SubagentInfo,
    SubagentSpawnRequest,
    SubagentsSummary,
    ToolDefinition,
    ToolListResponse,
    WorkspaceStatus,
)


def test_daemon_status():
    s = DaemonStatus(running=True, pid=1234)
    assert s.running is True
    assert s.pid == 1234


def test_daemon_status_no_pid():
    s = DaemonStatus(running=False)
    assert s.pid is None


def test_agent_status():
    s = AgentStatus(model="gpt-4", token_budget=128000, max_iterations=200, tools_available=["shell", "read"])
    assert s.model == "gpt-4"
    assert len(s.tools_available) == 2


def test_status_response():
    s = StatusResponse(
        daemon=DaemonStatus(running=True, pid=100),
        agent=AgentStatus(model="gpt-4", token_budget=128000, max_iterations=200),
        sessions=SessionsSummary(active=1, total=5),
        subagents=SubagentsSummary(running=0, completed=3, failed=1),
        cron=CronSummary(enabled=2, disabled=0),
        kb=KBSummary(topics=5, total_entries=42),
        workspace=WorkspaceStatus(path="/tmp/ws", git_clean=True),
    )
    assert s.daemon.running is True
    assert s.sessions.total == 5


def test_session_info():
    now = datetime.now()
    s = SessionInfo(key="cli:abc", created_at=now, updated_at=now, message_count=10)
    assert s.key == "cli:abc"


def test_session_list_response():
    r = SessionListResponse(sessions=[], total=0, offset=0, limit=50)
    assert r.total == 0


def test_session_message():
    m = SessionMessage(role="user", content="hello")
    assert m.timestamp is None


def test_session_detail_response():
    now = datetime.now()
    r = SessionDetailResponse(
        key="test", created_at=now, updated_at=now,
        message_count=1, messages=[SessionMessage(role="user", content="hi")]
    )
    assert len(r.messages) == 1


def test_kb_topic_info():
    t = KBTopicInfo(name="self", entry_count=3)
    assert t.name == "self"


def test_kb_entry_info():
    e = KBEntryInfo(path="self/test.md", title="Test", topic="self", tags=["tag1"], created="2024-01-01", updated="2024-01-01")
    assert e.topic == "self"


def test_kb_entry_full():
    e = KBEntryFull(path="self/test.md", title="Test", topic="self", tags=[], created="2024-01-01", updated="2024-01-01", content="# Hello")
    assert e.content == "# Hello"


def test_kb_search_request():
    r = KBSearchRequest(query="test")
    assert r.topic is None


def test_kb_search_response():
    r = KBSearchResponse(
        results=[KBSearchResult(path="self/a.md", title="A", score=0.9, snippet="match")],
        phase="frontmatter",
    )
    assert len(r.results) == 1


def test_kb_store_request():
    r = KBStoreRequest(topic="self", title="New", content="body", tags=["tag"])
    assert r.tags == ["tag"]


def test_subagent_info():
    s = SubagentInfo(id="abc", label="test", task="do stuff", status="completed", spawned_at="2024-01-01", delivered=True)
    assert s.result is None


def test_subagent_spawn_request():
    r = SubagentSpawnRequest(task="research")
    assert r.label is None


def test_cron_schedule_spec():
    s = CronScheduleSpec(kind="every", every_ms=60000)
    assert s.at_ms is None


def test_cron_job_info():
    j = CronJobInfo(
        id="1", name="heartbeat", enabled=True,
        schedule=CronScheduleSpec(kind="every", every_ms=60000),
        message="ping",
    )
    assert j.enabled is True


def test_cron_create_request():
    r = CronCreateRequest(
        name="test", schedule=CronScheduleSpec(kind="at", at_ms=1000000), message="hello"
    )
    assert r.delete_after_run is False


def test_tool_definition():
    t = ToolDefinition(name="shell", description="Run commands", parameters={"cmd": {"type": "string"}})
    assert t.name == "shell"


def test_tool_list_response():
    r = ToolListResponse(tools=[])
    assert len(r.tools) == 0


def test_config_response_extra_fields():
    r = ConfigResponse(model="gpt-4", custom_field="value")
    assert r.model_extra.get("custom_field") == "value"


def test_error_response():
    e = ErrorResponse(error="Not found", code="not_found")
    assert e.code == "not_found"


def test_observe_event():
    e = ObserveEvent(type="observe", topic="subagents", data={"label": "test"})
    assert e.topic == "subagents"


def test_model_serialization():
    """All models can be serialized to dict/JSON."""
    s = StatusResponse(
        daemon=DaemonStatus(running=False),
        agent=AgentStatus(model="gpt-4", token_budget=128000, max_iterations=200),
        sessions=SessionsSummary(active=0, total=0),
        subagents=SubagentsSummary(running=0, completed=0, failed=0),
        cron=CronSummary(enabled=0, disabled=0),
        kb=KBSummary(topics=0, total_entries=0),
        workspace=WorkspaceStatus(path="/tmp", git_clean=True),
    )
    d = s.model_dump()
    assert isinstance(d, dict)
    assert "daemon" in d
    j = s.model_dump_json()
    assert isinstance(j, str)
