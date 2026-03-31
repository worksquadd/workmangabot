"""Shared SDK core exports."""

from manga_sdk.core.cache import CacheBackend, SQLiteCache
from manga_sdk.core.errors import (
    BlockedByAntibot,
    ImageDownloadFailed,
    MangaSDKError,
    ProviderUnavailable,
    RateLimited,
    RegionBlocked,
    SessionExpired,
    TitleNotFound,
    UnitNotAvailable,
)
from manga_sdk.core.interfaces import Provider
from manga_sdk.core.storage import DebugStorage
from manga_sdk.core.types import Asset, Manifest, Page, Title, Unit

__all__ = [
    "Asset",
    "BlockedByAntibot",
    "CacheBackend",
    "DebugStorage",
    "ImageDownloadFailed",
    "Manifest",
    "MangaSDKError",
    "Page",
    "Provider",
    "ProviderUnavailable",
    "RateLimited",
    "RegionBlocked",
    "SQLiteCache",
    "SessionExpired",
    "Title",
    "TitleNotFound",
    "Unit",
    "UnitNotAvailable",
]
