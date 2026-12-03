import { SIDE_COLOR, SIDE_NAME, stateAt } from '@/lib/replay';
import { cn } from '@/lib/utils';

function PlayerRow({ n, s, dead, followed, onFollow }) {
    return (
        <li className={cn('grid cursor-pointer grid-cols-[1.75rem_1fr_auto] items-center gap-2 rounded px-1 py-1.5 hover:bg-muted', dead && 'opacity-45', followed && 'bg-muted ring-1 ring-ring')}
            onClick={() => onFollow?.(followed ? null : n)} title={followed ? 'Stop following' : `Follow Player ${n} in 3D`}>
            <span className="flex h-6 w-6 items-center justify-center rounded-full font-mono text-xs font-bold text-card" style={{ background: SIDE_COLOR[s.side] }}>{n}</span>
            <div className="min-w-0">
                <div className="flex items-baseline justify-between gap-2">
                    <span className={cn('truncate text-sm', dead && 'line-through')}>{dead ? 'Out' : s.weapon}{s.bomb && !dead ? ' · carrying the bomb' : ''}</span>
                </div>
                <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-muted">
                    <div className="h-full rounded-full" style={{ width: `${dead ? 0 : s.health}%`, background: SIDE_COLOR[s.side] }} />
                </div>
            </div>
            <span className="font-mono text-xs tabular-nums text-muted-foreground">${(s.money ?? 0).toLocaleString()}</span>
        </li>
    );
}

/** Both sides' players at the current moment: weapon in hand, health and money. */
export function Roster({ tracks, kills, time, follow, onFollow }) {
    const dead = new Set(kills.filter((k) => k.t <= time).map((k) => k.victim));
    const players = [...tracks.entries()].map(([n, samples]) => ({ n, s: stateAt(samples, time) })).filter((p) => p.s).sort((a, b) => a.n - b.n);
    return (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-1">
            {['T', 'CT'].map((side) => {
                const team = players.filter((p) => p.s.side === side);
                const alive = team.filter((p) => !dead.has(p.n) && p.s.alive).length;
                return (
                    <section key={side}>
                        <header className="flex items-baseline justify-between border-b pb-1">
                            <h3 className="text-xs font-semibold uppercase tracking-widest" style={{ color: SIDE_COLOR[side] }}>{SIDE_NAME[side]} ({side})</h3>
                            <span className="font-mono text-xs text-muted-foreground">{alive} of {team.length} alive</span>
                        </header>
                        <ul>{team.map((p) => <PlayerRow key={p.n} n={p.n} s={p.s} dead={dead.has(p.n) || !p.s.alive} followed={follow === p.n} onFollow={onFollow} />)}</ul>
                    </section>
                );
            })}
        </div>
    );
}
