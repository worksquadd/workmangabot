"""Unit tests for MangaLib normalization helpers."""

from __future__ import annotations

from manga_sdk.providers.mangalib.models import parse_titles, parse_unit_content, parse_unit_id, parse_units


def test_parse_titles_unwraps_common_response_shapes() -> None:
    """Normalize a wrapped search payload into shared title models.

    Args:
        None.

    Returns:
        None.
    """

    payload = {
        "data": {
            "items": [
                {
                    "id": 7,
                    "slug": "solo-leveling",
                    "rus_name": "Solo Leveling",
                    "alt_names": ["Only I Level Up"],
                    "tags": [{"name": "action"}],
                    "status": "ongoing",
                    "cover": "https://img.example.test/cover.jpg",
                }
            ]
        }
    }

    titles = parse_titles(payload)

    assert len(titles) == 1
    assert titles[0].id == "solo-leveling"
    assert titles[0].name == "Solo Leveling"
    assert titles[0].tags == ["action"]
    assert titles[0].status == "ongoing"


def test_parse_unit_content_builds_page_assets() -> None:
    """Normalize chapter content and derive export filenames.

    Args:
        None.

    Returns:
        None.
    """

    payload = {
        "data": {
            "chapter": {
                "id": "42",
                "slug": "solo-leveling",
                "number": "5",
                "volume": "2",
                "branch_id": "9",
                "name": "Arrival",
                "pages": [
                    {"url": "https://img.example.test/5-1.webp", "width": 1200, "height": 1800},
                    "https://img.example.test/5-2.jpg",
                ],
            }
        }
    }

    unit = parse_unit_content(payload, unit_id="42")

    assert unit.id == "solo-leveling:::2:::5:::9"
    assert unit.title_id == "solo-leveling"
    assert unit.pages[0].image.filename == "001.webp"
    assert unit.pages[1].image.filename == "002.jpg"


def test_parse_unit_content_resolves_relative_page_urls() -> None:
    """Resolve relative MangaLib page paths into absolute CDN URLs.

    Args:
        None.

    Returns:
        None.
    """

    payload = {
        "data": {
            "chapter": {
                "id": "1393110",
                "slug": "dandadan",
                "number": "1",
                "volume": "1",
                "pages": [
                    {
                        "url": "//manga/dandadan/chapters/1393110/001_waifu2x_2x_0n_MQNE.jpg",
                        "width": 1233,
                        "height": 1800,
                    }
                ],
            }
        }
    }

    unit = parse_unit_content(payload, unit_id="1393110")

    assert unit.pages[0].image.url == "https://img2.imglib.info/manga/dandadan/chapters/1393110/001_waifu2x_2x_0n_MQNE.jpg"
    assert unit.pages[0].image.filename == "001.jpg"


def test_parse_units_builds_slug_based_unit_ids() -> None:
    """Build composite unit ids for slug-based chapter loading.

    Args:
        None.

    Returns:
        None.
    """

    units = parse_units(
        [
            {
                "id": 42,
                "number": "12",
                "volume": "3",
                "branch_id": 99,
                "name": "Fight",
            }
        ],
        title_id="solo-leveling",
    )

    assert units[0].id == "solo-leveling:::3:::12:::99"
    assert parse_unit_id(units[0].id) == {
        "title_id": "solo-leveling",
        "volume": "3",
        "number": "12",
        "branch_id": "99",
    }


def test_parse_units_uses_nested_branch_ids_when_flat_field_is_missing() -> None:
    """Read branch ids from nested MangaLib branch payloads.

    Args:
        None.

    Returns:
        None.
    """

    units = parse_units(
        [
            {
                "id": 42,
                "number": "12",
                "volume": "3",
                "branches": [{"branch_id": 2251}],
                "name": "Fight",
            }
        ],
        title_id="solo-leveling",
    )

    assert units[0].id == "solo-leveling:::3:::12:::2251"
