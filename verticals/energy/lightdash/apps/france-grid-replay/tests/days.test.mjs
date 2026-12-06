import test from 'node:test';
import assert from 'node:assert/strict';
import { COVERAGE_NOTES, DAY_LIMIT } from '../src/grid/constants.js';

test('the day list has room for every day from January 2023 to the end of 2035', () => {
    const days = (Date.UTC(2035, 11, 31) - Date.UTC(2023, 0, 1)) / 86400000 + 1;
    assert.ok(days < DAY_LIMIT, `${days} days need a limit above ${DAY_LIMIT}`);
});

test('the coverage notes say what the data is not', () => {
    const text = COVERAGE_NOTES.join(' ');
    assert.match(text, /real-time estimates/);
    assert.match(text, /commercial exchanges/);
    assert.doesNotMatch(text, /—/);
});
