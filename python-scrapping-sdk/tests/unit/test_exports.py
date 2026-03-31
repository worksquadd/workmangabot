"""Unit tests for CBZ export helpers."""

from __future__ import annotations

import json
from pathlib import Path
from zipfile import ZipFile

import httpx
import pytest
import respx

from manga_sdk.core.errors import ImageDownloadFailed
from manga_sdk.core.exports import export_cbz
from manga_sdk.core.storage import DebugStorage
from manga_sdk.core.types import Asset, Page, Unit


def build_unit() -> Unit:
    """Create a normalized unit fixture for export tests.

    Args:
        None.

    Returns:
        A unit containing two page assets.
    """

    return Unit(
        id="unit-1",
        title_id="title-1",
        number="1",
        name="Chapter 1",
        pages=[
            Page(index=1, image=Asset(url="https://cdn.example.test/1.jpg", filename="001.jpg")),
            Page(index=2, image=Asset(url="https://cdn.example.test/2.jpg", filename="002.jpg")),
        ],
    )


@pytest.mark.asyncio
async def test_export_cbz_writes_archive_and_manifest(tmp_path: Path) -> None:
    """Export a unit into a CBZ archive and debug manifest.

    Args:
        tmp_path: Pytest temporary directory fixture.

    Returns:
        None.
    """

    unit = build_unit()
    output_path = tmp_path / "chapter.cbz"
    storage = DebugStorage(tmp_path / "debug")
    async with httpx.AsyncClient() as client:
        with respx.mock(assert_all_called=True) as router:
            router.get("https://cdn.example.test/1.jpg").respond(200, content=b"page-1")
            router.get("https://cdn.example.test/2.jpg").respond(200, content=b"page-2")
            result = await export_cbz(
                unit=unit,
                output_path=output_path,
                provider_name="mangalib",
                client=client,
                debug_storage=storage,
            )

    assert result == output_path
    assert output_path.exists()
    with ZipFile(output_path) as archive:
        names = set(archive.namelist())
        assert names == {"001.jpg", "002.jpg", "manifest.json"}
        manifest = json.loads(archive.read("manifest.json"))
    assert manifest["unit_id"] == "unit-1"
    assert (tmp_path / "debug" / "exports" / "mangalib" / "unit-1" / "manifest.json").exists()


@pytest.mark.asyncio
async def test_export_cbz_rejects_units_without_pages(tmp_path: Path) -> None:
    """Reject export when a unit does not contain page assets.

    Args:
        tmp_path: Pytest temporary directory fixture.

    Returns:
        None.
    """

    unit = Unit(id="empty", title_id="title-1", number="1")
    with pytest.raises(ImageDownloadFailed):
        await export_cbz(unit=unit, output_path=tmp_path / "empty.cbz", provider_name="mangalib")


@pytest.mark.asyncio
async def test_export_cbz_falls_back_to_curl_when_httpx_download_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Use curl fallback when Python HTTP transport cannot fetch a page.

    Args:
        tmp_path: Pytest temporary directory fixture.
        monkeypatch: Pytest monkeypatch fixture.

    Returns:
        None.
    """

    unit = Unit(
        id="unit-curl",
        title_id="title-1",
        number="1",
        pages=[Page(index=1, image=Asset(url="https://cdn.example.test/1.jpg", filename="001.jpg"))],
    )

    async def fake_curl_download(url: str, headers: dict[str, str]) -> bytes:
        assert url == "https://cdn.example.test/1.jpg"
        assert headers == {}
        return b"page-from-curl"

    monkeypatch.setattr("manga_sdk.core.exports._download_page_with_curl", fake_curl_download)

    async def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("dns failed")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        result = await export_cbz(
            unit=unit,
            output_path=tmp_path / "chapter.cbz",
            provider_name="mangalib",
            client=client,
        )

    assert result.exists()
    with ZipFile(result) as archive:
        assert archive.read("001.jpg") == b"page-from-curl"
