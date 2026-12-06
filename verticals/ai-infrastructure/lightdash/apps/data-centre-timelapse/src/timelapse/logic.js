// Pure helpers for the data centre timelapse: no React, so node --test can run them.

export const num = (value) => (value === null || value === undefined || value === '' ? null : Number(value));
export const truthy = (value) => value === true || value === 'true';
export const isoDay = (value) => (value instanceof Date ? value.toISOString().slice(0, 10) : String(value).slice(0, 10));

export function quarterLabel(iso) {
    return `${iso.slice(0, 4)} Q${Math.floor((Number(iso.slice(5, 7)) - 1) / 3) + 1}`;
}

/** The quarter (its first day) that holds a date. */
export function quarterOf(iso) {
    const month = Math.floor((Number(iso.slice(5, 7)) - 1) / 3) * 3 + 1;
    return `${iso.slice(0, 4)}-${String(month).padStart(2, '0')}-01`;
}

/**
 * One timeline from the data centre rows (one per data centre and quarter).
 * `today` is the index of the current quarter: later quarters are plans.
 */
export function buildTimeline(rows, todayIso = new Date().toISOString().slice(0, 10)) {
    const sites = new Map();
    const quarterSet = new Set();
    let missing = 0;
    for (const row of rows) {
        const name = String(row.data_centre);
        const quarter = isoDay(row.quarter);
        quarterSet.add(quarter);
        if (!sites.has(name)) {
            const lat = num(row.latitude);
            const lon = num(row.longitude);
            sites.set(name, {
                name, owner: row.owner ?? 'Not known', users: row.users ?? null, country: row.country ?? 'Not known',
                address: row.address ?? null, lat, lon, locatedBy: row.located_by ?? null, byQuarter: new Map(),
            });
        }
        sites.get(name).byQuarter.set(quarter, {
            power: num(row.total_data_centre_power_mw) ?? 0,
            h100: num(row.h100_equivalents),
            cost: num(row.capital_cost_usd),
            buildings: num(row.buildings_operational),
            status: row.construction_status ?? null,
            asOf: row.figures_as_of ? isoDay(row.figures_as_of) : null,
            plan: truthy(row.is_plan),
        });
    }
    const located = [];
    for (const site of sites.values()) {
        if (site.lat === null || site.lon === null || Number.isNaN(site.lat) || Number.isNaN(site.lon)) missing += 1;
        else located.push(site);
    }
    const quarters = [...quarterSet].sort();
    const current = quarterOf(todayIso);
    let today = quarters.findIndex((q) => q === current);
    if (today < 0) today = quarters.filter((q) => q <= current).length - 1;
    const totals = quarters.map((quarter) => {
        let power = 0;
        let running = 0;
        for (const site of located) {
            const at = site.byQuarter.get(quarter);
            if (at && at.power > 0) { power += at.power; running += 1; }
        }
        return { quarter, power, running };
    });
    return { quarters, sites: located, totals, today: Math.max(today, 0), missing };
}

/** Visitor copy for sites left off the map because they have no location; empty when every site has one. */
export function missingNote(missing) {
    if (!missing) return '';
    return missing === 1
        ? '1 site has no known location, so it is not on the map or in the totals.'
        : `${missing.toLocaleString('en-US')} sites have no known location, so they are not on the map or in the totals.`;
}

/**
 * The line under the track: power now and in the last quarter. Each site's row carries its latest figure dated by the
 * quarter's end, so a site whose reports and plans stop earlier is carried forward at its last figure: say how many.
 */
export function scrubCaption(timeline) {
    const { quarters, totals, today, sites } = timeline;
    const last = quarters[quarters.length - 1];
    let counted = 0;
    let held = 0;
    for (const site of sites) {
        const at = site.byQuarter.get(last);
        if (!at || !(at.power > 0)) continue;
        counted += 1;
        if (!at.asOf || at.asOf < last) held += 1;
    }
    const head = `Power drawn by all the sites each quarter: ${power(totals[today].power)} now, ${power(totals[totals.length - 1].power)} by ${quarterLabel(last)}`;
    if (!held) return `${head}, from the plans Epoch AI has found.`;
    if (held === counted) return `${head} if every site stays at its latest report or plan. None has a figure that far ahead.`;
    const one = held === 1;
    return `${head}. ${held} of ${counted} sites ${one ? 'has' : 'have'} no figure that far ahead, so ${one ? 'it stays' : 'they stay'} at ${one ? 'its' : 'their'} latest report or plan.`;
}

/** Every located site as it stands in one quarter, biggest first so small ones are drawn on top. */
export function frame(timeline, index) {
    const quarter = timeline.quarters[index];
    const before = timeline.quarters[index - 1];
    const now = timeline.quarters[Math.min(index, timeline.today)];
    const out = [];
    for (const site of timeline.sites) {
        const at = site.byQuarter.get(quarter);
        if (!at) continue;
        const prev = before ? site.byQuarter.get(before) : null;
        // In a planned quarter, `built` is what the site draws today and the rest of `power` is still a plan.
        const built = index > timeline.today ? Math.min(at.power, site.byQuarter.get(now)?.power ?? 0) : at.power;
        out.push({
            site, ...at, built,
            isNew: at.power > 0 && !(prev && prev.power > 0),
            grew: !!prev && at.power > prev.power,
        });
    }
    return out.sort((a, b) => b.power - a.power);
}

/** A site's power each quarter, for its sparkline: nulls before Epoch first saw it. */
export function historyOf(site, quarters) {
    return quarters.map((q) => site.byQuarter.get(q)?.power ?? null);
}

/** Epoch's notes carry Markdown links and bare addresses: keep the words, drop the links. */
export function cleanStatus(text) {
    if (!text) return '';
    return String(text)
        .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
        .replace(/https?:\/\/\S+/g, '')
        .replace(/\(\s*\)/g, '')
        .replace(/\s+/g, ' ')
        .replace(/\s+([.,;:])/g, '$1')
        .trim();
}

export function power(mw) {
    if (mw === null || mw === undefined) return '–';
    if (mw >= 1000) return `${(mw / 1000).toFixed(mw >= 10000 ? 1 : 2)} GW`;
    return `${Math.round(mw).toLocaleString('en-US')} MW`;
}

/** A gigawatt is about the average power use of 800,000 US homes (as the model's own metric says). */
export function homes(mw) {
    const n = (mw / 1000) * 800000;
    if (n >= 1e6) return `${(n / 1e6).toFixed(1)} million`;
    return `${Math.round(n / 1000).toLocaleString('en-US')},000`;
}

export function money(usd) {
    if (usd === null || usd === undefined) return '–';
    return usd >= 1e9 ? `$${(usd / 1e9).toFixed(1)}bn` : `$${Math.round(usd / 1e6)}m`;
}

export function chips(h100) {
    if (!h100) return '–';
    return h100 >= 1e6 ? `${(h100 / 1e6).toFixed(2)}m` : `${Math.round(h100 / 1000).toLocaleString('en-US')}k`;
}

export function clampIndex(value, length, fallback) {
    const n = Number(value);
    return Number.isInteger(n) && n >= 0 && n < length ? n : fallback;
}

/** Circle radius in pixels for a power draw: area grows with power. */
export const radius = (mw, k) => (mw > 0 ? Math.max(2.2, Math.sqrt(mw) * k) : 1.6);

/** Pick labels greedily, biggest first, skipping any that would overlap one already placed. */
export function pickLabels(points, max, size = { w: 150, h: 16 }) {
    const placed = [];
    for (const p of points) {
        if (placed.length >= max) break;
        const box = { x0: p.x + p.r + 4, y0: p.y - size.h / 2, x1: p.x + p.r + 4 + size.w, y1: p.y + size.h / 2 };
        if (placed.some((q) => box.x0 < q.box.x1 && box.x1 > q.box.x0 && box.y0 < q.box.y1 && box.y1 > q.box.y0)) continue;
        placed.push({ ...p, box });
    }
    return placed;
}
