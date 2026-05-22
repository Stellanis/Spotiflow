from typing import Any

from pydantic import BaseModel, Field


class Job(BaseModel):
    id: int | None = None
    job_type: str | None = None
    area: str | None = None
    status: str | None = None
    query: str | None = None
    artist: str | None = None
    title: str | None = None
    album: str | None = None
    payload: dict[str, Any] | list[Any] | str | None = None
    error_message: str | None = None
    retry_count: int | None = 0
    parent_job_id: int | None = None
    priority: int | None = 0
    source_url: str | None = None
    match_confidence: float | None = None
    alternate_candidate_count: int | None = 0
    created_at: str | None = None
    updated_at: str | None = None
    started_at: str | None = None
    finished_at: str | None = None


class JobEvent(BaseModel):
    id: int | None = None
    job_id: int | None = None
    event_type: str | None = None
    message: str | None = None
    payload: dict[str, Any] | list[Any] | str | None = None
    created_at: str | None = None


class JobSummary(BaseModel):
    queued: int = 0
    running: int = 0
    failed: int = 0
    succeeded: int = 0


class JobsResponse(BaseModel):
    summary: JobSummary = Field(default_factory=JobSummary)
    jobs: list[Job] = Field(default_factory=list)
    active_downloads: list[dict[str, Any]] = Field(default_factory=list)
    next_scrobble_check: Any = None
