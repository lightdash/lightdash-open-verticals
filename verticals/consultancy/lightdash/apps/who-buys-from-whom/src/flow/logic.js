// Pure shaping for Who buys from whom: no React, no SDK, so node --test can run it.

export const INDUSTRIES = [
    { naics: '5415', name: 'IT consulting', colour: '#2f5bd3' },
    { naics: '5413', name: 'Engineering', colour: '#0f8a6c' },
    { naics: '5416', name: 'Management consulting', colour: '#e0482a' },
    { naics: '5412', name: 'Accounting', colour: '#c98a0c' },
];
export const INDUSTRY = Object.fromEntries(INDUSTRIES.map((i) => [i.naics, i]));
export const OTHER_AGENCIES = 'Every other agency';
export const OTHER_FIRMS = 'Every other contractor';

const num = (v) => {
    const n = Number(v);
    return Number.isFinite(n) ? n : 0;
};

/** "$69.4bn", "$850m", "$4.2m". */
export function money(v) {
    const n = num(v);
    const a = Math.abs(n);
    if (a >= 1e11) return `$${Math.round(n / 1e9)}bn`;
    if (a >= 1e9) return `$${(n / 1e9).toFixed(1)}bn`;
    if (a >= 1e8) return `$${Math.round(n / 1e6)}m`;
    if (a >= 1e6) return `$${(n / 1e6).toFixed(1)}m`;
    return `$${Math.round(n / 1e3)}k`;
}

const AGENCY_SHORT = {
    'National Aeronautics and Space Administration': 'NASA',
    'Environmental Protection Agency': 'Environmental Protection',
    'General Services Administration': 'General Services',
    'Agency for International Development': 'Foreign aid (USAID)',
    'Social Security Administration': 'Social Security',
    'Small Business Administration': 'Small Business',
    'Office of Personnel Management': 'Personnel Management',
};

/** "Department of Defense" reads as "Defense"; a few long names get their everyday ones. */
export function agencyName(name) {
    const s = String(name ?? '').trim();
    if (AGENCY_SHORT[s]) return AGENCY_SHORT[s];
    return s.replace(/^Department of (the )?/, '') || 'Unnamed agency';
}

const KEEP_UPPER = new Set(['CACI', 'CGI', 'SAIC', 'IBM', 'USG', 'LLC', 'BAE', 'ICF', 'MITRE', 'AECOM', 'IT', 'KPMG', 'PwC', 'EY', 'HDR', 'URS', 'CH2M', 'DLT', 'GDIT', 'V3GATE']);

/** Registered names, title-cased by the warehouse, read as everyday firm names. */
export function firmName(recipient) {
    let s = String(recipient ?? '').trim();
    // Corporate suffixes and the "- Federal" style tails say nothing to a reader.
    s = s.replace(/\s*-\s*(federal|government)\b.*$/i, '');
    for (let i = 0; i < 3; i += 1) {
        s = s.replace(/[,\s]+(inc\.?|incorporated|llc|l\.l\.c\.?|llp|l\.p\.?|lp|corp\.?|corporation|company|co\.?|ltd\.?|limited|plc)$/i, '');
    }
    s = s.replace(/[,\s.]+$/, '').replace(/\bInformation Technology\b/i, 'IT');
    return s
        .split(' ')
        .map((w) => (KEEP_UPPER.has(w.toUpperCase()) && w.length <= 6 ? w.toUpperCase() : w))
        .join(' ') || 'Unnamed contractor';
}

/**
 * One entry per federal year: what each agency committed under each industry's code, and the largest
 * contractors in each industry. A firm in the showcase is counted under its own name across its companies.
 * `totals` (year and industry) gives the whole bill; without it the agency rows are added up instead.
 */
export function buildYears({ totals = [], agencies = [], recipients = [] }) {
    const years = new Map();
    const year = (y) => {
        if (!years.has(y)) years.set(y, { year: y, total: 0, byIndustry: {}, agencies: new Map(), firms: new Map() });
        return years.get(y);
    };
    const fromTotals = totals.length > 0;
    for (const row of totals) {
        const naics = String(row.naics);
        const value = num(row.federal_obligations);
        if (!INDUSTRY[naics] || value <= 0) continue;
        const y = year(num(row.fiscal_year));
        y.total += value;
        y.byIndustry[naics] = (y.byIndustry[naics] ?? 0) + value;
    }
    for (const row of agencies) {
        const naics = String(row.naics);
        if (!INDUSTRY[naics]) continue;
        const value = num(row.federal_obligations);
        if (value <= 0) continue;
        const y = year(num(row.fiscal_year));
        const name = agencyName(row.agency);
        if (!fromTotals) {
            y.total += value;
            y.byIndustry[naics] = (y.byIndustry[naics] ?? 0) + value;
        }
        const a = y.agencies.get(name) ?? { name, total: 0, byIndustry: {} };
        a.total += value;
        a.byIndustry[naics] = (a.byIndustry[naics] ?? 0) + value;
        y.agencies.set(name, a);
    }
    for (const row of recipients) {
        const naics = String(row.naics);
        if (!INDUSTRY[naics]) continue;
        const value = num(row.federal_obligations);
        if (value <= 0) continue;
        const y = year(num(row.fiscal_year));
        const firm = row['dim_firms.firm'] ?? row.dim_firms_firm ?? row.firm;
        const name = firm ? String(firm) : firmName(row.recipient);
        const f = y.firms.get(name) ?? { name, listed: Boolean(firm), total: 0, byIndustry: {} };
        f.total += value;
        f.byIndustry[naics] = (f.byIndustry[naics] ?? 0) + value;
        y.firms.set(name, f);
    }
    return [...years.values()]
        .filter((y) => y.total > 0)
        .sort((a, b) => a.year - b.year)
        .map((y) => ({
            year: y.year,
            total: y.total,
            byIndustry: y.byIndustry,
            agencies: [...y.agencies.values()].sort((a, b) => b.total - a.total),
            firms: [...y.firms.values()].sort((a, b) => b.total - a.total),
        }));
}

const nodeId = (column, name) => `${column}:${name}`;

/**
 * The three-column flow for one year: the largest agencies, the four industries, the largest contractors.
 * Everything else is gathered into one "every other" node on each side, so each side adds up to the year.
 */
export function flowFor(y, { agencies: topA = 7, firms: topF = 8 } = {}) {
    const links = [];
    const add = (source, target, value, naics) => {
        if (value > 0) links.push({ source, target, value, naics });
    };
    const leftTop = y.agencies.slice(0, topA);
    for (const a of leftTop) {
        for (const [naics, v] of Object.entries(a.byIndustry)) add(nodeId('a', a.name), nodeId('i', naics), v, naics);
    }
    for (const ind of INDUSTRIES) {
        const named = leftTop.reduce((s, a) => s + (a.byIndustry[ind.naics] ?? 0), 0);
        add(nodeId('a', OTHER_AGENCIES), nodeId('i', ind.naics), (y.byIndustry[ind.naics] ?? 0) - named, ind.naics);
    }
    const rightTop = y.firms.slice(0, topF);
    for (const ind of INDUSTRIES) {
        const industryTotal = y.byIndustry[ind.naics] ?? 0;
        let named = 0;
        for (const f of rightTop) {
            const v = Math.min(f.byIndustry[ind.naics] ?? 0, industryTotal - named);
            named += Math.max(0, v);
            add(nodeId('i', ind.naics), nodeId('f', f.name), v, ind.naics);
        }
        add(nodeId('i', ind.naics), nodeId('f', OTHER_FIRMS), industryTotal - named, ind.naics);
    }
    return { year: y.year, total: y.total, links: links.map((l) => ({ ...l, key: `${l.source}>${l.target}` })) };
}

/** Part way between two flows, for easing from one year to the next. Links missing on one side count as zero. */
export function blend(from, to, t) {
    if (!from || t >= 1) return to;
    const a = new Map(from.links.map((l) => [l.key, l]));
    const b = new Map(to.links.map((l) => [l.key, l]));
    const keys = new Set([...a.keys(), ...b.keys()]);
    const links = [];
    for (const key of keys) {
        const la = a.get(key);
        const lb = b.get(key);
        const value = (la?.value ?? 0) * (1 - t) + (lb?.value ?? 0) * t;
        if (value > 0) links.push({ ...(lb ?? la), value });
    }
    return { year: to.year, total: from.total * (1 - t) + to.total * t, links };
}

/** The nodes behind a set of links, with each one's column, label and order down the page. */
export function nodesOf(flow, order) {
    const value = new Map();
    for (const l of flow.links) {
        value.set(l.source, (value.get(l.source) ?? 0) + l.value);
        value.set(l.target, Math.max(value.get(l.target) ?? 0, 0) + l.value);
    }
    const ids = [...value.keys()];
    const rank = (id) => {
        const [col, name] = [id[0], id.slice(2)];
        if (name === OTHER_AGENCIES || name === OTHER_FIRMS) return 1e6;
        if (col === 'i') return INDUSTRIES.findIndex((i) => i.naics === name);
        return order?.get(id) ?? 1e5;
    };
    return ids
        .map((id) => {
            const col = id[0];
            const name = id.slice(2);
            const label = col === 'i' ? INDUSTRY[name].name : name;
            const other = name === OTHER_AGENCIES || name === OTHER_FIRMS;
            return { id, column: col === 'a' ? 0 : col === 'i' ? 1 : 2, label, other, naics: col === 'i' ? name : null, rank: rank(id) };
        })
        .sort((a, b) => a.column - b.column || a.rank - b.rank);
}

/** Down-the-page order for a year: largest first, so the eye reads the biggest buyer and winner at the top. */
export function orderFor(flow) {
    const order = new Map();
    const sums = new Map();
    for (const l of flow.links) {
        if (l.source.startsWith('a:')) sums.set(l.source, (sums.get(l.source) ?? 0) + l.value);
        if (l.target.startsWith('f:')) sums.set(l.target, (sums.get(l.target) ?? 0) + l.value);
    }
    [...sums.entries()].sort((a, b) => b[1] - a[1]).forEach(([id], i) => order.set(id, i));
    return order;
}

/** Is a link on the path of the picked node? Agency and firm paths run through their industries. */
export function onPath(link, picked, flow) {
    if (!picked) return true;
    if (link.source === picked || link.target === picked) return true;
    if (picked.startsWith('i:')) return false;
    const col = picked[0];
    const touching = flow.links.filter((l) => l.source === picked || l.target === picked);
    if (col === 'a') return touching.some((t) => t.target === link.source) && link.source.startsWith('i:');
    if (col === 'f') return touching.some((t) => t.source === link.target) && link.target.startsWith('i:');
    return false;
}

/** A sentence about the picked node, or about the year. */
export function story(y, picked) {
    if (!y) return '';
    const top = y.agencies[0];
    const share = (v) => `${Math.round((100 * v) / y.total)}%`;
    if (!picked) {
        const firm = y.firms[0];
        return `${top ? `${top.name === 'Defense' ? 'The Defense Department' : top.name} bought ${share(top.total)} of it.` : ''}${firm ? ` The largest single contractor was ${firm.name}, with ${money(firm.total)}.` : ''}`;
    }
    const name = picked.slice(2);
    if (name === OTHER_AGENCIES) {
        const v = y.total - y.agencies.slice(0, 7).reduce((s, a) => s + a.total, 0);
        return `All the smaller agencies together: ${money(v)}, ${share(v)} of the year.`;
    }
    if (name === OTHER_FIRMS) {
        const v = y.total - y.firms.slice(0, 8).reduce((s, f) => s + f.total, 0);
        return `All the smaller contractors together: ${money(v)}, ${share(v)} of the year.`;
    }
    if (picked.startsWith('a:')) {
        const a = y.agencies.find((x) => x.name === name);
        if (!a) return '';
        const biggest = Object.entries(a.byIndustry).sort((p, q) => q[1] - p[1])[0];
        return `${a.name}: ${money(a.total)}, ${share(a.total)} of the year. Most of it went on ${INDUSTRY[biggest[0]].name.replace(/^[A-Z][a-z]/, (m) => m.toLowerCase())}.`;
    }
    if (picked.startsWith('i:')) {
        const v = y.byIndustry[name] ?? 0;
        return `${INDUSTRY[name].name}: ${money(v)}, ${share(v)} of the year.`;
    }
    const f = y.firms.find((x) => x.name === name);
    if (!f) return '';
    return `${f.name}: ${money(f.total)} in contracts under the four codes, ${share(f.total)} of the year.`;
}
