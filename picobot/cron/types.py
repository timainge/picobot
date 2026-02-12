"""Cron types."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class CronSchedule:
    """Schedule definition for a cron job.

    Supports three scheduling modes:
    - "at":    one-shot, fires at a specific timestamp (at_ms)
    - "every": recurring, fires every N milliseconds (every_ms)
    - "cron":  recurring, fires on a cron expression (expr), optional timezone (tz)
    """

    kind: str  # "at" | "every" | "cron"
    # For "at": timestamp in ms
    at_ms: int | None = None
    # For "every": interval in ms
    every_ms: int | None = None
    # For "cron": cron expression (e.g. "0 9 * * *")
    expr: str | None = None
    # Timezone for cron expressions
    tz: str | None = None


@dataclass
class CronPayload:
    """What to do when the job fires.

    Every job produces an agent_turn: it injects *message* into the
    conversation and lets the agent handle it via process_direct().
    """

    kind: str = "agent_turn"
    message: str = ""


@dataclass
class CronJobState:
    """Runtime state tracked per job."""

    next_run_at_ms: int | None = None
    last_run_at_ms: int | None = None
    last_status: str | None = None  # "ok" | "error" | "skipped"
    last_error: str | None = None


@dataclass
class CronJob:
    """A scheduled job."""

    id: str
    name: str
    enabled: bool = True
    schedule: CronSchedule = field(default_factory=lambda: CronSchedule(kind="every"))
    payload: CronPayload = field(default_factory=CronPayload)
    state: CronJobState = field(default_factory=CronJobState)
    created_at_ms: int = 0
    updated_at_ms: int = 0
    delete_after_run: bool = False


@dataclass
class CronStore:
    """Persistent store for cron jobs."""

    version: int = 1
    jobs: list[CronJob] = field(default_factory=list)
