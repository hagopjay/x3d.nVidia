"""Hold usd2x3d's interactive documents against NVIDIA's own engine.

    python tools/usd2x3d_judge.py --out receipts/usd2x3d-<date>-<what>.json [--poses 20] ASSET.usd [...]

For each asset: write the X3D, read it back from its text with the small evaluator below (it shares no code with the
writer), set every drag sensor to a random value inside its limits, let the document's own Scripts and interpolators move
the followers, and compare every body's pose with Newton's forward kinematics (newton.eval_fk on Warp) of the original USD
at the same joint values. A closed loop is also checked for its gap, between the baked keys as well as on them.

Negative control (--sabotage): the same comparison with one joint frame turned by 2 degrees must fail.
"""
from __future__ import annotations

import argparse
import json
import math
import platform
import sys
import tempfile
from pathlib import Path

import numpy as np
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

POS_TOL, ANG_TOL, LOOP_TOL = 1e-5, 1e-5, 2e-3      # share of the asset's size; radians; share of size (33 baked keys)


# ---- a second opinion on what the X3D says: quaternions, not matrices, and only the file's text
def qmul(a, b):
    w, x, y, z = a
    W, X, Y, Z = b
    return np.array([w * W - x * X - y * Y - z * Z, w * X + x * W + y * Z - z * Y,
                     w * Y - x * Z + y * W + z * X, w * Z + x * Y - y * X + z * W])


def qrot(q, v):
    return qmul(qmul(q, np.array([0.0, *v])), q * [1, -1, -1, -1])[1:]


def from_aa(r):
    v = np.array(r[:3], float)
    v /= np.linalg.norm(v) or 1.0
    return np.array([math.cos(r[3] / 2), *(math.sin(r[3] / 2) * v)])


def floats(s):
    return [float(x) for x in s.replace(",", " ").split()]


class Doc:
    def __init__(self, path):
        self.root = etree.parse(str(path)).getroot()
        self.defs = {e.get("DEF"): e for e in self.root.iter() if isinstance(e.tag, str) and e.get("DEF")}
        self.routes = [(r.get("fromNode"), r.get("fromField"), r.get("toNode"), r.get("toField")) for r in self.root.iter("ROUTE")]
        self.joints = {}
        for f in self.root.iter("Transform"):
            ms = [c for c in f if c.tag == "MetadataSet" and c.get("name") == "usd:joint"]
            if ms:
                info = {c.get("name"): c.get("value").strip('"') for c in ms[0]}
                move = next(c for c in f if c.tag == "Transform")
                sens = next((c for c in f if c.tag.endswith("Sensor")), None)
                self.joints[info["path"]] = {"type": info["type"], "sign": float(info["sign"]), "node": move, "sensor": sens}

    def limits(self, j):
        s = j["sensor"]
        if s.tag == "CylinderSensor":
            a, b = float(s.get("minAngle", 0)), float(s.get("maxAngle", -1))
            return (a, b) if a <= b else (-3.0, 3.0)
        a, b = floats(s.get("minPosition"))[0], floats(s.get("maxPosition"))[0]
        return max(a, -1.0), min(b, 1.0)

    def set(self, j, v):
        """Put a value on a joint the way its sensor would, and pass it down the ROUTEs to the followers."""
        rotary = j["type"] == "revolute"
        j["node"].set("rotation" if rotary else "translation", f"0 1 0 {v!r}" if rotary else f"{v!r} 0 0")
        for a, _, script, _ in self.routes:
            if a != j["node"].get("DEF") or self.defs[script].tag != "Script":
                continue
            fld = {f.get("name"): f.get("value") for f in self.defs[script] if f.tag == "field"}
            lo, hi = float(fld["lo"]), float(fld["hi"])
            f = min(1, max(0, (v - lo) / (hi - lo)))
            for s, _, ip, _ in self.routes:
                if s != script:
                    continue
                node = self.defs[ip]
                key, val = np.array(floats(node.get("key"))), np.array(floats(node.get("keyValue")))
                target = next(self.defs[t] for a2, _, t, _ in self.routes if a2 == ip)
                if node.tag == "PositionInterpolator":
                    target.set("translation", " ".join(repr(float(np.interp(f, key, c))) for c in val.reshape(-1, 3).T))
                else:
                    val = val.reshape(-1, 4)
                    i = min(max(int(np.searchsorted(key, f)) - 1, 0), len(key) - 2)
                    u = (f - key[i]) / (key[i + 1] - key[i]) if key[i + 1] > key[i] else 0.0
                    a, b = from_aa(val[i]), from_aa(val[i + 1])
                    d = float(a @ b)
                    if d < 0:
                        b, d = -b, -d
                    th = math.acos(min(1.0, d))
                    q = a + u * (b - a) if th < 1e-9 else (math.sin((1 - u) * th) * a + math.sin(u * th) * b) / math.sin(th)
                    q /= np.linalg.norm(q)
                    n = np.linalg.norm(q[1:])
                    ax = q[1:] / n if n > 1e-12 else np.array([0, 1.0, 0])
                    target.set("rotation", " ".join(map(repr, [*map(float, ax), 2 * math.atan2(float(n), float(q[0]))])))

    def value(self, j):
        """The joint coordinate its moving Transform now shows, in the USD joint's own sense."""
        if j["type"] == "revolute":
            r = floats(j["node"].get("rotation", "0 1 0 0"))
            return j["sign"] * r[3] * (1 if r[1] >= 0 else -1)
        return j["sign"] * floats(j["node"].get("translation", "0 0 0"))[0]

    def poses(self):
        """{USD body path: (position, quaternion)} in the USD stage's frame (below the Stage Transform)."""
        out = {}

        def walk(e, p, q):
            for c in e:
                if c.tag != "Transform":
                    continue
                P = p + qrot(q, floats(c.get("translation", "0 0 0")))
                Q = qmul(q, from_aa(floats(c.get("rotation", "0 1 0 0"))))
                for m in c:
                    if m.tag == "MetadataSet" and m.get("name") == "usd":
                        out[next(x.get("value").strip('"') for x in m if x.get("name") == "path")] = (P, Q)
                walk(c, P, Q)
        walk(self.defs["Stage"], np.zeros(3), np.array([1.0, 0, 0, 0]))
        return out


def judge(src, poses, seed=7, sabotage=False, variant=None):
    import newton
    import warp as wp
    from x3dnv import usd2x3d
    with tempfile.TemporaryDirectory() as tmp:
        x = Path(tmp) / "a.x3d"
        rep = usd2x3d.convert(src, x, variant=variant)
        doc = Doc(x)
    row = {k: rep[k] for k in ("source", "bodies", "joints", "triangles", "bytes", "worst_joint_frame_gap", "closed_loops", "counts")}
    row["lost"] = rep["lost"][:20]
    row["lost_total"] = len(rep["lost"])
    if sabotage:
        j = next(iter(doc.joints.values()))
        f = j["node"].getparent()
        r = qmul(from_aa(floats(f.get("rotation", "0 1 0 0"))), from_aa([1, 0, 0, math.radians(2)]))
        n = np.linalg.norm(r[1:])
        f.set("rotation", " ".join(map(repr, [*map(float, r[1:] / n), 2 * math.atan2(float(n), float(r[0]))])))
    b = newton.ModelBuilder()
    from pxr import Usd
    stage = Usd.Stage.Open(str(src))
    if variant:
        stage.GetDefaultPrim().GetVariantSets().GetVariantSet("Physics").SetVariantSelection(variant)
    try:
        b.add_usd(stage, load_visual_shapes=False, skip_mesh_approximation=True, collapse_fixed_joints=False)
        m = b.finalize(device="cpu")
    except Exception as e:                                       # Newton refuses the file: no verdict, never a pass
        return {**row, "verdict": None, "why": f"Newton {newton.__version__} could not load it: {type(e).__name__}: {str(e)[:200]}"}
    starts = {l: int(s) for l, s in zip(b.joint_label, m.joint_q_start.numpy())}
    free = [p for p, j in doc.joints.items() if j["sensor"] is not None and j["type"] != "spherical"]
    shared = [l for l in b.body_label if l in doc.poses()]
    size = max(1e-6, max((float(np.linalg.norm(a[0] - c[0])) for a in doc.poses().values() for c in doc.poses().values()), default=1.0))
    rng = np.random.default_rng(seed)
    s, q0 = m.state(), m.joint_q.numpy()
    # Newton keeps the stage's metres in its own scale: compare in stage units through one factor
    from pxr import UsdGeom
    unit = UsdGeom.GetStageMetersPerUnit(stage) if b.up_axis is not None else 1.0
    worst_p = worst_a = 0.0
    closers, loop_gap = {}, {}
    shut = {n for l in rep["closed_loops"] if l.get("result") == "closed" for n in l["loop_joints"]}
    for p in stage.Traverse():
        if p.GetName() in shut and p.GetTypeName() in ("PhysicsRevoluteJoint", "PhysicsSphericalJoint"):
            r0, r1 = (p.GetRelationship(f"physics:body{i}").GetTargets() for i in (0, 1))
            if r0 and r1 and str(r0[0]) in shared and str(r1[0]) in shared:
                closers[p.GetName()] = (str(r0[0]), p.GetAttribute("physics:localPos0").Get(), str(r1[0]), p.GetAttribute("physics:localPos1").Get())
    where, missing = None, sorted(p for p in doc.joints if p not in starts)
    for k in range(poses + 1):
        if k:
            for p in free:
                lo, hi = doc.limits(doc.joints[p])
                doc.set(doc.joints[p], float(rng.uniform(lo, hi)))
        q = q0.copy()
        for p, j in doc.joints.items():
            if p in starts and j["type"] != "spherical":
                q[starts[p]] = doc.value(j) * (1.0 if j["type"] == "revolute" else unit)
        newton.eval_fk(m, wp.array(q, dtype=wp.float32, device="cpu"), m.joint_qd, s)
        got, want = doc.poses(), dict(zip(b.body_label, s.body_q.numpy()))
        for l in shared:
            P, Q = got[l]
            w = want[l]
            dp = float(np.linalg.norm(P * unit - w[:3])) / (size * unit)
            d = qmul(Q * [1, -1, -1, -1], np.array([w[6], w[3], w[4], w[5]], float))
            da = 2 * math.atan2(float(np.linalg.norm(d[1:])), abs(float(d[0])))
            if max(dp / POS_TOL, da / ANG_TOL) > max(worst_p / POS_TOL, worst_a / ANG_TOL):
                where = {"body": l, "pose": k}
            worst_p, worst_a = max(worst_p, dp), max(worst_a, da)
        for name, (b0, p0, b1, p1) in closers.items():    # do the baked followers keep the loop shut, on Newton's poses?
            ends = [want[x][:3] + qrot(np.array([want[x][6], *want[x][3:6]], float), np.array(v) * unit) for x, v in ((b0, p0), (b1, p1))]
            loop_gap[name] = max(loop_gap.get(name, 0.0), float(np.linalg.norm(ends[0] - ends[1])) / (size * unit))
    ok = bool(shared) and len(shared) == len(b.body_label) and not missing and worst_p < POS_TOL and worst_a < ANG_TOL \
        and all(g < LOOP_TOL for g in loop_gap.values())
    return {**row, "verdict": "pass" if ok else "fail", "poses": poses, "drag_sensors": len(free),
            "bodies_compared": len(shared), "bodies_in_newton": len(b.body_label), "joints_newton_lacks": missing,
            "worst_position_share_of_size": worst_p, "worst_angle_rad": worst_a, "worst_at": where, "loop_gap_share_of_size": loop_gap, "size": size}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("assets", nargs="+")
    ap.add_argument("--out")
    ap.add_argument("--poses", type=int, default=20)
    ap.add_argument("--variant")
    ap.add_argument("--sabotage", action="store_true")
    a = ap.parse_args()
    import newton
    import warp as wp
    from pxr import Usd
    wp.config.quiet = True
    rows = []
    for f in a.assets:
        r = judge(f, a.poses, sabotage=a.sabotage, variant=a.variant)
        r["asset"] = "/".join(Path(f).parts[-4:])
        rows.append(r)
        print(f"{str(r['verdict']):5} {r['asset'][-60:]:60} bodies {r.get('bodies_compared')}/{r.get('bodies_in_newton')} sensors {r.get('drag_sensors')}"
              f" pos {r.get('worst_position_share_of_size', float('nan')):.1e} ang {r.get('worst_angle_rad', float('nan')):.1e} lost {r['lost_total']} {r.get('loop_gap_share_of_size') or ''} {r.get('why', '')}"
              f"{' missing ' + str(r['joints_newton_lacks'][:2]) if r.get('joints_newton_lacks') else ''}", flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps({"tool": "tools/usd2x3d_judge.py", "engine": f"newton {newton.__version__} eval_fk, warp {wp.__version__} on CPU",
            "usd": ".".join(map(str, Usd.GetVersion())), "host": platform.machine(), "tolerance": {"position_share_of_size": POS_TOL, "angle_rad": ANG_TOL, "loop_gap_share_of_size": LOOP_TOL},
            "sabotage": a.sabotage, "assets": rows}, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
