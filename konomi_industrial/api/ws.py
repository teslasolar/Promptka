"""
WebSocket API - Real-time updates.

Messages:
  {a:"subscribe", tags:["path1","path2"]} - Subscribe to tags
  {a:"unsubscribe", tags:["path1"]} - Unsubscribe from tags
  {a:"command", equipment:"path", cmd:"start"} - Execute command
  {a:"alarm_ack", id:"uuid"} - Acknowledge alarm
  {a:"write", tag:"path", value:123} - Write tag value

Server pushes:
  {type:"tag", path:"...", value:..., quality:"...", ts:"..."}
  {type:"alarm", alarm:{...}}
  {type:"state", equipment:"...", state:"...", mode:"..."}
  {type:"batch", batch_id:"...", state:"...", phase:"..."}
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Optional, Set

if TYPE_CHECKING:
    from konomi_industrial.tags.tagdb import TagDB, Tag
    from konomi_industrial.equipment.model import EquipmentTree
    from konomi_industrial.alarms.manager import AlarmManager

log = logging.getLogger(__name__)


@dataclass
class WebSocketClient:
    """Represents a connected WebSocket client."""
    client_id: str
    subscribed_tags: Set[str] = field(default_factory=set)
    send_func: Optional[Callable] = None

    async def send(self, message: dict) -> None:
        """Send message to client."""
        if self.send_func:
            try:
                await self.send_func(json.dumps(message))
            except Exception as e:
                log.error(f"WebSocket send error: {e}")


class WebSocketHandler:
    """
    WebSocket handler for real-time updates.

    Manages client connections and subscriptions.
    """

    def __init__(
        self,
        tagdb: TagDB,
        equipment: EquipmentTree,
        alarms: AlarmManager,
    ) -> None:
        self._tagdb = tagdb
        self._equipment = equipment
        self._alarms = alarms
        self._clients: dict[str, WebSocketClient] = {}
        self._tag_subscribers: dict[str, set[str]] = {}  # tag_path -> client_ids
        self._unsubscribe_funcs: dict[str, Callable] = {}

    async def on_connect(
        self,
        client_id: str,
        send_func: Callable,
    ) -> None:
        """Handle new WebSocket connection."""
        client = WebSocketClient(client_id=client_id, send_func=send_func)
        self._clients[client_id] = client
        log.info(f"WebSocket client connected: {client_id}")

        # Send initial state
        await client.send({
            "type": "connected",
            "client_id": client_id,
        })

    async def on_disconnect(self, client_id: str) -> None:
        """Handle WebSocket disconnection."""
        client = self._clients.pop(client_id, None)
        if client:
            # Remove from all subscriptions
            for tag_path in client.subscribed_tags:
                if tag_path in self._tag_subscribers:
                    self._tag_subscribers[tag_path].discard(client_id)

        log.info(f"WebSocket client disconnected: {client_id}")

    async def on_message(
        self,
        client_id: str,
        message: str,
    ) -> Optional[dict]:
        """Handle incoming WebSocket message."""
        client = self._clients.get(client_id)
        if not client:
            return {"error": "Client not found"}

        try:
            data = json.loads(message)
        except json.JSONDecodeError:
            return {"error": "Invalid JSON"}

        action = data.get("a") or data.get("action")

        if action == "subscribe":
            return await self._handle_subscribe(client, data)
        elif action == "unsubscribe":
            return await self._handle_unsubscribe(client, data)
        elif action == "command":
            return await self._handle_command(client, data)
        elif action == "alarm_ack":
            return await self._handle_alarm_ack(client, data)
        elif action == "write":
            return await self._handle_write(client, data)
        else:
            return {"error": f"Unknown action: {action}"}

    async def _handle_subscribe(
        self,
        client: WebSocketClient,
        data: dict,
    ) -> dict:
        """Handle tag subscription request."""
        tags = data.get("tags", [])
        subscribed = []

        for tag_path in tags:
            if tag_path in client.subscribed_tags:
                continue

            tag = self._tagdb.get(tag_path)
            if tag:
                # Add to client subscriptions
                client.subscribed_tags.add(tag_path)

                # Add to tag subscribers
                if tag_path not in self._tag_subscribers:
                    self._tag_subscribers[tag_path] = set()
                    # Subscribe to tag changes
                    unsub = tag.subscribe(
                        lambda t, path=tag_path: asyncio.create_task(
                            self._broadcast_tag_change(path, t)
                        )
                    )
                    self._unsubscribe_funcs[tag_path] = unsub

                self._tag_subscribers[tag_path].add(client.client_id)
                subscribed.append(tag_path)

                # Send current value
                await client.send({
                    "type": "tag",
                    "path": tag_path,
                    "value": tag.value,
                    "quality": tag.quality.value if tag.quality else None,
                    "ts": tag.timestamp.isoformat() if tag.timestamp else None,
                })

        return {"action": "subscribed", "tags": subscribed}

    async def _handle_unsubscribe(
        self,
        client: WebSocketClient,
        data: dict,
    ) -> dict:
        """Handle tag unsubscription request."""
        tags = data.get("tags", [])
        unsubscribed = []

        for tag_path in tags:
            if tag_path in client.subscribed_tags:
                client.subscribed_tags.remove(tag_path)

                if tag_path in self._tag_subscribers:
                    self._tag_subscribers[tag_path].discard(client.client_id)

                    # If no more subscribers, unsubscribe from tag
                    if not self._tag_subscribers[tag_path]:
                        unsub = self._unsubscribe_funcs.pop(tag_path, None)
                        if unsub:
                            unsub()
                        del self._tag_subscribers[tag_path]

                unsubscribed.append(tag_path)

        return {"action": "unsubscribed", "tags": unsubscribed}

    async def _handle_command(
        self,
        client: WebSocketClient,
        data: dict,
    ) -> dict:
        """Handle equipment command."""
        equipment_path = data.get("equipment")
        command = data.get("cmd")

        eq = self._equipment.get(equipment_path)
        if not eq:
            return {"error": f"Equipment not found: {equipment_path}"}

        try:
            if command == "start":
                success = await eq.start()
            elif command == "stop":
                success = await eq.stop()
            elif command == "hold":
                success = await eq.hold()
            elif command == "unhold":
                success = await eq.unhold()
            elif command == "abort":
                success = await eq.abort()
            elif command == "reset":
                success = await eq.reset()
            else:
                return {"error": f"Unknown command: {command}"}

            return {
                "action": "command_result",
                "success": success,
                "equipment": equipment_path,
                "command": command,
                "new_state": eq.state.value,
            }
        except Exception as e:
            return {"error": str(e)}

    async def _handle_alarm_ack(
        self,
        client: WebSocketClient,
        data: dict,
    ) -> dict:
        """Handle alarm acknowledgment."""
        alarm_id = data.get("id")
        user = data.get("user", client.client_id)
        comment = data.get("comment", "")

        success = self._alarms.acknowledge(alarm_id, user, comment)
        return {
            "action": "alarm_ack_result",
            "success": success,
            "alarm_id": alarm_id,
        }

    async def _handle_write(
        self,
        client: WebSocketClient,
        data: dict,
    ) -> dict:
        """Handle tag write request."""
        tag_path = data.get("tag")
        value = data.get("value")

        success = self._tagdb.set(tag_path, value)
        return {
            "action": "write_result",
            "success": success,
            "tag": tag_path,
            "value": value,
        }

    async def _broadcast_tag_change(
        self,
        tag_path: str,
        tag: Tag,
    ) -> None:
        """Broadcast tag change to subscribed clients."""
        client_ids = self._tag_subscribers.get(tag_path, set())

        message = {
            "type": "tag",
            "path": tag_path,
            "value": tag.value,
            "quality": tag.quality.value if tag.quality else None,
            "ts": tag.timestamp.isoformat() if tag.timestamp else None,
        }

        for client_id in client_ids:
            client = self._clients.get(client_id)
            if client:
                await client.send(message)

    async def broadcast_alarm(self, alarm: dict) -> None:
        """Broadcast alarm to all clients."""
        message = {"type": "alarm", "alarm": alarm}
        for client in self._clients.values():
            await client.send(message)

    async def broadcast_state_change(
        self,
        equipment_path: str,
        state: str,
        mode: str,
    ) -> None:
        """Broadcast equipment state change."""
        message = {
            "type": "state",
            "equipment": equipment_path,
            "state": state,
            "mode": mode,
        }
        for client in self._clients.values():
            await client.send(message)

    def get_stats(self) -> dict:
        """Get WebSocket statistics."""
        return {
            "connected_clients": len(self._clients),
            "total_subscriptions": sum(
                len(c.subscribed_tags) for c in self._clients.values()
            ),
            "tags_with_subscribers": len(self._tag_subscribers),
        }
