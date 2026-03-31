"""Unit tests for CLI environment bootstrap helpers."""

from __future__ import annotations

import os
from pathlib import Path

from manga_sdk import cli


def test_load_env_file_preserves_quoted_mangalib_tokens(tmp_path: Path, monkeypatch) -> None:
    """Load quoted auth settings from an env file without breaking values.

    Args:
        tmp_path: Temporary test directory.
        monkeypatch: Pytest environment helper.

    Returns:
        None.
    """

    env_file = tmp_path / ".env.coockie-mangalib"
    env_file.write_text(
        '\n'.join(
            [
                'MANGALIB_AUTH_TOKEN="Bearer test token"',
                'MANGALIB_SESSION_COOKIE="session-value"',
                'MANGALIB_XSRF_TOKEN="xsrf-value"',
            ]
        ),
        encoding="utf-8",
    )

    monkeypatch.delenv("MANGALIB_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("MANGALIB_SESSION_COOKIE", raising=False)
    monkeypatch.delenv("MANGALIB_XSRF_TOKEN", raising=False)

    cli._load_env_file(env_file)

    assert os.environ["MANGALIB_AUTH_TOKEN"] == "Bearer test token"
    assert os.environ["MANGALIB_SESSION_COOKIE"] == "session-value"
    assert os.environ["MANGALIB_XSRF_TOKEN"] == "xsrf-value"


def test_build_mangalib_settings_uses_discovered_cookie_env_file(tmp_path: Path, monkeypatch) -> None:
    """Build MangaLib settings from an auto-discovered local env file.

    Args:
        tmp_path: Temporary test directory.
        monkeypatch: Pytest environment helper.

    Returns:
        None.
    """

    env_file = tmp_path / ".env.coockie-mangalib"
    env_file.write_text(
        '\n'.join(
            [
                'MANGALIB_AUTH_TOKEN="Bearer discovered token"',
                'MANGALIB_SESSION_COOKIE="discovered-session"',
                'MANGALIB_XSRF_TOKEN="discovered-xsrf"',
            ]
        ),
        encoding="utf-8",
    )

    monkeypatch.delenv("MANGALIB_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("MANGALIB_SESSION_COOKIE", raising=False)
    monkeypatch.delenv("MANGALIB_XSRF_TOKEN", raising=False)
    monkeypatch.setattr(cli, "_ENV_FILES_LOADED", False)
    monkeypatch.chdir(tmp_path)

    settings = cli._build_mangalib_settings()

    assert settings.auth_token == "Bearer discovered token"
    assert settings.session_cookie == "discovered-session"
    assert settings.xsrf_token == "discovered-xsrf"
