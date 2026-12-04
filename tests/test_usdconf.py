"""usdconf: the assertions pass right stages and fail wrong ones (negative controls), offline. Needs pxr."""
import json
import math
import sys
from pathlib import Path

import numpy as np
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


def _moving_tri(tmp_path, samples):
    """A triangle (x 1..2) under an Xform whose matrix op has the given {timecode: Gf.Matrix4d} samples."""
    st = Usd.Stage.CreateNew(str(tmp_path / f"m{len(samples)}.usda"))
    UsdGeom.SetStageUpAxis(st, "Y")
    st.SetTimeCodesPerSecond(24)
    x = UsdGeom.Xform.Define(st, "/World/X")
    op = x.AddTransformOp()
    for tc, m in samples.items():
        op.Set(m, tc)
    m = UsdGeom.Mesh.Define(st, "/World/X/Tri")
    m.CreatePointsAttr([Gf.Vec3f(1, 0, 0), Gf.Vec3f(2, 0, 0), Gf.Vec3f(1, 1, 0)])
    m.CreateFaceVertexCountsAttr([3])
    m.CreateFaceVertexIndicesAttr([0, 1, 2])
    return st


def test_center_at_rejects_a_stage_that_does_not_move(tmp_path):
    st = _moving_tri(tmp_path, {0: Gf.Matrix4d(1)})
    assert usdconf.check(st, {"kind": "center_at", "t": 0, "x": 1.5})[0]
    assert not usdconf.check(st, {"kind": "center_at", "t": 1, "x": 0.0, "tol": 2e-3})[0]


def test_center_at_rejects_two_key_matrix_lerp(tmp_path):
    # negative control for slerp: only the two end keys of a half turn about Y; USD lerps the matrices between them,
    # which shrinks the triangle instead of turning it, so the quarter-time centre is 0.75, not cos(45 deg) * 1.5
    half = Gf.Matrix4d(1).SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), 180))
    st = _moving_tri(tmp_path, {0: Gf.Matrix4d(1), 48: half})
    ok, why = usdconf.check(st, {"kind": "center_at", "t": 0.5, "x": 1.06066, "tol": 2e-3})
    assert not ok, why


LOOM = Path(__import__("os").environ.get("X3DNV_LOOM", Path.home() / "Projects/x3d/work/loom-learnings-scivis"))


@pytest.mark.skipif(not (LOOM / "formats/usd/x3dusd.py").exists(), reason="x3d.loom checkout not found")
def test_behaviour_reports_routes_it_cannot_bake(tmp_path):
    from x3dnv import x3d2usdbehave as xb
    rep = xb.convert(ROOT / "conformance/cases/behaviour-position-interp.x3d", tmp_path / "p.usda", LOOM)
    assert rep["animated"] == [{"DEF": "Mover", "fields": ["translation"], "frames": 49}]
    assert rep["timeSensors"] == [{"DEF": "Clock", "cycleInterval": 2.0, "loop": True}] and rep["lost"] == []
    st = Usd.Stage.Open(str(tmp_path / "p.usda"))
    assert "x3d:behaviour" in st.GetRootLayer().customLayerData
    src = tmp_path / "s.x3d"     # a ScalarInterpolator chain is not bakeable: reported, never dropped in silence
    src.write_text((ROOT / "conformance/cases/behaviour-position-interp.x3d").read_text().replace(
        "</Scene>", "<ScalarInterpolator DEF='Fade' key='0 1' keyValue='0 1'/>"
        "<ROUTE fromNode='Clock' fromField='fraction_changed' toNode='Fade' toField='set_fraction'/></Scene>"))
    rep = xb.convert(src, tmp_path / "s.usda", LOOM)
    lost = {(x["node"], x.get("DEF")) for x in rep["lost"]}
    assert ("ScalarInterpolator", "Fade") in lost and any(x["node"] == "ROUTE" for x in rep["lost"])


def test_hsv_lerp_matches_x_ite_rules():
    from x3dnv.x3d2usdbehave import hsv_lerp
    close = lambda a, b: all(abs(x - y) < 1e-6 for x, y in zip(a, b))  # noqa: E731
    assert close(hsv_lerp([1, 0, 0], [0, 0, 1], 0.5), [1, 0, 1])            # shorter hue path: via magenta
    assert close(hsv_lerp([0, 0, 0], [0, 1, 0], 0.5), [0.25, 0.5, 0.25])    # grey endpoint borrows the hue
    assert close(hsv_lerp([1, 0, 0], [1, 1, 0], 1.0), [1, 1, 0])


def test_colour_case_rejects_rgb_blend(tmp_path):
    # negative control: a writer that blends red -> blue in RGB gives (0.5, 0, 0.5) mid-way, not magenta
    from pxr import Sdf, UsdShade
    st = Usd.Stage.CreateNew(str(tmp_path / "rgb.usda"))
    st.SetTimeCodesPerSecond(24)
    sh = UsdShade.Shader.Define(st, "/World/Looks/M/Surface")
    a = sh.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f)
    for f, v in ((0, (1, 0, 0)), (24, (0.5, 0, 0.5)), (48, (0, 0, 1))):
        a.Set(Gf.Vec3f(*v), f)
    case = next(c for c in json.loads((ROOT / "conformance/cases.json").read_text())["cases"]
                if c["id"] == "behaviour-color-diffuse-hsv")
    ok = [usdconf.check(st, x)[0] for x in case["asserts"]]
    assert ok == [True, False, True]


def test_sequencer_is_a_step_function():
    from x3dnv.x3d2usdbehave import seq_value
    a = {"key": "0 0.3333 0.6667", "keyValue": "0 1 2"}
    assert [seq_value("IntegerSequencer", a, f) for f in (0, 0.3332, 0.3333, 0.66, 0.6667, 1)] == [0, 0, 1, 1, 2, 2]
    b = {"key": "0.2 0.5", "keyValue": "true false"}
    assert [seq_value("BooleanSequencer", b, f) for f in (0, 0.2, 0.49, 0.5, 1)] == [True, True, True, False, False]


def test_visible_at_rejects_a_switch_written_with_every_choice_visible(tmp_path):
    # negative control: a writer that turns Switch into a plain Group shows all three choices
    st = Usd.Stage.CreateNew(str(tmp_path / "allvis.usda"))
    for i, x in enumerate((0, 3, 6)):
        m = UsdGeom.Mesh.Define(st, f"/World/Sw/C{i}")
        m.CreatePointsAttr([Gf.Vec3f(x, 0, 0), Gf.Vec3f(x + 1, 0, 0), Gf.Vec3f(x, 1, 0)])
        m.CreateFaceVertexCountsAttr([3])
        m.CreateFaceVertexIndicesAttr([0, 1, 2])
    case = next(c for c in json.loads((ROOT / "conformance/cases.json").read_text())["cases"]
                if c["id"] == "behaviour-switch-static")
    ok, why = usdconf.check(st, case["asserts"][0])
    assert not ok and why.startswith("3 visible"), why


def _case(cid):
    return next(c for c in json.loads((ROOT / "conformance/cases.json").read_text())["cases"] if c["id"] == cid)


def test_hanim_case_rejects_rotation_about_the_origin(tmp_path):
    # negative control: a writer that drops HAnimJoint.center turns the arm about the origin, not the shoulder
    st = Usd.Stage.CreateNew(str(tmp_path / "pivot.usda"))
    st.SetTimeCodesPerSecond(24)
    x = UsdGeom.Xform.Define(st, "/World/Arm")
    op = x.AddTransformOp()
    for f in range(49):
        op.Set(Gf.Matrix4d(1).SetRotate(Gf.Rotation(Gf.Vec3d(0, 1, 0), 180 * f / 48)), f)
    for i, x0 in enumerate((1, 2)):
        m = UsdGeom.Mesh.Define(st, f"/World/Arm/S{i}")
        m.CreatePointsAttr([Gf.Vec3f(x0, 0, 0), Gf.Vec3f(x0 + 1, 0, 0), Gf.Vec3f(x0, 1, 0)])
        m.CreateFaceVertexCountsAttr([3])
        m.CreateFaceVertexIndicesAttr([0, 1, 2])
    ok = [usdconf.check(st, a)[0] for a in _case("hanim-joint-rotation")["asserts"]]
    assert ok[0] and not ok[-1], ok


def test_light_case_rejects_a_static_intensity(tmp_path):
    # negative control: a writer that converts the PointLight but drops the ScalarInterpolator ROUTE
    from pxr import UsdLux
    st = Usd.Stage.CreateNew(str(tmp_path / "lux.usda"))
    st.SetTimeCodesPerSecond(24)
    UsdLux.SphereLight.Define(st, "/World/Bulb").CreateIntensityAttr(1.0)
    ok = [usdconf.check(st, a)[0] for a in _case("behaviour-scalar-light-intensity")["asserts"]]
    assert ok == [True, False, False]


def test_joint_centre_cancels_into_translation():
    from x3dnv.x3d2usdbehave import _joint_local
    t, q, s = _joint_local({"center": "2 0 0", "rotation": "0 1 0 1"}, np.array([1.0, 0, 0]))
    assert list(t) == [1.0, 0, 0] and abs(q[0] - math.cos(0.5)) < 1e-12 and list(s) == [1, 1, 1]


@pytest.mark.skipif(not (LOOM / "formats/usd/x3dusd.py").exists(), reason="x3d.loom checkout not found")
def test_proto_case_rejects_a_writer_that_ignores_field_values(tmp_path):
    # negative control: expanding every instance with the interface defaults puts both pennants at x 0..1, red
    from x3dnv import x3d2usdbehave as xb
    src = tmp_path / "defaults.x3d"
    text = (ROOT / "conformance/cases/proto-instances.x3d").read_text()
    src.write_text(text.replace("<fieldValue name='offset' value='3 0 0'/><fieldValue name='colour' value='0 0 1'/>", ""))
    xb.convert(src, tmp_path / "d.usda", LOOM)
    st = Usd.Stage.Open(str(tmp_path / "d.usda"))
    ok = [usdconf.check(st, a)[0] for a in _case("proto-instances")["asserts"]]
    assert ok[0] and not ok[1] and not ok[2], ok


def test_proto_expansion_follows_x3d_wgpu_rules():
    import xml.etree.ElementTree as ET
    from x3dnv import protos
    root = ET.parse(ROOT / "conformance/cases/proto-route-interface.x3d").getroot()
    notes = protos.expand(root)
    assert notes["expanded"] == 1 and notes["problems"] == []
    t = root.find("Scene/Transform")
    assert t.get("DEF") == "Spinner" and t.get("rotation") == "0 1 0 0"          # instance DEF names the first root
    routes = [(r.get("toNode"), r.get("toField")) for r in root.iter("ROUTE")]
    assert ("Spinner", "rotation") in routes                                      # interface ROUTE rewritten
    assert not list(root.iter("ProtoDeclare"))
    root = ET.fromstring("<X3D><Scene><ProtoInstance name='Nope' DEF='N'/></Scene></X3D>")
    assert protos.expand(root)["problems"][0]["what"] == "no ProtoDeclare of that name"


def test_time_remap_case_rejects_a_writer_that_ignores_the_ease(tmp_path):
    # negative control: baking the PositionInterpolator straight from the clock gives x 3.5 at t=1, not the eased 5.1
    st = _moving_tri(tmp_path, {f: Gf.Matrix4d(1).SetTranslate(Gf.Vec3d(4 * f / 48, 0, 0)) for f in range(49)})
    ok = [usdconf.check(st, a)[0] for a in _case("behaviour-scalar-time-remap")["asserts"]]
    assert ok == [True, False, True]


def test_coordinate_case_rejects_static_points(tmp_path):
    st = _moving_tri(tmp_path, {0: Gf.Matrix4d(1)})
    ok = [usdconf.check(st, a)[0] for a in _case("behaviour-coordinate-interp")["asserts"]]
    assert ok == [True, False, False]


@pytest.mark.skipif(not (LOOM / "formats/usd/x3dusd.py").exists(), reason="x3d.loom checkout not found")
def test_proto_instances_share_one_prototype(tmp_path):
    from x3dnv import x3d2usdbehave as xb
    rep = xb.convert(ROOT / "conformance/cases/proto-shared.x3d", tmp_path / "s.usda", LOOM)
    assert rep["proto_sharing"] == [{"name": "Post", "instances": 3, "instanceable": 3}]
    st = Usd.Stage.Open(str(tmp_path / "s.usda"))
    assert len(st.GetPrototypes()) == 1
    assert st.GetPrimAtPath("/X3DProtos").GetSpecifier() == __import__("pxr").Sdf.SpecifierClass
    # a colour bound below the root keeps the reference but cannot be instanceable
    rep = xb.convert(ROOT / "conformance/cases/proto-instances.x3d", tmp_path / "i.usda", LOOM)
    assert rep["proto_sharing"] == [{"name": "Pennant", "instances": 2, "instanceable": 1}]


def test_line_set_case_rejects_lines_drawn_as_one_polyline(tmp_path):
    # negative control: ignoring the -1 separators joins both runs into one 5-point curve
    st = Usd.Stage.CreateNew(str(tmp_path / "one.usda"))
    c = UsdGeom.BasisCurves.Define(st, "/World/L")
    c.CreateTypeAttr("linear")
    c.CreatePointsAttr([Gf.Vec3f(0, 0, 0), Gf.Vec3f(1, 0, 0), Gf.Vec3f(1, 1, 0), Gf.Vec3f(2, 0, 0), Gf.Vec3f(2, 2, 0)])
    c.CreateCurveVertexCountsAttr([5])
    ok = [usdconf.check(st, a)[0] for a in _case("geometry-indexed-line-set")["asserts"]]
    assert ok[0] and not ok[1], ok
