"""usdconf: the assertions pass right stages and fail wrong ones (negative controls), offline. Needs pxr."""
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("pxr")
from pxr import Gf, Usd, UsdGeom  # noqa: E402

from x3dnv import usdconf  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def tri_stage(tmp_path, up, pts):
    st = Usd.Stage.CreateNew(str(tmp_path / f"t-{up}.usda"))
    UsdGeom.SetStageUpAxis(st, up)
    UsdGeom.SetStageMetersPerUnit(st, 1.0)
    m = UsdGeom.Mesh.Define(st, "/World/Tri")
    m.CreatePointsAttr([Gf.Vec3f(*p) for p in pts])
    m.CreateFaceVertexCountsAttr([3])
    m.CreateFaceVertexIndicesAttr([0, 1, 2])
    st.GetRootLayer().Save()
    return st


BBOX = {"kind": "bbox", "x3d_size": [2, 1, 0], "tol": 1e-6}   # X3D: 2 wide (x), 1 tall (y), flat in z


def test_bbox_accepts_y_up_and_z_up(tmp_path):
    assert usdconf.check(tri_stage(tmp_path, "Y", [(0, 0, 0), (2, 0, 0), (0, 1, 0)]), BBOX)[0]
    assert usdconf.check(tri_stage(tmp_path, "Z", [(0, 0, 0), (2, 0, 0), (0, 0, 1)]), BBOX)[0]


def test_bbox_rejects_axis_that_disagrees_with_geometry(tmp_path):
    # negative control: Z-up points written but the stage still declares Y up (the classic missing-rotation bug)
    ok, why = usdconf.check(tri_stage(tmp_path, "Y", [(0, 0, 0), (2, 0, 0), (0, 0, 1)]), BBOX)
    assert not ok, why


def test_bbox_rejects_lost_scale(tmp_path):
    ok, _ = usdconf.check(tri_stage(tmp_path, "Y", [(0, 0, 0), (1, 0, 0), (0, 1, 0)]), BBOX)
    assert not ok


def test_counts_values_and_any_of(tmp_path):
    st = tri_stage(tmp_path, "Y", [(0, 0, 0), (1, 0, 0), (0, 1, 0)])
    p = st.GetPrimAtPath("/World/Tri")
    p.CreateAttribute("x3d:meta:IFC:class", usdconf_string_array()).Set(["IfcBeam"])
    UsdGeom.Mesh(p).CreateDisplayColorAttr([Gf.Vec3f(1, 0, 0)])
    assert usdconf.check(st, {"kind": "count", "type": "Mesh", "min": 1, "max": 1})[0]
    assert not usdconf.check(st, {"kind": "count", "api": "PhysicsRigidBodyAPI", "min": 1})[0]
    assert usdconf.check(st, {"kind": "value_anywhere", "value": "IfcBeam"})[0]
    assert not usdconf.check(st, {"kind": "value_anywhere", "value": "IfcColumn"})[0]
    red = {"kind": "any_of", "of": [{"kind": "attr", "attr": "primvars:displayColor", "approx": [[1, 0, 0]]},
                                    {"kind": "attr", "type": "Shader", "attr": "inputs:diffuseColor", "approx": [1, 0, 0]}]}
    assert usdconf.check(st, red)[0]
    blue = json.loads(json.dumps(red).replace("[1, 0, 0]", "[0, 0, 1]"))
    assert not usdconf.check(st, blue)[0]


def usdconf_string_array():
    from pxr import Sdf
    return Sdf.ValueTypeNames.StringArray


def test_external_translator_that_writes_an_empty_stage_fails(tmp_path):
    # negative control end to end: a "translator" that writes a valid but empty stage must fail every real case
    tool = tmp_path / "empty_tool.py"
    tool.write_text("import sys\nfrom pxr import Usd\ns = Usd.Stage.CreateNew(sys.argv[2])\ns.Save()\n")
    rec = usdconf.run(ROOT / "conformance/cases.json", [sys.executable, str(tool), "{in}", "{out}"],
                      {"scene", "splats"}, None, "control")
    assert rec["tally"].get("pass", 0) == 0
    assert rec["tally"]["fail"] == 6


def test_every_case_has_a_fixture_and_covers_known_nodes():
    pack = json.loads((ROOT / "conformance/cases.json").read_text())
    nodes = set(json.loads((ROOT / "spec/x3d-node-index.json").read_text())["versions"]["4.1"]["nodes"])
    for c in pack["cases"]:
        assert (ROOT / "conformance/cases" / f"{c['id']}.x3d").exists(), c["id"]
        assert set(c["covers"]) <= nodes, c["id"]
