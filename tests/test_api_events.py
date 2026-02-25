"""Tests for the async event bus."""

from __future__ import annotations

import asyncio

from picobot.api.events import EventBus

# ---------------------------------------------------------------------------
# Basic subscribe / publish
# ---------------------------------------------------------------------------


async def test_subscribe_and_publish_delivers_event():
    """subscribe() creates a queue; publish() delivers the event to it."""
    bus = EventBus()
    q = bus.subscribe(["status"])
    await bus.publish("status", {"state": "running"})
    assert not q.empty()
    event = q.get_nowait()
    assert event["topic"] == "status"
    assert event["data"] == {"state": "running"}


async def test_event_envelope_has_required_fields():
    """Published event envelope contains topic, data, and ts fields."""
    bus = EventBus()
    q = bus.subscribe(["status"])
    await bus.publish("status", {"x": 1})
    event = q.get_nowait()
    assert "topic" in event
    assert "data" in event
    assert "ts" in event
    assert event["ts"].endswith("+00:00") or event["ts"].endswith("Z") or "T" in event["ts"]


async def test_multiple_subscribers_all_receive_event():
    """Multiple subscribers on the same topic all receive published events."""
    bus = EventBus()
    q1 = bus.subscribe(["subagents"])
    q2 = bus.subscribe(["subagents"])
    q3 = bus.subscribe(["subagents"])
    await bus.publish("subagents", {"action": "spawn", "id": "abc"})
    assert q1.qsize() == 1
    assert q2.qsize() == 1
    assert q3.qsize() == 1


async def test_subscriber_on_topic_a_does_not_receive_topic_b():
    """A subscriber on one topic does not receive events for a different topic."""
    bus = EventBus()
    q_status = bus.subscribe(["status"])
    q_cron = bus.subscribe(["cron"])
    await bus.publish("cron", {"event": "triggered"})
    assert q_cron.qsize() == 1
    assert q_status.empty()


async def test_publish_to_topic_with_no_subscribers_is_noop():
    """Publishing to a topic with no subscribers does not raise."""
    bus = EventBus()
    # Should not raise
    await bus.publish("ghost_topic", {"hello": "world"})


# ---------------------------------------------------------------------------
# Unsubscribe
# ---------------------------------------------------------------------------


async def test_unsubscribe_from_specific_topic_stops_delivery():
    """Unsubscribing from a topic stops event delivery for that topic."""
    bus = EventBus()
    q = bus.subscribe(["status", "cron"])
    bus.unsubscribe(q, ["status"])

    await bus.publish("status", {"state": "stopped"})
    await bus.publish("cron", {"event": "done"})

    # Drain all queued events
    events = []
    while not q.empty():
        events.append(q.get_nowait())
    topics_received = {e["topic"] for e in events}

    assert "status" not in topics_received
    assert "cron" in topics_received


async def test_unsubscribe_from_all_topics_stops_all_delivery():
    """Unsubscribing with topics=None removes the queue from all topics."""
    bus = EventBus()
    q = bus.subscribe(["status", "cron", "kb"])
    bus.unsubscribe(q)  # topics=None — remove from all

    await bus.publish("status", {})
    await bus.publish("cron", {})
    await bus.publish("kb", {})

    assert q.empty()


async def test_unsubscribe_cleans_up_empty_topic_sets():
    """After all subscribers leave a topic, the topic is removed from internal state."""
    bus = EventBus()
    q = bus.subscribe(["sessions"])
    assert "sessions" in bus.topics
    bus.unsubscribe(q, ["sessions"])
    assert "sessions" not in bus.topics


async def test_unsubscribe_all_cleans_up_empty_topics():
    """Unsubscribing with topics=None cleans up all empty topic sets."""
    bus = EventBus()
    q = bus.subscribe(["status", "cron"])
    bus.unsubscribe(q)
    assert bus.topics == []


# ---------------------------------------------------------------------------
# Slow consumer / bounded queue
# ---------------------------------------------------------------------------


async def test_slow_consumer_does_not_block_publisher():
    """Publishing to a full queue drops the event without blocking."""
    bus = EventBus(max_queue_size=2)
    q = bus.subscribe(["agent_activity"])

    # Fill the queue
    await bus.publish("agent_activity", {"n": 1})
    await bus.publish("agent_activity", {"n": 2})
    assert q.full()

    # This should NOT raise or hang — event is dropped
    await bus.publish("agent_activity", {"n": 3})
    assert q.qsize() == 2  # Still 2 — third event was dropped


async def test_slow_consumer_does_not_block_other_subscribers():
    """A full subscriber queue does not prevent delivery to other subscribers."""
    bus = EventBus(max_queue_size=1)
    q_slow = bus.subscribe(["kb"])
    # q_fast uses a larger queue to prove it isn't blocked by q_slow
    q_fast: asyncio.Queue = asyncio.Queue(maxsize=10)
    bus._subscribers["kb"].add(q_fast)

    # Fill slow queue
    await bus.publish("kb", {"n": 1})
    assert q_slow.full()
    assert q_fast.qsize() == 1

    # Publish again — slow queue drops, fast queue still receives
    await bus.publish("kb", {"n": 2})
    assert q_slow.qsize() == 1  # Still 1 (second event dropped)
    assert q_fast.qsize() == 2  # Received both


# ---------------------------------------------------------------------------
# Properties
# ---------------------------------------------------------------------------


async def test_subscriber_count_no_subscribers():
    """subscriber_count is 0 when no one has subscribed."""
    bus = EventBus()
    assert bus.subscriber_count == 0


async def test_subscriber_count_unique_queues():
    """subscriber_count counts unique queues, not topic×queue combinations."""
    bus = EventBus()
    bus.subscribe(["status", "cron"])  # one queue, two topics
    bus.subscribe(["cron"])            # another queue, one topic
    # Unique queues: 2 → count = 2
    assert bus.subscriber_count == 2


async def test_subscriber_count_after_unsubscribe():
    """subscriber_count decreases after unsubscribing."""
    bus = EventBus()
    q1 = bus.subscribe(["status"])
    q2 = bus.subscribe(["status"])
    assert bus.subscriber_count == 2
    bus.unsubscribe(q1)
    assert bus.subscriber_count == 1
    bus.unsubscribe(q2)
    assert bus.subscriber_count == 0


async def test_topics_property_empty_initially():
    """topics is empty when there are no subscribers."""
    bus = EventBus()
    assert bus.topics == []


async def test_topics_property_lists_active_topics():
    """topics lists only topics that have at least one subscriber."""
    bus = EventBus()
    bus.subscribe(["status"])
    bus.subscribe(["cron"])
    assert set(bus.topics) == {"status", "cron"}


async def test_topics_property_excludes_unsubscribed():
    """topics does not include topics where all subscribers have left."""
    bus = EventBus()
    q = bus.subscribe(["sessions"])
    assert "sessions" in bus.topics
    bus.unsubscribe(q)
    assert "sessions" not in bus.topics


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


async def test_subscribe_same_queue_to_multiple_topics():
    """A single queue can subscribe to multiple topics and receives from all."""
    bus = EventBus()
    q = bus.subscribe(["status", "kb"])
    await bus.publish("status", {"s": 1})
    await bus.publish("kb", {"k": 2})
    events = [q.get_nowait(), q.get_nowait()]
    topics = {e["topic"] for e in events}
    assert topics == {"status", "kb"}


async def test_publish_multiple_events_ordered():
    """Events published to a topic are received in FIFO order."""
    bus = EventBus()
    q = bus.subscribe(["cron"])
    for i in range(5):
        await bus.publish("cron", {"n": i})
    for i in range(5):
        event = q.get_nowait()
        assert event["data"]["n"] == i


async def test_unsubscribe_unknown_queue_is_safe():
    """Unsubscribing a queue that was never subscribed does not raise."""
    bus = EventBus()
    orphan: asyncio.Queue = asyncio.Queue()
    bus.unsubscribe(orphan)  # Should not raise
    bus.unsubscribe(orphan, ["status"])  # Should not raise
