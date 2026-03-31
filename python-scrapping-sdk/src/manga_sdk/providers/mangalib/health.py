"""Health-check helpers for MangaLib."""

from __future__ import annotations

from pydantic import BaseModel, Field


class MangaLibSmokeTargets(BaseModel):
    """Known stable targets for live smoke verification.

    Example:
        targets = MangaLibSmokeTargets(query="solo leveling", title_id="solo-leveling", unit_number="1")
    """

    query: str = Field(default="Dandadan", description="Live search query used for smoke checks.")
    title_id: str | None = Field(default="dandadan", description="Known stable title slug.")
    unit_number: str | None = Field(default="1", description="Known stable chapter number.")
    unit_volume: str | None = Field(default="1", description="Optional stable chapter volume.")
    unit_branch_id: str | None = Field(default=None, description="Optional stable chapter branch identifier.")
