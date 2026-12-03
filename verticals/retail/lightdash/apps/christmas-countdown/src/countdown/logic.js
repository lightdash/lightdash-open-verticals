// Pure helpers for the countdown: no React, so node --test can run them.

// 1 November is 54 days before Christmas Day and 6 January 12 days after.
export const FIRST_DAY = 54;
export const LAST_DAY = -12;

const DAY_MS = 86400000;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

export const num = (value) => (value === null || value === undefined || value === '' ? null : Number(value));

/** A date value from the query (string, timestamp or Date) as `YYYY-MM-DD`. */
export function isoDay(value) {
    if (value instanceof Date) return value.toISOString().slice(0, 10);
    return String(value).slice(0, 10);
}

const toUtc = (iso) => Date.UTC(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)) - 1, Number(iso.slice(8, 10)));
const daysBetween = (from, to) => Math.round((toUtc(to) - toUtc(from)) / DAY_MS);

/** One entry per series, each with one line per season keyed by days to Christmas. */
export function buildSeries(rows) {
    const bySeries = new Map();
    for (const row of rows) {
        const name = String(row.series);
        if (!bySeries.has(name)) bySeries.set(name, { name, group: row.series_group, order: num(row.series_order), seasons: new Map() });
        const series = bySeries.get(name);
        const season = num(row.season);
        if (!series.seasons.has(season)) series.seasons.set(season, { season, blackFriday: isoDay(row.black_friday), byDay: new Map() });
        const days = num(row.days_to_christmas);
        series.seasons.get(season).byDay.set(days, { days, date: isoDay(row.spend_date), value: num(row.average_against_october) });
    }
    return [...bySeries.values()]
        .map((series) => ({
            ...series,
            seasons: [...series.seasons.values()]
                .sort((a, b) => a.season - b.season)
                .map((season) => ({ ...season, lastDay: Math.min(...season.byDay.keys()) })),
        }))
        .sort((a, b) => a.order - b.order || a.name.localeCompare(b.name));
}

/** Which week a day's 7-day average belongs to: Black Friday week, Christmas week (18 to 24 December) or another. */
export function weekOf(date, blackFriday) {
    const sinceBlackFriday = daysBetween(blackFriday, date);
    if (sinceBlackFriday >= 0 && sinceBlackFriday <= 6) return 'Black Friday week';
    const toChristmas = daysBetween(date, `${date.slice(0, 4)}-12-25`);
    if (date.slice(5, 7) === '12' && toChristmas >= 1 && toChristmas <= 7) return 'Christmas week';
    return 'Another week';
}

/** The highest day from 1 November to Christmas Day, or null when the season has none yet. */
export function peakOf(season) {
    let best = null;
    for (const point of season.byDay.values()) {
        if (point.days < 0 || point.value === null) continue;
        if (!best || point.value > best.value) best = point;
    }
    return best && { ...best, week: weekOf(best.date, season.blackFriday) };
}

export function clampDay(value, fallback) {
    return Number.isInteger(value) && value <= FIRST_DAY && value >= LAST_DAY ? value : fallback;
}

export function dayName(iso) {
    const day = new Date(toUtc(iso));
    return `${WEEKDAYS[day.getUTCDay()]} ${day.getUTCDate()} ${MONTHS[day.getUTCMonth()]}`;
}

/** The date `days` before Christmas in `season`'s calendar, as `YYYY-MM-DD`. */
export function dateFor(season, days) {
    return new Date(Date.UTC(season, 11, 25) - days * DAY_MS).toISOString().slice(0, 10);
}

export const times = (value) => (value === null || value === undefined ? '–' : `${value.toFixed(2)}×`);

export function countdownWords(days) {
    if (days > 1) return `${days} days to Christmas`;
    if (days === 1) return 'Christmas Eve';
    if (days === 0) return 'Christmas Day';
    if (days === -1) return 'Boxing Day';
    return `${-days} days after Christmas`;
}
