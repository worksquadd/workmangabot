"""Unit tests for provider normalization helpers."""

from manga_sdk.providers.mangalib.models import parse_title, parse_unit_content


def test_parse_title_maps_common_fields() -> None:
    """Normalize a title payload into the shared Title model.

    Args:
        None.

    Returns:
        None.
    """

    title = parse_title(
        {
            "id": 42,
            "slug_url": "solo-leveling",
            "rus_name": "Поднятие уровня в одиночку",
            "alternative_names": ["Solo Leveling"],
            "description": "Hunter story",
            "cover": "https://cdn.example.test/cover.jpg",
            "tags": [{"name": "action"}, {"name": "fantasy"}],
        }
    )

    assert title.id == "solo-leveling"
    assert title.slug == "solo-leveling"
    assert title.name == "Поднятие уровня в одиночку"
    assert title.alt_names == ["Solo Leveling"]
    assert title.summary == "Hunter story"
    assert title.cover is not None
    assert title.cover.url == "https://cdn.example.test/cover.jpg"
    assert title.tags == ["action", "fantasy"]


def test_parse_unit_content_maps_pages() -> None:
    """Normalize a chapter payload with page assets.

    Args:
        None.

    Returns:
        None.
    """

    unit = parse_unit_content(
        {
            "data": {
                "chapter": {
                    "id": 7,
                    "slug": "solo-leveling",
                    "number": "1",
                    "volume": "1",
                    "branch_id": "5",
                    "name": "Arrival",
                    "attachments": [
                        {"url": "https://cdn.example.test/pages/1.png", "width": 800, "height": 1200},
                        {"url": "https://cdn.example.test/pages/2.webp"},
                    ],
                }
            }
        },
        unit_id="7",
    )

    assert unit.id == "solo-leveling:::1:::1:::5"
    assert unit.title_id == "solo-leveling"
    assert unit.number == "1"
    assert unit.name == "Arrival"
    assert [page.image.filename for page in unit.pages] == ["001.png", "002.webp"]
    assert unit.pages[0].width == 800
    assert unit.pages[0].height == 1200
