from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from database import DB_NAME, get_job_summary, init_db, get_setting
from core import scheduler, logger, downloader_service
from tasks import check_new_scrobbles, refresh_daily_stats, verify_stream_sources, warm_recommendation_streamability
from routers import scrobbles, stats, downloads, settings, websockets, concerts, recommendations, dashboard, playback
from services.concerts import ConcertService
from services.websocket_manager import manager
from datetime import datetime
import os
import asyncio

async def broadcast_status():
    """Poller that broadcasts active downloads to all connected clients."""
    while True:
        try:
            active_downloads = downloader_service.get_active_downloads()
            if active_downloads or manager.active_connections:
                 await manager.broadcast({
                     "type": "job.summary",
                     "summary": get_job_summary(),
                     "active_downloads": active_downloads,
                 })
        except Exception as e:
            logger.error(f"Error in broadcast loop: {e}")
        
        await asyncio.sleep(0.5)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info(f"--- STARTUP: Database path is: {os.path.abspath(DB_NAME)} ---")
    init_db()
    
    # Run immediately on startup
    logger.info("Triggering initial scrobble check...")
    if not scheduler.get_job('initial_check'):
         scheduler.add_job(check_new_scrobbles, 'date', run_date=datetime.now(), id='initial_check')
    
    # Schedule periodic checks
    interval = int(get_setting("SCROBBLE_UPDATE_INTERVAL") or 30)
    logger.info(f"Scheduling scrobble check every {interval} minutes.")
    if not scheduler.get_job('scrobble_check'):
        scheduler.add_job(check_new_scrobbles, 'interval', minutes=interval, id='scrobble_check')
    
    # Schedule Daily Stats Refresh at 2:00 AM
    logger.info("Scheduling daily stats refresh at 2:00 AM.")
    if not scheduler.get_job('daily_stats_refresh'):
        scheduler.add_job(refresh_daily_stats, 'cron', hour=2, minute=0, id='daily_stats_refresh')

    if not scheduler.get_job('verify_stream_sources'):
        scheduler.add_job(verify_stream_sources, 'interval', hours=6, id='verify_stream_sources')

    if not scheduler.get_job('warm_recommendation_streamability'):
        scheduler.add_job(warm_recommendation_streamability, 'interval', hours=6, id='warm_recommendation_streamability')
    
    # 3. Schedule Daily Concert Sync
    # Runs unconditionally for global artist discovery
    concert_service = ConcertService()
    if not scheduler.get_job('concert_sync_daily'):
        scheduler.add_job(
            concert_service.sync_concerts, 
            'cron', 
            hour=3, 
            minute=0,
            id='concert_sync_daily'
        )
    
    scheduler.start()
    logger.info("Scheduler started.")

    # Start WebSocket broadcaster
    broadcast_task = asyncio.create_task(broadcast_status())

    yield
    # Shutdown
    broadcast_task.cancel()
    try:
        await broadcast_task
    except asyncio.CancelledError:
        pass
    scheduler.shutdown()

app = FastAPI(title="Spotify Downloader API", lifespan=lifespan)

# CORS setup
cors_origins = [
    origin.strip()
    for origin in os.getenv("SPOTIFLOW_CORS_ORIGINS", "http://localhost:3001,http://localhost:5173").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def optional_token_auth(request: Request, call_next):
    token = os.getenv("SPOTIFLOW_AUTH_TOKEN")
    if not token or request.method in {"GET", "HEAD", "OPTIONS"} or request.url.path == "/health":
        return await call_next(request)
    auth_header = request.headers.get("authorization", "")
    if auth_header != f"Bearer {token}":
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    return await call_next(request)

# Include routers
app.include_router(scrobbles.router)
app.include_router(stats.router)
app.include_router(downloads.router)
app.include_router(settings.router)
app.include_router(websockets.router)
app.include_router(concerts.router)
app.include_router(recommendations.router)
app.include_router(playback.router)
app.include_router(dashboard.router)
from routers import playlists
app.include_router(playlists.router)
from routers import insights, releases, gaps
app.include_router(insights.router)
app.include_router(releases.router)
app.include_router(gaps.router)

# Mount downloads directory to serve audio files
# Ensure directory exists first
os.makedirs("downloads", exist_ok=True)
# Mounted at "/audio" because Vite proxy strips the "/api" prefix
# Request: /api/audio/... -> Proxy: /audio/... -> Backend: /audio/...
app.mount("/audio", StaticFiles(directory="downloads"), name="audio")

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

@app.get("/")
async def root():
    return {"message": "Spotify Downloader API is running"}
