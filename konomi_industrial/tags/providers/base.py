"""
Base Provider - Abstract interface for tag data sources.

Provider responsibilities:
- connect(): Establish connection to data source
- disconnect(): Clean up connection
- read(tag): Read current value
- write(tag, value): Write value to source
- subscribe(tag): Register for change notifications
- poll(): Periodic update check
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Callable, Optional

if TYPE_CHECKING:
    from konomi_industrial.tags.tagdb import Tag


class Provider(ABC):
    """Abstract base class for tag providers."""

    def __init__(self, provider_id: int, config: dict) -> None:
        self.provider_id = provider_id
        self.config = config
        self._connected = False
        self._tags: dict[str, Tag] = {}

    @property
    def connected(self) -> bool:
        """Check if provider is connected."""
        return self._connected

    @abstractmethod
    async def connect(self) -> bool:
        """
        Establish connection to data source.

        Returns True on success.
        """
        pass

    @abstractmethod
    async def disconnect(self) -> None:
        """Clean up and close connection."""
        pass

    @abstractmethod
    async def read(self, tag: Tag) -> Any:
        """
        Read current value for tag.

        Returns the value or None on error.
        """
        pass

    @abstractmethod
    async def write(self, tag: Tag, value: Any) -> bool:
        """
        Write value to data source.

        Returns True on success.
        """
        pass

    def register_tag(self, tag: Tag) -> None:
        """Register a tag with this provider."""
        self._tags[tag.path] = tag

    def unregister_tag(self, tag: Tag) -> None:
        """Unregister a tag from this provider."""
        self._tags.pop(tag.path, None)

    async def poll(self) -> None:
        """
        Poll data source for updates.

        Default implementation reads all registered tags.
        Override for subscription-based providers.
        """
        for tag in self._tags.values():
            try:
                value = await self.read(tag)
                if value is not None:
                    from konomi_industrial.tags.tagdb import Quality
                    tag.update(value, Quality.GOOD)
            except Exception:
                from konomi_industrial.tags.tagdb import Quality
                tag.update(None, Quality.BAD)

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(id={self.provider_id})"
