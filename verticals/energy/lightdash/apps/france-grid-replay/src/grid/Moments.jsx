import { useEffect, useState } from 'react';
import { useLightdashClient, useSharedAppState } from '@lightdash/query-sdk';
import { Pin, RefreshCw, X } from 'lucide-react';
import { REGIONS } from './constants';
import { shortDay } from './format';

const PROBLEMS = {
    conflict: 'Someone else changed the list just now. It has been refreshed: pin again if yours is missing.',
    forbidden: 'You can read pinned moments here but not add to them.',
    invalid: 'That note is too long to save. Shorten it and try again.',
};

// Moments pinned by anyone who has opened the app, shared with everyone.
export function Moments({ current, onJump }) {
    const client = useLightdashClient();
    const [moments, setMoments, meta] = useSharedAppState('moments', []);
    const [note, setNote] = useState('');
    const [author, setAuthor] = useState('');

    useEffect(() => {
        let cancelled = false;
        client.auth?.getUser?.().then((user) => { if (!cancelled && user?.name) setAuthor(user.name); }).catch(() => {});
        return () => { cancelled = true; };
    }, [client]);

    const list = Array.isArray(moments) ? moments : [];
    const pin = () => {
        const text = note.trim().slice(0, 240);
        if (!text || !current) return;
        const moment = { id: crypto.randomUUID(), ...current, note: text, author, at: new Date().toISOString() };
        // The updater form is re-applied on top of anyone else's change, so two people pinning at once both land.
        setMoments((prev) => [moment, ...(Array.isArray(prev) ? prev : [])].slice(0, 60));
        setNote('');
    };
    const remove = (id) => setMoments((prev) => (Array.isArray(prev) ? prev : []).filter((m) => m.id !== id));
    const problem = meta?.error ? (PROBLEMS[meta.error.code] ?? 'That was not saved. It will be tried again.') : null;

    return (
        <section className="grid-panel space-y-3">
            <header className="flex items-center justify-between">
                <h2 className="text-sm font-semibold uppercase tracking-[0.14em] text-[#9ba6c2]">Pinned moments</h2>
                <button type="button" className="grid-link flex items-center gap-1" onClick={() => client.appState?.refresh?.()}>
                    <RefreshCw className="h-3 w-3" /> Refresh
                </button>
            </header>
            <form className="flex gap-2" onSubmit={(event) => { event.preventDefault(); pin(); }}>
                <input
                    value={note}
                    onChange={(event) => setNote(event.target.value)}
                    placeholder="Say what to look at here"
                    maxLength={240}
                    className="grid-input flex-1"
                />
                <button type="submit" className="grid-button" disabled={!note.trim() || meta?.error?.code === 'forbidden'}>
                    <Pin className="h-4 w-4" /> Pin
                </button>
            </form>
            {problem && <p role="alert" className="text-xs text-[#ffc24a]">{problem}</p>}
            {meta && meta.persisted === false && !meta.loading && (
                <p className="text-xs text-[#9ba6c2]">Pins are not being saved in this view.</p>
            )}
            {list.length === 0 && !meta?.loading && (
                <p className="text-sm text-[#9ba6c2]">Nothing pinned yet. Find a moment worth showing someone and pin it.</p>
            )}
            <ul className="max-h-64 space-y-2 overflow-y-auto pr-1">
                {list.map((m) => (
                    <li key={m.id} className="group flex items-start gap-2 rounded-xl bg-[#171e33] p-2.5">
                        <button type="button" className="flex-1 text-left" onClick={() => onJump(m)}>
                            <p className="text-sm text-[#f1f4fb]">{m.note}</p>
                            <p className="mt-0.5 text-xs text-[#9ba6c2]">
                                {m.time} on {shortDay(m.day)}{m.region && REGIONS[m.region] ? ` · ${REGIONS[m.region].name}` : ''}{m.author ? ` · ${m.author}` : ''}
                            </p>
                        </button>
                        <button type="button" aria-label="Remove this pin" className="text-[#9ba6c2] opacity-0 hover:text-[#f1f4fb] group-hover:opacity-100" onClick={() => remove(m.id)}>
                            <X className="h-4 w-4" />
                        </button>
                    </li>
                ))}
            </ul>
        </section>
    );
}
