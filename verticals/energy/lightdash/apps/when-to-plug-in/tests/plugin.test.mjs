import test from 'node:test';
import assert from 'node:assert/strict';
import { APPLIANCES, baselineGrams, clockTime, runGrams } from '../src/lib/plugin.js';

const flat = (co2, n = 48) => Array.from({ length: n }, (_, i) => ({ slot: i, time: `${String(Math.floor(i / 2)).padStart(2, '0')}:${i % 2 ? '30' : '00'}`, co2 }));
const full = APPLIANCES.find((a) => a.id === 'ev_full');
const topup = APPLIANCES.find((a) => a.id === 'ev_topup');

test('on a flat day an 8 hour charge costs the same whenever it starts, so 18:00 is no better or worse', () => {
    const points = flat(50);
    const i18 = points.findIndex((p) => p.time === '18:00');
    // Only 6 of the 8 hours fit between 18:00 and midnight. The 18:00 figure is scaled up to the whole run.
    assert.equal(baselineGrams(points, i18, full), runGrams(points, 0, full));
});

test('a run that fits after 18:00 is not scaled', () => {
    const points = flat(50);
    const i18 = points.findIndex((p) => p.time === '18:00');
    assert.equal(baselineGrams(points, i18, topup), runGrams(points, i18, topup));
});

test('a day with no 18:00 has no baseline', () => {
    assert.equal(baselineGrams(flat(50, 10), -1, topup), null);
});

test('hours as a number become a clock time on the half hour', () => {
    assert.equal(clockTime(2.5), '02:30');
    assert.equal(clockTime(11), '11:00');
    assert.equal(clockTime(0), '00:00');
});
