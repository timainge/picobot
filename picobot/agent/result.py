"""AgentResult dataclass for structured process_direct() returns."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class AgentResult:
    """Structured result from an agent run."""

    response: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    tool_calls: int = 0
    failed_tool_calls: int = 0
    iterations: int = 0
    elapsed_seconds: float = 0.0
    tool_call_log: list[dict] = field(default_factory=list)
    subagent_tokens: int = 0

    def __str__(self) -> str:
        return self.response

    def __bool__(self) -> bool:
        return bool(self.response)
