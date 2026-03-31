"""Debug artifact and manifest storage helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from manga_sdk.core.cache import SQLiteCache
from manga_sdk.core.types import Manifest


class DebugStorage:
    """Writes raw provider payloads and generated manifests to disk.

    Example:
        storage = DebugStorage(Path(".debug"))
        await storage.write_json("search/solo.json", {"hits": []})
    """

    def __init__(self, root: Path) -> None:
        """Store the root debug directory.

        Args:
            root: Debug artifact root path.

        Returns:
            None.
        """

        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    async def write_json(self, relative_path: str, payload: dict[str, Any] | list[Any]) -> Path:
        """Write a JSON artifact under the debug root.

        Args:
            relative_path: Relative artifact path.
            payload: JSON-serializable value.

        Returns:
            The written file path.
        """

        return self._write_json_sync(relative_path, payload)

    def _write_json_sync(self, relative_path: str, payload: dict[str, Any] | list[Any]) -> Path:
        """Write a JSON artifact synchronously.

        Args:
            relative_path: Relative artifact path.
            payload: JSON-serializable value.

        Returns:
            The written file path.
        """

        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    async def write_bytes(self, relative_path: str, payload: bytes) -> Path:
        """Write binary debug content under the debug root.

        Args:
            relative_path: Relative artifact path.
            payload: Raw bytes to store.

        Returns:
            The written file path.
        """

        return self._write_bytes_sync(relative_path, payload)

    def _write_bytes_sync(self, relative_path: str, payload: bytes) -> Path:
        """Write binary content synchronously.

        Args:
            relative_path: Relative artifact path.
            payload: Raw bytes to store.

        Returns:
            The written file path.
        """

        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return path

    async def write_manifest(self, relative_path: str, manifest: Manifest) -> Path:
        """Persist a normalized manifest as JSON.

        Args:
            relative_path: Relative manifest path.
            manifest: Normalized manifest model.

        Returns:
            The written manifest path.
        """

        return await self.write_json(relative_path, manifest.model_dump(mode="json"))


__all__ = ["DebugStorage", "SQLiteCache"]
