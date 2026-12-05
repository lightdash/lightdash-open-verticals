import test from 'node:test';
import assert from 'node:assert/strict';
import { fillWeeks, weekStart, weeksToChristmas, summarise, verdict, titleCase } from '../src/book/logic.js';

test('week 1 starts on 3 September and week 14 on 3 December', () => {
    assert.equal(weekStart(2011, 1).toISOString().slice(0, 10), '2011-09-03');
    assert.equal(weekStart(2011, 14).toISOString().slice(0, 10), '2011-12-03');
});

test('weeks to Christmas counts from the start of the week', () => {
    assert.equal(weeksToChristmas(1), 16);
    assert.equal(weeksToChristmas(14), 3);
});

test('weeks with no sales are filled with zeros', () => {
    const weeks = fillWeeks([{ run_up_week: 3, units: 10, revenue: 5, orders: 2, buyers: 2 }]);
    assert.equal(weeks.length, 14);
    assert.deepEqual(weeks[0], { week: 1, units: 0, revenue: 0, orders: 0, buyers: 0 });
    assert.equal(weeks[2].units, 10);
});

test('summary splits the season at the chosen week', () => {
    const weeks = fillWeeks([
        { run_up_week: 2, units: 100, revenue: 50, orders: 4, buyers: 4 },
        { run_up_week: 5, units: 300, revenue: 150, orders: 10, buyers: 6 },
        { run_up_week: 9, units: 100, revenue: 50, orders: 5, buyers: 0 },
    ]);
    const s = summarise(weeks, 5);
    assert.equal(s.totalUnits, 500);
    assert.equal(s.unitsBefore, 100);
    assert.equal(s.shareBefore, 0.2);
    assert.equal(s.buyersBefore, 4);
    assert.equal(s.totalBuyers, 10);
    assert.equal(s.peakWeek, 5);
    assert.equal(s.unitsFromHere, 400);
});

test('a product with no sales gives zero shares, not NaN', () => {
    const s = summarise(fillWeeks([]), 7);
    assert.equal(s.shareBefore, 0);
    assert.equal(s.buyerShareBefore, 0);
    assert.equal(s.peakWeek, null);
});

test('verdict follows how many shops ordered first', () => {
    assert.equal(verdict(0.1).label, 'Ahead of the rush');
    assert.equal(verdict(0.5).label, 'With the crowd');
    assert.equal(verdict(0.8).label, 'Cutting it fine');
    assert.equal(verdict(0.95).label, 'Last through the door');
    // No colour judges the week: every verdict is words only.
    for (const share of [0.1, 0.5, 0.8, 0.95]) assert.deepEqual(Object.keys(verdict(share)), ['label']);
});

test('product names are tidied from capitals', () => {
    assert.equal(titleCase("PAPER CHAIN KIT 50'S CHRISTMAS"), "Paper chain kit 50's Christmas");
});
