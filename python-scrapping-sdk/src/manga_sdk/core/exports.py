"""Export flows for normalized units."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from subprocess import PIPE
from zipfile import ZIP_DEFLATED, ZipFile

import httpx

from manga_sdk.core.errors import ImageDownloadFailed
from manga_sdk.core.storage import DebugStorage
from manga_sdk.core.types import Manifest, Unit


async def export_cbz(
    unit: Unit,
    output_path: Path,
    provider_name: str,
    title_name: str | None = None,
    client: httpx.AsyncClient | None = None,
    debug_storage: DebugStorage | None = None,
) -> Path:
    """Download a unit's pages and package them into a CBZ archive.

    Args:
        unit: Loaded unit containing page assets.
        output_path: Destination archive path.
        provider_name: Provider name for manifest metadata.
        title_name: Optional title name for the manifest.
        client: Optional shared HTTP client.
        debug_storage: Optional debug storage for manifest snapshots.

    Returns:
        The written CBZ path.
    """

    if not unit.pages:
        raise ImageDownloadFailed(f"Unit {unit.id} does not contain pages.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    own_client = client is None
    http_client = client or httpx.AsyncClient()
    try:
        downloads = await asyncio.gather(
            *[_download_page(http_client, page.image.url, page.image.headers) for page in unit.pages]
        )
    finally:
        if own_client:
            await http_client.aclose()

    manifest = Manifest(
        provider=provider_name,
        title_id=unit.title_id,
        unit_id=unit.id,
        title_name=title_name,
        unit_name=unit.name,
        pages=unit.pages,
    )
    if debug_storage is not None:
        await debug_storage.write_manifest(
            f"exports/{provider_name}/{unit.id}/manifest.json",
            manifest,
        )
    _write_cbz_sync(output_path, unit, manifest, downloads)
    return output_path


async def _download_page(
    client: httpx.AsyncClient,
    url: str,
    headers: dict[str, str],
) -> bytes:
    """Download a single page image.

    Args:
        client: HTTP client used for the request.
        url: Absolute page image URL.
        headers: Optional request headers.

    Returns:
        Raw image bytes.
    """

    try:
        response = await client.get(url, headers=headers)
        response.raise_for_status()
        return response.content
    except httpx.HTTPError as exc:
        try:
            return await _download_page_with_curl(url, headers)
        except ImageDownloadFailed as curl_exc:
            raise ImageDownloadFailed(f"Unable to download {url}: {exc}; curl fallback failed: {curl_exc}") from exc


async def _download_page_with_curl(url: str, headers: dict[str, str]) -> bytes:
    """Download one page with curl when Python HTTP transports fail.

    Args:
        url: Absolute page image URL.
        headers: Optional request headers.

    Returns:
        Raw image bytes downloaded by curl.
    """

    command = ["curl", "-sSL", "--fail"]
    for key, value in headers.items():
        command.extend(["-H", f"{key}: {value}"])
    command.append(url)
    process = await asyncio.create_subprocess_exec(
        *command,
        stdout=PIPE,
        stderr=PIPE,
    )
    stdout, stderr = await process.communicate()
    if process.returncode != 0:
        message = stderr.decode().strip() or f"curl exited with code {process.returncode}"
        raise ImageDownloadFailed(message)
    return stdout


def _write_cbz_sync(output_path: Path, unit: Unit, manifest: Manifest, downloads: list[bytes]) -> None:
    """Write the final CBZ archive to disk.

    Args:
        output_path: Destination archive path.
        unit: Loaded unit.
        manifest: Export manifest metadata.
        downloads: Downloaded image bytes in page order.

    Returns:
        None.
    """

    with ZipFile(output_path, mode="w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest.model_dump(mode="json"), ensure_ascii=False))
        for page, content in zip(unit.pages, downloads, strict=True):
            archive.writestr(page.image.filename, content)
