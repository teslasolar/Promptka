"""
Alarm Model - ISA-18.2 compliant alarm entity.

Alarm lifecycle:
  NORMAL → UNACK_ALARM → ACK_ALARM → RTN_UNACK → NORMAL

Each alarm has:
- Unique ID
- Associated tag
- Type (HI, HIHI, LO, LOLO, DEV, ROG)
- Priority (1-4 per ISA-18.2)
- State (lifecycle position)
- Timestamps for each state transition
- Operator response documentation
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, IntEnum
from typing import Optional
from uuid import uuid4


class AlarmState(str, Enum):
    """ISA-18.2 alarm states."""
    NORMAL = "normal"
    UNACK_ALARM = "unack_alarm"  # Active, not acknowledged
    ACK_ALARM = "ack_alarm"  # Active, acknowledged
    RTN_UNACK = "rtn_unack"  # Returned to normal, not acknowledged
    SUPPRESSED = "suppressed"
    SHELVED = "shelved"


class AlarmType(str, Enum):
    """Alarm types."""
    HI = "hi"  # High limit
    HIHI = "hihi"  # High-high limit
    LO = "lo"  # Low limit
    LOLO = "lolo"  # Low-low limit
    DEV = "dev"  # Deviation
    ROG = "rog"  # Rate of change


class AlarmPriority(IntEnum):
    """
    ISA-18.2 alarm priorities.

    P1: Emergency - immediate action required, safety impact
    P2: High - prompt action required, <10 minutes
    P3: Medium - operator awareness needed, <1 hour
    P4: Low - logging/information, end of shift
    """
    EMERGENCY = 1
    HIGH = 2
    MEDIUM = 3
    LOW = 4


@dataclass
class Alarm:
    """
    ISA-18.2 compliant alarm entity.

    Represents a single alarm instance with full lifecycle tracking.
    """

    # Identity
    id: str = field(default_factory=lambda: str(uuid4()))
    tag_path: str = ""
    alarm_type: AlarmType = AlarmType.HI
    priority: AlarmPriority = AlarmPriority.MEDIUM

    # Configuration
    setpoint: float = 0.0
    deadband: float = 0.0
    delay_ms: int = 0

    # Documentation (ISA-18.2 requires these)
    message: str = ""
    consequence: str = ""
    response: str = ""

    # State
    state: AlarmState = AlarmState.NORMAL
    current_value: Optional[float] = None

    # Timestamps
    timestamp_in: Optional[datetime] = None
    timestamp_ack: Optional[datetime] = None
    timestamp_out: Optional[datetime] = None

    # Operator
    ack_user: str = ""
    ack_comment: str = ""

    # Suppression
    shelved: bool = False
    shelved_until: Optional[datetime] = None
    shelved_by: str = ""
    suppressed: bool = False
    suppressed_reason: str = ""

    @property
    def is_active(self) -> bool:
        """Alarm is in active state."""
        return self.state in (AlarmState.UNACK_ALARM, AlarmState.ACK_ALARM)

    @property
    def is_unacknowledged(self) -> bool:
        """Alarm needs acknowledgment."""
        return self.state in (AlarmState.UNACK_ALARM, AlarmState.RTN_UNACK)

    @property
    def duration_seconds(self) -> Optional[float]:
        """Duration of alarm condition."""
        if self.timestamp_in:
            end = self.timestamp_out or datetime.utcnow()
            return (end - self.timestamp_in).total_seconds()
        return None

    def activate(self, value: float) -> bool:
        """Transition to active alarm state."""
        if self.state == AlarmState.NORMAL:
            self.state = AlarmState.UNACK_ALARM
            self.timestamp_in = datetime.utcnow()
            self.current_value = value
            return True
        return False

    def acknowledge(self, user: str, comment: str = "") -> bool:
        """Acknowledge the alarm."""
        if self.state == AlarmState.UNACK_ALARM:
            self.state = AlarmState.ACK_ALARM
            self.timestamp_ack = datetime.utcnow()
            self.ack_user = user
            self.ack_comment = comment
            return True
        elif self.state == AlarmState.RTN_UNACK:
            self.state = AlarmState.NORMAL
            self.timestamp_ack = datetime.utcnow()
            self.ack_user = user
            self.ack_comment = comment
            return True
        return False

    def clear(self, value: float) -> bool:
        """Clear (return to normal) the alarm condition."""
        if self.state == AlarmState.UNACK_ALARM:
            self.state = AlarmState.RTN_UNACK
            self.timestamp_out = datetime.utcnow()
            self.current_value = value
            return True
        elif self.state == AlarmState.ACK_ALARM:
            self.state = AlarmState.NORMAL
            self.timestamp_out = datetime.utcnow()
            self.current_value = value
            return True
        return False

    def shelve(self, user: str, duration_hours: float = 8.0) -> bool:
        """Shelve the alarm temporarily."""
        if not self.shelved:
            self.shelved = True
            self.shelved_by = user
            self.shelved_until = datetime.utcnow()
            return True
        return False

    def unshelve(self) -> bool:
        """Unshelve the alarm."""
        if self.shelved:
            self.shelved = False
            self.shelved_by = ""
            self.shelved_until = None
            return True
        return False

    def suppress(self, reason: str) -> None:
        """Suppress the alarm (design suppression)."""
        self.suppressed = True
        self.suppressed_reason = reason

    def unsuppress(self) -> None:
        """Remove suppression."""
        self.suppressed = False
        self.suppressed_reason = ""

    def reset(self) -> None:
        """Reset alarm to normal state."""
        self.state = AlarmState.NORMAL
        self.timestamp_in = None
        self.timestamp_ack = None
        self.timestamp_out = None
        self.ack_user = ""
        self.ack_comment = ""
        self.current_value = None

    def to_dict(self) -> dict:
        """Serialize alarm for API/storage."""
        return {
            "id": self.id,
            "tag": self.tag_path,
            "type": self.alarm_type.value,
            "priority": self.priority.value,
            "state": self.state.value,
            "setpoint": self.setpoint,
            "deadband": self.deadband,
            "delay_ms": self.delay_ms,
            "message": self.message,
            "consequence": self.consequence,
            "response": self.response,
            "current_value": self.current_value,
            "timestamp_in": self.timestamp_in.isoformat() if self.timestamp_in else None,
            "timestamp_ack": self.timestamp_ack.isoformat() if self.timestamp_ack else None,
            "timestamp_out": self.timestamp_out.isoformat() if self.timestamp_out else None,
            "ack_user": self.ack_user,
            "shelved": self.shelved,
            "suppressed": self.suppressed,
            "is_active": self.is_active,
            "duration_seconds": self.duration_seconds,
        }
