// The readmissions penalty, as CMS works it out (Hospital Readmissions Reduction Program, fiscal year 2019 on).
// Pure functions with no React, so `node --test` can check them against CMS's published numbers.
//
// For each of the six conditions CMS counts the hospital only when it had at least 25 cases and its excess
// readmission ratio is above the median ratio of its peer group (hospitals with a similar share of patients on
// both Medicare and Medicaid). Each counted condition adds
//     (ratio - peer group median) x (the condition's share of the hospital's base Medicare inpatient payments).
// The sum is multiplied by that year's neutrality modifier, rounded to four decimals and capped at 3%.
// The payment adjustment factor is one minus the result.

export const CAP = 0.03;
export const MIN_CASES = 25;

export const CONDITIONS = [
    { code: 'AMI', name: 'Heart attack', short: 'Heart attack' },
    { code: 'HF', name: 'Heart failure', short: 'Heart failure' },
    { code: 'PN', name: 'Pneumonia', short: 'Pneumonia' },
    { code: 'COPD', name: 'COPD', short: 'COPD' },
    { code: 'CABG', name: 'Heart bypass surgery', short: 'Heart bypass' },
    { code: 'HIP-KNEE', name: 'Hip or knee replacement', short: 'Hip or knee' },
];

export const num = (value) => {
    if (value === null || value === undefined || value === '') return null;
    const n = Number(value);
    return Number.isFinite(n) ? n : null;
};

export const bool = (value) => value === true || value === 'true' || value === 1 || value === '1';

/** CMS rounds the payment adjustment factor to four decimals. */
export const round4 = (value) => Math.round((value + Number.EPSILON) * 10000) / 10000;

/** One condition's part of the penalty, before the neutrality modifier. */
export function conditionTerm({ ratio, median, share, enoughCases }) {
    const measured = enoughCases && ratio !== null && median !== null && share !== null;
    const counted = measured && ratio > median;
    const excess = counted ? ratio - median : 0;
    return { measured, counted, excess, contribution: counted ? excess * share : 0 };
}

/**
 * The whole penalty for a set of conditions.
 * `conditions` items: { code, ratio, median, share (a fraction, 0.042 for 4.2%), enoughCases }.
 * Returns fractions: `penalty` 0.0074 is a 0.74% cut.
 */
export function penaltyFor(conditions, neutralityModifier) {
    const terms = conditions.map((c) => ({ ...c, ...conditionTerm(c) }));
    const sum = terms.reduce((total, t) => total + t.contribution, 0);
    const scaled = sum * (neutralityModifier ?? 1);
    const uncapped = round4(scaled);
    const penalty = Math.min(CAP, uncapped);
    return {
        terms,
        sum,
        scaled,
        uncapped,
        penalty,
        factor: round4(1 - penalty),
        capBites: uncapped > CAP,
    };
}

/**
 * The ratio a condition would need, all else equal, for the formula alone to reach the 3% cap. Null when the
 * condition is not measured or carries no payments.
 */
export function ratioForCap(conditions, code, neutralityModifier) {
    const target = conditions.find((c) => c.code === code);
    if (!target || !target.enoughCases || target.median === null || !target.share) return null;
    const others = conditions.filter((c) => c.code !== code).reduce((total, c) => total + conditionTerm(c).contribution, 0);
    const needed = CAP / (neutralityModifier || 1) - others;
    if (needed <= 0) return target.median;
    return target.median + needed / target.share;
}

/** Rows from the conditions query as the inputs `penaltyFor` takes, in CMS's order. */
export function conditionsFromRows(rows) {
    const byCode = new Map((rows ?? []).map((row) => [String(row.condition_code), row]));
    return CONDITIONS.map((meta) => {
        const row = byCode.get(meta.code);
        const share = num(row?.share_of_payments_pct);
        const cases = num(row?.eligible_discharges);
        return {
            ...meta,
            cases,
            enoughCases: row ? bool(row.has_enough_cases) : false,
            ratio: num(row?.excess_readmission_ratio),
            median: num(row?.peer_group_median_ratio),
            share: share === null ? null : share / 100,
            penalisedByCms: row ? bool(row.is_penalised) : false,
        };
    });
}

/**
 * Whether the conditions query has answered for this hospital, so its figures can be shown.
 * 'error' when it failed; 'loading' while it runs, before it starts, or while the rows are still another
 * hospital's; 'empty' when CMS published no conditions for it; 'ready' otherwise. Until 'ready' the app shows
 * no cut: worked out from no conditions, the formula would give a false 0%.
 */
export function conditionsStatus({ facilityId, rows, loading, error }) {
    if (error) return 'error';
    if (loading || !facilityId || !Array.isArray(rows)) return 'loading';
    if (rows.some((row) => String(row.facility_id) !== String(facilityId))) return 'loading';
    return rows.length === 0 ? 'empty' : 'ready';
}

/** Apply the slider values in `overrides` ({ code: ratio }) to the actual conditions. */
export function withOverrides(conditions, overrides) {
    return conditions.map((c) => {
        const value = overrides?.[c.code];
        return c.enoughCases && c.ratio !== null && typeof value === 'number' && Number.isFinite(value) ? { ...c, ratio: value } : c;
    });
}

/** Keep only overrides that name a known condition and hold a plausible ratio, from a user-editable URL. */
export function cleanOverrides(value) {
    if (!value || typeof value !== 'object' || Array.isArray(value)) return {};
    const out = {};
    for (const { code } of CONDITIONS) {
        const v = value[code];
        if (typeof v === 'number' && Number.isFinite(v) && v >= 0.2 && v <= 2.5) out[code] = Math.round(v * 1000) / 1000;
    }
    return out;
}

export const SLIDER_MIN = 0.6;
export const SLIDER_MAX = 1.5;

/** The fader's range for one condition: wide enough for its actual ratio and its peer median. */
export function faderRange(condition) {
    const values = [condition.ratio, condition.median].filter((v) => v !== null);
    return {
        min: Math.min(SLIDER_MIN, ...values.map((v) => Math.floor((v - 0.05) * 20) / 20)),
        max: Math.max(SLIDER_MAX, ...values.map((v) => Math.ceil((v + 0.05) * 20) / 20)),
    };
}

export const clamp = (value, lo, hi) => Math.min(hi, Math.max(lo, value));

/** A percentage from a fraction, to two decimals: 0.0074 -> "0.74%". */
export const pct = (fraction, digits = 2) => (fraction === null || fraction === undefined ? 'n/a' : `${(fraction * 100).toFixed(digits)}%`);

/** Percentage points between two fractions, signed: "+0.22 points". */
export function pointsChange(next, actual) {
    const diff = Math.round((next - actual) * 10000) / 100;
    if (diff === 0) return 'no change';
    return `${diff > 0 ? '+' : '−'}${Math.abs(diff).toFixed(2)} points`;
}

/** Dollars, rounded for reading: $1.2m, $380k, $9,400. */
export function money(value) {
    if (value === null || value === undefined || !Number.isFinite(value)) return 'n/a';
    const abs = Math.abs(value);
    if (abs >= 1e9) return `$${(value / 1e9).toFixed(1)}bn`;
    if (abs >= 1e6) return `$${(value / 1e6).toFixed(abs >= 1e8 ? 0 : 1)}m`;
    if (abs >= 1e4) return `$${Math.round(value / 1e3)}k`;
    return `$${Math.round(value).toLocaleString('en-US')}`;
}

/** "OROVILLE HOSPITAL (Oroville, CA)" -> "Oroville Hospital", keeping short words and initials sensible. */
export function displayName(hospital) {
    const name = String(hospital ?? '').replace(/\s*\([^)]*\)\s*(#\S+)?$/, '');
    const small = new Set(['of', 'and', 'the', 'at', 'in', 'for', 'on']);
    return name
        .toLowerCase()
        .split(/(\s+|-|\/)/)
        .map((word, i) => {
            if (/^\s+$|^-$|^\/$/.test(word)) return word;
            if (i > 0 && small.has(word)) return word;
            if (/^(st|mt|ft)$/.test(word)) return word[0].toUpperCase() + word.slice(1);
            if (/^[a-z]{2,4}$/.test(word) && !/[aeiouy]/.test(word)) return word.toUpperCase();
            return word.charAt(0).toUpperCase() + word.slice(1);
        })
        .join('');
}

/** "(Oroville, CA)" -> "Oroville, CA" */
export function placeOf(hospital) {
    const match = String(hospital ?? '').match(/\(([^)]*)\)\s*(#\S+)?$/);
    return match ? match[1] : '';
}

/** Search the roster by name, town, state or CMS number; best matches first. */
export function searchHospitals(roster, text, limit = 8) {
    const q = String(text ?? '').trim().toLowerCase();
    if (!q) return [];
    const words = q.split(/\s+/);
    const scored = [];
    for (const h of roster) {
        const hay = `${h.hospital} ${h.facilityId}`.toLowerCase();
        if (!words.every((w) => hay.includes(w))) continue;
        const score = (hay.startsWith(q) ? 0 : 1) + (h.facilityId === q ? -1 : 0);
        scored.push({ h, score });
    }
    scored.sort((a, b) => a.score - b.score || a.h.hospital.localeCompare(b.h.hospital));
    return scored.slice(0, limit).map((s) => s.h);
}

/** Roster rows as hospitals. */
export function rosterFromRows(rows) {
    return (rows ?? []).map((row) => ({
        facilityId: String(row.facility_id),
        hospital: String(row.hospital),
        state: row.state,
        fiscalYear: num(row.fiscal_year),
        penalty: num(row.penalty_pct) === null ? null : num(row.penalty_pct) / 100,
        factor: num(row.payment_adjustment_factor),
        neutralityModifier: num(row.neutrality_modifier),
        conditionsPenalised: num(row.conditions_penalised),
    }));
}
