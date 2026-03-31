"""Low-level HTTP client for MangaLib endpoints."""

from __future__ import annotations

from typing import Any

import httpx
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential

from manga_sdk.core.errors import ProviderUnavailable, RateLimited, SessionExpired
from manga_sdk.providers.mangalib.errors import raise_for_status


class MangaLibAPIClient:
    """Wraps HTTP calls and maps transport errors into SDK errors.

    Example:
        api = MangaLibAPIClient(client, "https://api.example.test")
        data = await api.get_json("/api/manga")
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        base_url: str,
        *,
        max_retries: int = 3,
        retry_wait_seconds: float = 0.5,
    ) -> None:
        """Store the shared HTTP client and provider base URL.

        Args:
            client: Shared HTTP client.
            base_url: Provider base URL.
            max_retries: Maximum transient retry attempts.
            retry_wait_seconds: Retry backoff multiplier in seconds.

        Returns:
            None.
        """

        self.client = client
        self.base_url = base_url.rstrip("/")
        self.max_retries = max_retries
        self.retry_wait_seconds = retry_wait_seconds

    async def get_json(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        operation: str = "request",
        not_found_error: type[Exception] | None = None,
    ) -> dict[str, Any] | list[Any]:
        """Issue a GET request and decode JSON with retry handling.

        Args:
            path: Provider-relative path.
            params: Optional query parameters.
            operation: Logical provider operation name.
            not_found_error: Optional custom error type for 404 responses.

        Returns:
            Decoded JSON payload.
        """

        url = f"{self.base_url}{path}"
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(
                multiplier=self.retry_wait_seconds,
                min=self.retry_wait_seconds,
                max=4,
            ),
            retry=retry_if_exception_type((httpx.HTTPError, ProviderUnavailable, RateLimited, SessionExpired)),
            reraise=True,
        ):
            with attempt:
                try:
                    response = await self.client.get(url, params=params)
                except httpx.HTTPError as exc:
                    raise ProviderUnavailable(
                        f"MangaLib request failed for {url}: {exc}",
                        provider="mangalib",
                    ) from exc
                if response.is_error:
                    raise_for_status(operation, response, not_found_error=not_found_error)
                try:
                    return response.json()
                except ValueError as exc:
                    raise ProviderUnavailable(
                        f"MangaLib returned invalid JSON for {url}.",
                        provider="mangalib",
                    ) from exc
        raise ProviderUnavailable(f"MangaLib request failed for {url}.", provider="mangalib")


MangaLibClient = MangaLibAPIClient
