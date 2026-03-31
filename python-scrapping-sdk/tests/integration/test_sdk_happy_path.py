"""Integration tests for the full SDK happy path."""

from pathlib import Path

import pytest
import respx
from httpx import Response

from manga_sdk.config import SDKSettings
from manga_sdk.sdk import AsyncMangaSDK
from manga_sdk.providers.mangalib.health import MangaLibSmokeTargets
from manga_sdk.providers.mangalib.provider import MangaLibSettings


@pytest.mark.asyncio
@respx.mock
async def test_sdk_search_title_units_and_content(tmp_path: Path) -> None:
    """It exercises the provider through the public SDK API.

    Args:
        tmp_path: Pytest temporary directory.

    Returns:
        None.
    """

    base_url = "https://api.example.test"
    respx.get(f"{base_url}/manga").mock(
        return_value=Response(
            200,
            json={"data": [{"slug": "solo-leveling", "rus_name": "Solo Leveling"}]},
        )
    )
    respx.get(f"{base_url}/manga/solo-leveling").mock(
        return_value=Response(
            200,
            json={"data": {"slug": "solo-leveling", "rus_name": "Solo Leveling"}},
        )
    )
    respx.get(f"{base_url}/manga/solo-leveling/chapters").mock(
        return_value=Response(
            200,
            json={"data": [{"number": "1", "volume": "1", "branch_id": "7", "name": "Start"}]},
        )
    )
    respx.get(
        f"{base_url}/manga/solo-leveling/chapter",
        params={"number": "1", "volume": "1", "branch_id": "7"},
    ).mock(
        return_value=Response(
            200,
            json={
                "data": {
                    "id": 1001,
                    "slug": "solo-leveling",
                    "volume": "1",
                    "branch_id": "7",
                    "number": "1",
                    "name": "Start",
                    "attachments": [{"url": "https://img.example/1.jpg"}],
                }
            },
        )
    )

    sdk = AsyncMangaSDK(
        settings=SDKSettings(cache_path=tmp_path / "cache.sqlite", debug_dir=tmp_path / "debug"),
        mangalib=MangaLibSettings(
            base_url=base_url,
            smoke_targets=MangaLibSmokeTargets(
                query="solo leveling",
                title_id="solo-leveling",
                unit_number="1",
                unit_volume="1",
                unit_branch_id="7",
            ),
        ),
    )

    search_results = await sdk.search("solo leveling")
    title = await sdk.get_title("solo-leveling")
    units = await sdk.list_units("solo-leveling")
    unit = await sdk.get_unit_content(units[0].id)
    health = await sdk.run_health_check()
    await sdk.close()

    assert search_results[0].name == "Solo Leveling"
    assert title.id == "solo-leveling"
    assert units[0].name == "Start"
    assert unit.pages[0].image.filename == "001.jpg"
    assert health["checks"]["title"]["id"] == "solo-leveling"
    assert health["checks"]["unit"]["pages"] == 1
    assert health["metrics"]["counters"]["mangalib.search.success"] == 1
    assert (tmp_path / "debug" / "mangalib" / "search" / "solo leveling.json").exists()
