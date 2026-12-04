import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { billions, layout, linkPath, pointOn, ribbonPath, spreadLabels, TAIWAN, widthAt } from './logic';

// Space for the labels either side of the outer columns, and for the column headings above.
const LEFT = 168;
const RIGHT = 236;
const TOP = 34;
const BOTTOM = 8;

const COLOURS = {
    Microsoft: '#8fb7ff', Amazon: '#7fd1c7', Alphabet: '#b9a6ff', Meta: '#6fa8ff', Oracle: '#e7a3c4', CoreWeave: '#9fe2ff',
    xAI: '#c9ced8', China: '#d9b38c', Others: '#8c93a3',
    Nvidia: '#f2c14e', Google: '#f6d68a', AMD: '#e9a23b', 'Amazon chips': '#f0b86a', 'Chinese chips': '#d79a52',
    'Everything else': '#5d5874',
    TSMC: '#ff6b57', 'AI server makers': '#ff8f70', 'Chip packaging': '#ffb08f',
};
export const colourOf = (id) => COLOURS[id] ?? '#aaa';

function useSize(ref) {
    const [size, setSize] = useState({ width: 0, height: 0 });
    useLayoutEffect(() => {
        const el = ref.current;
        if (!el) return undefined;
        const observer = new ResizeObserver(([entry]) => {
            const { width, height } = entry.contentRect;
            setSize({ width: Math.round(width), height: Math.round(height) });
        });
        observer.observe(el);
        return () => observer.disconnect();
    }, [ref]);
    return size;
}

const keyOf = (l) => `${l.source}>${l.target}`;

export function Stage({ flow, target, scale, playing }) {
    const box = useRef(null);
    const canvas = useRef(null);
    const { width, height } = useSize(box);
    const innerW = Math.max(width - LEFT - RIGHT, 200);
    const innerH = Math.max(height - TOP - BOTTOM, 200);
    const px = scale > 0 ? (innerH - 9 * 8) / scale : 0;
    const geo = useMemo(() => layout(flow, { width: innerW, height: innerH, scale: px, gap: 8, nodeWidth: 12 }), [flow, innerW, innerH, px]);
    const geoRef = useRef(geo);
    geoRef.current = geo;
    const [hover, setHover] = useState(null);

    // Gold dust moving along every flow; more dust on bigger flows. Paused when the viewer asks for less motion.
    useEffect(() => {
        const el = canvas.current;
        if (!el || !width) return undefined;
        const ratio = window.devicePixelRatio || 1;
        el.width = width * ratio;
        el.height = height * ratio;
        const ctx = el.getContext('2d');
        const still = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
        const seeds = new Map();
        let frame;
        let lastTime = performance.now();
        const draw = (now) => {
            const dt = Math.min(64, now - lastTime);
            lastTime = now;
            ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
            ctx.clearRect(0, 0, width, height);
            ctx.translate(LEFT, TOP);
            const { links, bridges } = geoRef.current;
            for (const link of [...links, ...bridges]) {
                const key = keyOf(link);
                const want = Math.max(2, Math.min(90, Math.round(link.width / (link.untraced ? 3 : 1.5))));
                let dots = seeds.get(key);
                if (!dots) { dots = []; seeds.set(key, dots); }
                while (dots.length < want) dots.push({ t: Math.random(), off: Math.random() - 0.5, speed: 0.6 + Math.random() * 0.8 });
                if (dots.length > want) dots.length = want;
                const colour = link.untraced ? '255,170,150' : link.target === 'Everything else' ? '190,182,230' : '255,214,120';
                for (const d of dots) {
                    if (!still) d.t = (d.t + (dt / 5200) * d.speed) % 1;
                    const [x, y] = pointOn(link, d.t);
                    const fade = Math.sin(Math.PI * d.t);
                    ctx.fillStyle = `rgba(${colour},${(link.untraced ? 0.45 : 0.95) * fade})`;
                    ctx.beginPath();
                    ctx.arc(x, y + d.off * widthAt(link, d.t) * 0.8, link.untraced ? 1.2 : 1.7, 0, Math.PI * 2);
                    ctx.fill();
                }
            }
            frame = requestAnimationFrame(draw);
        };
        frame = requestAnimationFrame(draw);
        return () => cancelAnimationFrame(frame);
    }, [width, height]);

    const targetLinks = useMemo(() => new Map(target.links.map((l) => [keyOf(l), l])), [target]);
    const tip = hover && tipFor(hover, target, targetLinks);
    const nodes = Object.values(geo.nodes).filter((n) => n.visible && n.height > 0.5);
    const labelY = {};
    for (const column of [0, 1, 2]) {
        const inColumn = nodes.filter((n) => n.column === column);
        const ys = spreadLabels(inColumn.map((n) => n.y + n.height / 2), 15);
        inColumn.forEach((n, i) => { labelY[n.id] = ys[i]; });
    }

    return (
        <div className="fm-stage" ref={box} onMouseLeave={() => setHover(null)}>
            {width > 0 && (
                <svg width={width} height={height} className="fm-svg" role="img" aria-label={`Money flowing in ${target.label}`}>
                    <defs>
                        {geo.links.map((l) => (
                            <linearGradient key={keyOf(l)} id={`g-${slug(keyOf(l))}`} gradientUnits="userSpaceOnUse" x1={l.x0} x2={l.x1} y1="0" y2="0">
                                <stop offset="0%" stopColor={colourOf(l.source)} />
                                <stop offset="100%" stopColor={colourOf(l.target)} />
                            </linearGradient>
                        ))}
                        {geo.bridges.map((l) => (
                            <linearGradient key={keyOf(l)} id={`g-${slug(keyOf(l))}`} gradientUnits="userSpaceOnUse" x1={l.x0} x2={l.x1} y1="0" y2="0">
                                <stop offset="0%" stopColor={colourOf(l.target)} stopOpacity="0" />
                                <stop offset="55%" stopColor={colourOf(l.target)} stopOpacity="0.08" />
                                <stop offset="100%" stopColor={colourOf(l.target)} stopOpacity="0.42" />
                            </linearGradient>
                        ))}
                    </defs>
                    <g className="fm-headings" transform={`translate(${LEFT},14)`}>
                        <text x={geo.nodes.Microsoft.x}>Who spends</text>
                        <text x={geo.nodes.Nvidia.x}>What it buys</text>
                        <text x={geo.nodes.TSMC.x + geo.nodeWidth} textAnchor="end">Taiwan, same quarter</text>
                        <text x={geo.nodes.TSMC.x + geo.nodeWidth} y="14" textAnchor="end" className="fm-subheading">revenue from every product, not traced to a chip</text>
                    </g>
                    <g transform={`translate(${LEFT},${TOP})`}>
                        {geo.bridges.map((l) => (
                            <path key={keyOf(l)} d={ribbonPath(l)} className={`fm-bridge ${hover && keyOf(hover) === keyOf(l) ? 'is-hover' : ''}`}
                                fill={`url(#g-${slug(keyOf(l))})`} stroke="none"
                                onMouseMove={(e) => setHover({ ...l, mx: e.nativeEvent.offsetX, my: e.nativeEvent.offsetY })} />
                        ))}
                        {geo.links.map((l) => (
                            <path key={keyOf(l)} d={linkPath(l)}
                                className={`fm-link ${l.target === 'Everything else' ? 'is-rest' : ''} ${hover && keyOf(hover) === keyOf(l) ? 'is-hover' : ''} ${hover && keyOf(hover) !== keyOf(l) ? 'is-dim' : ''}`}
                                strokeWidth={Math.max(l.width, 0.6)} stroke={`url(#g-${slug(keyOf(l))})`}
                                onMouseMove={(e) => setHover({ ...l, mx: e.nativeEvent.offsetX, my: e.nativeEvent.offsetY })} />
                        ))}
                        {nodes.map((n) => (
                            <g key={n.id} className="fm-node" onMouseMove={(e) => setHover({ node: n, mx: e.nativeEvent.offsetX, my: e.nativeEvent.offsetY })}>
                                <rect x={n.x} y={n.y} width={geo.nodeWidth} height={Math.max(n.height, 1)} rx="2" fill={colourOf(n.id)} />
                                <NodeLabel node={n} y={labelY[n.id]} nodeWidth={geo.nodeWidth} target={target} />
                            </g>
                        ))}
                    </g>
                </svg>
            )}
            <canvas ref={canvas} className="fm-dust" style={{ width, height }} aria-hidden="true" />
            {tip && (
                <div className="fm-tip" style={{ left: Math.min(hover.mx + 16, width - 280), top: Math.max(hover.my - 12, 0) }}>
                    <p className="fm-tip-title">{tip.title}</p>
                    <p className="fm-tip-value">{tip.value}</p>
                    <p className="fm-tip-note">{tip.note}</p>
                </div>
            )}
            {playing && <span className="sr-only">Playing</span>}
        </div>
    );
}

function NodeLabel({ node, y, nodeWidth, target }) {
    const value = valueFor(node, target);
    const small = node.height < 14;
    if (node.column === 0) {
        return (
            <text x={node.x - 10} y={y} textAnchor="end" className="fm-label" dominantBaseline="middle">
                <tspan className="fm-label-name">{node.label}</tspan>
                {!small && <tspan className="fm-label-value" dx="8">{billions(value)}</tspan>}
            </text>
        );
    }
    if (node.column === 2) {
        return (
            <text x={node.x + nodeWidth + 10} y={y} className="fm-label" dominantBaseline="middle">
                <tspan className="fm-label-name">{node.label}</tspan>
                <tspan className="fm-label-value" dx="8">{billions(value)}</tspan>
            </text>
        );
    }
    return (
        <text x={node.x + nodeWidth + 8} y={y} className="fm-label fm-label-mid" dominantBaseline="middle">
            <tspan className="fm-label-name">{node.label}</tspan>
            {!small && <tspan className="fm-label-value" dx="8">{billions(value)}</tspan>}
        </text>
    );
}

function valueFor(node, target) {
    if (node.column === 2) return target.taiwan?.[node.id] ?? 0;
    const sum = (pick) => target.links.filter(pick).reduce((a, l) => a + l.value, 0);
    return Math.max(sum((l) => l.source === node.id), sum((l) => l.target === node.id));
}

function tipFor(hover, target, links) {
    if (hover.node) {
        const n = hover.node;
        const value = billions(valueFor(n, target));
        if (n.column === 2) return { title: `${n.label}, ${target.label}`, value, note: 'Revenue from every product, in US dollars at the month\'s exchange rate. Taiwan Stock Exchange.' };
        if (n.kind === 'cloud') return { title: `${n.label}, ${target.label}`, value, note: 'Capital spending: cash paid for property and equipment, from SEC filings.' };
        if (n.kind === 'buyer') return { title: `${n.label}, ${target.label}`, value, note: 'Value of the AI chips bought, by Epoch AI\'s estimate. No capital spending figures are loaded for these buyers.' };
        if (n.kind === 'rest') return { title: `${n.label}, ${target.label}`, value, note: 'Cloud capital spending not on AI chips: buildings, power, cooling, networking, other servers and everything else.' };
        return { title: `${n.label}, ${target.label}`, value, note: 'Value of the chips sold, by Epoch AI\'s estimate.' };
    }
    if (hover.untraced) {
        const name = TAIWAN.find((t) => t.id === hover.target)?.label;
        return { title: `${name}, ${target.label}`, value: billions(target.taiwan?.[hover.target]), note: 'Revenue that quarter. Who paid it is not reported, so it is not traced to a chip.' };
    }
    const l = links.get(keyOf(hover));
    if (!l) return null;
    const from = labelOf(l.source);
    const to = labelOf(l.target);
    return l.target === 'Everything else'
        ? { title: `${from}: ${to.toLowerCase()}`, value: billions(l.value), note: `Capital spending in ${target.label} beyond its AI chips.` }
        : { title: `${from} to ${to}`, value: billions(l.value), note: `Estimated value of the chips bought in ${target.label}: Epoch AI's chip sales, split by the computing power each buyer bought.` };
}

const LABELS = { China: 'Buyers in China', Others: 'Everyone else', Nvidia: 'Nvidia chips', Google: 'Google TPUs', AMD: 'AMD chips', 'Amazon chips': 'Amazon Trainium', 'Chinese chips': 'Huawei and Cambricon', 'Everything else': 'Buildings, power and everything else' };
const labelOf = (id) => LABELS[id] ?? id;
const slug = (s) => s.replace(/[^a-zA-Z0-9]/g, '_');
