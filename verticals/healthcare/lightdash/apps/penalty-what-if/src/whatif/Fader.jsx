import { useRef } from 'react';
import { clamp, conditionTerm, faderRange } from './logic';

const TRACK = 330; // px, the fader's travel

/**
 * One channel of the desk: a vertical fader for a condition's excess readmission ratio. The band above the peer
 * median is where the condition starts to cost the hospital; the small notch is CMS's actual figure.
 */
export function Fader({ condition, actual, onChange }) {
    const trackRef = useRef(null);
    const measured = condition.enoughCases && actual.ratio !== null && condition.median !== null;

    if (!measured) {
        return (
            <div className="wi-strip wi-strip-off">
                <header className="wi-strip-head">
                    <h3>{condition.short}</h3>
                    <p>{condition.cases ? `${condition.cases} cases` : 'No cases'}</p>
                    <p>&nbsp;</p>
                    <p>&nbsp;</p>
                </header>
                <div className="wi-track wi-track-off" style={{ height: TRACK }} />
                <footer className="wi-strip-foot">
                    <p className="wi-off-note">
                        {condition.cases ? 'Fewer than 25 cases' : 'Not treated here'}, so CMS leaves it out.
                    </p>
                </footer>
            </div>
        );
    }

    const { min, max } = faderRange(actual);
    const y = (v) => TRACK - ((clamp(v, min, max) - min) / (max - min)) * TRACK;
    const value = condition.ratio;
    const term = conditionTerm(condition);

    const setFromPointer = (event) => {
        const rect = trackRef.current.getBoundingClientRect();
        const share = 1 - clamp((event.clientY - rect.top) / rect.height, 0, 1);
        onChange(Math.round((min + share * (max - min)) * 1000) / 1000);
    };
    const onPointerDown = (event) => {
        event.preventDefault();
        event.currentTarget.setPointerCapture(event.pointerId);
        setFromPointer(event);
    };
    const onPointerMove = (event) => {
        if (event.currentTarget.hasPointerCapture(event.pointerId)) setFromPointer(event);
    };
    const onKeyDown = (event) => {
        const steps = { ArrowUp: 0.005, ArrowRight: 0.005, ArrowDown: -0.005, ArrowLeft: -0.005, PageUp: 0.05, PageDown: -0.05 };
        if (event.key in steps) {
            event.preventDefault();
            onChange(Math.round(clamp(value + steps[event.key], min, max) * 1000) / 1000);
        } else if (event.key === 'Home') { event.preventDefault(); onChange(min); }
        else if (event.key === 'End') { event.preventDefault(); onChange(max); }
    };

    const moved = Math.abs(value - actual.ratio) > 0.0005;
    return (
        <div className={`wi-strip${term.counted ? ' wi-strip-hot' : ''}`}>
            <header className="wi-strip-head">
                <h3>{condition.short}</h3>
                <p>{condition.cases.toLocaleString('en-US')} cases</p>
                <p>{(condition.share * 100).toFixed(1)}% of payments</p>
                <p className="wi-head-median">Peer median {condition.median.toFixed(3)}</p>
            </header>
            <div
                ref={trackRef}
                className="wi-track"
                style={{ height: TRACK }}
                role="slider"
                tabIndex={0}
                aria-label={`${condition.name}: excess readmission ratio`}
                aria-valuemin={min}
                aria-valuemax={max}
                aria-valuenow={value}
                aria-valuetext={`${value.toFixed(3)}, peer median ${condition.median.toFixed(3)}`}
                onPointerDown={onPointerDown}
                onPointerMove={onPointerMove}
                onKeyDown={onKeyDown}
                onDoubleClick={() => onChange(actual.ratio)}
            >
                <div className="wi-zone" style={{ height: y(condition.median) }} />
                <div className="wi-rail" />
                {[0.8, 1.0, 1.2, 1.4].filter((t) => t > min && t < max).map((t) => (
                    <div key={t} className="wi-tick" style={{ top: y(t) }}><span>{t.toFixed(1)}</span></div>
                ))}
                <div className="wi-median" style={{ top: y(condition.median) }} />
                <div className="wi-actual" style={{ top: y(actual.ratio) }} title={`CMS's figure: ${actual.ratio.toFixed(3)}`}>
                    <span>{moved ? `CMS ${actual.ratio.toFixed(3)}` : ''}</span>
                </div>
                <div className="wi-knob" style={{ top: y(value) }} />
            </div>
            <footer className="wi-strip-foot">
                <p className="wi-value">{value.toFixed(3)}</p>
                <p className={term.counted ? 'wi-adds wi-adds-hot' : 'wi-adds'}>
                    {term.counted ? `adds ${(term.contribution * 100).toFixed(2)}%` : 'adds nothing'}
                </p>
            </footer>
        </div>
    );
}
