"""Message tool for sending messages."""

from typing import Any

from picobot.agent.tools.base import Tool


class MessageTool(Tool):
    """
    Tool to send a message. In CLI mode this is a no-op since the agent's
    response IS the message. Kept as a minimal stub for future JSON channel.
    """

    @property
    def name(self) -> str:
        return "message"

    @property
    def description(self) -> str:
        return (
            "Send a message to the user. In most cases, just respond directly "
            "instead of using this tool."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "The message content to send",
                },
            },
            "required": ["content"],
        }

    async def execute(self, content: str, **kwargs: Any) -> str:
        """No-op in CLI mode. The content is logged but not sent anywhere."""
        return f"Message noted: {content[:100]}"
