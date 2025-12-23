"""
REST API - FastAPI-based HTTP endpoints.

Routes:
  GET  /tags              - List all tags
  GET  /tags/{path}       - Get tag value
  PUT  /tags/{path}       - Write tag value
  GET  /tags/{path}/history - Query tag history

  GET  /equipment         - Get equipment tree
  GET  /equipment/{path}  - Get equipment state
  POST /equipment/{path}/command/{cmd} - Execute command

  GET  /recipes           - List recipes
  GET  /recipes/{id}      - Get recipe details
  POST /batches           - Start batch
  GET  /batches/{id}      - Get batch status

  GET  /alarms            - Get active alarms
  POST /alarms/{id}/ack   - Acknowledge alarm
  POST /alarms/{id}/shelve - Shelve alarm

  GET  /views/{level}/{path} - Get view configuration
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    from konomi_industrial.tags.tagdb import TagDB
    from konomi_industrial.equipment.model import EquipmentTree
    from konomi_industrial.recipe.engine import RecipeEngine
    from konomi_industrial.alarms.manager import AlarmManager
    from konomi_industrial.historian.store import TimeseriesStore
    from konomi_industrial.hmi.views import ViewManager

log = logging.getLogger(__name__)


class RestAPI:
    """
    REST API implementation.

    In production, this would use FastAPI.
    This is a framework-agnostic implementation.
    """

    def __init__(
        self,
        tagdb: TagDB,
        equipment: EquipmentTree,
        recipes: RecipeEngine,
        alarms: AlarmManager,
        historian: TimeseriesStore,
        views: ViewManager,
    ) -> None:
        self._tagdb = tagdb
        self._equipment = equipment
        self._recipes = recipes
        self._alarms = alarms
        self._historian = historian
        self._views = views

    # Tag endpoints
    def get_tags(self) -> list[dict]:
        """GET /tags - List all tags."""
        return [
            {
                "path": tag.path,
                "type": tag.tag_type.value,
                "value": tag.value,
                "quality": tag.quality.value if tag.quality else None,
                "unit": tag.eng_unit,
            }
            for tag in self._tagdb
        ]

    def get_tag(self, path: str) -> Optional[dict]:
        """GET /tags/{path} - Get tag value."""
        tag = self._tagdb.get(path)
        if not tag:
            return None
        return {
            "path": tag.path,
            "type": tag.tag_type.value,
            "value": tag.value,
            "quality": tag.quality.value if tag.quality else None,
            "timestamp": tag.timestamp.isoformat() if tag.timestamp else None,
            "unit": tag.eng_unit,
            "eng_lo": tag.eng_lo,
            "eng_hi": tag.eng_hi,
        }

    def set_tag(self, path: str, value: Any) -> dict:
        """PUT /tags/{path} - Write tag value."""
        success = self._tagdb.set(path, value)
        return {"success": success, "path": path, "value": value}

    def get_tag_history(
        self,
        path: str,
        start: str,
        end: str,
    ) -> list[dict]:
        """GET /tags/{path}/history - Query history."""
        start_dt = datetime.fromisoformat(start)
        end_dt = datetime.fromisoformat(end)
        points = self._historian.query(path, start_dt, end_dt)
        return [p.to_dict() for p in points]

    # Equipment endpoints
    def get_equipment_tree(self) -> dict:
        """GET /equipment - Get equipment tree."""
        root = self._equipment.get_tree()
        if not root:
            return {"equipment": []}

        def serialize(eq):
            return {
                "path": eq.path,
                "name": eq.name,
                "type": eq.equipment_type.value,
                "state": eq.state.value,
                "mode": eq.mode.value,
                "children": [serialize(c) for c in eq.children],
            }

        return {"equipment": serialize(root)}

    def get_equipment(self, path: str) -> Optional[dict]:
        """GET /equipment/{path} - Get equipment state."""
        eq = self._equipment.get(path)
        if not eq:
            return None
        return eq.to_dict()

    async def execute_command(
        self,
        path: str,
        command: str,
        params: dict = None,
    ) -> dict:
        """POST /equipment/{path}/command/{cmd} - Execute command."""
        eq = self._equipment.get(path)
        if not eq:
            return {"success": False, "error": "Equipment not found"}

        try:
            if command == "start":
                success = await eq.start()
            elif command == "stop":
                success = await eq.stop()
            elif command == "hold":
                success = await eq.hold()
            elif command == "unhold":
                success = await eq.unhold()
            elif command == "abort":
                success = await eq.abort()
            elif command == "reset":
                success = await eq.reset()
            else:
                return {"success": False, "error": f"Unknown command: {command}"}

            return {
                "success": success,
                "command": command,
                "path": path,
                "new_state": eq.state.value,
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    # Recipe endpoints
    def get_recipes(self) -> list[dict]:
        """GET /recipes - List recipes."""
        return [
            {
                "id": r.id,
                "name": r.name,
                "version": r.version,
                "product": r.product,
            }
            for r in self._recipes.list_recipes()
        ]

    def get_recipe(self, recipe_id: str) -> Optional[dict]:
        """GET /recipes/{id} - Get recipe details."""
        recipe = self._recipes.get_recipe(recipe_id)
        if not recipe:
            return None
        return recipe.to_dict()

    async def create_batch(
        self,
        recipe_id: str,
        params: dict = None,
    ) -> dict:
        """POST /batches - Start batch."""
        batch = await self._recipes.create_batch(recipe_id, params)
        if not batch:
            return {"success": False, "error": "Failed to create batch"}

        await self._recipes.start_batch(batch.batch_id)
        return {
            "success": True,
            "batch_id": batch.batch_id,
            "recipe": batch.recipe.name,
            "state": batch.state.value,
        }

    def get_batch(self, batch_id: str) -> Optional[dict]:
        """GET /batches/{id} - Get batch status."""
        batch = self._recipes.get_batch(batch_id)
        if not batch:
            return None
        return batch.to_dict()

    # Alarm endpoints
    def get_alarms(self, active_only: bool = True) -> list[dict]:
        """GET /alarms - Get alarms."""
        if active_only:
            alarms = self._alarms.get_active()
        else:
            alarms = list(self._alarms._alarms.values())
        return [a.to_dict() for a in alarms]

    def get_alarm_history(
        self,
        start: str = None,
        end: str = None,
        limit: int = 100,
    ) -> list[dict]:
        """GET /alarms/history - Get alarm history."""
        start_dt = datetime.fromisoformat(start) if start else None
        end_dt = datetime.fromisoformat(end) if end else None
        return self._alarms.get_history(start=start_dt, end=end_dt, limit=limit)

    def acknowledge_alarm(
        self,
        alarm_id: str,
        user: str,
        comment: str = "",
    ) -> dict:
        """POST /alarms/{id}/ack - Acknowledge alarm."""
        success = self._alarms.acknowledge(alarm_id, user, comment)
        return {"success": success, "alarm_id": alarm_id}

    def shelve_alarm(
        self,
        alarm_id: str,
        user: str,
        duration_hours: float = 8.0,
    ) -> dict:
        """POST /alarms/{id}/shelve - Shelve alarm."""
        success = self._alarms.shelve(alarm_id, user, duration_hours)
        return {"success": success, "alarm_id": alarm_id}

    # View endpoints
    def get_views(self, level: int = None) -> list[dict]:
        """GET /views - List views."""
        if level:
            from konomi_industrial.hmi.views import ViewLevel
            return [v.to_dict() for v in self._views.get_by_level(ViewLevel(level))]
        return self._views.list_views()

    def get_view(self, view_id: str) -> Optional[dict]:
        """GET /views/{id} - Get view configuration."""
        view = self._views.get(view_id)
        if not view:
            return None
        return view.to_dict()

    async def serve(self) -> None:
        """Start the REST API server."""
        log.info("REST API server starting on :8080")
        # In production: await uvicorn.run(app, host="0.0.0.0", port=8080)
        # For now, this is a placeholder

    def get_routes(self) -> list[dict]:
        """Get list of available routes."""
        return [
            {"method": "GET", "path": "/tags", "description": "List all tags"},
            {"method": "GET", "path": "/tags/{path}", "description": "Get tag value"},
            {"method": "PUT", "path": "/tags/{path}", "description": "Write tag value"},
            {"method": "GET", "path": "/tags/{path}/history", "description": "Query tag history"},
            {"method": "GET", "path": "/equipment", "description": "Get equipment tree"},
            {"method": "GET", "path": "/equipment/{path}", "description": "Get equipment state"},
            {"method": "POST", "path": "/equipment/{path}/command/{cmd}", "description": "Execute command"},
            {"method": "GET", "path": "/recipes", "description": "List recipes"},
            {"method": "GET", "path": "/recipes/{id}", "description": "Get recipe details"},
            {"method": "POST", "path": "/batches", "description": "Start batch"},
            {"method": "GET", "path": "/batches/{id}", "description": "Get batch status"},
            {"method": "GET", "path": "/alarms", "description": "Get active alarms"},
            {"method": "POST", "path": "/alarms/{id}/ack", "description": "Acknowledge alarm"},
            {"method": "POST", "path": "/alarms/{id}/shelve", "description": "Shelve alarm"},
            {"method": "GET", "path": "/views", "description": "List views"},
            {"method": "GET", "path": "/views/{id}", "description": "Get view configuration"},
        ]


def create_rest_app(tagdb, equipment, recipes, alarms, historian, views) -> RestAPI:
    """Create REST API instance."""
    return RestAPI(tagdb, equipment, recipes, alarms, historian, views)
