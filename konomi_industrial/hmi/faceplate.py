"""
Faceplate - Unit control interface.

ISA-101 faceplate provides:
- Process value display
- Setpoint entry
- Mode selection (Auto/Manual)
- Command buttons (Start/Stop)
- Status indicators
- Alarm status
- Trend access
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    from konomi_industrial.equipment.model import Equipment
    from konomi_industrial.tags.tagdb import TagDB


@dataclass
class DisplayField:
    """Process value display field."""
    name: str
    tag_path: str
    format: str = "%.2f"
    unit: str = ""
    label: str = ""


@dataclass
class EntryField:
    """Setpoint entry field."""
    name: str
    tag_path: str
    min_value: float = 0.0
    max_value: float = 100.0
    step: float = 1.0
    unit: str = ""
    label: str = ""


@dataclass
class CommandButton:
    """Command button."""
    name: str
    command: str
    label: str = ""
    confirm: bool = False
    enabled_states: list[str] = field(default_factory=list)


@dataclass
class Faceplate:
    """
    ISA-101 compliant faceplate.

    Standard interface for unit control.
    """

    equipment_path: str
    name: str = ""

    # Display fields (PVs)
    pv_display: list[DisplayField] = field(default_factory=list)

    # Entry fields (SPs)
    sp_entry: list[EntryField] = field(default_factory=list)

    # Commands
    commands: list[CommandButton] = field(default_factory=lambda: [
        CommandButton("start", "start", "Start", enabled_states=["idle", "stopped"]),
        CommandButton("stop", "stop", "Stop", enabled_states=["execute", "running"]),
        CommandButton("hold", "hold", "Hold", enabled_states=["execute"]),
        CommandButton("reset", "reset", "Reset", enabled_states=["complete", "aborted"]),
    ])

    # Mode selection
    modes: list[str] = field(default_factory=lambda: ["auto", "manual", "maint"])

    # Navigation
    parent_view: str = ""
    child_views: list[str] = field(default_factory=list)
    trend_view: str = ""

    # Runtime
    _equipment: Optional[Equipment] = None
    _tagdb: Optional[TagDB] = None

    def bind(self, equipment: Equipment, tagdb: TagDB) -> None:
        """Bind faceplate to equipment and tags."""
        self._equipment = equipment
        self._tagdb = tagdb
        self.name = equipment.name

    @property
    def state(self) -> str:
        """Get current equipment state."""
        if self._equipment:
            return self._equipment.state.value
        return "unknown"

    @property
    def mode(self) -> str:
        """Get current operating mode."""
        if self._equipment:
            return self._equipment.mode.value
        return "unknown"

    def get_pv(self, name: str) -> dict:
        """Get process value by name."""
        for display in self.pv_display:
            if display.name == name:
                if self._tagdb:
                    tag = self._tagdb.get(display.tag_path)
                    if tag:
                        value = tag.value
                        formatted = display.format % value if value is not None else "--"
                        return {
                            "name": name,
                            "value": value,
                            "formatted": formatted,
                            "unit": display.unit,
                            "quality": tag.quality.value,
                        }
        return {"name": name, "value": None, "formatted": "--", "unit": "", "quality": "bad"}

    def get_sp(self, name: str) -> dict:
        """Get setpoint by name."""
        for entry in self.sp_entry:
            if entry.name == name:
                if self._tagdb:
                    tag = self._tagdb.get(entry.tag_path)
                    if tag:
                        return {
                            "name": name,
                            "value": tag.value,
                            "min": entry.min_value,
                            "max": entry.max_value,
                            "step": entry.step,
                            "unit": entry.unit,
                        }
        return {"name": name, "value": None, "min": 0, "max": 100, "step": 1, "unit": ""}

    def set_sp(self, name: str, value: float) -> bool:
        """Set a setpoint value."""
        for entry in self.sp_entry:
            if entry.name == name:
                if self._tagdb:
                    # Validate range
                    if value < entry.min_value or value > entry.max_value:
                        return False
                    return self._tagdb.set(entry.tag_path, value)
        return False

    def get_available_commands(self) -> list[dict]:
        """Get available commands based on current state."""
        state = self.state
        available = []

        for cmd in self.commands:
            enabled = not cmd.enabled_states or state in cmd.enabled_states
            available.append({
                "name": cmd.name,
                "command": cmd.command,
                "label": cmd.label,
                "enabled": enabled,
                "confirm": cmd.confirm,
            })

        return available

    async def execute_command(self, command: str) -> dict:
        """Execute a command on the equipment."""
        if not self._equipment:
            return {"success": False, "message": "No equipment bound"}

        # Check if command is allowed in current state
        cmd_def = next((c for c in self.commands if c.command == command), None)
        if cmd_def and cmd_def.enabled_states:
            if self.state not in cmd_def.enabled_states:
                return {
                    "success": False,
                    "message": f"Command {command} not allowed in state {self.state}",
                }

        # Execute command
        try:
            if command == "start":
                success = await self._equipment.start()
            elif command == "stop":
                success = await self._equipment.stop()
            elif command == "hold":
                success = await self._equipment.hold()
            elif command == "unhold":
                success = await self._equipment.unhold()
            elif command == "reset":
                success = await self._equipment.reset()
            elif command == "abort":
                success = await self._equipment.abort()
            else:
                return {"success": False, "message": f"Unknown command: {command}"}

            return {
                "success": success,
                "message": f"{command} {'executed' if success else 'failed'}",
                "new_state": self.state,
            }
        except Exception as e:
            return {"success": False, "message": str(e)}

    def set_mode(self, mode: str) -> bool:
        """Set operating mode."""
        if mode not in self.modes:
            return False
        if self._equipment:
            from konomi_industrial.equipment.model import OperatingMode
            return self._equipment.set_mode(OperatingMode(mode))
        return False

    def get_alarm_status(self) -> dict:
        """Get alarm status for this equipment."""
        # Would integrate with AlarmManager
        return {
            "has_alarms": False,
            "unacknowledged": 0,
            "highest_priority": None,
        }

    def to_dict(self) -> dict:
        """Serialize faceplate for client."""
        return {
            "equipment_path": self.equipment_path,
            "name": self.name,
            "state": self.state,
            "mode": self.mode,
            "pv_display": [
                self.get_pv(d.name) for d in self.pv_display
            ],
            "sp_entry": [
                self.get_sp(e.name) for e in self.sp_entry
            ],
            "commands": self.get_available_commands(),
            "modes": self.modes,
            "current_mode": self.mode,
            "alarms": self.get_alarm_status(),
            "navigation": {
                "parent": self.parent_view,
                "children": self.child_views,
                "trend": self.trend_view,
            },
        }
