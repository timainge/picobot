"""Pydantic schema models for the picobot eval framework."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SetupStep(BaseModel):
    """A single setup step before running an eval task."""

    type: Literal["write_file", "exec"]
    path: str | None = None       # for write_file
    content: str | None = None    # for write_file
    command: str | None = None    # for exec


class GraderConfig(BaseModel):
    """Configuration for a grader that evaluates task output.

    Uses a flat model with optional fields rather than a discriminated union
    hierarchy, for simplicity and ease of YAML loading.
    """

    type: Literal["exact_match", "contains", "file_exists", "file_content", "kb_entry_exists", "llm_judge", "composite"]
    # exact_match / contains
    expected: str | None = None
    tolerance: float | None = None  # numeric tolerance for exact_match
    # file_exists / file_content
    path: str | None = None
    pattern: str | None = None      # regex for file_content
    # kb_entry_exists
    title: str | None = None
    topic: str | None = None
    tags: list[str] = Field(default_factory=list)
    # llm_judge
    rubric: str | None = None       # path to rubric YAML or inline rubric
    judge_model: str | None = None  # default: anthropic/claude-haiku-4-5-20251001
    # composite
    graders: list[GraderConfig] = Field(default_factory=list)
    mode: Literal["all", "any"] = "all"  # AND vs OR for composite


class EvalTask(BaseModel):
    """A single eval task definition."""

    id: str
    level: int                        # 1-6
    title: str
    instruction: str                  # the prompt sent to the agent
    grader: GraderConfig
    timeout_seconds: int = 120
    max_iterations: int = 200
    tags: list[str] = Field(default_factory=list)
    setup: list[SetupStep] = Field(default_factory=list)
    teardown: list[str] = Field(default_factory=list)  # shell commands
    expected: str | None = None       # shortcut for simple exact_match


class EvalResult(BaseModel):
    """Result of running a single eval task."""

    task_id: str
    passed: bool
    score: float | None = None
    response: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    tool_calls: int = 0
    elapsed_seconds: float = 0.0
    grader_output: str = ""
    error: str | None = None
    judge_cost_usd: float = 0.0
    judge_tokens: int = 0


class EvalTaskRunSet(BaseModel):
    """Aggregated results for k runs of a single task."""

    task_id: str
    runs: list[EvalResult] = Field(default_factory=list)
    pass_at_k: bool = False
    pass_all_k: bool = False
    mean_tokens: float = 0.0
    mean_cost: float = 0.0
    mean_time: float = 0.0


class EvalSuiteResult(BaseModel):
    """Aggregated results for a full eval suite run."""

    results: list[EvalResult] = Field(default_factory=list)
    run_sets: list[EvalTaskRunSet] = Field(default_factory=list)
    run_id: str = ""
    timestamp: str = ""
    model: str = ""
    summary: dict = Field(default_factory=dict)


class FailureDiagnosis(BaseModel):
    """Diagnosis of a single eval task failure."""

    task_id: str
    category: Literal[
        "PROMPT_GAP", "TOOL_MISUSE", "TOOL_BUG", "PLANNING_ERROR",
        "HALLUCINATION", "CONTEXT_MISSING", "FORMAT_MISMATCH", "TIMEOUT",
    ]
    summary: str                          # one-line description of what went wrong
    fix_target: str                       # file to edit (e.g. "TOOLS.md", "tool:filesystem", "eval_task:L1-write-file")
    fix_suggestion: str                   # concrete suggestion for the fix
    reasoning: str = ""                   # full diagnostic reasoning from the LLM
    tool_trace_summary: str = ""          # abbreviated tool call sequence
    agent_response: str = ""              # truncated agent response


class DiagnosisResult(BaseModel):
    """Result of diagnosing an eval suite run."""

    run_id: str = ""
    timestamp: str = ""
    pass_rate: float = 0.0
    total_tasks: int = 0
    failures: list[FailureDiagnosis] = Field(default_factory=list)
    category_counts: dict[str, int] = Field(default_factory=dict)


class IterationRecord(BaseModel):
    """Record of a single eval-improve iteration."""

    iter: int
    timestamp: str = ""
    baseline_pass_rate: float = 0.0
    candidate_pass_rate: float = 0.0
    verdict: str = ""                     # improved, regressed, mixed, unchanged
    accepted: bool = False
    changes: list[dict] = Field(default_factory=list)   # [{file, summary}]
    failures_diagnosed: int = 0
    categories: dict[str, int] = Field(default_factory=dict)
    cost_usd: float = 0.0
