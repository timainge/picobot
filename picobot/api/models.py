"""Pydantic response models for the picobot universal API.

These models define the API's data contracts and are used by FastAPI
for OpenAPI schema generation, response serialization, and request validation.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# ------------------------------------------------------------------
# System status
# ------------------------------------------------------------------


class DaemonStatus(BaseModel):
    running: bool
    pid: int | None = None


class AgentStatus(BaseModel):
    model: str
    token_budget: int
    max_iterations: int
    tools_available: list[str] = Field(default_factory=list)


class SessionsSummary(BaseModel):
    active: int
    total: int


class SubagentsSummary(BaseModel):
    running: int
    completed: int
    failed: int


class CronSummary(BaseModel):
    enabled: int
    disabled: int
    next_run_at: str | None = None


class KBSummary(BaseModel):
    topics: int
    total_entries: int


class WorkspaceStatus(BaseModel):
    path: str
    git_clean: bool
    last_commit: str | None = None


class StatusResponse(BaseModel):
    daemon: DaemonStatus
    agent: AgentStatus
    sessions: SessionsSummary
    subagents: SubagentsSummary
    cron: CronSummary
    kb: KBSummary
    workspace: WorkspaceStatus


# ------------------------------------------------------------------
# Sessions
# ------------------------------------------------------------------


class SessionInfo(BaseModel):
    key: str
    created_at: datetime
    updated_at: datetime
    message_count: int


class SessionListResponse(BaseModel):
    sessions: list[SessionInfo]
    total: int
    offset: int
    limit: int


class SessionMessage(BaseModel):
    role: str
    content: str
    timestamp: str | None = None


class SessionDetailResponse(BaseModel):
    key: str
    created_at: datetime
    updated_at: datetime
    message_count: int
    messages: list[SessionMessage]


# ------------------------------------------------------------------
# Knowledge Base
# ------------------------------------------------------------------


class KBTopicInfo(BaseModel):
    name: str
    entry_count: int


class KBEntryInfo(BaseModel):
    path: str
    title: str
    topic: str
    tags: list[str] = Field(default_factory=list)
    created: str
    updated: str


class KBEntryFull(KBEntryInfo):
    content: str


class KBSearchRequest(BaseModel):
    query: str
    topic: str | None = None


class KBSearchResult(BaseModel):
    path: str
    title: str
    score: float
    snippet: str


class KBSearchResponse(BaseModel):
    results: list[KBSearchResult]
    phase: str


class KBStoreRequest(BaseModel):
    topic: str
    title: str
    content: str
    tags: list[str] = Field(default_factory=list)


# ------------------------------------------------------------------
# Sub-agents
# ------------------------------------------------------------------


class SubagentInfo(BaseModel):
    id: str
    label: str
    task: str
    status: str
    result: str | None = None
    spawned_at: str
    completed_at: str | None = None
    delivered: bool


class SubagentSpawnRequest(BaseModel):
    task: str
    label: str | None = None


# ------------------------------------------------------------------
# Cron
# ------------------------------------------------------------------


class CronScheduleSpec(BaseModel):
    kind: str
    at_ms: int | None = None
    every_ms: int | None = None
    expr: str | None = None
    tz: str | None = None


class CronJobInfo(BaseModel):
    id: str
    name: str
    enabled: bool
    schedule: CronScheduleSpec
    message: str
    next_run_at: str | None = None
    last_run_at: str | None = None
    last_status: str | None = None


class CronCreateRequest(BaseModel):
    name: str
    schedule: CronScheduleSpec
    message: str
    delete_after_run: bool = False


# ------------------------------------------------------------------
# Tools
# ------------------------------------------------------------------


class ToolDefinition(BaseModel):
    name: str
    description: str
    parameters: dict


class ToolListResponse(BaseModel):
    tools: list[ToolDefinition]


# ------------------------------------------------------------------
# Config
# ------------------------------------------------------------------


class ConfigResponse(BaseModel):
    model_config = ConfigDict(extra="allow")


# ------------------------------------------------------------------
# Errors
# ------------------------------------------------------------------


class ErrorResponse(BaseModel):
    error: str
    code: str


# ------------------------------------------------------------------
# WebSocket events (for documentation/typing)
# ------------------------------------------------------------------


class ConversationEvent(BaseModel):
    type: str


class ObserveEvent(BaseModel):
    type: Literal["observe"]
    topic: str
    data: dict
