from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from services.recommendations import recommendations_service
from database import get_setting, dismiss_track
import os
from schemas.recommendations import DiscoverFeedResponse, RecommendationActionRequest, RecommendationResponse

router = APIRouter(tags=["recommendations"])


class DismissRequest(BaseModel):
    artist: str
    title: str


class FeedbackRequest(BaseModel):
    artist: str
    title: str
    feedback_type: str


@router.get("/recommendations", response_model=RecommendationResponse)
def get_recommendations(limit: int = 20):
    """For You – personalized recommendations with reason + genre tags."""
    candidates = recommendations_service.get_recommendations(limit)
    return {"items": candidates, "total": len(candidates)}


@router.get("/discover/feed", response_model=DiscoverFeedResponse)
def get_discover_feed(limit: int = 24, include: str = "for_you,radar,moods,history,releases,gaps", refresh: bool = False):
    sections = [item.strip() for item in include.split(",") if item.strip()]
    return recommendations_service.get_discover_feed(limit=limit, include=sections, refresh=refresh)


@router.get("/recommendations/radar")
def get_artist_radar(limit: int = 12):
    """Artist Radar – similar artists not yet in user's top list, with top tracks."""
    artists = recommendations_service.get_artist_radar(limit)
    return {"items": artists, "total": len(artists)}


@router.get("/recommendations/moods")
def get_mood_stations():
    """Mood Stations – user's top genre tags each mapped to a curated track list."""
    stations = recommendations_service.get_mood_stations()
    return {"stations": stations, "total": len(stations)}


@router.get("/recommendations/history")
def get_history_this_week(years_back: int = 5):
    """This Week in History – what the user listened to this week in past years."""
    history = recommendations_service.get_history_this_week(years_back)
    return {"years": history, "total": len(history)}


@router.post("/recommendations/dismiss")
def dismiss_recommendation(req: DismissRequest):
    """Mark a recommendation as dismissed so it won't reappear."""
    user = get_setting("LASTFM_USER") or os.getenv("LASTFM_USER")
    if not user:
        raise HTTPException(status_code=400, detail="No LASTFM_USER configured")
    dismiss_track(user, req.artist, req.title)
    return {"status": "dismissed", "artist": req.artist, "title": req.title}


@router.post("/recommendations/feedback")
def add_recommendation_feedback(req: FeedbackRequest):
    user = get_setting("LASTFM_USER") or os.getenv("LASTFM_USER")
    if not user:
        raise HTTPException(status_code=400, detail="No LASTFM_USER configured")
    if req.feedback_type == "dismissed":
        dismiss_track(user, req.artist, req.title)
    recommendations_service.add_feedback(req.artist, req.title, req.feedback_type)
    return {"status": "recorded", "feedback_type": req.feedback_type}


@router.post("/recommendations/actions")
def record_recommendation_action(req: RecommendationActionRequest):
    user = get_setting("LASTFM_USER") or os.getenv("LASTFM_USER")
    if not user:
        raise HTTPException(status_code=400, detail="No LASTFM_USER configured")
    if req.action in {"dismissed", "already_know", "not_my_taste"}:
        dismiss_track(user, req.artist, req.title)
    recommendations_service.record_action(req.artist, req.title, req.action)
    return {"status": "recorded", "action": req.action, "artist": req.artist, "title": req.title}
