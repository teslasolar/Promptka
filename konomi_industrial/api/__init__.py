"""
API Module - REST and WebSocket interfaces.

REST:8080
  /tags - Tag CRUD and history
  /equipment - Equipment tree and state
  /recipes - Recipe library and batches
  /alarms - Alarm management
  /views - HMI view configuration

WS:8080/ws
  subscribe - Tag subscriptions
  command - Equipment commands
  alarm_ack - Alarm acknowledgment
"""

from konomi_industrial.api.rest import create_rest_app
from konomi_industrial.api.ws import WebSocketHandler

__all__ = ["create_api", "create_rest_app", "WebSocketHandler"]


def create_api(tagdb, equipment, recipes, alarms, historian, views):
    """Create the API server."""
    from konomi_industrial.api.rest import create_rest_app
    return create_rest_app(tagdb, equipment, recipes, alarms, historian, views)
