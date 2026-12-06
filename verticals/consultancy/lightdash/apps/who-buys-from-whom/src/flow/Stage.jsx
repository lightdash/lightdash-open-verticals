import { useEffect, useMemo, useRef, useState } from 'react';
import { sankey } from 'd3-sankey';
import { INDUSTRY, money, nodesOf, onPath } from './logic';
import { ribbonPath, shorten } from './ribbon';

const OTHER = '#b9b2a4';
const NODE_W = 12;
const HEADINGS = ['Who buys', 'What they buy', 'Who wins the work'];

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

/**
 * The flow: agencies on the left, industries in the middle, contractors on the right. `columns` picks which
 * of the three to draw: all of them, or two side by side on a phone (`narrow`), where each label takes two
 * short lines so it fits beside its column.
 */
export function Stage({ flow, target, order, picked, onPick, columns = [0, 1, 2], narrow = false }) {
    const box = useRef(null);
    const { width, height } = useSize(box);
    const [hover, setHover] = useState(null);
    const first = columns[0];
    const lastCol = columns[columns.length - 1];
    const side = narrow ? Math.round(width * 0.36) : Math.max(150, Math.min(250, width * 0.25));
    // About 5.8px a character at the narrow label size; on wider screens a name shares its line with its value
    // at about 6.5px a character, so a long name is shortened to what is left of its side.
    const fit = (name, value) => (narrow
        ? shorten(name, Math.floor((side - 8) / 5.8))
        : shorten(name, Math.floor((side - 14 - 6.5 * money(value).length) / 6.5)));

    const graph = useMemo(() => {
        const nodes = nodesOf(flow, order).filter((n) => columns.includes(n.column));
        const ids = new Set(nodes.map((n) => n.id));
        const links = flow.links.filter((l) => ids.has(l.source) && ids.has(l.target)).map((l) => ({ ...l }));
        const layout = sankey()
            .nodeId((n) => n.id)
            .nodeWidth(NODE_W)
            .nodePadding(narrow ? 26 : Math.max(6, height / 46))
            .nodeSort((a, b) => a.column - b.column || a.rank - b.rank)
            .linkSort(null)
            .extent([[side, narrow ? 30 : 26], [width - side, height - (narrow ? 14 : 6)]]);
        return layout({ nodes: nodes.map((n) => ({ ...n })), links });
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [flow, order, width, height, side, narrow, columns.join()]);

    const colX = (c, edge) => graph.nodes.find((n) => n.column === c)?.[edge];
    const lit = (l) => onPath({ source: l.source.id ?? l.source, target: l.target.id ?? l.target }, picked, target);
    const colourOf = (n) => (n.other ? OTHER : n.naics ? INDUSTRY[n.naics].colour : '#2b2620');

    return (
        <div className={`wb-stage ${narrow ? 'is-narrow' : ''}`} ref={box} onMouseLeave={() => setHover(null)}>
            <svg width={width} height={height} className="wb-svg" role="img" aria-label={`Federal consulting money in fiscal ${target.year}, from ${columns.map((c) => HEADINGS[c].toLowerCase()).join(' to ')}`}>
                <g className="wb-headings">
                    <text x={Math.max(0, (colX(first, 'x0') ?? side) - (narrow ? 8 : 10))} y={12} textAnchor="end">{HEADINGS[first]}</text>
                    {columns.length === 3 && <text x={width / 2} y={12} textAnchor="middle">{HEADINGS[1]}</text>}
                    <text x={(colX(lastCol, 'x1') ?? width - side) + (narrow ? 8 : 10)} y={12}>{HEADINGS[lastCol]}</text>
                </g>
                <g>
                    {graph.links.map((l) => (
                        <path
                            key={l.key}
                            d={ribbonPath(l)}
                            className={`wb-link ${picked ? (lit(l) ? 'is-lit' : 'is-dim') : ''} ${hover?.key === l.key ? 'is-hover' : ''}`}
                            fill={INDUSTRY[l.naics].colour}
                            onMouseMove={(e) => setHover({ key: l.key, x: e.nativeEvent.offsetX, y: e.nativeEvent.offsetY, l })}
                            onClick={() => onPick(null)}
                        />
                    ))}
                </g>
                <g>
                    {graph.nodes.map((n) => {
                        const h = Math.max(1, n.y1 - n.y0);
                        const right = n.column !== first;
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
                                <rect className="wb-hit" x={right ? n.x0 - 4 : n.x0 - Math.min(150, side)} y={n.y0 - 3} width={Math.min(150, side) + 4 + NODE_W} height={h + 6} />
                                {narrow ? (
                                    <text
                                        x={right ? n.x1 + 6 : n.x0 - 6}
                                        y={(n.y0 + n.y1) / 2}
                                        textAnchor={right ? 'start' : 'end'}
                                        className={`wb-label ${n.column === 1 ? 'wb-label-mid' : ''}`}
                                    >
                                        <tspan className="wb-label-name" x={right ? n.x1 + 6 : n.x0 - 6} dy="-0.15em">{fit(n.label, n.value)}</tspan>
                                        <tspan className="wb-label-value" x={right ? n.x1 + 6 : n.x0 - 6} dy="1.1em">{money(n.value)}</tspan>
                                    </text>
                                ) : h > 3 || n.column === 1 ? (
                                    <text
                                        x={right ? n.x1 + 8 : n.x0 - 8}
                                        y={(n.y0 + n.y1) / 2}
                                        dy="0.35em"
                                        textAnchor={right ? 'start' : 'end'}
                                        className={`wb-label ${n.column === 1 ? 'wb-label-mid' : ''}`}
                                    >
                                        <tspan className="wb-label-name">{n.column === 1 ? n.label : fit(n.label, n.value)}</tspan>
                                        <tspan className="wb-label-value" dx="6">{money(n.value)}</tspan>
                                    </text>
                                ) : null}
                            </g>
                        );
                    })}
                </g>
            </svg>
            {hover && (
                <div className="wb-tip" style={{ left: Math.max(0, Math.min(hover.x + 14, width - (narrow ? 236 : 270))), top: Math.max(0, hover.y - 70) }}>
                    <p className="wb-tip-title">{hover.l.source.label} → {hover.l.target.label}</p>
                    <p className="wb-tip-value" style={{ color: INDUSTRY[hover.l.naics].colour }}>{money(hover.l.value)}</p>
                    <p className="wb-tip-note">{INDUSTRY[hover.l.naics].name} contracts, fiscal {target.year}</p>
                </div>
            )}
        </div>
    );
}
