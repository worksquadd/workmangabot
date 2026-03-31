"""Unit tests for the SQLite cache backend."""

from pathlib import Path

import pytest

from manga_sdk.core.cache import SQLiteCache


@pytest.mark.asyncio
async def test_sqlite_cache_round_trip(tmp_path: Path) -> None:
    """Persist and load normalized JSON payloads.

    Args:
        tmp_path: Temporary test directory.

    Returns:
        None.
    """

    cache = SQLiteCache(tmp_path / "cache.sqlite")
    payload = {"results": [{"id": "42"}]}

    await cache.set_json("search:solo", payload)

    assert await cache.get_json("search:solo") == payload
    assert await cache.get_json("missing") is None
