"""Unit tests for MangaDex normalization helpers."""

from __future__ import annotations

from manga_sdk.providers.mangadex.models import parse_title, parse_unit_content, parse_units


def test_parse_title_extracts_cover_and_localized_fields() -> None:
    """Normalize MangaDex title payloads into the shared model.

    Args:
        None.

    Returns:
        None.
    """

    title = parse_title(
        {
            "id": "title-1",
            "attributes": {
                "title": {"ru": "Синяя тюрьма", "en": "Blue Lock"},
                "altTitles": [{"en": "Blue Lock"}],
                "description": {"en": "football"},
                "status": "ongoing",
                "tags": [{"attributes": {"name": {"en": "Sports"}}}],
            },
            "relationships": [
                {"type": "cover_art", "attributes": {"fileName": "cover.jpg"}},
            ],
        }
    )

    assert title.id == "title-1"
    assert title.name == "Синяя тюрьма"
    assert title.cover is not None
    assert title.cover.url == "https://uploads.mangadex.org/covers/title-1/cover.jpg"
    assert title.tags == ["Sports"]


def test_parse_units_returns_sortable_chapters() -> None:
    """Normalize MangaDex chapter list payloads into shared units.

    Args:
        None.

    Returns:
        None.
    """

    units = parse_units(
        {
            "data": [
                {
                    "id": "chapter-1",
                    "attributes": {
                        "chapter": "300",
                        "volume": "35",
                        "title": "Innocent",
                        "publishAt": "2025-04-23T20:05:10+00:00",
                    },
                }
            ]
        },
        title_id="title-1",
    )

    assert units[0].id == "chapter-1"
    assert units[0].title_id == "title-1"
    assert units[0].number == "300"
    assert units[0].number_sort == 300.0


def test_parse_unit_content_builds_page_urls_from_at_home_payload() -> None:
    """Normalize MangaDex at-home payloads into page assets.

    Args:
        None.

    Returns:
        None.
    """

    unit = parse_unit_content(
        chapter_payload={
            "id": "chapter-1",
            "attributes": {"chapter": "300", "title": "Innocent"},
        },
        page_payload={
            "baseUrl": "https://mdx.example.test",
            "chapter": {
                "hash": "hash-1",
                "data": ["page-1.jpg", "page-2.png"],
            },
        },
        title_id="title-1",
    )

    assert unit.id == "chapter-1"
    assert len(unit.pages) == 2
    assert unit.pages[0].image.url == "https://mdx.example.test/data/hash-1/page-1.jpg"
    assert unit.pages[1].image.filename == "002.png"
