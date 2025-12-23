"""
Alarm Manager - ISA-18.2 alarm lifecycle management.

Responsibilities:
- Alarm detection and activation
- State machine management
- Acknowledgment handling
- Shelving and suppression
- Alarm history logging
- Rationalization support
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Callable, Optional

from konomi_industrial.alarms.model import (
    Alarm,
    AlarmState,
    AlarmType,
    AlarmPriority,
)

if TYPE_CHECKING:
    from konomi_industrial.tags.tagdb import TagDB, Tag

log = logging.getLogger(__name__)


@dataclass
class AlarmEvent:
    """Alarm event for history logging."""
    alarm_id: str
    tag_path: str
    event_type: str  # activate, ack, clear, shelve, unshelve
    timestamp: datetime
    user: str = ""
    value: Optional[float] = None
    old_state: str = ""
    new_state: str = ""


class AlarmManager:
    """
    ISA-18.2 Alarm Manager.

    Manages alarm lifecycle, detection, and history.
    """

    def __init__(self) -> None:
        self._alarms: dict[str, Alarm] = {}  # id -> Alarm
        self._by_tag: dict[str, list[Alarm]] = {}  # tag_path -> [Alarm]
        self._tagdb: Optional[TagDB] = None
        self._history: list[AlarmEvent] = []
        self._max_history: int = 10000
        self._running: bool = False
        self._scan_rate_ms: int = 500
        self._subscribers: list[Callable[[Alarm, str], None]] = []

    async def load(self, config: dict) -> None:
        """Load alarm configuration."""
        alarms_config = config.get("alarms", [])

        for alarm_cfg in alarms_config:
            alarm = self._create_alarm(alarm_cfg)
            self._alarms[alarm.id] = alarm

            if alarm.tag_path not in self._by_tag:
                self._by_tag[alarm.tag_path] = []
            self._by_tag[alarm.tag_path].append(alarm)

        log.info(f"AlarmManager loaded {len(self._alarms)} alarms")

    def _create_alarm(self, cfg: dict) -> Alarm:
        """Create alarm from configuration."""
        return Alarm(
            id=cfg.get("id", ""),
            tag_path=cfg["tag"],
            alarm_type=AlarmType(cfg.get("type", "hi")),
            priority=AlarmPriority(cfg.get("priority", 3)),
            setpoint=cfg.get("setpoint", 0.0),
            deadband=cfg.get("deadband", 0.0),
            delay_ms=cfg.get("delay_ms", 0),
            message=cfg.get("message", ""),
            consequence=cfg.get("consequence", ""),
            response=cfg.get("response", ""),
        )

    def bind_tags(self, tagdb: TagDB) -> None:
        """Bind to TagDB for value monitoring."""
        self._tagdb = tagdb

        # Subscribe to tag changes for alarm detection
        for tag_path in self._by_tag.keys():
            tagdb.subscribe(tag_path, self._on_tag_change)

    def _on_tag_change(self, tag: Tag) -> None:
        """Handle tag value change - check for alarm conditions."""
        alarms = self._by_tag.get(tag.path, [])
        for alarm in alarms:
            self._check_alarm(alarm, tag.value)

    def _check_alarm(self, alarm: Alarm, value: Any) -> None:
        """Check if alarm condition is met."""
        if value is None or alarm.suppressed or alarm.shelved:
            return

        try:
            val = float(value)
        except (ValueError, TypeError):
            return

        # Check limit based on alarm type
        in_alarm = False
        if alarm.alarm_type == AlarmType.HI:
            in_alarm = val >= alarm.setpoint
        elif alarm.alarm_type == AlarmType.HIHI:
            in_alarm = val >= alarm.setpoint
        elif alarm.alarm_type == AlarmType.LO:
            in_alarm = val <= alarm.setpoint
        elif alarm.alarm_type == AlarmType.LOLO:
            in_alarm = val <= alarm.setpoint

        # Apply deadband for return to normal
        if not in_alarm and alarm.is_active:
            if alarm.alarm_type in (AlarmType.HI, AlarmType.HIHI):
                in_alarm = val >= (alarm.setpoint - alarm.deadband)
            else:
                in_alarm = val <= (alarm.setpoint + alarm.deadband)

        # State transitions
        if in_alarm and not alarm.is_active:
            old_state = alarm.state
            if alarm.activate(val):
                self._log_event(alarm, "activate", val, old_state)
                self._notify(alarm, "activate")
        elif not in_alarm and alarm.is_active:
            old_state = alarm.state
            if alarm.clear(val):
                self._log_event(alarm, "clear", val, old_state)
                self._notify(alarm, "clear")

    def _log_event(
        self,
        alarm: Alarm,
        event_type: str,
        value: Optional[float] = None,
        old_state: Optional[AlarmState] = None,
    ) -> None:
        """Log alarm event to history."""
        event = AlarmEvent(
            alarm_id=alarm.id,
            tag_path=alarm.tag_path,
            event_type=event_type,
            timestamp=datetime.utcnow(),
            value=value,
            old_state=old_state.value if old_state else "",
            new_state=alarm.state.value,
        )
        self._history.append(event)

        # Trim history
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]

        log.info(
            f"Alarm {event_type}: {alarm.tag_path} "
            f"({alarm.alarm_type.value}) - {alarm.message}"
        )

    def _notify(self, alarm: Alarm, event_type: str) -> None:
        """Notify subscribers of alarm event."""
        for callback in self._subscribers:
            try:
                callback(alarm, event_type)
            except Exception as e:
                log.error(f"Alarm subscriber error: {e}")

    def subscribe(
        self,
        callback: Callable[[Alarm, str], None],
    ) -> Callable[[], None]:
        """Subscribe to alarm events."""
        self._subscribers.append(callback)
        return lambda: self._subscribers.remove(callback)

    # Public API
    def get(self, alarm_id: str) -> Optional[Alarm]:
        """Get alarm by ID."""
        return self._alarms.get(alarm_id)

    def get_by_tag(self, tag_path: str) -> list[Alarm]:
        """Get alarms for a tag."""
        return self._by_tag.get(tag_path, [])

    def get_active(self) -> list[Alarm]:
        """Get all active alarms."""
        return [a for a in self._alarms.values() if a.is_active]

    def get_unacknowledged(self) -> list[Alarm]:
        """Get all unacknowledged alarms."""
        return [a for a in self._alarms.values() if a.is_unacknowledged]

    def acknowledge(
        self,
        alarm_id: str,
        user: str,
        comment: str = "",
    ) -> bool:
        """Acknowledge an alarm."""
        alarm = self._alarms.get(alarm_id)
        if not alarm:
            return False

        old_state = alarm.state
        if alarm.acknowledge(user, comment):
            self._log_event(alarm, "ack", old_state=old_state)
            self._notify(alarm, "ack")
            return True
        return False

    def acknowledge_all(self, user: str) -> int:
        """Acknowledge all unacknowledged alarms."""
        count = 0
        for alarm in self.get_unacknowledged():
            if self.acknowledge(alarm.id, user):
                count += 1
        return count

    def shelve(
        self,
        alarm_id: str,
        user: str,
        duration_hours: float = 8.0,
    ) -> bool:
        """Shelve an alarm."""
        alarm = self._alarms.get(alarm_id)
        if not alarm:
            return False

        if alarm.shelve(user, duration_hours):
            self._log_event(alarm, "shelve")
            self._notify(alarm, "shelve")
            return True
        return False

    def unshelve(self, alarm_id: str) -> bool:
        """Unshelve an alarm."""
        alarm = self._alarms.get(alarm_id)
        if not alarm:
            return False

        if alarm.unshelve():
            self._log_event(alarm, "unshelve")
            self._notify(alarm, "unshelve")
            return True
        return False

    def get_history(
        self,
        tag_path: Optional[str] = None,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        limit: int = 100,
    ) -> list[dict]:
        """Query alarm history."""
        results = []

        for event in reversed(self._history):
            if tag_path and event.tag_path != tag_path:
                continue
            if start and event.timestamp < start:
                continue
            if end and event.timestamp > end:
                continue

            results.append({
                "alarm_id": event.alarm_id,
                "tag": event.tag_path,
                "event": event.event_type,
                "timestamp": event.timestamp.isoformat(),
                "user": event.user,
                "value": event.value,
                "old_state": event.old_state,
                "new_state": event.new_state,
            })

            if len(results) >= limit:
                break

        return results

    async def scan_loop(self) -> None:
        """Main alarm scanning loop."""
        self._running = True
        log.info("Alarm scan loop started")

        while self._running:
            try:
                # Check shelved alarms for expiration
                now = datetime.utcnow()
                for alarm in self._alarms.values():
                    if alarm.shelved and alarm.shelved_until:
                        if now >= alarm.shelved_until:
                            alarm.unshelve()
                            self._log_event(alarm, "unshelve_auto")

            except Exception as e:
                log.error(f"Alarm scan error: {e}")

            await asyncio.sleep(self._scan_rate_ms / 1000)

    def stop(self) -> None:
        """Stop the scan loop."""
        self._running = False

    def get_statistics(self) -> dict:
        """Get alarm statistics for rationalization."""
        total = len(self._alarms)
        active = len(self.get_active())
        unack = len(self.get_unacknowledged())
        shelved = len([a for a in self._alarms.values() if a.shelved])
        suppressed = len([a for a in self._alarms.values() if a.suppressed])

        # Priority distribution
        by_priority = {}
        for p in AlarmPriority:
            by_priority[p.name] = len(
                [a for a in self._alarms.values() if a.priority == p]
            )

        return {
            "total": total,
            "active": active,
            "unacknowledged": unack,
            "shelved": shelved,
            "suppressed": suppressed,
            "by_priority": by_priority,
            "history_size": len(self._history),
        }
