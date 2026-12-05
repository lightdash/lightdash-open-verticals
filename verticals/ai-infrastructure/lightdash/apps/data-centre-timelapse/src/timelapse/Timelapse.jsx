import { useEffect, useMemo, useRef, useState } from 'react';
import { useAppState } from '@lightdash/query-sdk';
import { useTimeline } from './useTimeline';
import { WorldMap } from './WorldMap';
import { SiteCard } from './SiteCard';
import { Scrubber } from './Scrubber';
import { clampIndex, frame, homes, missingNote, power, quarterLabel } from './logic';

export const STEP_MS = 650;

/** A number that glides to each new value over `ms`, so the clock counts up instead of jumping. */
function useGlide(value, ms) {
    const [shown, setShown] = useState(value);
    const from = useRef(value);
    useEffect(() => {
        const start = performance.now();
        const a = from.current;
        if (a === value || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) { from.current = value; setShown(value); return undefined; }
        let frame;
        const tick = (now) => {
            const t = Math.min(1, (now - start) / ms);
            const v = a + (value - a) * t;
            from.current = v;
            setShown(v);
            if (t < 1) frame = requestAnimationFrame(tick);
        };
        frame = requestAnimationFrame(tick);
        return () => cancelAnimationFrame(frame);
    }, [value, ms]);
    return shown;
}

export function Timelapse() {
    const { timeline, loading, error, lineage } = useTimeline();
    const [savedQuarter, setSavedQuarter] = useAppState('quarter', null, { scope: 'url' });
    const [savedSite, setSavedSite] = useAppState('site', null, { scope: 'url' });
    const [view, setView] = useAppState('view', 'world', { scope: 'url' });
    const [index, setIndex] = useState(null);
    const [playing, setPlaying] = useState(false);

    const quarters = timeline?.quarters ?? [];
    const last = quarters.length - 1;

    useEffect(() => {
        if (!timeline || index !== null) return;
        setIndex(clampIndex(quarters.indexOf(savedQuarter), quarters.length, timeline.today));
    }, [timeline, savedQuarter, index, quarters]);

    useEffect(() => {
        if (!playing) return undefined;
        const timer = setInterval(() => {
            setIndex((i) => {
                if (i >= last) { setPlaying(false); return i; }
                return i + 1;
            });
        }, STEP_MS);
        return () => clearInterval(timer);
    }, [playing, last]);

    useEffect(() => {
        if (!playing && index !== null && quarters[index] && quarters[index] !== savedQuarter) setSavedQuarter(quarters[index]);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [playing, index]);

    const sites = useMemo(() => (timeline && index !== null ? frame(timeline, index) : []), [timeline, index]);
    const shownPower = useGlide(timeline && index !== null ? timeline.totals[index].power : 0, playing ? STEP_MS : 400);
    const selected = useMemo(() => timeline?.sites.find((s) => s.name === savedSite) ?? null, [timeline, savedSite]);

    if (error) return <p className="tl-message">The data did not load: {error.message}</p>;
    if (loading || !timeline || index === null) return <p className="tl-message tl-loading">Bringing the satellites online…</p>;

    const quarter = quarters[index];
    const total = timeline.totals[index];
    const isPlan = index > timeline.today;
    const togglePlay = () => {
        if (playing) { setPlaying(false); return; }
        if (index >= last) setIndex(0);
        setPlaying(true);
    };
    const pick = (i) => { setPlaying(false); setIndex(i); };

    return (
        <div className={`tl-body ${playing ? 'is-playing' : ''}`} style={{ '--tl-step': `${STEP_MS}ms` }} {...lineage}>
            <WorldMap sites={sites} view={view === 'us' ? 'us' : 'world'} selected={selected?.name ?? null}
                onSelect={(name) => setSavedSite(name === savedSite ? null : name)} quarter={quarter} />

            <header className="tl-head">
                <p className="tl-kicker">The world's largest AI data centres, from orbit</p>
                <h1>Data centre timelapse</h1>
                <p className="tl-lede">
                    Epoch AI tracks each site from satellite images, permits and company statements. Press play to watch them
                    switch on and grow, then run on into the plans to 2030. Click a site for its story.
                </p>
            </header>

            <div className="tl-clock" aria-live="polite">
                <p className={`tl-clock-state ${isPlan ? 'is-plan' : ''}`}>{isPlan ? 'Planned' : index === timeline.today ? 'Now' : 'Built'}</p>
                <p className="tl-clock-quarter">{quarterLabel(quarter)}</p>
                <p className="tl-clock-power">{power(shownPower)}</p>
                <p className="tl-clock-sub">
                    {isPlan ? 'planned at' : 'drawn by'} {total.running} {total.running === 1 ? 'site' : 'sites'}, about the power used by {homes(total.power)} US homes
                </p>
            </div>

            <div className="tl-views" role="group" aria-label="Map view">
                <button type="button" className={view !== 'us' ? 'is-on' : ''} onClick={() => setView('world')}>World</button>
                <button type="button" className={view === 'us' ? 'is-on' : ''} onClick={() => setView('us')}>United States</button>
            </div>

            {selected && <SiteCard site={selected} quarters={quarters} index={index} today={timeline.today} onClose={() => setSavedSite(null)} />}

            <div className="tl-foot">
                <Scrubber timeline={timeline} index={index} playing={playing} onPick={pick} onToggle={togglePlay} />
                <div className="tl-legend">
                    <span><i className="tl-dot" /> Drawing power, sized by megawatts</span>
                    <span><i className="tl-ring" /> Planned</span>
                    <span><i className="tl-seed" /> Being built</span>
                    {timeline.missing > 0 && <span className="tl-missing">{missingNote(timeline.missing)}</span>}
                    <span className="tl-credits">
                        Epoch AI, Frontier Data Centers (CC BY 4.0). Locations: US Census Bureau geocoder, © OpenStreetMap contributors.{' '}
                        <span className="tl-ld">Live from the Lightdash semantic layer</span>
                    </span>
                </div>
            </div>
        </div>
    );
}
