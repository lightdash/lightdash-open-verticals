import test from 'node:test';
import assert from 'node:assert/strict';
import {
    OTHER_AGENCIES, OTHER_FIRMS, agencyName, blend, buildYears, firmName, flowFor, money, onPath, orderFor, story,
} from '../src/flow/logic.js';

const agency = (fiscal_year, name, naics, v) => ({ fiscal_year, agency: name, naics, federal_obligations: v });
const recipient = (fiscal_year, name, naics, v, firm = null) => ({ fiscal_year, recipient: name, naics, federal_obligations: v, 'dim_firms.firm': firm });

const rows = {
    agencies: [
        agency(2025, 'Department of Defense', '5413', 50), agency(2025, 'Department of Defense', '5415', 30),
        agency(2025, 'Department of Homeland Security', '5415', 10), agency(2025, 'Department of the Treasury', '5412', 5),
        agency(2025, 'National Aeronautics and Space Administration', '5416', 5), agency(2025, 'Department of Defense', '54', 999),
        agency(2026, 'Department of Defense', '5413', 60),
    ],
    recipients: [
        recipient(2025, 'Electric Boat Corporation', '5413', 20),
        recipient(2025, 'Booz Allen Hamilton Inc', '5415', 8, 'Booz Allen'), recipient(2025, 'Booz Allen Hamilton Inc', '5416', 2, 'Booz Allen'),
        recipient(2025, 'Caci, Inc. - Federal', '5415', 6, 'CACI'),
        recipient(2026, 'Electric Boat Corporation', '5413', 25),
    ],
};

test('agency names drop "Department of"', () => {
    assert.equal(agencyName('Department of Defense'), 'Defense');
    assert.equal(agencyName('Department of the Treasury'), 'Treasury');
    assert.equal(agencyName('National Aeronautics and Space Administration'), 'NASA');
});

test('registered contractor names read as firm names', () => {
    assert.equal(firmName('Electric Boat Corporation'), 'Electric Boat');
    assert.equal(firmName('Cgi Federal Inc.'), 'CGI Federal');
    assert.equal(firmName('Caci, Inc. - Federal'), 'CACI');
    assert.equal(firmName('Four Points Technology, L.L.C.'), 'Four Points Technology');
    assert.equal(firmName('Palantir Usg Inc'), 'Palantir USG');
    assert.equal(firmName('General Dynamics Information Technology, Inc.'), 'General Dynamics IT');
});

test('money reads in billions and millions', () => {
    assert.equal(money(150.1e9), '$150bn');
    assert.equal(money(69.44e9), '$69.4bn');
    assert.equal(money(850e6), '$850m');
    assert.equal(money(4.2e6), '$4.2m');
});

test('years add up the four industries only, and a firm counts across its companies', () => {
    const years = buildYears(rows);
    assert.deepEqual(years.map((y) => y.year), [2025, 2026]);
    const [y] = years;
    assert.equal(y.total, 100, 'the whole-sector code 54 is never added to the four');
    assert.equal(y.agencies[0].name, 'Defense');
    assert.equal(y.agencies[0].total, 80);
    const booz = y.firms.find((f) => f.name === 'Booz Allen');
    assert.equal(booz.total, 10);
    assert.equal(booz.listed, true);
});

test('each side of the flow adds up to the year', () => {
    const [y] = buildYears(rows);
    const flow = flowFor(y, { agencies: 2, firms: 2 });
    const sum = (pred) => flow.links.filter(pred).reduce((s, l) => s + l.value, 0);
    assert.equal(sum((l) => l.source.startsWith('a:')), 100);
    assert.equal(sum((l) => l.target.startsWith('f:')), 100);
    assert.equal(sum((l) => l.source === `a:${OTHER_AGENCIES}`), 10, 'Treasury and NASA are gathered');
    assert.equal(sum((l) => l.target === `f:${OTHER_FIRMS}`), 70, 'CACI and the unnamed rest are gathered');
    assert.equal(sum((l) => l.target === 'f:Electric Boat'), 20);
});

test('a firm never takes more from an industry than the agencies spent on it', () => {
    const y = buildYears({ agencies: [agency(2025, 'Department of Defense', '5413', 10)], recipients: [recipient(2025, 'Electric Boat Corporation', '5413', 25)] })[0];
    const flow = flowFor(y);
    assert.equal(flow.links.find((l) => l.target === 'f:Electric Boat').value, 10);
    assert.equal(flow.links.some((l) => l.target === `f:${OTHER_FIRMS}`), false);
});

test('the year and industry totals set the bill, and thin agency slices fall to every other agency', () => {
    const totals = [{ fiscal_year: 2025, naics: '5413', federal_obligations: 60 }, { fiscal_year: 2025, naics: '5415', federal_obligations: 40 }];
    const [y] = buildYears({ totals, agencies: rows.agencies, recipients: [] });
    assert.equal(y.total, 100);
    assert.equal(y.byIndustry['5413'], 60, 'from the totals, not the agency rows');
    const flow = flowFor(y, { agencies: 1 });
    const into = (naics) => flow.links.filter((l) => l.target === `i:${naics}`).reduce((s, l) => s + l.value, 0);
    assert.equal(into('5413'), 60);
    assert.equal(flow.links.find((l) => l.key === `a:${OTHER_AGENCIES}>i:5413`).value, 10);
});

test('blending eases link values and keeps links on either side', () => {
    const [a, b] = buildYears(rows).map((y) => flowFor(y));
    const half = blend(a, b, 0.5);
    const link = (f, key) => f.links.find((l) => l.key === key)?.value;
    assert.equal(link(half, 'a:Defense>i:5413'), 55);
    assert.equal(link(half, 'a:Defense>i:5415'), 15, 'a link only in the first year fades out');
    assert.equal(blend(a, b, 1), b);
});

test('largest agencies and firms go to the top', () => {
    const order = orderFor(flowFor(buildYears(rows)[0]));
    assert.ok(order.get('a:Defense') < order.get('a:Homeland Security'));
    assert.ok(order.get('f:Electric Boat') < order.get('f:Booz Allen'));
});

test('following an agency lights its industries and their contractors, not other agencies', () => {
    const flow = flowFor(buildYears(rows)[0]);
    assert.equal(onPath({ source: 'a:Defense', target: 'i:5413' }, 'a:Defense', flow), true);
    assert.equal(onPath({ source: 'i:5413', target: 'f:Electric Boat' }, 'a:Defense', flow), true);
    assert.equal(onPath({ source: 'i:5412', target: `f:${OTHER_FIRMS}` }, 'a:Defense', flow), false, 'Defense buys no accounting here');
    assert.equal(onPath({ source: 'a:Homeland Security', target: 'i:5415' }, 'a:Defense', flow), false);
});

test('the sentence names the year, or the picked node', () => {
    const [y] = buildYears(rows);
    assert.match(story(y, null), /The Defense Department bought 80% of it/);
    assert.match(story(y, 'a:Homeland Security'), /^Homeland Security: \$0k, 10% of the year\. Most of it went on IT consulting\.$/);
    assert.match(story(y, 'i:5413'), /^Engineering: /);
});
