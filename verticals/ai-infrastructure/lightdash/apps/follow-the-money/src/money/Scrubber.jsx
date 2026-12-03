import { billions } from './logic';

/** Play button and a quarter-by-quarter track, with the cloud companies' spending drawn behind it. */
export function Scrubber({ flows, index, playing, onPick, onToggle }) {
    const max = Math.max(...flows.map((f) => f.cloudTotal), 1);
    const step = 100 / flows.length;
    const area = flows
        .map((f, i) => `${(i + 0.5) * step},${100 - (f.cloudTotal / max) * 100}`)
        .join(' ');
    const onKey = (e) => {
        if (e.key === 'ArrowLeft') { e.preventDefault(); onPick(Math.max(0, index - 1)); }
        if (e.key === 'ArrowRight') { e.preventDefault(); onPick(Math.min(flows.length - 1, index + 1)); }
    };
    return (
        <div className="fm-scrub">
            <button type="button" className="fm-play" onClick={onToggle} aria-label={playing ? 'Pause' : 'Play every quarter'}>
                {playing ? (
                    <svg viewBox="0 0 20 20" aria-hidden="true"><rect x="5" y="4" width="3.5" height="12" rx="1" /><rect x="11.5" y="4" width="3.5" height="12" rx="1" /></svg>
                ) : (
                    <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M6 3.8v12.4a.8.8 0 0 0 1.2.7l10-6.2a.8.8 0 0 0 0-1.4l-10-6.2A.8.8 0 0 0 6 3.8Z" /></svg>
                )}
            </button>
            <div className="fm-track" role="slider" tabIndex={0} aria-label="Quarter" aria-valuemin={0} aria-valuemax={flows.length - 1}
                aria-valuenow={index} aria-valuetext={flows[index]?.label} onKeyDown={onKey}>
                <svg className="fm-spark" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
                    <polygon points={`${step / 2},100 ${area} ${100 - step / 2},100`} />
                    <polyline points={area} />
                </svg>
                <div className="fm-ticks">
                    {flows.map((f, i) => (
                        <button type="button" key={f.quarter} className={`fm-tick ${i === index ? 'is-on' : ''} ${i < index ? 'is-past' : ''}`}
                            onClick={() => onPick(i)} title={`${f.label}: cloud companies spent ${billions(f.cloudTotal)}`} tabIndex={-1}>
                            <span className="fm-tick-mark" />
                            {f.label.endsWith('Q1') && <span className="fm-tick-year">{f.label.slice(0, 4)}</span>}
                        </button>
                    ))}
                </div>
            </div>
            <p className="fm-scrub-caption">Cloud capital spending, each quarter</p>
        </div>
    );
}
