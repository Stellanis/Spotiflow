import axios from 'axios';

export const AUTH_TOKEN_STORAGE_KEY = 'spotiflow_auth_token';

export function getAuthToken() {
    if (typeof window === 'undefined') return null;
    return window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
}

export function setAuthToken(token) {
    if (typeof window === 'undefined') return;
    if (token) {
        window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, token);
    } else {
        window.localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
    }
}

const client = axios.create({ baseURL: '/api' });

client.interceptors.request.use((config) => {
    const token = getAuthToken();
    if (token) {
        config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
});

export function normalizeApiError(error) {
    if (axios.isCancel(error)) {
        return { cancelled: true, message: 'Request cancelled', status: null };
    }
    const detail = error?.response?.data?.detail;
    return {
        cancelled: false,
        status: error?.response?.status || null,
        message: typeof detail === 'string' ? detail : error?.message || 'Request failed',
        raw: error,
    };
}

export function createCancelController() {
    return new AbortController();
}

export const api = {
    get: (url, config) => client.get(url, config).then((response) => response.data),
    post: (url, data, config) => client.post(url, data, config).then((response) => response.data),
    put: (url, data, config) => client.put(url, data, config).then((response) => response.data),
    patch: (url, data, config) => client.patch(url, data, config).then((response) => response.data),
    delete: (url, config) => client.delete(url, config).then((response) => response.data),
    client,
};
