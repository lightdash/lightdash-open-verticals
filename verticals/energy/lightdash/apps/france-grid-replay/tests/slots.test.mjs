import test from 'node:test';
import assert from 'node:assert/strict';
import { slotCount, clampIndex, defaultIndex, indexForSlot } from '../src/grid/slots.js';

const day = (slots) => slots.map((slot) => ({ slot, local_time: `${String(Math.floor(slot / 2)).padStart(2, '0')}:${slot % 2 ? '30' : '00'}` }));

test('a clock-change day keeps its real half hours', () => {
    const rows = day(Array.from({ length: 46 }, (_, i) => i));
    assert.equal(slotCount(rows), 46);
    assert.equal(clampIndex(47, rows), 45);
});

test('a negative or missing position clamps to the first half hour', () => {
    const rows = day([0, 1, 2]);
    assert.equal(clampIndex(-3, rows), 0);
    assert.equal(clampIndex(undefined, rows), 0);
    assert.equal(clampIndex('abc', rows), 0);
});

test('the default position is 18:00 when the day has it', () => {
    const rows = day(Array.from({ length: 48 }, (_, i) => i));
    assert.equal(rows[defaultIndex(rows)].local_time, '18:00');
});

test('the default position falls back to the last half hour of a short day', () => {
    assert.equal(defaultIndex(day([0])), 0);
    assert.equal(defaultIndex(day([0, 1, 2, 3])), 3);
});

test('a day with a missing half hour maps a slot to the nearest row at or before it', () => {
    // 1 January 2026: RTE published no row for midnight, so the day starts at slot 1.
    const rows = day([1, 2, 3, 5]);
    assert.equal(indexForSlot(0, rows), 0);
    assert.equal(indexForSlot(3, rows), 2);
    assert.equal(indexForSlot(4, rows), 2);
    assert.equal(indexForSlot(99, rows), 3);
});

test('an empty day has no position', () => {
    assert.equal(slotCount([]), 0);
    assert.equal(clampIndex(5, []), 0);
    assert.equal(defaultIndex([]), 0);
    assert.equal(indexForSlot(5, []), 0);
});
