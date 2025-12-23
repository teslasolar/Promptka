"""
Equipment Model - S88 hierarchy with PackML state.

Equipment hierarchy:
  Enterprise/Site/Area/ProcessCell/Unit/EquipmentModule/ControlModule

Each equipment entity has:
- Unique path identifier
- Type (unit, em, cm)
- PackML state machine
- Operating mode (auto, manual, maint)
- Commands (start, stop, hold, abort, reset)
- Tag bindings (sp, pv, cmd, sts)
- Children and parent references
- Associated procedures
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Any, Callable, Optional
from uuid import uuid4

from konomi_industrial.equipment.state import PackMLState, PackMLStateMachine
from konomi_industrial.equipment.commands import CommandHandler

if TYPE_CHECKING:
    from konomi_industrial.tags.tagdb import TagDB, Tag

log = logging.getLogger(__name__)


class EquipmentType(str, Enum):
    """Equipment type classification (S88)."""
    ENTERPRISE = "enterprise"
    SITE = "site"
    AREA = "area"
    PROCESS_CELL = "process_cell"
    UNIT = "unit"
    EQUIPMENT_MODULE = "em"
    CONTROL_MODULE = "cm"


class OperatingMode(str, Enum):
    """Equipment operating mode."""
    AUTO = "auto"
    MANUAL = "manual"
    MAINTENANCE = "maint"


@dataclass
class EquipmentTags:
    """Tag bindings for equipment."""
    sp: dict[str, str] = field(default_factory=dict)  # Setpoints
    pv: dict[str, str] = field(default_factory=dict)  # Process values
    cmd: dict[str, str] = field(default_factory=dict)  # Commands
    sts: dict[str, str] = field(default_factory=dict)  # Status


@dataclass
class Equipment:
    """
    Equipment entity per ISA-88/PackML.

    Represents any level of the equipment hierarchy from
    enterprise down to control module.
    """

    path: str
    name: str
    equipment_type: EquipmentType = EquipmentType.UNIT
    mode: OperatingMode = OperatingMode.AUTO

    # PackML state machine
    state_machine: PackMLStateMachine = field(
        default_factory=PackMLStateMachine
    )

    # Tag bindings
    tags: EquipmentTags = field(default_factory=EquipmentTags)

    # Hierarchy
    parent: Optional[Equipment] = field(default=None, repr=False)
    children: list[Equipment] = field(default_factory=list)

    # Procedures/phases that can run on this equipment
    procedures: list[str] = field(default_factory=list)

    # Command handler
    _command_handler: Optional[CommandHandler] = field(
        default=None, repr=False
    )

    # Internal
    _id: str = field(default_factory=lambda: str(uuid4()))
    _tagdb: Optional[TagDB] = field(default=None, repr=False)

    @property
    def state(self) -> PackMLState:
        """Current PackML state."""
        return self.state_machine.state

    @property
    def is_running(self) -> bool:
        """Check if equipment is in Execute state."""
        return self.state == PackMLState.EXECUTE

    @property
    def is_idle(self) -> bool:
        """Check if equipment is ready to start."""
        return self.state in (PackMLState.IDLE, PackMLState.COMPLETE)

    @property
    def is_faulted(self) -> bool:
        """Check if equipment is in fault state."""
        return self.state in (PackMLState.ABORTED, PackMLState.ABORTING)

    def bind_tags(self, tagdb: TagDB) -> None:
        """Bind to TagDB for tag access."""
        self._tagdb = tagdb

    def get_tag_value(self, category: str, name: str) -> Any:
        """Get tag value by category (sp, pv, cmd, sts) and name."""
        if not self._tagdb:
            return None

        tag_map = getattr(self.tags, category, {})
        tag_path = tag_map.get(name)
        if tag_path:
            tag = self._tagdb.get(tag_path)
            return tag.value if tag else None
        return None

    def set_tag_value(self, category: str, name: str, value: Any) -> bool:
        """Set tag value by category and name."""
        if not self._tagdb:
            return False

        tag_map = getattr(self.tags, category, {})
        tag_path = tag_map.get(name)
        if tag_path:
            return self._tagdb.set(tag_path, value)
        return False

    # Commands
    async def start(self) -> bool:
        """Execute start command."""
        if self.mode != OperatingMode.AUTO:
            log.warning(f"{self.path}: Cannot start - not in AUTO mode")
            return False
        return self.state_machine.start()

    async def stop(self) -> bool:
        """Execute stop command."""
        return self.state_machine.stop()

    async def hold(self) -> bool:
        """Execute hold command."""
        return self.state_machine.hold()

    async def unhold(self) -> bool:
        """Execute unhold command."""
        return self.state_machine.unhold()

    async def abort(self) -> bool:
        """Execute abort command."""
        return self.state_machine.abort()

    async def reset(self) -> bool:
        """Execute reset command."""
        return self.state_machine.reset()

    async def clear(self) -> bool:
        """Execute clear command (from ABORTED)."""
        return self.state_machine.clear()

    def set_mode(self, mode: OperatingMode) -> bool:
        """Change operating mode."""
        if self.is_running:
            log.warning(f"{self.path}: Cannot change mode while running")
            return False
        self.mode = mode
        log.info(f"{self.path}: Mode changed to {mode.value}")
        return True

    def add_child(self, child: Equipment) -> None:
        """Add child equipment."""
        child.parent = self
        self.children.append(child)

    def find_child(self, path: str) -> Optional[Equipment]:
        """Find child by path."""
        for child in self.children:
            if child.path == path:
                return child
            found = child.find_child(path)
            if found:
                return found
        return None

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "id": self._id,
            "path": self.path,
            "name": self.name,
            "type": self.equipment_type.value,
            "state": self.state.value,
            "mode": self.mode.value,
            "tags": {
                "sp": self.tags.sp,
                "pv": self.tags.pv,
                "cmd": self.tags.cmd,
                "sts": self.tags.sts,
            },
            "children": [c.path for c in self.children],
            "procedures": self.procedures,
        }


class EquipmentTree:
    """
    Equipment hierarchy tree.

    Manages the complete equipment model from enterprise to control modules.
    """

    def __init__(self) -> None:
        self._root: Optional[Equipment] = None
        self._by_path: dict[str, Equipment] = {}
        self._tagdb: Optional[TagDB] = None
        self._running: bool = False

    async def load(self, config: dict) -> None:
        """Load equipment tree from configuration."""
        equipment_list = config.get("equipment", [])

        for eq_cfg in equipment_list:
            equipment = self._create_equipment(eq_cfg)
            self._by_path[equipment.path] = equipment

            # Set parent reference
            parent_path = eq_cfg.get("parent")
            if parent_path and parent_path in self._by_path:
                parent = self._by_path[parent_path]
                parent.add_child(equipment)
            elif not self._root:
                self._root = equipment

        log.info(f"EquipmentTree loaded {len(self._by_path)} items")

    def _create_equipment(self, cfg: dict) -> Equipment:
        """Create equipment from configuration."""
        tags_cfg = cfg.get("tags", {})

        return Equipment(
            path=cfg["path"],
            name=cfg.get("name", cfg["path"].split("/")[-1]),
            equipment_type=EquipmentType(cfg.get("type", "unit")),
            mode=OperatingMode(cfg.get("mode", "auto")),
            tags=EquipmentTags(
                sp=tags_cfg.get("sp", {}),
                pv=tags_cfg.get("pv", {}),
                cmd=tags_cfg.get("cmd", {}),
                sts=tags_cfg.get("sts", {}),
            ),
            procedures=cfg.get("procedures", []),
        )

    def bind_tags(self, tagdb: TagDB) -> None:
        """Bind all equipment to TagDB."""
        self._tagdb = tagdb
        for equipment in self._by_path.values():
            equipment.bind_tags(tagdb)

    def init_state_machines(self) -> None:
        """Initialize all PackML state machines."""
        for equipment in self._by_path.values():
            equipment.state_machine.reset()
        log.info("PackML state machines initialized")

    def get(self, path: str) -> Optional[Equipment]:
        """Get equipment by path."""
        return self._by_path.get(path)

    def query(
        self,
        equipment_type: Optional[EquipmentType] = None,
        state: Optional[PackMLState] = None,
        pattern: Optional[str] = None,
    ) -> list[Equipment]:
        """Query equipment by criteria."""
        results = []
        for eq in self._by_path.values():
            if equipment_type and eq.equipment_type != equipment_type:
                continue
            if state and eq.state != state:
                continue
            if pattern and pattern not in eq.path:
                continue
            results.append(eq)
        return results

    def list_units(self) -> list[Equipment]:
        """List all units (main executable equipment)."""
        return self.query(equipment_type=EquipmentType.UNIT)

    def get_tree(self) -> Optional[Equipment]:
        """Get root of equipment tree."""
        return self._root

    async def state_loop(self) -> None:
        """Main state machine update loop."""
        self._running = True
        log.info("Equipment state loop started")

        while self._running:
            for equipment in self._by_path.values():
                try:
                    # Process state machine transitions
                    equipment.state_machine.tick()
                except Exception as e:
                    log.error(f"State loop error for {equipment.path}: {e}")

            await asyncio.sleep(0.1)  # 100ms tick

    def stop(self) -> None:
        """Stop the state loop."""
        self._running = False

    def __len__(self) -> int:
        return len(self._by_path)

    def __iter__(self):
        return iter(self._by_path.values())
