from ..core import get_connection

def get_cached_image(cache_key: str):
    """Retrieve image URL from cache if exists."""
    with get_connection() as conn:
        c = conn.cursor()
        c.execute('SELECT image_url FROM image_cache WHERE cache_key = ?', (cache_key,))
        result = c.fetchone()
        return result[0] if result else None

def set_cached_image(cache_key: str, image_url: str):
    """Save image URL in cache persistently."""
    with get_connection() as conn:
        c = conn.cursor()
        c.execute('INSERT OR REPLACE INTO image_cache (cache_key, image_url) VALUES (?, ?)', (cache_key, image_url))
        conn.commit()
