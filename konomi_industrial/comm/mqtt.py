"""
MQTT Bridge - Lightweight messaging for IoT/IIoT.

Topic scheme:
  {site}/{area}/{unit}/{point}/{type}

Types:
  pv - Process value (read)
  sp - Setpoint (write)
  cmd - Command
  sts - Status
  alarm - Alarm notification
  event - Event notification
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any, Callable, Optional

if TYPE_CHECKING:
    from konomi_industrial.tags.tagdb import TagDB, Tag

log = logging.getLogger(__name__)


class MQTTBridge:
    """
    MQTT bridge for tag publishing/subscribing.

    Publishes tag changes and subscribes to setpoint commands.
    """

    def __init__(self, config: dict) -> None:
        self._config = config
        self._broker = config.get("broker", "localhost")
        self._port = config.get("port", 1883)
        self._client_id = config.get("client_id", "konomi-bridge")
        self._qos = config.get("qos", 1)
        self._base_topic = config.get("base_topic", "konomi")
        self._client: Optional[Any] = None
        self._tagdb: Optional[TagDB] = None
        self._subscriptions: dict[str, Callable] = {}
        self._running = False

    async def start(self, tagdb: TagDB) -> None:
        """Start MQTT bridge."""
        log.info(f"Starting MQTT bridge to {self._broker}:{self._port}")

        self._tagdb = tagdb

        # In production, would use aiomqtt:
        # import aiomqtt
        # self._client = aiomqtt.Client(self._broker, self._port, self._client_id)
        # await self._client.connect()

        # Subscribe to all tag changes
        for tag in tagdb:
            tag.subscribe(self._on_tag_change)

        # Subscribe to setpoint topics
        # await self._client.subscribe(f"{self._base_topic}/+/+/+/+/sp")

        self._running = True
        log.info("MQTT bridge started")

    async def stop(self) -> None:
        """Stop MQTT bridge."""
        if self._client:
            # await self._client.disconnect()
            pass
        self._running = False
        log.info("MQTT bridge stopped")

    def _on_tag_change(self, tag: Tag) -> None:
        """Handle tag change - publish to MQTT."""
        if not self._running:
            return

        topic = self._tag_to_topic(tag.path, "pv")
        payload = self._encode_value(tag)

        # Async publish would be:
        # asyncio.create_task(self._publish(topic, payload))
        log.debug(f"MQTT publish: {topic}")

    def _tag_to_topic(self, tag_path: str, msg_type: str) -> str:
        """Convert tag path to MQTT topic."""
        # Replace / with MQTT separator
        path_parts = tag_path.replace("/", "/")
        return f"{self._base_topic}/{path_parts}/{msg_type}"

    def _topic_to_tag(self, topic: str) -> tuple[str, str]:
        """Convert MQTT topic to tag path and type."""
        parts = topic.split("/")
        if len(parts) >= 2:
            msg_type = parts[-1]
            tag_path = "/".join(parts[1:-1])
            return tag_path, msg_type
        return "", ""

    def _encode_value(self, tag: Tag) -> bytes:
        """Encode tag value for MQTT payload."""
        payload = {
            "value": tag.value,
            "quality": tag.quality.value if tag.quality else "unknown",
            "timestamp": tag.timestamp.isoformat() if tag.timestamp else None,
        }
        return json.dumps(payload).encode("utf-8")

    def _decode_value(self, payload: bytes) -> dict:
        """Decode MQTT payload."""
        try:
            return json.loads(payload.decode("utf-8"))
        except json.JSONDecodeError:
            # Try plain value
            text = payload.decode("utf-8")
            try:
                return {"value": float(text)}
            except ValueError:
                return {"value": text}

    async def _on_message(self, topic: str, payload: bytes) -> None:
        """Handle incoming MQTT message."""
        tag_path, msg_type = self._topic_to_tag(topic)

        if msg_type == "sp" and self._tagdb:
            # Setpoint write
            data = self._decode_value(payload)
            value = data.get("value")
            if value is not None:
                self._tagdb.set(tag_path, value)
                log.debug(f"MQTT setpoint: {tag_path} = {value}")

        elif msg_type == "cmd" and self._tagdb:
            # Command (handled by equipment)
            log.debug(f"MQTT command: {tag_path}")

    async def publish_alarm(self, alarm: dict) -> None:
        """Publish alarm notification."""
        if not self._running:
            return

        topic = f"{self._base_topic}/alarms/{alarm.get('tag', 'unknown')}"
        payload = json.dumps(alarm).encode("utf-8")
        # await self._client.publish(topic, payload, qos=self._qos)
        log.debug(f"MQTT alarm: {topic}")

    async def publish_event(self, event: dict) -> None:
        """Publish event notification."""
        if not self._running:
            return

        topic = f"{self._base_topic}/events/{event.get('type', 'unknown')}"
        payload = json.dumps(event).encode("utf-8")
        # await self._client.publish(topic, payload, qos=self._qos)
        log.debug(f"MQTT event: {topic}")

    @property
    def is_running(self) -> bool:
        return self._running
