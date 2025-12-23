"""
Recipe Engine - Batch execution engine.

Manages:
- Recipe library
- Batch creation and execution
- Phase scheduling
- Equipment binding
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, Optional
from uuid import uuid4

from konomi_industrial.recipe.model import (
    Recipe,
    Phase,
    PhaseState,
)

if TYPE_CHECKING:
    from konomi_industrial.equipment.model import Equipment, EquipmentTree

log = logging.getLogger(__name__)


class BatchState(str, Enum):
    """Batch execution state."""
    CREATED = "created"
    READY = "ready"
    RUNNING = "running"
    HELD = "held"
    COMPLETING = "completing"
    COMPLETE = "complete"
    ABORTING = "aborting"
    ABORTED = "aborted"


@dataclass
class Batch:
    """
    Batch - runtime recipe instance.

    A batch is a control recipe instance with:
    - Specific parameter values
    - Equipment allocations
    - Runtime state
    - Event history
    """

    batch_id: str
    recipe: Recipe
    state: BatchState = BatchState.CREATED

    # Runtime
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    current_phase: Optional[str] = None

    # Parameters (can override recipe params)
    params: dict[str, Any] = field(default_factory=dict)

    # Equipment allocations (path -> equipment)
    equipment: dict[str, Equipment] = field(default_factory=dict)

    # Event log
    events: list[dict] = field(default_factory=list)

    def log_event(self, event_type: str, message: str, **kwargs: Any) -> None:
        """Log a batch event."""
        self.events.append({
            "timestamp": datetime.utcnow().isoformat(),
            "type": event_type,
            "message": message,
            **kwargs,
        })

    @property
    def duration_seconds(self) -> Optional[float]:
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return None

    def to_dict(self) -> dict:
        return {
            "batch_id": self.batch_id,
            "recipe_id": self.recipe.id,
            "recipe_name": self.recipe.name,
            "state": self.state.value,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "current_phase": self.current_phase,
            "params": self.params,
            "equipment": list(self.equipment.keys()),
            "events": self.events[-10:],  # Last 10 events
        }


class RecipeEngine:
    """
    Recipe execution engine.

    Manages recipe library and batch execution.
    """

    def __init__(self) -> None:
        self._recipes: dict[str, Recipe] = {}
        self._batches: dict[str, Batch] = {}
        self._equipment: Optional[EquipmentTree] = None
        self._phase_library: dict[str, type] = {}

    async def load(self, config: dict) -> None:
        """Load recipes from configuration."""
        recipes_config = config.get("recipes", [])

        for recipe_cfg in recipes_config:
            recipe = Recipe.from_dict(recipe_cfg)
            self._recipes[recipe.id] = recipe
            log.debug(f"Loaded recipe: {recipe.name}")

        log.info(f"RecipeEngine loaded {len(self._recipes)} recipes")

    def bind_equipment(self, equipment: EquipmentTree) -> None:
        """Bind to equipment tree."""
        self._equipment = equipment

    def register_phase(self, phase_id: str, phase_class: type) -> None:
        """Register a phase implementation."""
        self._phase_library[phase_id] = phase_class

    # Recipe management
    def get_recipe(self, recipe_id: str) -> Optional[Recipe]:
        """Get recipe by ID."""
        return self._recipes.get(recipe_id)

    def list_recipes(self) -> list[Recipe]:
        """List all recipes."""
        return list(self._recipes.values())

    def add_recipe(self, recipe: Recipe) -> None:
        """Add a recipe to the library."""
        self._recipes[recipe.id] = recipe

    def remove_recipe(self, recipe_id: str) -> bool:
        """Remove a recipe from the library."""
        if recipe_id in self._recipes:
            del self._recipes[recipe_id]
            return True
        return False

    # Batch management
    async def create_batch(
        self,
        recipe_id: str,
        params: Optional[dict] = None,
        batch_id: Optional[str] = None,
    ) -> Optional[Batch]:
        """Create a new batch from recipe."""
        recipe = self._recipes.get(recipe_id)
        if not recipe:
            log.error(f"Recipe not found: {recipe_id}")
            return None

        batch = Batch(
            batch_id=batch_id or str(uuid4()),
            recipe=recipe,
            params={**recipe.params, **(params or {})},
        )

        # Allocate equipment
        if self._equipment:
            for alloc_name, eq_path in recipe.allocations.items():
                eq = self._equipment.get(eq_path)
                if eq:
                    batch.equipment[alloc_name] = eq
                else:
                    log.warning(f"Equipment not found: {eq_path}")

        batch.state = BatchState.READY
        batch.log_event("created", f"Batch created from recipe {recipe.name}")

        self._batches[batch.batch_id] = batch
        log.info(f"Batch created: {batch.batch_id}")
        return batch

    def get_batch(self, batch_id: str) -> Optional[Batch]:
        """Get batch by ID."""
        return self._batches.get(batch_id)

    def list_batches(
        self,
        state: Optional[BatchState] = None,
    ) -> list[Batch]:
        """List batches, optionally filtered by state."""
        if state:
            return [b for b in self._batches.values() if b.state == state]
        return list(self._batches.values())

    async def start_batch(self, batch_id: str) -> bool:
        """Start batch execution."""
        batch = self._batches.get(batch_id)
        if not batch:
            return False

        if batch.state != BatchState.READY:
            log.warning(f"Batch {batch_id} not ready to start")
            return False

        batch.state = BatchState.RUNNING
        batch.start_time = datetime.utcnow()
        batch.log_event("started", "Batch execution started")

        # Start equipment
        for eq in batch.equipment.values():
            await eq.start()

        log.info(f"Batch started: {batch_id}")
        return True

    async def hold_batch(self, batch_id: str) -> bool:
        """Hold batch execution."""
        batch = self._batches.get(batch_id)
        if not batch or batch.state != BatchState.RUNNING:
            return False

        batch.state = BatchState.HELD
        batch.log_event("held", "Batch held")

        # Hold equipment
        for eq in batch.equipment.values():
            await eq.hold()

        return True

    async def resume_batch(self, batch_id: str) -> bool:
        """Resume held batch."""
        batch = self._batches.get(batch_id)
        if not batch or batch.state != BatchState.HELD:
            return False

        batch.state = BatchState.RUNNING
        batch.log_event("resumed", "Batch resumed")

        # Resume equipment
        for eq in batch.equipment.values():
            await eq.unhold()

        return True

    async def abort_batch(self, batch_id: str, reason: str = "") -> bool:
        """Abort batch execution."""
        batch = self._batches.get(batch_id)
        if not batch:
            return False

        if batch.state in (BatchState.COMPLETE, BatchState.ABORTED):
            return False

        batch.state = BatchState.ABORTING
        batch.log_event("aborting", f"Batch abort initiated: {reason}")

        # Abort equipment
        for eq in batch.equipment.values():
            await eq.abort()

        batch.state = BatchState.ABORTED
        batch.end_time = datetime.utcnow()
        batch.log_event("aborted", "Batch aborted")

        log.info(f"Batch aborted: {batch_id}")
        return True

    async def complete_batch(self, batch_id: str) -> bool:
        """Complete batch execution."""
        batch = self._batches.get(batch_id)
        if not batch or batch.state != BatchState.RUNNING:
            return False

        batch.state = BatchState.COMPLETING
        batch.log_event("completing", "Batch completing")

        # Stop equipment
        for eq in batch.equipment.values():
            await eq.stop()

        batch.state = BatchState.COMPLETE
        batch.end_time = datetime.utcnow()
        batch.log_event("complete", "Batch completed successfully")

        log.info(f"Batch completed: {batch_id}")
        return True

    async def run_phase(
        self,
        batch: Batch,
        phase: Phase,
        equipment: Equipment,
    ) -> bool:
        """Execute a phase on equipment."""
        batch.current_phase = phase.name
        batch.log_event("phase_start", f"Phase {phase.name} starting")

        # Start the phase
        if not await phase.start(equipment):
            return False

        # Execute phase logic if defined
        if phase.logic:
            try:
                await phase.logic(equipment, phase.params)
            except Exception as e:
                log.error(f"Phase {phase.name} error: {e}")
                await phase.abort()
                return False

        await phase.complete()
        batch.log_event("phase_complete", f"Phase {phase.name} completed")
        batch.current_phase = None
        return True
