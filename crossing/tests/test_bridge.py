"""The bridge without Omniverse: reading X3D, weights, the clip. Needs Blender's `bpy` for the import; skips without it."""
import json
import pathlib
import numpy as np
import pytest

pytest.importorskip("bpy")
from crossing import blend, building, ifc
HERE = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def X(): return blend.start()


def box(a, b, c, at=(0, 0, 0)):
    P = np.array([(x, y, z) for x in (0, a) for y in (0, b) for z in (0, c)], float) + at; return P, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def test_solid_matches_the_box_formula(X):
    P, F = box(2, 3, 4, (10, -5, 1)); V, com, J = X._solid(P, F, 7.0); m = 7 * 24
    assert V == pytest.approx(24); assert com == pytest.approx([11, -3.5, 3]); assert J == pytest.approx([m * 25 / 12, 0, 0, m * 20 / 12, 0, m * 13 / 12], abs=1e-6)
    assert X._solid(P, [f[::-1] for f in F], 7.0)[2] == pytest.approx(J, abs=1e-6)      # an inside-out mesh weighs the same


def test_handbook_density(): assert ifc.density("Structural steel S355") == 7850 and ifc.density("Glulam GL28h") == 460 and ifc.density("Unobtainium") == 0


def test_lab_keeps_its_data(X):
    e = X.read_building(str(HERE / "scenes/robotics-lab.x3d")); assert len(e) == 62; assert all(len(x["data"]["GlobalId"]) == 22 for x in e); c = next(x for x in e if x["data"]["Name"] == "Column 0A"); assert np.ptp(np.array(c["points"]), 0)[1] == pytest.approx(5.0)      # X3D is y up


@pytest.mark.parametrize("scene,loose", [("robotics-lab", 12), ("robotics-lab-clipped", 0)])
def test_who_is_held(scene, loose, tmp_path):
    building.write(str(HERE / f"scenes/{scene}.x3d"), str(tmp_path)); c = json.load(open(tmp_path / "contacts.json")); ok = set(c["held"]); todo = list(ok)
    while todo:
        i = todo.pop()
        for a, b, _ in c["pairs"]:
            for j, k in ((a, b), (b, a)):
                if j == i and k not in ok: ok.add(k); todo.append(k)
    assert len(c["names"]) - len(ok) == loose
