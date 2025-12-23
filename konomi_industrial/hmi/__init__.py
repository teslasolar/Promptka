"""
HMI Module (γ) - ISA-101 compliant views.

PRINCIPLES:
  - Gray background (reduce fatigue)
  - Color = meaning only
  - Layers: L1=overview, L2=area, L3=unit, L4=detail, L5=diagnostic
  - Situational awareness > pretty
  - Consistency > novelty
  - Alarms: visible, distinct, actionable
  - Trends: accessible

VIEW_HIERARCHY:
  PLANT_OVERVIEW → AREA_VIEW → UNIT_FACEPLATE → DETAIL_POPUP → TREND/DIAGNOSTIC
       L1             L2           L3              L4              L5

COLOR_MAP:
  normal: gray
  running: green (subtle)
  stopped: gray
  fault: red
  warning: yellow
  maint: blue
  disabled: gray + strikethrough
"""

from konomi_industrial.hmi.views import ViewManager, View, ViewLevel
from konomi_industrial.hmi.graphics import GraphicElement, Shape
from konomi_industrial.hmi.faceplate import Faceplate
from konomi_industrial.hmi.styles import ISA101Styles, ColorMap

__all__ = [
    "ViewManager",
    "View",
    "ViewLevel",
    "GraphicElement",
    "Shape",
    "Faceplate",
    "ISA101Styles",
    "ColorMap",
]
