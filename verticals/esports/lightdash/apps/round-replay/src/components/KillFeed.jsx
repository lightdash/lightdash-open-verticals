import { SIDE_COLOR, clock } from '@/lib/replay';

/** Everything that has happened so far, newest first. Click a line to jump to it. */
export function KillFeed({ kills, bombEvents, time, onSeek }) {
    const events = [
        ...kills.map((k) => ({ t: k.t, kind: 'kill', k })),
        ...bombEvents.map((b) => ({ t: b.t, kind: 'bomb', b })),
    ].filter((e) => e.t <= time).sort((a, b) => b.t - a.t);
    return (
        <section>
            <h3 className="border-b pb-1 text-xs font-semibold uppercase tracking-widest text-muted-foreground">What has happened</h3>
            {events.length === 0 && <p className="py-2 text-sm text-muted-foreground">Nothing yet. Press play.</p>}
            <ol className="max-h-64 overflow-y-auto">
                {events.map((e, i) => (
                    <li key={i}>
                        <button type="button" onClick={() => onSeek(Math.max(0, e.t - 1.5))} className="flex w-full items-baseline gap-2 py-1 text-left text-sm hover:bg-muted">
                            <span className="font-mono text-xs tabular-nums text-muted-foreground">{clock(e.t)}</span>
                            {e.kind === 'kill' ? (
                                <span>
                                    <b style={{ color: SIDE_COLOR[e.k.attackerSide] }}>Player {e.k.attacker}</b> killed{' '}
                                    <b style={{ color: SIDE_COLOR[e.k.victimSide] }}>Player {e.k.victim}</b>
                                    <span className="text-muted-foreground"> · {e.k.weapon}{e.k.headshot ? ', headshot' : ''}</span>
                                </span>
                            ) : (
                                <span style={{ color: 'var(--bomb)' }}><b>Bomb {e.b.event.toLowerCase()}</b>{e.b.site ? ` at site ${e.b.site}` : ''}</span>
                            )}
                        </button>
                    </li>
                ))}
            </ol>
        </section>
    );
}
