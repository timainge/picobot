"""AgentResult dataclass for structured process_direct() returns."""

from dataclasses import dataclass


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

    def __str__(self) -> str:
        return self.response

    def __bool__(self) -> bool:
        return bool(self.response)
