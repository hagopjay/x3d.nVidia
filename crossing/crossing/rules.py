"""NVIDIA's and Pixar's own rulebooks on a USD file: `python -m crossing.rules OUT.json FILE.usda ...`

Python 3.12 with `pip install omniverse-asset-validator usd-validate usd-core`. Runs every rule each package switches on by itself."""
from __future__ import annotations
import json
import sys
from collections import Counter


def judge(path):
    from pxr import Usd, UsdPhysics, UsdUtils, UsdValidation
    row = {}
    from omni.asset_validator import ValidationEngine
    r = ValidationEngine().validate(str(path)); bad = Counter(); texts = {}
    for i in r.issues():
        k = f"{getattr(i.severity, 'name', i.severity)} {getattr(i.rule, '__name__', i.rule)}"; bad[k] += 1; texts.setdefault(k, str(i.message)[:220] + " @ " + str(i.at)[:120])
    row["omniverse"] = {"issues": dict(bad), "examples": texts}
    reg = UsdValidation.ValidationRegistry(); ctx = UsdValidation.ValidationContext(reg.GetOrLoadAllValidators()); st = Usd.Stage.Open(str(path)); e = Counter(); ex = {}
    for x in ctx.Validate(st):
        if x.HasNoError(): continue
        k = f"{str(x.GetType()).split('.')[-1]} {x.GetName()}"; e[k] += 1; ex.setdefault(k, x.GetMessage()[:220])
    row["openusd"] = {"issues": dict(e), "examples": ex, "validators": len(reg.GetOrLoadAllValidators())}
    n = Counter()
    for p in st.Traverse():
        if p.HasAPI(UsdPhysics.RigidBodyAPI): n["bodies"] += 1
        if p.HasAPI(UsdPhysics.CollisionAPI): n["colliders"] += 1
        if p.IsA(UsdPhysics.Joint): n["joints"] += 1
        if p.HasAPI(UsdPhysics.ArticulationRootAPI): n["articulations"] += 1
        a = p.GetAttribute("x3d:ifc:GlobalId")
        if a: row.setdefault("ifc", {})[a.Get()] = {"prim": p.GetName(), "class": p.GetAttribute("x3d:ifc:class").Get(), "material": p.GetAttribute("x3d:ifc:Material").Get(), "label": [str(x) for x in (p.GetAttribute("semantics:labels:class").Get() or [])]}
    row["counts"] = dict(n); return row


if __name__ == "__main__":
    out = {p: judge(p) for p in sys.argv[2:]}; json.dump(out, open(sys.argv[1], "w"), indent=1)
    for p, r in out.items(): print(p, r["counts"], "\n  omniverse:", json.dumps(r["omniverse"], indent=2), "\n  openusd:", r["openusd"]["validators"], json.dumps({k: r["openusd"][k] for k in ("issues", "examples")}, indent=2))
