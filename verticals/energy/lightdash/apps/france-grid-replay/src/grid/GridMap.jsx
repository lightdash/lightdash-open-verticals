import { useMemo } from 'react';
import * as d3 from 'd3';
import { BORDERS, FLOW_IN, FLOW_OUT, MAP_FRAME, REGIONAL_SOURCES, REGIONS, SOURCE_STYLE } from './constants';
import { power } from './format';

const W = 820;
const H = 760;

const projection = d3.geoConicConformal().parallels([44, 49]).rotate([-3, 0]).fitExtent([[40, 30], [W - 40, H - 30]], MAP_FRAME);
const geoPath = d3.geoPath(projection);
const pie = d3.pie().sort(null).value((d) => d.value);

const dominant = (sources) => REGIONAL_SOURCES.reduce((top, key) => (sources[key] > sources[top] ? key : top), REGIONAL_SOURCES[0]);

// A region's ring: its mix right now, sized by how much it is generating, with ripples for power leaving or arriving.
function RegionRing({ code, region, scale, selected, onSelect }) {
    const [x, y] = projection(REGIONS[code].at);
    const radius = 9 + 27 * Math.sqrt(Math.max(region.production, 1) / scale.production);
    const arcs = pie(REGIONAL_SOURCES.map((key) => ({ key, value: region.sources[key] })).filter((d) => d.value > 0));
    const arc = d3.arc().innerRadius(radius * 0.58).outerRadius(radius);
    const sending = region.netInflow < 0;
    const strength = Math.min(1, Math.abs(region.netInflow) / (scale.production * 0.6));
    return (
        <g transform={`translate(${x},${y})`} className="cursor-pointer" onClick={() => onSelect(code)}>
            {strength > 0.04 && [0, 1].map((i) => (
                <circle
                    key={i}
                    r={radius + 2}
                    fill="none"
                    stroke={sending ? FLOW_OUT : FLOW_IN}
                    strokeWidth={1 + 2 * strength}
                    className={sending ? 'grid-ripple-out' : 'grid-ripple-in'}
                    style={{ animationDelay: `${i * 1.1}s` }}
                />
            ))}
            <circle r={radius + 3} fill="#0b1020" opacity={0.85} />
            {arcs.map((a) => (
                <path key={a.data.key} d={arc(a)} fill={SOURCE_STYLE[a.data.key].color} className="grid-arc" />
            ))}
            {selected && <circle r={radius + 6} fill="none" stroke="#f050f8" strokeWidth={2.5} />}
            <text y={radius + 16} textAnchor="middle" className="grid-map-label">{REGIONS[code].short}</text>
        </g>
    );
}

function BorderArrow({ border, mw, scale }) {
    const outside = projection(border.outside);
    const inside = projection(border.inside);
    const arriving = mw > 0; // positive is power coming into France
    const [from, to] = arriving ? [outside, inside] : [inside, outside];
    const width = 2 + 13 * Math.min(1, Math.abs(mw) / scale.flow);
    const color = arriving ? FLOW_IN : FLOW_OUT;
    const idle = Math.abs(mw) < 20;
    return (
        <g opacity={idle ? 0.35 : 1}>
            <line x1={from[0]} y1={from[1]} x2={to[0]} y2={to[1]} stroke={color} strokeWidth={width} strokeLinecap="round" opacity={0.25} />
            {!idle && (
                <line
                    x1={from[0]} y1={from[1]} x2={to[0]} y2={to[1]}
                    stroke={color} strokeWidth={Math.max(2, width * 0.55)} strokeLinecap="round"
                    strokeDasharray="2 14" className="grid-flow"
                />
            )}
            <text x={outside[0] + (border.anchor === 'end' ? -10 : 10)} y={outside[1] - 4} textAnchor={border.anchor} className="grid-border-name">
                {border.name}
            </text>
            <text x={outside[0] + (border.anchor === 'end' ? -10 : 10)} y={outside[1] + 12} textAnchor={border.anchor} className="grid-border-value" fill={color}>
                {idle ? 'no trade' : `${power(mw)} ${arriving ? 'in' : 'out'}`}
            </text>
        </g>
    );
}

export function GridMap({ regions, flows, scale, shapes, simplified, selected, onSelect, lineage }) {
    const outlines = useMemo(
        () => (shapes ?? []).map((feature) => ({ code: String(feature.properties.code), d: geoPath(feature) })),
        [shapes],
    );
    const codes = Object.keys(REGIONS);

    return (
        <div className="relative" {...lineage}>
            <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-auto select-none" role="img" aria-label="Map of France's regions and their electricity mix">
                <defs>
                    <filter id="grid-glow" x="-30%" y="-30%" width="160%" height="160%">
                        <feGaussianBlur stdDeviation="7" result="blur" />
                        <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
                    </filter>
                </defs>

                {/* Region shapes, or plain discs when the outlines could not be loaded. */}
                <g filter="url(#grid-glow)">
                    {codes.map((code) => {
                        const region = regions?.get(code);
                        const fill = region ? SOURCE_STYLE[dominant(region.sources)].color : '#283150';
                        const opacity = region ? 0.12 + 0.4 * Math.sqrt(region.production / scale.production) : 0.1;
                        const outline = outlines.find((o) => o.code === code);
                        const common = {
                            fill, fillOpacity: opacity, className: 'grid-region',
                            stroke: selected === code ? '#f050f8' : '#3a4670', strokeWidth: selected === code ? 2 : 1,
                            onClick: () => onSelect(code),
                        };
                        if (outline) return <path key={code} d={outline.d} {...common} />;
                        const [x, y] = projection(REGIONS[code].at);
                        return <circle key={code} cx={x} cy={y} r={52} {...common} />;
                    })}
                </g>

                {BORDERS.map((border) => (
                    <BorderArrow key={border.name} border={border} mw={flows?.[border.name] ?? 0} scale={scale} />
                ))}

                {codes.map((code) => {
                    const region = regions?.get(code);
                    return region ? (
                        <RegionRing key={code} code={code} region={region} scale={scale} selected={selected === code} onSelect={onSelect} />
                    ) : null;
                })}
            </svg>
            {simplified && (
                <p className="absolute left-3 bottom-2 text-[11px] text-[#9ba6c2]">Showing a simplified map.</p>
            )}
        </div>
    );
}
