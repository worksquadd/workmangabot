"""Unit tests for CBZ export."""

from pathlib import Path
from zipfile import ZipFile

import httpx
import pytest

from manga_sdk.core.exports import export_cbz
from manga_sdk.core.storage import DebugStorage
from manga_sdk.core.types import Asset, Page, Unit


def _build_unit() -> Unit:
    """Create a normalized unit fixture for export tests.

    Args:
        None.

    Returns:
        A unit with two image pages.
    """

    return Unit(
        id="chapter-1",
        title_id="title-1",
        number="1",
        name="Arrival",
        pages=[
            Page(index=1, image=Asset(url="https://cdn.example.test/1.jpg", filename="001.jpg")),
            Page(index=2, image=Asset(url="https://cdn.example.test/2.png", filename="002.png")),
        ],
    )


def _transport(request: httpx.Request) -> httpx.Response:
    """Return deterministic image payloads for export tests.

    Args:
        request: Outgoing HTTP request.

    Returns:
        A synthetic HTTP response.
    """

    body = f"image:{request.url.path}".encode()
    return httpx.Response(200, content=body)


@pytest.mark.asyncio
async def test_export_cbz_writes_archive_and_manifest(tmp_path: Path) -> None:
    """Package unit pages and manifest into a CBZ archive.

    Args:
        tmp_path: Temporary test directory.

    Returns:
        None.
    """

    unit = _build_unit()
    output_path = tmp_path / "chapter.cbz"
    debug_storage = DebugStorage(tmp_path / "debug")
    transport = httpx.MockTransport(_transport)

    async with httpx.AsyncClient(transport=transport) as client:
        await export_cbz(
            unit=unit,
            output_path=output_path,
            provider_name="mangalib",
            title_name="Solo Leveling",
            client=client,
            debug_storage=debug_storage,
        )

    assert output_path.exists()
    manifest_path = tmp_path / "debug" / "exports" / "mangalib" / "chapter-1" / "manifest.json"
    assert manifest_path.exists()
    with ZipFile(output_path) as archive:
        assert sorted(archive.namelist()) == ["001.jpg", "002.png", "manifest.json"]
        assert b"image:/1.jpg" == archive.read("001.jpg")
