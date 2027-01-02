"""Make a robot or CAD stage light enough for a web page with NVIDIA's usd-optimize, before usd2x3d.

    python tools/usd_slim.py IN.usd OUT.usd [--tolerance-mm 0.3]

Needs its own environment: usd-optimize brings usd-exchange, whose OpenUSD build cannot live beside usd-core.
    uv venv -p 3.12 slim && uv pip install -p slim/bin/python usd-optimize
The stage is flattened first, so instanced meshes are really rewritten; joints and bodies are untouched. The stop is an
error bound, not a percentage: no surface moves more than the tolerance on average.
"""
import argparse
import json

from pxr import Usd, UsdGeom
from usd_optimize.core import ExecutionContext, UsdOptimizeCore


def faces(stage):
    return sum(len(UsdGeom.Mesh(p).GetFaceVertexCountsAttr().Get() or []) for p in stage.Traverse() if p.IsA(UsdGeom.Mesh))


ap = argparse.ArgumentParser()
ap.add_argument("src")
ap.add_argument("out")
ap.add_argument("--tolerance-mm", type=float, default=0.3)
a = ap.parse_args()
whole = Usd.Stage.Open(a.src)
for p in list(whole.Traverse()):
    if p.IsInstanceable():
        p.SetInstanceable(False)
stage = Usd.Stage.Open(whole.Flatten())
before = faces(stage)
ctx = ExecutionContext()
ctx.set_stage(stage)
err = a.tolerance_mm / 1000 / UsdGeom.GetStageMetersPerUnit(stage)
res = UsdOptimizeCore.getInstance().executeConfig(ctx, [
    {"operation": "meshCleanup", "mergeVertices": True, "removeIsolatedVertices": True},
    {"operation": "decimateMeshes", "maxMeanError": float(err), "reductionFactor": 0.0, "pinBoundaries": True}])
if not all(r[0] for r in res):
    raise SystemExit(f"usd-optimize failed: {[r[1] for r in res]}")
stage.GetRootLayer().Export(a.out)
print(json.dumps({"src": a.src, "faces_before": before, "faces_after": faces(stage), "tolerance_mm": a.tolerance_mm}))
