"""Integration tests for the async SDK facade."""

from pathlib import Path

import pytest
import respx
from httpx import Response

from manga_sdk import AsyncMangaSDK
from manga_sdk.config import SDKSettings
from manga_sdk.providers.mangalib.health import MangaLibSmokeTargets
from manga_sdk.providers.mangalib import MangaLibSettings


@pytest.mark.asyncio
@respx.mock
async def test_sdk_happy_path_uses_provider_and_storage(tmp_path: Path) -> None:
    """Exercise the public SDK happy path through mocked provider endpoints.

    Args:
        tmp_path: Temporary test directory.

    Returns:
        None.
    """

    base_url = "https://api.example.test"
    respx.get(f"{base_url}/manga").mock(
        return_value=Response(
            200,
            json={"data": [{"slug": "solo-leveling", "name": "Solo Leveling"}]},
        )
    )
    respx.get(f"{base_url}/manga/solo-leveling").mock(
        return_value=Response(200, json={"data": {"slug": "solo-leveling", "name": "Solo Leveling"}})
    )
    respx.get(f"{base_url}/manga/solo-leveling/chapters").mock(
        return_value=Response(
            200,
            json={"data": [{"number": "1", "volume": "1", "branch_id": "5", "name": "Arrival"}]},
        )
    )
    respx.get(
        f"{base_url}/manga/solo-leveling/chapter",
        params={"number": "1", "volume": "1", "branch_id": "5"},
    ).mock(
        return_value=Response(
            200,
            json={
                "data": {
                    "slug": "solo-leveling",
                    "number": "1",
                    "volume": "1",
                    "branch_id": "5",
                    "name": "Arrival",
                    "pages": ["https://cdn.example.test/1.jpg"],
                }
            },
        )
    )
    respx.get("https://cdn.example.test/1.jpg").mock(return_value=Response(200, content=b"page-1"))

    settings = SDKSettings(
        cache_path=tmp_path / "cache.sqlite",
        debug_dir=tmp_path / "debug",
    )
    mangalib = MangaLibSettings(
        base_url=base_url,
        mirrors=[base_url],
        smoke_targets=MangaLibSmokeTargets(
            query="solo",
            title_id="solo-leveling",
            unit_number="1",
            unit_volume="1",
            unit_branch_id="5",
        ),
    )

    async with AsyncMangaSDK(settings=settings, mangalib=mangalib) as sdk:
        titles = await sdk.search("solo")
        title = await sdk.get_title("solo-leveling")
        units = await sdk.list_units("solo-leveling")
        unit = await sdk.get_unit_content(units[0].id)
        archive = await sdk.export_cbz(unit, tmp_path / "chapter.cbz")
        health = await sdk.run_health_check()

    assert titles[0].id == "solo-leveling"
    assert title.name == "Solo Leveling"
    assert units[0].id == "solo-leveling:::1:::1:::5"
    assert unit.pages[0].image.url == "https://cdn.example.test/1.jpg"
    assert archive.exists()
    assert (tmp_path / "debug" / "mangalib" / "search" / "solo.json").exists()
    assert health["provider"] == "mangalib"
    assert health["checks"]["search"]["count"] == 1
