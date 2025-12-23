"""
Alarms Module (ζ) - ISA-18.2 Alarm Management.

LIFECYCLE:
  NORMAL → UNACK_ALARM → ACK_ALARM → RTN_UNACK → NORMAL
            (active)      (active)    (cleared)

PRIORITY (ISA-18.2):
  P1: Emergency - immediate action, safety
  P2: High - prompt action, <10min
  P3: Medium - awareness, <1hr
  P4: Low - logging, shift-end

ALARM_ENTITY:
  id, tag, type (hi|hihi|lo|lolo|dev|rog), priority (1-4),
  state, setpoint, deadband, delay_ms, message, consequence, response,
  timestamps, ack_user, shelved, suppressed
"""

from konomi_industrial.alarms.manager import AlarmManager
from konomi_industrial.alarms.model import Alarm, AlarmState, AlarmType, AlarmPriority

__all__ = [
    "AlarmManager",
    "Alarm",
    "AlarmState",
    "AlarmType",
    "AlarmPriority",
]
