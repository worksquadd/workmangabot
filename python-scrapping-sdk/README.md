# Python Scrapping SDK

Production-oriented async Python SDK for manga providers with explicit provider selection and `auto` fallback, currently supporting MangaLib and MangaDex.

## Goal

- Provide a stable SDK surface for `search`, title lookup, chapter listing, chapter content loading, and CBZ export.
- Keep provider-specific scraping isolated from normalized SDK models.
- Ship local cache, export, health hooks, and test coverage from the first MVP.

## Local Startup

1. Install `uv`.
2. Run `uv sync --extra dev`.
3. Run tests with `uv run pytest`.
4. Run lint with `uv run ruff check .`.
5. Run the search smoke CLI with `uv run manga-sdk-smoke`.

If `uv sync --extra dev` has not been executed yet, the local environment does not have the SDK dependencies installed.

## Module Overview

- `src/manga_sdk/sdk.py` - public async SDK entrypoint.
- `src/manga_sdk/cli.py` - small CLI for running a provider-backed search query.
- `src/manga_sdk/core/` - shared models, interfaces, cache, export, and observability primitives.
- `src/manga_sdk/providers/mangalib/` - MangaLib-specific adapter, settings, and parsing logic.
- `src/manga_sdk/providers/mangadex/` - MangaDex-specific adapter, at-home page loading, and parsing logic.
- `tests/unit/` - isolated contract and exporter tests.
- `tests/integration/` - SDK and provider cooperation tests.
- `tests/e2e/` - end-to-end happy-path verification through the real CLI and live provider endpoints.

## Public API

```python
from manga_sdk import AsyncMangaSDK


async def main() -> None:
    """Run the SDK happy path.

    Args:
        None.

    Returns:
        None.
    """

    async with AsyncMangaSDK() as sdk:
        results = await sdk.search("berserk", provider="auto")
        title = await sdk.get_title(results[0].id, provider="auto")
        units = await sdk.list_units(title.id, provider="auto")
        chapter = await sdk.get_unit_content(units[0].id, provider="auto")
        await sdk.export_cbz(chapter, "chapter.cbz")
```

## Provider Selection

- `AsyncMangaSDK` defaults to `provider="auto"` with provider order `mangalib -> mangadex`.
- `search(..., provider="auto")` tries providers in that order and pins the first successful provider for later `auto` calls in the same SDK instance.
- The CLI smoke flow defaults to `mangadex`, so the real live path no longer depends on MangaLib access from this environment.
- Force a provider with the `provider=` argument in SDK calls or `MANGA_SDK_PROVIDER=mangalib|mangadex` for the CLI.
- `run_health_check(provider="auto")` tries providers in order and falls back only for provider-level availability failures such as `403`/anti-bot or upstream unavailability.

## MangaLib Auth

- MangaLib now defaults to the current `https://hapi.hentaicdn.org/api` mirror and falls back to `https://api.cdnlibs.org/api`.
- Before API traffic, the provider performs a lightweight web bootstrap against `MANGALIB_BOOTSTRAP_URL` to pick up MangaLib session cookies when possible.
- For authenticated live chapter access, the CLI and SDK can accept `MANGALIB_AUTH_TOKEN`, `MANGALIB_SESSION_COOKIE`, and `MANGALIB_XSRF_TOKEN`.
- The CLI auto-loads `.env.coockie-mangalib` and `.env.cookie-mangalib` when those files are present in the repository tree, so MangaLib auth does not require a manual shell `source`.
- Public search and title lookup work from this environment, but live chapter listing/download may still require a real authenticated MangaLib session.

## Current MVP Scope

- Shared normalized models: `Title`, `Unit`, `Page`, `Manifest`, `Asset`.
- Typed errors for provider availability, anti-bot, throttling, session expiry, region blocks, and missing titles or units.
- SQLite-backed normalized cache abstraction.
- Debug artifact and manifest storage.
- CBZ export that downloads page assets through the provider HTTP client.
- MangaLib provider with retry/backoff, current production API base discovery, slug-based chapter loading, and payload normalizers.
- MangaDex provider with search/title/chapter loading plus at-home image resolution.
- Unit, integration, and live e2e coverage layout.

## Verification Notes

- Verified locally with `uv run pytest -q` so the suite runs without skip-based e2e handling.
- Verified locally with `uv run ruff check src tests`.
- Verified live with `uv run pytest tests/e2e/test_mangadex_live.py -q` -> `1 passed`.
- Verified live with `uv run python -m manga_sdk.cli` -> provider `mangadex`, `search_hits=3`, `title_id=4141c5dc-c525-4df5-afd7-cc7d192a832f`, `unit_count=17`, `page_count=21`.
- Verified live on 2026-03-31 with `MANGA_SDK_PROVIDER=mangalib uv run python -m manga_sdk.cli` and repository-local `.env.coockie-mangalib` auto-loading -> provider `mangalib`, `search_hits=5`, `title_id=dandadan`, `unit_count=248`, `page_count=64`.
- Verified live on 2026-03-31 with `uv run pytest tests/e2e/test_mangalib_live.py -q` -> `1 passed`.
- `tests/e2e/test_mangadex_live.py` now covers the real reachable provider path.
- The MangaLib provider now sends the live browser-style request headers required by the current production mirrors: `Origin`, `Referer`, `Site-Id`, and `Client-Time-Zone`.
- The current MangaLib smoke title slug is `dandadan`; older `solo-leveling` and `i-alone-level-up` live smoke targets are no longer reliable.
- `tests/e2e/test_mangalib_live.py` now pins `provider=mangalib` instead of silently accepting fallback to `mangadex`.
- On 2026-03-30, MangaLib live search/title/list/read smoke was reverified through `api.cdnlibs.org` with `dandadan`.
- MangaLib image hosts in this environment may fail Python DNS resolution intermittently, so exports now include a curl fallback for page downloads.
- In a fresh environment, install dependencies first with `uv sync --extra dev` before running any tests or imports.
