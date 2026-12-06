import { useEffect, useMemo, useRef, useState } from 'react';
import { useAppState } from '@lightdash/query-sdk';
import { useYears } from './useYears';
import { Stage } from './Stage';
import { Years } from './Years';
import { blend, flowFor, money, orderFor, story } from './logic';

const STEP_MS = 1400;
const TWEEN_MS = 800;
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
// Below this width three columns and their labels do not fit side by side, so the flow is drawn in two steps.
const NARROW = '(max-width: 1000px)';

function useNarrow() {
    const get = () => typeof window !== 'undefined' && window.matchMedia(NARROW).matches;
    const [narrow, setNarrow] = useState(get);
    useEffect(() => {
        const mq = window.matchMedia(NARROW);
        const on = () => setNarrow(mq.matches);
        mq.addEventListener('change', on);
        return () => mq.removeEventListener('change', on);
    }, []);
    return narrow;
}

export function Flow() {
    const { years, loading, error, lineage } = useYears();
    const [savedYear, setSavedYear] = useAppState('year', null, { scope: 'url' });
    const [picked, setPicked] = useAppState('follow', null, { scope: 'url' });
    const [index, setIndex] = useState(null);
    const [playing, setPlaying] = useState(false);
    const [shown, setShown] = useState(null);
    const fromRef = useRef(null);
    const narrow = useNarrow();

    const flows = useMemo(() => years.map((y) => flowFor(y)), [years]);
    const last = years.length - 1;
    const year = index === null ? null : years[index];
    const target = index === null ? null : flows[index];
    const order = useMemo(() => (target ? orderFor(target) : new Map()), [target]);

    // Start on the year in the link, or the newest complete one.
    useEffect(() => {
        if (!years.length || index !== null) return;
        const fromUrl = years.findIndex((y) => y.year === Number(savedYear));
        setIndex(fromUrl >= 0 ? fromUrl : last);
    }, [years, savedYear, index, last]);

    useEffect(() => {
        if (!target) return undefined;
        const from = fromRef.current ?? target;
        const start = performance.now();
        let frame;
        const tick = (now) => {
            const t = Math.min(1, (now - start) / TWEEN_MS);
            const f = blend(from, target, ease(t));
            fromRef.current = f;
            setShown(f);
            if (t < 1) frame = requestAnimationFrame(tick);
        };
        frame = requestAnimationFrame(tick);
        return () => cancelAnimationFrame(frame);
    }, [target]);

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
        if (!playing && year && year.year !== Number(savedYear)) setSavedYear(year.year);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [playing, year]);

    // A followed agency or firm that is not in this year's chart is let go.
    const pickedHere = picked && target?.links.some((l) => l.source === picked || l.target === picked) ? picked : null;

    const togglePlay = () => {
        if (playing) { setPlaying(false); return; }
        if (index >= last) setIndex(0);
        setPlaying(true);
    };
    const pickYear = (i) => { setPlaying(false); setIndex(i); };

    if (error) return <p className="wb-message">The data did not load: {error.message}</p>;
    if (loading || !year || !shown) return <p className="wb-message wb-loading">Adding up the bill…</p>;

    const before = index > 0 ? years[index - 1] : null;
    const change = before ? Math.round((100 * (year.total - before.total)) / before.total) : null;
    return (
        <div className="wb-body" {...lineage}>
            <div className="wb-title-row">
                <div className="wb-headline">
                    <p className="wb-kicker">The client: the US federal government</p>
                    <h1>Who buys from whom</h1>
                    <p className="wb-lede">
                        {story(year, pickedHere)}{' '}
                        <span className="wb-hint">{pickedHere ? 'Click it again, or anywhere in the flow, to see everything.' : 'Click any agency, industry or firm to follow its money.'}</span>
                    </p>
                </div>
                <div className="wb-total" aria-live="polite">
                    <span className="wb-total-label">Fiscal {year.year} consulting bill</span>
                    <span className="wb-total-value">{money(year.total)}</span>
                    {change !== null && (
                        <span className="wb-total-change">
                            {change < 0 ? '▼' : '▲'} {Math.abs(change)}% on fiscal {before.year}
                        </span>
                    )}
                </div>
            </div>
            {narrow ? (
                <>
                    <Stage flow={shown} target={target} order={order} picked={pickedHere} onPick={setPicked} columns={[0, 1]} narrow />
                    <Stage flow={shown} target={target} order={order} picked={pickedHere} onPick={setPicked} columns={[1, 2]} narrow />
                </>
            ) : (
                <Stage flow={shown} target={target} order={order} picked={pickedHere} onPick={setPicked} />
            )}
            <Years years={years} index={index} playing={playing} onPick={pickYear} onToggle={togglePlay} />
        </div>
    );
}
