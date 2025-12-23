"""Tests for Equipment model and PackML state machine."""

import pytest

from konomi_industrial.equipment.model import (
    Equipment,
    EquipmentType,
    EquipmentTree,
    OperatingMode,
)
from konomi_industrial.equipment.state import (
    PackMLState,
    PackMLStateMachine,
    PackMLCommand,
)


class TestPackMLStateMachine:
    """Test PackML state machine."""

    def test_initial_state(self):
        """Test initial state is STOPPED."""
        sm = PackMLStateMachine()
        assert sm.state == PackMLState.STOPPED

    def test_reset_transition(self):
        """Test STOPPED -> RESETTING -> IDLE."""
        sm = PackMLStateMachine()

        # Reset from STOPPED
        assert sm.reset() is True
        assert sm.state == PackMLState.RESETTING

        # Tick to complete
        for _ in range(15):
            sm.tick()
        assert sm.state == PackMLState.IDLE

    def test_start_execute_cycle(self):
        """Test full start->execute->complete cycle."""
        sm = PackMLStateMachine()
        sm.force_state(PackMLState.IDLE)

        # Start
        assert sm.start() is True
        assert sm.state == PackMLState.STARTING

        # Tick to EXECUTE
        for _ in range(15):
            sm.tick()
        assert sm.state == PackMLState.EXECUTE

    def test_hold_cycle(self):
        """Test hold and unhold."""
        sm = PackMLStateMachine()
        sm.force_state(PackMLState.EXECUTE)

        # Hold
        assert sm.hold() is True
        assert sm.state == PackMLState.HOLDING

        # Tick to HELD
        for _ in range(15):
            sm.tick()
        assert sm.state == PackMLState.HELD

        # Unhold
        assert sm.unhold() is True
        assert sm.state == PackMLState.UNHOLDING

    def test_abort(self):
        """Test abort from any state."""
        sm = PackMLStateMachine()
        sm.force_state(PackMLState.EXECUTE)

        assert sm.abort() is True
        assert sm.state == PackMLState.ABORTING

    def test_invalid_transition(self):
        """Test invalid transitions fail."""
        sm = PackMLStateMachine()
        sm.force_state(PackMLState.STOPPED)

        # Can't start from STOPPED
        assert sm.start() is False
        assert sm.state == PackMLState.STOPPED

    def test_get_available_commands(self):
        """Test available commands for state."""
        sm = PackMLStateMachine()
        sm.force_state(PackMLState.IDLE)

        commands = sm.get_available_commands()
        assert PackMLCommand.START in commands
        assert PackMLCommand.STOP in commands


class TestEquipment:
    """Test Equipment entity."""

    def test_create_equipment(self):
        """Test equipment creation."""
        eq = Equipment(
            path="Plant/Area/Unit1",
            name="Reactor 1",
            equipment_type=EquipmentType.UNIT,
        )

        assert eq.path == "Plant/Area/Unit1"
        assert eq.name == "Reactor 1"
        assert eq.equipment_type == EquipmentType.UNIT
        assert eq.state == PackMLState.STOPPED

    @pytest.mark.asyncio
    async def test_equipment_commands(self):
        """Test equipment commands."""
        eq = Equipment(path="Test/Unit", name="Test")
        eq.state_machine.force_state(PackMLState.IDLE)

        # Start
        result = await eq.start()
        assert result is True
        assert eq.state == PackMLState.STARTING

    def test_mode_change(self):
        """Test mode changes."""
        eq = Equipment(path="Test/Unit", name="Test")
        eq.state_machine.force_state(PackMLState.IDLE)

        assert eq.set_mode(OperatingMode.MANUAL) is True
        assert eq.mode == OperatingMode.MANUAL

    def test_hierarchy(self):
        """Test parent/child relationships."""
        parent = Equipment(path="Plant/Area", name="Area")
        child = Equipment(path="Plant/Area/Unit1", name="Unit1")

        parent.add_child(child)

        assert child.parent == parent
        assert child in parent.children


class TestEquipmentTree:
    """Test EquipmentTree."""

    @pytest.mark.asyncio
    async def test_load_equipment(self):
        """Test loading equipment from config."""
        tree = EquipmentTree()
        await tree.load({
            "equipment": [
                {"path": "Plant/Area", "name": "Area", "type": "area"},
                {"path": "Plant/Area/Unit1", "name": "Unit 1", "type": "unit", "parent": "Plant/Area"},
            ]
        })

        assert len(tree) == 2
        assert tree.get("Plant/Area/Unit1") is not None

    @pytest.mark.asyncio
    async def test_query_equipment(self):
        """Test equipment queries."""
        tree = EquipmentTree()
        await tree.load({
            "equipment": [
                {"path": "Unit1", "type": "unit"},
                {"path": "Unit2", "type": "unit"},
                {"path": "EM1", "type": "em"},
            ]
        })

        units = tree.query(equipment_type=EquipmentType.UNIT)
        assert len(units) == 2
