import { api } from '../../lib/apiClient';

export function resolvePlayable(track) {
    return api.get('/playback/resolve', {
        params: {
            artist: track.artist,
            title: track.title,
            album: track.album || null,
            preview_url: track.preview_url || null,
        },
    });
}

export function getActiveSession() {
    return api.client.get('/playback/session/active');
}

export function getSessionById(sessionId) {
    return api.client.get(`/playback/session/${sessionId}`);
}

export function getPlaybackState() {
    return api.client.get('/playback/state');
}

export function sendPlaybackEventRequest(payload) {
    return api.client.post('/playback/event', payload);
}

export function startPlaybackRequest(payload) {
    return api.client.post('/playback/start', payload);
}

export function playNowRequest(payload) {
    return api.client.post('/playback/queue/play-now', payload);
}

export function addQueueItemsRequest(payload) {
    return api.client.post('/playback/queue/add', payload);
}

export function removeQueueItemRequest(payload) {
    return api.client.post('/playback/queue/remove', payload);
}

export function reorderQueueRequest(payload) {
    return api.client.post('/playback/queue/reorder', payload);
}

export function clearUpcomingRequest(payload) {
    return api.client.post('/playback/queue/clear-upcoming', payload);
}

export function nextTrackRequest(payload) {
    return api.client.post('/playback/next', payload);
}

export function restartRadioRequest(payload) {
    return api.client.post('/playback/radio/restart', payload);
}

export function finishSessionRequest(sessionId) {
    return api.client.post(`/playback/session/${sessionId}/finish`);
}
