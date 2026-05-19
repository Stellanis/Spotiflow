import os
import sys
import pytest
from unittest.mock import MagicMock, patch

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database
import database.core as database_core
from database import init_db, get_cached_image, set_cached_image, add_concert
from services.image_provider import ImageProvider
from services.concerts import ConcertService
from services.external_client import ExternalAPIClient

@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test_refactored_cache.db"
    monkeypatch.setattr(database, "DB_NAME", str(db_path))
    monkeypatch.setattr(database_core, "DB_NAME", str(db_path))
    init_db()
    return db_path

def test_image_cache_db_persistence(temp_db):
    # Test setting and getting image URLs in database cache
    cache_key = "track_artist_title"
    image_url = "https://example.com/cover.jpg"
    
    assert get_cached_image(cache_key) is None
    
    set_cached_image(cache_key, image_url)
    assert get_cached_image(cache_key) == image_url
    
    # Overwrite test
    new_url = "https://example.com/cover2.jpg"
    set_cached_image(cache_key, new_url)
    assert get_cached_image(cache_key) == new_url

def test_image_provider_caching_and_flow(temp_db):
    provider = ImageProvider()
    
    # Mock fallback fetchers
    provider._fetch_itunes_image = MagicMock(return_value="https://itunes.com/art.jpg")
    provider._fetch_deezer_image = MagicMock(return_value="https://deezer.com/art.jpg")
    
    # 1. First fetch - hits iTunes fallback because Last.fm image is missing/placeholder
    url1 = provider.get_image(lastfm_images=[], artist="Radiohead", title="Creep")
    assert url1 == "https://itunes.com/art.jpg"
    provider._fetch_itunes_image.assert_called_once_with("Radiohead", "Creep")
    
    # Reset mock to ensure we don't call it again
    provider._fetch_itunes_image.reset_mock()
    
    # 2. Second fetch - L2 database cache hit, does not call _fetch_itunes_image or _fetch_deezer_image
    url2 = provider.get_image(lastfm_images=[], artist="Radiohead", title="Creep")
    assert url2 == "https://itunes.com/art.jpg"
    provider._fetch_itunes_image.assert_not_called()
    provider._fetch_deezer_image.assert_not_called()

def test_concert_service_geocoding_caches(temp_db):
    service = ConcertService()
    
    # Ensure Nominatim is mocked or simulated
    with patch("services.concerts.Nominatim") as mock_nominatim:
        # Define mock geocoder
        mock_geocoder = MagicMock()
        mock_nominatim.return_value = mock_geocoder
        
        # Configure return coordinates
        mock_location = MagicMock()
        mock_location.latitude = 48.2082
        mock_location.longitude = 16.3738
        mock_geocoder.geocode.return_value = mock_location
        
        # Verify L1/L2 empty start
        coords, was_cached = service._get_coordinates("Vienna, Austria")
        assert coords == (48.2082, 16.3738)
        assert was_cached is False
        mock_geocoder.geocode.assert_called_once_with("Vienna, Austria")
        
        # Reset mock geocoder to prove it does not get hit on second call
        mock_geocoder.geocode.reset_mock()
        
        # Test L1 memory cache hit
        coords2, was_cached2 = service._get_coordinates("Vienna, Austria")
        assert coords2 == (48.2082, 16.3738)
        assert was_cached2 is True
        mock_geocoder.geocode.assert_not_called()
        
        # Save a mock concert with the resolved coordinates in the DB to test L2 database cache hit
        add_concert(
            concert_id="test_concert_vienna",
            artist="Vienna Artist",
            title="Vienna Live",
            date="2026-05-19",
            time="20:00:00",
            venue="Vienna Arena",
            city="Vienna, Austria",
            country="Austria",
            url="https://example.com/vienna",
            image_url=None,
            source="Test",
            lat=48.2082,
            lng=16.3738
        )
        
        # Test L2 database cache hit
        # Clear L1 memory cache first to force L2 database check
        service._geo_cache.clear()
        
        coords3, was_cached3 = service._get_coordinates("Vienna, Austria")
        assert coords3 == (48.2082, 16.3738)
        assert was_cached3 is True
        mock_geocoder.geocode.assert_not_called()

def test_external_api_client_error_handling():
    # Test ExternalAPIClient behavior with httpx and retries
    client = ExternalAPIClient(provider="TestProvider", retries=2, timeout=1)
    
    with patch.object(client.client, "request") as mock_request:
        import httpx
        mock_request.side_effect = httpx.ConnectError("Connection failed")
        
        # Calling request_json should catch HTTPError, retry, and eventually propagate/raise
        with pytest.raises(httpx.HTTPError):
            client.request_json("GET", "https://example.com/api")
            
        assert mock_request.call_count == 2
