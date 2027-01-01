"""OpenUSD (UsdGeom + UsdPhysics joints) -> interactive X3D 4.0. The way back from x3d2usdphysics.

    python -m x3dnv.usd2x3d ASSET.usd OUT.x3d [--physics] [--demo] [--driver JOINT ...] [--report REPORT.json]

Why: NVIDIA's generators and robot converters (USDCraft, urdf-usd-converter, mujoco-usd-converter, Isaac Sim's importers)
all end in USD with UsdPhysics joints. Opening those joints needs Isaac Sim, Omniverse or Newton. X3D has standard nodes for
the same thing in any web page: a CylinderSensor is a hinge with limits and a PlaneSensor is a slide with limits. This writer
turns every joint into the matching drag sensor, so a door opens, a knob turns and a robot arm bends under the pointer.

Mapping (default, "interactive" document):
    stage upAxis, metersPerUnit     one root Transform (Z up: -90 deg about X; scale when metersPerUnit is not 1)
    PhysicsRigidBodyAPI prim        a Transform DEF="B_<name>" whose origin is the body frame, nested along the joint tree
    PhysicsRevoluteJoint            CylinderSensor (minAngle/maxAngle in radians; none when unlimited) -> Transform.rotation
    PhysicsPrismaticJoint           PlaneSensor held to one line (minPosition/maxPosition) -> Transform.translation
    PhysicsSphericalJoint           SphereSensor -> Transform.rotation. X3D has no cone limit: reported as lost
    PhysicsFixedJoint               a static Transform
    NewtonMimicAPI, PhysxMimicJointAPI   the follower is driven from the leader's sensor through a Script and interpolator
    a closed loop (a joint left out of the tree, as in a gas strut or a four-bar)   solved here over the driver's range and
                                    baked into interpolators that the driver's sensor plays. Only when the loop has one
                                    degree of freedom; otherwise the loop is left open and reported
    PhysicsJoint with limits (D6), PhysicsDistanceJoint, drives, friction   reported as lost
    Mesh, Cube, Sphere, Cylinder, Capsule, Cone   Shape; equal geometry and materials are shared with DEF/USE
    UsdPreviewSurface               PhysicalMaterial (base colour, metallic, roughness, emissive, opacity) and its base texture
    SemanticsLabelsAPI              MetadataSet "semantics:labels", the X3D SimReady profile's own form
--demo     a TimeSensor moves each driver through its range until the visitor touches a joint
--physics  writes a RigidBodyCollection document instead (RigidBody, SingleAxisHingeJoint, SliderJoint, BallJoint), the form
           x3d2usdphysics reads, so an asset can go USD -> X3D -> USD
Nothing is repaired in silence: every loss is in the report.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from lxml import etree
from pxr import Ar, Usd, UsdGeom, UsdPhysics, UsdShade

I4 = np.eye(4)
AXIS = {"X": np.array([1.0, 0, 0]), "Y": np.array([0, 1.0, 0]), "Z": np.array([0, 0, 1.0])}
KEYS = 33                     # samples per baked follower
CLOSE = 1e-4                  # a loop counts as closed below this (stage units; radians for axes)


# ---------------------------------------------------------------- small maths (column vectors)
def T(v):
    m = np.eye(4)
    m[:3, 3] = v
    return m


def R(m3):
    m = np.eye(4)
    m[:3, :3] = m3
    return m


def rot(axis, a):
    x, y, z = np.asarray(axis, float) / np.linalg.norm(axis)
    c, s = math.cos(a), math.sin(a)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + s * k + (1 - c) * (k @ k)


def quat(q):
    w, (x, y, z) = q.GetReal(), q.GetImaginary()
    n = math.sqrt(w * w + x * x + y * y + z * z) or 1.0
    w, x, y, z = w / n, x / n, y / n, z / n
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def axis_angle(m):
    """Rotation matrix -> (axis, angle in 0..pi)."""
    w = np.array([m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1]])
    s = np.linalg.norm(w) / 2
    a = math.atan2(s, (np.trace(m) - 1) / 2)
    if a < 1e-9:
        return np.array([0.0, 1.0, 0.0]), 0.0
    if math.pi - a < 1e-5:
        b = (m + np.eye(3)) / 2
        i = int(np.argmax(np.diag(b)))
        v = b[i] / math.sqrt(b[i, i])
        if s > 1e-12 and np.dot(v, w) < 0:
            v = -v
        return v / np.linalg.norm(v), a
    return w / (2 * s), a


def rigid(m):
    """Split a matrix into its rigid part and the 3x3 that is left: m = rigid @ R(rest)."""
    u, s, vt = np.linalg.svd(m[:3, :3])
    r = u @ vt
    if np.linalg.det(r) < 0:
        r = u @ np.diag([1, 1, -1]) @ vt
    out = np.eye(4)
    out[:3, :3], out[:3, 3] = r, m[:3, 3]
    return out, r.T @ m[:3, :3]


def inv(m):
    """Inverse of a rigid transform."""
    out = np.eye(4)
    out[:3, :3] = m[:3, :3].T
    out[:3, 3] = -m[:3, :3].T @ m[:3, 3]
    return out


def turn_to(a, b):
    """The smallest rotation that takes unit vector a to unit vector b."""
    c = np.cross(a, b)
    d = float(np.dot(a, b))
    if np.linalg.norm(c) < 1e-9:
        if d > 0:
            return np.eye(3)
        p = np.eye(3)[int(np.argmin(np.abs(a)))]
        return rot(np.cross(a, p), math.pi)
    return rot(c, math.atan2(np.linalg.norm(c), d))


def world(cache, prim):
    return np.array(cache.GetLocalToWorldTransform(prim)).T


# ---------------------------------------------------------------- X3D text
def num(v, nd=7):
    s = f"{float(v):.{nd}g}"
    return "0" if s in ("-0", "nan") or abs(float(v)) < 1e-12 else s


def vec(v, nd=7):
    return " ".join(num(x, nd) for x in np.asarray(v).ravel())


def aa(m3):
    ax, a = axis_angle(m3)
    return f"{vec(ax, 9)} {num(a, 9)}"


def place(e, m):
    """Write a rigid matrix on a Transform."""
    if np.linalg.norm(m[:3, 3]) > 1e-12:
        e.set("translation", vec(m[:3, 3], 9))
    if axis_angle(m[:3, :3])[1] > 1e-9:
        e.set("rotation", aa(m[:3, :3]))
    return e


def el(parent, tag, **kw):
    e = etree.SubElement(parent, tag)
    for k, v in kw.items():
        if v is not None:
            e.set(k, str(v))
    return e


def meta(parent, kind, name, value, field=None):
    return el(parent, f"Metadata{kind}", containerField=field, name=name, value=value)


# ---------------------------------------------------------------- reading the stage
class Joint:
    """One UsdPhysics joint. child pose = parent pose @ frame0 @ motion(q) @ inv(frame1); q in radians or stage units."""

    def __init__(self, prim, kind):
        self.prim, self.kind, self.name = prim, kind, prim.GetName()
        self.b0 = self.b1 = None          # body paths, None = world
        self.f0 = self.f1 = I4
        self.axis = AXIS["X"]
        self.lo = self.hi = None
        self.rest = 0.0
        self.mimic = None                 # (leader name, offset, factor): q = offset + factor * leader
        self.flip = False                 # True when the tree walks it from body1 to body0
        self.track = None                 # baked follower: [(driver q, own q)]

    def motion(self, q):
        if self.kind == "revolute":
            return R(rot(self.axis, q))
        if self.kind == "prismatic":
            return T(self.axis * q)
        if self.kind == "spherical":
            return R(q) if isinstance(q, np.ndarray) else I4
        return I4


class Model:
    """Bodies, joints and drawable geometry of a stage, in stage units and the stage's own frame."""

    def __init__(self, path, physics_variant=None):
        self.path = Path(path)
        self.stage = Usd.Stage.Open(str(path))
        if not self.stage:
            raise ValueError(f"cannot open {path}")
        root = self.stage.GetDefaultPrim()
        if physics_variant and root and root.GetVariantSets().HasVariantSet("Physics"):
            root.GetVariantSets().GetVariantSet("Physics").SetVariantSelection(physics_variant)
        self.cache = UsdGeom.XformCache()
        self.mpu = UsdGeom.GetStageMetersPerUnit(self.stage)
        self.up = str(UsdGeom.GetStageUpAxis(self.stage))
        self.lost: list[dict] = []
        self.bodies, self.scale = {}, {}
        for p in self.stage.Traverse():
            if p.HasAPI(UsdPhysics.RigidBodyAPI) and UsdPhysics.RigidBodyAPI(p).GetRigidBodyEnabledAttr().Get() is not False:
                w, rest = rigid(world(self.cache, p))
                self.bodies[str(p.GetPath())], self.scale[str(p.GetPath())] = w, rest
        self.joints = [j for j in map(self._joint, self.stage.Traverse()) if j]
        self._mimics()

    def note(self, what, path, why):
        self.lost.append({"what": what, "prim": str(path), "why": why})

    def body_of(self, path):
        """The body a path belongs to: itself or its nearest ancestor with a rigid body."""
        p = self.stage.GetPrimAtPath(path)
        while p and not p.IsPseudoRoot():
            if str(p.GetPath()) in self.bodies:
                return str(p.GetPath())
            p = p.GetParent()
        return None

    def _joint(self, prim):
        if not prim.IsA(UsdPhysics.Joint):
            return None
        uj = UsdPhysics.Joint(prim)
        if uj.GetJointEnabledAttr().Get() is False:
            self.note("joint", prim.GetPath(), "jointEnabled is false")
            return None
        kind = {"PhysicsRevoluteJoint": "revolute", "PhysicsPrismaticJoint": "prismatic", "PhysicsFixedJoint": "fixed",
                "PhysicsSphericalJoint": "spherical"}.get(prim.GetTypeName())
        if kind is None:
            self.note("joint", prim.GetPath(), f"{prim.GetTypeName()} has no X3D drag sensor; its bodies keep their rest pose")
            return None
        j = Joint(prim, kind)
        for side, rel, pos, rotation in ((0, uj.GetBody0Rel(), uj.GetLocalPos0Attr(), uj.GetLocalRot0Attr()),
                                         (1, uj.GetBody1Rel(), uj.GetLocalPos1Attr(), uj.GetLocalRot1Attr())):
            tg = rel.GetTargets()
            frame = T(np.array(pos.Get())) @ R(quat(rotation.Get()))
            owner = None
            if tg:
                target = self.stage.GetPrimAtPath(tg[0])
                if not target:
                    self.note("joint", prim.GetPath(), f"body{side} target {tg[0]} does not exist")
                    return None
                owner = self.body_of(tg[0])
                # localPos is in the target prim's own space, scale included; re-express it in the rigid body (or world) frame
                tw = world(self.cache, target)
                trig, _ = rigid(tw)
                here = trig.copy()
                here[:3, 3] = (tw @ np.append(frame[:3, 3], 1))[:3]
                here = here @ R(frame[:3, :3])
                frame = inv(self.bodies[owner]) @ here if owner else here
            setattr(j, f"b{side}", owner)
            setattr(j, f"f{side}", frame)
        if j.b0 == j.b1:
            self.note("joint", prim.GetPath(), "both ends are on the same body or on the world")
            return None
        if kind in ("revolute", "prismatic"):
            api = (UsdPhysics.RevoluteJoint if kind == "revolute" else UsdPhysics.PrismaticJoint)(prim)
            j.axis = AXIS[api.GetAxisAttr().Get()]
            lo, hi = api.GetLowerLimitAttr().Get(), api.GetUpperLimitAttr().Get()
            unit = math.pi / 180 if kind == "revolute" else 1.0
            j.lo = lo * unit if lo is not None and math.isfinite(lo) else None
            j.hi = hi * unit if hi is not None and math.isfinite(hi) else None
            if j.lo is not None and j.hi is not None and j.lo > j.hi:
                self.note("joint limit", prim.GetPath(), "lower limit is above the upper limit: USD calls it locked")
                j.kind = "fixed"
        elif kind == "spherical" and any((a.Get() or -1) >= 0 for a in (UsdPhysics.SphericalJoint(prim).GetConeAngle0LimitAttr(),
                                                                         UsdPhysics.SphericalJoint(prim).GetConeAngle1LimitAttr())):
            self.note("joint limit", prim.GetPath(), "SphereSensor has no cone limit")
        # the coordinate the authored body poses already stand at
        rel = inv(self.pose(j.b0) @ j.f0) @ self.pose(j.b1) @ j.f1
        if j.kind == "revolute":
            ax, a = axis_angle(rel[:3, :3])
            j.rest = a * float(np.dot(ax, j.axis))
        elif j.kind == "prismatic":
            j.rest = float(np.dot(rel[:3, 3], j.axis))
        elif j.kind == "spherical":
            j.rest = rel[:3, :3]
        gap = inv(j.motion(j.rest)) @ rel
        j.gap = (float(np.linalg.norm(gap[:3, 3])), axis_angle(gap[:3, :3])[1])
        excluded = uj.GetExcludeFromArticulationAttr().Get()
        j.loop_hint = bool(excluded)
        return j

    def pose(self, body):
        return self.bodies[body] if body else I4

    def _mimics(self):
        by = {str(j.prim.GetPath()): j for j in self.joints}
        for j in self.joints:
            p, unit = j.prim, math.pi / 180 if j.kind == "revolute" else 1.0
            # by property, not by GetAppliedSchemas(): plain usd-core does not know these schemas and leaves them out
            lead = off = fac = None
            if p.GetRelationship("newton:mimicJoint"):
                if p.GetAttribute("newton:mimicEnabled") and p.GetAttribute("newton:mimicEnabled").Get() is False:
                    continue
                lead = p.GetRelationship("newton:mimicJoint").GetTargets()
                off = p.GetAttribute("newton:mimicCoef0").Get() if p.GetAttribute("newton:mimicCoef0") else 0.0
                fac = p.GetAttribute("newton:mimicCoef1").Get() if p.GetAttribute("newton:mimicCoef1") else 1.0
                off, fac = off or 0.0, 1.0 if fac is None else fac
            else:
                for rel in p.GetRelationships():
                    if re.fullmatch(r"physxMimicJoint:\w+:referenceJoint", rel.GetName()):       # q + gearing * leader + offset = 0
                        ns = rel.GetName().rsplit(":", 1)[0]
                        lead = p.GetRelationship(f"{ns}:referenceJoint").GetTargets()
                        g, o = p.GetAttribute(f"{ns}:gearing"), p.GetAttribute(f"{ns}:offset")
                        fac, off = -((g.Get() if g else None) or 0.0), -((o.Get() if o else None) or 0.0)
            if lead:
                leader = by.get(str(lead[0]))
                if leader is None or leader.kind != j.kind or j.kind not in ("revolute", "prismatic"):
                    self.note("mimic", p.GetPath(), "its leader is missing or of another joint type")
                else:
                    j.mimic = (leader, off * unit, fac)


# ---------------------------------------------------------------- the joint tree and its closed loops
class Tree:
    def __init__(self, model, drivers=()):
        self.m = model
        self.parent: dict[str, Joint] = {}        # body -> the joint that carries it
        self.roots: list[str] = []
        self.kids: dict[str | None, list[Joint]] = {}
        self.loops: list[Joint] = []
        self.report = []
        self._span()
        self._followers(set(drivers))

    def _span(self):
        joints = self.m.joints
        used = set()
        seen = {None}

        def grow(front):
            while front:
                b = front.pop(0)
                for j in joints:
                    if j.loop_hint:                       # excludeFromArticulation: the asset itself says it closes a loop
                        continue
                    if id(j) in used or b not in (j.b0, j.b1):
                        continue
                    other = j.b1 if j.b0 == b else j.b0
                    if other in seen:
                        continue
                    used.add(id(j))
                    seen.add(other)
                    j.flip = j.b0 != b
                    self.parent[other] = j
                    self.kids.setdefault(b, []).append(j)
                    front.append(other)
        grow([None])
        arts = [b for b in self.m.bodies if self.m.stage.GetPrimAtPath(b).HasAPI(UsdPhysics.ArticulationRootAPI)]
        children = {j.b1 for j in joints if not j.loop_hint}
        for b in arts + [b for b in self.m.bodies if b not in children] + list(self.m.bodies):
            if b not in seen:
                seen.add(b)
                self.roots.append(b)
                grow([b])
        self.loops = [j for j in joints if id(j) not in used]

    def path(self, b):
        out = []
        while b in self.parent:
            j = self.parent[b]
            out.append(j)
            b = j.b1 if j.flip else j.b0
        return out

    def fk(self, q):
        """World pose of every body for joint coordinates q {id(joint): value}; joints not named stay at rest."""
        out = {None: I4, **{b: self.m.bodies[b] for b in self.roots}}
        front = [None, *self.roots]
        while front:
            b = front.pop(0)
            for j in self.kids.get(b, []):
                a, c = (j.f1, j.f0) if j.flip else (j.f0, j.f1)
                mot = j.motion(q.get(id(j), j.rest))
                child = j.b0 if j.flip else j.b1
                out[child] = out[b] @ a @ (inv(mot) if j.flip else mot) @ inv(c)
                front.append(child)
        return out

    def gap(self, loops, q):
        """How far each closing joint is from closed: positions in stage units, directions in radians."""
        w, out = self.fk(q), []
        for j in loops:
            rel = inv(w[j.b0] @ j.f0) @ w[j.b1] @ j.f1
            d = rel[:3, 3]
            if j.kind == "prismatic":
                d = d - j.axis * np.dot(d, j.axis)
            out.append(d)
            if j.kind == "revolute":
                out.append(np.cross(rel[:3, :3] @ j.axis, j.axis))
            elif j.kind in ("prismatic", "fixed"):
                ax, a = axis_angle(rel[:3, :3])
                out.append(ax * a)
        return np.concatenate(out)

    def _followers(self, drivers):
        free = lambda j: j.kind in ("revolute", "prismatic")
        # loops that share a joint are one mechanism
        groups = []
        for l in self.loops:
            pa, pb = self.path(l.b0), self.path(l.b1)
            ids = {id(j) for j in pb}
            common = {id(j) for j in pa} & ids
            mem = [j for j in pa + pb if id(j) not in common]
            hit = [g for g in groups if {id(j) for j in g[1]} & {id(j) for j in mem}]
            loops, joints = [l], mem
            for g in hit:
                groups.remove(g)
                loops, joints = g[0] + loops, g[1] + [j for j in joints if id(j) not in {id(k) for k in g[1]}]
            groups.append((loops, joints))
        for loops, joints in groups:
            self._bake(loops, [j for j in joints if free(j)], [j for j in joints if j.kind == "spherical"], drivers)
        for j in self.m.joints:
            if j.mimic and not j.track:
                lead, off, fac = j.mimic
                if lead.track or lead.mimic:
                    self.m.note("mimic", j.prim.GetPath(), "its leader is itself driven; left free")
                    j.mimic = None
                    continue
                lo, hi = self.range(lead)
                j.track = (lead, [(x, off + fac * x) for x in (lo, hi)])

    @staticmethod
    def range(j):
        """Limits, or a stand-in range where there is none."""
        wide = math.pi if j.kind == "revolute" else 0.5
        return (-wide if j.lo is None else j.lo), (wide if j.hi is None else j.hi)

    def _bake(self, loops, joints, balls, drivers):
        names = [l.name for l in loops]
        rec = {"loop_joints": names, "moving_joints": [j.name for j in joints]}
        self.report.append(rec)
        q0 = {id(j): j.rest for j in joints}
        g0 = self.gap(loops, q0)
        rec["gap_at_rest"] = float(np.abs(g0).max())
        if balls or not joints:
            rec["result"] = "left open: " + ("a ball joint sits in the loop" if balls else "no joint in it can move")
            return
        h = 1e-6

        def jac(q, js):
            base = self.gap(loops, q)
            cols = []
            for j in js:
                p = dict(q)
                p[id(j)] += h
                cols.append((self.gap(loops, p) - base) / h)
            return np.stack(cols, 1)

        sv = np.linalg.svd(jac(q0, joints), compute_uv=False)
        rank = int((sv > 1e-5 * max(sv[0], 1e-9)).sum())
        rec["degrees_of_freedom"] = len(joints) - rank
        if rec["degrees_of_freedom"] != 1:
            rec["result"] = f"left open: it has {len(joints) - rank} degrees of freedom and one sensor drives one"
            return

        def solve(q, js):
            for _ in range(40):
                g = self.gap(loops, q)
                if np.abs(g).max() < 1e-10:
                    break
                step = np.linalg.lstsq(jac(q, js), -g, rcond=1e-9)[0]
                step *= min(1.0, 0.3 / max(np.abs(step).max(), 1e-12))
                q = {**q, **{id(j): q[id(j)] + s for j, s in zip(js, step)}}
            return q, float(np.abs(self.gap(loops, q)).max())

        def sweep(d):
            """Walk the driver from rest to both limits, each step starting from the last solution."""
            others = [j for j in joints if j is not d]
            lo, hi = self.range(d)
            first, r = solve(dict(q0), others)
            if r > CLOSE:
                return []
            out = [(d.rest, first)]
            for end in (hi, lo):
                q = first
                for x in np.linspace(d.rest, end, KEYS * 2)[1:]:
                    q, r = solve({**q, id(d): float(x)}, others)
                    bad = r > CLOSE or any((j.lo is not None and q[id(j)] < j.lo - 1e-3) or
                                           (j.hi is not None and q[id(j)] > j.hi + 1e-3) for j in others)
                    if bad:
                        break
                    out.append((float(x), q))
            return sorted(out, key=lambda t: t[0])

        def weight(j):
            p = self.m.stage.GetPrimAtPath((j.b0 if j.flip else j.b1) or "/")
            return UsdPhysics.MassAPI(p).GetMassAttr().Get() or 0.0 if p and p.HasAPI(UsdPhysics.MassAPI) else 0.0
        order = sorted(joints, key=lambda j: (j.name not in drivers, j.lo is None or j.hi is None, -weight(j)))
        for d in order:
            runs = sweep(d)
            lo, hi = self.range(d)
            reach = (runs[-1][0] - runs[0][0]) / max(hi - lo, 1e-9) if len(runs) > 1 else 0.0
            if reach > 0.05:
                break
        else:
            rec["result"] = "left open: no driver moves it"
            return
        d.lo, d.hi = runs[0][0], runs[-1][0]
        rec.update(result="closed", driver=d.name, driver_range=[d.lo, d.hi], share_of_authored_range=round(reach, 4),
                   worst_gap=max(float(np.abs(self.gap(loops, q)).max()) for _, q in runs))
        xs = np.array([x for x, _ in runs])
        for j in joints:
            if j is not d:
                ys = np.array([q[id(j)] for _, q in runs])
                keys = np.linspace(d.lo, d.hi, KEYS)
                j.track = (d, list(zip(keys.tolist(), np.interp(keys, xs, ys).tolist())))


# ---------------------------------------------------------------- geometry and materials
class Looks:
    """Shapes and appearances, shared by content with DEF/USE."""

    def __init__(self, model, out, names):
        self.m, self.out, self.names = model, Path(out), names
        self.geo, self.app, self.tex = {}, {}, {}
        self.count = Counter()

    def shape(self, parent, prim, local):
        """Add a Shape for a gprim placed at `local` (4x4, owner frame). Returns the number of triangles."""
        t = prim.GetTypeName()
        if t == "Mesh":
            return self._mesh(parent, prim, local)
        prims = {"Cube": UsdGeom.Cube, "Sphere": UsdGeom.Sphere, "Cylinder": UsdGeom.Cylinder, "Cone": UsdGeom.Cone,
                 "Capsule": UsdGeom.Capsule}
        if t not in prims:
            self.m.note("geometry", prim.GetPath(), f"{t} is not written")
            return 0
        g = prims[t](prim)
        r, rest = rigid(local)
        s = np.abs(np.diag(rest))
        if np.abs(rest - np.diag(np.diag(rest))).max() > 1e-6 * max(s.max(), 1e-12):
            self.m.note("geometry", prim.GetPath(), "sheared primitive: its shear is dropped")
        tr = el(parent, "Transform")
        if t == "Cube":
            place(tr, r)
            self._put(tr, prim, "Box", {"size": vec(s * g.GetSizeAttr().Get())})
            return 12
        ax = AXIS[g.GetAxisAttr().Get()] if t != "Sphere" else AXIS["Y"]
        i = int(np.argmax(ax))
        across = np.delete(s, i)
        rad = float(g.GetRadiusAttr().Get())
        place(tr, r @ R(turn_to(AXIS["Y"], ax)))
        if t == "Sphere":
            if np.ptp(s) > 1e-6 * s.max():
                tr.set("scale", vec(s))
                self._put(tr, prim, "Sphere", {"radius": num(rad)})
            else:
                self._put(tr, prim, "Sphere", {"radius": num(rad * s[0])})
            return 0
        h = float(g.GetHeightAttr().Get()) * s[i]
        if np.ptp(across) > 1e-6 * across.max():
            self.m.note("geometry", prim.GetPath(), f"elliptic {t}: written round, with the mean radius")
        rad *= float(across.mean())
        if t == "Cone":
            self._put(tr, prim, "Cone", {"bottomRadius": num(rad), "height": num(h)})
        else:
            self._put(tr, prim, "Cylinder", {"radius": num(rad), "height": num(h)})
            if t == "Capsule":                                    # X3D has no capsule: a cylinder and two balls
                for y in (h / 2, -h / 2):
                    self._put(el(tr, "Transform", translation=f"0 {num(y)} 0"), prim, "Sphere", {"radius": num(rad)})
        return 0

    def _put(self, parent, prim, tag, attrs, body=None, binding=None):
        """A Shape with an appearance and a geometry that is DEF'd once and USEd after."""
        sh = el(parent, "Shape")
        self._appearance(sh, prim, binding)
        key = hashlib.sha256(repr((tag, sorted(attrs.items()), body)).encode()).hexdigest()
        if key in self.geo:
            el(sh, tag, USE=self.geo[key])
            self.count["geometry shared"] += 1
            return sh
        name = self.geo[key] = self.names(f"G_{prim.GetParent().GetName() if prim.GetName() in ('Geom', 'mesh', 'visuals') else prim.GetName()}")
        g = el(sh, tag, DEF=name, **attrs)
        for child, at in body or ():
            el(g, child, **dict(at))
        self.count["geometry"] += 1
        return sh

    def _mesh(self, parent, prim, local):
        mesh = UsdGeom.Mesh(prim)
        pts, cnt, idx = mesh.GetPointsAttr().Get(), mesh.GetFaceVertexCountsAttr().Get(), mesh.GetFaceVertexIndicesAttr().Get()
        if not pts or not cnt or not idx:
            self.m.note("geometry", prim.GetPath(), "empty mesh")
            return 0
        r, rest = rigid(local)
        pts = np.asarray(pts, float) @ rest.T
        cnt, idx = np.asarray(cnt), np.asarray(idx)
        starts = np.concatenate([[0], np.cumsum(cnt)])
        ccw = mesh.GetOrientationAttr().Get() != "leftHanded"
        if np.linalg.det(rest) < 0:
            ccw = not ccw
        scheme = mesh.GetSubdivisionSchemeAttr().Get()
        pv = UsdGeom.PrimvarsAPI(prim).GetPrimvar("normals")
        nrm, interp = (pv.ComputeFlattened(), pv.GetInterpolation()) if pv and pv.HasAuthoredValue() else \
                      (mesh.GetNormalsAttr().Get(), mesh.GetNormalsInterpolation())
        normals = None
        if nrm is not None and len(nrm) and scheme == "none":
            n = np.asarray(nrm, float) @ np.linalg.inv(rest)
            ln = np.linalg.norm(n, axis=1)
            want = {"faceVarying": len(idx), "vertex": len(pts), "varying": len(pts), "uniform": len(cnt)}.get(interp)
            if want == len(n) and (ln > 1e-9).all():
                n = np.round(n / ln[:, None], 4) + 0.0
                uniq, back = np.unique(n, axis=0, return_inverse=True)
                normals = (interp, uniq, back.ravel())
        elif scheme not in (None, "none"):
            self.count[f"{scheme} drawn as its control mesh"] += 1
        uv = None
        for p in UsdGeom.PrimvarsAPI(prim).GetPrimvars():
            if p.GetTypeName().role == "TextureCoordinate" or p.GetPrimvarName() in ("st", "UVMap", "st0"):
                val = p.ComputeFlattened()
                if val is not None and len(val) in (len(idx), len(pts)):
                    uq, back = np.unique(np.round(np.asarray(val, float)[:, :2], 6), axis=0, return_inverse=True)
                    uv = ("vertex" if len(val) == len(pts) and p.GetInterpolation() != "faceVarying" else "faceVarying", uq, back.ravel())
                    break
        subsets = UsdGeom.Subset.GetGeomSubsets(UsdGeom.Imageable(prim), UsdGeom.Tokens.face, "materialBind")
        parts, left = [], np.ones(len(cnt), bool)
        for s in subsets:
            f = np.asarray(s.GetIndicesAttr().Get() or [], int)
            if len(f):
                parts.append((s.GetPrim(), f))
                left[f] = False
        if left.any():
            parts.insert(0, (None, np.nonzero(left)[0]))
        tr = place(el(parent, "Transform"), r)
        for binding, faces in parts:
            def strip(per_corner):
                return " ".join(" ".join(map(str, per_corner[starts[f]:starts[f + 1]])) + " -1" for f in faces)
            used, remap = np.unique(np.concatenate([idx[starts[f]:starts[f + 1]] for f in faces]), return_inverse=True)
            lut = np.zeros(len(pts), int)
            lut[used] = np.arange(len(used))
            at = {"coordIndex": strip(lut[idx]), "solid": "false" if mesh.GetDoubleSidedAttr().Get() else "true"}
            if not ccw:
                at["ccw"] = "false"
            body = [("Coordinate", (("point", vec(pts[used], 6)),))]
            if normals:
                interp, uniq, back = normals
                if interp == "uniform":
                    at["normalPerVertex"] = "false"
                    at["normalIndex"] = " ".join(str(back[f]) for f in faces)
                else:
                    at["normalIndex"] = strip(back if interp == "faceVarying" else back[idx])
                body.append(("Normal", (("vector", vec(uniq, 4)),)))
            else:
                at["creaseAngle"] = "0.6" if scheme == "none" else "3.1416"
            has_tex = self._texture(binding or prim)
            if uv and has_tex:
                at["texCoordIndex"] = strip(uv[2] if uv[0] == "faceVarying" else uv[2][idx])
                body.append(("TextureCoordinate", (("point", vec(uv[1], 6)),)))
            if (cnt[faces] > 3).any():
                at["convex"] = "false"
            self._put(tr, prim, "IndexedFaceSet", at, tuple(body), binding)
        return int((cnt - 2).sum())

    # -- materials
    def _bound(self, prim):
        return UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()[0]

    def _surface(self, mat):
        src = mat.ComputeSurfaceSource()
        sh = src[0] if src else None
        if not sh or sh.GetIdAttr().Get() != "UsdPreviewSurface":
            return None
        return sh

    def _read(self, sh, name):
        """(value, connected texture shader)."""
        i = sh.GetInput(name)
        if not i:
            return None, None
        for a in UsdShade.Utils.GetValueProducingAttributes(i):
            owner = UsdShade.Shader(a.GetPrim())
            if UsdShade.Utils.GetType(a.GetName()) == UsdShade.AttributeType.Output and owner:
                return None, owner if owner.GetIdAttr().Get() == "UsdUVTexture" else None
            return a.Get(), None
        return None, None

    def _texture(self, prim):
        mat = self._bound(prim)
        sh = self._surface(mat) if mat else None
        return bool(sh and self._read(sh, "diffuseColor")[1])

    def _file(self, shader):
        f = shader.GetInput("file")
        ap = f.Get() if f else None
        if ap is None:
            self.m.note("texture", shader.GetPath(), "it names no file")
            return None
        where = ap.resolvedPath or ap.path
        if where in self.tex:
            return self.tex[where]
        asset = Ar.GetResolver().OpenAsset(Ar.ResolvedPath(where)) if where else None
        name = None
        if asset:
            stem = re.sub(r"[^\w.-]", "_", re.split(r"[/\[\]]", ap.path.rstrip("]"))[-1])
            folder = self.out.parent / f"{self.out.stem}_tex"
            folder.mkdir(parents=True, exist_ok=True)
            while (folder / stem).exists() and stem in {Path(v).name for v in self.tex.values() if v}:
                stem = "_" + stem
            (folder / stem).write_bytes(bytes(asset.GetBuffer()))
            name = f"{folder.name}/{stem}"
        else:
            self.m.note("texture", shader.GetPath(), f"cannot read {ap.path}")
        self.tex[where] = name
        return name

    def _appearance(self, shape, prim, binding):
        mat = self._bound(binding or prim)
        sh = self._surface(mat) if mat else None
        attrs, url, label = {}, None, None
        if sh:
            label = mat.GetPrim().GetName()
            col, tex = self._read(sh, "diffuseColor")
            if tex:
                url = self._file(tex)
            attrs["baseColor"] = vec(col if col is not None else ((1, 1, 1) if url else (0.18,) * 3), 5)
            for field, name, default in (("metallic", "metallic", 0.0), ("roughness", "roughness", 0.5)):
                v, t = self._read(sh, name)
                if t:
                    self.count[f"{name} texture not carried"] += 1
                attrs[field] = num(default if v is None else v, 5)
            v, t = self._read(sh, "emissiveColor")
            if v is not None and max(v) > 0:
                attrs["emissiveColor"] = vec(v, 5)
            v, t = self._read(sh, "opacity")
            if v is not None and v < 1:
                attrs["transparency"] = num(1 - v, 5)
            if self._read(sh, "normal")[1]:
                self.count["normal texture not carried"] += 1
        else:
            mdl = mat.ComputeSurfaceSource("mdl") if mat else None
            mdl = mdl[0] if mdl and mdl[0] else None
            if mat:
                label = mat.GetPrim().GetName()
            pv = UsdGeom.Gprim(prim).GetDisplayColorPrimvar() if prim.IsA(UsdGeom.Gprim) else None
            c = pv.ComputeFlattened() if pv and pv.HasValue() else None
            if c is not None and len(c) > 1:
                self.count["per-vertex displayColor averaged"] += 1
            attrs = {"baseColor": vec(np.mean(np.asarray(c, float), 0), 5) if c is not None and len(c) else "0.6 0.6 0.62",
                     "metallic": "0", "roughness": "0.5"}
            if mat:                                               # OmniPBR's constants are the same three numbers
                got = {f: self._read(mdl, n)[0] if mdl else None for f, n in (("baseColor", "diffuse_color_constant"),
                       ("metallic", "metallic_constant"), ("roughness", "reflection_roughness_constant"))}
                attrs |= {f: vec(v, 5) for f, v in got.items() if v is not None}
                self.count["MDL constants read" if got["baseColor"] is not None else "material not readable: drawn grey"] += 1
        key = (tuple(sorted(attrs.items())), url)
        if key in self.app:
            el(shape, "Appearance", USE=self.app[key])
            return
        name = self.app[key] = self.names(f"M_{label or 'surface'}")
        pm = el(el(shape, "Appearance", DEF=name), "PhysicalMaterial", **attrs)
        if url:
            el(pm, "ImageTexture", containerField="baseTexture", url=f'"{url}"')


# ---------------------------------------------------------------- writing
class Names:
    def __init__(self):
        self.used = set()

    def __call__(self, want):
        base = re.sub(r"[^A-Za-z0-9_]", "_", want)
        n, i = base, 1
        while n in self.used:
            i += 1
            n = f"{base}_{i}"
        self.used.add(n)
        return n


def drawable(model):
    """(prim, owner body or None, local matrix in the owner's frame) for every visible render gprim."""
    out, hidden = [], []
    for p in Usd.PrimRange(model.stage.GetPseudoRoot(), Usd.TraverseInstanceProxies()):
        if not p.IsA(UsdGeom.Gprim):
            continue
        im = UsdGeom.Imageable(p)
        owner = model.body_of(p.GetPath())
        row = (p, owner, inv(model.pose(owner)) @ world(model.cache, p))
        ok = im.ComputeVisibility() != "invisible" and im.ComputePurpose() in ("default", "render")
        (out if ok else hidden).append(row)
    if not out and hidden:
        model.note("geometry", "/", "nothing is visible: the hidden or guide shapes are drawn instead")
        return hidden
    return out


def labels(parent, prim):
    got = [a for a in prim.GetAttributes() if a.GetName().startswith("semantics:labels:") and a.Get()]
    if got:
        ms = el(parent, "MetadataSet", containerField="metadata", name="semantics:labels")
        for a in got:
            meta(ms, "String", a.GetName().split(":")[-1], " ".join(f'"{v}"' for v in a.Get()), "value")
        return ms


SCRIPT = """ecmascript:
function set_rotation (value, time) {
   var a = value.angle * (value.y < 0 ? -1 : 1), turn = 2 * Math.PI;
   while (a < lo - 1e-3 && a + turn <= hi + 1e-3) a += turn;
   while (a > hi + 1e-3 && a - turn >= lo - 1e-3) a -= turn;
   fraction_changed = Math.min (1, Math.max (0, (a - lo) / (hi - lo)));
}
function set_translation (value, time) {
   fraction_changed = Math.min (1, Math.max (0, (value.x - lo) / (hi - lo)));
}
"""


class Interactive:
    """The drag-sensor document."""

    def __init__(self, model, tree, out, demo=False):
        self.m, self.t, self.demo = model, tree, demo
        self.names = Names()
        self.looks = Looks(model, out, self.names)
        self.geo = {}
        for p, owner, local in drawable(model):
            self.geo.setdefault(owner, []).append((p, local))
        self.routes, self.moving, self.table = [], {}, []
        self.triangles = 0

    def write(self, scene):
        root = el(scene, "Transform", DEF=self.names("Stage"))
        up = {"Z": rot([1, 0, 0], -math.pi / 2), "X": rot([0, 0, 1], math.pi / 2)}.get(self.m.up)
        if up is not None:
            root.set("rotation", aa(up))
        if abs(self.m.mpu - 1) > 1e-9:
            root.set("scale", vec([self.m.mpu] * 3))
        self._geometry(root, None)
        for j in self.t.kids.get(None, []):
            self._joint(root, j, I4)
        for b in self.t.roots:
            self._body(root, b, self.m.bodies[b])
        self._tail(scene)

    def _geometry(self, parent, owner):
        for p, local in self.geo.get(owner, []):
            self.triangles += self.looks.shape(parent, p, local)

    def _body(self, parent, path, m):
        prim = self.m.stage.GetPrimAtPath(path)
        e = place(el(parent, "Transform", DEF=self.names(f"B_{prim.GetName()}")), m)
        ms = el(e, "MetadataSet", containerField="metadata", name="usd")
        meta(ms, "String", "path", f'"{path}"', "value")
        lab = labels(ms, prim)
        if lab is not None:
            lab.set("containerField", "value")
        self._geometry(e, path)
        for j in self.t.kids.get(path, []):
            self._joint(e, j, I4)

    def _joint(self, parent, j, pre):
        """frame @ align @ motion @ inv(align) @ inv(child frame), with the sensor beside the moving Transform."""
        a, c = (j.f1, j.f0) if j.flip else (j.f0, j.f1)
        child = j.b0 if j.flip else j.b1
        sign = -1.0 if j.flip else 1.0
        if j.kind == "fixed":
            return self._body(parent, child, pre @ a @ j.motion(0) @ inv(c))
        if j.kind == "spherical":
            align = np.eye(3)
        elif j.kind == "revolute":
            align = turn_to(AXIS["Y"], j.axis)
        else:
            align = self._slide_frame(a, j.axis)
        fr = place(el(parent, "Transform", DEF=self.names(f"F_{j.name}")), pre @ a @ R(align))
        ms = el(fr, "MetadataSet", containerField="metadata", name="usd:joint")
        meta(ms, "String", "path", f'"{j.prim.GetPath()}"', "value")
        meta(ms, "String", "type", f'"{j.kind}"', "value")
        meta(ms, "Float", "sign", num(sign), "value")
        name = self.names(f"J_{j.name}")
        row = {"joint": j.name, "type": j.kind, "DEF": name, "moves": str(child), "sign": sign}
        rest = j.rest
        lo, hi = (j.lo, j.hi) if sign > 0 else (None if j.hi is None else -j.hi, None if j.lo is None else -j.lo)
        if j.track is None:
            sens = self.names(f"S_{j.name}")
            desc = f"drag to move {j.name.replace('_', ' ')}"
            if j.kind == "revolute":
                lim = {"minAngle": num(lo, 9), "maxAngle": num(hi, 9)} if lo is not None and hi is not None else {}
                if (lo is None) != (hi is None):
                    self.m.note("joint limit", j.prim.GetPath(), "a one-sided hinge limit: CylinderSensor needs both, so it turns freely")
                elif lim and max(abs(lo), abs(hi)) > 2 * math.pi + 1e-6:
                    self.m.note("joint limit", j.prim.GetPath(), "limits beyond one full turn: X3D holds them to +-2 pi")
                    lim = {"minAngle": num(max(lo, -2 * math.pi), 9), "maxAngle": num(min(hi, 2 * math.pi), 9)}
                el(fr, "CylinderSensor", DEF=sens, description=desc, offset=num(rest * sign, 9) if abs(rest) > 1e-9 else None, **lim)
                self.routes.append((sens, "rotation_changed", name, "set_rotation"))
            elif j.kind == "prismatic":
                if lo is not None and hi is not None:
                    a0, a1 = lo, hi
                else:
                    a0, a1 = (-1e6 if lo is None else lo), (1e6 if hi is None else hi)
                el(fr, "PlaneSensor", DEF=sens, description=desc, minPosition=f"{num(a0, 9)} 0", maxPosition=f"{num(a1, 9)} 0",
                   offset=f"{num(rest * sign, 9)} 0 0" if abs(rest) > 1e-9 else None)
                self.routes.append((sens, "translation_changed", name, "set_translation"))
            else:
                off = aa(rest if sign > 0 else rest.T) if axis_angle(rest)[1] > 1e-9 else None
                el(fr, "SphereSensor", DEF=sens, description=desc, offset=off)
                self.routes.append((sens, "rotation_changed", name, "set_rotation"))
            row["sensor"] = sens
        else:
            row["driven_by"] = j.track[0].name
            x, ys = zip(*j.track[1])
            rest = float(np.interp(j.track[0].rest, x, ys))       # a follower stands where its leader puts it
        mv = el(fr, "Transform", DEF=name)
        if j.kind == "revolute" and abs(rest) > 1e-12:
            mv.set("rotation", f"0 1 0 {num(rest * sign, 9)}")
        elif j.kind == "prismatic" and abs(rest) > 1e-12:
            mv.set("translation", f"{num(rest * sign, 9)} 0 0")
        elif j.kind == "spherical" and axis_angle(rest)[1] > 1e-9:
            mv.set("rotation", aa(rest if sign > 0 else rest.T))
        row["limits"] = [lo, hi]
        row["rest"] = None if j.kind == "spherical" else rest * sign
        row["frame_gap"] = list(j.gap)
        self.table.append(row)
        self.moving[id(j)] = (name, row, j)
        self._body(mv, child, R(align.T) @ inv(c))

    def _slide_frame(self, a, axis):
        """X along the slide; Z (the PlaneSensor's normal) as near to the stage's up as the slide allows."""
        r = self.m  # the frame's own orientation in the world at rest is enough to choose a side
        up = a[:3, :3].T @ AXIS[r.up]
        z = up - axis * np.dot(up, axis)
        if np.linalg.norm(z) < 0.2:
            z = np.eye(3)[int(np.argmin(np.abs(axis)))]
            z = z - axis * np.dot(z, axis)
        z = z / np.linalg.norm(z)
        return np.stack([axis, np.cross(z, axis), z], 1)

    def _tail(self, scene):
        """Followers, the demo clock and the ROUTEs."""
        sets = {}
        for name, row, j in self.moving.values():
            if j.track:
                sets.setdefault(id(j.track[0]), []).append((name, row, j))
        for lead_id, followers in sets.items():
            lname, lrow, lead = self.moving[lead_id]
            lo, hi = Tree.range(lead)
            if lead.kind == "revolute" and hi - lo > 2 * math.pi - 1e-3:
                self.m.note("mimic", lead.prim.GetPath(), "leader turns a full circle or more: its followers wrap each turn")
            s0, s1 = (lo, hi) if lrow["sign"] > 0 else (-hi, -lo)
            sc = el(scene, "Script", DEF=self.names(f"D_{lead.name}"))
            kind = ("SFRotation", "set_rotation") if lead.kind == "revolute" else ("SFVec3f", "set_translation")
            el(sc, "field", accessType="inputOnly", type=kind[0], name=kind[1])
            el(sc, "field", accessType="initializeOnly", type="SFDouble", name="lo", value=num(s0, 9))
            el(sc, "field", accessType="initializeOnly", type="SFDouble", name="hi", value=num(s1, 9))
            el(sc, "field", accessType="outputOnly", type="SFFloat", name="fraction_changed")
            sc.text = etree.CDATA(SCRIPT)
            out = "rotation_changed" if lead.kind == "revolute" else "translation_changed"
            self.routes.append((lname, out, sc.get("DEF"), kind[1]))
            for name, row, j in followers:
                xs, ys = zip(*j.track[1])
                fr = [(x * lrow["sign"] - s0) / (s1 - s0) for x in xs]
                pairs = sorted(zip(fr, (y * row["sign"] for y in ys)))
                self._interp(scene, f"I_{j.name}", j, pairs, sc.get("DEF"), name)
        if self.demo:
            self._demo(scene)
        for a, b, c, d in self.routes:
            el(scene, "ROUTE", fromNode=a, fromField=b, toNode=c, toField=d)

    def _interp(self, scene, want, j, pairs, source, target):
        """Interpolator for a one-axis joint. Turns are split below 180 degrees so the short way round is the right one."""
        if j.kind == "revolute":
            dense = [pairs[0]]
            for f, v in pairs[1:]:
                f0, v0 = dense[-1]
                n = max(1, math.ceil(abs(v - v0) / 2.0))
                dense += [(f0 + (f - f0) * k / n, v0 + (v - v0) * k / n) for k in range(1, n + 1)]
            tag, val, field = "OrientationInterpolator", " ".join(f"0 1 0 {num(v, 9)}" for _, v in dense), "rotation"
        else:
            dense, tag, field = pairs, "PositionInterpolator", "translation"
            val = " ".join(f"{num(v, 9)} 0 0" for _, v in dense)
        n = self.names(want)
        el(scene, tag, DEF=n, key=" ".join(num(min(1, max(0, f)), 8) for f, _ in dense), keyValue=val)
        self.routes += [(source, "fraction_changed", n, "set_fraction"), (n, "value_changed", target, f"set_{field}")]

    def _demo(self, scene):
        free = [(n, r, j) for n, r, j in self.moving.values() if not j.track and j.kind != "spherical"]
        if not free:
            return
        clock = self.names("DemoClock")
        el(scene, "TimeSensor", DEF=clock, loop="true", cycleInterval=num(max(4.0, min(24.0, 2.5 * len(free)))))
        gate, stop = self.names("DemoTouched"), self.names("DemoStop")
        el(scene, "BooleanFilter", DEF=gate)
        el(scene, "TimeTrigger", DEF=stop)
        self.routes += [(gate, "inputTrue", stop, "set_boolean"), (stop, "triggerTime", clock, "set_stopTime")]
        for i, (name, row, j) in enumerate(free):
            lo, hi = Tree.range(j)
            lo, hi = (lo, hi) if row["sign"] > 0 else (-hi, -lo)
            if j.kind == "prismatic" and j.lo is None and j.hi is None:
                lo = hi = row["rest"]
            w = 1 / len(free)
            t = [0.0, i * w, i * w + w * 0.35, i * w + w * 0.7, (i + 1) * w, 1.0]
            v = [row["rest"], row["rest"], hi, lo, row["rest"], row["rest"]]
            self._interp(scene, f"Demo_{j.name}", j, list(zip(t, v)), clock, name)
            self.routes.append((row["sensor"], "isActive", gate, "set_boolean"))


class Physics:
    """The RigidBodyCollection document: world poses, +Y up, metres."""

    def __init__(self, model, tree, out):
        self.m, self.t = model, tree
        self.names = Names()
        self.looks = Looks(model, out, self.names)
        up = {"Z": rot([1, 0, 0], -math.pi / 2), "X": rot([0, 0, 1], math.pi / 2)}.get(model.up, np.eye(3))
        self.c = R(up)
        self.table, self.triangles = [], 0

    def _w(self, m):
        out = self.c @ m
        out[:3, 3] *= self.m.mpu
        return out

    def write(self, scene):
        g = None
        for p in self.m.stage.Traverse():
            if p.IsA(UsdPhysics.Scene):
                s = UsdPhysics.Scene(p)
                mag, d = s.GetGravityMagnitudeAttr().Get(), s.GetGravityDirectionAttr().Get()
                if mag is not None and math.isfinite(mag) and mag >= 0 and d is not None and np.linalg.norm(d) > 0:
                    g = self.c[:3, :3] @ np.array(d) * mag * self.m.mpu
        col = el(scene, "RigidBodyCollection", DEF=self.names("Physics"), gravity=vec(g if g is not None else (0, -9.81, 0)))
        solid = {}
        for p in Usd.PrimRange(self.m.stage.GetPseudoRoot(), Usd.TraverseInstanceProxies()):
            if p.IsA(UsdGeom.Gprim) and p.HasAPI(UsdPhysics.CollisionAPI):
                if UsdPhysics.CollisionAPI(p).GetCollisionEnabledAttr().Get() is False:
                    continue
                owner = self.m.body_of(p.GetPath())
                solid.setdefault(owner, []).append((p, inv(self.m.pose(owner)) @ world(self.m.cache, p)))
        defs = {}
        for b in ([None] if None in solid or any(None in (j.b0, j.b1) for j in self.m.joints) else []) + list(self.m.bodies):
            prim = self.m.stage.GetPrimAtPath(b) if b else None
            e = el(col, "RigidBody", DEF=self.names(f"B_{prim.GetName()}" if b else "B_world"), containerField="bodies")
            defs[b] = e.get("DEF")
            w = self._w(self.m.pose(b))
            e.set("position", vec(w[:3, 3], 9))
            e.set("orientation", aa(w[:3, :3]))
            if b is None or UsdPhysics.RigidBodyAPI(prim).GetKinematicEnabledAttr().Get():
                e.set("fixed", "true")
            elif prim.HasAPI(UsdPhysics.MassAPI):
                ma = UsdPhysics.MassAPI(prim)
                mass, com = ma.GetMassAttr().Get(), ma.GetCenterOfMassAttr().Get()
                if mass:
                    e.set("mass", num(mass))
                if com is not None and np.isfinite(np.array(com)).all():
                    e.set("centerOfMass", vec(self.m.scale[b] @ np.array(com) * self.m.mpu))
            for p, local in solid.get(b, []):
                local = local.copy()
                local[:3, :] *= self.m.mpu
                holder = etree.Element("Group")
                self.triangles += self.looks.shape(holder, p, local)
                self._collidables(e, holder, I4, p.GetName())
        for j in self.m.joints:
            self._joint(col, j, defs)

    def _collidables(self, body, node, m, name):
        """Flatten the Transforms a Looks shape came with into CollidableShape poses."""
        for c in node:
            if c.tag == "Transform":
                t = np.array([float(x) for x in c.get("translation", "0 0 0").split()])
                r = [float(x) for x in c.get("rotation", "0 1 0 0").split()]
                if c.get("scale"):
                    self.m.note("collider", name, "an ellipsoid collider is written as a sphere")
                self._collidables(body, c, m @ T(t) @ R(rot(r[:3], r[3])), name)
            elif c.tag == "Shape":
                cs = place(el(body, "CollidableShape", DEF=self.names(f"C_{name}"), containerField="geometry"), m)
                c.set("containerField", "shape")
                cs.append(c)

    def _joint(self, col, j, defs):
        kind = {"revolute": "SingleAxisHingeJoint", "prismatic": "SliderJoint", "spherical": "BallJoint"}.get(j.kind)
        if kind is None:
            self.m.note("joint", j.prim.GetPath(), "X3D RigidBodyPhysics has no fixed joint")
            return
        f = self._w(self.m.pose(j.b0) @ j.f0)
        e = el(col, kind, DEF=self.names(f"J_{j.name}"), containerField="joints")
        if kind != "SliderJoint":
            e.set("anchorPoint", vec(f[:3, 3], 9))
        if kind != "BallJoint":
            e.set("axis", vec(f[:3, :3] @ j.axis, 9))
            if j.lo is not None and j.hi is not None:             # X3D counts from the pose the joint starts in
                a, b = j.lo - j.rest, j.hi - j.rest
                if kind == "SliderJoint":
                    e.set("minSeparation", num(a * self.m.mpu, 9))
                    e.set("maxSeparation", num(b * self.m.mpu, 9))
                else:
                    e.set("minAngle", num(max(a, -math.pi), 9))
                    e.set("maxAngle", num(min(b, math.pi), 9))
        el(e, "RigidBody", USE=defs[j.b1], containerField="body1")
        el(e, "RigidBody", USE=defs[j.b0], containerField="body2")
        self.table.append({"joint": j.name, "type": j.kind, "DEF": e.get("DEF")})


def view(model, scene):
    """A Viewpoint that frames the asset from the front, a little above."""
    box = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_, UsdGeom.Tokens.render]).ComputeWorldBound(
        model.stage.GetPseudoRoot()).ComputeAlignedRange()
    if box.IsEmpty():
        return
    up = {"Z": rot([1, 0, 0], -math.pi / 2), "X": rot([0, 0, 1], math.pi / 2)}.get(model.up, np.eye(3))
    mid = up @ (np.array(box.GetMidpoint())) * model.mpu
    size = float(np.linalg.norm(np.array(box.GetSize()))) * model.mpu
    d = np.array([0.55, 0.45, 1.0])
    d /= np.linalg.norm(d)
    eye = mid + d * size * 1.35
    right = np.cross([0, 1.0, 0], d)
    right /= np.linalg.norm(right)
    m = np.stack([right, np.cross(d, right), d], 1)
    el(scene, "NavigationInfo", type='"EXAMINE" "ANY"', headlight="true")
    el(scene, "Background", skyColor="0.44 0.48 0.52")
    el(scene, "Viewpoint", DEF="View", description="Whole asset", position=vec(eye), orientation=aa(m), centerOfRotation=vec(mid),
       nearDistance=num(size / 200), farDistance=num(size * 100))
    for v, i in (((-0.4, -0.7, -0.5), 0.9), ((0.8, -0.3, -0.2), 0.35), ((0.1, 0.9, -0.4), 0.3)):
        el(scene, "DirectionalLight", direction=vec(v), intensity=num(i), **{"global": "true"})


def convert(src, out, physics=False, demo=False, drivers=(), variant=None, meta_tags=None):
    """Write OUT and return the report."""
    src, out = Path(src), Path(out)
    model = Model(src, variant)
    tree = Tree(model, drivers)
    root = etree.Element("X3D", profile="Full" if physics else "Immersive", version="4.0")      # Immersive spares a browser the large optional parts
    head = el(root, "head")
    if physics:
        el(head, "component", name="RigidBodyPhysics", level="2")
    for n, c in ({"title": out.name, "source": src.name, "generator": "x3dnv.usd2x3d"} | dict(meta_tags or {})).items():
        el(head, "meta", name=n, content=c)
    scene = el(root, "Scene")
    if not physics:
        view(model, scene)
    w = Physics(model, tree, out) if physics else Interactive(model, tree, out, demo)
    w.write(scene)
    out.parent.mkdir(parents=True, exist_ok=True)
    etree.ElementTree(root).write(str(out), xml_declaration=True, encoding="UTF-8", pretty_print=True,
                                  doctype='<!DOCTYPE X3D PUBLIC "ISO//Web3D//DTD X3D 4.0//EN" "https://www.web3d.org/specifications/x3d-4.0.dtd">')
    gaps = [j.gap for j in model.joints]
    return {"source": src.name, "out": out.name, "form": "physics" if physics else "interactive", "up_axis": model.up,
            "meters_per_unit": model.mpu, "bodies": len(model.bodies), "joints": dict(Counter(j.kind for j in model.joints)),
            "worst_joint_frame_gap": [max((g[0] for g in gaps), default=0.0), max((g[1] for g in gaps), default=0.0)],
            "closed_loops": tree.report, "table": w.table, "triangles": w.triangles, "counts": dict(w.looks.count),
            "lost": model.lost, "bytes": out.stat().st_size}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="x3dnv-usd2x3d", description="OpenUSD with UsdPhysics joints -> X3D you can drag")
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--physics", action="store_true", help="write a RigidBodyCollection document instead of drag sensors")
    ap.add_argument("--demo", action="store_true", help="move every joint through its range until the visitor touches one")
    ap.add_argument("--driver", action="append", default=[], help="joint that drives a closed loop (default: the heaviest limited one)")
    ap.add_argument("--variant", help="selection for the default prim's Physics variant set (USDCraft: physx, newton, physics, none)")
    ap.add_argument("--meta", action="append", default=[], metavar="NAME=TEXT", help="a <meta> for the head, such as license=Apache-2.0")
    ap.add_argument("--report")
    a = ap.parse_args(argv)
    rep = convert(a.src, a.out, a.physics, a.demo, a.driver, a.variant, [m.split("=", 1) for m in a.meta])
    if a.report:
        Path(a.report).write_text(json.dumps(rep, indent=1) + "\n")
    print(json.dumps({k: rep[k] for k in ("out", "bodies", "joints", "triangles", "bytes")} | {"lost": len(rep["lost"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
