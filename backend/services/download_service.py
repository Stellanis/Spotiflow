from database import (
    add_download,
    create_job,
    find_active_job,
    find_download_by_track,
    increment_job_retry,
    mark_job_failed,
    mark_job_running,
    mark_job_succeeded,
)


class DownloadCoordinator:
    def queue(self, downloader, query, artist=None, title=None, album=None, image_url=None, parent_job_id=None):
        existing_track = None
        if artist and title:
            existing_track = find_download_by_track(artist, title, album=album, statuses=["completed", "pending"])
        if existing_track:
            message = "Track already downloaded" if existing_track.get("status") == "completed" else f"Track already {existing_track.get('status')}"
            return {
                "status": "skipped",
                "message": message,
                "query": existing_track["query"],
            }

        existing = find_active_job("download", query=query)
        if existing:
            return {"status": "skipped", "message": "Already in queue", "job_id": existing["id"]}

        add_download(query, artist or "Unknown Artist", title or query, album or "Unknown Album", image_url=image_url, status="pending")
        job_id = create_job(
            "download",
            "library",
            "queued",
            query=query,
            artist=artist,
            title=title,
            album=album,
            payload={"image_url": image_url},
            parent_job_id=parent_job_id,
        )
        downloader.enqueue_job(
            {
                "job_id": job_id,
                "query": query,
                "artist": artist,
                "title": title,
                "album": album,
                "image_url": image_url,
                "status": "queued",
            }
        )
        return {"status": "queued", "query": query, "job_id": job_id}

    def mark_running(self, job_id):
        mark_job_running(job_id)

    def mark_success(self, job_id, payload=None):
        mark_job_succeeded(job_id, payload)
        try:
            from database import get_job
            from services.websocket_manager import manager
            job = get_job(job_id)
            if job and job.get("job_type") == "download":
                manager.broadcast_sync({
                    "type": "job.completed",
                    "status": "succeeded",
                    "job_id": job_id,
                    "title": job.get("title"),
                    "artist": job.get("artist"),
                    "query": job.get("query")
                })
        except Exception:
            pass

    def mark_failed(self, job_id, error_message, payload=None, retry=False):
        if retry:
            increment_job_retry(job_id)
        mark_job_failed(job_id, error_message, payload)
        try:
            from database import get_job
            from services.websocket_manager import manager
            job = get_job(job_id)
            if job and job.get("job_type") == "download":
                manager.broadcast_sync({
                    "type": "job.completed",
                    "status": "failed",
                    "job_id": job_id,
                    "title": job.get("title"),
                    "artist": job.get("artist"),
                    "query": job.get("query"),
                    "error": error_message
                })
        except Exception:
            pass


download_coordinator = DownloadCoordinator()
