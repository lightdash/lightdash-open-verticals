// Pure data shaping for the yearbook, kept free of React so node --test can check it.

export const DEFAULT_BATCH = 'Winter 2016';

// What YC lists each company as today, in the order the yearbook pages them. Colours are set in yearbook.css.
export const STATUSES = [
    { key: 'Public', label: 'Listed on a stock market', short: 'Listed' },
    { key: 'Acquired', label: 'Acquired', short: 'Acquired' },
    { key: 'Active', label: 'Still running', short: 'Still running' },
    { key: 'Inactive', label: 'Shut down', short: 'Shut down' },
];
const STATUS_KEYS = new Set(STATUSES.map((s) => s.key));

export const HIGHLIGHTS = [
    { key: 'ai', label: 'Works on AI', test: (c) => c.isAi },
    { key: 'hn', label: 'Launched on Hacker News', test: (c) => c.launchedOnHn },
    { key: 'formd', label: 'Filed a Form D raise', test: (c) => c.formDRaised != null },
    { key: 'top', label: 'YC top company', test: (c) => c.isTop },
];

const SEASONS = { Winter: 1, Spring: 2, Summer: 3, Fall: 4 };

export function num(value) {
    if (value === null || value === undefined || value === '') return null;
    const n = typeof value === 'number' ? value : Number(value);
    return Number.isFinite(n) ? n : null;
}

export function bool(value) {
    return value === true || value === 'true' || value === 'True' || value === 1;
}

/** One entry per batch, oldest first, from the per-batch counts query. */
export function batchesFromRows(rows) {
    const batches = [];
    for (const r of rows ?? []) {
        const name = r.batch;
        if (!name) continue;
        const [season, yearText] = String(name).split(' ');
        const year = num(r.batch_year) ?? num(yearText);
        if (!year || !SEASONS[season]) continue;
        const counts = {
            Public: num(r.public_companies) ?? 0,
            Acquired: num(r.acquired_companies) ?? 0,
            Active: num(r.active_companies) ?? 0,
            Inactive: num(r.inactive_companies) ?? 0,
        };
        batches.push({ name, season, year, order: year * 10 + SEASONS[season], total: num(r.total_companies) ?? 0, ai: num(r.ai_companies) ?? 0, counts });
    }
    return batches.sort((a, b) => a.order - b.order);
}

/** The batch to show: the one in the link if it exists, else the default, else the newest. */
export function pickBatch(batches, wanted) {
    if (!batches.length) return null;
    return batches.find((b) => b.name === wanted) ?? batches.find((b) => b.name === DEFAULT_BATCH) ?? batches[batches.length - 1];
}

export function neighbours(batches, current) {
    const i = batches.findIndex((b) => b.name === current?.name);
    return { previous: i > 0 ? batches[i - 1] : null, next: i >= 0 && i < batches.length - 1 ? batches[i + 1] : null };
}

/** Whole percentages that add up to 100 (largest remainder), so the three headline shares never sum to 99 or 101. */
export function wholeShares(parts) {
    const total = parts.reduce((s, p) => s + p, 0);
    if (!total) return parts.map(() => 0);
    const exact = parts.map((p) => (p / total) * 100);
    const shares = exact.map(Math.floor);
    let left = 100 - shares.reduce((s, p) => s + p, 0);
    const order = exact.map((e, i) => [e - Math.floor(e), i]).sort((a, b) => b[0] - a[0]);
    for (const [, i] of order) { if (left <= 0) break; shares[i] += 1; left -= 1; }
    return shares;
}

/** The class's outcome in three numbers: still running, sold or listed, shut down. */
export function outcome(batch) {
    const exits = batch.counts.Public + batch.counts.Acquired;
    const [running, sold, shut] = wholeShares([batch.counts.Active, exits, batch.counts.Inactive]);
    return {
        running: { n: batch.counts.Active, pct: running },
        sold: { n: exits, pct: sold },
        shut: { n: batch.counts.Inactive, pct: shut },
    };
}

export function yearsOn(batch, today = new Date()) {
    const age = today.getFullYear() - batch.year;
    if (age <= 0) return 'Just starting';
    if (age === 1) return 'One year on';
    const words = ['', '', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten'];
    return `${words[age] ?? age} years on`;
}

/** One sentence under the class name. */
export function standfirst(batch, today = new Date()) {
    const o = outcome(batch);
    const n = batch.total.toLocaleString('en-US');
    const when = yearsOn(batch, today);
    if (when === 'Just starting') {
        return `Just starting: ${n} companies, ${o.running.n.toLocaleString('en-US')} of them still running.`;
    }
    return `${when}, ${o.running.n} of the ${n} are still running, ${o.sold.n} were sold or listed and ${o.shut.n} have shut down.`;
}

export function companiesFromRows(rows) {
    return (rows ?? [])
        .filter((r) => r.company && STATUS_KEYS.has(r.status))
        .map((r, i) => ({
            id: `${r.company}-${i}`,
            name: String(r.company),
            oneLiner: r.one_liner ? String(r.one_liner) : '',
            status: r.status,
            industry: r.industry ? String(r.industry) : '',
            subindustry: r.subindustry ? String(r.subindustry).split('->').pop().trim() : '',
            // YC lists some companies with a team of 0, which means it does not know.
            teamSize: num(r.team_size) || null,
            location: r.location ? String(r.location) : '',
            isAi: bool(r.is_ai),
            isTop: bool(r.is_top_company),
            launchedOnHn: bool(r.has_launched_on_hn),
            formDRaised: bool(r.has_filed_form_d) ? num(r.form_d_amount_sold) ?? 0 : null,
            tags: r.tags ? String(r.tags).split('|').map((t) => t.trim()).filter(Boolean) : [],
        }));
}

/** Biggest first, then by name, so the class photo opens on the companies people know. */
export function byTeamSize(a, b) {
    return (b.teamSize ?? -1) - (a.teamSize ?? -1) || a.name.localeCompare(b.name);
}

/** The class split into the four status groups, in yearbook order, empty groups dropped. */
export function groupByStatus(companies) {
    return STATUSES
        .map((s) => ({ ...s, companies: companies.filter((c) => c.status === s.key).sort(byTeamSize) }))
        .filter((g) => g.companies.length > 0);
}

/** Tile size on the page: the largest teams get the big portraits. */
export function tileSize(teamSize) {
    if (teamSize >= 1000) return 'xl';
    if (teamSize >= 200) return 'l';
    return 'm';
}

export function matches(company, highlight) {
    const h = HIGHLIGHTS.find((x) => x.key === highlight);
    return h ? h.test(company) : true;
}

export function money(n) {
    if (n == null) return '';
    if (n >= 1e9) return `$${(n / 1e9).toFixed(n >= 1e10 ? 0 : 1)} billion`;
    if (n >= 1e6) return `$${(n / 1e6).toFixed(n >= 1e8 ? 0 : 1)} million`;
    if (n >= 1e3) return `$${Math.round(n / 1e3)} thousand`;
    return `$${Math.round(n)}`;
}

export function people(n) {
    if (n == null) return 'Team size not listed';
    return n === 1 ? '1 person' : `${n.toLocaleString('en-US')} people`;
}

/** "Los Angeles, CA, USA" reads as "Los Angeles, CA"; "Bogotá, Bogota, Colombia" as "Bogotá, Colombia". */
export function place(location) {
    if (!location) return '';
    const parts = location.split(',').map((p) => p.trim()).filter(Boolean);
    if (parts.length < 3) return parts.join(', ');
    if (parts[parts.length - 1] === 'USA') return `${parts[0]}, ${parts[1]}`;
    return `${parts[0]}, ${parts[parts.length - 1]}`;
}

export function statusLabel(key) {
    return STATUSES.find((s) => s.key === key)?.label ?? key;
}
