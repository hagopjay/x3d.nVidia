"""usd2x3d: joints must move in the X3D exactly as UsdPhysics says, judged by tools/usd2x3d_judge.py's own reader."""
import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("pxr")
from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics  # noqa: E402

from x3dnv import usd2x3d  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("usd2x3d_judge", ROOT / "tools/usd2x3d_judge.py")
judge = importlib.util.module_from_spec(spec)
sys.modules["usd2x3d_judge"] = judge
spec.loader.exec_module(judge)


class Stage:
    def __init__(self, path, up="Z"):
        self.path = path
        self.s = Usd.Stage.CreateNew(str(path))
        UsdGeom.SetStageUpAxis(self.s, up)
        UsdGeom.SetStageMetersPerUnit(self.s, 1.0)
        self.s.SetDefaultPrim(UsdGeom.Xform.Define(self.s, "/A").GetPrim())

    def body(self, name, at, mass=1.0, size=0.1):
        x = UsdGeom.Xform.Define(self.s, f"/A/{name}")
        x.AddTranslateOp().Set(Gf.Vec3d(*at))
        UsdPhysics.RigidBodyAPI.Apply(x.GetPrim())
        UsdPhysics.MassAPI.Apply(x.GetPrim()).CreateMassAttr(mass)
        UsdGeom.Cube.Define(self.s, f"/A/{name}/box").CreateSizeAttr(size)
        return f"/A/{name}"

    def joint(self, kind, name, b0, p0, b1, p1, axis="X", lo=None, hi=None, r0=None, closer=False):
        j = getattr(UsdPhysics, kind).Define(self.s, f"/A/{name}")
        if b0:
            j.CreateBody0Rel().SetTargets([b0])
        if b1:
            j.CreateBody1Rel().SetTargets([b1])
        j.CreateLocalPos0Attr(Gf.Vec3f(*p0))
        j.CreateLocalPos1Attr(Gf.Vec3f(*p1))
        if r0:
            j.CreateLocalRot0Attr(r0)
        if kind != "FixedJoint":
            j.CreateAxisAttr(axis)
        if lo is not None:
            j.CreateLowerLimitAttr(lo)
            j.CreateUpperLimitAttr(hi)
        if closer:
            j.CreateExcludeFromArticulationAttr(True)
        return j

    def convert(self, **kw):
        self.s.GetRootLayer().Save()
        out = self.path.with_suffix(".x3d")
        rep = usd2x3d.convert(self.path, out, **kw)
        return judge.Doc(out), rep


def at(doc, body):
    return doc.poses()[body][0]


def test_hinge_and_slide_follow_the_usd_definition(tmp_path):
    st = Stage(tmp_path / "a.usda")
    base, door, drawer = st.body("base", (0, 0, 0)), st.body("door", (1, 0, 0)), st.body("drawer", (0, 0, 1))
    st.joint("RevoluteJoint", "hinge", base, (0.5, 0, 0), door, (-0.5, 0, 0), "Z", -30, 90)
    st.joint("PrismaticJoint", "slide", base, (0, 0, 1), drawer, (0, 0, 0), "Y", 0, 0.4)
    doc, rep = st.convert()
    assert rep["joints"] == {"revolute": 1, "prismatic": 1} and not rep["lost"]
    h, s = doc.joints["/A/hinge"], doc.joints["/A/slide"]
    assert h["sensor"].tag == "CylinderSensor" and s["sensor"].tag == "PlaneSensor"
    assert np.allclose(doc.limits(h), (math.radians(-30), math.radians(90))) and np.allclose(doc.limits(s), (0, 0.4))
    doc.set(h, math.radians(90))
    doc.set(s, 0.25)
    assert np.allclose(at(doc, door), (0.5, 0.5, 0), atol=1e-7)          # a door turned a quarter about its edge
    assert np.allclose(at(doc, drawer), (0, 0.25, 1), atol=1e-7)


def test_joint_written_child_first(tmp_path):
    """body0 is the far end: the tree walks the joint backwards and the sign turns over."""
    st = Stage(tmp_path / "a.usda")
    base, arm = st.body("base", (0, 0, 0)), st.body("arm", (1, 0, 0))
    UsdPhysics.ArticulationRootAPI.Apply(st.s.GetPrimAtPath(base))
    st.joint("RevoluteJoint", "j", arm, (-1, 0, 0), base, (0, 0, 0), "Z", -10, 80)
    doc, _ = st.convert()
    j = doc.joints["/A/j"]
    assert j["sign"] == -1 and np.allclose(doc.limits(j), (math.radians(-80), math.radians(10)))
    doc.set(j, math.radians(-50))                                         # USD angle +50: base turns +50 in the arm's frame
    assert doc.value(j) == pytest.approx(math.radians(50))
    assert np.allclose(at(doc, arm), (math.cos(math.radians(50)), -math.sin(math.radians(50)), 0), atol=1e-7)


def test_authored_pose_away_from_zero_is_kept(tmp_path):
    st = Stage(tmp_path / "a.usda")
    base, d = st.body("base", (0, 0, 0)), st.body("d", (0, 0.3, 0))
    st.joint("PrismaticJoint", "slide", base, (0, 0, 0), d, (0, 0, 0), "Y", 0, 0.5)
    doc, _ = st.convert()
    assert np.allclose(at(doc, d), (0, 0.3, 0), atol=1e-7)
    assert np.allclose(judge.floats(doc.joints["/A/slide"]["sensor"].get("offset")), (0.3, 0, 0), atol=1e-7)


def four_bar(tmp_path, **kw):
    """A parallelogram: crank and rocker of length 1, coupler of length 2. Every crank angle gives the same rocker angle."""
    st = Stage(tmp_path / "a.usda")
    g, c = st.body("ground", (0, 0, 0)), st.body("crank", (0, 0, 0.5), mass=5)
    k, r = st.body("coupler", (1, 0, 1)), st.body("rocker", (2, 0, 0.5))
    st.joint("RevoluteJoint", "a", g, (0, 0, 0), c, (0, 0, -0.5), "Y", -60, 60)
    st.joint("RevoluteJoint", "b", c, (0, 0, 0.5), k, (-1, 0, 0), "Y", -170, 170)
    st.joint("RevoluteJoint", "c", k, (1, 0, 0), r, (0, 0, 0.5), "Y", -170, 170)
    st.joint("RevoluteJoint", "d", r, (0, 0, -0.5), g, (2, 0, 0), "Y", closer=True)
    return st.convert(**kw)


def test_closed_loop_follows_its_driver(tmp_path):
    doc, rep = four_bar(tmp_path)
    loop, = rep["closed_loops"]
    assert loop["result"] == "closed" and loop["driver"] == "a" and loop["degrees_of_freedom"] == 1
    assert [p for p, j in doc.joints.items() if j["sensor"] is not None] == ["/A/a"]
    for deg in (-55, -17.3, 41.9):                                        # between the baked keys too
        doc.set(doc.joints["/A/a"], math.radians(deg))
        p, q = doc.poses()["/A/rocker"]
        foot = p + judge.qrot(q, (0, 0, -0.5))
        assert np.allclose(foot, (2, 0, 0), atol=1e-4)
        assert np.allclose(at(doc, "/A/coupler"), (1 + math.sin(math.radians(deg)), 0, math.cos(math.radians(deg))), atol=1e-4)


def test_driver_can_be_chosen(tmp_path):
    _, rep = four_bar(tmp_path, drivers=["b"])
    assert rep["closed_loops"][0]["driver"] == "b"


def test_two_freedom_loop_is_left_open_and_said(tmp_path):
    """A five-bar needs two drivers: one sensor cannot move it, and the report says so."""
    st = Stage(tmp_path / "a.usda")
    b = [st.body(n, p) for n, p in (("g", (0, 0, 0)), ("p", (0, 0, 1)), ("q", (1, 0, 2)), ("r", (2, 0, 1.5)), ("s", (2, 0, 0.5)))]
    pins = [(0, 0, 0), (0, 0, 1.5), (2, 0, 2), (2, 0, 1), (2, 0, 0)]
    o = [np.array(x, float) for x in ((0, 0, 0), (0, 0, 1), (1, 0, 2), (2, 0, 1.5), (2, 0, 0.5))]
    for i in range(5):
        k = (i + 1) % 5
        st.joint("RevoluteJoint", f"j{i}", b[i], pins[i] - o[i], b[k], pins[i] - o[k], "Y", closer=i == 4)
    _, rep = st.convert()
    assert rep["closed_loops"][0]["degrees_of_freedom"] == 2 and "left open" in rep["closed_loops"][0]["result"]


def test_mimic_joint_is_driven_by_its_leader(tmp_path):
    st = Stage(tmp_path / "a.usda")
    b, l, r = st.body("b", (0, 0, 0)), st.body("l", (0, 1, 0)), st.body("r", (0, -1, 0))
    st.joint("PrismaticJoint", "lead", b, (0, 1, 0), l, (0, 0, 0), "Y", 0, 0.04)
    f = st.joint("PrismaticJoint", "follow", b, (0, -1, 0), r, (0, 0, 0), "Y", -0.04, 0).GetPrim()
    f.AddAppliedSchema("NewtonMimicAPI")
    f.CreateRelationship("newton:mimicJoint").SetTargets(["/A/lead"])
    f.CreateAttribute("newton:mimicCoef1", Sdf.ValueTypeNames.Float).Set(-1.0)
    doc, _ = st.convert()
    assert doc.joints["/A/follow"]["sensor"] is None
    doc.set(doc.joints["/A/lead"], 0.03)
    assert np.allclose(at(doc, r), (0, -1.03, 0), atol=1e-7)


def test_scaled_parent_moves_the_anchor(tmp_path):
    """localPos is written in the body's own scaled space."""
    st = Stage(tmp_path / "a.usda")
    base, d = st.body("base", (0, 0, 0)), st.body("d", (2, 0, 0))
    UsdGeom.Xformable(st.s.GetPrimAtPath(base)).AddScaleOp().Set(Gf.Vec3f(2, 2, 2))
    st.joint("RevoluteJoint", "h", base, (0.5, 0, 0), d, (-1, 0, 0), "Z", -90, 90)
    doc, rep = st.convert()
    assert max(rep["worst_joint_frame_gap"]) < 1e-6
    doc.set(doc.joints["/A/h"], math.pi / 2)
    assert np.allclose(at(doc, d), (1, 1, 0), atol=1e-6)


def test_losses_are_named(tmp_path):
    st = Stage(tmp_path / "a.usda")
    a, b = st.body("a", (0, 0, 0)), st.body("b", (1, 0, 0))
    j = UsdPhysics.Joint.Define(st.s, "/A/d6")
    j.CreateBody0Rel().SetTargets([a])
    j.CreateBody1Rel().SetTargets([b])
    _, rep = st.convert()
    assert [x["prim"] for x in rep["lost"]] == ["/A/d6"]


def test_usd_to_x3d_to_usd_keeps_every_hinge(tmp_path):
    from x3dnv import x3d2usdphysics
    st = Stage(tmp_path / "a.usda")
    base, door, dr = st.body("base", (0, 0, 0)), st.body("door", (1, 0, 0.2)), st.body("dr", (0, 0.1, 1))
    for b in (base, door, dr):
        UsdPhysics.CollisionAPI.Apply(st.s.GetPrimAtPath(f"{b}/box"))
    st.joint("RevoluteJoint", "hinge", base, (0.5, 0, 0.2), door, (-0.5, 0, 0), "Z", -30, 90)
    st.joint("PrismaticJoint", "slide", base, (0, 0, 1), dr, (0, 0, 0), "Y", 0, 0.4)
    st.convert(physics=True)
    x3d2usdphysics.convert(st.path.with_suffix(".x3d"), tmp_path / "back.usda")
    one, two = usd2x3d.Model(st.path), usd2x3d.Model(tmp_path / "back.usda")
    back = {j.name.removeprefix("J_"): j for j in two.joints}
    for j in one.joints:
        k = back[j.name]
        f, g = one.pose(j.b0) @ j.f0, two.pose(k.b0) @ k.f0
        assert abs(np.dot(f[:3, :3] @ j.axis, g[:3, :3] @ k.axis)) == pytest.approx(1, abs=1e-6)
        assert k.hi - k.lo == pytest.approx(j.hi - j.lo, abs=1e-5)
        if j.kind == "revolute":                                          # an X3D SliderJoint has no anchor to compare
            assert np.allclose(f[:3, 3], g[:3, 3], atol=1e-6)


@pytest.mark.parametrize("sabotage,verdict", [(False, "pass"), (True, "fail")])
def test_newton_agrees(tmp_path, sabotage, verdict):
    pytest.importorskip("newton")
    pytest.importorskip("scipy")
    st = Stage(tmp_path / "a.usda")
    b = [st.body(f"l{i}", (i, 0, 0)) for i in range(4)]
    for i, ax in enumerate("XYZ"):
        st.joint("RevoluteJoint", f"j{i}", b[i], (0.5, 0, 0), b[i + 1], (-0.5, 0, 0), ax, -80, 70,
                 r0=Gf.Quatf(math.cos(0.3), math.sin(0.3), 0, 0))
    UsdPhysics.ArticulationRootAPI.Apply(st.s.GetPrimAtPath(b[0]))
    st.s.GetRootLayer().Save()
    assert judge.judge(st.path, 6, sabotage=sabotage)["verdict"] == verdict
