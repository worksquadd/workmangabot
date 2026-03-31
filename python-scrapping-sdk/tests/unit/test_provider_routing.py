"""Unit tests for provider routing inside the SDK."""

from __future__ import annotations

from pathlib import Path

import pytest

from manga_sdk.config import SDKSettings
from manga_sdk.core.errors import ProviderUnavailable
from manga_sdk.core.interfaces import Provider
from manga_sdk.core.types import Asset, Page, Title, Unit
from manga_sdk.sdk import AsyncMangaSDK


class StubSmokeTargets:
    """Minimal smoke target container for routing tests.

    Example:
        targets = StubSmokeTargets(query="query", title_id="title-1", unit_number="1")
    """

    def __init__(self, query: str, title_id: str, unit_number: str) -> None:
        """Store the static smoke target values.

        Args:
            query: Search query.
            title_id: Title identifier.
            unit_number: Chapter number.

        Returns:
            None.
        """

        self.query = query
        self.title_id = title_id
        self.unit_number = unit_number
        self.unit_volume = None
        self.unit_branch_id = None


class StubSettings:
    """Minimal provider settings container for routing tests.

    Example:
        settings = StubSettings(query="query", title_id="title-1", unit_number="1")
    """

    def __init__(self, query: str, title_id: str, unit_number: str) -> None:
        """Store smoke targets for the stub provider.

        Args:
            query: Search query.
            title_id: Title identifier.
            unit_number: Chapter number.

        Returns:
            None.
        """

        self.smoke_targets = StubSmokeTargets(query=query, title_id=title_id, unit_number=unit_number)


class StubProvider(Provider):
    """Small in-memory provider used to verify SDK routing.

    Example:
        provider = StubProvider(name="stub", title_id="title-1", chapter_number="1")
    """

    def __init__(self, name: str, title_id: str, chapter_number: str, fail_search: bool = False) -> None:
        """Store a deterministic provider response set.

        Args:
            name: Provider name.
            title_id: Stable title identifier.
            chapter_number: Stable chapter number.
            fail_search: Whether search should raise.

        Returns:
            None.
        """

        self.name = name
        self.settings = StubSettings(query=f"{name} query", title_id=title_id, unit_number=chapter_number)
        self.fail_search = fail_search
        self.search_calls = 0

    @property
    def export_client(self):  # type: ignore[override]
        """Expose no export client for this stub provider.

        Args:
            None.

        Returns:
            None.
        """

        return None

    async def search(self, query: str) -> list[Title]:
        """Return one deterministic title or raise a provider error.

        Args:
            query: Search query.

        Returns:
            One normalized title.
        """

        self.search_calls += 1
        if self.fail_search:
            raise ProviderUnavailable(f"{self.name} unavailable", provider=self.name)
        return [Title(id=self.settings.smoke_targets.title_id, name=f"{self.name} title")]

    async def get_title(self, title_id: str) -> Title:
        """Return the deterministic title for the stub provider.

        Args:
            title_id: Provider title identifier.

        Returns:
            One normalized title.
        """

        return Title(id=title_id, name=f"{self.name} title")

    async def list_units(self, title_id: str) -> list[Unit]:
        """Return one deterministic chapter for the stub provider.

        Args:
            title_id: Provider title identifier.

        Returns:
            One normalized unit.
        """

        return [Unit(id=f"{self.name}-unit", title_id=title_id, number=self.settings.smoke_targets.unit_number)]

    async def get_unit_content(self, unit_id: str) -> Unit:
        """Return one deterministic chapter with a single page.

        Args:
            unit_id: Provider unit identifier.

        Returns:
            One normalized unit with pages.
        """

        return Unit(
            id=unit_id,
            title_id=self.settings.smoke_targets.title_id,
            number=self.settings.smoke_targets.unit_number,
            pages=[Page(index=1, image=Asset(url="https://cdn.example.test/page.jpg", filename="001.jpg"))],
        )

    async def close(self) -> None:
        """Close the stub provider.

        Args:
            None.

        Returns:
            None.
        """


@pytest.mark.asyncio
async def test_sdk_uses_default_provider_when_none_is_supplied(tmp_path: Path) -> None:
    """Route SDK calls to the configured default provider.

    Args:
        tmp_path: Temporary pytest directory.

    Returns:
        None.
    """

    mangadex = StubProvider(name="mangadex", title_id="md-title", chapter_number="300")
    mangalib = StubProvider(name="mangalib", title_id="ml-title", chapter_number="1")
    sdk = AsyncMangaSDK(
        settings=SDKSettings(cache_path=tmp_path / "cache.sqlite"),
        providers={"mangadex": mangadex, "mangalib": mangalib},
        default_provider="mangadex",
    )

    titles = await sdk.search("blue lock")

    assert titles[0].id == "md-title"
    assert mangadex.search_calls == 1
    assert mangalib.search_calls == 0
    await sdk.close()


@pytest.mark.asyncio
async def test_sdk_health_check_falls_back_to_second_provider_in_auto_mode(tmp_path: Path) -> None:
    """Fallback to the next provider when the first provider is unavailable.

    Args:
        tmp_path: Temporary pytest directory.

    Returns:
        None.
    """

    mangadex = StubProvider(name="mangadex", title_id="md-title", chapter_number="300", fail_search=True)
    mangalib = StubProvider(name="mangalib", title_id="ml-title", chapter_number="1")
    sdk = AsyncMangaSDK(
        settings=SDKSettings(cache_path=tmp_path / "cache.sqlite"),
        providers={"mangadex": mangadex, "mangalib": mangalib},
        default_provider="mangadex",
    )

    health = await sdk.run_health_check(provider="auto")

    assert health["provider"] == "mangalib"
    assert health["checks"]["unit"]["pages"] == 1
    assert mangadex.search_calls == 1
    assert mangalib.search_calls == 1
    await sdk.close()
