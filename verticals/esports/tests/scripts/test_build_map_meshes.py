"""The block maps: outer faces of filled blocks become rectangles, and neighbours that line up are joined."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import build_map_meshes as maps  # noqa: E402


def area(faces: np.ndarray) -> int:
    return int(sum((int(a1) - int(a0)) * (int(b1) - int(b0)) for _, _, a0, b0, a1, b1 in faces))


def test_one_block_has_six_faces():
    filled = np.zeros((3, 3, 3), dtype=bool)
    filled[1, 1, 1] = True
    faces = maps.rectangles(filled)
    assert len(faces) == 6
    assert sorted(faces[:, 0].tolist()) == [0, 1, 2, 3, 4, 5]


def test_a_flat_slab_is_joined_into_one_rectangle_a_side():
    filled = np.zeros((6, 5, 3), dtype=bool)
    filled[1:5, 1:4, 1] = True  # 4 by 3 blocks, one thick
    faces = maps.rectangles(filled)
    top = faces[faces[:, 0] == 4]
    assert len(top) == 1 and area(top) == 12
    assert len(faces) == 6  # top, bottom and four edges


def test_faces_between_two_blocks_are_not_drawn():
    filled = np.zeros((4, 3, 3), dtype=bool)
    filled[1:3, 1, 1] = True  # two blocks side by side
    assert area(maps.rectangles(filled)) == 10  # 12 faces less the two that touch


def test_points_cover_a_triangle_closely():
    a, b, c = (np.array([p], dtype=float) for p in ([0, 0, 0], [100, 0, 0], [0, 100, 0]))
    points = maps.sample_points(a, b, c, spacing=10)
    assert points[:, 0].min() == 0 and points[:, 0].max() == 100
    assert np.all(points[:, 0] + points[:, 1] <= 100 + 1e-9)
    assert len(points) > 50
