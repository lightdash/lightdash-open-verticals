import { Pause, Play, RotateCcw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { SIDE_COLOR, clock } from '@/lib/replay';
import { cn } from '@/lib/utils';

const SPEEDS = [1, 2, 4, 8];

/** Play, pause, speed and a scrubber with a mark for every kill and the bomb plant. */
export function Transport({ playback, duration, kills, bomb }) {
    const { time, playing, speed, setSpeed, toggle, seek } = playback;
    const at = (t) => `${Math.min(100, (t / (duration || 1)) * 100)}%`;
    return (
        <div className="rounded-lg border bg-card p-3">
            <div className="flex items-center gap-3">
                <Button size="icon" onClick={toggle} aria-label={playing ? 'Pause' : 'Play'}>{playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}</Button>
                <Button size="icon" variant="outline" onClick={() => seek(0)} aria-label="Back to the start"><RotateCcw className="h-4 w-4" /></Button>
                <span className="font-mono text-sm tabular-nums">{clock(time)} <span className="text-muted-foreground">/ {clock(duration)}</span></span>
                <div className="ml-auto flex items-center gap-1" role="group" aria-label="Speed">
                    {SPEEDS.map((s) => (
                        <button key={s} type="button" onClick={() => setSpeed(s)}
                            className={cn('rounded px-2 py-1 font-mono text-xs', s === speed ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-muted')}>{s}×</button>
                    ))}
                </div>
            </div>
            <div className="relative mt-3 h-8">
                <div className="absolute inset-x-0 top-0 h-3">
                    {kills.map((k, i) => (
                        <button key={i} type="button" title={`${clock(k.t)}: Player ${k.attacker} kills Player ${k.victim}`} onClick={() => seek(Math.max(0, k.t - 1))}
                            className="absolute top-0 h-3 w-1 -translate-x-1/2 rounded-sm" style={{ left: at(k.t), background: SIDE_COLOR[k.attackerSide] }} />
                    ))}
                    {bomb && <span title={`${clock(bomb.t)}: bomb planted`} className="absolute top-0 h-3 w-3 -translate-x-1/2 rotate-45" style={{ left: at(bomb.t), background: 'var(--bomb)' }} />}
                </div>
                <input type="range" min={0} max={duration || 1} step={0.1} value={time} onChange={(e) => seek(Number(e.target.value))}
                    aria-label="Time in the round" className="absolute inset-x-0 bottom-0 w-full accent-[var(--primary)]" />
            </div>
        </div>
    );
}
