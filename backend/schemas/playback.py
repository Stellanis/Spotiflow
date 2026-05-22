from typing import Any

from pydantic import BaseModel, Field


class PlaybackStateResponse(BaseModel):
    session: dict[str, Any] | None = None
    current_track: dict[str, Any] | None = None
    stream_health: dict[str, Any] | None = None
    queue_summary: dict[str, Any] = Field(default_factory=dict)
    recent_events: list[dict[str, Any]] = Field(default_factory=list)
