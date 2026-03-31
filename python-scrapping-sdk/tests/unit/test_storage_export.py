"""Unit tests for cache and CBZ export flows."""

import json
from pathlib import Path
from zipfile import ZipFile

import httpx
import pytest

from manga_sdk.core.exports import export_cbz
from manga_sdk.core.storage import SQLiteCache
from manga_sdk.core.types import Asset, Page, Unit


@pytest.mark.asyncio
async def test_sqlite_cache_round_trip(tmp_path: Path) -> None:
    """It stores and retrieves JSON payloads through sqlite.

    Args:
        tmp_path: Pytest temporary directory.

    Returns:
        None.
    """

    cache = SQLiteCache(tmp_path / "cache.sqlite")

    await cache.set_json("search:solo", [{"id": "1"}])
    payload = await cache.get_json("search:solo")

    assert payload == [{"id": "1"}]


@pytest.mark.asyncio
async def test_export_cbz_writes_manifest_and_pages(tmp_path: Path) -> None:
    """It packages downloaded pages and manifest into a CBZ archive.

    Args:
        tmp_path: Pytest temporary directory.

    Returns:
        None.
    """

    def handler(request: httpx.Request) -> httpx.Response:
        """Return deterministic in-memory image bytes for the exporter.

        Args:
            request: HTTP request object.

        Returns:
            Mocked HTTP response.
        """

        return httpx.Response(200, content=f"img:{request.url}".encode("utf-8"))

    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport)
    unit = Unit(
        id="chapter-1",
        title_id="solo",
        number="1",
        name="Start",
        pages=[
            Page(index=1, image=Asset(url="https://img.example/1.jpg", filename="001.jpg")),
            Page(index=2, image=Asset(url="https://img.example/2.jpg", filename="002.jpg")),
        ],
    )

    output = await export_cbz(
        unit=unit,
        output_path=tmp_path / "chapter-1.cbz",
        provider_name="mangalib",
        title_name="Solo Leveling",
        client=client,
    )
    await client.aclose()

    with ZipFile(output) as archive:
        names = archive.namelist()
        manifest = json.loads(archive.read("manifest.json").decode("utf-8"))

    assert names == ["manifest.json", "001.jpg", "002.jpg"]
    assert manifest["provider"] == "mangalib"
    assert manifest["title_name"] == "Solo Leveling"

