"""Nine exact physics answers and two planted faults, taken through the whole route: X3D, Blender, USD, Omniverse.

    python -m crossing.refs x3d DIR            writes the scenes (Blender's Python)
    python -m crossing.refs usd DIR IO_SOURCE  x3d-blender-io brings them into Blender, Blender's exporter and our hook write USD
    python -m crossing.refs physx DIR          Omniverse steps them (Omniverse's Python)
    python -m crossing.refs grade DIR OUT.json grades them (Blender's Python)

The scenes, the exact answers and the limits are x3dnv.newton_refs', the ones PhysX, Newton and MuJoCo were graded on before."""
from __future__ import annotations
import glob
import json
import os
import sys
import types
import numpy as np


def _bench():
    """x3dnv.newton_refs without Newton: only its scenes, answers and limits are used here."""
    here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(here, "..", "..", "src")); import importlib; pk = types.ModuleType("x3dnv"); pk.__path__ = [os.path.join(here, "..", "..", "src", "x3dnv")]; sys.modules["x3dnv"] = pk
    for n, a in (("newton_run", {}), ("x3d2usdphysics", {"C": np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])})): m = types.ModuleType("x3dnv." + n); m.__dict__.update(a); sys.modules["x3dnv." + n] = m; setattr(pk, n, m)
    return importlib.import_module("x3dnv.newton_refs")


def _run(R, b):
    obs, det = {}, {}
    for f in (lambda: R.free_fall(b), lambda: R.pendulum(b, "ball"), lambda: R.pendulum(b, "hinge"), lambda: R.restitution(b), lambda: R.incline(b, .3), lambda: R.incline(b, .7), lambda: R.tunnelling(b), lambda: {"g0": R.free_fall(b, gravity=False)["ff_h"], "_detail": {}}, lambda: R.tunnelling(b, speed=60.0, tag="tunnel60")):
        try: r = f(); obs |= {k: v for k, v in r.items() if k != "_detail"}; det |= {k: r["_detail"] for k in r if k != "_detail"}
        except Exception as e:
            if not b.dry: raise
    return obs, det


def x3d(d):
    os.makedirs(d, exist_ok=True); steps = {}

    class B:
        dry = True

        def sim(self, name, text, n, filters=True): open(os.path.join(d, name + ".x3d"), "w").write(text); steps[name] = n; return np.zeros((n + 1, 4, 7)), np.zeros((n + 1, 4, 6)), ["/Ball", "/Bob", "/Block", "/Marble"], {}
    _run(_bench(), B()); json.dump(steps, open(os.path.join(d, "steps.json"), "w")); print(len(steps), "scenes")


def usd(d, io):
    from . import blend
    X = blend.start(); import bpy; import importlib; import tempfile; p = tempfile.mkdtemp(); os.symlink(os.path.abspath(io), os.path.join(p, "io_scene_x3d")); sys.path.insert(0, p); m = importlib.import_module("io_scene_x3d"); m.register()
    for f in sorted(glob.glob(os.path.join(d, "*.x3d"))):
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        s = bpy.context.scene
        if s.rigidbody_world: bpy.ops.rigidbody.world_remove()
        bpy.ops.import_scene.x3d(filepath=f); names = {json.loads(o[X.X3D_BODY])["name"]: o.name for o in bpy.data.objects if X.X3D_BODY in o}; s["x3d_gravity_once_per_step"] = True; blend.write(f[:-4] + ".usda"); json.dump(names, open(f[:-4] + ".names.json", "w"))


def physx(d):
    from .omni import World
    steps = json.load(open(os.path.join(d, "steps.json")))
    for n, k in steps.items():
        p = os.path.join(d, n + ".usda")
        if n.startswith("tunnel60"): t = open(p).read().replace("enableCCD = 1", "enableCCD = 0"); p = p[:-5] + "_off.usda"; open(p, "w").write(t)      # the planted fault: continuous collision switched off
        w = World(p); P, V = [], []
        for i in range(k + 1):
            r = w.get("RIGID_BODY", "position", "orientation", "linearVelocity"); P.append(np.c_[r["position"][1], r["orientation"][1]]); V.append(np.c_[r["linearVelocity"][1], 0 * r["linearVelocity"][1]]); lab = r["position"][0]; assert lab == r["linearVelocity"][0]
            if i < k: w.step(1 / 240)
        np.savez(os.path.join(d, n + ".npz"), P=np.array(P), V=np.array(V), lab=np.array(lab)); w.close()
    print(len(steps), "scenes stepped")


def grade(d, out):
    R = _bench()

    class B:
        dry = False

        def sim(self, name, text, n, filters=True): z = np.load(os.path.join(d, name + ".npz")); names = {v: k for k, v in json.load(open(os.path.join(d, name + ".names.json"))).items()}; import re; return z["P"], z["V"], ["/" + next((k for v, k in names.items() if re.sub(r"\W", "_", v) == str(l).split("/")[-1]), str(l)) for l in z["lab"]], {}
    obs, det = _run(R, B()); rows = [{"id": R.IDS[k], "observed": float(obs[k]), "limit": R.PHYSX_LIMITS[k], "pass": bool(obs[k] <= R.PHYSX_LIMITS[k]), "detail": det[k]} for k in R.IDS]; ctl = {"no gravity must miss the fall": obs["g0"] > 1e-2, "without continuous collision a 60 m/s marble gets through (of 40)": obs["tunnel60"]}
    json.dump({"references": rows, "controls": {k: float(v) for k, v in ctl.items()}}, open(out, "w"), indent=1, default=float)
    for r in rows: print("pass" if r["pass"] else "FAIL", f"{r['observed']:.3e} <= {r['limit']:.0e}", r["id"])
    print(ctl)


if __name__ == "__main__": {"x3d": x3d, "usd": usd, "physx": physx, "grade": grade}[sys.argv[1]](*sys.argv[2:])
