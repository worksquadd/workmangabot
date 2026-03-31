"""Live end-to-end verification for automatic provider fallback through the real CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.e2e
def test_auto_provider_live_happy_path() -> None:
    """Run the real CLI through auto provider selection without skips.

    Args:
        None.

    Returns:
        None.
    """

    env = {
        **os.environ,
        "MANGA_SDK_PROVIDER": "mangalib",
        "MANGALIB_SMOKE_QUERY": os.getenv("MANGALIB_SMOKE_QUERY", "Dandadan"),
        "MANGALIB_SMOKE_TITLE_ID": os.getenv("MANGALIB_SMOKE_TITLE_ID", "dandadan"),
        "MANGALIB_SMOKE_UNIT_NUMBER": os.getenv("MANGALIB_SMOKE_UNIT_NUMBER", "1"),
        "MANGALIB_SMOKE_UNIT_VOLUME": os.getenv("MANGALIB_SMOKE_UNIT_VOLUME", "1"),
        "MANGALIB_SMOKE_UNIT_BRANCH_ID": os.getenv("MANGALIB_SMOKE_UNIT_BRANCH_ID", ""),
        "MANGADEX_SMOKE_QUERY": os.getenv("MANGADEX_SMOKE_QUERY", "Blue Lock"),
        "MANGADEX_SMOKE_TITLE_ID": os.getenv(
            "MANGADEX_SMOKE_TITLE_ID",
            "4141c5dc-c525-4df5-afd7-cc7d192a832f",
        ),
        "MANGADEX_SMOKE_UNIT_NUMBER": os.getenv("MANGADEX_SMOKE_UNIT_NUMBER", "300"),
        "PYTHONPATH": "src",
    }
    if os.getenv("MANGALIB_BASE_URL"):
        env["MANGALIB_BASE_URL"] = os.environ["MANGALIB_BASE_URL"]
    result = subprocess.run(
        [sys.executable, "-m", "manga_sdk.cli"],
        cwd=Path(__file__).resolve().parents[2],
        env=env,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        combined = "\n".join(part for part in [result.stdout.strip(), result.stderr.strip()] if part)
        raise AssertionError(f"Live auto-provider smoke command failed: {combined}")

    payload = json.loads(result.stdout)

    assert payload["provider"] == "mangalib"
    assert payload["search_hits"] > 0
    assert payload["unit_count"] > 0
    assert payload["page_count"] > 0
    assert payload["title_id"] == env["MANGALIB_SMOKE_TITLE_ID"]
