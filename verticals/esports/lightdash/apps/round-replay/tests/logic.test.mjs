import test from 'node:test';
import assert from 'node:assert/strict';
import {
    FLOOR_GAP, bool, boneLinks, buildPoses, buildTracks, clock, isLower, mapsOf, matchNumber, matchesOn, num, pick, plantSpot,
    poseAt, roundsOf, sideOf, stateAt,
} from '../src/lib/logic.js';

const pos = (player, halfSecond, x, extra = {}) => ({
    player_number: String(player), half_second: String(halfSecond), side: 'T', pos_x: x, pos_y: 0, pos_z: 0, health: 100, money: 800,
    is_alive: 'true', weapon_name: 'Glock-18', has_bomb: false, yaw: 0, ...extra,
});

test('num and bool read the values the warehouse sends back', () => {
    assert.equal(num('12'), 12);
    assert.equal(num(null), null);
    assert.equal(num(''), null);
    assert.equal(num(0), 0);
    assert.equal(bool(true), true);
    assert.equal(bool('true'), true);
    assert.equal(bool(1), true);
    assert.equal(bool('false'), false);
    assert.equal(bool(null), false);
});

test('sideOf reads a side from a label', () => {
    assert.equal(sideOf('Attackers (T)'), 'T');
    assert.equal(sideOf('T'), 'T');
    assert.equal(sideOf('Defenders (CT)'), 'CT');
    assert.equal(sideOf(null), 'CT');
});

test('clock shows minutes and seconds, never below zero', () => {
    assert.equal(clock(0), '0:00');
    assert.equal(clock(65.9), '1:05');
    assert.equal(clock(-3), '0:00');
});

test('buildTracks gives each player a track sorted by time, half-seconds turned to seconds', () => {
    const tracks = buildTracks([pos(2, 4, 40), pos(1, 2, 20), pos(1, 0, 0), pos(1, 1, 10, { is_alive: 'false' })]);
    assert.deepEqual([...tracks.keys()].sort(), [1, 2]);
    assert.deepEqual(tracks.get(1).map((s) => s.t), [0, 0.5, 1]);
    assert.equal(tracks.get(1)[1].alive, false);
    assert.equal(tracks.get(2)[0].t, 2);
    assert.equal(buildTracks(null).size, 0);
});

test('stateAt moves smoothly between readings and holds at the ends', () => {
    const samples = buildTracks([pos(1, 0, 0), pos(1, 2, 100), pos(1, 4, 300)]).get(1);
    assert.equal(stateAt(samples, 0.5).x, 50);
    assert.equal(stateAt(samples, 1.5).x, 200);
    assert.equal(stateAt(samples, -1).x, 0);
    assert.equal(stateAt(samples, 99).x, 300);
    assert.equal(stateAt([], 1), null);
    assert.equal(stateAt(undefined, 1), null);
});

test('plantSpot is the last place the bomb carrier stood before the plant', () => {
    const tracks = buildTracks([
        pos(1, 0, 0, { has_bomb: true }), pos(1, 20, 50, { has_bomb: true }), pos(1, 40, 90, { has_bomb: true }),
        pos(2, 20, 999),
    ]);
    assert.deepEqual(plantSpot(tracks, 10), { x: 50, y: 0, z: 0 });
    assert.equal(plantSpot(buildTracks([pos(2, 0, 1)]), 10), null);
});

const matchRows = [
    { map_name: 'Mirage', match_id: 'm10', match_label: 'Mirage match 10', rounds_kept: '24', pose_detail: 'Full body poses' },
    { map_name: 'Mirage', match_id: 'm2', match_label: 'Mirage match 2', rounds_kept: '19', pose_detail: 'No body poses' },
    { map_name: 'Dust II', match_id: 'd1', match_label: 'Dust II match 1', rounds_kept: '30', pose_detail: null },
];

test('mapsOf lists each map once, in order', () => {
    assert.deepEqual(mapsOf(matchRows), ['Dust II', 'Mirage']);
    assert.deepEqual(mapsOf(undefined), []);
});

test('matchesOn sorts by the match number, not as text, and flags the ones with poses', () => {
    const matches = matchesOn(matchRows, 'Mirage');
    assert.deepEqual(matches.map((m) => m.id), ['m2', 'm10']);
    assert.deepEqual(matches.map((m) => m.poses), [false, true]);
    assert.equal(matches[0].rounds, 19);
    assert.equal(matchesOn(matchRows, 'Dust II')[0].poses, false);
    assert.equal(matchNumber('Mirage match 7'), 7);
    assert.equal(matchNumber('no number'), 0);
});

test('roundsOf puts rounds in order with numbers', () => {
    const rounds = roundsOf([
        { round_number: '3', winner_side_label: 'Defenders (CT)', end_reason: 'Time ran out', round_seconds: '115' },
        { round_number: '1', winner_side_label: 'Attackers (T)', end_reason: 'Bomb exploded', round_seconds: '90' },
    ]);
    assert.deepEqual(rounds.map((r) => r.number), [1, 3]);
    assert.equal(rounds[1].seconds, 115);
});

test('pick keeps a valid choice from the link and otherwise falls back', () => {
    assert.equal(pick(['Dust II', 'Mirage'], 'Mirage', 'x'), 'Mirage');
    assert.equal(pick(['Dust II', 'Mirage'], 'Nowhere', 'x'), 'Dust II');
    assert.equal(pick([], 'Mirage', 'Mirage'), 'Mirage');
});

test('buildPoses adds each joint offset to the root and sorts by time', () => {
    const poses = buildPoses(
        [{ player_number: '1', seconds_into_round: '1', root_x: 10, root_y: 20, root_z: 30, joints_text: '1 2 3 -1 -2 -3' }],
        [{ player_number: '1', seconds_into_round: '0', root_x: 0, root_y: 0, root_z: 0, joints_text: '0 0 0 1 1 1' }],
    );
    const samples = poses.get(1);
    assert.deepEqual(samples.map((s) => s.t), [0, 1]);
    assert.deepEqual([...samples[1].joints], [11, 22, 33, 9, 18, 27]);
});

test('poseAt blends close poses and gives nothing far from any pose', () => {
    const samples = [
        { t: 0, joints: new Float32Array([0, 0, 0]) },
        { t: 1, joints: new Float32Array([10, 20, 30]) },
    ];
    assert.deepEqual([...poseAt(samples, 0.5)], [5, 10, 15]);
    assert.equal(poseAt(samples, 5), null);
    assert.equal(poseAt([], 0), null);
    const gap = [{ t: 0, joints: new Float32Array([0, 0, 0]) }, { t: 5, joints: new Float32Array([9, 9, 9]) }];
    assert.deepEqual([...poseAt(gap, 0.4)], [0, 0, 0]);
    assert.deepEqual([...poseAt(gap, 4.8)], [9, 9, 9]);
});

test('boneLinks joins joints into a tree and skips joints on top of each other', () => {
    // Three joints in a line, ten units apart, and a fourth on top of the first.
    const links = boneLinks(new Float32Array([0, 0, 0, 10, 0, 0, 20, 0, 0, 0, 0, 0]));
    const pairs = [];
    for (let i = 0; i < links.length; i += 2) pairs.push([links[i], links[i + 1]].sort().join('-'));
    assert.deepEqual(pairs.sort(), ['0-1', '1-2']);
});

test('isLower is true only below the split on a two-floor map', () => {
    const floors = { split: -495 };
    assert.equal(isLower(floors, -600), true);
    assert.equal(isLower(floors, -400), false);
    assert.equal(isLower(floors, null), false);
    assert.equal(isLower(null, -600), false);
    assert.ok(FLOOR_GAP > 1);
});
