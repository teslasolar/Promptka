"""
Tags Module (β) - TagDB 3D with providers.

SCHEMA:
  tag = {
    path: "Area/Unit/Module/Point",
    type: bool|int|float|string|array,
    eng_unit, eng_lo, eng_hi,
    alarm: {enable, hi, hihi, lo, lolo, priority},
    hist: {enable, deadband, rate_ms},
    meta: {desc, design_doc, io_addr}
  }

PROVIDERS:
  [0]:SIM  = simulated, internal, test
  [1]:OPC  = opcua://server:4840
  [2]:MQTT = mqtt://broker:1883
  [3]:MODBUS = modbus://plc:502
  [4]:FILE = csv/json, poll_ms
  [5]:CALC = expression, inputs[]
  [6]:MEM  = volatile, no persist

HIERARCHY:
  Enterprise/Site/Area/Line/Cell/Unit/Module/Point
"""

from konomi_industrial.tags.tagdb import TagDB, Tag
from konomi_industrial.tags.cache import TagCache
from konomi_industrial.tags.providers import init_providers

__all__ = ["TagDB", "Tag", "TagCache", "init_providers"]
