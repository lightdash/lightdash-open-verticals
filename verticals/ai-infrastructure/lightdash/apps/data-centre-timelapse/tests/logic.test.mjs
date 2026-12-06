import test from 'node:test';
import assert from 'node:assert/strict';
import {
    buildTimeline, chips, clampIndex, cleanStatus, frame, historyOf, homes, missingNote, money, pickLabels, power, quarterLabel, quarterOf, radius,
    scrubCaption,
} from '../src/timelapse/logic.js';

const row = (name, quarter, mw, extra = {}) => ({
    data_centre: name, quarter, total_data_centre_power_mw: mw, is_plan: quarter > '2026-10-01', owner: 'Meta', users: 'Meta',
    country: 'United States', address: '1 Road', latitude: 40, longitude: -83, located_by: 'address', figures_as_of: quarter,
    construction_status: 'Building 1 is running.', buildings_operational: 1, h100_equivalents: 1000, capital_cost_usd: 1e9, ...extra,
});

const rows = [
    row('Prometheus', '2026-07-01', 0), row('Prometheus', '2026-10-01', 500), row('Prometheus', '2027-01-01', 900),
    row('Abilene', '2026-07-01', 200), row('Abilene', '2026-10-01', 300), row('Abilene', '2027-01-01', 300),
    row('Nowhere', '2026-10-01', 50, { latitude: null, longitude: null }),
];

test('quarters read as year and quarter, and a date finds its quarter', () => {
    assert.equal(quarterLabel('2026-10-01'), '2026 Q4');
    assert.equal(quarterOf('2026-12-03'), '2026-10-01');
    assert.equal(quarterOf('2026-01-31'), '2026-01-01');
});

test('the timeline runs over every quarter, with today found from the date', () => {
    const t = buildTimeline(rows, '2026-12-03');
    assert.deepEqual(t.quarters, ['2026-07-01', '2026-10-01', '2027-01-01']);
    assert.equal(t.today, 1);
    assert.equal(t.sites.length, 2);
    assert.equal(t.missing, 1, 'a site with no location is counted, not drawn');
});

test('the running total adds only located sites drawing power', () => {
    const t = buildTimeline(rows, '2026-12-03');
    assert.deepEqual(t.totals.map((x) => [x.power, x.running]), [[200, 1], [800, 2], [1200, 2]]);
});

test('a frame marks sites that switched on and keeps planned growth apart from what is built today', () => {
    const t = buildTimeline(rows, '2026-12-03');
    const now = frame(t, 1);
    assert.deepEqual(now.map((s) => s.site.name), ['Prometheus', 'Abilene'], 'biggest first');
    assert.equal(now[0].isNew, true);
    assert.equal(now[1].isNew, false);
    assert.equal(now[1].grew, true);
    const plan = frame(t, 2);
    const prometheus = plan.find((s) => s.site.name === 'Prometheus');
    assert.equal(prometheus.power, 900);
    assert.equal(prometheus.built, 500, 'in a planned quarter only today\'s power counts as built');
    assert.equal(prometheus.plan, true);
});

test('a site\'s history has a gap before Epoch first saw it', () => {
    const t = buildTimeline([row('Late', '2026-10-01', 10), row('Early', '2026-07-01', 5), row('Early', '2026-10-01', 6)], '2026-12-03');
    const late = t.sites.find((s) => s.name === 'Late');
    assert.deepEqual(historyOf(late, t.quarters), [null, 10]);
});

test('Epoch notes keep their words and lose their links', () => {
    assert.equal(
        cleanStatus('Turbines connected, per the [company S-1 filing, page 76](https://sec.gov/x). See https://x.com/a ( ).'),
        'Turbines connected, per the company S-1 filing, page 76. See.',
    );
    assert.equal(cleanStatus(null), '');
});

test('power, homes, money and chips read in plain units', () => {
    assert.equal(power(640), '640 MW');
    assert.equal(power(1246), '1.25 GW');
    assert.equal(power(23100), '23.1 GW');
    assert.equal(homes(23100), '18.5 million');
    assert.equal(homes(100), '80,000');
    assert.equal(money(47.2e9), '$47.2bn');
    assert.equal(chips(1475492), '1.48m');
    assert.equal(chips(25000), '25k');
});

test('circle area grows with power and a quarter in the link is checked', () => {
    assert.equal(radius(400, 1), 20);
    assert.equal(radius(1600, 1), 40);
    assert.equal(radius(0, 1), 1.6);
    assert.equal(clampIndex(2, 3, 1), 2);
    assert.equal(clampIndex(5, 3, 1), 1);
});

test('labels skip any that would overlap one already placed', () => {
    const picked = pickLabels([{ x: 0, y: 0, r: 5 }, { x: 0, y: 4, r: 5 }, { x: 0, y: 100, r: 5 }], 5, { w: 100, h: 16 });
    assert.deepEqual(picked.map((p) => p.y), [0, 100]);
    assert.equal(pickLabels([{ x: 0, y: 0, r: 1 }, { x: 0, y: 50, r: 1 }], 1).length, 1);
});

test('sites dropped for having no location are counted in a note, and only when there are any', () => {
    assert.equal(missingNote(0), '');
    assert.equal(missingNote(1), '1 site has no known location, so it is not on the map or in the totals.');
    assert.equal(missingNote(3), '3 sites have no known location, so they are not on the map or in the totals.');
    assert.match(missingNote(buildTimeline(rows, '2026-12-03').missing), /^1 site has no known location/);
    assert.equal(missingNote(buildTimeline(rows.filter((r) => r.data_centre !== 'Nowhere'), '2026-12-03').missing), '');
});

test('the caption says which end-of-timeline figures are carried forward, not planned', () => {
    // Prometheus has a plan dated in the last quarter; Abilene's last figure is from the quarter before, carried forward.
    const held = buildTimeline(rows.map((r) => (r.data_centre === 'Abilene' && r.quarter === '2027-01-01' ? { ...r, figures_as_of: '2026-11-15' } : r)), '2026-12-03');
    const caption = scrubCaption(held);
    assert.match(caption, /^Power drawn by all the sites each quarter: 800 MW now, 1.20 GW by 2027 Q1\./);
    assert.match(caption, /1 of 2 sites has no figure that far ahead, so it stays at its latest report or plan\./);
    const allHeld = buildTimeline(rows.map((r) => ({ ...r, figures_as_of: '2026-07-01' })), '2026-12-03');
    assert.match(scrubCaption(allHeld), /by 2027 Q1 if every site stays at its latest report or plan\. None has a figure that far ahead\.$/);
    assert.doesNotMatch(caption, /planned by/);
    const planned = scrubCaption(buildTimeline(rows, '2026-12-03'));
    assert.match(planned, /1.20 GW by 2027 Q1, from the plans Epoch AI has found\.$/);
});
