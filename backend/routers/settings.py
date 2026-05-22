from fastapi import APIRouter
from pydantic import BaseModel
import os
from core import scheduler, logger
from database import get_all_settings, set_setting, get_setting
from tasks import check_new_scrobbles
from schemas.settings import SettingsResponse

router = APIRouter(tags=["settings"])

class SettingsRequest(BaseModel):
    lastfm_api_key: str = None
    lastfm_api_secret: str = None
    lastfm_user: str = None
    scrobble_update_interval: int = None
    scrobble_limit_count: int = None
    auto_download: bool = None
    tutorial_seen: bool = None
    hidden_features: str = None
    tm_api_key: str = None
    bit_app_id: str = None
    concerts_city: str = None
    concerts_country: str = None
    session_gap_minutes: int = None
    recommendation_aggressiveness: str = None
    enrichment_enabled: bool = None
    releases_enabled: bool = None

@router.get("/settings", response_model=SettingsResponse)
def get_settings():
    settings = get_all_settings()
    
    env_user = os.getenv("LASTFM_USER")

    # Merge with env vars if not in DB or empty
    if (not settings.get("LASTFM_USER")) and env_user:
        settings["LASTFM_USER"] = env_user
        
    if (not settings.get("LASTFM_API_KEY")) and os.getenv("LASTFM_API_KEY"):
        settings["LASTFM_API_KEY"] = os.getenv("LASTFM_API_KEY")
    if (not settings.get("LASTFM_API_SECRET")) and os.getenv("LASTFM_API_SECRET"):
        settings["LASTFM_API_SECRET"] = os.getenv("LASTFM_API_SECRET")
    
    # Mask secrets
    if "LASTFM_API_KEY" in settings and settings["LASTFM_API_KEY"]:
        key = settings["LASTFM_API_KEY"]
        if len(key) > 4:
            settings["LASTFM_API_KEY"] = key[:4] + "*" * (len(key) - 4)
            
    if "LASTFM_API_SECRET" in settings and settings["LASTFM_API_SECRET"]:
        secret = settings["LASTFM_API_SECRET"]
        if len(secret) > 4:
            settings["LASTFM_API_SECRET"] = secret[:4] + "*" * (len(secret) - 4)

    if "tm_api_key" in settings and settings["tm_api_key"]:
        key = settings["tm_api_key"]
        if len(key) > 4:
            settings["tm_api_key"] = key[:4] + "*" * (len(key) - 4)

    return settings

@router.post("/settings")
def update_settings(settings: SettingsRequest):
    if settings.lastfm_api_key is not None:
        set_setting("LASTFM_API_KEY", settings.lastfm_api_key)
    if settings.lastfm_api_secret is not None:
        set_setting("LASTFM_API_SECRET", settings.lastfm_api_secret)
    if settings.lastfm_user is not None:
        set_setting("LASTFM_USER", settings.lastfm_user)
    
    if settings.scrobble_limit_count is not None:
        set_setting("SCROBBLE_LIMIT_COUNT", str(settings.scrobble_limit_count))

    if settings.auto_download is not None:
        set_setting("AUTO_DOWNLOAD", str(settings.auto_download).lower())

    if settings.tutorial_seen is not None:
        set_setting("TUTORIAL_SEEN", str(settings.tutorial_seen).lower())

    if settings.hidden_features is not None:
        set_setting("HIDDEN_FEATURES", settings.hidden_features)

    if settings.tm_api_key is not None:
        set_setting("tm_api_key", settings.tm_api_key)
    
    if settings.bit_app_id is not None:
        set_setting("bit_app_id", settings.bit_app_id)
        
    if settings.concerts_city is not None:
        set_setting("concerts_city", settings.concerts_city)

    if settings.concerts_country is not None:
        set_setting("concerts_country", settings.concerts_country)

    if settings.session_gap_minutes is not None:
        set_setting("SESSION_GAP_MINUTES", str(settings.session_gap_minutes))

    if settings.recommendation_aggressiveness is not None:
        set_setting("RECOMMENDATION_AGGRESSIVENESS", settings.recommendation_aggressiveness)

    if settings.enrichment_enabled is not None:
        set_setting("ENRICHMENT_ENABLED", str(settings.enrichment_enabled).lower())

    if settings.releases_enabled is not None:
        set_setting("RELEASES_ENABLED", str(settings.releases_enabled).lower())

    if settings.scrobble_update_interval is not None:
        old_interval = int(get_setting("SCROBBLE_UPDATE_INTERVAL") or 30)
        set_setting("SCROBBLE_UPDATE_INTERVAL", str(settings.scrobble_update_interval))
        
        if old_interval != settings.scrobble_update_interval:
            logger.info(f"Rescheduling scrobble check to every {settings.scrobble_update_interval} minutes.")
            try:
                scheduler.reschedule_job('scrobble_check', trigger='interval', minutes=settings.scrobble_update_interval)
            except Exception as e:
                logger.error(f"Failed to reschedule job: {e}")
                # If job doesn't exist (e.g. startup failed), try adding it
                scheduler.add_job(check_new_scrobbles, 'interval', minutes=settings.scrobble_update_interval, id='scrobble_check')

    return {"status": "updated"}
