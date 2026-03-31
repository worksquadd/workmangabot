"""Live end-to-end verification for MangaDex through the real CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.e2e
def test_mangadex_live_happy_path() -> None:
    """Run the real CLI against live MangaDex endpoints without mocks.

    Args:
        None.

    Returns:
        None.
    """

    env = {
        **os.environ,
        "MANGA_SDK_PROVIDER": os.getenv("MANGA_SDK_PROVIDER", "mangadex"),
        "MANGADEX_SMOKE_QUERY": os.getenv("MANGADEX_SMOKE_QUERY", "Blue Lock"),
        "MANGADEX_SMOKE_TITLE_ID": os.getenv(
            "MANGADEX_SMOKE_TITLE_ID",
            "4141c5dc-c525-4df5-afd7-cc7d192a832f",
        ),
        "MANGADEX_SMOKE_UNIT_NUMBER": os.getenv("MANGADEX_SMOKE_UNIT_NUMBER", "300"),
        "PYTHONPATH": "src",
    }

    result = subprocess.run(
        [sys.executable, "-m", "manga_sdk.cli"],
        cwd=Path(__file__).resolve().parents[2],
        env=env,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        combined = "\n".join(part for part in [result.stdout.strip(), result.stderr.strip()] if part)
        pytest.fail(f"Live MangaDex smoke command failed: {combined}")

    payload = json.loads(result.stdout)

    assert payload["provider"] == "mangadex"
    assert payload["search_hits"] > 0
    assert payload["title_id"] == env["MANGADEX_SMOKE_TITLE_ID"]
    assert payload["unit_count"] > 0
    assert payload["page_count"] > 0
