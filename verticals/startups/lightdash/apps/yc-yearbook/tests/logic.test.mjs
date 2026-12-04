import test from 'node:test';
import assert from 'node:assert/strict';
import {
    batchesFromRows, companiesFromRows, groupByStatus, matches, money, neighbours, outcome, pickBatch, place, standfirst,
    tileSize, wholeShares, yearsOn,
} from '../src/yearbook/logic.js';

const row = (batch, counts) => ({
    batch, batch_year: Number(batch.split(' ')[1]), season: batch.split(' ')[0],
    total_companies: counts.reduce((s, n) => s + n, 0),
    public_companies: counts[0], acquired_companies: counts[1], active_companies: counts[2], inactive_companies: counts[3], ai_companies: 1,
});

test('batches sort by year then season, and rows without a batch are dropped', () => {
    const batches = batchesFromRows([row('Fall 2024', [0, 4, 86, 4]), row('Winter 2016', [0, 24, 58, 40]), row('Summer 2024', [0, 8, 230, 10]), { batch: null }]);
    assert.deepEqual(batches.map((b) => b.name), ['Winter 2016', 'Summer 2024', 'Fall 2024']);
    assert.equal(batches[0].total, 122);
});

test('the link picks the class, falling back to the default and then the newest', () => {
    const batches = batchesFromRows([row('Winter 2016', [0, 1, 1, 1]), row('Summer 2024', [0, 1, 1, 1])]);
    assert.equal(pickBatch(batches, 'Summer 2024').name, 'Summer 2024');
    assert.equal(pickBatch(batches, 'nonsense').name, 'Winter 2016');
    assert.equal(pickBatch(batches.slice(1), 'nonsense').name, 'Summer 2024');
    assert.equal(pickBatch([], 'x'), null);
    assert.equal(neighbours(batches, batches[0]).previous, null);
    assert.equal(neighbours(batches, batches[0]).next.name, 'Summer 2024');
});

test('headline shares are whole numbers that add up to 100', () => {
    assert.deepEqual(wholeShares([1, 1, 1]), [34, 33, 33]);
    assert.equal(wholeShares([58, 24, 40]).reduce((s, n) => s + n, 0), 100);
    assert.deepEqual(wholeShares([0, 0, 0]), [0, 0, 0]);
    const o = outcome(batchesFromRows([row('Winter 2016', [1, 23, 58, 40])])[0]);
    assert.equal(o.sold.n, 24);
    assert.equal(o.running.pct + o.sold.pct + o.shut.pct, 100);
});

test('the standfirst counts years on from the batch', () => {
    const [b] = batchesFromRows([row('Winter 2016', [0, 24, 58, 40])]);
    const today = new Date('2026-12-04');
    assert.equal(yearsOn(b, today), 'Ten years on');
    assert.equal(standfirst(b, today), 'Ten years on, 58 of the 122 are still running, 24 were sold or listed and 40 have shut down.');
    const [fresh] = batchesFromRows([row('Fall 2026', [0, 0, 238, 0])]);
    assert.match(standfirst(fresh, today), /^Just starting/);
});

test('companies come out typed and grouped biggest first, unknown statuses dropped', () => {
    const companies = companiesFromRows([
        { company: 'Small', status: 'Active', team_size: '3', is_ai: 'true', has_filed_form_d: false, tags: 'AI | B2B' },
        { company: 'Big', status: 'Active', team_size: 4800, is_top_company: true, has_filed_form_d: true, form_d_amount_sold: '1564854366' },
        { company: 'Gone', status: 'Inactive', team_size: 0, subindustry: 'B2B -> Engineering, Product and Design' },
        { company: 'Odd', status: 'Unknown' },
    ]);
    assert.equal(companies.length, 3);
    assert.equal(companies[2].teamSize, null);
    assert.equal(companies[2].subindustry, 'Engineering, Product and Design');
    assert.deepEqual(companies[0].tags, ['AI', 'B2B']);
    assert.equal(companies[0].formDRaised, null);
    assert.equal(companies[1].formDRaised, 1564854366);
    const groups = groupByStatus(companies);
    assert.deepEqual(groups.map((g) => g.key), ['Active', 'Inactive']);
    assert.deepEqual(groups[0].companies.map((c) => c.name), ['Big', 'Small']);
    assert.ok(matches(companies[0], 'ai'));
    assert.ok(!matches(companies[1], 'ai'));
    assert.ok(matches(companies[1], 'top'));
    assert.ok(matches(companies[1], null));
});

test('formatting', () => {
    assert.equal(tileSize(4800), 'xl');
    assert.equal(tileSize(250), 'l');
    assert.equal(tileSize(null), 'm');
    assert.equal(money(1564854366), '$1.6 billion');
    assert.equal(money(5259356), '$5.3 million');
    assert.equal(money(671047559), '$671 million');
    assert.equal(place('Los Angeles, CA, USA'), 'Los Angeles, CA');
    assert.equal(place('Bogotá, Bogota, Colombia'), 'Bogotá, Colombia');
    assert.equal(place('Remote'), 'Remote');
});
