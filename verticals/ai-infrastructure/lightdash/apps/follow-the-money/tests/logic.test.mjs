import test from 'node:test';
import assert from 'node:assert/strict';
import {
    billions, blend, buildFlows, chipsOfCloud, clampIndex, largestColumn, layout, nodeValues, pointOn, quarterLabel, spreadLabels,
} from '../src/money/logic.js';

const company = (quarter, name, capex, reported = true) => ({
    quarter, company: name, kind: 'Cloud companies', all_big_five_reported: reported, total_capital_spending: capex,
});
const sale = (quarter, designer, value, reported = true) => ({ quarter, designer, is_reported_quarter: reported, value_of_chips_sold: value });
const bought = (quarter, owner, designer, power, reported = true) => ({ quarter, owner, designer, is_reported_quarter: reported, computing_power_bought: power });
const taiwan = (quarter, kind, revenue, whole = true) => ({ quarter, kind, is_in_whole_quarter: whole, total_revenue_usd: revenue });

const Q1 = '2025-01-01';
const Q2 = '2025-04-01';
const rows = {
    companies: [
        company(Q1, 'Microsoft', 100), company(Q1, 'Meta', 50), { ...company(Q1, 'Nvidia', 5), kind: 'Chip makers' },
        company(Q2, 'Microsoft', 120), company(Q2, 'Meta', 60),
    ],
    sales: [sale(Q1, 'Nvidia', 60), sale(Q1, 'Huawei', 4), sale(Q2, 'Nvidia', 90)],
    purchases: [
        bought(Q1, 'Microsoft', 'Nvidia', 2), bought(Q1, 'Meta', 'Nvidia', 1), bought(Q1, 'Owners in China', 'Huawei', 7),
        bought(Q2, 'Microsoft', 'Nvidia', 9, false),
    ],
    taiwan: [taiwan(Q1, 'TSMC', 30), taiwan(Q1, 'AI server makers', 10), taiwan(Q2, 'TSMC', 5, false)],
};

test('quarters read as year and quarter', () => {
    assert.equal(quarterLabel('2026-04-01'), '2026 Q2');
    assert.equal(quarterLabel('2022-10-01'), '2022 Q4');
});

test('chip value is split between buyers by the computing power each bought', () => {
    const [first] = buildFlows(rows);
    const link = (s, t) => first.links.find((l) => l.source === s && l.target === t)?.value;
    assert.equal(link('Microsoft', 'Nvidia'), 40);
    assert.equal(link('Meta', 'Nvidia'), 20);
    assert.equal(link('China', 'Chinese chips'), 4, 'owners in China buy Huawei chips');
    assert.equal(first.splitFrom, null);
});

test('what a cloud company spent beyond its chips goes to everything else', () => {
    const [first] = buildFlows(rows);
    const rest = first.links.filter((l) => l.target === 'Everything else');
    assert.deepEqual(rest.map((l) => [l.source, l.value]), [['Microsoft', 60], ['Meta', 30]]);
    assert.equal(first.cloudTotal, 150);
    assert.equal(chipsOfCloud(first), 60);
    assert.equal(first.capex.Microsoft, 100, 'chip makers are not spenders');
});

test('a quarter whose buyers are still being counted borrows the latest counted split', () => {
    const second = buildFlows(rows)[1];
    assert.equal(second.splitFrom, Q1);
    assert.equal(second.links.find((l) => l.source === 'Microsoft' && l.target === 'Nvidia').value, 60);
    assert.equal(second.links.find((l) => l.source === 'Meta' && l.target === 'Nvidia').value, 30);
});

test('only whole Taiwanese quarters are shown', () => {
    const [first, second] = buildFlows(rows);
    assert.deepEqual(first.taiwan, { TSMC: 30, 'AI server makers': 10, 'Chip packaging': 0 });
    assert.equal(second.taiwan, null);
});

test('a quarter appears only once the big five have filed and Epoch has counted the chips', () => {
    const flows = buildFlows({
        ...rows,
        companies: [...rows.companies, company('2025-07-01', 'Microsoft', 1, false)],
        sales: [...rows.sales, sale('2025-07-01', 'Nvidia', 1), sale('2025-10-01', 'Nvidia', 1, false)],
    });
    assert.deepEqual(flows.map((f) => f.label), ['2025 Q1', '2025 Q2']);
});

test('node heights match the flows through them at a fixed scale', () => {
    const flows = buildFlows(rows);
    const scale = 2;
    const { nodes, links, bridges } = layout(flows[0], { width: 600, height: 400, scale });
    assert.equal(nodes.Microsoft.height, 200);
    assert.equal(nodes.Nvidia.height, 120);
    const outOfMicrosoft = links.filter((l) => l.source === 'Microsoft').reduce((a, l) => a + l.width, 0);
    assert.equal(outOfMicrosoft, nodes.Microsoft.height);
    // links leave a node in order, edge to edge
    const ms = links.filter((l) => l.source === 'Microsoft');
    assert.equal(ms[0].y0 - ms[0].width / 2, nodes.Microsoft.y);
    assert.equal(bridges.map((b) => b.target).join(), 'TSMC,AI server makers');
    assert.equal(bridges[0].width, 60);
});

test("Taiwan's ribbons start inside the chip stack even when Taiwan's revenue is larger than the chips", () => {
    const flows = buildFlows({ ...rows, taiwan: [taiwan(Q1, 'TSMC', 300), taiwan(Q1, 'AI server makers', 100)] });
    const { nodes, bridges } = layout(flows[0], { width: 600, height: 1200, scale: 2 });
    const top = nodes.Nvidia.y;
    const bottom = nodes['Chinese chips'].y + nodes['Chinese chips'].height;
    const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} is not ${b}`);
    near(bridges[0].y0 - bridges[0].width0 / 2, top);
    near(bridges.at(-1).y0 + bridges.at(-1).width0 / 2, bottom);
    for (const b of bridges) {
        near(b.y1 - b.width / 2, nodes[b.target].y);
        assert.equal(b.width, nodes[b.target].height, 'each ribbon ends the full height of its bar');
    }
});

test('every quarter is drawn on the scale of the biggest column', () => {
    const flows = buildFlows(rows);
    assert.equal(largestColumn(flows), 180, "the second quarter's spenders, 120 + 60");
    assert.equal(nodeValues(flows[1]).Microsoft, 120);
});

test('blending eases every link between two quarters', () => {
    const [a, b] = buildFlows(rows);
    const mid = blend(a, b, 0.5);
    assert.equal(mid.links.find((l) => l.source === 'Microsoft' && l.target === 'Nvidia').value, 50);
    assert.equal(mid.links.find((l) => l.source === 'China').value, 2, 'a flow that ends fades to nothing');
    assert.equal(blend(a, b, 1), b);
});

test('a point on a link starts and ends at its two ends', () => {
    const link = { x0: 0, y0: 10, x1: 100, y1: 50 };
    assert.deepEqual(pointOn(link, 0), [0, 10]);
    assert.deepEqual(pointOn(link, 1), [100, 50]);
    assert.deepEqual(pointOn(link, 0.5), [50, 30]);
});

test('labels are pushed apart but stay in order', () => {
    assert.deepEqual(spreadLabels([0, 100, 200], 15), [0, 100, 200]);
    const spread = spreadLabels([100, 102, 104], 15);
    assert.ok(spread[1] - spread[0] >= 15 && spread[2] - spread[1] >= 15);
    assert.ok(spread[0] < 100, 'the run is centred on where the labels wanted to be');
});

test('money reads in billions and a quarter in the link is checked', () => {
    assert.equal(billions(187.6e9), '$188bn');
    assert.equal(billions(40.2e9), '$40.2bn');
    assert.equal(billions(265e6), '$265m');
    assert.equal(clampIndex(3, 5, 4), 3);
    assert.equal(clampIndex(-1, 5, 4), 4);
    assert.equal(clampIndex('x', 5, 4), 4);
});
