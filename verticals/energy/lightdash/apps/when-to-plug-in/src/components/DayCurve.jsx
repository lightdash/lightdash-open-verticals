import { useMemo, useRef, useState } from 'react';
import { slotsFor, maxStart } from '@/lib/plugin';

function readHex(name, fallback) {
    const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    const m = /^#([0-9a-f]{6})$/i.exec(v) ? v : fallback;
    return [1, 3, 5].map((i) => parseInt(m.slice(i, i + 2), 16));
}

function mixColor(a, b, k) {
    return `rgb(${a.map((c, i) => Math.round(c + (b[i] - c) * k)).join(',')})`;
}

const W = 1000;
const H = 300;
const PAD = { l: 44, r: 16, t: 20, b: 34 };

// The centrepiece: CO2 curve through the day with a draggable run block.
export function DayCurve({ points, appliance, pos, onMove, estimate }) {
    const svgRef = useRef(null);
    const drag = useRef(null);
    const [dragging, setDragging] = useState(false);

    const [clean, dirty] = useMemo(
        () => [readHex('--co2-clean', '#6ff2c2'), readHex('--co2-dirty', '#ff7a59')],
        [],
    );
    const n = points.length;
    const vals = points.map((p) => p.co2);
    const min = Math.min(...vals);
    const max = Math.max(...vals);
    const lo = Math.max(0, min - (max - min) * 0.25);
    const hi = max + (max - min) * 0.15 + 1;
    const step = (W - PAD.l - PAD.r) / n;
    const x = (i) => PAD.l + i * step; // left edge of slot i
    const y = (v) => PAD.t + (1 - (v - lo) / (hi - lo)) * (H - PAD.t - PAD.b);
    const mid = (i) => x(i) + step / 2;
    const t = (v) => (max === min ? 0 : (v - min) / (max - min));

    const line = points.map((p, i) => `${i ? 'L' : 'M'}${mid(i)},${y(p.co2)}`).join(' ');
    const area = `${line} L${mid(n - 1)},${H - PAD.b} L${mid(0)},${H - PAD.b} Z`;

    const width = slotsFor(appliance);
    const last = maxStart(points, appliance);

    const toSlot = (clientX) => {
        const r = svgRef.current.getBoundingClientRect();
        return ((clientX - r.left) / r.width) * W;
    };
    const onDown = (e) => {
        e.currentTarget.setPointerCapture(e.pointerId);
        drag.current = { offset: toSlot(e.clientX) - x(pos) };
        setDragging(true);
    };
    const onPointerMove = (e) => {
        if (!drag.current) return;
        const s = Math.round((toSlot(e.clientX) - drag.current.offset - PAD.l) / step);
        onMove(Math.min(last, Math.max(0, s)));
    };
    const onUp = () => {
        drag.current = null;
        setDragging(false);
    };
    const onKey = (e) => {
        const d = { ArrowLeft: -1, ArrowRight: 1, Home: -Infinity, End: Infinity }[e.key];
        if (d === undefined) return;
        e.preventDefault();
        onMove(Math.min(last, Math.max(0, Math.round(pos) + (Number.isFinite(d) ? d : d > 0 ? last : -last))));
    };

    const ticks = [];
    for (let i = 0; i < n; i++) if (points[i].time.endsWith(':00') && Number(points[i].time.slice(0, 2)) % 3 === 0) ticks.push(i);
    const startLabel = points[Math.round(pos)]?.time;
    const yTicks = [lo, (lo + hi) / 2, hi].map((v) => Math.round(v));

    return (
        <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} className="w-full select-none touch-none" role="img"
            aria-label={`CO2 per kWh through the day${estimate ? ', estimate' : ''}`}>
            <defs>
                <linearGradient id="co2grad" x1={PAD.l} x2={W - PAD.r} y1="0" y2="0" gradientUnits="userSpaceOnUse">
                    {points.map((p, i) => (
                        <stop key={i} offset={(mid(i) - PAD.l) / (W - PAD.l - PAD.r)}
                            stopColor={mixColor(clean, dirty, t(p.co2))} />
                    ))}
                </linearGradient>
                <linearGradient id="co2fade" x1="0" x2="0" y1="0" y2="1">
                    <stop offset="0" stopColor="white" stopOpacity="0.35" />
                    <stop offset="1" stopColor="white" stopOpacity="0" />
                </linearGradient>
                <mask id="fadeMask"><rect x="0" y="0" width={W} height={H} fill="url(#co2fade)" /></mask>
                <filter id="glow" x="-10%" y="-50%" width="120%" height="200%">
                    <feGaussianBlur stdDeviation="6" />
                </filter>
            </defs>

            {yTicks.map((v) => (
                <g key={v}>
                    <line x1={PAD.l} x2={W - PAD.r} y1={y(v)} y2={y(v)} stroke="var(--border)" strokeDasharray="2 6" />
                    <text x={PAD.l - 8} y={y(v) + 4} textAnchor="end" fontSize="11" fill="var(--muted-foreground)" className="numeric">{v}</text>
                </g>
            ))}
            {ticks.map((i) => (
                <text key={i} x={x(i)} y={H - 10} textAnchor="middle" fontSize="11" fill="var(--muted-foreground)" className="numeric">{points[i].time}</text>
            ))}

            <path d={area} fill="url(#co2grad)" mask="url(#fadeMask)" />
            <path d={line} fill="none" stroke="url(#co2grad)" strokeWidth="14" filter="url(#glow)" opacity="0.55" />
            <path d={line} fill="none" stroke="url(#co2grad)" strokeWidth="6" filter="url(#glow)" opacity="0.9" />
            <path d={line} fill="none" stroke="url(#co2grad)" strokeWidth="3" strokeLinecap="round" />

            <g tabIndex={0} role="slider" aria-label="Start time" aria-valuemin={0} aria-valuemax={last}
                aria-valuenow={Math.round(pos)} aria-valuetext={startLabel}
                onKeyDown={onKey} onPointerDown={onDown} onPointerMove={onPointerMove} onPointerUp={onUp} onPointerCancel={onUp}
                style={{ cursor: dragging ? 'grabbing' : 'grab', outline: 'none' }} className="group">
                <rect x={x(pos)} y={PAD.t - 6} width={width * step} height={H - PAD.t - PAD.b + 6} rx="12"
                    fill="var(--primary)" fillOpacity={dragging ? 0.22 : 0.14} stroke="var(--primary)" strokeOpacity="0.7"
                    style={{ filter: 'drop-shadow(0 0 14px color-mix(in srgb, var(--primary) 60%, transparent))' }} />
                <rect x={x(pos) + (width * step) / 2 - 14} y={PAD.t + 4} width="28" height="5" rx="2.5" fill="var(--primary)" />
                <text x={x(pos) + 6} y={H - PAD.b - 8} fontSize="12" fill="var(--foreground)" className="numeric">{startLabel}</text>
            </g>
        </svg>
    );
}
