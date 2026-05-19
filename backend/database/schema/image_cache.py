def create_image_cache_schema(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS image_cache (
            cache_key TEXT PRIMARY KEY,
            image_url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
