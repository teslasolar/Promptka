"""
Simulated Provider - Internal test data source.

Provider ID: 0
Purpose: Testing, development, simulation

Supports:
- Random value generation
- Ramp/sine wave simulation
- Manual value injection
- Playback from recorded data
"""

from __future__ import annotations

import math
import random
from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional

from konomi_industrial.tags.providers.base import Provider

if TYPE_CHECKING:
    from konomi_industrial.tags.tagdb import Tag


class SimProvider(Provider):
    """Simulated data provider for testing."""

    def __init__(self, provider_id: int, config: dict) -> None:
        super().__init__(provider_id, config)
        self._values: dict[str, Any] = {}
        self._modes: dict[str, str] = {}  # path -> mode (static, random, ramp, sine)
        self._start_time = datetime.utcnow()

    async def connect(self) -> bool:
        """Simulated connection always succeeds."""
        self._connected = True
        self._start_time = datetime.utcnow()
        return True

    async def disconnect(self) -> None:
        """Clean up simulated provider."""
        self._connected = False
        self._values.clear()
        self._modes.clear()

    async def read(self, tag: Tag) -> Any:
        """Read simulated value."""
        path = tag.path
        mode = self._modes.get(path, self._parse_mode(tag.addr))

        if mode == "static":
            return self._values.get(path, self._default_value(tag))
        elif mode == "random":
            return self._random_value(tag)
        elif mode == "ramp":
            return self._ramp_value(tag)
        elif mode == "sine":
            return self._sine_value(tag)
        else:
            return self._values.get(path, self._default_value(tag))

    async def write(self, tag: Tag, value: Any) -> bool:
        """Write to simulated value store."""
        self._values[tag.path] = value
        self._modes[tag.path] = "static"  # Switch to static after write
        tag.update(value)
        return True

    def _parse_mode(self, addr: str) -> str:
        """Parse simulation mode from address."""
        if not addr:
            return "random"
        parts = addr.lower().split(":")
        if len(parts) > 0:
            return parts[0]
        return "random"

    def _default_value(self, tag: Tag) -> Any:
        """Get default value for tag type."""
        from konomi_industrial.tags.tagdb import TagType

        if tag.tag_type == TagType.BOOL:
            return False
        elif tag.tag_type == TagType.INT:
            return 0
        elif tag.tag_type == TagType.FLOAT:
            return 0.0
        elif tag.tag_type == TagType.STRING:
            return ""
        elif tag.tag_type == TagType.ARRAY:
            return []
        return None

    def _random_value(self, tag: Tag) -> Any:
        """Generate random value within engineering limits."""
        from konomi_industrial.tags.tagdb import TagType

        if tag.tag_type == TagType.BOOL:
            return random.random() > 0.5
        elif tag.tag_type == TagType.INT:
            return random.randint(int(tag.eng_lo), int(tag.eng_hi))
        elif tag.tag_type == TagType.FLOAT:
            # Add some noise to previous value for realistic simulation
            prev = self._values.get(tag.path, (tag.eng_lo + tag.eng_hi) / 2)
            noise = (tag.eng_hi - tag.eng_lo) * 0.02 * (random.random() - 0.5)
            value = max(tag.eng_lo, min(tag.eng_hi, prev + noise))
            self._values[tag.path] = value
            return value
        return self._default_value(tag)

    def _ramp_value(self, tag: Tag) -> float:
        """Generate ramping value."""
        elapsed = (datetime.utcnow() - self._start_time).total_seconds()
        period = 60.0  # 60 second ramp cycle
        phase = (elapsed % period) / period
        return tag.eng_lo + (tag.eng_hi - tag.eng_lo) * phase

    def _sine_value(self, tag: Tag) -> float:
        """Generate sine wave value."""
        elapsed = (datetime.utcnow() - self._start_time).total_seconds()
        period = 60.0  # 60 second sine cycle
        amplitude = (tag.eng_hi - tag.eng_lo) / 2
        center = (tag.eng_hi + tag.eng_lo) / 2
        return center + amplitude * math.sin(2 * math.pi * elapsed / period)

    def set_mode(self, path: str, mode: str) -> None:
        """Set simulation mode for a tag."""
        self._modes[path] = mode

    def inject_value(self, path: str, value: Any) -> None:
        """Inject a specific value for testing."""
        self._values[path] = value
        self._modes[path] = "static"
