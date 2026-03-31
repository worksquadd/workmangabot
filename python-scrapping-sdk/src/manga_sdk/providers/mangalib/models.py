"""Provider payload models and normalization helpers."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from manga_sdk.core.types import Asset, Page, Title, Unit


class MangaLibSettingsModel(BaseModel):
    """Validates MangaLib provider configuration.

    Example:
        settings = MangaLibSettingsModel(base_url="https://api.cdnlibs.org/api")
    """

    base_url: str | None = Field(default=None)
    mirrors: list[str] = Field(default_factory=lambda: ["https://api.cdnlibs.org/api", "https://hapi.hentaicdn.org/api"])
    search_path: str = Field(default="/manga")
    title_path_template: str = Field(default="/manga/{title_id}")
    units_path_template: str = Field(default="/manga/{title_id}/chapters")
    unit_content_path_template: str = Field(default="/manga/{title_id}/chapter")
    search_query_param: str = Field(default="q")
    timeout: float = Field(default=20.0, ge=0.1)
    max_retries: int = Field(default=3, ge=1)
    retry_wait_seconds: float = Field(default=0.5, ge=0.1)
    concurrency_limit: int = Field(default=4, ge=1)
    user_agent: str = Field(default="python-scrapping-sdk/0.1.0")
    site_id: str = Field(default="1")
    origin: str = Field(default="https://mangalib.org")
    referer: str = Field(default="https://mangalib.org/")
    client_time_zone: str = Field(default="UTC")
    image_base_url: str = Field(default="https://img2.imglib.info")
    bootstrap_url: str = Field(default="https://mangalib.org/ru/manga/i-alone-level-up")
    auth_token: str | None = Field(default=None)
    session_cookie: str | None = Field(default=None)
    xsrf_token: str | None = Field(default=None)
    default_headers: dict[str, str] = Field(default_factory=lambda: {"Site-Id": "1"})


def unwrap_data(payload: Any) -> Any:
    """Extract the main payload from common API wrapper shapes.

    Args:
        payload: Raw decoded provider response.

    Returns:
        The unwrapped payload.
    """

    if isinstance(payload, dict):
        for key in ("data", "result", "response"):
            if key in payload:
                return payload[key]
    return payload


def parse_titles(payload: Any) -> list[Title]:
    """Normalize a provider search payload into shared titles.

    Args:
        payload: Raw search response payload.

    Returns:
        A list of normalized titles.
    """

    data = unwrap_data(payload)
    if isinstance(data, dict):
        for key in ("items", "list", "titles", "results"):
            if key in data:
                data = data[key]
                break
    if not isinstance(data, list):
        return []
    return [parse_title(item) for item in data if isinstance(item, dict)]


def parse_title(payload: dict[str, Any]) -> Title:
    """Normalize one provider title payload.

    Args:
        payload: Raw title payload.

    Returns:
        A normalized title.
    """

    title_id = payload.get("slug") or payload.get("slug_url") or payload.get("id") or payload.get("name")
    cover_url = _extract_cover_url(payload)
    alt_names = payload.get("alt_names") or payload.get("alternative_names") or []
    if isinstance(alt_names, str):
        alt_names = [alt_names]
    raw_tags = payload.get("tags") or payload.get("genres") or []
    tags: list[str] = []
    for item in raw_tags:
        if isinstance(item, str):
            tags.append(item)
        elif isinstance(item, dict) and item.get("name"):
            tags.append(str(item["name"]).strip())
    return Title(
        id=str(title_id),
        slug=_maybe_str(payload.get("slug")) or _maybe_str(payload.get("slug_url")),
        name=_maybe_str(payload.get("rus_name"))
        or _maybe_str(payload.get("name"))
        or _maybe_str(payload.get("title"))
        or str(title_id),
        alt_names=[str(item) for item in alt_names if str(item).strip()],
        summary=_maybe_str(payload.get("summary")) or _maybe_str(payload.get("description")),
        cover=Asset(url=cover_url, filename=_filename_from_url(cover_url, "cover.jpg")) if cover_url else None,
        tags=tags,
        status=_maybe_str(payload.get("status") or payload.get("publish_status")),
        url=_maybe_str(payload.get("url")),
    )


def parse_units(payload: Any, title_id: str) -> list[Unit]:
    """Normalize a provider unit list payload.

    Args:
        payload: Raw unit list payload.
        title_id: Parent title identifier.

    Returns:
        Normalized units for the title.
    """

    data = unwrap_data(payload)
    if isinstance(data, dict):
        for key in ("chapters", "items", "list"):
            if key in data:
                data = data[key]
                break
    if not isinstance(data, list):
        return []
    return [parse_unit(item, title_id=title_id) for item in data if isinstance(item, dict)]


def parse_unit(payload: dict[str, Any], title_id: str | None = None) -> Unit:
    """Normalize one provider unit payload.

    Args:
        payload: Raw unit payload.
        title_id: Optional parent title identifier override.

    Returns:
        A normalized unit.
    """

    resolved_title_id = (
        title_id
        or _maybe_str(payload.get("slug"))
        or _maybe_str(payload.get("slug_url"))
        or _maybe_str(payload.get("manga_slug"))
        or _maybe_str(payload.get("manga_id"))
        or _maybe_str(payload.get("title_id"))
        or ""
    )
    number = str(payload.get("number") or payload.get("chapter") or payload.get("name") or payload.get("id"))
    volume = _maybe_str(payload.get("volume"))
    branch_id = _extract_branch_id(payload)
    return Unit(
        id=build_unit_id(
            title_id=resolved_title_id,
            number=number,
            volume=volume,
            branch_id=branch_id,
        ),
        title_id=resolved_title_id,
        number=number,
        volume=volume,
        name=_maybe_str(payload.get("name")) or _maybe_str(payload.get("title")),
        number_sort=_parse_number(number),
        published_at=_maybe_str(payload.get("published_at")),
    )


def _extract_branch_id(payload: dict[str, Any]) -> str | None:
    """Extract a branch identifier from flat or nested chapter payloads.

    Args:
        payload: Raw unit payload.

    Returns:
        The resolved branch identifier when present.
    """

    branch_id = _maybe_str(payload.get("branch_id"))
    if branch_id is not None:
        return branch_id
    branches = payload.get("branches")
    if not isinstance(branches, list) or not branches:
        return None
    first_branch = branches[0]
    if not isinstance(first_branch, dict):
        return None
    return _maybe_str(first_branch.get("branch_id"))


def parse_unit_content(payload: Any, unit_id: str, image_base_url: str = "https://img2.imglib.info") -> Unit:
    """Normalize a unit content payload including pages.

    Args:
        payload: Raw unit content payload.
        unit_id: Unit identifier used for fallback fields.
        image_base_url: Base URL used to resolve relative page paths.

    Returns:
        A normalized unit with pages.
    """

    data = unwrap_data(payload)
    if isinstance(data, dict):
        unit_payload = data.get("chapter") or data.get("item") or data
        pages_payload = unit_payload.get("attachments") or unit_payload.get("pages") or data.get("pages") or []
    else:
        unit_payload = {}
        pages_payload = []
    title_id = (
        _maybe_str(unit_payload.get("slug"))
        or _maybe_str(unit_payload.get("slug_url"))
        or _maybe_str(unit_payload.get("manga_slug"))
        or _maybe_str(unit_payload.get("manga_id"))
        or _maybe_str(unit_payload.get("title_id"))
        or ""
    )
    unit = parse_unit(unit_payload, title_id=title_id)
    unit.id = build_unit_id(
        title_id=unit.title_id,
        number=unit.number,
        volume=unit.volume,
        branch_id=_maybe_str(unit_payload.get("branch_id")),
    ) or str(unit_payload.get("id") or unit_id)
    unit.pages = parse_pages(pages_payload, image_base_url=image_base_url)
    return unit


def parse_pages(payload: Any, image_base_url: str = "https://img2.imglib.info") -> list[Page]:
    """Normalize provider page payloads into page assets.

    Args:
        payload: Raw pages payload.
        image_base_url: Base URL used to resolve relative page paths.

    Returns:
        Normalized pages.
    """

    if not isinstance(payload, list):
        return []
    pages: list[Page] = []
    for index, item in enumerate(payload, start=1):
        if isinstance(item, str):
            url = item
            width = None
            height = None
        else:
            url = item.get("url") or item.get("src") or item.get("link")
            width = item.get("width")
            height = item.get("height")
        if not url:
            continue
        resolved_url = _resolve_page_url(url, image_base_url)
        pages.append(
            Page(
                index=index,
                image=Asset(url=resolved_url, filename=f"{index:03}{_guess_extension(resolved_url)}"),
                width=width,
                height=height,
            )
        )
    return pages


def _extract_cover_url(payload: dict[str, Any]) -> str | None:
    """Extract a cover URL from common payload shapes.

    Args:
        payload: Raw title payload.

    Returns:
        A cover URL when present.
    """

    cover = payload.get("cover") or payload.get("cover_url") or payload.get("poster") or payload.get("image")
    if isinstance(cover, str):
        return cover
    if isinstance(cover, dict):
        return _maybe_str(cover.get("default") or cover.get("thumbnail") or cover.get("url"))
    return None


def _filename_from_url(url: str, fallback: str) -> str:
    """Derive a filename from a URL.

    Args:
        url: Source URL.
        fallback: Fallback filename.

    Returns:
        The derived filename.
    """

    name = url.rstrip("/").rsplit("/", 1)[-1]
    return name or fallback


def _resolve_page_url(url: str, image_base_url: str) -> str:
    """Resolve MangaLib page URLs into absolute downloadable URLs.

    Args:
        url: Raw page path or URL from the provider payload.
        image_base_url: Base URL used for relative image paths.

    Returns:
        An absolute image URL.
    """

    if url.startswith("http://") or url.startswith("https://"):
        return url
    if url.startswith("//manga/"):
        return f"{image_base_url.rstrip('/')}{url[1:]}"
    if url.startswith("/manga/"):
        return f"{image_base_url.rstrip('/')}{url}"
    if url.startswith("//"):
        return f"https:{url}"
    return url


def _guess_extension(url: str) -> str:
    """Guess a file extension from a URL.

    Args:
        url: Asset URL.

    Returns:
        A filename extension starting with a dot.
    """

    for extension in (".jpg", ".jpeg", ".png", ".webp"):
        if extension in url.lower():
            return extension
    return ".jpg"


def _maybe_str(value: Any) -> str | None:
    """Convert a value to a stripped string when possible.

    Args:
        value: Raw payload value.

    Returns:
        A stripped string or `None`.
    """

    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _parse_number(value: str) -> float | None:
    """Best-effort numeric parsing for chapter sort keys.

    Args:
        value: Human-readable unit number.

    Returns:
        A float sort key or `None`.
    """

    try:
        return float(value.replace(",", "."))
    except ValueError:
        return None


def build_unit_id(
    title_id: str,
    number: str,
    volume: str | None = None,
    branch_id: str | None = None,
) -> str:
    """Build a stable unit identifier for slug-based chapter routes.

    Args:
        title_id: Parent title slug or identifier.
        number: Chapter number.
        volume: Optional chapter volume.
        branch_id: Optional scanlation branch identifier.

    Returns:
        A composite identifier that can be decoded back into request params.
    """

    return ":::".join([title_id, volume or "", number, branch_id or ""])


def parse_unit_id(unit_id: str) -> dict[str, str | None]:
    """Decode a composite unit identifier into chapter request parameters.

    Args:
        unit_id: Composite unit identifier.

    Returns:
        Decoded title slug, chapter number, volume, and branch identifier.
    """

    title_id, volume, number, branch_id = (unit_id.split(":::", maxsplit=3) + ["", "", "", ""])[:4]
    return {
        "title_id": title_id,
        "volume": volume or None,
        "number": number or None,
        "branch_id": branch_id or None,
    }
