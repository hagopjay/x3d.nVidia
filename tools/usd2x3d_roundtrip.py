#!/usr/bin/env python3
"""USD joints -> X3D physics nodes -> USD joints, compared axis by axis.

    python tools/usd2x3d_roundtrip.py --out receipts/<name>.json ASSET.usd ...

Each asset goes through `x3dnv.usd2x3d --physics` and back through `x3dnv.x3d2usdphysics`. For every moving joint the
world anchor, the axis and the limits are compared in the rest pose. X3D's SliderJoint has no anchor, so a slider's
anchor is reported as null. X3D has no fixed joint either: those are counted, not compared.
"""
from __future__ import annotations
import argparse, json, pathlib, sys, tempfile
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from x3dnv import usd2x3d as U, x3d2usdphysics as P  # noqa: E402


def check(src: str) -> dict:
    with tempfile.TemporaryDirectory() as t:
        U.convert(src, f"{t}/a.x3d", physics=True)
        P.convert(f"{t}/a.x3d", f"{t}/b.usda")
        a, b = U.Model(src), U.Model(f"{t}/b.usda")
        back = {j.name.removeprefix("J_"): j for j in b.joints}
        w, n, missing = {"hinge_anchor_m": None, "axis_rad": 0.0, "limit": 0.0}, 0, []
        for j in a.joints:
            if j.kind == "fixed":
                continue
            o = back.get(j.name) or back.get(U.safe(j.name) if hasattr(U, "safe") else j.name)
            if o is None:
                missing.append(j.name); continue
            n += 1
            A, B = a.pose(j.b0) @ j.f0, b.pose(o.b0) @ o.f0
            if j.kind == "revolute":
                w["hinge_anchor_m"] = max(w["hinge_anchor_m"] or 0.0, float(np.linalg.norm(A[:3, 3] - B[:3, 3])))
            p, q = A[:3, :3] @ j.axis, B[:3, :3] @ o.axis
            s = np.sign(p @ q)
            w["axis_rad"] = max(w["axis_rad"], float(np.arctan2(np.linalg.norm(np.cross(p, q)), abs(p @ q))))
            if j.lo is not None and j.hi is not None:
                swapped = (o.b0 or "").split("/")[-1].removeprefix("B_") != (j.b0 or "").split("/")[-1]
                lo, hi = (o.lo, o.hi) if (s > 0) != swapped else (-o.hi, -o.lo)
                w["limit"] = max(w["limit"], abs(lo - (j.lo - j.rest)), abs(hi - (j.hi - j.rest)))
        return {"source": "/".join(pathlib.Path(src).parts[-3:]), "joints_compared": n, "joints_missing": missing,
                "fixed_joints_not_written": sum(j.kind == "fixed" for j in a.joints), "worst": w}


if __name__ == "__main__":
    from pxr import Usd
    ap = argparse.ArgumentParser(); ap.add_argument("assets", nargs="+"); ap.add_argument("--out"); a = ap.parse_args()
    rows = [check(s) for s in a.assets]
    for r in rows:
        print(json.dumps(r))
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps({"tool": "tools/usd2x3d_roundtrip.py", "usd": ".".join(map(str, Usd.GetVersion())), "assets": rows}, indent=1) + "\n")
