"""
Communication Module (θ) - Industrial protocols.

OPC-UA:
  - Address space mapping to equipment tree
  - Node types: folder, object, variable, method
  - Subscriptions with monitored items
  - Browse capabilities

MQTT:
  - Topic scheme: site/area/unit/point/type
  - Types: pv, sp, cmd, sts, alarm, event
  - QoS levels: 0, 1, 2
  - Retained messages, LWT

INTERNAL:
  - Pub/sub for tag changes
  - Change detection with deadband
  - Bounded queues
"""

from konomi_industrial.comm.opcua import OPCUAServer
from konomi_industrial.comm.mqtt import MQTTBridge
from konomi_industrial.comm.pubsub import PubSub

__all__ = ["OPCUAServer", "MQTTBridge", "PubSub", "start_comm_layer"]


async def start_comm_layer(config: dict, equipment, tagdb) -> dict:
    """Start all communication services."""
    services = {}

    if config.get("opcua", {}).get("enabled", False):
        opcua = OPCUAServer(config.get("opcua", {}))
        await opcua.start(equipment, tagdb)
        services["opcua"] = opcua

    if config.get("mqtt", {}).get("enabled", False):
        mqtt = MQTTBridge(config.get("mqtt", {}))
        await mqtt.start(tagdb)
        services["mqtt"] = mqtt

    return services
