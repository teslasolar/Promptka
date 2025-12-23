"""
Graphic Elements - ISA-101 compliant visual components.

Shape types represent equipment:
- Tank, Vessel
- Valve (gate, ball, control)
- Pump, Motor
- Conveyor
- Sensor, Indicator
- Pipe, Connection
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    from konomi_industrial.tags.tagdb import Tag


class Shape(str, Enum):
    """Equipment shape types."""
    TANK = "tank"
    VESSEL = "vessel"
    VALVE = "valve"
    VALVE_CONTROL = "valve_control"
    PUMP = "pump"
    MOTOR = "motor"
    CONVEYOR = "conveyor"
    SENSOR = "sensor"
    INDICATOR = "indicator"
    PIPE = "pipe"
    TEXT = "text"
    TREND = "trend"
    BUTTON = "button"
    INPUT = "input"
    RECTANGLE = "rectangle"
    CIRCLE = "circle"


class Anchor(str, Enum):
    """Position anchor points."""
    TOP_LEFT = "tl"
    TOP_CENTER = "tc"
    TOP_RIGHT = "tr"
    CENTER_LEFT = "cl"
    CENTER = "c"
    CENTER_RIGHT = "cr"
    BOTTOM_LEFT = "bl"
    BOTTOM_CENTER = "bc"
    BOTTOM_RIGHT = "br"


@dataclass
class Position:
    """Element position."""
    x: int = 0
    y: int = 0
    width: int = 100
    height: int = 100
    rotation: int = 0
    anchor: Anchor = Anchor.TOP_LEFT


@dataclass
class GraphicElement:
    """
    Visual graphic element.

    Represents a visual component on an HMI view.
    """

    id: str
    shape: Shape
    position: Position = field(default_factory=Position)

    # Appearance
    fill_color: str = "#808080"  # ISA-101 gray
    stroke_color: str = "#404040"
    stroke_width: int = 2
    opacity: float = 1.0

    # State bindings
    tag_path: Optional[str] = None
    state_property: str = "value"  # What property to read

    # Text
    text: str = ""
    font_size: int = 14
    font_family: str = "Arial"
    text_color: str = "#FFFFFF"

    # Interaction
    clickable: bool = False
    click_action: str = ""  # navigate, command, popup
    click_target: str = ""

    # Animation
    animation: str = ""  # rotate, blink, fill
    animation_speed: float = 1.0

    # Runtime
    _tag: Optional[Tag] = None
    _current_state: str = "normal"

    def bind(self, tag: Tag) -> None:
        """Bind element to a tag."""
        self._tag = tag
        tag.subscribe(self._on_tag_change)

    def _on_tag_change(self, tag: Tag) -> None:
        """Update element state on tag change."""
        from konomi_industrial.hmi.styles import ISA101Styles

        # Update color based on state
        if tag.value is not None:
            state = self._determine_state(tag)
            self._current_state = state
            self.fill_color = ISA101Styles.get_color(state)

    def _determine_state(self, tag: Tag) -> str:
        """Determine visual state from tag value."""
        if isinstance(tag.value, bool):
            return "running" if tag.value else "stopped"
        elif isinstance(tag.value, (int, float)):
            # Check alarm limits
            if tag.alarm.enable:
                if tag.alarm.hihi and tag.value >= tag.alarm.hihi:
                    return "fault"
                elif tag.alarm.hi and tag.value >= tag.alarm.hi:
                    return "warning"
                elif tag.alarm.lolo and tag.value <= tag.alarm.lolo:
                    return "fault"
                elif tag.alarm.lo and tag.value <= tag.alarm.lo:
                    return "warning"
            return "normal"
        return "normal"

    def get_value(self) -> Any:
        """Get current bound value."""
        if self._tag:
            return self._tag.value
        return None

    def to_dict(self) -> dict:
        """Serialize for rendering."""
        return {
            "id": self.id,
            "shape": self.shape.value,
            "position": {
                "x": self.position.x,
                "y": self.position.y,
                "width": self.position.width,
                "height": self.position.height,
                "rotation": self.position.rotation,
            },
            "fill_color": self.fill_color,
            "stroke_color": self.stroke_color,
            "stroke_width": self.stroke_width,
            "opacity": self.opacity,
            "tag_path": self.tag_path,
            "text": self.text,
            "font_size": self.font_size,
            "text_color": self.text_color,
            "clickable": self.clickable,
            "click_action": self.click_action,
            "click_target": self.click_target,
            "state": self._current_state,
            "value": self.get_value(),
        }


def create_tank(
    id: str,
    x: int,
    y: int,
    width: int = 80,
    height: int = 120,
    tag_path: str = None,
) -> GraphicElement:
    """Factory for tank element."""
    return GraphicElement(
        id=id,
        shape=Shape.TANK,
        position=Position(x=x, y=y, width=width, height=height),
        tag_path=tag_path,
    )


def create_valve(
    id: str,
    x: int,
    y: int,
    tag_path: str = None,
    control: bool = False,
) -> GraphicElement:
    """Factory for valve element."""
    return GraphicElement(
        id=id,
        shape=Shape.VALVE_CONTROL if control else Shape.VALVE,
        position=Position(x=x, y=y, width=40, height=40),
        tag_path=tag_path,
        clickable=True,
        click_action="command",
    )


def create_pump(
    id: str,
    x: int,
    y: int,
    tag_path: str = None,
) -> GraphicElement:
    """Factory for pump element."""
    return GraphicElement(
        id=id,
        shape=Shape.PUMP,
        position=Position(x=x, y=y, width=60, height=60),
        tag_path=tag_path,
        animation="rotate",
    )
