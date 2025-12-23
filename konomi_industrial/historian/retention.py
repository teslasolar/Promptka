"""
Retention Policy - Data lifecycle management.

Typical retention tiers:
- Raw data: 7 days
- 1-minute averages: 30 days
- 1-hour averages: 1 year
- 1-day averages: 10 years
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from konomi_industrial.historian.store import TimeseriesStore, DataPoint

log = logging.getLogger(__name__)


@dataclass
class RetentionTier:
    """Single retention tier configuration."""
    name: str
    interval_seconds: int  # 0 for raw data
    retention_days: int
    aggregation: str = "avg"  # avg, min, max, first, last


@dataclass
class RetentionPolicy:
    """
    Data retention policy.

    Manages automatic rollup and purge of historical data.
    """

    tiers: list[RetentionTier] = field(default_factory=lambda: [
        RetentionTier("raw", 0, 7),
        RetentionTier("1min", 60, 30),
        RetentionTier("1hour", 3600, 365),
        RetentionTier("1day", 86400, 3650),
    ])

    def get_tier_for_age(self, age_days: float) -> Optional[RetentionTier]:
        """Get appropriate tier for data age."""
        for tier in self.tiers:
            if age_days <= tier.retention_days:
                return tier
        return None

    def should_purge(self, timestamp: datetime) -> bool:
        """Check if data should be purged."""
        age = (datetime.utcnow() - timestamp).days
        max_retention = max(t.retention_days for t in self.tiers)
        return age > max_retention


class RetentionManager:
    """
    Manages data retention and rollup.
    """

    def __init__(
        self,
        store: TimeseriesStore,
        policy: RetentionPolicy = None,
    ) -> None:
        self._store = store
        self._policy = policy or RetentionPolicy()
        self._rollup_data: dict[str, dict[str, list]] = {}  # tag -> tier -> data

    def rollup(self, tag_path: str) -> None:
        """
        Roll up data for a tag according to policy.

        Aggregates raw data into higher-level tiers.
        """
        now = datetime.utcnow()

        for tier in self._policy.tiers[1:]:  # Skip raw tier
            cutoff = now - timedelta(days=tier.retention_days)

            # Get raw data older than this tier's boundary
            # but within the previous tier's retention
            # (This is simplified - real implementation would be more complex)

            log.debug(f"Rollup {tag_path} to {tier.name}")

    def purge(self, tag_path: str) -> int:
        """
        Purge data older than retention policy allows.

        Returns number of points purged.
        """
        data = self._store._data.get(tag_path, [])
        if not data:
            return 0

        original_count = len(data)
        data[:] = [p for p in data if not self._policy.should_purge(p.timestamp)]
        purged = original_count - len(data)

        if purged > 0:
            log.info(f"Purged {purged} points from {tag_path}")

        return purged

    def purge_all(self) -> dict[str, int]:
        """Purge all tags and return counts."""
        results = {}
        for tag_path in self._store.get_tags():
            results[tag_path] = self.purge(tag_path)
        return results

    def get_storage_stats(self) -> dict:
        """Get storage statistics."""
        stats = {
            "tags": len(self._store.get_tags()),
            "total_points": 0,
            "oldest_data": None,
            "newest_data": None,
            "by_tier": {},
        }

        for tag_path in self._store.get_tags():
            count = self._store.get_count(tag_path)
            stats["total_points"] += count

            start, end = self._store.get_time_range(tag_path)
            if start:
                if stats["oldest_data"] is None or start < stats["oldest_data"]:
                    stats["oldest_data"] = start
            if end:
                if stats["newest_data"] is None or end > stats["newest_data"]:
                    stats["newest_data"] = end

        # Format dates
        if stats["oldest_data"]:
            stats["oldest_data"] = stats["oldest_data"].isoformat()
        if stats["newest_data"]:
            stats["newest_data"] = stats["newest_data"].isoformat()

        return stats

    def estimate_storage_size(self) -> int:
        """Estimate storage size in bytes (rough)."""
        # Approximate: 20 bytes per point (timestamp + value + quality + overhead)
        total_points = sum(
            self._store.get_count(tag)
            for tag in self._store.get_tags()
        )
        return total_points * 20
