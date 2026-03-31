"""High-level MangaDex provider adapter."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from pydantic import Field

from manga_sdk.core.cache import CacheBackend
from manga_sdk.core.errors import TitleNotFound, UnitNotAvailable
from manga_sdk.core.interfaces import Provider
from manga_sdk.core.observability import MetricsCollector, StructuredLogger
from manga_sdk.core.storage import DebugStorage
from manga_sdk.core.types import Title, Unit
from manga_sdk.providers.mangadex.client import MangaDexAPIClient
from manga_sdk.providers.mangadex.health import MangaDexSmokeTargets
from manga_sdk.providers.mangadex.models import (
    MangaDexSettingsModel,
    parse_title,
    parse_titles,
    parse_unit_content,
    parse_units,
)


class MangaDexSettings(MangaDexSettingsModel):
    """Public settings for the MangaDex provider.

    Example:
        settings = MangaDexSettings(base_url="https://api.mangadex.org")
    """

    smoke_targets: MangaDexSmokeTargets = Field(default_factory=MangaDexSmokeTargets)


class MangaDexProvider(Provider):
    """Implements the normalized SDK contract for MangaDex.

    Example:
        provider = MangaDexProvider()
        titles = await provider.search("berserk")
    """

    name = "mangadex"

    def __init__(
        self,
        settings: MangaDexSettings | None = None,
        *,
        metrics: MetricsCollector | None = None,
        cache: CacheBackend | None = None,
        debug_storage: DebugStorage | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        """Create the provider adapter and shared HTTP resources.

        Args:
            settings: Provider settings.
            metrics: Optional metrics collector.
            cache: Optional metadata cache.
            debug_storage: Optional raw payload storage.
            client: Optional shared HTTP client.

        Returns:
            None.
        """

        self.settings = settings or MangaDexSettings()
        self.metrics = metrics or MetricsCollector()
        self.cache = cache
        self.debug_storage = debug_storage
        self.logger = StructuredLogger("manga_sdk.providers.mangadex")
        self._client = client or httpx.AsyncClient(
            headers={"User-Agent": self.settings.user_agent, **self.settings.default_headers},
            timeout=self.settings.timeout,
            follow_redirects=True,
            http2=True,
        )
        self._request_gate = asyncio.Semaphore(self.settings.concurrency_limit)
        self.api = MangaDexAPIClient(
            self._client,
            self.settings.base_url,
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

        cache_key = f"mangadex:search:{query}"
        cached = await self._get_cache(cache_key)
        if cached is not None:
            return [Title.model_validate(item) for item in cached if isinstance(item, dict)]
        payload = await self._fetch_json(
            "/manga",
            params=self._build_search_params(query),
            operation="search",
        )
        titles = parse_titles(
            payload,
            cover_base_url=self.settings.cover_base_url,
            website_url=self.settings.website_url,
        )
        await self._store_payload("search", query, cache_key, payload, [item.model_dump(mode="json") for item in titles])
        self.metrics.increment("mangadex.search.success")
        return titles

    async def get_title(self, title_id: str) -> Title:
        """Load a title by identifier.

        Args:
            title_id: Provider title identifier.

        Returns:
            A normalized title.
        """

        cache_key = f"mangadex:title:{title_id}"
        cached = await self._get_cache(cache_key)
        if cached is not None and isinstance(cached, dict):
            return Title.model_validate(cached)
        payload = await self._fetch_json(
            f"/manga/{title_id}",
            params={"includes[]": ["cover_art"]},
            operation="get_title",
            not_found_error=TitleNotFound,
        )
        title = parse_title(
            payload["data"],
            cover_base_url=self.settings.cover_base_url,
            website_url=self.settings.website_url,
        )
        await self._store_payload("title", title_id, cache_key, payload, title.model_dump(mode="json"))
        self.metrics.increment("mangadex.get_title.success")
        return title

    async def list_units(self, title_id: str) -> list[Unit]:
        """List units for a title.

        Args:
            title_id: Provider title identifier.

        Returns:
            Normalized units for the title.
        """

        cache_key = f"mangadex:units:{title_id}"
        cached = await self._get_cache(cache_key)
        if cached is not None:
            return [Unit.model_validate(item) for item in cached if isinstance(item, dict)]
        units = await self._list_all_units(title_id)
        normalized = [item.model_dump(mode="json") for item in units]
        await self._store_payload("units", title_id, cache_key, {"data": normalized}, normalized)
        self.metrics.increment("mangadex.list_units.success")
        return units

    async def get_unit_content(self, unit_id: str) -> Unit:
        """Load a unit together with page content.

        Args:
            unit_id: Provider unit identifier.

        Returns:
            A normalized unit with pages.
        """

        cache_key = f"mangadex:unit:{unit_id}"
        cached = await self._get_cache(cache_key)
        if cached is not None and isinstance(cached, dict):
            return Unit.model_validate(cached)
        chapter_payload = await self._fetch_json(
            f"/chapter/{unit_id}",
            params={"includes[]": ["manga"]},
            operation="get_unit_content",
            not_found_error=UnitNotAvailable,
        )
        at_home_payload = await self._fetch_json(
            f"/at-home/server/{unit_id}",
            operation="get_unit_pages",
            not_found_error=UnitNotAvailable,
        )
        unit = parse_unit_content(
            chapter_payload,
            at_home_payload,
            website_url=self.settings.website_url,
        )
        await self._store_payload("unit", unit_id, cache_key, chapter_payload, unit.model_dump(mode="json"))
        self.metrics.increment("mangadex.get_unit_content.success")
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
        """Coordinate provider concurrency limits around API access.

        Args:
            path: Provider-relative path.
            params: Optional query parameters.
            operation: Logical provider operation name.
            not_found_error: Optional custom error type for 404 responses.

        Returns:
            The decoded provider JSON payload.
        """

        async with self._request_gate:
            return await self.api.get_json(
                path,
                params=params,
                operation=operation,
                not_found_error=not_found_error,
            )

    async def _list_all_units(self, title_id: str) -> list[Unit]:
        """Collect paginated chapter results for one title.

        Args:
            title_id: Provider title identifier.

        Returns:
            Normalized units for the title.
        """

        units: list[Unit] = []
        offset = 0
        total: int | None = None
        while total is None or offset < total:
            payload = await self._fetch_json(
                "/chapter",
                params=self._build_unit_params(title_id, offset=offset),
                operation="list_units",
                not_found_error=TitleNotFound,
            )
            units.extend(parse_units(payload, title_id=title_id))
            if not isinstance(payload, dict):
                break
            total = int(payload.get("total") or 0)
            limit = int(payload.get("limit") or self.settings.chapter_page_size)
            if total == 0 or limit <= 0:
                break
            offset += limit
        return units

    def _build_search_params(self, query: str) -> dict[str, Any]:
        """Build the MangaDex search query parameters.

        Args:
            query: User search query.

        Returns:
            Provider query parameters.
        """

        params: dict[str, Any] = {
            "title": query,
            "limit": self.settings.search_limit,
            "includes[]": ["cover_art"],
            "contentRating[]": ["safe", "suggestive", "erotica", "pornographic"],
        }
        if self.settings.translated_languages:
            params["availableTranslatedLanguage[]"] = self.settings.translated_languages
        return params

    def _build_unit_params(self, title_id: str, *, offset: int) -> dict[str, Any]:
        """Build the MangaDex chapter list query parameters.

        Args:
            title_id: Provider title identifier.
            offset: Pagination offset.

        Returns:
            Provider query parameters.
        """

        params: dict[str, Any] = {
            "manga": title_id,
            "limit": self.settings.chapter_page_size,
            "offset": offset,
            "order[volume]": "asc",
            "order[chapter]": "asc",
            "contentRating[]": ["safe", "suggestive", "erotica", "pornographic"],
        }
        if self.settings.translated_languages:
            params["translatedLanguage[]"] = self.settings.translated_languages
        return params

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
            await self.debug_storage.write_json(f"mangadex/{operation}/{identifier}.json", raw_payload)
