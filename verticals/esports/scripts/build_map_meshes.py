"""Rebuild each map in small blocks, from the game's own 3D geometry, for the round replay app's 3D view.

Why blocks: Lightdash accepts an app of about 5 MB in all. The game's geometry for the eight maps is 43 MB, and
simplifying it 10 times over leaves shards. Rebuilding it in blocks keeps every wall and floor in the right place,
gives each map the same clean look and comes to about 2 MB for all eight.

Sources:
- Geometry: the awpy project's data release (`uvx awpy get` downloads it to ~/.awpy/<release>/geometry/<map>.mesh).
  Each file is Counter-Strike 2's collision geometry for one map: a 16-byte header ("AWMH", version, vertex count,
  triangle count), vertices as three 32-bit floats, then triangles as three 32-bit vertex numbers. Valve's property.
- Where players stand: `fct_player_positions` in BigQuery (needs GOOGLE_APPLICATION_CREDENTIALS or gcloud login).

Steps for each map:
1. Divide the map into columns COLUMN units square and note the heights players have stood at in each.
2. Keep the geometry in and next to those columns: surfaces that face up (floors, crate tops, ledges) up to
   LEDGE above the highest standing height nearby, and walls up to WALL above it. Ceilings, roofs and everything
   outside the playable area are dropped, so the result is open from above like a doll's house.
3. Mark every block the kept geometry passes through. A block is the smallest size, at least 16 units, that lets the
   map fit in 255 blocks each way.
4. Describe the blocks' outer faces as rectangles, joining neighbours that line up.

Output file, little-endian: "CSB1", rectangle count (32-bit), the position of block (0, 0, 0) as x, y, z and the
block size (32-bit floats), the lowest and highest standing height (32-bit floats), then 6 bytes a rectangle:
direction (0 to 5: facing +x, -x, +y, -y, +z, -z), its layer along that direction, then start and end (exclusive)
along the two other axes in x, y, z order.

Run: uv run --with numpy python scripts/build_map_meshes.py ~/.awpy/2000951/geometry
"""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

import numpy as np

OUT = Path("lightdash/apps/round-replay/src/assets/meshes")
MAPS = ["de_ancient", "de_anubis", "de_cache", "de_dust2", "de_inferno", "de_mirage", "de_nuke", "de_overpass"]
COLUMN, LEDGE, WALL, MARGIN = 48, 120, 150, 96
PROJECT = os.environ.get("GCP_PROJECT", "lightdash-analytics")


def standing_heights(client, map_name: str) -> dict[tuple[int, int], tuple[float, float]]:
    """For each column players have stood in: the lowest and highest height they stood at."""
    rows = client.query(
        f"select div(cast(pos_x as int64) + 100000, {COLUMN}) as cx, div(cast(pos_y as int64) + 100000, {COLUMN}) as cy, "
        f"min(pos_z) as low, max(pos_z) as high from `{PROJECT}.lightdash_demo_esports.fct_player_positions` "
        f"where is_alive and map = '{map_name}' group by 1, 2 having count(*) >= 3").result()
    return {(r.cx, r.cy): (r.low, r.high) for r in rows}


def sample_points(a: np.ndarray, b: np.ndarray, c: np.ndarray, spacing: float) -> np.ndarray:
    """Points spread over every triangle, no further apart than `spacing`."""
    longest = np.maximum.reduce([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(a - c, axis=1)])
    steps = np.minimum(np.ceil(longest / spacing).astype(int) + 1, 400)
    out = []
    for n in np.unique(steps):
        chosen = steps == n
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing="ij")
        keep = i + j <= n
        u, v = (i[keep] / n)[None, :, None], (j[keep] / n)[None, :, None]
        ta, tb, tc = a[chosen][:, None, :], b[chosen][:, None, :], c[chosen][:, None, :]
        for start in range(0, len(ta), 2000):  # in parts, to keep memory down
            s = slice(start, start + 2000)
            out.append((ta[s] + (tb[s] - ta[s]) * u + (tc[s] - ta[s]) * v).reshape(-1, 3))
    return np.concatenate(out) if out else np.zeros((0, 3))


def rectangles(filled: np.ndarray) -> np.ndarray:
    """The outer faces of the filled blocks as rectangles: (direction, layer, a0, b0, a1, b1)."""
    found = []
    for axis in range(3):
        moved = np.moveaxis(filled, axis, 0)
        for sign, direction in ((1, axis * 2), (-1, axis * 2 + 1)):
            neighbour = np.zeros_like(moved)
            if sign == 1:
                neighbour[:-1] = moved[1:]
            else:
                neighbour[1:] = moved[:-1]
            exposed = moved & ~neighbour
            for layer in np.nonzero(exposed.any(axis=(1, 2)))[0]:
                open_runs: dict[tuple[int, int], int] = {}  # (b0, b1) -> the row the rectangle started on
                mask = exposed[layer]
                for row in range(mask.shape[0] + 1):
                    runs = set()
                    if row < mask.shape[0] and mask[row].any():
                        edges = np.diff(np.concatenate(([0], mask[row].astype(np.int8), [0])))
                        runs = set(zip(np.nonzero(edges == 1)[0].tolist(), np.nonzero(edges == -1)[0].tolist()))
                    for run in [r for r in open_runs if r not in runs]:
                        found.append((direction, layer, open_runs.pop(run), run[0], row, run[1]))
                    for run in runs:
                        open_runs.setdefault(run, row)
    return np.array(found, dtype=np.uint8)


def convert(source: Path, heights: dict, out: Path) -> tuple[int, float, int]:
    data = source.read_bytes()
    magic, _version, n_vertices, n_triangles = struct.unpack_from("<4sIII", data, 0)
    if magic != b"AWMH":
        raise ValueError(f"{source}: not an awpy mesh file")
    vertices = np.frombuffer(data, dtype="<f4", count=n_vertices * 3, offset=16).reshape(-1, 3).astype(np.float64)
    triangles = np.frombuffer(data, dtype="<u4", count=n_triangles * 3, offset=16 + n_vertices * 12).reshape(-1, 3)

    # The highest standing height in each column and its eight neighbours; -inf where nobody goes.
    columns = np.array(list(heights))
    cx0, cy0 = columns.min(axis=0) - 2
    shape = tuple(columns.max(axis=0) - (cx0, cy0) + 3)
    top = np.full(shape, -np.inf)
    for (cx, cy), (_, high) in heights.items():
        top[cx - cx0, cy - cy0] = high
    near = top.copy()
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            near = np.maximum(near, np.roll(np.roll(top, dx, axis=0), dy, axis=1))

    def top_at(points: np.ndarray) -> np.ndarray:
        ix = np.clip((points[:, 0].astype(np.int64) + 100000) // COLUMN - cx0, 0, shape[0] - 1)
        iy = np.clip((points[:, 1].astype(np.int64) + 100000) // COLUMN - cy0, 0, shape[1] - 1)
        return near[ix, iy]

    z_low = min(low for low, _ in heights.values())
    z_high = max(high for _, high in heights.values())
    a, b, c = vertices[triangles[:, 0]], vertices[triangles[:, 1]], vertices[triangles[:, 2]]
    normal = np.cross(b - a, c - a)
    up = normal[:, 2] / np.maximum(np.linalg.norm(normal, axis=1), 1e-9)
    centre = (a + b + c) / 3
    playable = np.isfinite(top_at(centre)) & (centre[:, 2] > z_low - 60) & (centre[:, 2] < z_high + WALL)
    wanted = playable & (up > -0.5)  # not ceilings
    a, b, c, up = a[wanted], b[wanted], c[wanted], up[wanted]

    low = np.array([vertices[triangles[playable]].reshape(-1, 3)[:, 0].min(), vertices[triangles[playable]].reshape(-1, 3)[:, 1].min(), z_low - 60])
    low[:2] = np.maximum(low[:2], [(cx0 + 2) * COLUMN - 100000 - MARGIN, (cy0 + 2) * COLUMN - 100000 - MARGIN])
    high = np.array([(cx0 + shape[0] - 1) * COLUMN - 100000 + MARGIN, (cy0 + shape[1] - 1) * COLUMN - 100000 + MARGIN, z_high + WALL])
    block = max(16.0, float(np.ceil((high - low).max() / 254)))
    size = np.ceil((high - low) / block).astype(int) + 1

    filled = np.zeros(size, dtype=bool)
    for flat, limit in ((up > 0.6, LEDGE), (up <= 0.6, WALL)):
        points = sample_points(a[flat], b[flat], c[flat], block / 2)
        points = points[np.all((points >= low) & (points < high), axis=1)]
        local_top = top_at(points)
        points = points[np.isfinite(local_top) & (points[:, 2] <= local_top + limit)]
        cells = ((points - low) / block).astype(int)
        filled[cells[:, 0], cells[:, 1], cells[:, 2]] = True

    faces = rectangles(filled)
    header = struct.pack("<4sI4f2f", b"CSB1", len(faces), *low, block, z_low, z_high)
    out.write_bytes(header + faces.tobytes())
    return len(faces), block, out.stat().st_size


if __name__ == "__main__":
    from google.cloud import bigquery

    folder = Path(sys.argv[1]).expanduser()
    client = bigquery.Client(project=PROJECT, location="US")
    OUT.mkdir(parents=True, exist_ok=True)
    for name in MAPS:
        count, block, size = convert(folder / f"{name}.mesh", standing_heights(client, name), OUT / f"{name}.bin")
        print(f"{name}: {count:,} rectangles of {block:.0f}-unit blocks, {size / 1e3:.0f} KB")
