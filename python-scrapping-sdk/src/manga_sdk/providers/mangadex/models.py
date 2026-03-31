"""Provider payload models and normalization helpers for MangaDex."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from manga_sdk.core.types import Asset, Page, Title, Unit


class MangaDexSettingsModel(BaseModel):
    """Validates MangaDex provider configuration.

    Example:
        settings = MangaDexSettingsModel(base_url="https://api.mangadex.org")
    """

    base_url: str = Field(default="https://api.mangadex.org")
    website_url: str = Field(default="https://mangadex.org")
    cover_base_url: str = Field(default="https://uploads.mangadex.org/covers")
    timeout: float = Field(default=20.0, ge=0.1)
    max_retries: int = Field(default=3, ge=1)
    retry_wait_seconds: float = Field(default=0.5, ge=0.1)
    concurrency_limit: int = Field(default=4, ge=1)
    user_agent: str = Field(default="python-scrapping-sdk/0.1.0")
    default_headers: dict[str, str] = Field(default_factory=dict)
    search_limit: int = Field(default=10, ge=1, le=100)
    chapter_page_size: int = Field(default=100, ge=1, le=500)
    translated_languages: list[str] = Field(default_factory=lambda: ["ru"])


def parse_titles(
    payload: Any,
    *,
    cover_base_url: str = "https://uploads.mangadex.org/covers",
    website_url: str = "https://mangadex.org",
) -> list[Title]:
    """Normalize a search payload into shared title models.

    Args:
        payload: Raw MangaDex search response.
        cover_base_url: Cover CDN base URL.
        website_url: Public site base URL.

    Returns:
        A list of normalized titles.
    """

    items = payload.get("data", []) if isinstance(payload, dict) else []
    if not isinstance(items, list):
        return []
    return [
        parse_title(item, cover_base_url=cover_base_url, website_url=website_url)
        for item in items
        if isinstance(item, dict)
    ]


def parse_title(
    payload: dict[str, Any],
    *,
    cover_base_url: str = "https://uploads.mangadex.org/covers",
    website_url: str = "https://mangadex.org",
) -> Title:
    """Normalize one MangaDex title payload.

    Args:
        payload: Raw title payload.
        cover_base_url: Cover CDN base URL.
        website_url: Public site base URL.

    Returns:
        A normalized title.
    """

    title_id = _maybe_str(payload.get("id")) or ""
    attributes = payload.get("attributes") if isinstance(payload.get("attributes"), dict) else {}
    alt_titles = attributes.get("altTitles") if isinstance(attributes.get("altTitles"), list) else []
    tags_payload = attributes.get("tags") if isinstance(attributes.get("tags"), list) else []
    alt_names: list[str] = []
    seen_alt_names: set[str] = set()
    for item in alt_titles:
        value = _pick_localized_text(item)
        if value is None or value in seen_alt_names:
            continue
        seen_alt_names.add(value)
        alt_names.append(value)
    tags: list[str] = []
    for item in tags_payload:
        if not isinstance(item, dict):
            continue
        name = _pick_localized_text(item.get("attributes", {}).get("name"))
        if name is not None:
            tags.append(name)
    cover_url = _build_cover_url(payload, cover_base_url=cover_base_url)
    return Title(
        id=title_id,
        slug=title_id,
        name=_pick_localized_text(attributes.get("title")) or title_id,
        alt_names=alt_names,
        summary=_pick_localized_text(attributes.get("description")),
        cover=Asset(url=cover_url, filename=_filename_from_url(cover_url, "cover.jpg")) if cover_url else None,
        tags=tags,
        status=_maybe_str(attributes.get("status")),
        url=f"{website_url.rstrip('/')}/title/{title_id}" if title_id else None,
    )


def parse_units(payload: Any, *, title_id: str) -> list[Unit]:
    """Normalize a chapter collection payload into shared units.

    Args:
        payload: Raw MangaDex chapter collection response.
        title_id: Parent title identifier.

    Returns:
        Normalized units for the title.
    """

    items = payload.get("data", []) if isinstance(payload, dict) else []
    if not isinstance(items, list):
        return []
    return [parse_unit(item, title_id=title_id) for item in items if isinstance(item, dict)]


def parse_unit(payload: dict[str, Any], *, title_id: str) -> Unit:
    """Normalize one MangaDex chapter payload.

    Args:
        payload: Raw chapter payload.
        title_id: Parent title identifier.

    Returns:
        A normalized unit.
    """

    attributes = payload.get("attributes") if isinstance(payload.get("attributes"), dict) else {}
    number = _maybe_str(attributes.get("chapter")) or _maybe_str(payload.get("id")) or ""
    return Unit(
        id=_maybe_str(payload.get("id")) or "",
        title_id=title_id,
        number=number,
        volume=_maybe_str(attributes.get("volume")),
        name=_maybe_str(attributes.get("title")),
        number_sort=_parse_number(number),
        published_at=_maybe_str(attributes.get("publishAt")) or _maybe_str(attributes.get("readableAt")),
    )


def parse_unit_content(
    chapter_payload: dict[str, Any],
    at_home_payload: dict[str, Any] | None = None,
    *,
    page_payload: dict[str, Any] | None = None,
    title_id: str | None = None,
    website_url: str = "https://mangadex.org",
) -> Unit:
    """Normalize chapter metadata together with page asset URLs.

    Args:
        chapter_payload: Raw MangaDex chapter entity response.
        at_home_payload: Raw MangaDex at-home response.
        page_payload: Alias for `at_home_payload` used by tests.
        title_id: Optional parent title identifier override.
        website_url: Public site base URL.

    Returns:
        A normalized unit with pages.
    """

    resolved_chapter = chapter_payload.get("data", {}) if isinstance(chapter_payload.get("data"), dict) else chapter_payload
    if not isinstance(resolved_chapter, dict):
        resolved_chapter = {}
    resolved_title_id = title_id or _extract_relationship_id(resolved_chapter.get("relationships"), "manga")
    unit = parse_unit(resolved_chapter, title_id=resolved_title_id or "")
    resolved_page_payload = at_home_payload if at_home_payload is not None else page_payload or {}
    unit.pages = parse_pages(resolved_page_payload, website_url=website_url)
    return unit


def parse_pages(payload: dict[str, Any], *, website_url: str) -> list[Page]:
    """Normalize MangaDex at-home payloads into page assets.

    Args:
        payload: Raw at-home response payload.
        website_url: Public site base URL.

    Returns:
        Normalized pages.
    """

    base_url = _maybe_str(payload.get("baseUrl"))
    chapter = payload.get("chapter") if isinstance(payload.get("chapter"), dict) else {}
    image_hash = _maybe_str(chapter.get("hash"))
    images = chapter.get("data") if isinstance(chapter.get("data"), list) else []
    if not base_url or not image_hash:
        return []
    pages: list[Page] = []
    for index, filename in enumerate(images, start=1):
        if not isinstance(filename, str) or not filename:
            continue
        pages.append(
            Page(
                index=index,
                image=Asset(
                    url=f"{base_url.rstrip('/')}/data/{image_hash}/{filename}",
                    filename=f"{index:03}{_guess_extension(filename)}",
                    headers={"Referer": website_url.rstrip("/")},
                ),
            )
        )
    return pages


def _pick_localized_text(payload: Any) -> str | None:
    """Choose a readable value from a language-keyed mapping.

    Args:
        payload: Language-keyed string mapping.

    Returns:
        The first preferred text value when available.
    """

    if isinstance(payload, str):
        value = payload.strip()
        return value or None
    if not isinstance(payload, dict):
        return None
    for key in ("ru", "en", "ja-ro", "ja"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    for value in payload.values():
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _build_cover_url(payload: dict[str, Any], *, cover_base_url: str) -> str | None:
    """Build an absolute cover URL from MangaDex relationships.

    Args:
        payload: Raw title payload.
        cover_base_url: Cover CDN base URL.

    Returns:
        The absolute cover URL when present.
    """

    title_id = _maybe_str(payload.get("id"))
    relationships = payload.get("relationships") if isinstance(payload.get("relationships"), list) else []
    if title_id is None:
        return None
    for item in relationships:
        if not isinstance(item, dict) or item.get("type") != "cover_art":
            continue
        filename = _maybe_str(item.get("attributes", {}).get("fileName"))
        if filename is not None:
            return f"{cover_base_url.rstrip('/')}/{title_id}/{filename}"
    return None


def _extract_relationship_id(payload: Any, relationship_type: str) -> str:
    """Extract the first matching relationship identifier.

    Args:
        payload: Raw relationships list.
        relationship_type: Expected relationship type.

    Returns:
        The matching identifier or an empty string.
    """

    if not isinstance(payload, list):
        return ""
    for item in payload:
        if not isinstance(item, dict) or item.get("type") != relationship_type:
            continue
        value = _maybe_str(item.get("id"))
        if value is not None:
            return value
    return ""


def _filename_from_url(url: str | None, default: str) -> str:
    """Resolve a reasonable filename from an asset URL.

    Args:
        url: Asset URL when present.
        default: Fallback filename.

    Returns:
        The derived filename.
    """

    if url is None:
        return default
    filename = url.rstrip("/").rsplit("/", 1)[-1]
    return filename or default


def _maybe_str(value: Any) -> str | None:
    """Convert a scalar value into a stripped string.

    Args:
        value: Arbitrary incoming value.

    Returns:
        A string when meaningful, otherwise `None`.
    """

    if value is None:
        return None
    resolved = str(value).strip()
    return resolved or None


def _parse_number(value: str) -> float | None:
    """Convert a chapter label into a sortable float.

    Args:
        value: Chapter label.

    Returns:
        Parsed float when possible.
    """

    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _guess_extension(filename: str) -> str:
    """Infer a file extension from the upstream filename.

    Args:
        filename: Upstream asset filename.

    Returns:
        The inferred extension.
    """

    lower = filename.lower()
    for extension in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        if lower.endswith(extension):
            return extension
    return ".jpg"
