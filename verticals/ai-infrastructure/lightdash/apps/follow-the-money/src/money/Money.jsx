import { useEffect, useMemo, useRef, useState } from 'react';
import { useAppState } from '@lightdash/query-sdk';
import { useFlows } from './useFlows';
import { Stage } from './Stage';
import { Scrubber } from './Scrubber';
import { billions, blend, chipsOfCloud, clampIndex, coverageNote, largestColumn } from './logic';

const STEP_MS = 1500;
const TWEEN_MS = 950;
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);

export function Money() {
    const { flows, filed, loading, error, lineage } = useFlows();
    const [savedQuarter, setSavedQuarter] = useAppState('quarter', null, { scope: 'url' });
    const [index, setIndex] = useState(null);
    const [playing, setPlaying] = useState(false);
    const [shown, setShown] = useState(null); // the flow on screen, part way between quarters while animating
    const fromRef = useRef(null);

    const scale = useMemo(() => largestColumn(flows), [flows]);
    const last = flows.length - 1;
    const current = index === null ? null : flows[index];

    // Start on the quarter in the link, or the newest one.
    useEffect(() => {
        if (!flows.length || index !== null) return;
        const fromUrl = flows.findIndex((f) => f.quarter === savedQuarter);
        setIndex(clampIndex(fromUrl, flows.length, last));
    }, [flows, savedQuarter, index, last]);

    // Ease from what is on screen to the chosen quarter.
    useEffect(() => {
        if (!current) return undefined;
        const from = fromRef.current ?? current;
        const start = performance.now();
        let frame;
        const tick = (now) => {
            const t = Math.min(1, (now - start) / TWEEN_MS);
            const f = blend(from, current, ease(t));
            fromRef.current = f;
            setShown(f);
            if (t < 1) frame = requestAnimationFrame(tick);
        };
        frame = requestAnimationFrame(tick);
        return () => cancelAnimationFrame(frame);
    }, [current]);

    // Play: one quarter every STEP_MS, stopping on the newest.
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
        if (!playing && current && current.quarter !== savedQuarter) setSavedQuarter(current.quarter);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [playing, current]);

    const togglePlay = () => {
        if (playing) { setPlaying(false); return; }
        if (index >= last) {
            fromRef.current = null;
            setIndex(0);
        }
        setPlaying(true);
    };
    const pick = (i) => { setPlaying(false); setIndex(i); };

    if (error) return <p className="fm-message">The data did not load: {error.message}</p>;
    if (loading || !current || !shown) return <p className="fm-message fm-loading">Following the money…</p>;

    const share = current.cloudTotal > 0 ? Math.round((100 * chipsOfCloud(current)) / current.cloudTotal) : 0;
    return (
        <div className="fm-body" {...lineage}>
            <div className="fm-title-row">
                <div className="fm-headline">
                    <p className="fm-kicker">AI infrastructure, quarter by quarter</p>
                    <h1>Follow the money</h1>
                    <p className="fm-lede">
                        In <strong>{current.label}</strong> the six cloud companies spent{' '}
                        <strong className="fm-gold">{billions(current.cloudTotal)}</strong> on buildings and equipment. By Epoch AI's
                        estimate, about <strong className="fm-gold">{share}%</strong> of it went on AI chips.
                        {current.taiwan && (
                            <> The same quarter TSMC took in <strong>{billions(current.taiwan.TSMC)}</strong>.</>
                        )}
                    </p>
                </div>
                <div className="fm-clock" aria-live="polite">
                    <span className="fm-clock-year">{current.label.slice(0, 4)}</span>
                    <span className="fm-clock-q">{current.label.slice(5)}</span>
                </div>
            </div>
            <Stage flow={shown} target={current} scale={scale} playing={playing} />
            <Scrubber flows={flows} index={index} playing={playing} onPick={pick} onToggle={togglePlay} />
            <p className="fm-note">
                {current.splitFrom
                    ? `Epoch AI is still counting who bought the chips in ${current.label}, so they are split between buyers as in ${flows.find((f) => f.quarter === current.splitFrom)?.label ?? 'the latest counted quarter'}. `
                    : ''}
                {coverageNote(flows, filed)}
            </p>
        </div>
    );
}
