import { useMemo } from 'react';
import { query, useLightdash } from '@lightdash/query-sdk';
import { Loader2 } from 'lucide-react';
import { dayLabel } from '@/lib/plugin';
import { clockTime } from '@/lib/plugin';

const stripBase = query('fct_fr_grid_daily')
    .label('Cleanest four hours start, last 90 days')
    .dimensions(['local_date'])
    .metrics(['avg_greenest_four_hours_start_hour'])
    .sorts([{ field: 'local_date', direction: 'desc' }])
    .limit(90);

const W = 1000;
const H = 130;
const PAD = { l: 44, r: 16, t: 10, b: 22 };
const hh = clockTime;

// One mark per day at the hour its cleanest four hours began.
export function CleanWindowStrip({ place, day, onPick, estimate }) {
    const q = useMemo(
        () => stripBase.filters([
            { field: 'region_code', operator: 'equals', value: place },
            { field: 'is_complete_day', operator: 'equals', value: true },
        ]),
        [place],
    );
    const { data, loading, error, lineage } = useLightdash(q);
    const rows = useMemo(
        () => [...data].reverse().filter((r) => r.avg_greenest_four_hours_start_hour != null),
        [data],
    );

    const step = (W - PAD.l - PAD.r) / Math.max(rows.length, 1);
    const x = (i) => PAD.l + step * (i + 0.5);
    const y = (h) => PAD.t + (h / 24) * (H - PAD.t - PAD.b);
    const sel = day?.slice(0, 10);

    return (
        <div className="rounded-3xl bg-card p-4 sm:p-6" {...lineage}>
            <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2 text-xs text-muted-foreground">
                <span>When the cleanest four hours began, last 90 days{estimate ? ' (estimate)' : ''}</span>
                <span>Click a day to load it</span>
            </div>
            {loading ? (
                <div className="flex h-[130px] items-center justify-center"><Loader2 className="h-5 w-5 animate-spin text-muted-foreground" /></div>
            ) : error ? (
                <p className="h-[130px] text-sm text-destructive">{error.message}</p>
            ) : (
                <svg viewBox={`0 0 ${W} ${H}`} className="w-full select-none">
                    <defs>
                        <filter id="markGlow" x="-200%" y="-200%" width="500%" height="500%">
                            <feGaussianBlur stdDeviation="3" />
                        </filter>
                    </defs>
                    <rect x={PAD.l} y={y(8)} width={W - PAD.l - PAD.r} height={y(18) - y(8)} rx="6"
                        fill="var(--source-solar)" fillOpacity="0.07" />
                    <text x={W - PAD.r - 6} y={y(8) + 13} textAnchor="end" fontSize="11" fill="var(--source-solar)" fillOpacity="0.8">midday sun</text>
                    <text x={W - PAD.r - 6} y={y(2) + 4} textAnchor="end" fontSize="11" fill="var(--muted-foreground)">night</text>
                    {[0, 6, 12, 18, 24].map((h) => (
                        <g key={h}>
                            <line x1={PAD.l} x2={W - PAD.r} y1={y(h)} y2={y(h)} stroke="var(--border)" strokeDasharray="2 6" />
                            <text x={PAD.l - 8} y={y(h) + 4} textAnchor="end" fontSize="11" fill="var(--muted-foreground)" className="numeric">{hh(h)}</text>
                        </g>
                    ))}
                    {rows.map((r, i) => {
                        const d = String(r.local_date);
                        const h = Number(r.avg_greenest_four_hours_start_hour);
                        const on = d.slice(0, 10) === sel;
                        const color = on ? 'var(--primary)' : 'var(--co2-clean)';
                        return (
                            <g key={d} tabIndex={0} role="button" aria-label={`${dayLabel(d)}, cleanest from ${hh(h)}`}
                                onClick={() => onPick(d)}
                                onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onPick(d); } }}
                                style={{ cursor: 'pointer', outline: 'none' }}>
                                <title>{`${dayLabel(d)}: cleanest four hours from ${hh(h)}`}</title>
                                <rect x={x(i) - step / 2} y={PAD.t} width={step} height={H - PAD.t - PAD.b} fill="transparent" />
                                {on && <line x1={x(i)} x2={x(i)} y1={PAD.t} y2={H - PAD.b} stroke="var(--primary)" strokeOpacity="0.35" />}
                                <circle cx={x(i)} cy={y(h)} r={on ? 7 : 4} fill={color} filter="url(#markGlow)" opacity="0.7" />
                                <circle cx={x(i)} cy={y(h)} r={on ? 4.5 : 2.5} fill={color} />
                            </g>
                        );
                    })}
                    {rows.length > 0 && (
                        <>
                            <text x={x(0)} y={H - 4} fontSize="11" fill="var(--muted-foreground)">{dayLabel(String(rows[0].local_date))}</text>
                            <text x={x(rows.length - 1)} y={H - 4} textAnchor="end" fontSize="11" fill="var(--muted-foreground)">{dayLabel(String(rows[rows.length - 1].local_date))}</text>
                        </>
                    )}
                </svg>
            )}
        </div>
    );
}
