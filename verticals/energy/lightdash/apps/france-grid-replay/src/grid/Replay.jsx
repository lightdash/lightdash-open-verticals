import { useCallback, useEffect, useRef, useState } from 'react';
import { Pause, Play, SkipBack, SkipForward } from 'lucide-react';
import { useDay } from './useDayData';
import { clampIndex, defaultIndex, indexForSlot } from './slots';
import { GridMap } from './GridMap';
import { Timeline } from './Timeline';
import { RegionCard } from './RegionCard';
import { Moments } from './Moments';
import { dayInWords, percent, power } from './format';
import { FLOW_IN, FLOW_OUT } from './constants';

const SPEEDS = [{ label: '1x', ms: 420 }, { label: '2x', ms: 210 }, { label: '4x', ms: 105 }];

function Headline({ row }) {
    const sending = row.netImport < 0;
    return (
        <p className="text-base leading-relaxed text-[#c9d2ea]">
            France is using <strong className="grid-strong">{power(row.demand)}</strong>.{' '}
            {Math.abs(row.netImport) < 20 ? 'It is in balance with its neighbours. ' : (
                <>It is {sending ? 'sending' : 'bringing in'}{' '}
                    <strong className="grid-strong" style={{ color: sending ? FLOW_OUT : FLOW_IN }}>{power(row.netImport)}</strong>{' '}
                    {sending ? 'to' : 'from'} its neighbours.{' '}
                </>
            )}
            <strong className="grid-strong">{percent(row.lowCarbonShare)}</strong> of its power is low carbon, at{' '}
            <strong className="grid-strong">{Math.round(row.co2)} g</strong> of CO2 per kWh.
        </p>
    );
}

// One day of the grid, played half hour by half hour.
export function Replay({ day: chosenDay, startSlot, region, onRegion, onSlot, onJump, shapes, simplified }) {
    const data = useDay(chosenDay);
    const { rows } = data;
    const day = data.day;
    const [index, setIndex] = useState(null);
    const [playing, setPlaying] = useState(false);
    const [speed, setSpeed] = useState(0);
    const placed = useRef(false);

    // Open on the half hour in the link when there is one, otherwise on 18:00.
    useEffect(() => {
        if (placed.current || !rows.length) return;
        placed.current = true;
        setIndex(startSlot == null ? defaultIndex(rows) : indexForSlot(startSlot, rows));
    }, [rows, startSlot]);

    const at = clampIndex(index ?? 0, rows);
    const row = rows[at];

    useEffect(() => {
        if (!playing || !rows.length) return undefined;
        const timer = setInterval(() => {
            setIndex((i) => {
                const next = clampIndex((i ?? 0) + 1, rows);
                if (next === (i ?? 0)) setPlaying(false);
                return next;
            });
        }, SPEEDS[speed].ms);
        return () => clearInterval(timer);
    }, [playing, speed, rows]);

    // The link only follows the replay when it rests, so playing does not rewrite it ten times a second.
    useEffect(() => {
        if (!playing && row && placed.current) onSlot(row.slot);
    }, [playing, row, onSlot]);

    const step = useCallback((by) => { setPlaying(false); setIndex((i) => clampIndex((i ?? 0) + by, rows)); }, [rows]);
    const toggle = useCallback(() => {
        if (!playing && at >= rows.length - 1) setIndex(0);
        setPlaying((p) => !p);
    }, [playing, at, rows.length]);

    useEffect(() => {
        const onKey = (event) => {
            if (['INPUT', 'TEXTAREA', 'SELECT'].includes(event.target.tagName)) return;
            if (event.code === 'Space') { event.preventDefault(); toggle(); }
            if (event.code === 'ArrowRight') step(1);
            if (event.code === 'ArrowLeft') step(-1);
        };
        window.addEventListener('keydown', onKey);
        return () => window.removeEventListener('keydown', onKey);
    }, [toggle, step]);

    if (data.error) return <p role="alert" className="grid-panel text-sm text-[#f2664b]">Could not load {day ? dayInWords(day) : 'the latest day'}: {data.error.message}</p>;
    if (!row) {
        return (
            <div className="grid-panel flex h-[60vh] items-center justify-center text-sm text-[#9ba6c2]">
                {data.loading ? `Loading ${day ? dayInWords(day) : 'the latest day'}…` : `RTE has no data for ${dayInWords(day)}.`}
            </div>
        );
    }

    const regions = data.regionsBySlot.get(row.slot);
    const selected = region && regions?.has(region) ? region : null;

    return (
        <div className="space-y-4">
            <div className="grid gap-4 lg:grid-cols-[minmax(0,1.55fr)_minmax(320px,1fr)]">
                <div className="grid-panel !p-2">
                    <GridMap
                        regions={regions} flows={data.flowsBySlot.get(row.slot)} scale={data.scale}
                        shapes={shapes} simplified={simplified} selected={selected}
                        onSelect={(code) => onRegion(code === selected ? null : code)} lineage={data.results.regional.lineage}
                    />
                    <div className="flex flex-wrap gap-x-5 gap-y-1 px-3 pb-2 text-xs text-[#9ba6c2]">
                        <span>Ring: what the region is generating, by source</span>
                        <span><i className="grid-dot" style={{ background: FLOW_OUT }} /> sending power out</span>
                        <span><i className="grid-dot" style={{ background: FLOW_IN }} /> bringing power in</span>
                    </div>
                </div>
                <div className="space-y-4">
                    <section className="grid-panel space-y-2">
                        <p className="text-sm text-[#9ba6c2]">{dayInWords(day)}</p>
                        <p className="grid-clock">{row.local_time}</p>
                        <Headline row={row} />
                    </section>
                    <RegionCard day={day} row={row} region={selected ? regions.get(selected) : null} code={selected} results={data.results} onClear={() => onRegion(null)} />
                    <Moments current={{ day, slot: row.slot, time: row.local_time, region: selected }} onJump={onJump} />
                </div>
            </div>

            <section className="grid-panel space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                    <button type="button" className="grid-button grid-button-hot" onClick={toggle} aria-label={playing ? 'Pause' : 'Play'}>
                        {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
                        {playing ? 'Pause' : 'Play the day'}
                    </button>
                    <button type="button" className="grid-button" onClick={() => step(-1)} aria-label="Back half an hour"><SkipBack className="h-4 w-4" /></button>
                    <button type="button" className="grid-button" onClick={() => step(1)} aria-label="Forward half an hour"><SkipForward className="h-4 w-4" /></button>
                    <button type="button" className="grid-button grid-num" onClick={() => setSpeed((s) => (s + 1) % SPEEDS.length)} aria-label="Change speed">{SPEEDS[speed].label}</button>
                    <span className="ml-auto text-xs text-[#9ba6c2]">Dashed line: demand. Band underneath: CO2 per kWh, from the day's cleanest half hour (mint) to its dirtiest (orange). Space bar plays, arrow keys step.</span>
                </div>
                <Timeline
                    rows={rows} index={at} lineage={data.results.national.lineage}
                    onScrub={(i) => { setPlaying(false); setIndex(clampIndex(i, rows)); }}
                    onScrubEnd={(i) => setIndex(clampIndex(i, rows))}
                />
            </section>
        </div>
    );
}
