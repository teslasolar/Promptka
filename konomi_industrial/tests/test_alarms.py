"""Tests for Alarm model and manager."""

import pytest
from datetime import datetime

from konomi_industrial.alarms.model import (
    Alarm,
    AlarmState,
    AlarmType,
    AlarmPriority,
)
from konomi_industrial.alarms.manager import AlarmManager


class TestAlarm:
    """Test Alarm entity."""

    def test_create_alarm(self):
        """Test alarm creation."""
        alarm = Alarm(
            id="alarm_001",
            tag_path="Tank1/Level/PV",
            alarm_type=AlarmType.HI,
            priority=AlarmPriority.HIGH,
            setpoint=90.0,
            message="Tank level high",
        )

        assert alarm.id == "alarm_001"
        assert alarm.alarm_type == AlarmType.HI
        assert alarm.priority == AlarmPriority.HIGH
        assert alarm.state == AlarmState.NORMAL

    def test_alarm_lifecycle(self):
        """Test alarm state transitions."""
        alarm = Alarm(
            id="test",
            tag_path="Test/Tag",
            alarm_type=AlarmType.HI,
            setpoint=80.0,
        )

        # Activate
        result = alarm.activate(85.0)
        assert result is True
        assert alarm.state == AlarmState.UNACK_ALARM
        assert alarm.is_active is True
        assert alarm.is_unacknowledged is True

        # Acknowledge
        result = alarm.acknowledge("operator1", "Noted")
        assert result is True
        assert alarm.state == AlarmState.ACK_ALARM
        assert alarm.ack_user == "operator1"

        # Clear
        result = alarm.clear(75.0)
        assert result is True
        assert alarm.state == AlarmState.NORMAL
        assert alarm.is_active is False

    def test_alarm_shelve(self):
        """Test alarm shelving."""
        alarm = Alarm(id="test", tag_path="Test/Tag")

        result = alarm.shelve("maint_user", 4.0)
        assert result is True
        assert alarm.shelved is True
        assert alarm.shelved_by == "maint_user"

        result = alarm.unshelve()
        assert result is True
        assert alarm.shelved is False


class TestAlarmManager:
    """Test AlarmManager."""

    @pytest.mark.asyncio
    async def test_load_alarms(self):
        """Test loading alarms from config."""
        manager = AlarmManager()
        await manager.load({
            "alarms": [
                {
                    "tag": "Tank1/Level/PV",
                    "type": "hi",
                    "priority": 2,
                    "setpoint": 90.0,
                    "message": "High level",
                },
                {
                    "tag": "Tank1/Level/PV",
                    "type": "hihi",
                    "priority": 1,
                    "setpoint": 95.0,
                    "message": "Very high level",
                },
            ]
        })

        alarms = manager.get_by_tag("Tank1/Level/PV")
        assert len(alarms) == 2

    def test_acknowledge_alarm(self):
        """Test alarm acknowledgment via manager."""
        manager = AlarmManager()
        alarm = Alarm(
            id="test_alarm",
            tag_path="Test/Tag",
            alarm_type=AlarmType.HI,
        )
        alarm.activate(100.0)
        manager._alarms[alarm.id] = alarm

        result = manager.acknowledge("test_alarm", "operator")
        assert result is True
        assert alarm.state == AlarmState.ACK_ALARM

    def test_get_active_alarms(self):
        """Test getting active alarms."""
        manager = AlarmManager()

        # Create some alarms
        for i in range(3):
            alarm = Alarm(id=f"alarm_{i}", tag_path=f"Tag{i}")
            manager._alarms[alarm.id] = alarm

        # Activate one
        manager._alarms["alarm_0"].activate(100.0)

        active = manager.get_active()
        assert len(active) == 1
        assert active[0].id == "alarm_0"

    def test_alarm_statistics(self):
        """Test alarm statistics."""
        manager = AlarmManager()

        for i, priority in enumerate([1, 2, 2, 3, 3, 3, 4]):
            alarm = Alarm(
                id=f"alarm_{i}",
                tag_path=f"Tag{i}",
                priority=AlarmPriority(priority),
            )
            manager._alarms[alarm.id] = alarm

        stats = manager.get_statistics()
        assert stats["total"] == 7
        assert stats["by_priority"]["EMERGENCY"] == 1
        assert stats["by_priority"]["HIGH"] == 2
        assert stats["by_priority"]["MEDIUM"] == 3
        assert stats["by_priority"]["LOW"] == 1
