import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from fastapi.testclient import TestClient
import database
import database.core as database_core
from database import init_db, set_setting
from main import app

@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test_downloads.db"
    monkeypatch.setattr(database, "DB_NAME", str(db_path))
    monkeypatch.setattr(database_core, "DB_NAME", str(db_path))
    init_db()
    set_setting("LASTFM_USER", "tester")
    return db_path

@pytest.fixture
def client():
    return TestClient(app)

def test_read_main(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Spotify Downloader API is running"}

def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}

def test_get_settings(client):
    response = client.get("/settings")
    assert response.status_code == 200
    # Check if keys are masked if they exist
    data = response.json()
    if "LASTFM_API_KEY" in data and data["LASTFM_API_KEY"]:
        assert "*" in data["LASTFM_API_KEY"]

def test_get_downloads_pagination(client):
    # This assumes the DB might be empty or not, but we check the structure
    response = client.get("/downloads?page=1&limit=10")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert "page" in data
    assert "limit" in data
    assert data["page"] == 1
    assert data["limit"] == 10
