"""Integration tests for the SDK facade with the MangaDex provider."""

from __future__ import annotations

from pathlib import Path

import pytest
import respx
from httpx import Response

from manga_sdk.config import SDKSettings
from manga_sdk.providers.mangadex import MangaDexSettings
from manga_sdk.sdk import AsyncMangaSDK


@pytest.mark.asyncio
@respx.mock
async def test_sdk_mangadex_happy_path_uses_provider_and_storage(tmp_path: Path) -> None:
    """Exercise the public SDK happy path through mocked MangaDex endpoints.

    Args:
        tmp_path: Temporary test directory.

    Returns:
        None.
    """

    base_url = "https://api.mangadex.test"
    title_id = "4141c5dc-c525-4df5-afd7-cc7d192a832f"
    chapter_id = "6393501a-0dc7-4c76-a2f8-88792103183d"
    respx.get(f"{base_url}/manga").mock(
        return_value=Response(
            200,
            json={
                "data": [
                    {
                        "id": title_id,
                        "attributes": {"title": {"en": "Blue Lock"}},
                        "relationships": [{"type": "cover_art", "attributes": {"fileName": "cover.jpg"}}],
                    }
                ]
            },
        )
    )
    respx.get(f"{base_url}/manga/{title_id}").mock(
        return_value=Response(
            200,
            json={
                "data": {
                    "id": title_id,
                    "attributes": {"title": {"en": "Blue Lock"}},
                    "relationships": [{"type": "cover_art", "attributes": {"fileName": "cover.jpg"}}],
                }
            },
        )
    )
    respx.get(f"{base_url}/chapter").mock(
        return_value=Response(
            200,
            json={
                "data": [
                    {
                        "id": chapter_id,
                        "attributes": {
                            "chapter": "300",
                            "volume": "35",
                            "title": "Innocent",
                            "publishAt": "2025-04-23T20:05:10+00:00",
                        },
                    }
                ]
            },
        )
    )
    respx.get(f"{base_url}/chapter/{chapter_id}").mock(
        return_value=Response(
            200,
            json={
                "data": {
                    "id": chapter_id,
                    "attributes": {"chapter": "300", "title": "Innocent"},
                    "relationships": [{"id": title_id, "type": "manga"}],
                }
            },
        )
    )
    respx.get(f"{base_url}/at-home/server/{chapter_id}").mock(
        return_value=Response(
            200,
            json={
                "baseUrl": "https://mdx.example.test",
                "chapter": {
                    "hash": "hash-1",
                    "data": ["1.jpg"],
                },
            },
        )
    )
    respx.get("https://mdx.example.test/data/hash-1/1.jpg").mock(return_value=Response(200, content=b"page-1"))

    settings = SDKSettings(cache_path=tmp_path / "cache.sqlite", debug_dir=tmp_path / "debug")
    mangadex = MangaDexSettings(base_url=base_url)

    async with AsyncMangaSDK(settings=settings, mangadex=mangadex, default_provider="mangadex") as sdk:
        titles = await sdk.search("Blue Lock", provider="mangadex")
        title = await sdk.get_title(title_id, provider="mangadex")
        units = await sdk.list_units(title_id, provider="mangadex")
        unit = await sdk.get_unit_content(units[0].id, provider="mangadex")
        archive = await sdk.export_cbz(unit, tmp_path / "chapter.cbz", provider="mangadex")

    assert titles[0].id == title_id
    assert title.name == "Blue Lock"
    assert units[0].id == chapter_id
    assert unit.pages[0].image.url == "https://mdx.example.test/data/hash-1/1.jpg"
    assert archive.exists()
    assert (tmp_path / "debug" / "mangadex" / "search" / "Blue Lock.json").exists()
