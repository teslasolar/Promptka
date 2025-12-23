"""
Timeseries Store - Historical data storage and retrieval.

Stores tag values with timestamps and quality codes.
Supports compression, aggregation, and sampling queries.
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import TYPE_CHECKING, Any, Callable, Optional

from konomi_industrial.historian.compress import SwingingDoorCompressor

if TYPE_CHECKING:
    from konomi_industrial.tags.tagdb import TagDB, Tag

log = logging.getLogger(__name__)


class Quality(str, Enum):
    """Data quality codes."""
    GOOD = "good"
    BAD = "bad"
    UNCERTAIN = "uncertain"
    INTERPOLATED = "interpolated"
    COMPRESSED = "compressed"


@dataclass
class DataPoint:
    """Single timeseries data point."""
    timestamp: datetime
    value: float
    quality: Quality = Quality.GOOD

    def to_dict(self) -> dict:
        return {
            "ts": self.timestamp.isoformat(),
            "v": self.value,
            "q": self.quality.value,
        }


@dataclass
class AggregateResult:
    """Aggregation query result."""
    min: Optional[float] = None
    max: Optional[float] = None
    avg: Optional[float] = None
    sum: Optional[float] = None
    count: int = 0
    first: Optional[DataPoint] = None
    last: Optional[DataPoint] = None

    def to_dict(self) -> dict:
        return {
            "min": self.min,
            "max": self.max,
            "avg": self.avg,
            "sum": self.sum,
            "count": self.count,
            "first": self.first.to_dict() if self.first else None,
            "last": self.last.to_dict() if self.last else None,
        }


class TimeseriesStore:
    """
    Timeseries data store.

    In-memory storage with compression and retention.
    For production, this would be backed by a time-series database.
    """

    def __init__(self, config: dict = None) -> None:
        config = config or {}
        self._data: dict[str, list[DataPoint]] = defaultdict(list)
        self._buffer: dict[str, list[DataPoint]] = defaultdict(list)
        self._compressor = SwingingDoorCompressor(
            deviation=config.get("compression_deviation", 0.01)
        )
        self._buffer_size = config.get("buffer_size", 100)
        self._max_points = config.get("max_points_per_tag", 100000)
        self._write_interval_ms = config.get("write_interval_ms", 1000)
        self._tagdb: Optional[TagDB] = None
        self._running: bool = False
        self._subscriptions: dict[str, Callable] = {}

    def subscribe_tags(self, tagdb: TagDB) -> None:
        """Subscribe to all historian-enabled tags."""
        self._tagdb = tagdb

        for tag in tagdb:
            if tag.hist.enable:
                unsubscribe = tag.subscribe(self._on_tag_change)
                self._subscriptions[tag.path] = unsubscribe
                log.debug(f"Historian subscribed to: {tag.path}")

        log.info(f"Historian subscribed to {len(self._subscriptions)} tags")

    def _on_tag_change(self, tag: Tag) -> None:
        """Handle tag value change."""
        if tag.value is None:
            return

        try:
            value = float(tag.value)
        except (ValueError, TypeError):
            return

        # Apply deadband filtering
        buffer = self._buffer[tag.path]
        if buffer and tag.hist.deadband > 0:
            last_value = buffer[-1].value
            if abs(value - last_value) < tag.hist.deadband:
                return

        # Add to buffer
        point = DataPoint(
            timestamp=tag.timestamp or datetime.utcnow(),
            value=value,
            quality=Quality.GOOD,
        )
        buffer.append(point)

        # Flush if buffer is full
        if len(buffer) >= self._buffer_size:
            self._flush_buffer(tag.path)

    def _flush_buffer(self, tag_path: str) -> None:
        """Flush buffer to storage with compression."""
        buffer = self._buffer[tag_path]
        if not buffer:
            return

        # Apply compression
        compressed = self._compressor.compress(buffer)

        # Append to storage
        self._data[tag_path].extend(compressed)

        # Enforce max points
        data = self._data[tag_path]
        if len(data) > self._max_points:
            self._data[tag_path] = data[-self._max_points:]

        # Clear buffer
        buffer.clear()

    def write(self, tag_path: str, value: float, timestamp: datetime = None) -> None:
        """Write a data point directly."""
        point = DataPoint(
            timestamp=timestamp or datetime.utcnow(),
            value=value,
            quality=Quality.GOOD,
        )
        self._buffer[tag_path].append(point)

    def query(
        self,
        tag_path: str,
        start: datetime,
        end: datetime,
    ) -> list[DataPoint]:
        """Query raw data for a tag."""
        data = self._data.get(tag_path, [])
        return [p for p in data if start <= p.timestamp <= end]

    def query_sampled(
        self,
        tag_path: str,
        start: datetime,
        end: datetime,
        interval_seconds: int = 60,
    ) -> list[DataPoint]:
        """Query data with fixed interval sampling."""
        raw = self.query(tag_path, start, end)
        if not raw:
            return []

        result = []
        current = start
        interval = timedelta(seconds=interval_seconds)

        while current <= end:
            # Find closest point
            closest = min(raw, key=lambda p: abs((p.timestamp - current).total_seconds()))

            # Interpolate if needed
            if abs((closest.timestamp - current).total_seconds()) <= interval_seconds:
                result.append(DataPoint(
                    timestamp=current,
                    value=closest.value,
                    quality=Quality.INTERPOLATED if closest.timestamp != current else closest.quality,
                ))

            current += interval

        return result

    def query_aggregate(
        self,
        tag_path: str,
        start: datetime,
        end: datetime,
    ) -> AggregateResult:
        """Query aggregate statistics for a tag."""
        data = self.query(tag_path, start, end)

        if not data:
            return AggregateResult()

        values = [p.value for p in data]

        return AggregateResult(
            min=min(values),
            max=max(values),
            avg=sum(values) / len(values),
            sum=sum(values),
            count=len(values),
            first=data[0],
            last=data[-1],
        )

    def interpolate(self, tag_path: str, timestamp: datetime) -> Optional[float]:
        """Get interpolated value at timestamp."""
        data = self._data.get(tag_path, [])
        if not data:
            return None

        # Find surrounding points
        before = None
        after = None

        for point in data:
            if point.timestamp <= timestamp:
                before = point
            elif point.timestamp > timestamp and after is None:
                after = point
                break

        if before and after:
            # Linear interpolation
            dt = (after.timestamp - before.timestamp).total_seconds()
            if dt > 0:
                ratio = (timestamp - before.timestamp).total_seconds() / dt
                return before.value + ratio * (after.value - before.value)

        return before.value if before else (after.value if after else None)

    def query_multi(
        self,
        tag_paths: list[str],
        start: datetime,
        end: datetime,
    ) -> dict[str, list[DataPoint]]:
        """Query multiple tags at once."""
        return {path: self.query(path, start, end) for path in tag_paths}

    def get_tags(self) -> list[str]:
        """List all tags with data."""
        return list(self._data.keys())

    def get_count(self, tag_path: str) -> int:
        """Get data point count for tag."""
        return len(self._data.get(tag_path, []))

    def get_time_range(self, tag_path: str) -> tuple[Optional[datetime], Optional[datetime]]:
        """Get time range of data for tag."""
        data = self._data.get(tag_path, [])
        if not data:
            return None, None
        return data[0].timestamp, data[-1].timestamp

    async def write_loop(self) -> None:
        """Periodic buffer flush loop."""
        self._running = True
        log.info("Historian write loop started")

        while self._running:
            for tag_path in list(self._buffer.keys()):
                if self._buffer[tag_path]:
                    self._flush_buffer(tag_path)

            await asyncio.sleep(self._write_interval_ms / 1000)

    def stop(self) -> None:
        """Stop the write loop and flush buffers."""
        self._running = False
        for tag_path in list(self._buffer.keys()):
            self._flush_buffer(tag_path)

    def export(self, tag_path: str) -> list[dict]:
        """Export data for a tag as list of dicts."""
        return [p.to_dict() for p in self._data.get(tag_path, [])]

    def clear(self, tag_path: Optional[str] = None) -> None:
        """Clear data for a tag or all tags."""
        if tag_path:
            self._data.pop(tag_path, None)
            self._buffer.pop(tag_path, None)
        else:
            self._data.clear()
            self._buffer.clear()
