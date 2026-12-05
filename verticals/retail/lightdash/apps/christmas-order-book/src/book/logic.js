// The run-up is the 14 weeks from 3 September to 9 December, the stretch the data covers in both 2010 and 2011.
export const WEEKS = 14;
const DAY = 86_400_000;

export const weekStart = (year, week) => new Date(Date.UTC(year, 8, 3) + (week - 1) * 7 * DAY);

// Whole weeks from the start of the run-up week to Christmas Day. The same in every year.
export const weeksToChristmas = (week) => Math.round((Date.UTC(2011, 11, 25) - weekStart(2011, week).getTime()) / (7 * DAY));

export const num = (value) => {
    const n = Number(value);
    return Number.isFinite(n) ? n : 0;
};

// Fourteen weeks in order, with zeros where the product did not sell.
export function fillWeeks(rows) {
    const byWeek = new Map(rows.map((row) => [num(row.run_up_week), row]));
    return Array.from({ length: WEEKS }, (_, i) => {
        const row = byWeek.get(i + 1);
        return { week: i + 1, units: num(row?.units), revenue: num(row?.revenue), orders: num(row?.orders), buyers: num(row?.buyers) };
    });
}

// What had already happened before the chosen week, and what was still to come from it onwards.
export function summarise(weeks, chosen) {
    const sum = (list, key) => list.reduce((total, w) => total + w[key], 0);
    const before = weeks.filter((w) => w.week < chosen);
    const totalUnits = sum(weeks, 'units');
    const totalBuyers = sum(weeks, 'buyers');
    const unitsBefore = sum(before, 'units');
    const buyersBefore = sum(before, 'buyers');
    const peak = weeks.reduce((top, w) => (w.units > (top?.units ?? 0) ? w : top), null);
    return {
        totalUnits,
        totalBuyers,
        totalRevenue: sum(weeks, 'revenue'),
        unitsBefore,
        buyersBefore,
        unitsFromHere: totalUnits - unitsBefore,
        shareBefore: totalUnits ? unitsBefore / totalUnits : 0,
        buyerShareBefore: totalBuyers ? buyersBefore / totalBuyers : 0,
        peakWeek: peak ? peak.week : null,
    };
}

// A stamp for the order, from the share of shops that had already placed their first order.
export function verdict(buyerShareBefore) {
    // Words only: the stamp is always ink, so no colour tells the reader an order week was good or bad.
    if (buyerShareBefore < 0.25) return { label: 'Ahead of the rush' };
    if (buyerShareBefore < 0.6) return { label: 'With the crowd' };
    if (buyerShareBefore < 0.9) return { label: 'Cutting it fine' };
    return { label: 'Last through the door' };
}

// The retailer wrote product names in capitals. Lower them, keeping Christmas as a proper noun.
export function titleCase(name) {
    const lower = String(name ?? '').toLowerCase().replace(/\s+/g, ' ').trim();
    return (lower.charAt(0).toUpperCase() + lower.slice(1)).replace(/\bchristmas\b/g, 'Christmas').replace(/\bxmas\b/g, 'Xmas');
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export const shortDate = (date) => `${date.getUTCDate()} ${MONTHS[date.getUTCMonth()]}`;
export const whole = (n) => Math.round(n).toLocaleString('en-GB');
export const percent = (share) => `${Math.round(share * 100)}%`;
