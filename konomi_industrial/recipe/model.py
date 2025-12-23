"""
Recipe Model - S88 recipe hierarchy.

Recipe types:
- General Recipe: Enterprise-wide, product definition
- Site Recipe: Adapted for site-specific equipment
- Master Recipe: Bound to specific equipment configuration
- Control Recipe: Runtime instance with actual parameters

Structure:
- Procedure: Complete production sequence
- Unit Procedure: Operations on a single unit
- Operation: Coordinated set of phases
- Phase: Atomic action (heat, fill, mix, etc.)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, Callable, Optional
from uuid import uuid4

if TYPE_CHECKING:
    from konomi_industrial.equipment.model import Equipment

log = logging.getLogger(__name__)


class RecipeType(str, Enum):
    """Recipe type classification."""
    GENERAL = "general"
    SITE = "site"
    MASTER = "master"
    CONTROL = "control"


class PhaseState(str, Enum):
    """Phase execution state."""
    IDLE = "idle"
    RUNNING = "running"
    COMPLETE = "complete"
    HOLDING = "holding"
    HELD = "held"
    RESTARTING = "restarting"
    ABORTING = "aborting"
    ABORTED = "aborted"


@dataclass
class PhaseParams:
    """Phase parameters."""
    values: dict[str, Any] = field(default_factory=dict)

    def get(self, name: str, default: Any = None) -> Any:
        return self.values.get(name, default)

    def set(self, name: str, value: Any) -> None:
        self.values[name] = value


@dataclass
class Phase:
    """
    Atomic phase - smallest executable unit.

    Examples: Heat, Cool, Fill, Drain, Mix, Transfer
    """

    id: str
    name: str
    params: PhaseParams = field(default_factory=PhaseParams)
    state: PhaseState = PhaseState.IDLE
    equipment_path: Optional[str] = None

    # Execution
    logic: Optional[Callable] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None

    # Internal
    _id: str = field(default_factory=lambda: str(uuid4()))

    @property
    def is_active(self) -> bool:
        return self.state in (
            PhaseState.RUNNING,
            PhaseState.HOLDING,
            PhaseState.RESTARTING,
        )

    @property
    def is_complete(self) -> bool:
        return self.state == PhaseState.COMPLETE

    @property
    def duration_seconds(self) -> Optional[float]:
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return None

    async def start(self, equipment: Equipment) -> bool:
        """Start phase execution."""
        if self.state != PhaseState.IDLE:
            log.warning(f"Phase {self.name} cannot start from {self.state}")
            return False

        self.state = PhaseState.RUNNING
        self.start_time = datetime.utcnow()
        log.info(f"Phase {self.name} started on {equipment.path}")
        return True

    async def hold(self) -> bool:
        """Hold phase execution."""
        if self.state != PhaseState.RUNNING:
            return False
        self.state = PhaseState.HOLDING
        return True

    async def restart(self) -> bool:
        """Restart held phase."""
        if self.state != PhaseState.HELD:
            return False
        self.state = PhaseState.RESTARTING
        return True

    async def abort(self) -> bool:
        """Abort phase execution."""
        if self.state in (PhaseState.COMPLETE, PhaseState.ABORTED):
            return False
        self.state = PhaseState.ABORTING
        return True

    async def complete(self) -> None:
        """Mark phase complete."""
        self.state = PhaseState.COMPLETE
        self.end_time = datetime.utcnow()
        log.info(f"Phase {self.name} completed")

    def reset(self) -> None:
        """Reset phase to idle."""
        self.state = PhaseState.IDLE
        self.start_time = None
        self.end_time = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "state": self.state.value,
            "params": self.params.values,
            "equipment": self.equipment_path,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
        }


@dataclass
class Operation:
    """
    Operation - coordinated set of phases.

    Phases run sequentially or in parallel within an operation.
    """

    id: str
    name: str
    phases: list[Phase] = field(default_factory=list)
    parallel: bool = False  # Run phases in parallel

    @property
    def is_complete(self) -> bool:
        return all(p.is_complete for p in self.phases)

    @property
    def current_phase(self) -> Optional[Phase]:
        for phase in self.phases:
            if phase.is_active:
                return phase
        return None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "phases": [p.to_dict() for p in self.phases],
            "parallel": self.parallel,
            "is_complete": self.is_complete,
        }


@dataclass
class UnitProcedure:
    """
    Unit Procedure - operations on a single unit.

    Bound to specific equipment unit.
    """

    id: str
    name: str
    unit_path: str  # Equipment path
    operations: list[Operation] = field(default_factory=list)

    @property
    def is_complete(self) -> bool:
        return all(op.is_complete for op in self.operations)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "unit": self.unit_path,
            "operations": [op.to_dict() for op in self.operations],
            "is_complete": self.is_complete,
        }


@dataclass
class Procedure:
    """
    Procedure - complete production sequence.

    May span multiple units.
    """

    id: str
    name: str
    unit_procedures: list[UnitProcedure] = field(default_factory=list)

    @property
    def is_complete(self) -> bool:
        return all(up.is_complete for up in self.unit_procedures)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "unit_procedures": [up.to_dict() for up in self.unit_procedures],
            "is_complete": self.is_complete,
        }


@dataclass
class Recipe:
    """
    Recipe - complete product recipe.

    Defines the procedure to produce a product.
    """

    id: str
    name: str
    version: str = "1.0"
    recipe_type: RecipeType = RecipeType.MASTER
    product: str = ""
    batch_size: float = 0.0
    batch_size_unit: str = "kg"

    # Structure
    procedure: Optional[Procedure] = None

    # Parameters
    params: dict[str, Any] = field(default_factory=dict)

    # Equipment allocations
    allocations: dict[str, str] = field(default_factory=dict)

    # Metadata
    created: datetime = field(default_factory=datetime.utcnow)
    modified: datetime = field(default_factory=datetime.utcnow)
    author: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "type": self.recipe_type.value,
            "product": self.product,
            "batch_size": self.batch_size,
            "batch_size_unit": self.batch_size_unit,
            "procedure": self.procedure.to_dict() if self.procedure else None,
            "params": self.params,
            "allocations": self.allocations,
            "created": self.created.isoformat(),
            "modified": self.modified.isoformat(),
            "author": self.author,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Recipe:
        """Create recipe from dictionary."""
        return cls(
            id=data["id"],
            name=data["name"],
            version=data.get("version", "1.0"),
            recipe_type=RecipeType(data.get("type", "master")),
            product=data.get("product", ""),
            batch_size=data.get("batch_size", 0.0),
            batch_size_unit=data.get("batch_size_unit", "kg"),
            params=data.get("params", {}),
            allocations=data.get("allocations", {}),
            author=data.get("author", ""),
        )
