"""
ISA-101 Styles - Standardized color and style definitions.

ISA-101 principles:
- Gray background reduces eye fatigue
- Color conveys meaning, not decoration
- Consistent across all displays
- High contrast for critical information
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ColorMap(str, Enum):
    """ISA-101 color meanings."""
    NORMAL = "#808080"  # Gray - normal/inactive
    RUNNING = "#4CAF50"  # Green - running/active (subtle)
    STOPPED = "#606060"  # Dark gray - stopped
    FAULT = "#F44336"  # Red - fault/alarm
    WARNING = "#FF9800"  # Amber/Yellow - warning
    MAINTENANCE = "#2196F3"  # Blue - maintenance mode
    DISABLED = "#404040"  # Dark gray - disabled

    # Backgrounds
    BACKGROUND = "#303030"  # Dark gray background
    PANEL = "#404040"  # Panel background
    HIGHLIGHT = "#505050"  # Hover highlight

    # Text
    TEXT_PRIMARY = "#FFFFFF"  # White text
    TEXT_SECONDARY = "#B0B0B0"  # Gray text
    TEXT_ALARM = "#FF0000"  # Red alarm text

    # Status indicators
    GOOD = "#4CAF50"  # Green
    BAD = "#F44336"  # Red
    UNCERTAIN = "#FF9800"  # Amber


@dataclass
class FontStyle:
    """Font style definition."""
    family: str = "Arial"
    size: int = 14
    weight: str = "normal"  # normal, bold
    style: str = "normal"  # normal, italic


class ISA101Styles:
    """
    ISA-101 style manager.

    Provides consistent styling across all HMI elements.
    """

    # Color mappings for states
    STATE_COLORS = {
        "normal": ColorMap.NORMAL.value,
        "running": ColorMap.RUNNING.value,
        "stopped": ColorMap.STOPPED.value,
        "fault": ColorMap.FAULT.value,
        "faulted": ColorMap.FAULT.value,
        "warning": ColorMap.WARNING.value,
        "maint": ColorMap.MAINTENANCE.value,
        "maintenance": ColorMap.MAINTENANCE.value,
        "disabled": ColorMap.DISABLED.value,
        "idle": ColorMap.NORMAL.value,
        "execute": ColorMap.RUNNING.value,
        "held": ColorMap.WARNING.value,
        "aborted": ColorMap.FAULT.value,
    }

    # Alarm priority colors
    PRIORITY_COLORS = {
        1: "#FF0000",  # P1 - Red (emergency)
        2: "#FF6600",  # P2 - Orange (high)
        3: "#FFCC00",  # P3 - Yellow (medium)
        4: "#00CCFF",  # P4 - Cyan (low)
    }

    # Font styles
    FONTS = {
        "title": FontStyle("Arial", 24, "bold"),
        "header": FontStyle("Arial", 18, "bold"),
        "label": FontStyle("Arial", 14, "normal"),
        "value": FontStyle("Arial", 16, "bold"),
        "small": FontStyle("Arial", 12, "normal"),
        "alarm": FontStyle("Arial", 14, "bold"),
    }

    @classmethod
    def get_color(cls, state: str) -> str:
        """Get color for a state."""
        return cls.STATE_COLORS.get(state.lower(), ColorMap.NORMAL.value)

    @classmethod
    def get_priority_color(cls, priority: int) -> str:
        """Get color for alarm priority."""
        return cls.PRIORITY_COLORS.get(priority, "#808080")

    @classmethod
    def get_font(cls, style_name: str) -> FontStyle:
        """Get font style by name."""
        return cls.FONTS.get(style_name, cls.FONTS["label"])

    @classmethod
    def apply_theme(cls, element: dict) -> dict:
        """Apply ISA-101 theme to an element definition."""
        themed = element.copy()

        # Apply background
        if "background" not in themed:
            themed["background"] = ColorMap.PANEL.value

        # Apply text color
        if "text_color" not in themed:
            themed["text_color"] = ColorMap.TEXT_PRIMARY.value

        # Apply state color if state is present
        if "state" in themed:
            themed["fill_color"] = cls.get_color(themed["state"])

        return themed

    @classmethod
    def get_quality_color(cls, quality: str) -> str:
        """Get color for data quality."""
        quality_map = {
            "good": ColorMap.GOOD.value,
            "bad": ColorMap.BAD.value,
            "uncertain": ColorMap.UNCERTAIN.value,
        }
        return quality_map.get(quality.lower(), ColorMap.UNCERTAIN.value)


# CSS-like style definitions for export
CSS_STYLES = """
/* ISA-101 HMI Styles */

:root {
    --color-normal: #808080;
    --color-running: #4CAF50;
    --color-stopped: #606060;
    --color-fault: #F44336;
    --color-warning: #FF9800;
    --color-maint: #2196F3;
    --color-disabled: #404040;

    --bg-main: #303030;
    --bg-panel: #404040;
    --bg-highlight: #505050;

    --text-primary: #FFFFFF;
    --text-secondary: #B0B0B0;
    --text-alarm: #FF0000;

    --font-family: Arial, sans-serif;
}

.hmi-container {
    background-color: var(--bg-main);
    color: var(--text-primary);
    font-family: var(--font-family);
}

.hmi-panel {
    background-color: var(--bg-panel);
    border-radius: 4px;
    padding: 16px;
}

.state-normal { fill: var(--color-normal); }
.state-running { fill: var(--color-running); }
.state-stopped { fill: var(--color-stopped); }
.state-fault { fill: var(--color-fault); }
.state-warning { fill: var(--color-warning); }
.state-maint { fill: var(--color-maint); }

.priority-1 { color: #FF0000; }
.priority-2 { color: #FF6600; }
.priority-3 { color: #FFCC00; }
.priority-4 { color: #00CCFF; }

.alarm-active {
    animation: alarm-blink 0.5s infinite;
}

@keyframes alarm-blink {
    50% { opacity: 0.5; }
}
"""
