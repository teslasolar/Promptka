"""
MQTT Provider - Lightweight messaging protocol.

Provider ID: 2
Connection: mqtt://broker:1883

Topic scheme: site/area/unit/point/type
Types: pv, sp, cmd, sts, alarm, event
QoS levels: 0=fire-forget, 1=ack, 2=exactly-once
Features: retain, LWT (Last Will and Testament)
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any, Callable, Optional

from konomi_industrial.tags.providers.base import Provider

if TYPE_CHECKING:
    from konomi_industrial.tags.tagdb import Tag

log = logging.getLogger(__name__)


class MQTTProvider(Provider):
    """MQTT data provider."""

    def __init__(self, provider_id: int, config: dict) -> None:
        super().__init__(provider_id, config)
        self._broker = config.get("broker", "localhost")
        self._port = config.get("port", 1883)
        self._client_id = config.get("client_id", f"konomi_{provider_id}")
        self._qos = config.get("qos", 1)
        self._client: Optional[Any] = None
        self._topic_map: dict[str, str] = {}  # tag_path -> topic
        self._subscriptions: dict[str, Callable] = {}

    async def connect(self) -> bool:
        """Connect to MQTT broker."""
        try:
            # Note: Actual implementation would use aiomqtt or paho-mqtt
            # import aiomqtt
            # self._client = aiomqtt.Client(self._broker, self._port, self._client_id)
            # await self._client.connect()
            log.info(f"MQTT connecting to {self._broker}:{self._port}")
            self._connected = True
            return True
        except Exception as e:
            log.error(f"MQTT connection failed: {e}")
            self._connected = False
            return False

    async def disconnect(self) -> None:
        """Disconnect from MQTT broker."""
        if self._client:
            try:
                # await self._client.disconnect()
                pass
            except Exception as e:
                log.error(f"MQTT disconnect error: {e}")
        self._connected = False
        self._subscriptions.clear()

    async def read(self, tag: Tag) -> Any:
        """
        Read last retained value from topic.

        MQTT is push-based, so this returns cached value.
        """
        # Return cached value from subscription
        return getattr(tag, "_mqtt_last_value", None)

    async def write(self, tag: Tag, value: Any) -> bool:
        """Publish value to MQTT topic."""
        if not self._connected:
            return False

        try:
            topic = self._get_topic(tag, "sp")  # Write to setpoint topic
            payload = self._encode_value(value)
            # await self._client.publish(topic, payload, qos=self._qos, retain=True)
            log.debug(f"MQTT publish: {topic} = {payload}")
            tag.update(value)
            return True
        except Exception as e:
            log.error(f"MQTT publish error for {tag.path}: {e}")
            return False

    def register_tag(self, tag: Tag) -> None:
        """Register tag and subscribe to its topic."""
        super().register_tag(tag)
        topic = self._get_topic(tag, "pv")
        self._topic_map[tag.path] = topic
        # Subscribe to topic
        self._subscribe_topic(topic, tag)

    def _subscribe_topic(self, topic: str, tag: Tag) -> None:
        """Subscribe to MQTT topic for tag."""
        async def on_message(msg: Any) -> None:
            try:
                value = self._decode_value(msg.payload)
                from konomi_industrial.tags.tagdb import Quality
                tag._mqtt_last_value = value
                tag.update(value, Quality.GOOD)
            except Exception as e:
                log.error(f"MQTT message decode error: {e}")

        self._subscriptions[topic] = on_message
        log.debug(f"MQTT subscribed: {topic}")

    def _get_topic(self, tag: Tag, suffix: str) -> str:
        """
        Build MQTT topic from tag path.

        Format: site/area/unit/point/type
        """
        if tag.addr:
            # Use configured topic
            return f"{tag.addr}/{suffix}"

        # Build from path
        parts = tag.path.replace("/", "/").split("/")
        return "/".join(parts) + f"/{suffix}"

    def _encode_value(self, value: Any) -> bytes:
        """Encode value for MQTT payload."""
        if isinstance(value, (dict, list)):
            return json.dumps(value).encode("utf-8")
        return str(value).encode("utf-8")

    def _decode_value(self, payload: bytes) -> Any:
        """Decode MQTT payload to value."""
        text = payload.decode("utf-8")
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # Try to parse as number
            try:
                if "." in text:
                    return float(text)
                return int(text)
            except ValueError:
                return text

    async def poll(self) -> None:
        """MQTT is push-based, no polling needed."""
        pass  # Messages handled by subscription callbacks

    async def publish_event(self, topic: str, event: dict) -> None:
        """Publish an event message."""
        if not self._connected:
            return

        try:
            payload = json.dumps(event).encode("utf-8")
            # await self._client.publish(topic, payload, qos=self._qos)
            log.debug(f"MQTT event: {topic}")
        except Exception as e:
            log.error(f"MQTT event publish error: {e}")
