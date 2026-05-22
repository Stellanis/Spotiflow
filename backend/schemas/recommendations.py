from typing import Any, Literal

from pydantic import BaseModel, Field


RecommendationActionType = Literal[
    "liked",
    "dismissed",
    "saved_for_later",
    "already_know",
    "not_my_taste",
    "queued",
    "played",
    "downloaded",
]


class RecommendationActionRequest(BaseModel):
    artist: str
    title: str
    album: str | None = None
    action: RecommendationActionType
    source_type: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)


class RecommendationResponse(BaseModel):
    items: list[dict[str, Any]] = Field(default_factory=list)
    total: int = 0


class DiscoverSection(BaseModel):
    id: str
    title: str
    items: list[Any] = Field(default_factory=list)
    stale: bool = False


class DiscoverFeedResponse(BaseModel):
    sections: list[DiscoverSection] = Field(default_factory=list)
    feedback_summary: dict[str, int] = Field(default_factory=dict)
