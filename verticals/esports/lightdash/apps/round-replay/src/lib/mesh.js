// Loads a map's 3D shape: the game's own geometry rebuilt in small blocks by scripts/build_map_meshes.py.
// Each file is 60 to 180 KB and is fetched only when its map is first opened in 3D.
const files = import.meta.glob('@/assets/meshes/*.bin', { query: '?url', import: 'default' });
const cache = new Map();

/** Corner positions (x, y, z), triangle indices, and the heights players stand between, for a key like "de_mirage". */
export function loadMesh(mapKey) {
    if (!cache.has(mapKey)) cache.set(mapKey, fetchMesh(mapKey));
    return cache.get(mapKey);
}

async function fetchMesh(mapKey) {
    const entry = Object.entries(files).find(([path]) => path.endsWith(`/${mapKey}.bin`));
    if (!entry) throw new Error(`There is no 3D map for ${mapKey}`);
    const url = await entry[1]();
    const response = await fetch(url);
    if (!response.ok) throw new Error(`The 3D map could not be loaded (${response.status})`);
    const buffer = await response.arrayBuffer();
    const view = new DataView(buffer);
    const count = view.getUint32(4, true);
    const origin = [0, 1, 2].map((i) => view.getFloat32(8 + i * 4, true));
    const block = view.getFloat32(20, true);
    const play = [view.getFloat32(24, true), view.getFloat32(28, true)]; // lowest and highest a player can stand
    const faces = new Uint8Array(buffer, 32, count * 6);

    // Each face is a rectangle on one side of a slab of blocks: 4 corners, 2 triangles.
    const positions = new Float32Array(count * 12);
    const indices = new Uint32Array(count * 6);
    const high = [-Infinity, -Infinity, -Infinity];
    for (let f = 0; f < count; f += 1) {
        const [direction, layer, a0, b0, a1, b1] = faces.subarray(f * 6, f * 6 + 6);
        const axis = direction >> 1;
        const [axisA, axisB] = [0, 1, 2].filter((i) => i !== axis);
        const depth = direction % 2 === 0 ? layer + 1 : layer;
        const corners = [[a0, b0], [a1, b0], [a1, b1], [a0, b1]];
        corners.forEach(([a, b], corner) => {
            const p = [0, 0, 0];
            p[axis] = depth;
            p[axisA] = a;
            p[axisB] = b;
            for (let i = 0; i < 3; i += 1) {
                const value = origin[i] + p[i] * block;
                positions[f * 12 + corner * 3 + i] = value;
                if (value > high[i]) high[i] = value;
            }
        });
        indices.set([f * 4, f * 4 + 1, f * 4 + 2, f * 4, f * 4 + 2, f * 4 + 3], f * 6);
    }
    return { positions, indices, low: origin, size: high.map((v, i) => v - origin[i]), play };
}
