import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database
import database.core as database_core
from database import (
    add_scrobble,
    create_job,
    get_connection,
    init_db,
    set_setting,
)
from main import app


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test_product_depth.db"
    monkeypatch.setattr(database, "DB_NAME", str(db_path))
    monkeypatch.setattr(database_core, "DB_NAME", str(db_path))
    monkeypatch.delenv("SPOTIFLOW_AUTH_TOKEN", raising=False)
    init_db()
    set_setting("LASTFM_USER", "tester")
    set_setting("LASTFM_API_KEY", "abcd1234")
    set_setting("AUTO_DOWNLOAD", "true")
    return db_path


@pytest.fixture
def client():
    return TestClient(app)


def test_migrations_create_tracking_and_new_columns():
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT version FROM schema_migrations")
        versions = {row[0] for row in cursor.fetchall()}
        assert "2026-05-22-001-platform-columns" in versions
        assert "2026-05-22-002-insight-snapshots" in versions

        cursor.execute("PRAGMA table_info(downloads)")
        download_columns = {row[1] for row in cursor.fetchall()}
        assert {"normalized_artist", "normalized_title", "normalized_album"}.issubset(download_columns)

        cursor.execute("PRAGMA table_info(jobs)")
        job_columns = {row[1] for row in cursor.fetchall()}
        assert {"parent_job_id", "priority"}.issubset(job_columns)


def test_dashboard_today_returns_next_actions(client, monkeypatch):
    from services.dashboard_today_service import dashboard_today_service
    from services.dashboard_today_service import recommendations_service

    monkeypatch.setattr(dashboard_today_service, "_upcoming_concerts", lambda: [])
    monkeypatch.setattr(recommendations_service, "get_recommendations", lambda limit=6: [])
    response = client.get("/dashboard/today")
    assert response.status_code == 200
    payload = response.json()
    assert payload["user"] == "tester"
    assert payload["setup"]["ready"] is True
    assert any(action["id"] == "sync-recent" for action in payload["next_actions"])
    assert set(payload["sections"]).issuperset({"recommendations", "gaps", "releases", "concerts", "sessions"})


def test_discover_feed_and_recommendation_actions(client, monkeypatch):
    from services.recommendations import recommendations_service

    monkeypatch.setattr(
        recommendations_service,
        "get_recommendations",
        lambda limit=24: [{"artist": "A", "title": "T", "source_type": "test", "score": 80}],
    )
    monkeypatch.setattr(recommendations_service, "get_artist_radar", lambda limit=12: [])
    monkeypatch.setattr(recommendations_service, "get_mood_stations", lambda: [])
    monkeypatch.setattr(recommendations_service, "get_history_this_week", lambda: [])

    response = client.get("/discover/feed?include=for_you,radar")
    assert response.status_code == 200
    payload = response.json()
    assert payload["sections"][0]["id"] == "for_you"
    assert payload["sections"][0]["items"][0]["title"] == "T"

    action_response = client.post(
        "/recommendations/actions",
        json={"artist": "A", "title": "T", "action": "liked", "source_type": "test", "context": {}},
    )
    assert action_response.status_code == 200
    assert action_response.json()["action"] == "liked"


def test_insights_digest_and_gap_severity(client):
    add_scrobble("tester", "Artist", "Track", "Album", "", 1_700_000_000)
    add_scrobble("tester", "Artist", "Track", "Album", "", 1_700_000_120)

    response = client.get("/insights/digest")
    assert response.status_code == 200
    payload = response.json()
    assert payload["range"] == "30d"
    assert "headline" in payload
    assert "cards" in payload


def test_playback_state_empty_session(client):
    response = client.get("/playback/state")
    assert response.status_code == 200
    assert response.json()["session"] is None


def test_failed_job_retry_endpoint(client):
    job_id = create_job(
        "download",
        "library",
        status="failed",
        query="Retry Artist - Retry Track",
        artist="Retry Artist",
        title="Retry Track",
        album="Retry Album",
        payload={"image_url": "https://example.com/cover.jpg"},
    )
    response = client.post(f"/jobs/{job_id}/retry")
    assert response.status_code == 200
    assert response.json()["status"] in {"queued", "skipped"}


def test_release_watchlist_routes(client):
    add_response = client.post("/releases/watchlist", json={"artist": "Watch Artist"})
    assert add_response.status_code == 200

    list_response = client.get("/releases/watchlist")
    assert list_response.status_code == 200
    assert any(item["artist"] == "Watch Artist" for item in list_response.json()["items"])

    delete_response = client.delete("/releases/watchlist/Watch%20Artist")
    assert delete_response.status_code == 200


def test_optional_auth_protects_mutating_routes(client, monkeypatch):
    monkeypatch.setenv("SPOTIFLOW_AUTH_TOKEN", "secret")
    blocked = client.post("/settings", json={"lastfm_user": "other"})
    assert blocked.status_code == 401

    allowed = client.post("/settings", json={"lastfm_user": "other"}, headers={"Authorization": "Bearer secret"})
    assert allowed.status_code == 200
