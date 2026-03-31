"""Session management for the MangaLib provider."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import httpx


class MangaLibSession:
    """Maintains a shared HTTP client and optional session bootstrap.

    Example:
        session = MangaLibSession(client)
        prepared = await session.ensure_ready()
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        bootstrapper: Callable[[httpx.AsyncClient], Awaitable[None]] | None = None,
    ) -> None:
        """Store the shared client and optional bootstrap callback.

        Args:
            client: Shared HTTP client.
            bootstrapper: Optional async bootstrap callback.

        Returns:
            None.
        """

        self.client = client
        self.bootstrapper = bootstrapper
        self._bootstrapped = False

    async def ensure_ready(self) -> httpx.AsyncClient:
        """Run bootstrap logic once before provider calls.

        Args:
            None.

        Returns:
            A prepared HTTP client.
        """

        if not self._bootstrapped and self.bootstrapper is not None:
            await self.bootstrapper(self.client)
            self._bootstrapped = True
        return self.client
