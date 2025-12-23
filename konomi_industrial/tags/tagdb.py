"""
TagDB - 3D tag database with hierarchical organization.

Coordinates: x=area, y=unit, z=module

Tag binding: tag.provider_id → PROVIDERS[n]
Refresh: provider pushes → tag cache → subscribers
Write: client → tag → provider → device
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Optional
from uuid import uuid4

log = logging.getLogger(__name__)


class TagType(str, Enum):
    """Tag data types."""
    BOOL = "bool"
    INT = "int"
    FLOAT = "float"
    STRING = "string"
    ARRAY = "array"


class Quality(str, Enum):
    """Tag quality codes."""
    GOOD = "good"
    BAD = "bad"
    UNCERTAIN = "uncertain"
    NOT_CONNECTED = "not_connected"


@dataclass
class AlarmConfig:
    """Tag alarm configuration."""
    enable: bool = False
    hi: Optional[float] = None
    hihi: Optional[float] = None
    lo: Optional[float] = None
    lolo: Optional[float] = None
    priority: int = 3  # 1-4, ISA-18.2
    deadband: float = 0.0
    delay_ms: int = 0


@dataclass
class HistConfig:
    """Tag historian configuration."""
    enable: bool = False
    deadband: float = 0.0
    rate_ms: int = 1000


@dataclass
class TagMeta:
    """Tag metadata."""
    desc: str = ""
    design_doc: str = ""
    io_addr: str = ""


@dataclass
class Tag:
    """
    Industrial tag representing a process variable.

    Path format: Area/Unit/Module/Point
    Example: ACME/Plant1/Packaging/Line3/Filler/Tank1/Level/PV
    """

    path: str
    tag_type: TagType = TagType.FLOAT
    value: Any = None
    quality: Quality = Quality.NOT_CONNECTED
    timestamp: Optional[datetime] = None

    # Engineering units
    eng_unit: str = ""
    eng_lo: float = 0.0
    eng_hi: float = 100.0

    # Provider binding
    provider_id: Optional[int] = None
    addr: str = ""  # Provider-specific address

    # Configuration
    alarm: AlarmConfig = field(default_factory=AlarmConfig)
    hist: HistConfig = field(default_factory=HistConfig)
    meta: TagMeta = field(default_factory=TagMeta)

    # Internal
    _id: str = field(default_factory=lambda: str(uuid4()))
    _subscribers: list[Callable] = field(default_factory=list)

    def update(self, value: Any, quality: Quality = Quality.GOOD) -> None:
        """Update tag value and notify subscribers."""
        old_value = self.value
        self.value = value
        self.quality = quality
        self.timestamp = datetime.utcnow()

        if old_value != value:
            for subscriber in self._subscribers:
                try:
                    subscriber(self)
                except Exception as e:
                    log.error(f"Subscriber error for {self.path}: {e}")

    def subscribe(self, callback: Callable[[Tag], None]) -> Callable[[], None]:
        """Subscribe to tag changes. Returns unsubscribe function."""
        self._subscribers.append(callback)
        return lambda: self._subscribers.remove(callback)

    @property
    def hierarchy(self) -> list[str]:
        """Parse path into hierarchy levels."""
        return self.path.split("/")

    @property
    def area(self) -> Optional[str]:
        """Get area from path (x coordinate)."""
        parts = self.hierarchy
        return parts[2] if len(parts) > 2 else None

    @property
    def unit(self) -> Optional[str]:
        """Get unit from path (y coordinate)."""
        parts = self.hierarchy
        return parts[5] if len(parts) > 5 else None

    @property
    def module(self) -> Optional[str]:
        """Get module from path (z coordinate)."""
        parts = self.hierarchy
        return parts[6] if len(parts) > 6 else None


class TagDB:
    """
    3D Tag Database.

    Organized as: x=area, y=unit, z=module
    Supports hierarchical queries and provider binding.
    """

    def __init__(self) -> None:
        self._tags: dict[str, Tag] = {}
        self._providers: dict[int, Any] = {}
        self._cache: Optional[Any] = None
        self._poll_interval_ms: int = 100
        self._running: bool = False

    async def load(self, config: dict) -> None:
        """Load tags from configuration."""
        tags_config = config.get("tags", [])
        for tag_cfg in tags_config:
            tag = self._create_tag(tag_cfg)
            self._tags[tag.path] = tag
            log.debug(f"Loaded tag: {tag.path}")

        log.info(f"TagDB loaded {len(self._tags)} tags")

    def _create_tag(self, cfg: dict) -> Tag:
        """Create tag from configuration dict."""
        alarm_cfg = cfg.get("alarm", {})
        hist_cfg = cfg.get("hist", {})
        meta_cfg = cfg.get("meta", {})

        return Tag(
            path=cfg["path"],
            tag_type=TagType(cfg.get("type", "float")),
            eng_unit=cfg.get("eng_unit", ""),
            eng_lo=cfg.get("eng_lo", 0.0),
            eng_hi=cfg.get("eng_hi", 100.0),
            provider_id=cfg.get("provider_id"),
            addr=cfg.get("addr", ""),
            alarm=AlarmConfig(**alarm_cfg) if alarm_cfg else AlarmConfig(),
            hist=HistConfig(**hist_cfg) if hist_cfg else HistConfig(),
            meta=TagMeta(**meta_cfg) if meta_cfg else TagMeta(),
        )

    def bind_providers(self, providers: dict[int, Any]) -> None:
        """Bind tag providers."""
        self._providers = providers
        for tag in self._tags.values():
            if tag.provider_id is not None and tag.provider_id in providers:
                provider = providers[tag.provider_id]
                provider.register_tag(tag)
        log.info(f"Bound {len(providers)} providers")

    def bind_cache(self, cache: Any) -> None:
        """Bind tag cache for fast access."""
        self._cache = cache
        for tag in self._tags.values():
            cache.register(tag)

    def get(self, path: str) -> Optional[Tag]:
        """Get tag by path."""
        return self._tags.get(path)

    def set(self, path: str, value: Any) -> bool:
        """Set tag value (write-through to provider)."""
        tag = self._tags.get(path)
        if not tag:
            return False

        if tag.provider_id is not None and tag.provider_id in self._providers:
            provider = self._providers[tag.provider_id]
            return provider.write(tag, value)
        else:
            tag.update(value)
            return True

    def query(
        self,
        area: Optional[str] = None,
        unit: Optional[str] = None,
        module: Optional[str] = None,
        pattern: Optional[str] = None,
    ) -> list[Tag]:
        """Query tags by hierarchy or pattern."""
        results = []
        for tag in self._tags.values():
            if area and tag.area != area:
                continue
            if unit and tag.unit != unit:
                continue
            if module and tag.module != module:
                continue
            if pattern and pattern not in tag.path:
                continue
            results.append(tag)
        return results

    def subscribe(self, path: str, callback: Callable[[Tag], None]) -> Optional[Callable[[], None]]:
        """Subscribe to tag changes."""
        tag = self._tags.get(path)
        if tag:
            return tag.subscribe(callback)
        return None

    def list_paths(self) -> list[str]:
        """List all tag paths."""
        return list(self._tags.keys())

    async def poll_loop(self) -> None:
        """Main polling loop for provider updates."""
        self._running = True
        log.info("TagDB poll loop started")

        while self._running:
            for provider in self._providers.values():
                try:
                    await provider.poll()
                except Exception as e:
                    log.error(f"Provider poll error: {e}")

            await asyncio.sleep(self._poll_interval_ms / 1000)

    def stop(self) -> None:
        """Stop the poll loop."""
        self._running = False

    def __len__(self) -> int:
        return len(self._tags)

    def __iter__(self):
        return iter(self._tags.values())
