"""Unit tests for MangaLib transport error mapping."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from manga_sdk.core.errors import RateLimited, TitleNotFound
from manga_sdk.providers.mangalib.client import MangaLibAPIClient
from manga_sdk.providers.mangalib.provider import MangaLibProvider, MangaLibSettings


@pytest.mark.asyncio
async def test_api_client_maps_429_to_rate_limited() -> None:
    """Raise a typed throttling error for HTTP 429.

    Args:
        None.

    Returns:
        None.
    """

    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=429, json={"detail": "slow down"})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        api = MangaLibAPIClient(client, "https://api.example.test", max_retries=1)
        with pytest.raises(RateLimited):
            await api.get_json("/api/manga")


@pytest.mark.asyncio
async def test_api_client_uses_not_found_override() -> None:
    """Raise the supplied not-found error type for HTTP 404.

    Args:
        None.

    Returns:
        None.
    """

    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=404, json={"detail": "missing"})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        api = MangaLibAPIClient(client, "https://api.example.test", max_retries=1)
        with pytest.raises(TitleNotFound):
            await api.get_json("/api/manga/404", not_found_error=TitleNotFound)


def test_provider_sets_live_headers_for_mangalib_requests() -> None:
    """Attach the required live MangaLib request headers.

    Args:
        None.

    Returns:
        None.
    """

    provider = MangaLibProvider(settings=MangaLibSettings())
    headers = provider.export_client.headers

    assert headers["Site-Id"] == "1"
    assert headers["Origin"] == "https://mangalib.org"
    assert headers["Referer"] == "https://mangalib.org/"
    assert headers["Client-Time-Zone"] == "UTC"
    asyncio.run(provider.close())


def test_provider_sets_optional_auth_headers_and_cookies() -> None:
    """Attach optional MangaLib auth headers and seed auth cookies.

    Args:
        None.

    Returns:
        None.
    """

    provider = MangaLibProvider(
        settings=MangaLibSettings(
            auth_token="Bearer test-token",
            session_cookie="session-value",
            xsrf_token="xsrf-value",
        )
    )

    headers = provider.export_client.headers

    assert headers["Authorization"] == "Bearer test-token"
    assert headers["X-XSRF-TOKEN"] == "xsrf-value"
    assert provider.export_client.cookies.get("mangalib_session", domain=".mangalib.org") == "session-value"
    assert provider.export_client.cookies.get("XSRF-TOKEN", domain=".mangalib.org") == "xsrf-value"
    asyncio.run(provider.close())


@pytest.mark.asyncio
async def test_provider_bootstraps_web_session_before_api_call() -> None:
    """Prime the client with a web request once before API traffic.

    Args:
        None.

    Returns:
        None.
    """

    requests: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(str(request.url))
        if str(request.url) == "https://mangalib.org/bootstrap":
            return httpx.Response(status_code=200, text="ok")
        if str(request.url) == "https://hapi.hentaicdn.org/api/manga?q=solo":
            return httpx.Response(
                status_code=200,
                content=json.dumps({"data": [{"slug": "solo", "rus_name": "Solo"}]}).encode(),
                headers={"Content-Type": "application/json"},
            )
        raise AssertionError(f"Unexpected request: {request.url}")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        provider = MangaLibProvider(
            settings=MangaLibSettings(
                base_url="https://hapi.hentaicdn.org/api",
                mirrors=["https://hapi.hentaicdn.org/api"],
                bootstrap_url="https://mangalib.org/bootstrap",
            ),
            client=client,
        )
        titles = await provider.search("solo")

    assert [title.id for title in titles] == ["solo"]
    assert requests == [
        "https://mangalib.org/bootstrap",
        "https://hapi.hentaicdn.org/api/manga?q=solo",
    ]


def test_provider_skips_default_bootstrap_for_custom_base_url() -> None:
    """Avoid the default web bootstrap for mocked or custom provider hosts.

    Args:
        None.

    Returns:
        None.
    """

    provider = MangaLibProvider(
        settings=MangaLibSettings(
            base_url="https://api.example.test",
            mirrors=[],
        )
    )

    assert provider.session.bootstrapper is None
    asyncio.run(provider.close())
