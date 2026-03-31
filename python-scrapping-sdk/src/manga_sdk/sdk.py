"""Public async SDK entrypoint."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from manga_sdk.config import SDKSettings
from manga_sdk.core.cache import SQLiteCache
from manga_sdk.core.errors import (
    BlockedByAntibot,
    ProviderUnavailable,
    RateLimited,
    RegionBlocked,
    SessionExpired,
)
from manga_sdk.core.exports import export_cbz
from manga_sdk.core.interfaces import Provider
from manga_sdk.core.observability import MetricsCollector, OperationTimer
from manga_sdk.core.storage import DebugStorage
from manga_sdk.core.types import Title, Unit
from manga_sdk.providers.mangadex import MangaDexProvider, MangaDexSettings
from manga_sdk.providers.mangalib import MangaLibProvider, MangaLibSettings


class AsyncMangaSDK:
    """Coordinates providers, cache, export, and observability.

    Example:
        sdk = AsyncMangaSDK()
        results = await sdk.search("solo leveling")
    """

    def __init__(
        self,
        settings: SDKSettings | None = None,
        mangalib: MangaLibSettings | None = None,
        mangadex: MangaDexSettings | None = None,
        provider: Provider | None = None,
        providers: dict[str, Provider] | None = None,
        default_provider: str = "auto",
        provider_order: tuple[str, ...] = ("mangalib", "mangadex"),
    ) -> None:
        """Create the SDK with optional provider overrides.

        Args:
            settings: Shared SDK settings.
            mangalib: MangaLib provider settings.
            mangadex: MangaDex provider settings.
            provider: Optional provider override for tests.
            providers: Optional provider registry override for tests or custom wiring.
            default_provider: Default provider or `auto` fallback mode.
            provider_order: Provider preference order for `auto` mode.

        Returns:
            None.
        """

        self.settings = settings or SDKSettings()
        self.metrics = MetricsCollector()
        self.cache = SQLiteCache(self.settings.cache_path) if self.settings.cache_path else None
        self.debug_storage = DebugStorage(self.settings.debug_dir) if self.settings.debug_dir else None
        self.default_provider = default_provider
        self.provider_order = provider_order
        self.providers = self._build_providers(
            provider=provider,
            providers=providers,
            mangalib=mangalib,
            mangadex=mangadex,
        )
        self._active_provider_name = provider.name if provider is not None else None
        self.provider = self.providers[self._resolve_provider_name(default_provider)]

    async def search(self, query: str, provider: str = "auto") -> list[Title]:
        """Search titles by query.

        Args:
            query: User search query.
            provider: Provider name or `auto`.

        Returns:
            A list of normalized titles.
        """

        if provider == "auto":
            last_error: Exception | None = None
            for provider_name in self._provider_candidates():
                selected = self.providers[provider_name]
                try:
                    with OperationTimer(self.metrics, f"{provider_name}.search.latency"):
                        titles = await selected.search(query)
                except _FALLBACK_ERRORS as exc:
                    last_error = exc
                    continue
                self._set_active_provider(provider_name)
                return titles
            if last_error is not None:
                raise last_error
            raise ValueError("No providers are configured for auto search.")
        selected = self._get_provider(provider)
        with OperationTimer(self.metrics, f"{selected.name}.search.latency"):
            titles = await selected.search(query)
        self._set_active_provider(selected.name)
        return titles

    async def get_title(self, title_id: str, provider: str = "auto") -> Title:
        """Fetch a single title by identifier.

        Args:
            title_id: Provider title identifier.
            provider: Provider name or `auto`.

        Returns:
            A normalized title.
        """

        selected = self._get_provider(provider)
        with OperationTimer(self.metrics, f"{selected.name}.get_title.latency"):
            return await selected.get_title(title_id)

    async def list_units(self, title_id: str, provider: str = "auto") -> list[Unit]:
        """Fetch units for a title.

        Args:
            title_id: Provider title identifier.
            provider: Provider name or `auto`.

        Returns:
            A list of normalized units.
        """

        selected = self._get_provider(provider)
        with OperationTimer(self.metrics, f"{selected.name}.list_units.latency"):
            return await selected.list_units(title_id)

    async def get_unit_content(self, unit_id: str, provider: str = "auto") -> Unit:
        """Fetch a unit with page content.

        Args:
            unit_id: Provider unit identifier.
            provider: Provider name or `auto`.

        Returns:
            A normalized unit with pages.
        """

        selected = self._get_provider(provider)
        with OperationTimer(self.metrics, f"{selected.name}.get_unit_content.latency"):
            return await selected.get_unit_content(unit_id)

    async def export_cbz(self, unit: Unit, output_path: str | Path, provider: str = "auto") -> Path:
        """Export a loaded unit to a CBZ archive.

        Args:
            unit: Loaded unit with pages.
            output_path: Destination archive path.
            provider: Provider name or `auto`.

        Returns:
            The written archive path.
        """

        selected = self._get_provider(provider)
        with OperationTimer(self.metrics, f"{selected.name}.export_cbz.latency"):
            return await export_cbz(
                unit=unit,
                output_path=Path(output_path),
                provider_name=selected.name,
                client=selected.export_client,
                debug_storage=self.debug_storage,
            )

    async def close(self) -> None:
        """Close provider resources.

        Args:
            None.

        Returns:
            None.
        """

        seen: set[int] = set()
        for provider in self.providers.values():
            identifier = id(provider)
            if identifier in seen:
                continue
            seen.add(identifier)
            await provider.close()

    async def __aenter__(self) -> "AsyncMangaSDK":
        """Enter the async SDK context manager.

        Args:
            None.

        Returns:
            The SDK instance.
        """

        return self

    async def __aexit__(self, *_args: object) -> None:
        """Close the SDK when leaving an async context.

        Args:
            *_args: Async context manager exception arguments.

        Returns:
            None.
        """

        await self.close()

    def health_snapshot(self) -> dict[str, object]:
        """Return an in-memory health and metrics snapshot.

        Args:
            None.

        Returns:
            A serializable metrics snapshot.
        """

        return self.metrics.snapshot()

    async def run_health_check(self, provider: str = "auto") -> dict[str, Any]:
        """Run the provider happy-path using configured smoke targets.

        Args:
            provider: Provider name or `auto`.

        Returns:
            A serializable health summary.
        """

        if provider == "auto":
            last_error: Exception | None = None
            for provider_name in self._provider_candidates():
                try:
                    result = await self._run_provider_health_check(self.providers[provider_name])
                except _FALLBACK_ERRORS as exc:
                    last_error = exc
                    continue
                self._set_active_provider(provider_name)
                return result
            if last_error is not None:
                raise last_error
            raise ValueError("No providers are configured for health checks.")
        selected = self._get_provider(provider)
        self._set_active_provider(selected.name)
        return await self._run_provider_health_check(selected)

    async def _run_provider_health_check(self, provider: Provider) -> dict[str, Any]:
        """Run the smoke flow against one concrete provider.

        Args:
            provider: Provider instance to verify.

        Returns:
            A serializable health summary.
        """

        settings = getattr(provider, "settings", None)
        smoke_targets = getattr(settings, "smoke_targets", None)
        search_query = smoke_targets.query if smoke_targets is not None else "solo"
        result: dict[str, Any] = {"provider": provider.name, "checks": {}}

        titles = await provider.search(search_query)
        result["checks"]["search"] = {"query": search_query, "count": len(titles)}
        units: list[Unit] = []
        if smoke_targets is not None and smoke_targets.title_id:
            title = await provider.get_title(smoke_targets.title_id)
            units = await provider.list_units(smoke_targets.title_id)
            result["checks"]["title"] = {"id": title.id, "name": title.name}
            result["checks"]["units"] = {"count": len(units)}
        if smoke_targets is not None and smoke_targets.title_id and smoke_targets.unit_number:
            unit = _find_smoke_unit(
                units,
                number=smoke_targets.unit_number,
                volume=smoke_targets.unit_volume,
                branch_id=getattr(smoke_targets, "unit_branch_id", None),
            )
            if unit is None:
                raise ValueError(f"Configured {provider.name} smoke unit was not found in the live chapters list.")
            unit = await provider.get_unit_content(unit.id)
            result["checks"]["unit"] = {"id": unit.id, "pages": len(unit.pages)}
        result["metrics"] = self.health_snapshot()
        return result

    def _get_provider(self, provider: str) -> Provider:
        """Resolve a configured provider by name.

        Args:
            provider: Provider name or `auto`.

        Returns:
            The matching provider instance.
        """

        provider_name = self._resolve_provider_name(provider)
        return self.providers[provider_name]

    def _resolve_provider_name(self, provider: str) -> str:
        """Resolve the provider name used for one operation.

        Args:
            provider: Provider name or `auto`.

        Returns:
            The concrete provider name.
        """

        if provider == "auto":
            if self._active_provider_name is not None:
                return self._active_provider_name
            candidates = self._provider_candidates()
            if not candidates:
                raise ValueError("No providers are configured.")
            return candidates[0]
        if provider not in self.providers:
            raise ValueError(f"Unsupported provider: {provider}")
        return provider

    def _provider_candidates(self) -> list[str]:
        """Return providers in the configured preference order.

        Args:
            None.

        Returns:
            Ordered provider names.
        """

        ordered: list[str] = []
        if self.default_provider != "auto" and self.default_provider in self.providers:
            ordered.append(self.default_provider)
        ordered.extend(
            name for name in self.provider_order if name in self.providers and name not in ordered
        )
        if ordered:
            return ordered
        return list(self.providers)

    def _set_active_provider(self, provider_name: str) -> None:
        """Persist the last successful provider for `auto` mode.

        Args:
            provider_name: Concrete provider name.

        Returns:
            None.
        """

        self._active_provider_name = provider_name
        self.provider = self.providers[provider_name]

    def _build_providers(
        self,
        *,
        provider: Provider | None,
        providers: dict[str, Provider] | None,
        mangalib: MangaLibSettings | None,
        mangadex: MangaDexSettings | None,
    ) -> dict[str, Provider]:
        """Instantiate the configured provider registry.

        Args:
            provider: Optional direct provider override.
            providers: Optional direct provider registry override.
            mangalib: Optional MangaLib settings.
            mangadex: Optional MangaDex settings.

        Returns:
            A provider name to provider instance mapping.
        """

        if providers is not None:
            return providers
        if provider is not None:
            return {provider.name: provider}
        return {
            "mangalib": MangaLibProvider(
                settings=mangalib or MangaLibSettings(user_agent=self.settings.user_agent),
                metrics=self.metrics,
                cache=self.cache,
                debug_storage=self.debug_storage,
            ),
            "mangadex": MangaDexProvider(
                settings=mangadex or MangaDexSettings(user_agent=self.settings.user_agent),
                metrics=self.metrics,
                cache=self.cache,
                debug_storage=self.debug_storage,
            ),
        }


_FALLBACK_ERRORS = (
    BlockedByAntibot,
    ProviderUnavailable,
    RateLimited,
    RegionBlocked,
    SessionExpired,
)


def _find_smoke_unit(
    units: list[Unit],
    number: str,
    volume: str | None = None,
    branch_id: str | None = None,
) -> Unit | None:
    """Find the configured smoke target inside a normalized unit list.

    Args:
        units: Available units for a title.
        number: Target chapter number.
        volume: Optional target volume.
        branch_id: Optional target branch identifier.

    Returns:
        The matching unit when present, otherwise `None`.
    """

    fallback: Unit | None = None
    for unit in units:
        if unit.number != number:
            continue
        if volume is not None and unit.volume != volume:
            continue
        if branch_id is None:
            return unit
        if unit.id.endswith(f":::{branch_id}"):
            return unit
        if fallback is None:
            fallback = unit
    return fallback
