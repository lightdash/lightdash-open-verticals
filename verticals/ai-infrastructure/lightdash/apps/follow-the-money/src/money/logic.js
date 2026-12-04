// Pure helpers for Follow the money: no React, so node --test can run them.

export const num = (value) => (value === null || value === undefined || value === '' ? null : Number(value));
export const truthy = (value) => value === true || value === 'true';
export const isoDay = (value) => (value instanceof Date ? value.toISOString().slice(0, 10) : String(value).slice(0, 10));

export function quarterLabel(iso) {
    return `${iso.slice(0, 4)} Q${Math.floor((Number(iso.slice(5, 7)) - 1) / 3) + 1}`;
}

export const CLOUD = ['Microsoft', 'Amazon', 'Alphabet', 'Meta', 'Oracle', 'CoreWeave'];

// The three columns. Each node has a stable id, a label and the column it sits in.
export const SPENDERS = [
    ...CLOUD.map((name) => ({ id: name, label: name, column: 0, kind: 'cloud' })),
    { id: 'xAI', label: 'xAI', column: 0, kind: 'buyer' },
    { id: 'China', label: 'Buyers in China', column: 0, kind: 'buyer' },
    { id: 'Others', label: 'Everyone else', column: 0, kind: 'buyer' },
];
export const CHIPS = [
    { id: 'Nvidia', label: 'Nvidia chips', column: 1, kind: 'chip' },
    { id: 'Google', label: 'Google TPUs', column: 1, kind: 'chip' },
    { id: 'AMD', label: 'AMD chips', column: 1, kind: 'chip' },
    { id: 'Amazon chips', label: 'Amazon Trainium', column: 1, kind: 'chip' },
    { id: 'Chinese chips', label: 'Huawei and Cambricon', column: 1, kind: 'chip' },
    { id: 'Everything else', label: 'Buildings, power and everything else', column: 1, kind: 'rest' },
];
export const TAIWAN = [
    { id: 'TSMC', label: 'TSMC', column: 2, kind: 'taiwan' },
    { id: 'AI server makers', label: 'Server makers', column: 2, kind: 'taiwan' },
    { id: 'Chip packaging', label: 'ASE, chip packaging', column: 2, kind: 'taiwan' },
];
export const NODES = [...SPENDERS, ...CHIPS, ...TAIWAN];

const OWNER_TO_SPENDER = { 'Owners in China': 'China', 'Everyone else': 'Others' };
const DESIGNER_TO_CHIP = { Amazon: 'Amazon chips', Huawei: 'Chinese chips', Cambricon: 'Chinese chips' };
export const spenderOf = (owner) => OWNER_TO_SPENDER[owner] ?? (SPENDERS.some((s) => s.id === owner) ? owner : 'Others');
export const chipOf = (designer) => DESIGNER_TO_CHIP[designer] ?? designer;

/**
 * Turn the four query results into one flow per quarter.
 *
 * - Cloud companies' capital spending (SEC) is each spender's total.
 * - Epoch's value of the chips sold by each designer is split between the owners in proportion to the computing power
 *   each bought that quarter. Where Epoch has not finished counting who bought a quarter's chips, the split of the
 *   latest counted quarter is used, and the quarter is marked `splitFrom`.
 * - What a cloud company spent beyond its chips goes to "Buildings, power and everything else".
 * - Taiwan's revenue the same quarter is shown beside the chips. Who paid it is not reported, so it is not linked
 *   to a chip designer: `taiwan` holds it on its own.
 */
export function buildFlows({ companies = [], sales = [], purchases = [], taiwan = [] }) {
    const capex = new Map(); // quarter -> Map(company -> dollars)
    const fullyFiled = new Set();
    for (const row of companies) {
        if (row.kind !== 'Cloud companies') continue;
        const q = isoDay(row.quarter);
        if (truthy(row.all_big_five_reported)) fullyFiled.add(q);
        if (!capex.has(q)) capex.set(q, new Map());
        capex.get(q).set(row.company, num(row.total_capital_spending) ?? 0);
    }

    const chipValue = new Map(); // quarter -> Map(designer -> dollars)
    const counted = new Set();
    for (const row of sales) {
        const q = isoDay(row.quarter);
        if (!truthy(row.is_reported_quarter)) continue;
        counted.add(q);
        if (!chipValue.has(q)) chipValue.set(q, new Map());
        const m = chipValue.get(q);
        m.set(row.designer, (m.get(row.designer) ?? 0) + (num(row.value_of_chips_sold) ?? 0));
    }

    // designer -> quarter -> Map(owner -> computing power), counted quarters only
    const bought = new Map();
    for (const row of purchases) {
        if (!truthy(row.is_reported_quarter)) continue;
        const q = isoDay(row.quarter);
        if (!bought.has(row.designer)) bought.set(row.designer, new Map());
        const byQuarter = bought.get(row.designer);
        if (!byQuarter.has(q)) byQuarter.set(q, new Map());
        const m = byQuarter.get(q);
        m.set(row.owner, (m.get(row.owner) ?? 0) + (num(row.computing_power_bought) ?? 0));
    }

    const taiwanRevenue = new Map(); // quarter -> Map(kind -> dollars), whole quarters only
    const partial = new Set();
    for (const row of taiwan) {
        const q = isoDay(row.quarter);
        if (!truthy(row.is_in_whole_quarter)) { partial.add(q); continue; }
        if (!taiwanRevenue.has(q)) taiwanRevenue.set(q, new Map());
        const m = taiwanRevenue.get(q);
        m.set(row.kind, (m.get(row.kind) ?? 0) + (num(row.total_revenue_usd) ?? 0));
    }

    const quarters = [...counted].filter((q) => fullyFiled.has(q) && capex.has(q)).sort();
    return quarters.map((q) => {
        const links = [];
        const chipsBySpender = new Map();
        let splitFrom = null;
        for (const [designer, value] of chipValue.get(q)) {
            const history = bought.get(designer);
            const shareQuarter = history && (history.has(q) ? q : [...history.keys()].filter((k) => k < q).sort().pop());
            if (shareQuarter && shareQuarter !== q) splitFrom = splitFrom && splitFrom < shareQuarter ? splitFrom : shareQuarter;
            const owners = shareQuarter ? history.get(shareQuarter) : new Map([['Everyone else', 1]]);
            const total = [...owners.values()].reduce((a, b) => a + b, 0) || 1;
            for (const [owner, power] of owners) {
                const amount = (value * power) / total;
                if (amount <= 0) continue;
                const source = spenderOf(owner);
                links.push({ source, target: chipOf(designer), value: amount, estimated: true });
                chipsBySpender.set(source, (chipsBySpender.get(source) ?? 0) + amount);
            }
        }
        const spent = capex.get(q);
        for (const company of CLOUD) {
            const rest = (spent.get(company) ?? 0) - (chipsBySpender.get(company) ?? 0);
            if (rest > 0) links.push({ source: company, target: 'Everything else', value: rest, estimated: false });
        }
        const merged = mergeLinks(links);
        const tw = taiwanRevenue.get(q);
        return {
            quarter: q,
            label: quarterLabel(q),
            links: merged,
            capex: Object.fromEntries(CLOUD.map((c) => [c, spent.get(c) ?? 0])),
            cloudTotal: CLOUD.reduce((a, c) => a + (spent.get(c) ?? 0), 0),
            chipsTotal: [...chipValue.get(q).values()].reduce((a, b) => a + b, 0),
            taiwan: tw ? Object.fromEntries(TAIWAN.map((t) => [t.id, tw.get(t.id) ?? 0])) : null,
            splitFrom,
        };
    });
}

function mergeLinks(links) {
    const byKey = new Map();
    for (const link of links) {
        const key = `${link.source}>${link.target}`;
        if (byKey.has(key)) byKey.get(key).value += link.value;
        else byKey.set(key, { ...link });
    }
    return [...byKey.values()];
}

/** Node totals for one flow: the larger of what comes in and what goes out, plus Taiwan's revenue. */
export function nodeValues(flow) {
    const inflow = new Map();
    const outflow = new Map();
    for (const l of flow.links) {
        outflow.set(l.source, (outflow.get(l.source) ?? 0) + l.value);
        inflow.set(l.target, (inflow.get(l.target) ?? 0) + l.value);
    }
    const values = {};
    for (const n of NODES) values[n.id] = Math.max(inflow.get(n.id) ?? 0, outflow.get(n.id) ?? 0);
    if (flow.taiwan) for (const t of TAIWAN) values[t.id] = flow.taiwan[t.id] ?? 0;
    return values;
}

/** A flow part way between two others, for animating: every link and node value eased from a to b. */
export function blend(a, b, t) {
    if (!a || t >= 1) return b;
    if (t <= 0) return a;
    const key = (l) => `${l.source}>${l.target}`;
    const from = new Map(a.links.map((l) => [key(l), l]));
    const to = new Map(b.links.map((l) => [key(l), l]));
    const links = [];
    for (const k of new Set([...from.keys(), ...to.keys()])) {
        const base = to.get(k) ?? from.get(k);
        links.push({ ...base, value: (from.get(k)?.value ?? 0) * (1 - t) + (to.get(k)?.value ?? 0) * t });
    }
    const taiwan = a.taiwan || b.taiwan
        ? Object.fromEntries(TAIWAN.map((n) => [n.id, (a.taiwan?.[n.id] ?? 0) * (1 - t) + (b.taiwan?.[n.id] ?? 0) * t]))
        : null;
    return { ...b, links, taiwan, cloudTotal: a.cloudTotal * (1 - t) + b.cloudTotal * t, chipsTotal: a.chipsTotal * (1 - t) + b.chipsTotal * t };
}

/** The tallest column across every quarter, so all quarters share one scale and the flows visibly grow. */
export function largestColumn(flows) {
    let best = 0;
    for (const flow of flows) {
        const v = nodeValues(flow);
        for (const column of [SPENDERS, CHIPS, TAIWAN]) best = Math.max(best, column.reduce((a, n) => a + v[n.id], 0));
    }
    return best;
}

/**
 * Lay out one flow at a fixed scale: `scale` pixels per dollar, columns centred vertically.
 * Returns nodes with x, y, height and links with the y of their two ends and their width.
 */
export function layout(flow, { width, height, scale, nodeWidth = 14, gap = 10, columns = [0.0, 0.5, 1.0] }) {
    const values = nodeValues(flow);
    const placed = {};
    const xs = columns.map((c) => c * (width - nodeWidth));
    for (const [index, column] of [SPENDERS, CHIPS, TAIWAN].entries()) {
        const visible = column.filter((n) => values[n.id] > 0);
        const extra = column === CHIPS ? gap * 1.6 : 0; // set "everything else" apart from the chips
        const total = visible.reduce((a, n) => a + values[n.id] * scale, 0) + gap * Math.max(visible.length - 1, 0) + extra;
        let y = (height - total) / 2;
        for (const n of column) {
            const h = values[n.id] * scale;
            if (n.id === 'Everything else') y += extra;
            placed[n.id] = { ...n, value: values[n.id], x: xs[index], y, height: h, visible: values[n.id] > 0 };
            if (values[n.id] > 0) y += h + gap;
        }
    }
    const order = new Map(NODES.map((n, i) => [n.id, i]));
    const outY = {};
    const inY = {};
    for (const n of NODES) { outY[n.id] = placed[n.id].y; inY[n.id] = placed[n.id].y; }
    const links = [...flow.links]
        .filter((l) => l.value > 0)
        .sort((a, b) => order.get(a.source) - order.get(b.source) || order.get(a.target) - order.get(b.target))
        .map((l) => ({ ...l, width: l.value * scale }));
    for (const l of links) { l.y0 = outY[l.source] + l.width / 2; outY[l.source] += l.width; }
    for (const l of [...links].sort((a, b) => order.get(a.target) - order.get(b.target) || order.get(a.source) - order.get(b.source))) {
        l.y1 = inY[l.target] + l.width / 2;
        inY[l.target] += l.width;
    }
    for (const l of links) { l.x0 = placed[l.source].x + nodeWidth; l.x1 = placed[l.target].x; }

    // Taiwan's revenue is not traced to a designer, so it fans out from the chip stack instead. Taiwan's revenue can be
    // larger than the chips, so each ribbon starts squeezed into the chip stack (`width0`) and widens to its own bar.
    const chipNodes = CHIPS.filter((n) => n.kind === 'chip' && placed[n.id].visible).map((n) => placed[n.id]);
    const bridges = [];
    if (chipNodes.length && flow.taiwan) {
        const top = chipNodes[0].y;
        const bottom = chipNodes[chipNodes.length - 1].y + chipNodes[chipNodes.length - 1].height;
        const fan = TAIWAN.reduce((a, n) => a + placed[n.id].height, 0);
        const squeeze = fan > 0 ? Math.min(1, (bottom - top) / fan) : 1;
        let y = (top + bottom) / 2 - (fan * squeeze) / 2;
        for (const n of TAIWAN) {
            const node = placed[n.id];
            if (!node.visible) continue;
            const width0 = node.height * squeeze;
            bridges.push({ source: 'chips', target: n.id, value: node.value, width: node.height, width0, estimated: false, untraced: true,
                x0: xs[1] + nodeWidth, y0: y + width0 / 2, x1: node.x, y1: node.y + node.height / 2 });
            y += width0;
        }
    }
    return { nodes: placed, links, bridges, nodeWidth };
}

/** The point at `t` (0 to 1) along a link's centre line, a horizontal S-curve. */
export function pointOn(link, t) {
    const mx = (link.x0 + link.x1) / 2;
    const u = 1 - t;
    const x = u * u * u * link.x0 + 3 * u * u * t * mx + 3 * u * t * t * mx + t * t * t * link.x1;
    const y = u * u * u * link.y0 + 3 * u * u * t * link.y0 + 3 * u * t * t * link.y1 + t * t * t * link.y1;
    return [x, y];
}

export function linkPath(link) {
    const mx = (link.x0 + link.x1) / 2;
    return `M${link.x0},${link.y0}C${mx},${link.y0} ${mx},${link.y1} ${link.x1},${link.y1}`;
}

/** A ribbon's width at `t` (0 to 1): constant for a link, widening from `width0` to `width` for a bridge. */
export function widthAt(link, t) {
    return link.width0 === undefined ? link.width : link.width0 + (link.width - link.width0) * t;
}

/** A filled ribbon from a band `width0` tall at the start to one `width` tall at the end, same S-curve as linkPath. */
export function ribbonPath(link) {
    const mx = (link.x0 + link.x1) / 2;
    const a = link.width0 / 2;
    const b = link.width / 2;
    const { x0, y0, x1, y1 } = link;
    return `M${x0},${y0 - a}C${mx},${y0 - a} ${mx},${y1 - b} ${x1},${y1 - b}`
        + `L${x1},${y1 + b}C${mx},${y1 + b} ${mx},${y0 + a} ${x0},${y0 + a}Z`;
}

export function billions(value) {
    if (value === null || value === undefined || Number.isNaN(value)) return '–';
    const bn = value / 1e9;
    if (bn >= 100) return `$${Math.round(bn)}bn`;
    if (bn >= 1) return `$${bn.toFixed(1)}bn`;
    return `$${Math.round(value / 1e6)}m`;
}

export function clampIndex(value, length, fallback) {
    const n = Number(value);
    return Number.isInteger(n) && n >= 0 && n < length ? n : fallback;
}

/** The sentence under the title for one quarter. */
export function narrate(flow) {
    if (!flow) return '';
    const share = flow.cloudTotal > 0 ? Math.round((100 * chipsOfCloud(flow)) / flow.cloudTotal) : 0;
    return `In ${flow.label} the six cloud companies spent ${billions(flow.cloudTotal)} on buildings and equipment. About ${share}% of it bought AI chips.`;
}

export function chipsOfCloud(flow) {
    return flow.links.filter((l) => CLOUD.includes(l.source) && l.target !== 'Everything else').reduce((a, l) => a + l.value, 0);
}

/** Push label positions apart so none sit closer than `gap`, keeping their order and centring the shift. */
export function spreadLabels(ys, gap) {
    const out = [...ys];
    for (let i = 1; i < out.length; i += 1) out[i] = Math.max(out[i], out[i - 1] + gap);
    // Pull the run back up by half of how far it was pushed, so labels stay near their nodes.
    const drift = out.length ? (out[out.length - 1] - ys[ys.length - 1]) / 2 : 0;
    if (drift > 0) for (let i = out.length - 1; i >= 0; i -= 1) {
        const want = out[i] - drift;
        out[i] = i === 0 ? want : Math.max(want, out[i - 1] + gap);
        if (i < out.length - 1) out[i] = Math.min(out[i], out[i + 1] - gap);
    }
    return out;
}
