import { power, quarterLabel } from './logic';

/** Play button and a track of every quarter, with the total power drawn behind it: solid to today, faint for plans. */
export function Scrubber({ timeline, index, playing, onPick, onToggle }) {
    const { quarters, totals, today } = timeline;
    const max = Math.max(...totals.map((t) => t.power), 1);
    const step = 100 / quarters.length;
    const point = (t, i) => `${((i + 0.5) * step).toFixed(2)},${(100 - (t.power / max) * 100).toFixed(2)}`;
    const built = totals.slice(0, today + 1).map(point).join(' ');
    const planned = totals.slice(today).map((t, i) => point(t, i + today)).join(' ');
    const base = (from) => `${((from + 0.5) * step).toFixed(2)},100 `;
    const onKey = (e) => {
        if (e.key === 'ArrowLeft') { e.preventDefault(); onPick(Math.max(0, index - 1)); }
        if (e.key === 'ArrowRight') { e.preventDefault(); onPick(Math.min(quarters.length - 1, index + 1)); }
    };
    const pickAt = (e) => {
        const rect = e.currentTarget.getBoundingClientRect();
        onPick(Math.max(0, Math.min(quarters.length - 1, Math.floor(((e.clientX - rect.left) / rect.width) * quarters.length))));
    };
    return (
        <div className="tl-scrub">
            <button type="button" className="tl-play" onClick={onToggle} aria-label={playing ? 'Pause' : 'Play every quarter'}>
                {playing ? (
                    <svg viewBox="0 0 20 20" aria-hidden="true"><rect x="5" y="4" width="3.5" height="12" rx="1" /><rect x="11.5" y="4" width="3.5" height="12" rx="1" /></svg>
                ) : (
                    <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M6 3.8v12.4a.8.8 0 0 0 1.2.7l10-6.2a.8.8 0 0 0 0-1.4l-10-6.2A.8.8 0 0 0 6 3.8Z" /></svg>
                )}
            </button>
            <div className="tl-track" role="slider" tabIndex={0} aria-label="Quarter" aria-valuemin={0} aria-valuemax={quarters.length - 1}
                aria-valuenow={index} aria-valuetext={quarterLabel(quarters[index])} onKeyDown={onKey}
                onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); pickAt(e); }}
                onPointerMove={(e) => { if (e.buttons) pickAt(e); }}>
                <svg className="tl-spark" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
                    <polygon className="is-built" points={`${base(0)}${built} ${((today + 0.5) * step).toFixed(2)},100`} />
                    <polyline className="is-built" points={built} />
                    <polyline className="is-planned" points={planned} />
                    <rect className="tl-played" x="0" y="0" height="100" style={{ width: `${((index + 1) * step).toFixed(2)}px` }} />
                </svg>
                <div className="tl-today" style={{ left: `${(today + 0.5) * step}%` }}><span>Today</span></div>
                <div className="tl-head-mark" style={{ left: `${(index + 0.5) * step}%` }} />
                <div className="tl-years">
                    {quarters.map((q, i) => (q.endsWith('-01-01') ? (
                        <span key={q} style={{ left: `${(i + 0.5) * step}%` }}>{q.slice(0, 4)}</span>
                    ) : null))}
                </div>
            </div>
            <p className="tl-scrub-caption">Power drawn by all the sites each quarter: {power(totals[today].power)} now, {power(totals[totals.length - 1].power)} planned by {quarterLabel(quarters[quarters.length - 1])}</p>
        </div>
    );
}
