#!/usr/bin/env python3
"""One splat cloud, two USD writers: ours (`x3dnv.splats`) against NVIDIA's `usd-convert-gsplat`. Answers ATLAS §7 question 3.

    usd-convert-gsplat cloud.ply -o theirs.usda        # NVIDIA's, in its own environment
    python tools/gsplat_vs_nvidia.py ours.usda theirs.usda --out receipts/<name>.json --theirs-version 0.2.1
"""
import argparse, json, pathlib
import numpy as np
from pxr import Usd


def splat(path):
    s = Usd.Stage.Open(path)
    p = next(p for p in s.Traverse() if p.GetTypeName() == "ParticleField3DGaussianSplat")
    out = {a.GetName(): a.Get() for a in p.GetAttributes() if a.HasAuthoredValue()}
    return s, p, out


def arr(v):
    if hasattr(v, "__len__") and len(v) and hasattr(v[0], "GetImaginary"):
        return np.array([[q.GetReal(), *q.GetImaginary()] for q in v], float)
    try:
        return np.array(v, float)
    except (TypeError, ValueError):
        return None


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("ours"); ap.add_argument("theirs"); ap.add_argument("--out"); ap.add_argument("--theirs-version")
    a = ap.parse_args()
    (so, po, o), (st, pt, t) = splat(a.ours), splat(a.theirs)
    rows = {}
    for k in sorted(set(o) & set(t)):
        x, y = arr(o[k]), arr(t[k])
        if x is None or y is None:
            rows[k] = {"equal": str(o[k]) == str(t[k])}
        elif x.shape != y.shape:
            rows[k] = {"shape": [list(x.shape), list(y.shape)]}
        else:
            if k.startswith("orientations"):                     # q and -q are one rotation
                y = y * np.sign((x * y).sum(1, keepdims=True))
            rows[k] = {"max_abs_difference": float(np.abs(x - y).max())}
    from pxr import UsdGeom
    r = {"tool": "tools/gsplat_vs_nvidia.py", "usd": ".".join(map(str, Usd.GetVersion())), "theirs": f"usd-convert-gsplat {a.theirs_version}",
         "ours": pathlib.Path(a.ours).name, "same_type": po.GetTypeName() == pt.GetTypeName(),
         "applied_schemas": [list(po.GetAppliedSchemas()), list(pt.GetAppliedSchemas())],
         "up_axis": [str(UsdGeom.GetStageUpAxis(so)), str(UsdGeom.GetStageUpAxis(st))],
         "attributes_in_both": rows, "only_ours": sorted(set(o) - set(t)), "only_theirs": sorted(set(t) - set(o))}
    print(json.dumps(r, indent=1))
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(r, indent=1) + "\n")
