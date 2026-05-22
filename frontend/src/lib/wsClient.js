import { getAuthToken } from './apiClient';

export function buildWebSocketUrl(path = '/api/ws') {
    if (typeof window === 'undefined') return path;
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const url = new URL(path, `${protocol}//${window.location.host}`);
    const token = getAuthToken();
    if (token) {
        url.searchParams.set('token', token);
    }
    return url.toString();
}

export function createSpotiflowWebSocket(path = '/api/ws') {
    return new WebSocket(buildWebSocketUrl(path));
}
