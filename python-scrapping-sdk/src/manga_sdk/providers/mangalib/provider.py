"""High-level MangaLib provider adapter."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
from pydantic import Field

from manga_sdk.core.cache import CacheBackend
from manga_sdk.core.errors import TitleNotFound, UnitNotAvailable
from manga_sdk.core.interfaces import Provider
from manga_sdk.core.observability import MetricsCollector, StructuredLogger
from manga_sdk.core.storage import DebugStorage
from manga_sdk.core.types import Title, Unit
from manga_sdk.providers.mangalib.client import MangaLibAPIClient
from manga_sdk.providers.mangalib.health import MangaLibSmokeTargets
from manga_sdk.providers.mangalib.mirrors import resolve_base_url
from manga_sdk.providers.mangalib.models import (
    MangaLibSettingsModel,
    parse_unit_id,
    parse_title,
    parse_titles,
    parse_unit_content,
    parse_units,
)
from manga_sdk.providers.mangalib.session import MangaLibSession


class MangaLibSettings(MangaLibSettingsModel):
    """Public settings for the MangaLib provider.

    Example:
        settings = MangaLibSettings(base_url="https://api.example.test")
    """

    smoke_targets: MangaLibSmokeTargets = Field(default_factory=MangaLibSmokeTargets)


class MangaLibProvider(Provider):
    """Implements the normalized SDK contract for MangaLib.

    Example:
        provider = MangaLibProvider()
        titles = await provider.search("solo leveling")
    """

    name = "mangalib"

    def __init__(
        self,
        settings: MangaLibSettings | None = None,
        *,
        metrics: MetricsCollector | None = None,
        cache: CacheBackend | None = None,
        debug_storage: DebugStorage | None = None,
        client: httpx.AsyncClient | None = None,
        session_bootstrapper: Callable[[httpx.AsyncClient], Awaitable[None]] | None = None,
    ) -> None:
        """Create the provider adapter and shared HTTP resources.

        Args:
            settings: Provider settings.
            metrics: Optional metrics collector.
            cache: Optional metadata cache.
            debug_storage: Optional raw payload storage.
            client: Optional shared HTTP client.
            session_bootstrapper: Optional callback for cookie bootstrap.

        Returns:
            None.
        """

        self.settings = settings or MangaLibSettings()
        self.metrics = metrics or MetricsCollector()
        self.cache = cache
        self.debug_storage = debug_storage
        self.logger = StructuredLogger("manga_sdk.providers.mangalib")
        self.base_url = resolve_base_url(self.settings.base_url, self.settings.mirrors)
        default_headers = {
            "Site-Id": self.settings.site_id,
            "Origin": self.settings.origin,
            "Referer": self.settings.referer,
            "Client-Time-Zone": self.settings.client_time_zone,
            **self.settings.default_headers,
        }
        if self.settings.auth_token:
            default_headers["Authorization"] = self.settings.auth_token
        if self.settings.xsrf_token:
            default_headers["X-XSRF-TOKEN"] = self.settings.xsrf_token
        self._client = client or httpx.AsyncClient(
            headers={"User-Agent": self.settings.user_agent, **default_headers},
            timeout=self.settings.timeout,
            follow_redirects=True,
            http2=True,
        )
        if self.settings.session_cookie:
            self._client.cookies.set("mangalib_session", self.settings.session_cookie, domain=".mangalib.org")
            self._client.cookies.set("mangalib_session", self.settings.session_cookie, domain=".cdnlibs.org")
            self._client.cookies.set("mangalib_session", self.settings.session_cookie, domain=".hentaicdn.org")
        if self.settings.xsrf_token:
            self._client.cookies.set("XSRF-TOKEN", self.settings.xsrf_token, domain=".mangalib.org")
            self._client.cookies.set("XSRF-TOKEN", self.settings.xsrf_token, domain=".cdnlibs.org")
            self._client.cookies.set("XSRF-TOKEN", self.settings.xsrf_token, domain=".hentaicdn.org")
        self._request_gate = asyncio.Semaphore(self.settings.concurrency_limit)
        bootstrapper = session_bootstrapper
        if bootstrapper is None and self._should_bootstrap_web_session():
            bootstrapper = self._bootstrap_web_session
        self.session = MangaLibSession(self._client, bootstrapper=bootstrapper)
        self.api = MangaLibAPIClient(
            self._client,
            self.base_url,
            max_retries=self.settings.max_retries,
            retry_wait_seconds=self.settings.retry_wait_seconds,
        )

    @property
    def export_client(self) -> httpx.AsyncClient:
        """Expose the shared HTTP client for asset downloads.

        Args:
            None.

        Returns:
            Shared async HTTP client.
        """

        return self._client

    async def search(self, query: str) -> list[Title]:
        """Search titles by free-text query.

        Args:
            query: User search query.

        Returns:
            A list of normalized titles.
        """

        cache_key = f"mangalib:search:{query}"
        cached = await self._get_cache(cache_key)
        if cached is not None:
            return [parse_title(item) for item in cached if isinstance(item, dict)]
        payload = await self._fetch_json(
            self.settings.search_path,
            params={self.settings.search_query_param: query},
            operation="search",
        )
        titles = parse_titles(payload)
        await self._store_payload("search", query, cache_key, payload, [item.model_dump(mode="json") for item in titles])
        self.metrics.increment("mangalib.search.success")
        return titles

    async def get_title(self, title_id: str) -> Title:
        """Load a title by identifier.

        Args:
            title_id: Provider title identifier.

        Returns:
            A normalized title.
        """

        cache_key = f"mangalib:title:{title_id}"
        cached = await self._get_cache(cache_key)
        if cached is not None and isinstance(cached, dict):
            return parse_title(cached)
        payload = await self._fetch_json(
            self.settings.title_path_template.format(title_id=title_id),
            operation="get_title",
            not_found_error=TitleNotFound,
        )
        title = parse_title(payload["data"] if isinstance(payload, dict) and "data" in payload else payload)
        await self._store_payload("title", title_id, cache_key, payload, title.model_dump(mode="json"))
        self.metrics.increment("mangalib.get_title.success")
        return title

    async def list_units(self, title_id: str) -> list[Unit]:
        """List units for a title.

        Args:
            title_id: Provider title identifier.

        Returns:
            Normalized units for the title.
        """

        cache_key = f"mangalib:units:{title_id}"
        cached = await self._get_cache(cache_key)
        if cached is not None:
            return [Unit.model_validate(item) for item in cached if isinstance(item, dict)]
        payload = await self._fetch_json(
            self.settings.units_path_template.format(title_id=title_id),
            operation="list_units",
            not_found_error=TitleNotFound,
        )
        units = parse_units(payload, title_id=title_id)
        await self._store_payload("units", title_id, cache_key, payload, [item.model_dump(mode="json") for item in units])
        self.metrics.increment("mangalib.list_units.success")
        return units

    async def get_unit_content(self, unit_id: str) -> Unit:
        """Load a unit together with page content.

        Args:
            unit_id: Provider unit identifier.

        Returns:
            A normalized unit with pages.
        """

        cache_key = f"mangalib:unit:{unit_id}"
        cached = await self._get_cache(cache_key)
        if cached is not None and isinstance(cached, dict):
            return Unit.model_validate(cached)
        unit_ref = parse_unit_id(unit_id)
        title_id = unit_ref["title_id"]
        if not title_id or not unit_ref["number"]:
            raise UnitNotAvailable(f"MangaLib unit id is not a valid slug-based chapter reference: {unit_id}")
        params = {"number": unit_ref["number"]}
        if unit_ref["volume"] is not None:
            params["volume"] = unit_ref["volume"]
        if unit_ref["branch_id"] is not None:
            params["branch_id"] = unit_ref["branch_id"]
        payload = await self._fetch_json(
            self.settings.unit_content_path_template.format(title_id=title_id),
            params=params,
            operation="get_unit_content",
            not_found_error=UnitNotAvailable,
        )
        unit = parse_unit_content(
            payload,
            unit_id=unit_id,
            image_base_url=self.settings.image_base_url,
        )
        await self._store_payload("unit", unit_id, cache_key, payload, unit.model_dump(mode="json"))
        self.metrics.increment("mangalib.get_unit_content.success")
        return unit

    async def close(self) -> None:
        """Close the shared HTTP client.

        Args:
            None.

        Returns:
            None.
        """

        await self._client.aclose()

    async def _fetch_json(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        operation: str,
        not_found_error: type[Exception] | None = None,
    ) -> dict[str, Any] | list[Any]:
        """Coordinate session readiness and provider concurrency limits.

        Args:
            path: Provider-relative path.
            params: Optional query parameters.
            operation: Logical provider operation name.
            not_found_error: Optional custom error type for 404 responses.

        Returns:
            The decoded provider JSON payload.
        """

        async with self._request_gate:
            await self.session.ensure_ready()
            return await self.api.get_json(
                path,
                params=params,
                operation=operation,
                not_found_error=not_found_error,
            )

    async def _get_cache(self, key: str) -> Any | None:
        """Read a cached normalized payload when cache is enabled.

        Args:
            key: Cache key.

        Returns:
            Cached JSON payload or `None`.
        """

        if self.cache is None:
            return None
        return await self.cache.get_json(key)

    async def _store_payload(
        self,
        operation: str,
        identifier: str,
        cache_key: str,
        raw_payload: dict[str, Any] | list[Any],
        normalized_payload: dict[str, Any] | list[Any],
    ) -> None:
        """Persist normalized cache entries and optional raw debug dumps.

        Args:
            operation: Operation name.
            identifier: Operation identifier.
            cache_key: Cache key.
            raw_payload: Raw provider payload.
            normalized_payload: Normalized payload to cache.

        Returns:
            None.
        """

        self.logger.info("provider.payload", operation=operation, identifier=identifier)
        if self.cache is not None:
            await self.cache.set_json(cache_key, normalized_payload)
        if self.debug_storage is not None:
            await self.debug_storage.write_json(f"mangalib/{operation}/{identifier}.json", raw_payload)

    async def _bootstrap_web_session(self, client: httpx.AsyncClient) -> None:
        """Prime the shared client with MangaLib web cookies before API calls.

        Args:
            client: Shared HTTP client used for provider traffic.

        Returns:
            None.
        """

        if self.settings.session_cookie:
            return
        try:
            await client.get(self.settings.bootstrap_url)
        except httpx.HTTPError:
            return

    def _should_bootstrap_web_session(self) -> bool:
        """Decide whether the default web bootstrap should run for this provider.

        Args:
            None.

        Returns:
            `True` when the provider targets a real MangaLib API host.
        """

        if self.settings.session_cookie:
            return False
        active_base_url = (self.base_url or "").lower()
        return active_base_url.startswith("https://hapi.hentaicdn.org/api") or active_base_url.startswith(
            "https://api.cdnlibs.org/api"
        )
