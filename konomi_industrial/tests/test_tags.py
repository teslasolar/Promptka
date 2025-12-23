"""Tests for TagDB and providers."""

import pytest
from datetime import datetime

from konomi_industrial.tags.tagdb import TagDB, Tag, TagType, Quality, AlarmConfig, HistConfig
from konomi_industrial.tags.cache import TagCache
from konomi_industrial.tags.providers.sim import SimProvider


class TestTag:
    """Test Tag entity."""

    def test_create_tag(self):
        """Test tag creation."""
        tag = Tag(
            path="Plant1/Area1/Unit1/Level/PV",
            tag_type=TagType.FLOAT,
            eng_unit="%",
            eng_lo=0.0,
            eng_hi=100.0,
        )

        assert tag.path == "Plant1/Area1/Unit1/Level/PV"
        assert tag.tag_type == TagType.FLOAT
        assert tag.value is None
        assert tag.quality == Quality.NOT_CONNECTED

    def test_tag_update(self):
        """Test tag value update."""
        tag = Tag(path="Test/Tag")
        received = []

        tag.subscribe(lambda t: received.append(t.value))
        tag.update(42.5, Quality.GOOD)

        assert tag.value == 42.5
        assert tag.quality == Quality.GOOD
        assert tag.timestamp is not None
        assert received == [42.5]

    def test_tag_hierarchy(self):
        """Test tag path parsing."""
        tag = Tag(path="ACME/Plant1/Packaging/Line3/Filler/Tank1/Level/PV")

        assert tag.hierarchy == [
            "ACME", "Plant1", "Packaging", "Line3",
            "Filler", "Tank1", "Level", "PV"
        ]
        assert tag.area == "Packaging"


class TestTagDB:
    """Test TagDB."""

    @pytest.mark.asyncio
    async def test_load_tags(self):
        """Test loading tags from config."""
        tagdb = TagDB()
        await tagdb.load({
            "tags": [
                {"path": "Test/Tag1", "type": "float", "eng_unit": "%"},
                {"path": "Test/Tag2", "type": "bool"},
            ]
        })

        assert len(tagdb) == 2
        assert tagdb.get("Test/Tag1") is not None
        assert tagdb.get("Test/Tag2") is not None

    def test_query_tags(self):
        """Test tag queries."""
        tagdb = TagDB()
        tagdb._tags = {
            "Plant/Area1/Unit1/Tag": Tag(path="Plant/Area1/Unit1/Tag"),
            "Plant/Area1/Unit2/Tag": Tag(path="Plant/Area1/Unit2/Tag"),
            "Plant/Area2/Unit1/Tag": Tag(path="Plant/Area2/Unit1/Tag"),
        }

        results = tagdb.query(pattern="Area1")
        assert len(results) == 2


class TestSimProvider:
    """Test SimProvider."""

    @pytest.mark.asyncio
    async def test_connect(self):
        """Test provider connection."""
        provider = SimProvider(0, {})
        result = await provider.connect()

        assert result is True
        assert provider.connected is True

    @pytest.mark.asyncio
    async def test_read_write(self):
        """Test read/write operations."""
        provider = SimProvider(0, {})
        await provider.connect()

        tag = Tag(path="Test/Tag", tag_type=TagType.FLOAT, eng_lo=0, eng_hi=100)

        # Write a value
        await provider.write(tag, 50.0)

        # Read it back
        value = await provider.read(tag)
        assert value == 50.0

    @pytest.mark.asyncio
    async def test_inject_value(self):
        """Test value injection."""
        provider = SimProvider(0, {})
        await provider.connect()

        tag = Tag(path="Test/Tag")
        provider.register_tag(tag)
        provider.inject_value("Test/Tag", 123.45)

        value = await provider.read(tag)
        assert value == 123.45


class TestTagCache:
    """Test TagCache."""

    def test_register_and_get(self):
        """Test cache registration."""
        cache = TagCache()
        tag = Tag(path="Test/Tag", value=42.0)

        cache.register(tag)
        entry = cache.get("Test/Tag")

        assert entry is not None
        assert entry.value == 42.0

    def test_subscription(self):
        """Test cache subscriptions."""
        cache = TagCache()
        tag = Tag(path="Test/Tag")
        cache.register(tag)

        received = []
        cache.subscribe("Test/Tag", lambda e: received.append(e.value))

        tag.update(100.0)

        assert received == [100.0]
