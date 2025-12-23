"""Tests for Recipe model and engine."""

import pytest

from konomi_industrial.recipe.model import (
    Recipe,
    Procedure,
    UnitProcedure,
    Operation,
    Phase,
    PhaseState,
    RecipeType,
    PhaseParams,
)
from konomi_industrial.recipe.engine import RecipeEngine, Batch, BatchState


class TestPhase:
    """Test Phase entity."""

    def test_create_phase(self):
        """Test phase creation."""
        phase = Phase(
            id="fill_01",
            name="Fill Tank",
            params=PhaseParams(values={"target_level": 80.0}),
        )

        assert phase.id == "fill_01"
        assert phase.name == "Fill Tank"
        assert phase.state == PhaseState.IDLE
        assert phase.params.get("target_level") == 80.0

    @pytest.mark.asyncio
    async def test_phase_lifecycle(self):
        """Test phase state transitions."""
        from konomi_industrial.equipment.model import Equipment

        phase = Phase(id="test", name="Test Phase")
        eq = Equipment(path="Test/Unit", name="Test")

        # Start
        result = await phase.start(eq)
        assert result is True
        assert phase.state == PhaseState.RUNNING
        assert phase.start_time is not None

        # Hold
        result = await phase.hold()
        assert result is True
        assert phase.state == PhaseState.HOLDING

        # Complete
        await phase.complete()
        assert phase.state == PhaseState.COMPLETE
        assert phase.end_time is not None


class TestRecipe:
    """Test Recipe entity."""

    def test_create_recipe(self):
        """Test recipe creation."""
        recipe = Recipe(
            id="recipe_001",
            name="Beer Brewing",
            product="Lager",
            batch_size=1000,
            batch_size_unit="L",
        )

        assert recipe.id == "recipe_001"
        assert recipe.name == "Beer Brewing"
        assert recipe.recipe_type == RecipeType.MASTER

    def test_recipe_from_dict(self):
        """Test recipe deserialization."""
        data = {
            "id": "test_recipe",
            "name": "Test Recipe",
            "product": "Widget",
            "batch_size": 100,
        }

        recipe = Recipe.from_dict(data)
        assert recipe.id == "test_recipe"
        assert recipe.product == "Widget"


class TestRecipeEngine:
    """Test RecipeEngine."""

    @pytest.mark.asyncio
    async def test_load_recipes(self):
        """Test loading recipes."""
        engine = RecipeEngine()
        await engine.load({
            "recipes": [
                {"id": "r1", "name": "Recipe 1", "product": "A"},
                {"id": "r2", "name": "Recipe 2", "product": "B"},
            ]
        })

        assert len(engine.list_recipes()) == 2
        assert engine.get_recipe("r1") is not None

    @pytest.mark.asyncio
    async def test_create_batch(self):
        """Test batch creation."""
        engine = RecipeEngine()
        await engine.load({
            "recipes": [
                {"id": "test", "name": "Test Recipe"},
            ]
        })

        batch = await engine.create_batch("test", {"custom_param": 42})

        assert batch is not None
        assert batch.state == BatchState.READY
        assert batch.params.get("custom_param") == 42

    @pytest.mark.asyncio
    async def test_batch_lifecycle(self):
        """Test batch state transitions."""
        engine = RecipeEngine()
        await engine.load({
            "recipes": [{"id": "test", "name": "Test"}]
        })

        batch = await engine.create_batch("test")
        batch_id = batch.batch_id

        # Start
        result = await engine.start_batch(batch_id)
        assert result is True
        assert batch.state == BatchState.RUNNING

        # Hold
        result = await engine.hold_batch(batch_id)
        assert result is True
        assert batch.state == BatchState.HELD

        # Resume
        result = await engine.resume_batch(batch_id)
        assert result is True
        assert batch.state == BatchState.RUNNING

    @pytest.mark.asyncio
    async def test_abort_batch(self):
        """Test batch abort."""
        engine = RecipeEngine()
        await engine.load({
            "recipes": [{"id": "test", "name": "Test"}]
        })

        batch = await engine.create_batch("test")
        await engine.start_batch(batch.batch_id)

        result = await engine.abort_batch(batch.batch_id, "Test abort")
        assert result is True
        assert batch.state == BatchState.ABORTED
