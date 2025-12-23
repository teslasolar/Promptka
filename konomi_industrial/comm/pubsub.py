"""
Internal Pub/Sub - In-process message passing.

Features:
- Topic-based subscription
- Wildcard support
- Bounded queues
- Async delivery
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Optional

log = logging.getLogger(__name__)


@dataclass
class Message:
    """Pub/sub message."""
    topic: str
    payload: Any
    timestamp: datetime = field(default_factory=datetime.utcnow)
    source: str = ""


class PubSub:
    """
    Internal publish/subscribe system.

    Provides decoupled communication between components.
    """

    def __init__(self, queue_size: int = 1000) -> None:
        self._subscribers: dict[str, list[Callable]] = defaultdict(list)
        self._wildcard_subscribers: list[tuple[str, Callable]] = []
        self._queue: asyncio.Queue = asyncio.Queue(maxsize=queue_size)
        self._running = False
        self._stats = {
            "published": 0,
            "delivered": 0,
            "dropped": 0,
        }

    def subscribe(
        self,
        topic: str,
        callback: Callable[[Message], None],
    ) -> Callable[[], None]:
        """
        Subscribe to a topic.

        Supports wildcards:
        - * matches one level
        - # matches multiple levels

        Returns unsubscribe function.
        """
        if "*" in topic or "#" in topic:
            self._wildcard_subscribers.append((topic, callback))
            return lambda: self._wildcard_subscribers.remove((topic, callback))
        else:
            self._subscribers[topic].append(callback)
            return lambda: self._subscribers[topic].remove(callback)

    async def publish(
        self,
        topic: str,
        payload: Any,
        source: str = "",
    ) -> bool:
        """Publish a message to a topic."""
        message = Message(
            topic=topic,
            payload=payload,
            source=source,
        )

        try:
            self._queue.put_nowait(message)
            self._stats["published"] += 1
            return True
        except asyncio.QueueFull:
            self._stats["dropped"] += 1
            log.warning(f"Message dropped (queue full): {topic}")
            return False

    def publish_sync(
        self,
        topic: str,
        payload: Any,
        source: str = "",
    ) -> None:
        """Synchronously publish (direct delivery)."""
        message = Message(
            topic=topic,
            payload=payload,
            source=source,
        )
        self._deliver(message)
        self._stats["published"] += 1

    def _deliver(self, message: Message) -> None:
        """Deliver message to subscribers."""
        topic = message.topic

        # Exact match subscribers
        for callback in self._subscribers.get(topic, []):
            try:
                callback(message)
                self._stats["delivered"] += 1
            except Exception as e:
                log.error(f"Subscriber error: {e}")

        # Wildcard subscribers
        for pattern, callback in self._wildcard_subscribers:
            if self._matches(pattern, topic):
                try:
                    callback(message)
                    self._stats["delivered"] += 1
                except Exception as e:
                    log.error(f"Wildcard subscriber error: {e}")

    def _matches(self, pattern: str, topic: str) -> bool:
        """Check if topic matches wildcard pattern."""
        pattern_parts = pattern.split("/")
        topic_parts = topic.split("/")

        i = 0
        for p in pattern_parts:
            if p == "#":
                return True  # Matches rest
            if i >= len(topic_parts):
                return False
            if p != "*" and p != topic_parts[i]:
                return False
            i += 1

        return i == len(topic_parts)

    async def run(self) -> None:
        """Run the delivery loop."""
        self._running = True
        log.info("PubSub delivery loop started")

        while self._running:
            try:
                message = await asyncio.wait_for(
                    self._queue.get(),
                    timeout=1.0,
                )
                self._deliver(message)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                log.error(f"PubSub error: {e}")

    def stop(self) -> None:
        """Stop the delivery loop."""
        self._running = False

    def get_stats(self) -> dict:
        """Get pub/sub statistics."""
        return {
            **self._stats,
            "queue_size": self._queue.qsize(),
            "subscribers": sum(len(s) for s in self._subscribers.values()),
            "wildcard_subscribers": len(self._wildcard_subscribers),
        }

    def clear(self) -> None:
        """Clear all subscriptions."""
        self._subscribers.clear()
        self._wildcard_subscribers.clear()


# Global pubsub instance
_pubsub: Optional[PubSub] = None


def get_pubsub() -> PubSub:
    """Get the global pubsub instance."""
    global _pubsub
    if _pubsub is None:
        _pubsub = PubSub()
    return _pubsub
