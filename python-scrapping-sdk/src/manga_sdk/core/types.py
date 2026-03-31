"""Normalized domain models shared across providers."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Asset(BaseModel):
    """Represents a downloadable binary asset.

    Example:
        asset = Asset(url="https://cdn.example/page-1.jpg", filename="001.jpg")
    """

    url: str = Field(description="Absolute URL for the asset.")
    filename: str = Field(description="Filename to use in local exports.")
    media_type: str | None = Field(default=None, description="Optional media type hint.")
    headers: dict[str, str] = Field(default_factory=dict, description="Optional request headers.")
    checksum: str | None = Field(default=None, description="Optional integrity checksum.")


class Page(BaseModel):
    """Represents a single readable page inside a unit.

    Example:
        page = Page(index=1, image=Asset(url="https://cdn/page.jpg", filename="001.jpg"))
    """

    index: int = Field(description="One-based page index.")
    image: Asset = Field(description="Image asset for the page.")
    width: int | None = Field(default=None, description="Optional page width.")
    height: int | None = Field(default=None, description="Optional page height.")


class Unit(BaseModel):
    """Represents a normalized chapter or unit of content.

    Example:
        unit = Unit(id="chapter-1", title_id="title-1", number="1")
    """

    id: str = Field(description="Provider-specific unit identifier.")
    title_id: str = Field(description="Parent title identifier.")
    number: str = Field(description="Human-readable unit number.")
    volume: str | None = Field(default=None, description="Optional volume label.")
    name: str | None = Field(default=None, description="Optional unit title.")
    number_sort: float | None = Field(default=None, description="Optional sortable unit number.")
    published_at: str | None = Field(default=None, description="Optional publication timestamp.")
    pages: list[Page] = Field(default_factory=list, description="Unit pages, when loaded.")


class Title(BaseModel):
    """Represents a normalized manga title.

    Example:
        title = Title(id="solo-leveling", name="Solo Leveling")
    """

    id: str = Field(description="Provider-specific title identifier.")
    slug: str | None = Field(default=None, description="Provider slug when available.")
    name: str = Field(description="Primary title name.")
    alt_names: list[str] = Field(default_factory=list, description="Alternative titles.")
    summary: str | None = Field(default=None, description="Optional title description.")
    cover: Asset | None = Field(default=None, description="Optional cover asset.")
    tags: list[str] = Field(default_factory=list, description="Optional normalized tags.")
    status: str | None = Field(default=None, description="Optional publication status.")
    url: str | None = Field(default=None, description="Optional provider URL.")


class Manifest(BaseModel):
    """Represents an exported unit manifest.

    Example:
        manifest = Manifest(provider="mangalib", title_id="solo", unit_id="ch-1", pages=[])
    """

    provider: str = Field(description="Provider name.")
    title_id: str = Field(description="Parent title identifier.")
    unit_id: str = Field(description="Unit identifier.")
    title_name: str | None = Field(default=None, description="Optional title name.")
    unit_name: str | None = Field(default=None, description="Optional unit name.")
    pages: list[Page] = Field(default_factory=list, description="Pages included in the export.")
    exported_at: str | None = Field(default=None, description="Optional UTC export timestamp.")
