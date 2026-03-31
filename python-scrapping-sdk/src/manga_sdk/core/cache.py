"""Cache backends used by the SDK."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Protocol


JSONValue = dict[str, Any] | list[Any]


class CacheBackend(Protocol):
    """Defines the minimal async cache contract for normalized payloads.

    Example:
        cache = SQLiteCache(Path(".cache/manga-sdk.sqlite"))
        payload = await cache.get_json("search:solo")
    """

    async def get_json(self, key: str) -> JSONValue | None:
        """Load a JSON payload from cache.

        Args:
            key: Cache key.

        Returns:
            Cached JSON payload or `None`.
        """

    async def set_json(self, key: str, payload: JSONValue) -> None:
        """Persist a JSON payload in cache.

        Args:
            key: Cache key.
            payload: JSON-serializable value.

        Returns:
            None.
        """


class SQLiteCache:
    """Stores normalized provider payloads in a local SQLite database.

    Example:
        cache = SQLiteCache(Path(".cache/manga-sdk.sqlite"))
        await cache.set_json("title:123", {"id": "123"})
    """

    def __init__(self, path: Path) -> None:
        """Configure the cache file location.

        Args:
            path: Target SQLite database path.

        Returns:
            None.
        """

        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialized = False

    async def initialize(self) -> None:
        """Create the cache schema when needed.

        Args:
            None.

        Returns:
            None.
        """

        if self._initialized:
            return
        self._initialize_sync()
        self._initialized = True

    async def get_json(self, key: str) -> JSONValue | None:
        """Load a JSON payload from cache.

        Args:
            key: Cache key.

        Returns:
            Cached JSON payload or `None`.
        """

        await self.initialize()
        return self._get_json_sync(key)

    async def set_json(self, key: str, payload: JSONValue) -> None:
        """Persist a JSON payload in cache.

        Args:
            key: Cache key.
            payload: JSON-serializable value.

        Returns:
            None.
        """

        await self.initialize()
        self._set_json_sync(key, payload)

    def _initialize_sync(self) -> None:
        """Create the cache schema synchronously.

        Args:
            None.

        Returns:
            None.
        """

        with sqlite3.connect(self.path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS cache (
                    cache_key TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                )
                """
            )
            connection.commit()

    def _get_json_sync(self, key: str) -> JSONValue | None:
        """Read a JSON payload synchronously.

        Args:
            key: Cache key.

        Returns:
            Parsed JSON payload or `None`.
        """

        with sqlite3.connect(self.path) as connection:
            row = connection.execute(
                "SELECT payload FROM cache WHERE cache_key = ?",
                (key,),
            ).fetchone()
        if row is None:
            return None
        return json.loads(row[0])

    def _set_json_sync(self, key: str, payload: JSONValue) -> None:
        """Write a JSON payload synchronously.

        Args:
            key: Cache key.
            payload: JSON-serializable value.

        Returns:
            None.
        """

        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "REPLACE INTO cache(cache_key, payload) VALUES (?, ?)",
                (key, json.dumps(payload, ensure_ascii=False)),
            )
            connection.commit()
