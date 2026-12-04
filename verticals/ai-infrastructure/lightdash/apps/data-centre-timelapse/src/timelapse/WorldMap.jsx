import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { geoNaturalEarth1, geoPath } from 'd3';
import world from './world.json';
import { pickLabels, power, radius } from './logic';

// Land, country borders and US state lines, bundled with the app so the map needs no external connection (the public
// demo refuses the external-fetch route). Natural Earth via world-atlas and US Census cartographic boundaries via
// us-atlas, both public domain; coordinates rounded and thinned.
const LAND = world.land;
const BORDERS = world.borders;
const STATES = world.usStates;
// Crop Antarctica and the far north, which hold no data centres.
const WORLD_BOX = { type: 'MultiPoint', coordinates: [[-160, 70], [175, 70], [-160, -42], [175, -42]] };
const US_BOX = { type: 'MultiPoint', coordinates: [[-124, 49.5], [-67, 49.5], [-124, 25], [-67, 25]] };
const MARGIN = { top: 120, bottom: 150, side: 40 };

function useSize(ref) {
    const [size, setSize] = useState({ width: 0, height: 0 });
    useLayoutEffect(() => {
        const el = ref.current;
        if (!el) return undefined;
        const observer = new ResizeObserver(([entry]) => setSize({ width: Math.round(entry.contentRect.width), height: Math.round(entry.contentRect.height) }));
        observer.observe(el);
        return () => observer.disconnect();
    }, [ref]);
    return size;
}

export function WorldMap({ sites, view, selected, onSelect, quarter }) {
    const box = useRef(null);
    const { width, height } = useSize(box);
    const [hover, setHover] = useState(null);

    const geo = useMemo(() => {
        if (!width || !height) return null;
        const projection = geoNaturalEarth1().fitExtent(
            [[MARGIN.side, MARGIN.top], [width - MARGIN.side, height - MARGIN.bottom]], WORLD_BOX);
        const path = geoPath(projection);
        const [[x0, y0], [x1, y1]] = path.bounds(US_BOX);
        // The US view zooms the same map, so sites stay put and the zoom can animate.
        const usW = width - 2 * MARGIN.side - 360;
        const usH = height - MARGIN.top - MARGIN.bottom + 40;
        const k = Math.min(usW / (x1 - x0), usH / (y1 - y0));
        const us = { k, x: MARGIN.side + 20 + (usW - k * (x1 - x0)) / 2 - k * x0, y: MARGIN.top - 10 + (usH - k * (y1 - y0)) / 2 - k * y0 };
        return { projection, land: path(LAND), borders: path(BORDERS), states: path(STATES), us, size: Math.min(width / 1440, 1.2) };
    }, [width, height]);

    const zoom = view === 'us' && geo ? geo.us : { k: 1, x: 0, y: 0 };
    const placed = useMemo(() => {
        if (!geo) return [];
        return sites.map((s) => {
            const [x, y] = geo.projection([s.site.lon, s.site.lat]);
            return { ...s, x, y, r: radius(s.power, 0.52 * geo.size), rBuilt: radius(s.built, 0.52 * geo.size) };
        });
    }, [sites, geo]);

    // Name the biggest sites, in screen space so the labels do not scale with the zoom.
    const labels = useMemo(() => {
        const onScreen = placed
            .filter((p) => p.power > 0)
            .map((p) => ({ ...p, x: zoom.x + zoom.k * p.x, y: zoom.y + zoom.k * p.y }))
            .filter((p) => p.x > 0 && p.x < width - 200 && p.y > MARGIN.top - 20 && p.y < height - MARGIN.bottom + 30);
        return pickLabels(onScreen, view === 'us' ? 7 : 4, { w: 190, h: 30 });
    }, [placed, zoom.x, zoom.y, zoom.k, view, width, height]);

    const k = zoom.k;
    return (
        <div className="tl-map" ref={box}>
            {geo && (
                <svg width={width} height={height} role="img" aria-label={`Map of the largest AI data centres in ${quarter}`}>
                    <defs>
                        <filter id="tl-glow" x="-100%" y="-100%" width="300%" height="300%">
                            <feGaussianBlur stdDeviation="5" />
                        </filter>
                        <radialGradient id="tl-core">
                            <stop offset="0%" stopColor="#fff4d6" />
                            <stop offset="45%" stopColor="#ffc35c" />
                            <stop offset="100%" stopColor="#ff8a2a" />
                        </radialGradient>
                    </defs>
                    <g className="tl-zoom" style={{ transform: `translate(${zoom.x}px, ${zoom.y}px) scale(${k})` }}>
                        <path d={geo.land} className="tl-land" />
                        <path d={geo.borders} className="tl-borders" />
                        <path d={geo.states} className={`tl-states ${view === 'us' ? 'is-on' : ''}`} />
                        <g className="tl-glows" filter="url(#tl-glow)">
                            {placed.map((p) => (
                                <circle key={p.site.name} cx={p.x} cy={p.y} style={{ r: p.built > 0 ? (p.rBuilt * 1.25) / k : 0 }} className="tl-glow" />
                            ))}
                        </g>
                        {placed.map((p) => {
                            const isSel = p.site.name === selected;
                            return (
                                <g key={p.site.name} className={`tl-site ${isSel ? 'is-selected' : ''}`}
                                    onClick={() => onSelect(p.site.name)}
                                    onMouseEnter={() => setHover(p)} onMouseLeave={() => setHover(null)}>
                                    <circle cx={p.x} cy={p.y} style={{ r: Math.max(p.r, 7) / k }} className="tl-hit" />
                                    {p.power > p.built && <circle cx={p.x} cy={p.y} style={{ r: p.r / k, strokeWidth: 1.3 / k }} className="tl-plan" />}
                                    {p.power <= 0 && <circle cx={p.x} cy={p.y} style={{ r: 1.8 / k }} className="tl-seed" />}
                                    {/* Always drawn, at 0 until the site switches on, so it grows in rather than appearing. */}
                                    <circle cx={p.x} cy={p.y} style={{ r: p.built > 0 ? p.rBuilt / k : 0 }} className="tl-core" fill="url(#tl-core)" />
                                    {p.isNew && <circle key={quarter} cx={p.x} cy={p.y} style={{ r: (p.r + 6) / k, strokeWidth: 1.5 / k }} className="tl-pulse" />}
                                    {isSel && <circle cx={p.x} cy={p.y} style={{ r: (Math.max(p.r, 4) + 5) / k, strokeWidth: 1.5 / k }} className="tl-sel" />}
                                </g>
                            );
                        })}
                    </g>
                    <g className={`tl-labels ${view}`}>
                        {labels.map((l) => (
                            <g key={l.site.name} transform={`translate(${l.box.x0},${l.y})`}>
                                <text className="tl-label-name" y="-3">{l.site.name}</text>
                                <text className="tl-label-power" y="11">{power(l.power)}{l.power > l.built ? ' planned' : ''}</text>
                            </g>
                        ))}
                    </g>
                </svg>
            )}
            {hover && (
                <div className="tl-tip" style={{ left: zoom.x + k * hover.x + 14, top: zoom.y + k * hover.y - 14 }}>
                    <p className="tl-tip-name">{hover.site.name}</p>
                    <p className="tl-tip-power">
                        {hover.power > 0 ? power(hover.power) : 'Being built'}
                        {hover.power > hover.built ? <span> planned, {power(hover.built)} today</span> : null}
                    </p>
                    <p className="tl-tip-owner">{hover.site.owner}, {hover.site.country}</p>
                </div>
            )}
        </div>
    );
}
