"""Async event bus for picobot state change events.

Internal components publish to topics; WebSocket observation
subscribers consume from bounded queues. Slow consumers drop
events rather than blocking producers.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone


class EventBus:
    """Async pub/sub for picobot state change events.

    Subscribers get a bounded asyncio.Queue. Publishers use put_nowait()
    so slow consumers never block producers — events are dropped for
    full queues.

    Expected topics (not enforced):
    - ``status``        — daemon start/stop, config changes
    - ``subagents``     — spawn, complete, fail
    - ``cron``          — job triggered, completed, failed
    - ``sessions``      — new session, message activity
    - ``kb``            — entry stored, updated, deleted, sync
    - ``agent_activity`` — thinking, tool_call, idle (per session)
    """

    def __init__(self, max_queue_size: int = 100):
        self._subscribers: dict[str, set[asyncio.Queue]] = {}
        self._max_queue_size = max_queue_size

    def subscribe(self, topics: list[str]) -> asyncio.Queue:
        """Create a queue that receives events for the given topics.

        Returns an asyncio.Queue. Caller should eventually call
        unsubscribe() to clean up.
        """
        queue: asyncio.Queue = asyncio.Queue(maxsize=self._max_queue_size)
        for topic in topics:
            if topic not in self._subscribers:
                self._subscribers[topic] = set()
            self._subscribers[topic].add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue, topics: list[str] | None = None) -> None:
        """Remove a queue from given topics (or all topics if None).

        Should be called on WebSocket disconnect to prevent leaks.
        """
        if topics is None:
            for topic_queues in self._subscribers.values():
                topic_queues.discard(queue)
        else:
            for topic in topics:
                if topic in self._subscribers:
                    self._subscribers[topic].discard(queue)

        # Clean up empty topic sets
        empty = [t for t, qs in self._subscribers.items() if not qs]
        for t in empty:
            del self._subscribers[t]

    async def publish(self, topic: str, data: dict) -> None:
        """Broadcast an event to all subscribers of this topic.

        Non-blocking for slow consumers: uses put_nowait() and drops
        events when a subscriber's queue is full.

        Wraps the data in an envelope:
        ``{"topic": topic, "data": data, "ts": iso_timestamp}``
        """
        if topic not in self._subscribers:
            return

        envelope = {
            "topic": topic,
            "data": data,
            "ts": datetime.now(timezone.utc).isoformat(),
        }

        for queue in list(self._subscribers.get(topic, set())):
            try:
                queue.put_nowait(envelope)
            except asyncio.QueueFull:
                # Drop event for slow consumer — never block
                pass

    @property
    def subscriber_count(self) -> int:
        """Total number of unique subscriber queues across all topics."""
        all_queues: set[asyncio.Queue] = set()
        for queues in self._subscribers.values():
            all_queues.update(queues)
        return len(all_queues)

    @property
    def topics(self) -> list[str]:
        """List of topics that have at least one subscriber."""
        return list(self._subscribers.keys())
