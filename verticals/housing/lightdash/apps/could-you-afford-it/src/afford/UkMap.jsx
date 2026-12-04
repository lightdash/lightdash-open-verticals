import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { geoAlbers, geoPath } from 'd3';
import shapes from './councils.json';
import { NO_FIGURE, bandOf, money } from './logic';

// Council boundaries (ONS, Local Authority Districts, May 2025, ultra generalised), thinned and bundled with the app so
// the map needs no external connection: the public demo refuses the external-fetch route.
const FEATURES = shapes.features;
const LONDON = { type: 'FeatureCollection', features: FEATURES.filter((f) => f.properties.code.startsWith('E09')) };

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

const ukProjection = () => geoAlbers().center([0, 55.4]).rotate([4.4, 0]).parallels([50, 60]);

export function UkMap({ summary, selected, onSelect }) {
    const box = useRef(null);
    const { width, height } = useSize(box);
    const [hover, setHover] = useState(null);

    const geo = useMemo(() => {
        if (!width || !height) return null;
        const pad = 16;
        // London gets its own box in the bottom right corner, beside the real thing; the UK map leaves room for it.
        const side = Math.min(width * 0.32, height * 0.34, 320);
        const uk = ukProjection().fitExtent([[pad, pad], [width - pad - side * 0.7, height - pad]], shapes);
        const ukPath = geoPath(uk);
        const inset = { x: width - side - pad, y: height - side - pad, side };
        const ldn = ukProjection().fitExtent([[inset.x + 10, inset.y + 26], [inset.x + side - 10, inset.y + side - 10]], LONDON);
        const ldnPath = geoPath(ldn);
        const londonBounds = ukPath.bounds(LONDON);
        return {
            uk: FEATURES.map((f) => ({ code: f.properties.code, d: ukPath(f) })),
            london: LONDON.features.map((f) => ({ code: f.properties.code, d: ldnPath(f) })),
            inset,
            londonBounds,
        };
    }, [width, height]);

    const fillOf = (code) => {
        const c = summary.byCode.get(code);
        if (!c || !c.v.has) return NO_FIGURE;
        return bandOf(c.v.ratio).colour;
    };

    const shape = (p, key) => (
        <path
            key={key}
            d={p.d}
            style={{ fill: fillOf(p.code) }}
            className={`af-council ${p.code === selected ? 'is-selected' : ''}`}
            onMouseMove={(e) => setHover({ code: p.code, x: e.clientX, y: e.clientY })}
            onMouseLeave={() => setHover(null)}
            onClick={() => onSelect(p.code === selected ? null : p.code)}
        />
    );

    const hovered = hover ? summary.byCode.get(hover.code) : null;
    const rect = box.current?.getBoundingClientRect();
    return (
        <div className="af-map" ref={box}>
            {geo && (
                <svg width={width} height={height} role="img" aria-label="Map of UK councils coloured by whether you could afford the average home there">
                    <g>{geo.uk.map((p) => shape(p, `uk-${p.code}`))}</g>
                    {(() => {
                        const [[lx0, ly0], [lx1, ly1]] = geo.londonBounds;
                        return <rect className="af-london-mark" x={lx0 - 3} y={ly0 - 3} width={lx1 - lx0 + 6} height={ly1 - ly0 + 6} rx="3" />;
                    })()}
                    <g className="af-inset">
                        <rect x={geo.inset.x} y={geo.inset.y} width={geo.inset.side} height={geo.inset.side} rx="6" className="af-inset-box" />
                        <text x={geo.inset.x + 12} y={geo.inset.y + 18} className="af-inset-label">London</text>
                        {geo.london.map((p) => shape(p, `ldn-${p.code}`))}
                    </g>
                </svg>
            )}
            {hovered && rect && (
                <div className="af-tip" style={{
                    // Flip to the other side of the pointer near the right and bottom edges, so the tip stays on screen.
                    left: hover.x - rect.left > width - 260 ? hover.x - rect.left - 254 : hover.x - rect.left + 14,
                    top: hover.y - rect.top > height - 120 ? hover.y - rect.top - 100 : hover.y - rect.top + 14,
                }}>
                    <p className="af-tip-name">{hovered.name}</p>
                    {hovered.v.has ? (
                        <>
                            <p className="af-tip-price">{money(hovered.v.price)}</p>
                            <p className={`af-tip-verdict ${hovered.v.within ? 'is-in' : 'is-out'}`}>
                                {hovered.v.within ? `In reach, ${money(-hovered.v.gap, { short: true })} to spare` : `${money(hovered.v.gap, { short: true })} out of reach`}
                            </p>
                        </>
                    ) : (
                        <p className="af-tip-verdict">No figure for this kind of home</p>
                    )}
                </div>
            )}
        </div>
    );
}
