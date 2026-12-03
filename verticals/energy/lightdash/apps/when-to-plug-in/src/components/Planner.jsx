import { useEffect, useMemo, useRef, useState } from 'react';
import { query, useLightdash } from '@lightdash/query-sdk';
import { Loader2, Sparkles } from 'lucide-react';
import { DayCurve } from './DayCurve';
import { CleanWindowStrip } from './CleanWindowStrip';
import { FRANCE, runGrams, baselineGrams, clockTime, cleanestStart, maxStart, slotsFor, formatGrams } from '@/lib/plugin';

const franceBase = query('fct_fr_grid')
    .label('France CO2 through the day')
    .dimensions(['slot', 'local_time'])
    .metrics(['avg_co2_g_per_kwh'])
    .sorts([{ field: 'slot', direction: 'asc' }])
    .limit(60);

const regionBase = query('fct_fr_grid_regional')
    .label('Region CO2 estimate through the day')
    .dimensions(['slot', 'local_time'])
    .metrics(['avg_co2_g_per_kwh_estimate'])
    .sorts([{ field: 'slot', direction: 'asc' }])
    .limit(60);

const dailyBase = query('fct_fr_grid_daily')
    .label('Day summary: CO2 at 18:00 and cleanest four hours')
    .metrics(['avg_co2_at_18h', 'avg_greenest_four_hours_start_hour'])
    .limit(1);

export function Planner({ place, day, appliance, onPickDay }) {
    const isFR = place === FRANCE;
    const date = day.slice(0, 10);
    const curveQ = useMemo(() => {
        const dateF = { field: 'local_date', operator: 'equals', value: date };
        return isFR
            ? franceBase.filters([dateF])
            : regionBase.filters([dateF, { field: 'region_code', operator: 'equals', value: place }]);
    }, [isFR, place, date]);
    const dailyQ = useMemo(
        () => dailyBase.filters([
            { field: 'local_date', operator: 'equals', value: date },
            { field: 'region_code', operator: 'equals', value: place },
        ]),
        [place, date],
    );
    const curve = useLightdash(curveQ);
    const daily = useLightdash(dailyQ);
    const metric = isFR ? 'avg_co2_g_per_kwh' : 'avg_co2_g_per_kwh_estimate';

    const points = useMemo(
        () => curve.data
            .filter((r) => r[metric] != null)
            .map((r) => ({ slot: r.slot, time: r.local_time, co2: Number(r[metric]) })),
        [curve.data, metric],
    );

    const [pos, setPos] = useState(0);
    const anim = useRef(null);
    const last = maxStart(points, appliance);
    const start = Math.min(last, Math.max(0, Math.round(pos)));

    // Start each new day or appliance at 18:00, the usual plug-in time.
    useEffect(() => {
        const i = points.findIndex((p) => p.time === '18:00');
        setPos(Math.min(last, i >= 0 ? i : 0));
    }, [points, last]);

    const move = (s) => {
        cancelAnimationFrame(anim.current);
        setPos(s);
    };
    const findCleanest = () => {
        cancelAnimationFrame(anim.current);
        const from = pos;
        const to = cleanestStart(points, appliance);
        const t0 = performance.now();
        const dur = 500 + Math.abs(to - from) * 25;
        const tick = (now) => {
            const k = Math.min(1, (now - t0) / dur);
            const e = 1 - Math.pow(1 - k, 3);
            setPos(k < 1 ? from + (to - from) * e : to);
            if (k < 1) anim.current = requestAnimationFrame(tick);
        };
        anim.current = requestAnimationFrame(tick);
    };
    useEffect(() => () => cancelAnimationFrame(anim.current), []);

    const i18 = points.findIndex((p) => p.time === '18:00');
    const n = slotsFor(appliance);
    const g = runGrams(points, start, appliance);
    const g18 = baselineGrams(points, i18, appliance);
    const full18 = i18 >= 0 && i18 + n <= points.length;
    const pct = g18 ? Math.round(((g18 - g) / g18) * 100) : null;
    const startTime = points[start]?.time;
    const est = isFR ? '' : ' (estimate)';
    const d = daily.data[0];
    const verb = appliance.id.startsWith('ev') ? 'Charging' : 'Running it';

    return (
        <div className="flex flex-col gap-6" {...curve.lineage}>
            <div className="rounded-3xl bg-card p-4 sm:p-6 shadow-[0_0_60px_-20px_color-mix(in_srgb,var(--co2-clean)_35%,transparent)]">
                <div className="mb-2 flex items-baseline justify-between text-xs text-muted-foreground">
                    <span>g CO2 per kWh{est}</span>
                    <span>Drag the block or use the arrow keys</span>
                </div>
                {curve.loading ? (
                    <div className="flex h-[300px] items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
                ) : curve.error ? (
                    <p className="h-[300px] text-sm text-destructive">Could not load this day. {curve.error.message}</p>
                ) : points.length < n ? (
                    <p className="flex h-[300px] items-center justify-center text-sm text-muted-foreground">Not enough half hours on this day for this run.</p>
                ) : (
                    <DayCurve points={points} appliance={appliance} pos={Math.min(pos, last)} onMove={move} estimate={!isFR} />
                )}
            </div>

            {!curve.loading && points.length >= n && (
                <div className="flex flex-col gap-6 sm:flex-row sm:items-end sm:justify-between">
                    <div>
                        {pct != null ? (
                            <>
                                <div className="text-sm text-muted-foreground">
                                    {pct >= 0 ? 'CO2 saved against 18:00' : 'More CO2 than 18:00'}{est}
                                </div>
                                <div
                                    className="numeric text-8xl font-semibold leading-none tracking-tight sm:text-9xl"
                                    style={{
                                        color: pct >= 0 ? 'var(--co2-clean)' : 'var(--co2-dirty)',
                                        textShadow: `0 0 40px color-mix(in srgb, ${pct >= 0 ? 'var(--co2-clean)' : 'var(--co2-dirty)'} 45%, transparent)`,
                                    }}
                                >
                                    {Math.abs(pct)}%
                                </div>
                                <p className="mt-4 max-w-xl text-lg text-foreground">
                                    {startTime === '18:00'
                                        ? `This is the 18:00 start. Drag the block or find the cleanest window to compare.`
                                        : pct > 0
                                          ? `${verb} from ${startTime} saves ${pct}% of the CO2 of plugging in at 18:00.`
                                          : pct < 0
                                            ? `${verb} from ${startTime} is worse than 18:00. It causes ${-pct}% more CO2.`
                                            : `${verb} from ${startTime} causes the same CO2 as plugging in at 18:00.`}
                                </p>
                            </>
                        ) : (
                            <p className="max-w-xl text-lg">This day has no 18:00 half hour to compare against.</p>
                        )}
                        <p className="mt-2 text-sm text-muted-foreground">
                            From {startTime}: <span className="numeric text-foreground">{formatGrams(g)}</span> CO2{est}.
                            {g18 != null && start !== i18 && <> From 18:00: <span className="numeric text-foreground">{formatGrams(g18)}</span>{!full18 && ' (worked out from the hours before midnight, scaled to the whole run)'}.</>}
                        </p>
                        {d && (
                            <p className="mt-1 text-xs text-muted-foreground" {...daily.lineage}>
                                {d.avg_co2_at_18h != null && <>At 18:00 the grid ran at <span className="numeric">{Math.round(d.avg_co2_at_18h)}</span> g CO2 per kWh{est}.</>}
                                {d.avg_greenest_four_hours_start_hour != null && <> The cleanest four hours began at <span className="numeric">{clockTime(d.avg_greenest_four_hours_start_hour)}</span>.</>}
                            </p>
                        )}
                    </div>
                    <button onClick={findCleanest}
                        className="inline-flex items-center gap-2 self-start rounded-full bg-primary px-5 py-3 text-sm font-medium text-primary-foreground shadow-[0_0_28px_color-mix(in_srgb,var(--primary)_55%,transparent)] transition hover:brightness-110 sm:self-auto">
                        <Sparkles className="h-4 w-4" /> Find the cleanest window
                    </button>
                </div>
            )}

            {/* The 90-day strip sits under the readout, so the answer stays next to the curve it describes. */}
            <CleanWindowStrip place={place} day={day} onPick={onPickDay} estimate={!isFR} />
        </div>
    );
}
