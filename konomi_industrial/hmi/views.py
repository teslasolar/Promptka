"""
HMI Views - ISA-101 view hierarchy.

Levels:
  L1: Plant Overview - enterprise/site level
  L2: Area View - process area level
  L3: Unit Faceplate - individual unit control
  L4: Detail Popup - parameter/diagnostic details
  L5: Trends/Diagnostics - historical analysis
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import IntEnum
from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    from konomi_industrial.tags.tagdb import TagDB

log = logging.getLogger(__name__)


class ViewLevel(IntEnum):
    """ISA-101 view levels."""
    L1_OVERVIEW = 1
    L2_AREA = 2
    L3_UNIT = 3
    L4_DETAIL = 4
    L5_DIAGNOSTIC = 5


@dataclass
class ViewBinding:
    """Tag binding for view element."""
    element_id: str
    tag_path: str
    property: str = "value"  # value, color, visibility
    format: str = ""  # e.g., "%.2f", "%d%%"
    unit: str = ""


@dataclass
class ViewNavigation:
    """Navigation links for a view."""
    parent: Optional[str] = None
    children: list[str] = field(default_factory=list)
    trends: list[str] = field(default_factory=list)
    related: list[str] = field(default_factory=list)


@dataclass
class View:
    """
    HMI View definition.

    Describes a screen/page in the HMI system.
    """

    id: str
    name: str
    level: ViewLevel = ViewLevel.L3_UNIT
    path: str = ""  # Equipment/area path

    # Layout
    template: str = ""  # Template reference
    width: int = 1920
    height: int = 1080

    # Content
    elements: list[dict] = field(default_factory=list)
    bindings: list[ViewBinding] = field(default_factory=list)

    # Navigation
    navigation: ViewNavigation = field(default_factory=ViewNavigation)

    # Runtime
    _resolved_bindings: dict[str, Any] = field(default_factory=dict)

    def bind(self, tagdb: TagDB) -> None:
        """Resolve tag bindings."""
        for binding in self.bindings:
            tag = tagdb.get(binding.tag_path)
            if tag:
                self._resolved_bindings[binding.element_id] = {
                    "tag": tag,
                    "property": binding.property,
                    "format": binding.format,
                    "unit": binding.unit,
                }

    def get_value(self, element_id: str) -> Any:
        """Get current value for an element."""
        binding = self._resolved_bindings.get(element_id)
        if binding and binding["tag"]:
            value = binding["tag"].value
            if binding["format"] and value is not None:
                try:
                    return binding["format"] % value
                except (TypeError, ValueError):
                    pass
            return value
        return None

    def to_dict(self) -> dict:
        """Serialize view for client."""
        return {
            "id": self.id,
            "name": self.name,
            "level": self.level.value,
            "path": self.path,
            "template": self.template,
            "width": self.width,
            "height": self.height,
            "elements": self.elements,
            "bindings": [
                {
                    "element_id": b.element_id,
                    "tag_path": b.tag_path,
                    "property": b.property,
                    "format": b.format,
                    "unit": b.unit,
                }
                for b in self.bindings
            ],
            "navigation": {
                "parent": self.navigation.parent,
                "children": self.navigation.children,
                "trends": self.navigation.trends,
            },
        }


class ViewManager:
    """
    Manages HMI views.

    Handles view loading, binding, and navigation.
    """

    def __init__(self) -> None:
        self._views: dict[str, View] = {}
        self._by_level: dict[ViewLevel, list[View]] = {}
        self._by_path: dict[str, list[View]] = {}
        self._tagdb: Optional[TagDB] = None

    async def load(self, config: dict) -> None:
        """Load views from configuration."""
        views_config = config.get("views", [])

        for view_cfg in views_config:
            view = self._create_view(view_cfg)
            self._views[view.id] = view

            # Index by level
            level = view.level
            if level not in self._by_level:
                self._by_level[level] = []
            self._by_level[level].append(view)

            # Index by path
            if view.path:
                if view.path not in self._by_path:
                    self._by_path[view.path] = []
                self._by_path[view.path].append(view)

        log.info(f"ViewManager loaded {len(self._views)} views")

    def _create_view(self, cfg: dict) -> View:
        """Create view from configuration."""
        bindings = [
            ViewBinding(**b) for b in cfg.get("bindings", [])
        ]
        nav_cfg = cfg.get("navigation", {})
        navigation = ViewNavigation(
            parent=nav_cfg.get("parent"),
            children=nav_cfg.get("children", []),
            trends=nav_cfg.get("trends", []),
            related=nav_cfg.get("related", []),
        )

        return View(
            id=cfg["id"],
            name=cfg.get("name", cfg["id"]),
            level=ViewLevel(cfg.get("level", 3)),
            path=cfg.get("path", ""),
            template=cfg.get("template", ""),
            width=cfg.get("width", 1920),
            height=cfg.get("height", 1080),
            elements=cfg.get("elements", []),
            bindings=bindings,
            navigation=navigation,
        )

    def bind_tags(self, tagdb: TagDB) -> None:
        """Bind all views to TagDB."""
        self._tagdb = tagdb
        for view in self._views.values():
            view.bind(tagdb)

    def get(self, view_id: str) -> Optional[View]:
        """Get view by ID."""
        return self._views.get(view_id)

    def get_by_level(self, level: ViewLevel) -> list[View]:
        """Get views at a specific level."""
        return self._by_level.get(level, [])

    def get_by_path(self, path: str) -> list[View]:
        """Get views for an equipment path."""
        return self._by_path.get(path, [])

    def get_overview(self) -> Optional[View]:
        """Get L1 overview view."""
        views = self.get_by_level(ViewLevel.L1_OVERVIEW)
        return views[0] if views else None

    def navigate(self, from_view: str, direction: str) -> Optional[View]:
        """Navigate from a view."""
        view = self._views.get(from_view)
        if not view:
            return None

        if direction == "parent" and view.navigation.parent:
            return self._views.get(view.navigation.parent)
        elif direction == "child" and view.navigation.children:
            return self._views.get(view.navigation.children[0])

        return None

    def list_views(self) -> list[dict]:
        """List all views (summary)."""
        return [
            {
                "id": v.id,
                "name": v.name,
                "level": v.level.value,
                "path": v.path,
            }
            for v in self._views.values()
        ]
