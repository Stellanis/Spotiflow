from typing import Any, Literal

from pydantic import BaseModel, Field


class InsightDigestCard(BaseModel):
    id: str
    type: Literal["session", "album", "artist", "gap", "memory"]
    title: str
    metric: str
    action: dict[str, Any] = Field(default_factory=dict)


class InsightDigestResponse(BaseModel):
    range: str
    headline: str
    cards: list[InsightDigestCard] = Field(default_factory=list)
    trends: dict[str, Any] = Field(default_factory=dict)
