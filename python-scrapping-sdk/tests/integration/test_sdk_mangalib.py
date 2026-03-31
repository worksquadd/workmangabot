"""Integration tests for the SDK facade with the MangaLib provider."""

from __future__ import annotations

from pathlib import Path

import pytest
import respx

from manga_sdk.config import SDKSettings
from manga_sdk.providers.mangalib import MangaLibSettings
from manga_sdk.sdk import AsyncMangaSDK


@pytest.mark.asyncio
async def test_sdk_happy_path_uses_cache_and_exports_cbz(tmp_path: Path) -> None:
    """Exercise the main SDK flow through provider, cache, and export layers.

    Args:
        tmp_path: Pytest temporary directory fixture.

    Returns:
        None.
    """

    settings = SDKSettings(
        cache_path=tmp_path / "cache" / "sdk.sqlite",
        debug_dir=tmp_path / "debug",
    )
    mangalib = MangaLibSettings(base_url="https://api.example.test", mirrors=[], search_query_param="q")
    sdk = AsyncMangaSDK(settings=settings, mangalib=mangalib)
    with respx.mock(assert_all_called=True) as router:
        search_route = router.get("https://api.example.test/manga").respond(
            200,
            json={"data": [{"rus_name": "Solo Leveling", "slug": "solo-leveling"}]},
        )
        router.get("https://api.example.test/manga/solo-leveling").respond(
            200,
            json={"data": {"rus_name": "Solo Leveling", "slug": "solo-leveling"}},
        )
        router.get("https://api.example.test/manga/solo-leveling/chapters").respond(
            200,
            json={"data": [{"number": "1", "volume": "1", "branch_id": "4"}]},
        )
        router.get(
            "https://api.example.test/manga/solo-leveling/chapter",
            params={"number": "1", "volume": "1", "branch_id": "4"},
        ).respond(
            200,
            json={
                "data": {
                    "slug": "solo-leveling",
                    "number": "1",
                    "volume": "1",
                    "branch_id": "4",
                    "attachments": [
                        {"url": "https://cdn.example.test/page-1.jpg"},
                        {"url": "https://cdn.example.test/page-2.jpg"},
                    ],
                }
            },
        )
        router.get("https://cdn.example.test/page-1.jpg").respond(200, content=b"one")
        router.get("https://cdn.example.test/page-2.jpg").respond(200, content=b"two")

        results = await sdk.search("solo")
        again = await sdk.search("solo")
        title = await sdk.get_title("solo-leveling")
        units = await sdk.list_units("solo-leveling")
        unit = await sdk.get_unit_content(units[0].id)
        archive = await sdk.export_cbz(unit, tmp_path / "exports" / "unit-1.cbz")

    await sdk.close()

    assert len(results) == 1
    assert len(again) == 1
    assert title.id == "solo-leveling"
    assert units[0].id == "solo-leveling:::1:::1:::4"
    assert len(unit.pages) == 2
    assert archive.exists()
    assert search_route.call_count == 1
    assert (tmp_path / "debug" / "mangalib" / "search" / "solo.json").exists()


@pytest.mark.asyncio
async def test_sdk_health_snapshot_collects_metrics(tmp_path: Path) -> None:
    """Expose latency and success counters after provider operations.

    Args:
        tmp_path: Pytest temporary directory fixture.

    Returns:
        None.
    """

    sdk = AsyncMangaSDK(
        settings=SDKSettings(cache_path=tmp_path / "cache.sqlite"),
        mangalib=MangaLibSettings(base_url="https://api.example.test", mirrors=[]),
    )
    with respx.mock(assert_all_called=True) as router:
        router.get("https://api.example.test/manga").respond(200, json={"data": []})
        await sdk.search("empty")
    await sdk.close()

    snapshot = sdk.health_snapshot()

    assert "mangalib.search.success" in snapshot["counters"]
    assert "mangalib.search.latency" in snapshot["latencies"]
