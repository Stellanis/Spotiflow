from fastapi import APIRouter
from pydantic import BaseModel
from fastapi import HTTPException

from services.release_service import release_service


router = APIRouter(tags=["releases"])


class ReleaseStateRequest(BaseModel):
    field: str
    value: bool


class ReleaseWatchRequest(BaseModel):
    artist: str


@router.get("/releases")
def get_releases(limit: int = 60):
    items = release_service.get_releases(limit=limit)
    return {"items": items, "total": len(items)}


@router.post("/releases/refresh")
def refresh_releases():
    return release_service.refresh()


@router.patch("/releases/{release_id}")
def update_release_state(release_id: int, req: ReleaseStateRequest):
    if req.field not in {"listened", "downloaded", "added_to_playlist", "ignored"}:
        raise HTTPException(status_code=400, detail="Unsupported release state field")
    return release_service.update_release_state(release_id, req.field, req.value)


@router.get("/releases/watchlist")
def get_release_watchlist():
    items = release_service.get_watchlist()
    return {"items": items, "total": len(items)}


@router.post("/releases/watchlist")
def add_release_watch_artist(req: ReleaseWatchRequest):
    return release_service.add_watch_artist(req.artist)


@router.delete("/releases/watchlist/{artist}")
def remove_release_watch_artist(artist: str):
    return release_service.remove_watch_artist(artist)


@router.post("/releases/{release_id}/queue-download")
def queue_release_download(release_id: int):
    result = release_service.queue_release_download(release_id)
    if result.get("status") == "not_found":
        raise HTTPException(status_code=404, detail="Release not found")
    return result
