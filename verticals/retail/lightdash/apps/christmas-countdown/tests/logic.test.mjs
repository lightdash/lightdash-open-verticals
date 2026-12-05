import test from 'node:test';
import assert from 'node:assert/strict';
import {
    FIRST_DAY, LAST_DAY, buildSeries, clampDay, countdownWords, currentSeason, dataNote, dayName, longDate, newestDate, peakOf,
    todayIso, weekOf, times,
} from '../src/countdown/logic.js';

const row = (series, season, date, days, value, bf) => ({
    series, series_group: 'category', series_order: 1, season, spend_date: date, days_to_christmas: days,
    black_friday: bf, average_against_october: value,
});

test('the window runs from 1 November to 6 January', () => {
    assert.equal(FIRST_DAY, 54);
    assert.equal(LAST_DAY, -12);
});

test('rows become one line per season, keyed by days to Christmas', () => {
    const series = buildSeries([
        row('Shopping', 2025, '2025-12-01', 24, 1.5, '2025-11-28'),
        row('Shopping', 2025, '2025-12-24', 1, 1.4, '2025-11-28'),
        row('Shopping', 2026, '2026-11-15', 40, 1.1, '2026-11-27'),
        row('Groceries', 2025, '2025-12-24', 1, 1.3, '2025-11-28'),
    ]);
    const shopping = series.find((s) => s.name === 'Shopping');
    assert.deepEqual(shopping.seasons.map((s) => s.season), [2025, 2026]);
    assert.equal(shopping.seasons[0].byDay.get(24).value, 1.5);
    assert.equal(shopping.seasons[0].blackFriday, '2025-11-28');
    assert.equal(shopping.seasons[1].lastDay, 40);
});

test('series are ordered all spending first, then categories, then ages', () => {
    const series = buildSeries([
        { ...row('Aged 55 and over', 2025, '2025-12-24', 1, 1, '2025-11-28'), series_order: 2, series_group: 'age' },
        row('Shopping', 2025, '2025-12-24', 1, 1, '2025-11-28'),
        { ...row('All spending', 2025, '2025-12-24', 1, 1, '2025-11-28'), series_order: 0 },
    ]);
    assert.deepEqual(series.map((s) => s.name), ['All spending', 'Shopping', 'Aged 55 and over']);
});

test('the peak is the highest day up to Christmas Day, labelled by its week', () => {
    const [shopping] = buildSeries([
        row('Shopping', 2025, '2025-12-01', 24, 1.51, '2025-11-28'),
        row('Shopping', 2025, '2025-12-24', 1, 1.5, '2025-11-28'),
        row('Shopping', 2025, '2025-12-27', -2, 1.9, '2025-11-28'),
    ]);
    const peak = peakOf(shopping.seasons[0]);
    assert.equal(peak.date, '2025-12-01');
    assert.equal(peak.week, 'Black Friday week');
});

test('weeks are named the same way as the peaks table', () => {
    assert.equal(weekOf('2025-12-04', '2025-11-28'), 'Black Friday week');
    assert.equal(weekOf('2025-12-05', '2025-11-28'), 'Another week');
    assert.equal(weekOf('2025-12-18', '2025-11-28'), 'Christmas week');
    assert.equal(weekOf('2025-12-24', '2025-11-28'), 'Christmas week');
    assert.equal(weekOf('2025-12-17', '2025-11-28'), 'Another week');
});

test('a chosen day outside the window falls back to the given default', () => {
    assert.equal(clampDay(30, 40), 30);
    assert.equal(clampDay(99, 40), 40);
    assert.equal(clampDay('x', 40), 40);
});

test('days and multiples read as plain words', () => {
    assert.equal(dayName('2025-12-01'), 'Mon 1 Dec');
    assert.equal(times(1.512), '1.51×');
});

test('a season is complete only when the model says it reaches Christmas Day', () => {
    const [shopping] = buildSeries([
        { ...row('Shopping', 2025, '2025-12-24', 1, 1.4, '2025-11-28'), is_complete_season: true },
        { ...row('Shopping', 2026, '2026-11-23', 32, 1.1, '2026-11-27'), is_complete_season: false },
    ]);
    assert.deepEqual(shopping.seasons.map((s) => s.complete), [true, false]);
});

test('this Christmas comes from today, not from the newest season in the data', () => {
    assert.equal(currentSeason('2026-12-05'), 2026);
    assert.equal(currentSeason('2026-10-15'), 2026);
    assert.equal(currentSeason('2027-01-06'), 2026);
    assert.equal(currentSeason('2027-01-07'), 2027);
    assert.equal(todayIso(new Date(2026, 11, 5, 23, 30)), '2026-12-05');
});

test('the newest date is the latest day in any series', () => {
    const series = buildSeries([
        row('Shopping', 2025, '2025-12-24', 1, 1.4, '2025-11-28'),
        row('Shopping', 2026, '2026-11-20', 35, 1.1, '2026-11-27'),
        row('Groceries', 2026, '2026-11-23', 32, 1.0, '2026-11-27'),
    ]);
    assert.equal(newestDate(series), '2026-11-23');
    assert.equal(newestDate([]), null);
});

test('the data note says how far the data runs, counted against Christmas', () => {
    assert.equal(longDate('2026-11-23'), '23 November 2026');
    assert.equal(countdownWords(32), '32 days before Christmas');
    assert.equal(dataNote('2026-11-23', 2026, true),
        "Data runs to 23 November 2026, 32 days before Christmas. Revolut's figures are published a few weeks behind.");
    assert.equal(dataNote('2027-01-03', 2026, true),
        "Data runs to 3 January 2027, 9 days after Christmas. Revolut's figures are published a few weeks behind.");
});

test('a Christmas with no rows yet is said plainly, not drawn as last year', () => {
    assert.equal(dataNote('2026-10-20', 2026, false),
        'Data runs to 20 October 2026. Christmas 2026 has no spending published yet, so every line here is an earlier Christmas.');
    assert.equal(dataNote(null, 2026, false), 'No spending data has been loaded yet.');
});
