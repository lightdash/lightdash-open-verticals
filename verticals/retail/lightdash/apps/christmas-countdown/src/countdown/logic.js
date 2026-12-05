// Pure helpers for the countdown: no React, so node --test can run them.

// 1 November is 54 days before Christmas Day and 6 January 12 days after.
export const FIRST_DAY = 54;
export const LAST_DAY = -12;

const DAY_MS = 86400000;
const MONTH_NAMES = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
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
        if (!series.seasons.has(season)) {
            series.seasons.set(season, { season, blackFriday: isoDay(row.black_friday), complete: row.is_complete_season === true || row.is_complete_season === 'true', byDay: new Map() });
        }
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

/** Where a day sits against Christmas, in words. A day of the run-up, not a live countdown from today. */
export function countdownWords(days) {
    if (days > 1) return `${days} days before Christmas`;
    if (days === 1) return 'Christmas Eve';
    if (days === 0) return 'Christmas Day';
    if (days === -1) return 'Boxing Day';
    return `${-days} days after Christmas`;
}

/** A date as `23 November 2026`. */
export function longDate(iso) {
    return `${Number(iso.slice(8, 10))} ${MONTH_NAMES[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;
}

/** Today's local date as `YYYY-MM-DD`. */
export function todayIso(now = new Date()) {
    const pad = (n) => String(n).padStart(2, '0');
    return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

/**
 * The Christmas we are in or heading for on `today`: 1 to 6 January still belong to the Christmas before, as in
 * the model; from 7 January the next Christmas is this year's.
 */
export function currentSeason(today) {
    const year = Number(today.slice(0, 4));
    return today.slice(5, 7) === '01' && Number(today.slice(8, 10)) <= 6 ? year - 1 : year;
}

/** The newest day with spending in any series, as `YYYY-MM-DD`, or null when nothing has loaded. */
export function newestDate(series) {
    let newest = null;
    for (const s of series) for (const season of s.seasons) for (const point of season.byDay.values()) {
        if (!newest || point.date > newest) newest = point.date;
    }
    return newest;
}

/**
 * The line under the headline: how far the data runs, and whether this Christmas has any data yet.
 * `newest` is the newest data day, `season` this Christmas by today's date, `hasSeason` whether it has rows.
 */
export function dataNote(newest, season, hasSeason) {
    if (!newest) return 'No spending data has been loaded yet.';
    const days = daysBetween(newest, dateFor(currentSeason(newest), 0));
    const runsTo = `Data runs to ${longDate(newest)}`;
    const where = currentSeason(newest) === season && days >= LAST_DAY && days <= FIRST_DAY ? `, ${countdownWords(days)}` : '';
    if (!hasSeason) return `${runsTo}. Christmas ${season} has no spending published yet, so every line here is an earlier Christmas.`;
    return `${runsTo}${where}. Revolut's figures are published a few weeks behind.`;
}
