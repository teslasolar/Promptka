"""
Tag Providers - Data source abstractions.

PROVIDERS:
  [0]: SIM    = simulated, internal, test
  [1]: OPC    = opcua://server:4840, browse, subscribe
  [2]: MQTT   = mqtt://broker:1883, topic_map, qos
  [3]: MODBUS = modbus://plc:502, register_map
  [4]: FILE   = csv/json, poll_ms, path
  [5]: CALC   = expression, inputs[], rate_ms
  [6]: MEM    = volatile, no persist
"""

from __future__ import annotations

import logging
from typing import Any

from konomi_industrial.tags.providers.base import Provider
from konomi_industrial.tags.providers.sim import SimProvider
from konomi_industrial.tags.providers.opc import OPCProvider
from konomi_industrial.tags.providers.mqtt import MQTTProvider
from konomi_industrial.tags.providers.modbus import ModbusProvider
from konomi_industrial.tags.providers.calc import CalcProvider

log = logging.getLogger(__name__)

PROVIDER_TYPES = {
    0: SimProvider,
    1: OPCProvider,
    2: MQTTProvider,
    3: ModbusProvider,
    5: CalcProvider,
}


async def init_providers(config: dict) -> dict[int, Provider]:
    """Initialize all configured providers."""
    providers: dict[int, Provider] = {}

    for provider_id, provider_cfg in config.items():
        pid = int(provider_id)
        ptype = provider_cfg.get("type", pid)

        if ptype in PROVIDER_TYPES:
            provider_class = PROVIDER_TYPES[ptype]
            provider = provider_class(pid, provider_cfg)
            await provider.connect()
            providers[pid] = provider
            log.info(f"Initialized provider [{pid}]: {provider_class.__name__}")
        else:
            log.warning(f"Unknown provider type: {ptype}")

    # Always have a SIM provider for testing
    if 0 not in providers:
        sim = SimProvider(0, {})
        await sim.connect()
        providers[0] = sim
        log.info("Initialized default SIM provider")

    return providers


__all__ = [
    "Provider",
    "SimProvider",
    "OPCProvider",
    "MQTTProvider",
    "ModbusProvider",
    "CalcProvider",
    "init_providers",
]
