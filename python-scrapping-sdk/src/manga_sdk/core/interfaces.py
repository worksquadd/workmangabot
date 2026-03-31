"""Shared provider-facing interfaces."""

from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from manga_sdk.core.types import Title, Unit


class Provider(ABC):
    """Abstract provider contract used by the SDK.

    Example:
        provider = SomeProvider()
        titles = await provider.search("solo leveling")
    """

    name: str

    @property
    @abstractmethod
    def export_client(self) -> httpx.AsyncClient:
        """Expose the HTTP client used for export downloads.

        Args:
            None.

        Returns:
            The configured async HTTP client.
        """

    @abstractmethod
    async def search(self, query: str) -> list[Title]:
        """Search titles for a free-text query.

        Args:
            query: User search query.

        Returns:
            A normalized list of matching titles.
        """

    @abstractmethod
    async def get_title(self, title_id: str) -> Title:
        """Load a single normalized title.

        Args:
            title_id: Provider-specific title identifier.

        Returns:
            A normalized title object.
        """

    @abstractmethod
    async def list_units(self, title_id: str) -> list[Unit]:
        """List units for a title.

        Args:
            title_id: Provider-specific title identifier.

        Returns:
            Normalized units for the title.
        """

    @abstractmethod
    async def get_unit_content(self, unit_id: str) -> Unit:
        """Load a unit together with page content.

        Args:
            unit_id: Provider-specific unit identifier.

        Returns:
            A normalized unit with page data.
        """

    @abstractmethod
    async def close(self) -> None:
        """Release provider resources.

        Args:
            None.

        Returns:
            None.
        """


class HealthCheck(ABC):
    """Describes a provider health-check flow.

    Example:
        snapshot = await health_check.run()
    """

    @abstractmethod
    async def run(self) -> dict[str, object]:
        """Execute a smoke-style health check.

        Args:
            None.

        Returns:
            A serializable health snapshot.
        """
