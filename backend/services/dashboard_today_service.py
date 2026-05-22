from datetime import datetime, timezone

from database import (
    get_active_playback_session,
    get_all_failed_downloads,
    get_all_pending_downloads,
    get_favorite_artists,
    get_setting,
    get_sessions,
)
from services.concerts import ConcertService
from services.insight_service import insight_service
from services.recommendations import recommendations_service
from services.release_service import release_service


class DashboardTodayService:
    def build(self, user, health_items, active_downloads):
        sections = {
            "recommendations": self._safe(lambda: recommendations_service.get_recommendations(limit=6), []),
            "gaps": self._safe(lambda: insight_service.get_gaps(user) if user else {}, {}),
            "releases": self._safe(lambda: release_service.get_releases(limit=6), []),
            "concerts": self._safe(self._upcoming_concerts, []),
            "sessions": self._safe(lambda: get_sessions(user, limit=3) if user else [], []),
        }
        setup_ready = all(item.get("status") == "complete" for item in health_items[:3])
        active_session = self._safe(lambda: get_active_playback_session(user) if user else None, None)
        actions = self._next_actions(user, setup_ready, health_items, active_downloads, sections, active_session)
        actions.sort(key=lambda item: item["priority"], reverse=True)
        return {
            "user": user,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "setup": {"ready": setup_ready, "items": health_items},
            "now": {
                "active_track": self._current_track(active_session),
                "active_job_count": len(active_downloads or []),
            },
            "next_actions": actions[:5],
            "sections": sections,
        }

    def _next_actions(self, user, setup_ready, health_items, active_downloads, sections, active_session):
        actions = []
        if not setup_ready:
            missing = [item["label"] for item in health_items if item.get("status") == "incomplete"]
            actions.append(
                self._action(
                    "fix-setup",
                    "fix",
                    100,
                    "Finish setup",
                    ", ".join(missing) if missing else "Review required settings.",
                    "route",
                    "/settings",
                )
            )
        if user:
            actions.append(
                self._action(
                    "sync-recent",
                    "sync",
                    80 if setup_ready else 45,
                    "Sync recent listening",
                    "Import the latest scrobbles and refresh your listening graph.",
                    "api",
                    "/api/scrobbles/sync",
                    method="POST",
                )
            )

        pending = self._safe(get_all_pending_downloads, [])
        failed = self._safe(get_all_failed_downloads, [])
        if pending:
            actions.append(
                self._action(
                    "download-pending",
                    "download",
                    75,
                    f"Queue {len(pending)} pending tracks",
                    "Turn missing library items into download jobs.",
                    "api",
                    "/api/download/all",
                    method="POST",
                )
            )
        if failed:
            actions.append(
                self._action(
                    "retry-failed",
                    "download",
                    70,
                    f"Retry {len(failed)} failed downloads",
                    "Re-run failed library jobs with the latest resolver state.",
                    "api",
                    "/api/download/retry-failed",
                    method="POST",
                )
            )

        recs = sections.get("recommendations") or []
        if recs:
            top = recs[0]
            actions.append(
                self._action(
                    "play-recommendation",
                    "listen",
                    60,
                    f"Try {top.get('title', 'a recommendation')}",
                    top.get("primary_reason") or top.get("recommended_because") or "A high-confidence recommendation is ready.",
                    "route",
                    "/explore/discover",
                )
            )

        gaps = sections.get("gaps") or {}
        missing = gaps.get("missing_top_tracks") or []
        if missing:
            track = missing[0]
            actions.append(
                self._action(
                    "queue-gap",
                    "download",
                    58,
                    f"Close a library gap: {track.get('title')}",
                    f"{track.get('artist')} is a top listen but is missing locally.",
                    "api",
                    "/api/gaps/queue-track",
                    method="POST",
                    payload={
                        "artist": track.get("artist"),
                        "title": track.get("title"),
                        "album": track.get("album"),
                        "image": track.get("image") or track.get("image_url"),
                    },
                )
            )

        releases = sections.get("releases") or []
        if releases:
            release = releases[0]
            actions.append(
                self._action(
                    "review-release",
                    "release",
                    45,
                    f"Review new release: {release.get('title')}",
                    f"{release.get('artist')} has a recent release in your orbit.",
                    "route",
                    "/releases",
                )
            )

        concerts = sections.get("concerts") or []
        if concerts:
            concert = concerts[0]
            actions.append(
                self._action(
                    "review-concert",
                    "concert",
                    40,
                    f"Upcoming show: {concert.get('artist')}",
                    f"{concert.get('venue') or concert.get('city') or 'A venue'} on {concert.get('date')}.",
                    "route",
                    "/concerts",
                )
            )

        if active_downloads:
            actions.append(
                self._action(
                    "open-queue",
                    "download",
                    65,
                    "Monitor active queue",
                    f"{len(active_downloads)} download job is active.",
                    "route",
                    "/jobs",
                )
            )
        if active_session:
            actions.append(
                self._action(
                    "resume-playback",
                    "listen",
                    55,
                    "Resume playback",
                    "Your active listening session can continue.",
                    "route",
                    "/",
                )
            )
        return actions

    def _upcoming_concerts(self):
        concerts = ConcertService().get_all_concerts()
        today = datetime.now().strftime("%Y-%m-%d")
        favorites = {artist.lower() for artist in get_favorite_artists()}
        upcoming = [item for item in concerts if item.get("date") and item["date"] >= today]
        upcoming.sort(key=lambda item: (0 if (item.get("artist") or "").lower() in favorites else 1, item.get("date") or ""))
        return upcoming[:6]

    def _current_track(self, session):
        if not session:
            return None
        queue = session.get("queue_payload") or []
        index = session.get("current_index") or 0
        return queue[index] if 0 <= index < len(queue) else None

    def _action(self, action_id, action_type, priority, title, description, kind, target, method=None, payload=None):
        return {
            "id": action_id,
            "type": action_type,
            "priority": priority,
            "title": title,
            "description": description,
            "action": {
                "kind": kind,
                "target": target,
                "method": method,
                "payload": payload or {},
            },
        }

    def _safe(self, func, fallback):
        try:
            return func()
        except Exception:
            return fallback


dashboard_today_service = DashboardTodayService()
