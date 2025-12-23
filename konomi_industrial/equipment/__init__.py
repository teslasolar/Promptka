"""
Equipment Module (δ) - S88 Equipment Model with PackML.

HIERARCHY (ISA-88):
  ENTERPRISE → SITE → AREA → PROCESS_CELL → UNIT → EQUIPMENT_MODULE → CONTROL_MODULE

UNIT_STATE (PackML):
  STOPPED ⟷ IDLE ⟷ STARTING → EXECUTE → COMPLETING → COMPLETE → RESETTING → IDLE
                ↓           ↓
            ABORTING → ABORTED → CLEARING → STOPPED
                ↓
            HOLDING → HELD → UNHOLDING → EXECUTE

EQUIPMENT_ENTITY:
  id, path, type (unit|em|cm), state (PackML), mode (auto|manual|maint),
  commands, tags, children, parent, procedures
"""

from konomi_industrial.equipment.model import (
    Equipment,
    EquipmentType,
    EquipmentTree,
)
from konomi_industrial.equipment.state import PackMLState, PackMLStateMachine
from konomi_industrial.equipment.commands import CommandHandler

__all__ = [
    "Equipment",
    "EquipmentType",
    "EquipmentTree",
    "PackMLState",
    "PackMLStateMachine",
    "CommandHandler",
]
