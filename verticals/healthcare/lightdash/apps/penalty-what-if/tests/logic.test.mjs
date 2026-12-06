import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
    CAP, CONDITIONS, cleanOverrides, conditionTerm, conditionsFromRows, conditionsStatus, displayName, money, penaltyFor, placeOf,
    pointsChange, ratioForCap, round4, searchHospitals, withOverrides,
} from '../src/whatif/logic.js';

// Four real hospitals from CMS's fiscal year 2027 supplemental data file, as the app's queries return them.
const sample = JSON.parse(readFileSync(new URL('./cms-fy2027-sample.json', import.meta.url)));
const NM = sample.neutrality_modifier;
const hospital = (id) => sample.hospitals.find((h) => h.facility_id === id);

test('the formula gives CMS\'s published payment adjustment factor for every sample hospital', () => {
    for (const h of sample.hospitals) {
        const result = penaltyFor(conditionsFromRows(h.conditions), NM);
        assert.equal(result.factor, h.payment_adjustment_factor, h.hospital);
    }
});

test('a hospital whose formula passes 3% is cut by exactly 3%, and the cap is reported', () => {
    const result = penaltyFor(conditionsFromRows(hospital('050030').conditions), NM);
    assert.equal(result.penalty, CAP);
    assert.equal(result.factor, 0.97);
    assert.ok(result.uncapped > CAP);
    assert.equal(result.capBites, true);
});

test('a hospital at 2.92% is under the cap', () => {
    const result = penaltyFor(conditionsFromRows(hospital('450010').conditions), NM);
    assert.equal(result.factor, 0.9708);
    assert.equal(result.capBites, false);
});

test('a condition counts only above the peer median and with at least 25 cases', () => {
    assert.deepEqual(conditionTerm({ ratio: 1.1, median: 1, share: 0.05, enoughCases: true }).counted, true);
    assert.equal(conditionTerm({ ratio: 1.1, median: 1, share: 0.05, enoughCases: true }).contribution.toFixed(6), (0.1 * 0.05).toFixed(6));
    assert.equal(conditionTerm({ ratio: 1, median: 1, share: 0.05, enoughCases: true }).counted, false, 'equal to the median is not above it');
    assert.equal(conditionTerm({ ratio: 0.9, median: 1, share: 0.05, enoughCases: true }).contribution, 0);
    assert.equal(conditionTerm({ ratio: 1.3, median: 1, share: 0.05, enoughCases: false }).contribution, 0, 'too few cases');
    assert.equal(conditionTerm({ ratio: null, median: 1, share: 0.05, enoughCases: true }).measured, false);
});

test('worked example: two conditions, the neutrality modifier and rounding to four decimals', () => {
    const result = penaltyFor([
        { code: 'HF', ratio: 1.08, median: 1.0, share: 0.05, enoughCases: true }, // 0.08 x 0.05 = 0.004
        { code: 'PN', ratio: 1.02, median: 1.0, share: 0.03, enoughCases: true }, // 0.02 x 0.03 = 0.0006
        { code: 'AMI', ratio: 0.9, median: 1.0, share: 0.02, enoughCases: true }, // below the median: 0
    ], 0.95);
    assert.equal(round4(result.sum), 0.0046);
    assert.equal(result.uncapped, 0.0044); // 0.0046 x 0.95 = 0.00437, rounded
    assert.equal(result.factor, 0.9956);
});

test('everything at the peer median means no penalty', () => {
    const conditions = conditionsFromRows(hospital('050030').conditions);
    const atMedian = Object.fromEntries(conditions.filter((c) => c.enoughCases && c.ratio !== null).map((c) => [c.code, c.median]));
    assert.equal(penaltyFor(withOverrides(conditions, atMedian), NM).penalty, 0);
});

test('sliders change only measured conditions', () => {
    const conditions = conditionsFromRows(hospital('050030').conditions);
    const unmeasured = conditions.find((c) => !c.enoughCases || c.ratio === null);
    const moved = withOverrides(conditions, { [unmeasured.code]: 1.4 });
    assert.equal(moved.find((c) => c.code === unmeasured.code).ratio, unmeasured.ratio);
});

test('the ratio that reaches the cap does reach it', () => {
    const conditions = conditionsFromRows(hospital('360180').conditions);
    const code = conditions.filter((c) => c.enoughCases && c.share).sort((a, b) => b.share - a.share)[0].code;
    const ratio = ratioForCap(conditions, code, NM);
    const at = penaltyFor(withOverrides(conditions, { [code]: ratio + 0.0005 }), NM);
    assert.equal(at.penalty, CAP);
    const below = penaltyFor(withOverrides(conditions, { [code]: ratio - 0.01 }), NM);
    assert.ok(below.penalty < CAP);
});

test('rows come back in CMS order with shares as fractions', () => {
    const conditions = conditionsFromRows(hospital('360180').conditions);
    assert.deepEqual(conditions.map((c) => c.code), CONDITIONS.map((c) => c.code));
    assert.ok(conditions.every((c) => c.share === null || c.share < 1));
});

test('URL overrides are checked before use', () => {
    assert.deepEqual(cleanOverrides({ HF: 1.1, PN: 'x', XYZ: 1, COPD: 9 }), { HF: 1.1 });
    assert.deepEqual(cleanOverrides('nonsense'), {});
    assert.deepEqual(cleanOverrides(null), {});
});

test('words and numbers', () => {
    assert.equal(displayName('OROVILLE HOSPITAL (Oroville, CA)'), 'Oroville Hospital');
    assert.equal(displayName('ST LUCIE MEDICAL CENTER (Port Saint Lucie, FL)'), 'St Lucie Medical Center');
    assert.equal(placeOf('OROVILLE HOSPITAL (Oroville, CA)'), 'Oroville, CA');
    assert.equal(pointsChange(0.0074, 0.0052), '+0.22 points');
    assert.equal(pointsChange(0.0052, 0.0074), '−0.22 points');
    assert.equal(pointsChange(0.01, 0.01), 'no change');
    assert.equal(money(1_234_567), '$1.2m');
    assert.equal(money(380_400), '$380k');
});

test('search finds hospitals by name, town or CMS number', () => {
    const roster = sample.hospitals.map((h) => ({ facilityId: h.facility_id, hospital: h.hospital }));
    assert.equal(searchHospitals(roster, 'orov')[0].facilityId, '050030');
    assert.equal(searchHospitals(roster, 'cleveland oh')[0].facilityId, '360180');
    assert.equal(searchHospitals(roster, '450010')[0].facilityId, '450010');
    assert.deepEqual(searchHospitals(roster, '   '), []);
});

test('no figures until the conditions query has answered for this hospital', () => {
    const rows = hospital('450010').conditions.map((c) => ({ ...c, facility_id: '450010' }));
    // On first visit the query has not answered: its rows are an empty list and it is loading.
    assert.equal(conditionsStatus({ facilityId: '450010', rows: [], loading: true, error: null }), 'loading');
    // An empty, pending list would otherwise come to a false 0% cut on 0 of 6 conditions.
    assert.equal(penaltyFor(conditionsFromRows([]), NM).penalty, 0);
    assert.equal(conditionsStatus({ facilityId: '450010', rows: undefined, loading: false, error: null }), 'loading');
    assert.equal(conditionsStatus({ facilityId: '', rows: [], loading: false, error: null }), 'loading');
    // Rows still from the last hospital, before the new query starts, are not this hospital's figures.
    const other = hospital('050030').conditions.map((c) => ({ ...c, facility_id: '050030' }));
    assert.equal(conditionsStatus({ facilityId: '450010', rows: other, loading: false, error: null }), 'loading');
    assert.equal(conditionsStatus({ facilityId: '450010', rows, loading: true, error: null }), 'loading');
    assert.equal(conditionsStatus({ facilityId: '450010', rows, loading: false, error: null }), 'ready');
    assert.equal(conditionsStatus({ facilityId: '450010', rows: [], loading: false, error: null }), 'empty');
    assert.equal(conditionsStatus({ facilityId: '450010', rows: [], loading: false, error: new Error('x') }), 'error');
    // Once ready, the headline figure is the warehouse's cut, not 0.
    const result = penaltyFor(conditionsFromRows(rows), NM);
    assert.ok(result.penalty > 0.029 && result.penalty < CAP);
});
