import { useEffect, useMemo, useRef, useState } from 'react';
import { sankey, sankeyLinkHorizontal } from 'd3-sankey';
import { INDUSTRY, money, nodesOf, onPath } from './logic';

const OTHER = '#b9b2a4';
const NODE_W = 12;

function useSize(ref) {
    const [size, setSize] = useState({ width: 1200, height: 520 });
    useEffect(() => {
        if (!ref.current) return undefined;
        const ro = new ResizeObserver(([entry]) => {
            const { width, height } = entry.contentRect;
            if (width > 0 && height > 0) setSize({ width, height });
        });
        ro.observe(ref.current);
        return () => ro.disconnect();
    }, [ref]);
    return size;
}

/** The three-column flow: agencies on the left, industries in the middle, contractors on the right. */
export function Stage({ flow, target, order, picked, onPick }) {
    const box = useRef(null);
    const { width, height } = useSize(box);
    const [hover, setHover] = useState(null);

    const graph = useMemo(() => {
        const nodes = nodesOf(flow, order);
        const ids = new Set(nodes.map((n) => n.id));
        const links = flow.links.filter((l) => ids.has(l.source) && ids.has(l.target)).map((l) => ({ ...l }));
        const side = Math.max(150, Math.min(250, width * 0.2));
        const layout = sankey()
            .nodeId((n) => n.id)
            .nodeWidth(NODE_W)
            .nodePadding(Math.max(6, height / 46))
            .nodeSort((a, b) => a.column - b.column || a.rank - b.rank)
            .linkSort(null)
            .extent([[side, 26], [width - side, height - 6]]);
        return layout({ nodes: nodes.map((n) => ({ ...n })), links });
    }, [flow, order, width, height]);

    const path = sankeyLinkHorizontal();
    const lit = (l) => onPath({ source: l.source.id ?? l.source, target: l.target.id ?? l.target }, picked, target);
    const colourOf = (n) => (n.other ? OTHER : n.naics ? INDUSTRY[n.naics].colour : '#2b2620');

    return (
        <div className="wb-stage" ref={box} onMouseLeave={() => setHover(null)}>
            <svg width={width} height={height} className="wb-svg" role="img" aria-label={`Federal consulting money in fiscal ${target.year}, from agencies through industries to contractors`}>
                <g className="wb-headings">
                    <text x={graph.nodes.length ? Math.max(0, (graph.nodes.find((n) => n.column === 0)?.x0 ?? 0) - 10) : 0} y={12} textAnchor="end">Who buys</text>
                    <text x={width / 2} y={12} textAnchor="middle">What they buy</text>
                    <text x={(graph.nodes.find((n) => n.column === 2)?.x1 ?? width) + 10} y={12}>Who wins the work</text>
                </g>
                <g>
                    {graph.links.map((l) => (
                        <path
                            key={l.key}
                            d={path(l)}
                            className={`wb-link ${picked ? (lit(l) ? 'is-lit' : 'is-dim') : ''} ${hover?.key === l.key ? 'is-hover' : ''}`}
                            stroke={INDUSTRY[l.naics].colour}
                            strokeWidth={Math.max(1, l.width)}
                            onMouseMove={(e) => setHover({ key: l.key, x: e.nativeEvent.offsetX, y: e.nativeEvent.offsetY, l })}
                            onClick={() => onPick(null)}
                        />
                    ))}
                </g>
                <g>
                    {graph.nodes.map((n) => {
                        const h = Math.max(1, n.y1 - n.y0);
                        const right = n.column !== 0;
                        const isPicked = picked === n.id;
                        const dim = picked && !isPicked && !graph.links.some((l) => (l.source.id === n.id || l.target.id === n.id) && lit(l));
                        return (
                            <g
                                key={n.id}
                                className={`wb-node ${dim ? 'is-dim' : ''} ${isPicked ? 'is-picked' : ''}`}
                                onClick={() => onPick(isPicked ? null : n.id)}
                                role="button"
                                tabIndex={0}
                                aria-pressed={isPicked}
                                aria-label={`${n.label}, ${money(n.value)}`}
                                onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onPick(isPicked ? null : n.id); } }}
                            >
                                <rect x={n.x0} y={n.y0} width={n.x1 - n.x0} height={h} fill={colourOf(n)} rx={2} />
                                <rect className="wb-hit" x={right ? n.x0 - 4 : n.x0 - 150} y={n.y0 - 3} width={154 + NODE_W} height={h + 6} />
                                {h > 3 || n.column === 1 ? (
                                    <text
                                        x={right ? n.x1 + 8 : n.x0 - 8}
                                        y={(n.y0 + n.y1) / 2}
                                        dy="0.35em"
                                        textAnchor={right ? 'start' : 'end'}
                                        className={`wb-label ${n.column === 1 ? 'wb-label-mid' : ''}`}
                                    >
                                        <tspan className="wb-label-name">{n.label}</tspan>
                                        <tspan className="wb-label-value" dx="6">{money(n.value)}</tspan>
                                    </text>
                                ) : null}
                            </g>
                        );
                    })}
                </g>
            </svg>
            {hover && (
                <div className="wb-tip" style={{ left: Math.min(hover.x + 14, width - 270), top: Math.max(0, hover.y - 70) }}>
                    <p className="wb-tip-title">{hover.l.source.label} → {hover.l.target.label}</p>
                    <p className="wb-tip-value" style={{ color: INDUSTRY[hover.l.naics].colour }}>{money(hover.l.value)}</p>
                    <p className="wb-tip-note">{INDUSTRY[hover.l.naics].name} contracts, fiscal {target.year}</p>
                </div>
            )}
        </div>
    );
}
