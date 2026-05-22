import { useEffect, useState } from 'react';
import axios from 'axios';
import { Loader2, RefreshCw } from 'lucide-react';
import { toast } from 'react-hot-toast';

import { EmptyState } from '../components/ui/EmptyState';
import { PageHeader } from '../components/ui/PageHeader';
import { SectionHeader } from '../components/ui/SectionHeader';
import { StatusBadge } from '../components/ui/StatusBadge';
import { api } from '../lib/apiClient';

export default function ReleasesPage() {
    const [items, setItems] = useState([]);
    const [loading, setLoading] = useState(true);
    const [refreshing, setRefreshing] = useState(false);
    const [updating, setUpdating] = useState({});
    const [watchlist, setWatchlist] = useState([]);
    const [watchArtist, setWatchArtist] = useState('');

    const load = async () => {
        setLoading(true);
        try {
            const response = await axios.get('/api/releases');
            setItems(response.data.items || []);
            const watch = await api.get('/releases/watchlist').catch(() => ({ items: [] }));
            setWatchlist(watch.items || []);
        } catch (error) {
            console.error('Failed to load releases', error);
        } finally {
            setLoading(false);
        }
    };

    const refresh = async () => {
        setRefreshing(true);
        try {
            await axios.post('/api/releases/refresh');
            await load();
        } catch (error) {
            console.error('Failed to refresh releases', error);
        } finally {
            setRefreshing(false);
        }
    };

    useEffect(() => {
        load();
    }, []);

    const updateReleaseState = async (item, field, value) => {
        const key = `${item.id}-${field}`;
        setUpdating((previous) => ({ ...previous, [key]: true }));
        try {
            await axios.patch(`/api/releases/${item.id}`, { field, value });
            setItems((previous) =>
                previous.map((entry) => (entry.id === item.id ? { ...entry, [field]: value ? 1 : 0 } : entry))
            );
            toast.success(`${field === 'listened' ? 'Updated listening state' : 'Updated release state'} for ${item.title}`);
        } catch (error) {
            console.error('Failed to update release state', error);
            toast.error(`Failed to update ${item.title}`);
        } finally {
            setUpdating((previous) => ({ ...previous, [key]: false }));
        }
    };

    const addWatchArtist = async () => {
        if (!watchArtist.trim()) return;
        await api.post('/releases/watchlist', { artist: watchArtist.trim() });
        setWatchArtist('');
        await load();
    };

    const queueRelease = async (item) => {
        await api.post(`/releases/${item.id}/queue-download`);
        toast.success(`Queued ${item.title}`);
        await load();
    };

    return (
        <div className="space-y-8">
            <PageHeader
                eyebrow="Releases"
                title="Release radar"
                description="Recent albums, EPs, and singles from artists your listening history suggests you should care about."
                actions={
                    <button
                        type="button"
                        onClick={refresh}
                        disabled={refreshing}
                        className="rounded-full bg-spotify-green px-5 py-3 text-sm font-medium text-black transition-transform hover:scale-[1.01] disabled:opacity-50"
                    >
                        <span className="inline-flex items-center gap-2">
                            <RefreshCw className={`h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} />
                            Refresh release radar
                        </span>
                    </button>
                }
            />

            <div className="rounded-[2rem] border border-white/10 bg-white/[0.04] p-6">
                <SectionHeader title="Tracked releases" description="This surface is personal-first: it focuses on your likely artists rather than global charts." />
                <div className="mt-5 rounded-3xl border border-white/10 bg-black/20 p-4">
                    <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
                        <div>
                            <div className="text-sm font-medium text-white">Watchlist</div>
                            <div className="mt-1 text-xs text-spotify-grey">
                                {(watchlist || []).slice(0, 8).map((item) => item.artist).join(' · ') || 'Add artists to track releases explicitly.'}
                            </div>
                        </div>
                        <div className="flex gap-2">
                            <input
                                value={watchArtist}
                                onChange={(event) => setWatchArtist(event.target.value)}
                                placeholder="Artist name"
                                className="rounded-full border border-white/10 bg-white/[0.04] px-4 py-2 text-sm text-white outline-none"
                            />
                            <button type="button" onClick={addWatchArtist} className="rounded-full bg-spotify-green px-4 py-2 text-sm font-medium text-black">
                                Add
                            </button>
                        </div>
                    </div>
                </div>
                {loading ? (
                    <div className="flex justify-center py-16">
                        <Loader2 className="h-8 w-8 animate-spin text-spotify-green" />
                    </div>
                ) : items.length === 0 ? (
                    <div className="mt-6">
                        <EmptyState title="No tracked releases yet" description="Run a refresh after syncing enough listening history to seed your watchlist." />
                    </div>
                ) : (
                    <div className="mt-6 grid gap-3">
                        {items.map((item) => (
                            <div key={`${item.artist}-${item.title}-${item.release_date}`} className="rounded-3xl border border-white/10 bg-black/20 p-4">
                                <div className="flex items-start justify-between gap-4">
                                    <div>
                                        <div className="font-medium text-white">{item.title}</div>
                                        <div className="text-sm text-spotify-grey">{item.artist}</div>
                                        <div className="mt-2 text-xs text-white/45">{item.release_date || 'Unknown date'} · {item.release_type || 'Release'}</div>
                                    </div>
                                    <StatusBadge status={item.listened ? 'complete' : item.downloaded ? 'active' : 'queued'}>
                                        {item.listened ? 'Listened' : item.downloaded ? 'Downloaded' : 'New'}
                                    </StatusBadge>
                                </div>
                                <div className="mt-4 flex flex-wrap gap-2">
                                    <button
                                        type="button"
                                        onClick={() => updateReleaseState(item, 'listened', !item.listened)}
                                        disabled={updating[`${item.id}-listened`]}
                                        className="rounded-full bg-spotify-green px-3 py-1.5 text-xs font-medium text-black disabled:opacity-50"
                                    >
                                        {item.listened ? 'Unmark listened' : 'Mark listened'}
                                    </button>
                                    <button
                                        type="button"
                                        onClick={() => queueRelease(item)}
                                        className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs text-white/75 disabled:opacity-50"
                                    >
                                        Queue download
                                    </button>
                                    <button
                                        type="button"
                                        onClick={() => updateReleaseState(item, 'ignored', !item.ignored)}
                                        disabled={updating[`${item.id}-ignored`]}
                                        className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs text-white/75 disabled:opacity-50"
                                    >
                                        {item.ignored ? 'Unignore' : 'Ignore'}
                                    </button>
                                    {item.url ? (
                                        <a
                                            href={item.url}
                                            target="_blank"
                                            rel="noreferrer"
                                            className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs text-white/75"
                                        >
                                            Open source
                                        </a>
                                    ) : null}
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}
