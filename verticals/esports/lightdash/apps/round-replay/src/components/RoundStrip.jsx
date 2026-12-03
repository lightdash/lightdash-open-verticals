import { SIDE_COLOR, sideOf } from '@/lib/replay';
import { cn } from '@/lib/utils';

/** One chip per round the dataset kept, coloured by the side that won it. */
export function RoundStrip({ rounds, selected, onSelect }) {
    return (
        <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Round">
            <span className="mr-1 text-xs uppercase tracking-widest text-muted-foreground">Round</span>
            {rounds.map((r) => {
                const side = sideOf(r.winner);
                const active = r.number === selected;
                return (
                    <button key={r.number} type="button" onClick={() => onSelect(r.number)} title={`Round ${r.number}: ${r.winner} won. ${r.reason}.`}
                        className={cn('h-7 min-w-7 rounded border-2 px-1 font-mono text-xs font-semibold transition-transform', r.number === 13 && 'ml-3', active ? 'scale-110 text-card' : 'bg-card hover:scale-105')}
                        style={{ borderColor: SIDE_COLOR[side], background: active ? SIDE_COLOR[side] : undefined, color: active ? undefined : SIDE_COLOR[side] }}>
                        {r.number}
                    </button>
                );
            })}
        </div>
    );
}
