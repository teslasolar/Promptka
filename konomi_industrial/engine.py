"""
Konomi Industrial Engine - Main orchestrator.

Agents:
  α=Arch(STRUCT→files) β=Tag(TAGDB→providers) γ=Graphics(HMI→views)
  δ=Equipment(S88→models) ε=Recipe(PROC→control) ζ=Alarm(ISA18→mgmt)
  η=Hist(HISTORIAN→timeseries) θ=Comm(OPC/MQTT→bridge) ι=Boot(SEQ→init)
  κ=Analyze(MODE→understand first)
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from konomi_industrial.tags.tagdb import TagDB
from konomi_industrial.tags.cache import TagCache
from konomi_industrial.equipment.model import EquipmentTree
from konomi_industrial.recipe.engine import RecipeEngine
from konomi_industrial.alarms.manager import AlarmManager
from konomi_industrial.historian.store import TimeseriesStore
from konomi_industrial.hmi.views import ViewManager
from konomi_industrial.analysis import AnalysisMode

log = logging.getLogger(__name__)


@dataclass
class Konomi:
    """Main industrial engine container."""

    tagdb: TagDB
    tag_cache: TagCache
    equipment: EquipmentTree
    recipes: RecipeEngine
    alarms: AlarmManager
    historian: TimeseriesStore
    views: ViewManager
    api: Optional[Any] = None
    _tasks: list = field(default_factory=list)

    async def start(self) -> None:
        """Start all runtime loops."""
        log.info("🏭 Starting Konomi runtime loops")
        async with asyncio.TaskGroup() as tg:
            self._tasks.append(tg.create_task(self.tagdb.poll_loop()))
            self._tasks.append(tg.create_task(self.alarms.scan_loop()))
            self._tasks.append(tg.create_task(self.historian.write_loop()))
            self._tasks.append(tg.create_task(self.equipment.state_loop()))
            if self.api:
                self._tasks.append(tg.create_task(self.api.serve()))

    async def stop(self) -> None:
        """Stop all runtime loops."""
        log.info("🏭 Stopping Konomi runtime loops")
        for task in self._tasks:
            task.cancel()
        self._tasks.clear()


async def boot(config: Optional[dict] = None) -> Konomi:
    """
    Boot sequence (ι executes).

    PHASE1: ANALYZE (κ) - enforce understand→change mode
    PHASE2: PROVIDERS (β) - init tag providers
    PHASE3: TAGS (β) - hydrate TagDB
    PHASE4: EQUIPMENT (δ) - build S88 tree
    PHASE5: RECIPES (ε) - load recipe library
    PHASE6: ALARMS (ζ) - init ISA-18.2 manager
    PHASE7: HISTORIAN (η) - init timeseries store
    PHASE8: COMM (θ) - start OPC-UA/MQTT
    PHASE9: HMI (γ) - load ISA-101 views
    PHASE10: API - spawn REST/WS routes
    """
    config = config or {}
    log.info("🏭 KONOMI INDUSTRIAL ENGINE")
    log.info("=" * 50)

    # PHASE 1: ANALYZE (κ)
    log.info("PHASE 1: Enforcing analysis mode (κ)")
    analysis = AnalysisMode()
    analysis.enforce()

    # PHASE 2: PROVIDERS (β)
    log.info("PHASE 2: Initializing providers (β)")
    from konomi_industrial.tags.providers import init_providers
    providers = await init_providers(config.get("providers", {}))

    # PHASE 3: TAGS (β)
    log.info("PHASE 3: Hydrating TagDB (β)")
    tagdb = TagDB()
    tag_cache = TagCache()
    await tagdb.load(config.get("tags", {}))
    tagdb.bind_providers(providers)
    tagdb.bind_cache(tag_cache)

    # PHASE 4: EQUIPMENT (δ)
    log.info("PHASE 4: Building equipment tree (δ)")
    equipment = EquipmentTree()
    await equipment.load(config.get("equipment", {}))
    equipment.bind_tags(tagdb)
    equipment.init_state_machines()

    # PHASE 5: RECIPES (ε)
    log.info("PHASE 5: Loading recipe library (ε)")
    recipes = RecipeEngine()
    await recipes.load(config.get("recipes", {}))
    recipes.bind_equipment(equipment)

    # PHASE 6: ALARMS (ζ)
    log.info("PHASE 6: Initializing alarm manager (ζ)")
    alarms = AlarmManager()
    await alarms.load(config.get("alarms", {}))
    alarms.bind_tags(tagdb)

    # PHASE 7: HISTORIAN (η)
    log.info("PHASE 7: Initializing historian (η)")
    historian = TimeseriesStore(config.get("historian", {}))
    historian.subscribe_tags(tagdb)

    # PHASE 8: COMM (θ)
    log.info("PHASE 8: Starting communication layer (θ)")
    from konomi_industrial.comm import start_comm_layer
    await start_comm_layer(config.get("comm", {}), equipment, tagdb)

    # PHASE 9: HMI (γ)
    log.info("PHASE 9: Loading HMI views (γ)")
    views = ViewManager()
    await views.load(config.get("hmi", {}))
    views.bind_tags(tagdb)

    # PHASE 10: API
    log.info("PHASE 10: Spawning API routes")
    from konomi_industrial.api import create_api
    api = create_api(tagdb, equipment, recipes, alarms, historian, views)

    log.info("=" * 50)
    log.info("✓ KONOMI READY")

    return Konomi(
        tagdb=tagdb,
        tag_cache=tag_cache,
        equipment=equipment,
        recipes=recipes,
        alarms=alarms,
        historian=historian,
        views=views,
        api=api,
    )


async def run(konomi: Konomi) -> None:
    """Run the engine (main loop)."""
    await konomi.start()


async def query(konomi: Konomi, q: dict) -> Any:
    """
    Query the engine.

    Query types:
    - tag: Get tag value by path
    - equipment: Get equipment state by path
    - alarm: Get alarm by ID
    - history: Query timeseries data
    - batch: Get batch status by ID
    """
    qtype = q.get("type")

    if qtype == "tag":
        return konomi.tagdb.get(q["path"])
    elif qtype == "equipment":
        return konomi.equipment.get(q["path"])
    elif qtype == "alarm":
        return konomi.alarms.get(q["id"])
    elif qtype == "history":
        return konomi.historian.query(q["tag"], q["start"], q["end"])
    elif qtype == "batch":
        return konomi.recipes.get_batch(q["id"])
    else:
        raise ValueError(f"Unknown query type: {qtype}")
