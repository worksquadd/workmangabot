"""Mirror resolution for MangaLib-like providers."""

from __future__ import annotations


def resolve_base_url(base_url: str | None, mirrors: list[str]) -> str:
    """Pick the preferred base URL for provider requests.

    Args:
        base_url: Explicit provider base URL override.
        mirrors: Ordered list of mirror candidates.

    Returns:
        The selected base URL.
    """

    if base_url:
        return base_url.rstrip("/")
    if not mirrors:
        raise ValueError("At least one MangaLib mirror must be configured.")
    return mirrors[0].rstrip("/")
