import { query } from '@lightdash/query-sdk';

export const SIDE_COLOR = { T: 'var(--side-t)', CT: 'var(--side-ct)' };
export const SIDE_NAME = { T: 'Attackers', CT: 'Defenders' };

export const matchesQuery = query('dim_matches')
    .label('Matches to pick from')
    .dimensions(['map_name', 'match_label', 'match_id', 'rounds_kept', 't_rounds_won', 'ct_rounds_won', 'pose_detail'])
    .limit(500);

const forRound = (explore, label, fields, matchId, roundNumber) =>
    query(explore)
        .label(label)
        .dimensions(fields)
        .filters([
            { field: 'match_id', operator: 'equals', value: matchId },
            { field: 'round_number', operator: 'equals', value: roundNumber },
        ])
        .limit(500);

export const roundsQuery = (matchId) =>
    query('fct_rounds')
        .label('Rounds of the chosen match')
        .dimensions(['round_number', 'winner_side_label', 'end_reason', 'round_seconds', 'bomb_site'])
        .filters([{ field: 'match_id', operator: 'equals', value: matchId }])
        .limit(100);

export const outlineQuery = (mapName) =>
    query('fct_map_cells')
        .label('Map outline from where players stood')
        .dimensions(['x', 'y'])
        .metrics(['total_seconds_spent'])
        .filters([{ field: 'map_name', operator: 'equals', value: mapName }])
        .limit(5000);

export const positionsQuery = (matchId, roundNumber) =>
    query('fct_player_positions')
        .label('Player positions, twice a second')
        .dimensions(['player_number', 'half_second', 'side', 'pos_x', 'pos_y', 'pos_z', 'health', 'money', 'is_alive', 'weapon_name', 'has_bomb', 'yaw'])
        .filters([
            { field: 'match_id', operator: 'equals', value: matchId },
            { field: 'round_number', operator: 'equals', value: roundNumber },
        ])
        .limit(5000);

export const killsQuery = (matchId, roundNumber) =>
    forRound('fct_kills', 'Kills in the round',
        ['seconds_into_round', 'attacker_number', 'attacker_side', 'victim_number', 'victim_side', 'weapon_name', 'headshot',
            'attacker_x', 'attacker_y', 'attacker_z', 'victim_x', 'victim_y', 'victim_z'], matchId, roundNumber);

export const grenadesQuery = (matchId, roundNumber) =>
    forRound('fct_grenades', 'Grenades thrown in the round',
        ['seconds_into_round', 'player_number', 'grenade_type', 'thrower_x', 'thrower_y', 'thrower_z'], matchId, roundNumber);

export const bombQuery = (matchId, roundNumber) =>
    forRound('fct_bomb_events', 'Bomb events in the round', ['seconds_into_round', 'bomb_event', 'site'], matchId, roundNumber);

export const num = (v) => (v === null || v === undefined || v === '' ? null : Number(v));
export const bool = (v) => v === true || v === 'true' || v === 1;
export const sideOf = (label) => (String(label || '').includes('(T)') || label === 'T' ? 'T' : 'CT');

export function clock(seconds) {
    const s = Math.max(0, Math.floor(seconds));
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

/** Rows of positions -> one sorted track of samples per player. */
export function buildTracks(rows) {
    const tracks = new Map();
    for (const r of rows || []) {
        const p = num(r.player_number);
        if (!tracks.has(p)) tracks.set(p, []);
        tracks.get(p).push({
            t: num(r.half_second) / 2, x: num(r.pos_x), y: num(r.pos_y), z: num(r.pos_z), health: num(r.health), money: num(r.money),
            alive: bool(r.is_alive), weapon: r.weapon_name, bomb: bool(r.has_bomb), yaw: num(r.yaw), side: r.side,
        });
    }
    for (const samples of tracks.values()) samples.sort((a, b) => a.t - b.t);
    return tracks;
}

/** A player's state at time t, moving smoothly between the two nearest readings. */
export function stateAt(samples, t) {
    if (!samples || !samples.length) return null;
    let lo = 0;
    let hi = samples.length - 1;
    if (t <= samples[0].t) return samples[0];
    if (t >= samples[hi].t) return samples[hi];
    while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (samples[mid].t <= t) lo = mid; else hi = mid;
    }
    const a = samples[lo];
    const b = samples[hi];
    const f = (t - a.t) / (b.t - a.t || 1);
    return { ...a, x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f, z: a.z + (b.z - a.z) * f };
}

/** Where the bomb was planted: the last place its carrier stood before the plant. */
export function plantSpot(tracks, plantTime) {
    let best = null;
    for (const samples of tracks.values()) {
        for (const s of samples) {
            if (s.bomb && s.t <= plantTime + 0.5 && (!best || s.t > best.t)) best = s;
        }
    }
    return best ? { x: best.x, y: best.y, z: best.z } : null;
}
