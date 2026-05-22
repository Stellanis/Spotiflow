from typing import Any, Literal

from pydantic import BaseModel, Field


class ActionTarget(BaseModel):
    kind: Literal["route", "api"]
    target: str
    method: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class NextAction(BaseModel):
    id: str
    type: Literal["sync", "download", "listen", "discover", "fix", "concert", "release"]
    priority: int
    title: str
    description: str
    action: ActionTarget


class StatusItem(BaseModel):
    id: str
    status: str
    label: str
    action: str | None = None
