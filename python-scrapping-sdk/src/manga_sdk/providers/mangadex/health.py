"""Health-check helpers for MangaDex."""

from __future__ import annotations

from pydantic import BaseModel, Field


class MangaDexSmokeTargets(BaseModel):
    """Known stable targets for live MangaDex smoke verification.

    Example:
        targets = MangaDexSmokeTargets(
            query="Blue Lock",
            title_id="4141c5dc-c525-4df5-afd7-cc7d192a832f",
            unit_number="316",
        )
    """

    query: str = Field(default="Blue Lock", description="Live search query used for smoke checks.")
    title_id: str | None = Field(
        default="4141c5dc-c525-4df5-afd7-cc7d192a832f",
        description="Known stable MangaDex title identifier.",
    )
    unit_number: str | None = Field(default="300", description="Known stable chapter number.")
    unit_volume: str | None = Field(default=None, description="Optional stable chapter volume.")
    unit_branch_id: str | None = Field(default=None, description="Unused for MangaDex chapter ids.")
