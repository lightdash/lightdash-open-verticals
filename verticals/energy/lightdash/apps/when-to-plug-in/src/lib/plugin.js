export const APPLIANCES = [
    { id: 'ev_topup', label: 'EV top-up', hours: 4, kw: 7 },
    { id: 'ev_full', label: 'Full EV charge', hours: 8, kw: 7 },
    { id: 'wash', label: 'Wash cycle', hours: 2, kw: 1 },
    { id: 'dishwasher', label: 'Dishwasher', hours: 1.5, kw: 1.2 },
];

export const FRANCE = 'FR';

export function slotsFor(appliance) {
    return Math.round(appliance.hours * 2);
}

// CO2 for a run: sum over its half hours of kW x 0.5 h x g per kWh.
export function runGrams(points, startIdx, appliance) {
    const n = slotsFor(appliance);
    let total = 0;
    for (let i = startIdx; i < startIdx + n && i < points.length; i++) {
        total += appliance.kw * 0.5 * points[i].co2;
    }
    return total;
}

// The same run started at 18:00, for comparison. A long run from 18:00 can pass midnight, where the day's data stops:
// the part that fits is scaled up to the whole run, so the two figures always cover the same number of hours.
export function baselineGrams(points, i18, appliance) {
    if (i18 < 0) return null;
    const n = slotsFor(appliance);
    const fits = Math.min(n, points.length - i18);
    return fits > 0 ? (runGrams(points, i18, appliance) * n) / fits : null;
}

// 2.5 hours into the day is 02:30, not 03:00: the cleanest window can start on a half hour.
export function clockTime(hours) {
    const halfHours = Math.round(Number(hours) * 2);
    return `${String(Math.floor(halfHours / 2)).padStart(2, '0')}:${halfHours % 2 ? '30' : '00'}`;
}

export function maxStart(points, appliance) {
    return Math.max(0, points.length - slotsFor(appliance));
}

export function cleanestStart(points, appliance) {
    let best = 0;
    let bestG = Infinity;
    for (let s = 0; s <= maxStart(points, appliance); s++) {
        const g = runGrams(points, s, appliance);
        if (g < bestG) {
            bestG = g;
            best = s;
        }
    }
    return best;
}

export function formatGrams(g) {
    if (g >= 10000) return `${(g / 1000).toFixed(1)} kg`;
    if (g >= 1000) return `${(g / 1000).toFixed(2)} kg`;
    return `${Math.round(g)} g`;
}

export function dayLabel(iso) {
    const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
    const months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
    return `${d} ${months[m - 1]} ${y}`;
}

// The day picker lists every complete day since January 2023, newest first. Lightdash will not return more than 5,000
// rows, which covers the data to 2036. If the list ever fills the limit, the oldest days are missing: say so.
export const DAY_LIMIT = 5000;

export function dayList(rows, limit = DAY_LIMIT) {
    const days = (rows ?? []).map((r) => String(r.local_date));
    return { days, earliest: days[days.length - 1] ?? null, truncated: (rows ?? []).length >= limit };
}
