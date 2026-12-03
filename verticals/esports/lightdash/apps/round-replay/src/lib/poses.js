// Body poses: every joint of a player's skeleton, a few times a second. Only a few matches have them.
import { query } from '@lightdash/query-sdk';
import { num } from '@/lib/replay';

/** Poses for half of the players in a round (1 to 5, or 6 to 10), to keep each answer under the row limit. */
export const posesQuery = (matchId, roundNumber, firstHalf) =>
    query('fct_player_poses')
        .label(firstHalf ? 'Body poses, players 1 to 5' : 'Body poses, players 6 to 10')
        .dimensions(['player_number', 'seconds_into_round', 'root_x', 'root_y', 'root_z', 'joints_text'])
        .filters([
            { field: 'match_id', operator: 'equals', value: matchId },
            { field: 'round_number', operator: 'equals', value: roundNumber },
            { field: 'player_number', operator: firstHalf ? 'lessThanOrEqual' : 'greaterThan', value: 5 },
        ])
        .limit(5000);

/** Rows -> for each player, their poses in time order. Each pose is every joint's x, y, z in game units. */
export function buildPoses(...rowSets) {
    const byPlayer = new Map();
    for (const rows of rowSets) {
        for (const r of rows || []) {
            const root = [num(r.root_x), num(r.root_y), num(r.root_z)];
            const offsets = String(r.joints_text || '').split(' ');
            const joints = new Float32Array(offsets.length);
            for (let i = 0; i < offsets.length; i += 1) joints[i] = root[i % 3] + Number(offsets[i]);
            const player = num(r.player_number);
            if (!byPlayer.has(player)) byPlayer.set(player, []);
            byPlayer.get(player).push({ t: num(r.seconds_into_round), joints });
        }
    }
    for (const samples of byPlayer.values()) samples.sort((a, b) => a.t - b.t);
    return byPlayer;
}

/** A player's joints at time t, moving smoothly between the two nearest poses. Null when there is none close by. */
export function poseAt(samples, t, into) {
    if (!samples || !samples.length) return null;
    let lo = 0;
    let hi = samples.length - 1;
    while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (samples[mid].t <= t) lo = mid; else hi = mid;
    }
    const a = samples[lo];
    const b = samples[hi];
    if (t < a.t - 1 || t > b.t + 1) return null;
    const same = a.joints.length === b.joints.length && b.t - a.t <= 1.5 && b.t > a.t;
    const f = same ? Math.min(1, Math.max(0, (t - a.t) / (b.t - a.t))) : (Math.abs(t - a.t) <= Math.abs(t - b.t) ? 0 : 1);
    const out = into && into.length === a.joints.length ? into : new Float32Array(a.joints.length);
    const end = same ? b.joints : (f === 0 ? a.joints : b.joints);
    for (let i = 0; i < out.length; i += 1) out[i] = same ? a.joints[i] + (end[i] - a.joints[i]) * f : end[i];
    return out;
}

/**
 * Which joints to join with lines. The dataset does not name the joints or say how they connect, so each joint is
 * joined to its nearest neighbour already in the figure (a minimum spanning tree), worked out once from one pose.
 */
export function boneLinks(joints) {
    const count = joints.length / 3;
    const inTree = new Uint8Array(count);
    const best = new Float32Array(count).fill(Infinity);
    const from = new Int16Array(count).fill(-1);
    const links = [];
    let current = 0;
    inTree[0] = 1;
    for (let added = 1; added < count; added += 1) {
        let next = -1;
        for (let j = 0; j < count; j += 1) {
            if (inTree[j]) continue;
            const dx = joints[j * 3] - joints[current * 3];
            const dy = joints[j * 3 + 1] - joints[current * 3 + 1];
            const dz = joints[j * 3 + 2] - joints[current * 3 + 2];
            const d = dx * dx + dy * dy + dz * dz;
            if (d < best[j]) { best[j] = d; from[j] = current; }
            if (next === -1 || best[j] < best[next]) next = j;
        }
        inTree[next] = 1;
        if (best[next] > 0.5 && best[next] < 60 * 60) links.push(from[next], next); // skip joints on top of each other and strays
        current = next;
    }
    return links;
}
