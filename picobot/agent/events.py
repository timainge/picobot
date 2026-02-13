"""Agent loop events for streaming and observability."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Union


@dataclass(frozen=True)
class TextDelta:
    """A chunk of text content from the LLM."""
    text: str


@dataclass(frozen=True)
class ReasoningDelta:
    """A chunk of reasoning/thinking content from the LLM."""
    text: str


@dataclass(frozen=True)
class ToolCallStart:
    """A tool call has been fully assembled and is about to execute."""
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ToolCallDone:
    """A tool call has completed."""
    id: str
    name: str
    result: str


LoopEvent = Union[TextDelta, ReasoningDelta, ToolCallStart, ToolCallDone]
EventCallback = Callable[[LoopEvent], Awaitable[None]] | None
