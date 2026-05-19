import httpx
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
try:
    from geopy.geocoders import Nominatim
    from geopy.distance import geodesic
except ModuleNotFoundError:
    Nominatim = None
    geodesic = None
from database import get_setting, add_concert, get_cached_concerts, clear_concerts, get_all_artists, get_favorite_artists
from core import lastfm_service

class ConcertService:
    def __init__(self):
        self._geo_cache = {}
        self.client = httpx.Client(timeout=10)

    @property
    def tm_api_key(self):
        return get_setting('tm_api_key')

    @property
    def bit_app_id(self):
        return get_setting('bit_app_id', 'demo')
        
    def get_all_concerts(self, city=None):
        """
        Get concerts from local cache.
        """
        return get_cached_concerts(city)

    def sync_concerts(self, city=None, radius=None):
        """
        Deep fetch from APIs and update cache.
        Now performs a Library-Centric Global Search.
        City/Radius are ignored for the fetch (we get everything), 
        but kept in signature for compatibility/future use.
        """
        # Get Favorite Artists (Priority 1)
        favorite_artists = get_favorite_artists()
        
        # 1. Get Local DB Artists with counts
        from database import get_all_artists_with_counts
        local_artist_counts = get_all_artists_with_counts()
        
        # 2. Get Last.fm Top Artists (Overall - Priority source)
        lastfm_artists_data = []
        lastfm_user = get_setting('LASTFM_USER')
        if lastfm_user:
            try:
                # Fetch top 500 artists from Last.fm (Overall to catch all favorites)
                # Increasing to 500 to cast a wide net for the user's history
                lastfm_artists_data = lastfm_service.get_top_artists(lastfm_user, period='overall', limit=500)
            except Exception as e:
                print(f"Error fetching Last.fm artists for sync: {e}")

        # Smart Merge Algorithm
        # Goal: Top 300 artists by playcount, but Favorites always included.
        artist_scores = {}
        
        # A. Process Last.fm Data
        for artist_obj in lastfm_artists_data:
            name = artist_obj['name']
            count = artist_obj['playcount']
            artist_scores[name] = max(artist_scores.get(name, 0), count)
            
        # B. Process Local Data (Merge/Update max score)
        for name, count in local_artist_counts.items():
             artist_scores[name] = max(artist_scores.get(name, 0), count)
             
        # C. Process Favorites (Override with SUPER score)
        for name in favorite_artists:
            artist_scores[name] = 1_000_000 # Ensure they are always at the top
            
        # D. Sort and Slice
        # Sort by score DESC
        sorted_artists = sorted(artist_scores.items(), key=lambda item: item[1], reverse=True)
        
        # Take top 300 keys
        top_artists = [item[0] for item in sorted_artists[:300]]
        
        # 1. Ticketmaster Global Search (Targeted)
        # We search specifically for these artists, globally.
        # Max workers=5 to be nice to API
        tm_events = []
        with ThreadPoolExecutor(max_workers=5) as executor:
            # Pass None for coords/radius to get global events
            future_to_artist = {executor.submit(self._fetch_ticketmaster_single_artist, artist, None, None): artist for artist in top_artists}
            for future in as_completed(future_to_artist):
                result = future.result()
                if result:
                    tm_events.extend(result)
        
        # 2. Bandsintown (Fallback/Supplement)
        # We perform global search for ALL top artists now.
        # BIT handles single-artist queries well.
        bit_events = []
        target_bit_artists = top_artists # Sync all 300
        bit_events = self._fetch_bandsintown_bulk(target_bit_artists, city, radius=radius)
        
        # 3. Deduplicate and Save
        # Merge lists and remove duplicates based on Artist + Date
        all_events = self._deduplicate(tm_events + bit_events)
        
        # 4. Geocoding with double-layer (in-memory + database) cache
        import time
        print(f"Starting optimized geocoding for {len(all_events)} events...")
        for event in all_events:
            if event['lat'] is None or event['lng'] is None:
               city_name = event.get('city')
               if city_name and city_name != "Unknown City":
                   query = city_name
                   if event.get('country') and event.get('country') != "Unknown":
                       query += f", {event['country']}"
                   
                   coords = None
                   was_cached = True
                   
                   # Try venue-specific query first
                   if event.get('venue') and event.get('venue') != "Unknown Venue":
                       venue_query = f"{event['venue']}, {query}"
                       coords, was_cached = self._get_coordinates(venue_query)
                       if not coords:
                           coords, was_cached = self._get_coordinates(query) # Fallback to city
                   else:
                       coords, was_cached = self._get_coordinates(query)
                       
                   if coords:
                       event['lat'] = coords[0]
                       event['lng'] = coords[1]
                       if not was_cached:
                           # Rate limit sleep only when a real remote call was made
                           time.sleep(1.1) 
        
        count = 0
        for event in all_events:
            add_concert(
                event['id'], 
                event['artist'], 
                event['title'], 
                event['date'], 
                event['time'], 
                event['venue'], 
                event['city'], 
                event.get('country'),
                event['url'], 
                event.get('image_url') or event.get('image'), 
                event['source'],
                event.get('lat'),
                event.get('lng')
            )
            count += 1
            
        return count

    def _fetch_ticketmaster_single_artist(self, artist, coords=None, radius=None):
        """
        Fetch events for a single artist. 
        If coords/radius are None, performs a global search.
        """
        url = "https://app.ticketmaster.com/discovery/v2/events.json"
        params = {
            "apikey": self.tm_api_key,
            "keyword": artist, # Precise artist search
            "classificationName": "music",
            "size": 20, # Get next 20 shows
            "sort": "date,asc"
        }
        
        if coords and radius:
            params["geoPoint"] = f"{coords[0]},{coords[1]}"
            params["radius"] = radius
            params["unit"] = "km"
        
        try:
            response = self.client.get(url, params=params)
            # Rate Limit handling
            if response.status_code == 429:
                return []
            response.raise_for_status()
            data = response.json()
            
            if "_embedded" not in data:
                return []
                
            events = []
            
            for event in data["_embedded"].get("events", []):
                is_match = False
                artist_name = artist # Default to the query artist
                
                # Check attractions for exact match
                if "attractions" in event.get("_embedded", {}):
                    for attraction in event["_embedded"]["attractions"]:
                        if attraction.get("name", "").lower() == artist.lower():
                            is_match = True
                            artist_name = attraction["name"] # Use official casing
                            break
                            
                if is_match:
                    image_url = event["images"][0]["url"] if event.get("images") else None
                    venue_data = event["_embedded"]["venues"][0] if "venues" in event.get("_embedded", {}) else {}
                    venue = venue_data.get("name", "Unknown Venue")
                    city = venue_data.get("city", {}).get("name", "Unknown City")
                    country = venue_data.get("country", {}).get("countryCode", "Unknown") # Use countryCode (GB, US, DE)
                    
                    concert = {
                        "id": f"tm_{event['id']}",
                        "source": "Ticketmaster",
                        "artist": artist_name,
                        "title": event["name"],
                        "date": event["dates"]["start"]["localDate"],
                        "time": event["dates"]["start"].get("localTime"),
                        "venue": venue,
                        "city": city,
                        "country": country,
                        "url": event.get("url"),
                        "image_url": image_url,
                        "lat": float(venue_data.get("location", {}).get("latitude")) if venue_data.get("location", {}).get("latitude") else None,
                        "lng": float(venue_data.get("location", {}).get("longitude")) if venue_data.get("location", {}).get("longitude") else None
                    }

                    add_concert(
                        concert["id"], 
                        concert["artist"], 
                        concert["title"], 
                        concert["date"], 
                        concert["time"], 
                        concert["venue"], 
                        concert["city"],
                        concert["country"],
                        concert["url"],
                        concert["image_url"],
                        concert["source"],
                        concert["lat"],
                        concert["lng"]
                    )
                    
                    events.append(concert)
                    
            return events
            
        except Exception as e:
            print(f"Error fetching TM for {artist}: {e}")
            return []

    def _fetch_ticketmaster_city_dump(self, city, radius, artist_map):
        events = []
        page = 0
        max_pages = 5 # 5 * 200 = 1000 events scanned
        
        coords = self._get_coordinates(city)[0]
        if not coords:
            return []

        while page < max_pages:
            url = "https://app.ticketmaster.com/discovery/v2/events.json"
            params = {
                "apikey": self.tm_api_key,
                "classificationName": "music",
                "size": 200, 
                "sort": "date,asc",
                "page": page,
                "geoPoint": f"{coords[0]},{coords[1]}",
                "radius": radius or 50,
                "unit": "km"
            }
            
            try:
                response = self.client.get(url, params=params)
                if response.status_code == 429:
                     break
                response.raise_for_status()
                data = response.json()
                
                if "_embedded" not in data:
                    break
                    
                page_events = data["_embedded"].get("events", [])
                if not page_events:
                    break
                    
                for event in page_events:
                    is_match = False
                    artist_name = "Unknown"

                    event_name_lower = event["name"].lower()
                    attractions = event.get("_embedded", {}).get("attractions", [])
                    
                    # 1. Check Attractions (Most accurate)
                    for attraction in attractions:
                        attraction_name = attraction.get("name", "")
                        if not attraction_name: continue
                        
                        attr_lower = attraction_name.lower()
                        if attr_lower in artist_map:
                            is_match = True
                            artist_name = attraction_name
                            break
                            
                    # 2. Check Event Name (Fuzzy)
                    if not is_match:
                          for artist_lower, original_name in artist_map.items():
                              if len(artist_lower) > 2 and artist_lower in event_name_lower:
                                  is_match = True
                                  artist_name = original_name
                                  break
                          
                    if is_match:
                        image_url = event["images"][0]["url"] if event.get("images") else None
                        venue = event["_embedded"]["venues"][0] if "venues" in event.get("_embedded", {}) else {}
                        
                        concert = {
                            "id": f"tm_{event['id']}",
                            "source": "Ticketmaster",
                            "artist": artist_name,
                            "title": event["name"],
                            "date": event["dates"]["start"]["localDate"],
                            "time": event["dates"]["start"].get("localTime"),
                            "venue": venue.get("name"),
                            "city": venue.get("city", {}).get("name"),
                            "url": event.get("url"),
                            "image": image_url
                        }
                        events.append(concert)
                
                page += 1
                
            except Exception as e:
                print(f"Error fetching TM page {page}: {e}")
                break
                
        return events

    def _fetch_bandsintown_bulk(self, artists, city_filter=None, coords=None, radius=None):
        events = []
        with ThreadPoolExecutor(max_workers=10) as executor:
            future_to_artist = {executor.submit(self._fetch_bandsintown_artist, artist, city_filter, coords, radius): artist for artist in artists}
            for future in as_completed(future_to_artist):
                result = future.result()
                if result:
                    events.extend(result)
        return events

    def _fetch_bandsintown_artist(self, artist, city_filter, coords=None, radius=None):
        # URL encode artist
        encoded_artist = urllib.parse.quote(artist)
        # Manually construct URL with app_id
        url = f"https://rest.bandsintown.com/artists/{encoded_artist}/events?app_id={self.bit_app_id}"
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Accept": "application/json"
        }
        
        try:
            response = self.client.get(url, headers=headers)
            # 404 means artist not found
            if response.status_code == 404:
                return []
            response.raise_for_status()
            
            data = response.json()
            if isinstance(data, dict) and "errorMessage" in data:
                return []
                
            artist_events = []
            for event in data:
                venue = event.get("venue", {})
                
                # Filter Logic
                if radius and coords and venue.get('latitude') and venue.get('longitude'):
                    # Distance Filter
                    try:
                        if geodesic is None:
                            continue
                        event_coords = (float(venue['latitude']), float(venue['longitude']))
                        distance = geodesic(coords, event_coords).km
                        if distance > float(radius):
                            continue
                    except (ValueError, TypeError):
                         # Fallback to city string match if coords fail
                         if city_filter and venue.get("city", "").lower() != city_filter.lower():
                            continue
                elif city_filter and venue.get("city", "").lower() != city_filter.lower():
                    # Exact City Filter
                    continue
                
                # Parse
                date_str = event.get("datetime")
                date_obj = datetime.fromisoformat(date_str) if date_str else None
                
                country = venue.get("country")
                if country == "United States": country = "US"
                elif country == "United Kingdom": country = "GB"
                elif country == "Austria": country = "AT"
                elif country == "Germany": country = "DE"
                elif country == "France": country = "FR"
                elif country == "Spain": country = "ES"
                elif country == "Italy": country = "IT"
                elif country == "Netherlands": country = "NL"
                elif country == "Belgium": country = "BE"
                elif country == "Czech Republic": country = "CZ"
                
                image_url = lastfm_service.get_artist_image(artist)

                concert = {
                    "id": f"bit_{event['id']}",
                    "source": "Bandsintown",
                    "artist": artist,
                    "title": f"{artist} at {venue.get('name')}",
                    "date": date_obj.strftime("%Y-%m-%d") if date_obj else "",
                    "time": date_obj.strftime("%H:%M:%S") if date_obj else "",
                    "venue": venue.get("name"),
                    "city": venue.get("city"),
                    "country": country,
                    "url": event.get("url"),
                    "image": image_url,
                    "lat": float(venue.get('latitude')) if venue.get('latitude') else None,
                    "lng": float(venue.get('longitude')) if venue.get('longitude') else None
                }
                
                artist_events.append(concert)
                
            return artist_events

        except Exception as e:
            return []

    def _deduplicate(self, events):
        # Dedupe by (Artist + Date) roughly
        unique = {}
        for e in events:
            key = f"{e['artist']}_{e['date']}".lower()
            if key not in unique:
                unique[key] = e
            else:
                current = unique[key]
                current_has_coords = current.get('lat') is not None and current.get('lng') is not None
                new_has_coords = e.get('lat') is not None and e.get('lng') is not None
                
                if not current_has_coords and new_has_coords:
                     unique[key] = e
                elif current_has_coords and not new_has_coords:
                     pass
                else:
                    if e['source'] == 'Ticketmaster':
                        unique[key] = e
        return list(unique.values())

    def _get_coordinates(self, city):
        """
        Geocode city or venue query.
        Returns: Tuple of (coords_tuple_or_None, was_cached_boolean)
        """
        if not city:
            return None, True
        if city in self._geo_cache:
            return self._geo_cache[city], True
            
        # L2 Database Cache Lookup
        try:
            from database import get_connection
            with get_connection() as conn:
                c = conn.cursor()
                c.execute(
                    "SELECT lat, lng FROM concerts WHERE (city = ? OR venue = ?) AND lat IS NOT NULL LIMIT 1",
                    (city, city)
                )
                row = c.fetchone()
                if row:
                    coords = (row[0], row[1])
                    self._geo_cache[city] = coords
                    return coords, True
        except Exception:
            pass

        if Nominatim is None:
            return None, True
        try:
            geolocator = Nominatim(user_agent="spotify_scrobbler_app")
            location = geolocator.geocode(city)
            if location:
                coords = (location.latitude, location.longitude)
                self._geo_cache[city] = coords
                return coords, False
        except Exception as e:
            print(f"Geocoding error: {e}")
        return None, True
