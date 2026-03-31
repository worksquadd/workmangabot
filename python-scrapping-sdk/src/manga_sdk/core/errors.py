"""Typed SDK error hierarchy."""

from __future__ import annotations


class MangaSDKError(Exception):
    """Base class for all SDK errors.

    Example:
        raise MangaSDKError("unexpected provider failure")

    Args:
        message: Human-readable error message.
        provider: Provider name when known.
        status_code: Upstream HTTP status code when known.

    Returns:
        None.
    """

    def __init__(
        self,
        message: str,
        provider: str | None = None,
        status_code: int | None = None,
    ) -> None:
        """Store shared error context.

        Args:
            message: Human-readable error message.
            provider: Provider name when known.
            status_code: Upstream HTTP status code when known.

        Returns:
            None.
        """

        super().__init__(message)
        self.provider = provider
        self.status_code = status_code


class ProviderUnavailable(MangaSDKError):
    """Raised when a provider endpoint is unavailable.

    Example:
        raise ProviderUnavailable("provider returned 503")
    """


class BlockedByAntibot(MangaSDKError):
    """Raised when anti-bot protections block requests.

    Example:
        raise BlockedByAntibot("request blocked")
    """


class RateLimited(MangaSDKError):
    """Raised when a provider throttles the client.

    Example:
        raise RateLimited("too many requests")
    """


class SessionExpired(MangaSDKError):
    """Raised when provider session state is no longer valid.

    Example:
        raise SessionExpired("session cookie expired")
    """


class RegionBlocked(MangaSDKError):
    """Raised when the provider blocks access by region.

    Example:
        raise RegionBlocked("access denied in this region")
    """


class TitleNotFound(MangaSDKError):
    """Raised when the requested title does not exist.

    Example:
        raise TitleNotFound("title 42 was not found")
    """


class UnitNotAvailable(MangaSDKError):
    """Raised when a chapter or unit cannot be loaded.

    Example:
        raise UnitNotAvailable("chapter 10 is not available")
    """


class ImageDownloadFailed(MangaSDKError):
    """Raised when one or more unit pages cannot be downloaded.

    Example:
        raise ImageDownloadFailed("page 3 download failed")
    """
