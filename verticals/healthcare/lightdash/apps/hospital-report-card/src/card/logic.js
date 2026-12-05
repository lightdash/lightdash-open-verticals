// Pure helpers for the report card: no React, so `node --test` can run them.

export const num = (value) => {
    if (value === null || value === undefined || value === '') return null;
    const n = Number(value);
    return Number.isFinite(n) ? n : null;
};

export const bool = (value) => value === true || value === 'true' || value === 1 || value === '1';

export const STATES = {
    AL: 'Alabama', AK: 'Alaska', AZ: 'Arizona', AR: 'Arkansas', CA: 'California', CO: 'Colorado', CT: 'Connecticut', DE: 'Delaware',
    DC: 'District of Columbia', FL: 'Florida', GA: 'Georgia', HI: 'Hawaii', ID: 'Idaho', IL: 'Illinois', IN: 'Indiana', IA: 'Iowa',
    KS: 'Kansas', KY: 'Kentucky', LA: 'Louisiana', ME: 'Maine', MD: 'Maryland', MA: 'Massachusetts', MI: 'Michigan', MN: 'Minnesota',
    MS: 'Mississippi', MO: 'Missouri', MT: 'Montana', NE: 'Nebraska', NV: 'Nevada', NH: 'New Hampshire', NJ: 'New Jersey',
    NM: 'New Mexico', NY: 'New York', NC: 'North Carolina', ND: 'North Dakota', OH: 'Ohio', OK: 'Oklahoma', OR: 'Oregon',
    PA: 'Pennsylvania', RI: 'Rhode Island', SC: 'South Carolina', SD: 'South Dakota', TN: 'Tennessee', TX: 'Texas', UT: 'Utah',
    VT: 'Vermont', VA: 'Virginia', WA: 'Washington', WV: 'West Virginia', WI: 'Wisconsin', WY: 'Wyoming', PR: 'Puerto Rico',
    GU: 'Guam', VI: 'the US Virgin Islands', AS: 'American Samoa', MP: 'the Northern Mariana Islands',
};
export const stateName = (code) => STATES[code] ?? code;

export const CONDITION_ORDER = ['AMI', 'HF', 'PN', 'COPD', 'CABG', 'HIP-KNEE'];

/** "OROVILLE HOSPITAL (Oroville, CA)" -> "Oroville Hospital". */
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

export function ordinal(n) {
    const rem100 = n % 100;
    if (rem100 >= 11 && rem100 <= 13) return `${n}th`;
    return `${n}${{ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] ?? 'th'}`;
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
        scored.push({ h, score: (hay.startsWith(q) ? 0 : 1) + (h.facilityId === q ? -1 : 0) });
    }
    scored.sort((a, b) => a.score - b.score || a.h.hospital.localeCompare(b.h.hospital));
    return scored.slice(0, limit).map((s) => s.h);
}

/**
 * Where `value` stands among `values` (the hospital's own value included). `better` is the share of the other
 * hospitals it does better than, ties counting half; `rank` is 1 for the best. Null when the hospital has no value.
 */
export function standing(values, value, higherIsBetter) {
    if (value === null || value === undefined) return null;
    const others = values.filter((v) => v !== null && v !== undefined);
    const n = others.length;
    let ahead = 0;
    let behind = 0;
    for (const v of others) {
        if (higherIsBetter ? v > value : v < value) ahead += 1;
        else if (higherIsBetter ? v < value : v > value) behind += 1;
    }
    const ties = n - ahead - behind - 1; // others equal to this hospital
    return {
        n,
        rank: ahead + 1,
        better: n > 1 ? (behind + ties / 2) / (n - 1) : null,
    };
}

/** Lower and upper thirds of the hospitals' Medicare stays, for the size bands. */
export function sizeCuts(discharges) {
    const sorted = discharges.filter((d) => d !== null && d > 0).sort((a, b) => a - b);
    if (sorted.length < 3) return null;
    const at = (p) => sorted[Math.floor(p * (sorted.length - 1))];
    return { low: at(1 / 3), high: at(2 / 3) };
}

export function sizeBand(discharges, cuts) {
    if (discharges === null || discharges === undefined || !cuts) return null;
    if (discharges <= cuts.low) return 'smaller';
    if (discharges <= cuts.high) return 'mid-sized';
    return 'larger';
}

export const MEASURES = [
    { key: 'penalty', label: 'Readmissions penalty', higherIsBetter: false, format: (v) => `${v.toFixed(2)}%` },
    { key: 'stars', label: 'Overall star rating', higherIsBetter: true, format: (v) => `${v} of 5` },
    { key: 'vbp', label: 'Value-based purchasing score', higherIsBetter: true, format: (v) => `${v.toFixed(1)} of 100` },
    { key: 'hac', label: 'Hospital-acquired condition score', higherIsBetter: false, format: (v) => v.toFixed(2) },
];

/** Every programme hospital with the four things the report card ranks it on, joined on CMS number. */
export function buildPeers({ roster, hac, vbp, size }) {
    const hacBy = new Map((hac ?? []).map((r) => [String(r.facility_id), r]));
    const vbpBy = new Map((vbp ?? []).map((r) => [String(r.facility_id), r]));
    const sizeBy = new Map((size ?? []).map((r) => [String(r.facility_id), r]));
    const cuts = sizeCuts([...sizeBy.values()].map((r) => num(r.discharges)));
    const hospitals = (roster ?? []).map((r) => {
        const id = String(r.facility_id);
        const stays = num(sizeBy.get(id)?.discharges);
        return {
            facilityId: id,
            hospital: String(r.hospital),
            state: r.state,
            peerGroup: num(r.peer_group),
            fiscalYear: num(r.fiscal_year),
            penalty: num(r.penalty_pct),
            stars: num(r.overall_rating),
            conditionsPenalised: num(r.conditions_penalised),
            lowIncomePct: num(r.low_income_patient_pct),
            ownershipGroup: r.ownership_group ?? null,
            vbp: num(vbpBy.get(id)?.total_performance_score),
            hac: num(hacBy.get(id)?.total_hac_score),
            stays,
            size: sizeBand(stays, cuts),
        };
    });
    return { hospitals, cuts };
}

/** The groups a hospital is compared with: the whole programme, its state, its CMS peer group and its size. */
export function peerSets(hospitals, me, cuts) {
    const sets = [
        { key: 'all', label: 'Every hospital in the programme', short: 'Nationally', members: hospitals },
        { key: 'state', label: `Hospitals in ${stateName(me.state)}`, short: stateName(me.state), members: hospitals.filter((h) => h.state === me.state) },
        {
            key: 'peer',
            label: `CMS peer group ${me.peerGroup} of 5, by share of low-income patients`,
            short: `Peer group ${me.peerGroup}`,
            members: hospitals.filter((h) => h.peerGroup === me.peerGroup),
        },
    ];
    if (me.size && cuts) {
        const span = me.size === 'smaller' ? `up to ${Math.round(cuts.low).toLocaleString('en-US')}`
            : me.size === 'larger' ? `over ${Math.round(cuts.high).toLocaleString('en-US')}`
                : `${Math.round(cuts.low).toLocaleString('en-US')} to ${Math.round(cuts.high).toLocaleString('en-US')}`;
        sets.push({
            key: 'size',
            label: `The ${me.size} third of hospitals: ${span} Medicare stays a year`,
            short: `${me.size.charAt(0).toUpperCase()}${me.size.slice(1)} hospitals`,
            members: hospitals.filter((h) => h.size === me.size),
        });
    }
    return sets.map((set) => ({
        ...set,
        standings: Object.fromEntries(MEASURES.map((m) => [m.key, standing(set.members.map((h) => h[m.key]), me[m.key], m.higherIsBetter)])),
    }));
}

/** Rows from the conditions query, in CMS's order, each with a plain verdict. */
export function conditionsFromRows(rows) {
    return (rows ?? [])
        .map((row) => {
            const ratio = num(row.excess_readmission_ratio);
            const median = num(row.peer_group_median_ratio);
            const enough = bool(row.has_enough_cases);
            const penalised = bool(row.is_penalised);
            let verdict = 'Too few cases';
            if (enough && ratio !== null && median !== null) verdict = penalised ? 'Penalised' : 'No penalty';
            return {
                code: String(row.condition_code),
                name: String(row.condition ?? row.condition_code),
                cases: num(row.eligible_discharges),
                ratio,
                median,
                penalised,
                measured: enough && ratio !== null,
                verdict,
                share: num(row.share_of_payments_pct),
                predicted: num(row.predicted_readmission_rate),
                expected: num(row.expected_readmission_rate),
            };
        })
        .sort((a, b) => CONDITION_ORDER.indexOf(a.code) - CONDITION_ORDER.indexOf(b.code));
}

/** The measures it does best and worst on, by the share of measured hospitals it beats. */
export function bestAndWorst(rows, count = 4) {
    const scored = (rows ?? [])
        .map((r) => ({
            id: String(r.measure_id),
            measure: String(r.measure),
            group: r.measure_group,
            unit: r.unit,
            score: num(r.score),
            better: num(r.better_than_pct_of_hospitals),
        }))
        .filter((r) => r.better !== null && r.score !== null);
    const sorted = [...scored].sort((a, b) => b.better - a.better || a.measure.localeCompare(b.measure));
    const best = sorted.slice(0, count);
    const worst = sorted.slice(-count).reverse().filter((r) => !best.includes(r));
    return { best, worst, measured: scored.length };
}

/** A score in its unit: "11.2%", "142 minutes", "0.98". */
export function scoreText(score, unit) {
    if (score === null) return 'n/a';
    const u = String(unit ?? '').trim();
    const digits = Math.abs(score) >= 100 ? 0 : 1;
    if (u === '%') return `${score.toFixed(digits)}%`;
    if (u === 'stars') return `${score} of 5 stars`;
    if (!u || u === 'ratio' || u === 'score') return score.toFixed(2);
    return `${score.toFixed(digits)} ${u}`;
}

/**
 * The note under the readmissions penalty mark. Leaves out any count CMS did not report, so it never prints
 * "null of 6".
 */
export function penaltyNote(me, detail) {
    const parts = [];
    if (me.penalty === null || me.penalty === undefined) {
        parts.push(`CMS reported no readmissions penalty for it in fiscal year ${me.fiscalYear}.`);
    } else if (me.penalty === 0) {
        parts.push('No cut: no condition above its peers.');
    } else {
        parts.push('Cut from base Medicare payments, out of a possible 3%.');
        if (me.conditionsPenalised !== null && me.conditionsPenalised !== undefined) {
            parts.push(`Penalised on ${me.conditionsPenalised} of 6 conditions.`);
        }
    }
    const years = detail?.yearsInProgramme;
    const penalised = detail?.yearsPenalised;
    if (years && penalised !== null && penalised !== undefined) {
        parts.push(`Penalised in ${penalised} of ${years} years since 2019.`);
    }
    return parts.join(' ');
}

/** One sentence, like a newspaper standfirst, that sums the report card up. */
export function standfirst({ name, me, state, hac, vbp }) {
    const parts = [];
    if (me.penalty === null) {
        parts.push(`${name} has no readmissions figure for fiscal year ${me.fiscalYear}`);
    } else if (me.penalty === 0) {
        parts.push(`Medicare pays ${name} in full for readmissions in fiscal year ${me.fiscalYear}`);
    } else {
        const where = state?.standings?.penalty;
        let rel = '';
        if (me.penalty >= 3) rel = ', the most the law allows';
        else if (where && where.better !== null && where.better >= 0.5) rel = `, a smaller cut than ${Math.round(where.better * 100)}% of hospitals in ${stateName(me.state)} get`;
        else if (where && where.better !== null) rel = `, a larger cut than ${Math.round((1 - where.better) * 100)}% of hospitals in ${stateName(me.state)} get`;
        parts.push(`Medicare cuts ${name}'s payments by ${me.penalty.toFixed(2)}% for readmissions in fiscal year ${me.fiscalYear}${rel}`);
    }
    const second = [];
    if (hac) {
        const also = me.penalty ? 'also ' : '';
        second.push(hac.penalised ? `it is ${also}among the quarter cut by 1% for infections and injuries caught in hospital` : 'it escapes the 1% cut for infections and injuries caught in hospital');
    }
    if (vbp?.score !== null && vbp?.score !== undefined) second.push(`scores ${vbp.score.toFixed(0)} of 100 for value-based purchasing`);
    const tail = second.length ? `. In fiscal year ${hac?.fiscalYear ?? vbp?.fiscalYear}, ${second.join(' and ')}.` : '.';
    return parts.join('') + tail;
}

