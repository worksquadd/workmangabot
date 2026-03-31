"""SDK configuration primitives."""

from pathlib import Path

from pydantic import BaseModel, Field


class SDKSettings(BaseModel):
    """Configuration for the top-level SDK instance.

    Example:
        settings = SDKSettings(cache_path=Path(".cache/manga-sdk.sqlite"))
    """

    cache_path: Path | None = Field(default=None, description="Path to the local sqlite cache file.")
    debug_dir: Path | None = Field(
        default=None,
        description="Optional directory for raw provider payloads and manifests.",
    )
    user_agent: str = Field(
        default="python-scrapping-sdk/0.1.0",
        description="Default user agent sent to providers.",
    )
    timeout_seconds: float = Field(default=20.0, description="Default provider timeout in seconds.")
