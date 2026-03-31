"""Provider-specific error mapping helpers."""

from __future__ import annotations

import httpx

from manga_sdk.core.errors import (
    BlockedByAntibot,
    ProviderUnavailable,
    RateLimited,
    RegionBlocked,
    SessionExpired,
    TitleNotFound,
    UnitNotAvailable,
)


def raise_for_status(
    operation: str,
    response: httpx.Response,
    *,
    not_found_error: type[Exception] | None = None,
) -> None:
    """Map provider HTTP failures to typed SDK errors.

    Args:
        operation: Provider operation name.
        response: HTTP response object.
        not_found_error: Optional custom error type for 404 responses.

    Returns:
        None.
    """

    status_code = response.status_code
    message = f"MangaLib {operation} failed with status {status_code}."
    if status_code == 401:
        raise SessionExpired(message, provider="mangalib", status_code=status_code)
    if status_code == 403:
        raise BlockedByAntibot(message, provider="mangalib", status_code=status_code)
    if status_code == 404 and not_found_error is not None:
        raise not_found_error(message)
    if status_code == 404 and operation in {"get_title", "list_units"}:
        raise TitleNotFound(message, provider="mangalib", status_code=status_code)
    if status_code == 404 and operation == "get_unit_content":
        raise UnitNotAvailable(message, provider="mangalib", status_code=status_code)
    if status_code == 429:
        raise RateLimited(message, provider="mangalib", status_code=status_code)
    if status_code == 451:
        raise RegionBlocked(message, provider="mangalib", status_code=status_code)
    if status_code >= 500:
        raise ProviderUnavailable(message, provider="mangalib", status_code=status_code)
    response.raise_for_status()
