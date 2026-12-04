import { useState } from 'react';

// Every class since 2005 as one column, as tall as the class and stacked by what became of it. Click one to open it.
const STACK = ['Public', 'Acquired', 'Active', 'Inactive'];
const W = 1000;
const H = 120;
const AXIS = 16;

export function ClassStrip({ batches, current, onPick }) {
    const [hover, setHover] = useState(null);
    if (!batches.length) return <div className="yb-strip yb-strip-empty" />;
    const max = Math.max(...batches.map((b) => b.total));
    const step = W / batches.length;
    const bar = Math.max(2, step * 0.74);
    const scale = (H - AXIS - 4) / max;
    const firstOfYear = batches.filter((b, i) => i === 0 || batches[i - 1].year !== b.year);
    const shown = hover ?? current;

    return (
        <figure className="yb-strip">
            <figcaption>
                <span>Every class since 2005, as tall as the class and shaded by what became of it</span>
                <strong>{shown ? `${shown.name}: ${shown.total.toLocaleString('en-US')} companies` : ''}</strong>
            </figcaption>
            <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label="Companies in each YC batch, by status today">
                {batches.map((b, i) => {
                    const x = i * step + (step - bar) / 2;
                    let y = H - AXIS;
                    const selected = b.name === current?.name;
                    return (
                        <g key={b.name} className={`yb-col${selected ? ' is-current' : ''}`}
                            onClick={() => onPick(b.name)} onMouseEnter={() => setHover(b)} onMouseLeave={() => setHover(null)}>
                            <rect className="yb-hit" x={i * step} y={0} width={step} height={H - AXIS} />
                            {STACK.map((s) => {
                                const h = b.counts[s] * scale;
                                y -= h;
                                return h > 0 ? <rect key={s} className={`yb-fill yb-${s}`} x={x} y={y} width={bar} height={h} /> : null;
                            })}
                            {selected && <rect className="yb-marker" x={i * step} y={H - AXIS + 2} width={step} height={3} />}
                        </g>
                    );
                })}
                {firstOfYear.filter((b) => b.year % 5 === 0).map((b) => (
                    <text key={b.year} className="yb-axis" x={batches.indexOf(b) * step} y={H - 2}>{b.year}</text>
                ))}
            </svg>
        </figure>
    );
}
