import test from 'node:test';
import assert from 'node:assert/strict';
import {
    bestAndWorst, buildPeers, conditionsFromRows, displayName, ordinal, peerSets, penaltyNote, placeOf, scoreText, searchHospitals,
    sizeBand, sizeCuts, standfirst, standing, stateName,
} from '../src/card/logic.js';

test('standing: rank 1 is the best, ties count half', () => {
    // Penalties, lower is better. The hospital at 0.5 beats 0.9 and 1.2, ties one other 0.5, and trails 0.0.
    const s = standing([0.0, 0.5, 0.5, 0.9, 1.2], 0.5, false);
    assert.equal(s.n, 5);
    assert.equal(s.rank, 2);
    assert.equal(s.better, (2 + 0.5) / 4);
    // Star ratings, higher is better.
    assert.equal(standing([5, 4, 3, 3, 1], 5, true).rank, 1);
    assert.equal(standing([5, 4, 3, 3, 1], 5, true).better, 1);
    assert.equal(standing([5, 4, 3, 3, 1], 1, true).better, 0);
});

test('standing ignores hospitals with no value and is null for a hospital with none', () => {
    assert.equal(standing([1, null, 2, undefined, 3], 2, true).n, 3);
    assert.equal(standing([1, 2, 3], null, true), null);
    assert.equal(standing([2], 2, true).better, null, 'alone in its group');
});

test('size bands split hospitals into thirds by Medicare stays', () => {
    const cuts = sizeCuts([100, 200, 300, 400, 500, 600, 700, 800, 900, null, 0]);
    assert.deepEqual(cuts, { low: 300, high: 600 });
    assert.equal(sizeBand(250, cuts), 'smaller');
    assert.equal(sizeBand(600, cuts), 'mid-sized');
    assert.equal(sizeBand(601, cuts), 'larger');
    assert.equal(sizeBand(null, cuts), null);
});

const roster = [
    { facility_id: '360180', hospital: 'CLEVELAND CLINIC (Cleveland, OH)', state: 'OH', peer_group: 2, fiscal_year: 2027, penalty_pct: 0.02, overall_rating: 4, conditions_penalised: 2 },
    { facility_id: '360001', hospital: 'A (Akron, OH)', state: 'OH', peer_group: 2, fiscal_year: 2027, penalty_pct: 0.5, overall_rating: 3, conditions_penalised: 3 },
    { facility_id: '360002', hospital: 'B (Dayton, OH)', state: 'OH', peer_group: 3, fiscal_year: 2027, penalty_pct: 0, overall_rating: 5, conditions_penalised: 0 },
    { facility_id: '050001', hospital: 'C (Fresno, CA)', state: 'CA', peer_group: 2, fiscal_year: 2027, penalty_pct: 1.1, overall_rating: null, conditions_penalised: 4 },
];
const hac = [{ facility_id: '360180', total_hac_score: -0.3 }, { facility_id: '360001', total_hac_score: 0.4 }];
const vbp = [{ facility_id: '360180', total_performance_score: 38.9 }, { facility_id: '050001', total_performance_score: 20 }];
const size = [{ facility_id: '360180', discharges: 9000 }, { facility_id: '360001', discharges: 800 }, { facility_id: '360002', discharges: 2500 }, { facility_id: '050001', discharges: 4000 }];

test('peers are joined on CMS number and compared in four groups', () => {
    const { hospitals, cuts } = buildPeers({ roster, hac, vbp, size });
    const me = hospitals.find((h) => h.facilityId === '360180');
    assert.equal(me.vbp, 38.9);
    assert.equal(me.hac, -0.3);
    assert.equal(me.size, 'larger');
    const sets = peerSets(hospitals, me, cuts);
    assert.deepEqual(sets.map((s) => s.key), ['all', 'state', 'peer', 'size']);
    const state = sets.find((s) => s.key === 'state');
    assert.equal(state.members.length, 3);
    assert.equal(state.short, 'Ohio');
    assert.equal(state.standings.penalty.rank, 2, 'behind the Dayton hospital at 0%');
    assert.equal(state.standings.stars.rank, 2);
    assert.equal(sets.find((s) => s.key === 'all').standings.vbp.rank, 1);
    assert.equal(sets.find((s) => s.key === 'peer').members.length, 3);
});

test('conditions are in CMS order with a verdict each', () => {
    const rows = [
        { condition_code: 'HIP-KNEE', condition: 'Hip or knee replacement', has_enough_cases: true, excess_readmission_ratio: 1.1, peer_group_median_ratio: 1.0, is_penalised: true },
        { condition_code: 'AMI', condition: 'Heart attack', has_enough_cases: true, excess_readmission_ratio: 0.9, peer_group_median_ratio: 1.0, is_penalised: false },
        { condition_code: 'CABG', condition: 'Heart bypass surgery', has_enough_cases: false, excess_readmission_ratio: null, peer_group_median_ratio: 1.0, is_penalised: false },
    ];
    const out = conditionsFromRows(rows);
    assert.deepEqual(out.map((c) => c.code), ['AMI', 'CABG', 'HIP-KNEE']);
    assert.deepEqual(out.map((c) => c.verdict), ['No penalty', 'Too few cases', 'Penalised']);
});

test('best and worst measures do not repeat', () => {
    const rows = [10, 90, 50, 70, 30].map((b, i) => ({ measure_id: `M${i}`, measure: `Measure ${i}`, score: 1, unit: '%', better_than_pct_of_hospitals: b }));
    const { best, worst } = bestAndWorst(rows, 3);
    assert.deepEqual(best.map((r) => r.better), [90, 70, 50]);
    assert.deepEqual(worst.map((r) => r.better), [10, 30]);
});

test('words', () => {
    assert.equal(displayName('CLEVELAND CLINIC (Cleveland, OH)'), 'Cleveland Clinic');
    assert.equal(placeOf('CLEVELAND CLINIC (Cleveland, OH)'), 'Cleveland, OH');
    assert.equal(stateName('OH'), 'Ohio');
    assert.equal(ordinal(1), '1st');
    assert.equal(ordinal(12), '12th');
    assert.equal(ordinal(23), '23rd');
    assert.equal(scoreText(11.24, '%'), '11.2%');
    assert.equal(scoreText(142, 'minutes'), '142 minutes');
    assert.equal(scoreText(0.981, 'ratio'), '0.98');
    assert.equal(scoreText(4, 'stars'), '4 of 5 stars');
    assert.equal(searchHospitals(roster.map((r) => ({ facilityId: r.facility_id, hospital: r.hospital })), 'cleveland')[0].facilityId, '360180');
});

test('the standfirst reads as one plain sentence pair', () => {
    const text = standfirst({
        name: 'Cleveland Clinic',
        me: { penalty: 0.02, fiscalYear: 2027, state: 'OH' },
        state: { standings: { penalty: { better: 0.74 } } },
        hac: { penalised: false, fiscalYear: 2026 },
        vbp: { score: 38.9, fiscalYear: 2026 },
    });
    assert.equal(text, "Medicare cuts Cleveland Clinic's payments by 0.02% for readmissions in fiscal year 2027, a smaller cut than 74% of hospitals in Ohio get. In fiscal year 2026, it escapes the 1% cut for infections and injuries caught in hospital and scores 39 of 100 for value-based purchasing.");
    assert.match(standfirst({ name: 'X', me: { penalty: 0, fiscalYear: 2027 } }), /pays X in full/);
    assert.match(standfirst({ name: 'X', me: { penalty: 3, fiscalYear: 2027, state: 'CA' }, state: { standings: { penalty: { better: 0 } } } }), /by 3.00% for readmissions in fiscal year 2027, the most the law allows\./);
    assert.match(standfirst({ name: 'X', me: { penalty: 1.2, fiscalYear: 2027, state: 'CA' }, state: { standings: { penalty: { better: 0.1 } } } }), /a larger cut than 90% of hospitals in California get/);
    assert.match(standfirst({ name: 'X', me: { penalty: 0, fiscalYear: 2027 }, hac: { penalised: true, fiscalYear: 2026 } }), /it is among the quarter/);
});


test('penaltyNote: never prints a missing count', () => {
    const cut = { penalty: 0.74, conditionsPenalised: 3, fiscalYear: 2027 };
    assert.equal(
        penaltyNote(cut, { yearsPenalised: 7, yearsInProgramme: 9 }),
        'Cut from base Medicare payments, out of a possible 3%. Penalised on 3 of 6 conditions. Penalised in 7 of 9 years since 2019.',
    );
    const noCount = penaltyNote({ ...cut, conditionsPenalised: null }, { yearsPenalised: null, yearsInProgramme: 9 });
    assert.equal(noCount, 'Cut from base Medicare payments, out of a possible 3%.');
    assert.doesNotMatch(noCount, /null|undefined/);
    assert.equal(penaltyNote({ ...cut, penalty: 0 }, null), 'No cut: no condition above its peers.');
    assert.equal(
        penaltyNote({ penalty: null, conditionsPenalised: null, fiscalYear: 2027 }, undefined),
        'CMS reported no readmissions penalty for it in fiscal year 2027.',
    );
});
