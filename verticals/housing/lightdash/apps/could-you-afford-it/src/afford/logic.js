// Pure shaping and sums for Could you afford it?, kept free of React so `node --test` can check them.

// Lenders cap most mortgages at 4.5 times income (the Bank of England limits loans above it to 15% of a lender's
// new mortgages), so the budget is that loan plus the deposit.
export const LENDING_MULTIPLE = 4.5;
export const MORTGAGE_YEARS = 25;

export const HOME_TYPES = [
    { key: 'all', label: 'Any home', field: 'average_price', noun: 'the average home' },
    { key: 'ftb', label: 'First home', field: 'first_time_buyer_price', noun: 'the average first-time buyer home' },
    { key: 'flat', label: 'Flat', field: 'flat_price', noun: 'the average flat' },
    { key: 'terraced', label: 'Terraced', field: 'terraced_price', noun: 'the average terraced house' },
    { key: 'semi', label: 'Semi', field: 'semi_detached_price', noun: 'the average semi-detached house' },
    { key: 'detached', label: 'Detached', field: 'detached_price', noun: 'the average detached house' },
];

export const INCOME = { min: 15000, max: 200000, step: 1000, initial: 40000 };
export const DEPOSIT = { min: 0, max: 300000, step: 5000, initial: 30000 };

const COUNTRIES = { E: 'England', W: 'Wales', S: 'Scotland', N: 'Northern Ireland' };
export const countryOf = (code) => COUNTRIES[String(code ?? '').charAt(0)] ?? '';

/** A number from a query cell, or null when it is empty or not a number. */
export function num(value) {
    if (value === null || value === undefined || value === '') return null;
    const n = Number(value);
    return Number.isFinite(n) ? n : null;
}

/** A whole number from the link, kept inside its range and on its step; the default when it is not one. */
export function fromLink(value, { min, max, step, initial }) {
    const n = num(value);
    if (n === null) return initial;
    return Math.min(max, Math.max(min, Math.round(n / step) * step));
}

export const homeTypeOf = (key) => HOME_TYPES.find((t) => t.key === key) ?? HOME_TYPES[0];

export const budgetFor = (income, deposit) => income * LENDING_MULTIPLE + deposit;

/** The household income a lender would need to see to lend the rest of the price. */
export const incomeNeeded = (price, deposit) => Math.max(0, (price - deposit) / LENDING_MULTIPLE);

/** Monthly repayment on a repayment mortgage of `loan` at `ratePct` a year over `years`. */
export function monthlyRepayment(loan, ratePct, years = MORTGAGE_YEARS) {
    if (!(loan > 0)) return 0;
    const r = ratePct / 100 / 12;
    const n = years * 12;
    if (!(r > 0)) return loan / n;
    return (loan * r) / (1 - (1 + r) ** -n);
}

/** Each council with its newest prices (one row a council from the house price index) and its residents' pay. */
export function buildCouncils(priceRows, payRows) {
    const pay = latestPay(payRows);
    const councils = new Map();
    for (const row of priceRows ?? []) {
        const code = row.local_authority_code;
        if (!code) continue;
        const prices = {};
        for (const t of HOME_TYPES) prices[t.key] = num(row[t.field]);
        councils.set(code, { code, name: row.area_name ?? code, country: countryOf(code), prices, pay: pay.get(code) ?? null });
    }
    return councils;
}

/** The newest published median pay of each council's residents. */
export function latestPay(rows) {
    const best = new Map();
    for (const row of rows ?? []) {
        const code = row.local_authority_code;
        const value = num(row.median_annual_pay_gbp);
        const year = String(row.period_start_year ?? '').slice(0, 4);
        if (!code || value === null || !year) continue;
        const seen = best.get(code);
        if (!seen || year > seen.year) best.set(code, { value, year, provisional: row.is_provisional === true || row.is_provisional === 'true' });
    }
    return best;
}

/**
 * The verdict for one council: how its price sits against the budget. `ratio` is price over budget, so 1.5 means the
 * home costs half as much again as the household can raise.
 */
export function verdict(price, budget) {
    if (price === null || !(budget > 0)) return { has: false };
    const ratio = price / budget;
    return { has: true, price, ratio, within: ratio <= 1, gap: price - budget };
}

// Colour bands for the map: greens where the home is in reach, warming to deep red as it runs away.
export const BANDS = [
    { upTo: 0.75, colour: '#0f6e5a', label: 'With room to spare' },
    { upTo: 1, colour: '#4fa98a', label: 'Just in reach' },
    { upTo: 1.25, colour: '#f3cf9c', label: 'Up to a quarter more' },
    { upTo: 1.5, colour: '#eda066', label: 'Up to half as much again' },
    { upTo: 2, colour: '#d8653a', label: 'Up to twice' },
    { upTo: 3, colour: '#ae3423', label: 'Up to three times' },
    { upTo: Infinity, colour: '#6e1a1a', label: 'More than three times' },
];
export const NO_FIGURE = '#d9d4cb';

export function bandOf(ratio) {
    if (ratio === null || ratio === undefined || Number.isNaN(ratio)) return null;
    return BANDS.find((b) => ratio <= b.upTo) ?? BANDS[BANDS.length - 1];
}

/** Every council's verdict for the chosen home, with the count in reach and the dearest one in reach. */
export function summarise(councils, typeKey, budget) {
    const rows = [];
    for (const c of councils.values()) rows.push({ ...c, v: verdict(c.prices[typeKey] ?? null, budget) });
    const priced = rows.filter((r) => r.v.has);
    const within = priced.filter((r) => r.v.within);
    const dearestInReach = within.reduce((best, r) => (!best || r.v.price > best.v.price ? r : best), null);
    const cheapestOutOfReach = priced
        .filter((r) => !r.v.within)
        .reduce((best, r) => (!best || r.v.price < best.v.price ? r : best), null);
    return {
        byCode: new Map(rows.map((r) => [r.code, r])),
        priced: priced.length,
        within: within.length,
        missing: rows.length - priced.length,
        dearestInReach,
        cheapestOutOfReach,
    };
}

/** £205,000; £1.2m for big sums when `short`. */
export function money(value, { short = false } = {}) {
    if (value === null || value === undefined || Number.isNaN(value)) return 'no figure';
    const sign = value < 0 ? '-' : '';
    const v = Math.abs(value);
    if (short && v >= 1e6) return `${sign}£${(v / 1e6).toFixed(v >= 1e7 ? 0 : 1).replace(/\.0$/, '')}m`;
    if (short && v >= 1e4) return `${sign}£${Math.round(v / 1000)}k`;
    return `${sign}£${Math.round(v).toLocaleString('en-GB')}`;
}

/** Round to the nearest thousand for prose, so a sum reads like a person would say it. */
export const roundK = (v) => Math.round(v / 1000) * 1000;

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
/** 'September 2026' from a date value or ISO string. */
export function monthLabel(value) {
    if (!value) return '';
    const d = value instanceof Date ? value : new Date(String(value).slice(0, 10) + 'T00:00:00Z');
    if (Number.isNaN(d.getTime())) return '';
    return `${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`;
}
