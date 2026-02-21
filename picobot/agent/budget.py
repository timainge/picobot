"""Token budget management for context window control."""

from typing import Any

from loguru import logger


class TokenBudget:
    """
    Tracks estimated token usage and provides compression when nearing limits.

    Uses a rough chars/4 approximation for token counting — good enough for
    budget decisions without requiring a tokenizer dependency.
    """

    def __init__(self, budget: int = 128000):
        self.budget = budget

    def estimate_tokens(self, messages: list[dict[str, Any]]) -> int:
        """Estimate total tokens across all messages using chars/4 heuristic."""
        total_chars = 0
        for msg in messages:
            content = msg.get("content")
            if isinstance(content, str):
                total_chars += len(content)
            elif isinstance(content, list):
                # Multimodal content blocks
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        total_chars += len(block.get("text", ""))
            # Tool calls in assistant messages
            tool_calls = msg.get("tool_calls")
            if tool_calls:
                for tc in tool_calls:
                    fn = tc.get("function", {})
                    total_chars += len(fn.get("name", ""))
                    total_chars += len(fn.get("arguments", ""))
        return total_chars // 4

    def should_compress(self, messages: list[dict[str, Any]]) -> bool:
        """Return True when estimated tokens exceed 80% of budget."""
        estimated = self.estimate_tokens(messages)
        threshold = int(self.budget * 0.8)
        if estimated > threshold:
            logger.debug(f"Token budget: {estimated} estimated > {threshold} threshold (budget={self.budget})")
            return True
        return False

    def compress_history(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        Compress message history to fit within budget.

        Strategy: keep system message + first 2 user/assistant pairs + last N
        pairs that fit within the budget.
        """
        if not messages:
            return messages

        # Separate system message from conversation
        system_msgs = []
        conversation = []
        for msg in messages:
            if msg.get("role") == "system":
                system_msgs.append(msg)
            else:
                conversation.append(msg)

        if len(conversation) <= 4:
            # Already small enough — nothing to compress
            return messages

        # Keep first 2 user/assistant pairs (up to 4 messages)
        first_pairs = conversation[:4]

        # Remaining messages to pick from (newest first priority)
        remaining = conversation[4:]

        # Calculate token budget for the tail
        system_tokens = self.estimate_tokens(system_msgs)
        first_tokens = self.estimate_tokens(first_pairs)
        available = int(self.budget * 0.75) - system_tokens - first_tokens

        # Build tail from newest messages, fitting within budget
        tail: list[dict[str, Any]] = []
        tail_tokens = 0
        for msg in reversed(remaining):
            msg_tokens = self.estimate_tokens([msg])
            if tail_tokens + msg_tokens > available:
                break
            tail.insert(0, msg)
            tail_tokens += msg_tokens

        compressed = system_msgs + first_pairs + tail
        original_count = len(messages)
        compressed_count = len(compressed)
        if compressed_count < original_count:
            logger.info(f"Compressed history: {original_count} -> {compressed_count} messages")

        return compressed


def truncate_tool_result(result: str, max_chars: int = 8000) -> str:
    """Truncate oversized tool results with a [truncated] suffix."""
    if len(result) <= max_chars:
        return result
    return result[:max_chars] + "\n[truncated]"
