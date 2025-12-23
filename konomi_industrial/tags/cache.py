"""
Tag Cache - Fast in-memory cache for tag values.

Provides:
- Fast get/set operations
- Change detection with deadband
- Subscriber notification
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Optional

log = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """Cached tag value with metadata."""

    path: str
    value: Any
    quality: str
    timestamp: datetime
    deadband: float = 0.0


class TagCache:
    """
    In-memory tag value cache.

    Supports:
    - Fast O(1) lookups
    - Deadband filtering
    - Change subscriptions
    """

    def __init__(self) -> None:
        self._entries: dict[str, CacheEntry] = {}
        self._subscribers: dict[str, list[Callable]] = {}
        self._global_subscribers: list[Callable] = []

    def register(self, tag: Any) -> None:
        """Register a tag for caching."""
        from konomi_industrial.tags.tagdb import Tag

        if isinstance(tag, Tag):
            self._entries[tag.path] = CacheEntry(
                path=tag.path,
                value=tag.value,
                quality=tag.quality.value if tag.quality else "unknown",
                timestamp=tag.timestamp or datetime.utcnow(),
                deadband=tag.hist.deadband if tag.hist else 0.0,
            )
            # Subscribe to tag changes
            tag.subscribe(self._on_tag_change)

    def _on_tag_change(self, tag: Any) -> None:
        """Handle tag value change."""
        entry = self._entries.get(tag.path)
        if not entry:
            return

        # Apply deadband filtering
        if entry.deadband > 0 and entry.value is not None and tag.value is not None:
            try:
                if abs(float(tag.value) - float(entry.value)) < entry.deadband:
                    return  # Within deadband, skip update
            except (ValueError, TypeError):
                pass  # Non-numeric, always update

        # Update cache
        entry.value = tag.value
        entry.quality = tag.quality.value if tag.quality else "unknown"
        entry.timestamp = tag.timestamp or datetime.utcnow()

        # Notify subscribers
        self._notify(tag.path, entry)

    def _notify(self, path: str, entry: CacheEntry) -> None:
        """Notify subscribers of change."""
        # Path-specific subscribers
        for callback in self._subscribers.get(path, []):
            try:
                callback(entry)
            except Exception as e:
                log.error(f"Cache subscriber error for {path}: {e}")

        # Global subscribers
        for callback in self._global_subscribers:
            try:
                callback(entry)
            except Exception as e:
                log.error(f"Global cache subscriber error: {e}")

    def get(self, path: str) -> Optional[CacheEntry]:
        """Get cached value by path."""
        return self._entries.get(path)

    def get_value(self, path: str) -> Any:
        """Get just the value for a path."""
        entry = self._entries.get(path)
        return entry.value if entry else None

    def set(self, path: str, value: Any, quality: str = "good") -> None:
        """Set cached value directly."""
        entry = self._entries.get(path)
        if entry:
            entry.value = value
            entry.quality = quality
            entry.timestamp = datetime.utcnow()
            self._notify(path, entry)

    def subscribe(
        self,
        path: str,
        callback: Callable[[CacheEntry], None],
    ) -> Callable[[], None]:
        """Subscribe to cache changes for a path."""
        if path not in self._subscribers:
            self._subscribers[path] = []
        self._subscribers[path].append(callback)
        return lambda: self._subscribers[path].remove(callback)

    def subscribe_all(
        self,
        callback: Callable[[CacheEntry], None],
    ) -> Callable[[], None]:
        """Subscribe to all cache changes."""
        self._global_subscribers.append(callback)
        return lambda: self._global_subscribers.remove(callback)

    def snapshot(self) -> dict[str, Any]:
        """Get snapshot of all cached values."""
        return {
            path: {
                "value": entry.value,
                "quality": entry.quality,
                "timestamp": entry.timestamp.isoformat(),
            }
            for path, entry in self._entries.items()
        }

    def __len__(self) -> int:
        return len(self._entries)
