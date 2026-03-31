"""CLI helpers for live SDK smoke verification."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import sys

from manga_sdk.providers.mangadex import MangaDexSettings
from manga_sdk.providers.mangadex.health import MangaDexSmokeTargets
from manga_sdk.providers.mangalib import MangaLibSettings
from manga_sdk.providers.mangalib.health import MangaLibSmokeTargets
from manga_sdk.sdk import AsyncMangaSDK

_ENV_FILES_LOADED = False


async def _run() -> None:
    """Execute the configured smoke flow and print JSON output.

    Args:
        None.

    Returns:
        None.
    """

    _load_local_env_files()
    provider = _get_provider_name()
    sdk = AsyncMangaSDK(
        mangalib=_build_mangalib_settings(),
        mangadex=_build_mangadex_settings(),
        default_provider="auto",
    )
    try:
        health = await sdk.run_health_check(provider=provider)
    finally:
        await sdk.close()
    title = health["checks"].get("title", {})
    units = health["checks"].get("units", {})
    unit = health["checks"].get("unit", {})
    search = health["checks"].get("search", {})
    print(
        json.dumps(
            {
                "search_hits": search.get("count", 0),
                "provider": health["provider"],
                "title_id": title.get("id"),
                "unit_count": units.get("count", 0),
                "page_count": unit.get("pages", 0),
            },
            ensure_ascii=False,
        )
    )


def _get_query() -> str:
    """Resolve the smoke search query from argv or environment.

    Args:
        None.

    Returns:
        The configured smoke query.
    """

    _load_local_env_files()
    if len(sys.argv) > 1 and sys.argv[1].strip():
        return sys.argv[1].strip()
    return os.getenv("MANGA_SDK_SMOKE_QUERY") or os.getenv("MANGALIB_SMOKE_QUERY") or os.getenv("MANGADEX_SMOKE_QUERY") or "Blue Lock"


def _get_provider_name() -> str:
    """Resolve the smoke provider from argv or environment.

    Args:
        None.

    Returns:
        The selected provider name.
    """

    _load_local_env_files()
    if len(sys.argv) > 2 and sys.argv[2].strip():
        return sys.argv[2].strip()
    return os.getenv("MANGA_SDK_PROVIDER", "mangadex")


def _build_mangalib_settings() -> MangaLibSettings:
    """Build MangaLib smoke settings from the current environment.

    Args:
        None.

    Returns:
        Configured MangaLib settings.
    """

    _load_local_env_files()
    base_url = os.getenv("MANGALIB_BASE_URL")
    query = os.getenv("MANGALIB_SMOKE_QUERY") or _get_query()
    settings = MangaLibSettings()
    if base_url:
        settings.base_url = base_url
        settings.mirrors = [base_url]
    if os.getenv("MANGALIB_BOOTSTRAP_URL"):
        settings.bootstrap_url = os.environ["MANGALIB_BOOTSTRAP_URL"]
    if os.getenv("MANGALIB_AUTH_TOKEN"):
        settings.auth_token = os.environ["MANGALIB_AUTH_TOKEN"]
    if os.getenv("MANGALIB_SESSION_COOKIE"):
        settings.session_cookie = os.environ["MANGALIB_SESSION_COOKIE"]
    if os.getenv("MANGALIB_XSRF_TOKEN"):
        settings.xsrf_token = os.environ["MANGALIB_XSRF_TOKEN"]
    settings.smoke_targets = MangaLibSmokeTargets(
        query=query,
        title_id=os.getenv("MANGALIB_SMOKE_TITLE_ID", "dandadan"),
        unit_number=os.getenv("MANGALIB_SMOKE_UNIT_NUMBER", "1"),
        unit_volume=os.getenv("MANGALIB_SMOKE_UNIT_VOLUME", "1"),
        unit_branch_id=os.getenv("MANGALIB_SMOKE_UNIT_BRANCH_ID"),
    )
    return settings


def _build_mangadex_settings() -> MangaDexSettings:
    """Build MangaDex smoke settings from the current environment.

    Args:
        None.

    Returns:
        Configured MangaDex settings.
    """

    _load_local_env_files()
    settings = MangaDexSettings()
    settings.smoke_targets = MangaDexSmokeTargets(
        query=os.getenv("MANGADEX_SMOKE_QUERY") or _get_query(),
        title_id=os.getenv("MANGADEX_SMOKE_TITLE_ID", "4141c5dc-c525-4df5-afd7-cc7d192a832f"),
        unit_number=os.getenv("MANGADEX_SMOKE_UNIT_NUMBER", "300"),
        unit_volume=os.getenv("MANGADEX_SMOKE_UNIT_VOLUME"),
    )
    return settings


def main() -> None:
    """Run the smoke CLI.

    Args:
        None.

    Returns:
        None.
    """

    asyncio.run(_run())


def _load_local_env_files(
    search_roots: tuple[Path, ...] | None = None,
    filenames: tuple[str, ...] = (".env.coockie-mangalib", ".env.cookie-mangalib"),
) -> None:
    """Load local MangaLib auth env files into the process once.

    Args:
        search_roots: Optional explicit roots to search from.
        filenames: Candidate env filenames in priority order.

    Returns:
        None.
    """

    global _ENV_FILES_LOADED
    if _ENV_FILES_LOADED and search_roots is None:
        return
    roots = search_roots or _default_env_search_roots()
    for path in _iter_existing_env_files(roots=roots, filenames=filenames):
        _load_env_file(path)
    if search_roots is None:
        _ENV_FILES_LOADED = True


def _default_env_search_roots() -> tuple[Path, ...]:
    """Build the default set of directories to scan for env files.

    Args:
        None.

    Returns:
        Ordered unique directories to inspect.
    """

    roots: list[Path] = []
    seen: set[Path] = set()
    for start in (Path.cwd(), Path(__file__).resolve().parent):
        for candidate in (start, *start.parents):
            resolved = candidate.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            roots.append(resolved)
    return tuple(roots)


def _iter_existing_env_files(roots: tuple[Path, ...], filenames: tuple[str, ...]) -> tuple[Path, ...]:
    """Resolve candidate env files that exist under the supplied roots.

    Args:
        roots: Directories to inspect.
        filenames: Candidate file names.

    Returns:
        Existing files in stable search order.
    """

    discovered: list[Path] = []
    seen: set[Path] = set()
    for root in roots:
        for filename in filenames:
            candidate = root / filename
            if not candidate.is_file():
                continue
            resolved = candidate.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            discovered.append(resolved)
    return tuple(discovered)


def _load_env_file(path: Path) -> None:
    """Parse one simple dotenv-like file into the current environment.

    Args:
        path: File to parse.

    Returns:
        None.
    """

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, raw_value = line.split("=", 1)
        value = raw_value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        os.environ.setdefault(key.strip(), value)


if __name__ == "__main__":
    main()
