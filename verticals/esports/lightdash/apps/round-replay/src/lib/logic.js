// The replay's pure logic: no imports, so the tests in tests/ run it with plain Node.

export const SIDE_COLOR = { T: 'var(--side-t)', CT: 'var(--side-ct)' };
export const SIDE_NAME = { T: 'Attackers', CT: 'Defenders' };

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

/** The number at the end of a match label such as "Mirage match 3", for sorting; 0 when there is none. */
export const matchNumber = (label) => Number(String(label).split(' ').pop()) || 0;

/** The maps that have matches, in alphabetical order. */
export const mapsOf = (rows) => [...new Set((rows || []).map((r) => r.map_name))].sort();

/** The matches on one map, in label order, each with its round count and whether it has body poses. */
export function matchesOn(rows, map) {
    return (rows || []).filter((r) => r.map_name === map)
        .map((r) => ({ id: r.match_id, label: r.match_label, rounds: num(r.rounds_kept), poses: Boolean(r.pose_detail) && r.pose_detail !== 'No body poses' }))
        .sort((a, b) => matchNumber(a.label) - matchNumber(b.label));
}

/** Rows of rounds -> rounds in order. */
export function roundsOf(rows) {
    return (rows || []).map((r) => ({
        number: num(r.round_number), winner: r.winner_side_label, reason: r.end_reason, seconds: num(r.round_seconds),
    })).sort((a, b) => a.number - b.number);
}

/** The value in the link when it is one of the options, otherwise the first option (or the fallback). */
export const pick = (options, chosen, fallback) => (options.includes(chosen) ? chosen : options[0] ?? fallback);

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

/** How far sideways the lower floor is drawn from the upper one, so the two sit side by side. */
export const FLOOR_GAP = 1.04;

/** True when a height is on the lower floor of a map that has two. */
export function isLower(floors, z) {
    return Boolean(floors) && z !== null && z !== undefined && z < floors.split;
}
