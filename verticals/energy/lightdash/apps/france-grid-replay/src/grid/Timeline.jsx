import { useEffect, useMemo, useRef, useState } from 'react';
import * as d3 from 'd3';
import { CO2_CLEAN, CO2_DIRTY, NATIONAL_SOURCES, SOURCE_STYLE } from './constants';

const H = 176;
const PAD = { top: 10, right: 12, bottom: 34, left: 12 };

// The day as a strip: the mix stacked through the hours, a CO2 band underneath, and a handle to drag.
export function Timeline({ rows, index, onScrub, onScrubEnd, lineage }) {
    const wrap = useRef(null);
    const [width, setWidth] = useState(900);
    const dragging = useRef(false);

    useEffect(() => {
        if (!wrap.current) return undefined;
        const observer = new ResizeObserver(([entry]) => setWidth(Math.max(320, entry.contentRect.width)));
        observer.observe(wrap.current);
        return () => observer.disconnect();
    }, []);

    const { x, areas, demandLine, top, co2Colour } = useMemo(() => {
        const xScale = d3.scaleLinear().domain([0, Math.max(1, rows.length - 1)]).range([PAD.left, width - PAD.right]);
        const peak = d3.max(rows, (r) => Math.max(r.production, r.demand)) || 1;
        const y = d3.scaleLinear().domain([0, peak]).range([H - PAD.bottom, PAD.top]);
        const stacked = d3.stack().keys(NATIONAL_SOURCES).value((r, key) => r.sources[key])(rows);
        const area = d3.area().x((_, i) => xScale(i)).y0((d) => y(d[0])).y1((d) => y(d[1])).curve(d3.curveMonotoneX);
        const line = d3.line().x((_, i) => xScale(i)).y((r) => y(r.demand)).curve(d3.curveMonotoneX);
        // The band runs from the day's own cleanest half hour to its dirtiest, so the best time to use power stands out.
        const [low, high] = d3.extent(rows, (r) => r.co2);
        const colour = d3.scaleLinear().domain([low ?? 0, Math.max((low ?? 0) + 1, high ?? 1)]).range([CO2_CLEAN, CO2_DIRTY]).clamp(true);
        return { x: xScale, areas: stacked.map((layer) => ({ key: layer.key, d: area(layer) })), demandLine: line(rows), top: y(peak), co2Colour: colour };
    }, [rows, width]);

    const indexAt = (event) => {
        const box = wrap.current.getBoundingClientRect();
        return Math.round(x.invert(event.clientX - box.left));
    };
    const down = (event) => { dragging.current = true; event.currentTarget.setPointerCapture(event.pointerId); onScrub(indexAt(event)); };
    const move = (event) => { if (dragging.current) onScrub(indexAt(event)); };
    const up = (event) => { if (!dragging.current) return; dragging.current = false; onScrubEnd(indexAt(event)); };

    const cell = rows.length > 1 ? x(1) - x(0) : width;
    const hx = x(index);
    const hours = rows.map((r, i) => ({ r, i })).filter(({ r }) => r.local_time.endsWith(':00') && Number(r.local_time.slice(0, 2)) % 3 === 0);

    return (
        <div ref={wrap} className="w-full touch-none" {...lineage}>
            <svg width={width} height={H} className="block cursor-ew-resize" onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
                {areas.map((a) => <path key={a.key} d={a.d} fill={SOURCE_STYLE[a.key].color} opacity={0.82} />)}
                <path d={demandLine} fill="none" stroke="#f1f4fb" strokeWidth={1.5} strokeDasharray="4 4" opacity={0.9} />
                {rows.map((r, i) => (
                    <rect key={r.slot} x={Math.max(PAD.left, x(i) - cell / 2)} y={H - PAD.bottom + 4} width={cell + 0.5 - (i === 0 || i === rows.length - 1 ? cell / 2 : 0)} height={10} fill={co2Colour(r.co2)} />
                ))}
                {hours.map(({ r, i }) => (
                    <text key={r.slot} x={x(i)} y={H - 5} textAnchor={i === 0 ? 'start' : 'middle'} className="grid-tick">{r.local_time}</text>
                ))}
                <line x1={hx} x2={hx} y1={top - 6} y2={H - PAD.bottom + 12} stroke="#f050f8" strokeWidth={2} />
                <circle cx={hx} cy={top - 4} r={7} fill="#f050f8" stroke="#0b1020" strokeWidth={2} />
            </svg>
        </div>
    );
}
