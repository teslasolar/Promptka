"""
Alarm Rationalization - ISA-18.2 alarm review tools.

Supports:
- Alarm flood detection
- Chattering alarm detection
- Stale alarm identification
- Priority distribution analysis
- Documentation completeness checks
"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from konomi_industrial.alarms.manager import AlarmManager, AlarmEvent
    from konomi_industrial.alarms.model import Alarm

log = logging.getLogger(__name__)


@dataclass
class RationalizationIssue:
    """Identified rationalization issue."""
    issue_type: str
    severity: str  # high, medium, low
    alarm_id: str
    tag_path: str
    description: str
    recommendation: str


class AlarmRationalizer:
    """
    Alarm rationalization analysis tools.

    Per ISA-18.2, alarms should be:
    - Unique
    - Time-sensitive
    - Consequential
    - Actionable
    - Properly prioritized
    """

    def __init__(self, manager: AlarmManager) -> None:
        self._manager = manager

    def analyze(self) -> list[RationalizationIssue]:
        """Run full rationalization analysis."""
        issues = []

        issues.extend(self._check_documentation())
        issues.extend(self._check_chattering())
        issues.extend(self._check_floods())
        issues.extend(self._check_priority_distribution())
        issues.extend(self._check_stale())

        return issues

    def _check_documentation(self) -> list[RationalizationIssue]:
        """Check for incomplete alarm documentation."""
        issues = []

        for alarm in self._manager._alarms.values():
            missing = []
            if not alarm.message:
                missing.append("message")
            if not alarm.consequence:
                missing.append("consequence")
            if not alarm.response:
                missing.append("response")

            if missing:
                issues.append(RationalizationIssue(
                    issue_type="incomplete_documentation",
                    severity="medium",
                    alarm_id=alarm.id,
                    tag_path=alarm.tag_path,
                    description=f"Missing: {', '.join(missing)}",
                    recommendation="Complete alarm documentation per ISA-18.2",
                ))

        return issues

    def _check_chattering(
        self,
        window_hours: float = 24,
        threshold: int = 10,
    ) -> list[RationalizationIssue]:
        """Detect chattering alarms (frequent on/off)."""
        issues = []
        cutoff = datetime.utcnow() - timedelta(hours=window_hours)

        # Count activations per alarm
        activation_counts: Counter = Counter()
        for event in self._manager._history:
            if event.timestamp < cutoff:
                continue
            if event.event_type == "activate":
                activation_counts[event.alarm_id] += 1

        for alarm_id, count in activation_counts.items():
            if count >= threshold:
                alarm = self._manager.get(alarm_id)
                if alarm:
                    issues.append(RationalizationIssue(
                        issue_type="chattering",
                        severity="high",
                        alarm_id=alarm_id,
                        tag_path=alarm.tag_path,
                        description=f"{count} activations in {window_hours}h",
                        recommendation="Increase deadband or review setpoint",
                    ))

        return issues

    def _check_floods(
        self,
        window_minutes: float = 10,
        threshold: int = 10,
    ) -> list[RationalizationIssue]:
        """Detect alarm floods (many alarms in short time)."""
        issues = []

        # Group activations by time window
        cutoff = datetime.utcnow() - timedelta(hours=24)
        windows: dict[str, list] = {}

        for event in self._manager._history:
            if event.timestamp < cutoff:
                continue
            if event.event_type == "activate":
                # Round to window
                window_key = event.timestamp.strftime("%Y-%m-%d %H:%M")
                if window_key not in windows:
                    windows[window_key] = []
                windows[window_key].append(event)

        for window_key, events in windows.items():
            if len(events) >= threshold:
                issues.append(RationalizationIssue(
                    issue_type="flood",
                    severity="high",
                    alarm_id="multiple",
                    tag_path="multiple",
                    description=f"{len(events)} alarms at {window_key}",
                    recommendation="Review consequential alarm relationships",
                ))

        return issues

    def _check_priority_distribution(self) -> list[RationalizationIssue]:
        """Check for unhealthy priority distribution."""
        issues = []
        stats = self._manager.get_statistics()
        total = stats["total"]

        if total == 0:
            return issues

        by_priority = stats["by_priority"]

        # P1 should be <5% of alarms
        p1_pct = by_priority.get("EMERGENCY", 0) / total * 100
        if p1_pct > 5:
            issues.append(RationalizationIssue(
                issue_type="priority_imbalance",
                severity="medium",
                alarm_id="system",
                tag_path="system",
                description=f"P1 alarms at {p1_pct:.1f}% (target <5%)",
                recommendation="Review P1 alarm classification",
            ))

        # P4 should be <10% of alarms
        p4_pct = by_priority.get("LOW", 0) / total * 100
        if p4_pct > 10:
            issues.append(RationalizationIssue(
                issue_type="too_many_low_priority",
                severity="low",
                alarm_id="system",
                tag_path="system",
                description=f"P4 alarms at {p4_pct:.1f}% (target <10%)",
                recommendation="Consider removing P4 alarms or upgrading priority",
            ))

        return issues

    def _check_stale(
        self,
        days_inactive: int = 90,
    ) -> list[RationalizationIssue]:
        """Identify stale alarms that never activate."""
        issues = []
        cutoff = datetime.utcnow() - timedelta(days=days_inactive)

        # Find alarms with no recent activity
        active_alarms = set()
        for event in self._manager._history:
            if event.timestamp >= cutoff:
                active_alarms.add(event.alarm_id)

        for alarm in self._manager._alarms.values():
            if alarm.id not in active_alarms:
                issues.append(RationalizationIssue(
                    issue_type="stale",
                    severity="low",
                    alarm_id=alarm.id,
                    tag_path=alarm.tag_path,
                    description=f"No activity in {days_inactive} days",
                    recommendation="Verify alarm is still needed",
                ))

        return issues

    def generate_report(self) -> str:
        """Generate rationalization report."""
        issues = self.analyze()
        stats = self._manager.get_statistics()

        lines = [
            "=" * 60,
            "ALARM RATIONALIZATION REPORT",
            f"Generated: {datetime.utcnow().isoformat()}",
            "=" * 60,
            "",
            "STATISTICS",
            "-" * 40,
            f"Total alarms: {stats['total']}",
            f"Active: {stats['active']}",
            f"Unacknowledged: {stats['unacknowledged']}",
            f"Shelved: {stats['shelved']}",
            f"Suppressed: {stats['suppressed']}",
            "",
            "PRIORITY DISTRIBUTION",
            "-" * 40,
        ]

        for priority, count in stats["by_priority"].items():
            pct = count / stats["total"] * 100 if stats["total"] > 0 else 0
            lines.append(f"  {priority}: {count} ({pct:.1f}%)")

        lines.extend([
            "",
            f"ISSUES FOUND: {len(issues)}",
            "-" * 40,
        ])

        by_severity = {"high": [], "medium": [], "low": []}
        for issue in issues:
            by_severity[issue.severity].append(issue)

        for severity in ["high", "medium", "low"]:
            if by_severity[severity]:
                lines.append(f"\n{severity.upper()} ({len(by_severity[severity])})")
                for issue in by_severity[severity][:10]:  # Top 10
                    lines.append(
                        f"  [{issue.issue_type}] {issue.tag_path}: {issue.description}"
                    )

        lines.extend(["", "=" * 60])
        return "\n".join(lines)
