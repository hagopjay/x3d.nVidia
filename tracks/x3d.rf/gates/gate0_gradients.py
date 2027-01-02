"""Gate RF-G0: do gradients flow through Sionna's RadioMapSolver, and for which parameters?

Classifies, for a fixed scene and fixed seeds:
  * MC noise floor of the objective (mean path gain over the map),
  * transmitter ORIENTATION: autodiff vs central finite difference,
  * transmitter POSITION: autodiff vs central finite difference (x and y), with FD noise measured
    over several seeds, so "autodiff gave 0 but the true derivative is not 0" is a measured statement.
Run (CPU):  python gate0_gradients.py --out receipts/gate0-<host>-<date>.json
Run (GPU):  python gate0_gradients.py --variant cuda_ad_mono_polarized --out ...
Thresholds were DECLARED after the exploration recorded in ../CARD.md section 5; changing them
needs a new CARD entry, not an edit here.
"""
import argparse, hashlib, json, platform, time
from importlib.metadata import version
import numpy as np
import mitsuba as mi, drjit as dr

ap = argparse.ArgumentParser()
ap.add_argument("--variant", default="llvm_ad_mono_polarized")
ap.add_argument("--samples", type=int, default=400_000)
ap.add_argument("--out")
a = ap.parse_args()
mi.set_variant(a.variant)
import sionna.rt as rt
from sionna.rt import load_scene, PlanarArray, Transmitter, RadioMapSolver

TH = {"orientation_rel_err_max": 0.02,   # AD vs FD at h=0.05 rad (2% declared)
      "fd_signal_sigmas_min": 3.0}       # |mean FD| must exceed 3 x its seed-to-seed std to count as a real derivative

def make(pos=(0., 0., 10.), ori=(0., 0., 0.), track=None):
    s = load_scene(rt.scene.simple_street_canyon, merge_shapes=True)
    s.frequency = 3.5e9
    s.tx_array = PlanarArray(num_rows=1, num_cols=1, pattern="tr38901", polarization="V")
    s.rx_array = PlanarArray(num_rows=1, num_cols=1, pattern="iso", polarization="V")
    p, o = mi.Point3f(*pos), mi.Point3f(*ori)
    if track == "position": dr.enable_grad(p)
    if track == "orientation": dr.enable_grad(o)
    s.add(Transmitter(name="tx", position=p, orientation=o))
    return s, (p if track == "position" else o if track == "orientation" else None)

def J(scene, seed):
    solver = RadioMapSolver(); solver.loop_mode = "evaluated"
    rm = solver(scene, cell_size=(5., 5.), samples_per_tx=a.samples, max_depth=3, seed=seed)
    return dr.mean(dr.ravel(rm.path_gain))

def Jval(seed=1, **kw):
    s, _ = make(**kw); return float(J(s, seed)[0])

def AD(track, seed=1):
    s, p = make(track=track); j = J(s, seed); dr.backward(j); g = dr.grad(p)
    return [float(g[i][0]) for i in range(3)], float(j[0])

t0 = time.time(); out = {"schema": "loom.receipt/1", "what": "Sionna RadioMapSolver gradient gate", "thresholds": TH}
base = [Jval(seed=s) for s in range(1, 6)]
out["noise_floor"] = {"mean": float(np.mean(base)), "std": float(np.std(base)), "rel_std": float(np.std(base) / np.mean(base))}

g_o, j_o = AD("orientation"); h = 0.05
fd_o = (Jval(ori=(0, h, 0)) - Jval(ori=(0, -h, 0))) / (2 * h)
rel = abs(g_o[1] - fd_o) / abs(fd_o)
out["orientation"] = {"ad": g_o, "fd_y_h0.05": fd_o, "rel_err_y": rel, "pass": bool(rel <= TH["orientation_rel_err_max"])}

g_p, _ = AD("position"); h = 2.0; pos = {"ad": g_p}
for ax, name in ((0, "x"), (1, "y")):
    fds = []
    for seed in (1, 2, 3):
        p1 = [0., 0., 10.]; p1[ax] += h; p2 = [0., 0., 10.]; p2[ax] -= h
        fds.append((Jval(seed=seed, pos=tuple(p1)) - Jval(seed=seed, pos=tuple(p2))) / (2 * h))
    m, sd = float(np.mean(fds)), float(np.std(fds, ddof=1))
    pos[f"fd_{name}"] = {"per_seed": fds, "mean": m, "std": sd, "real_derivative": bool(abs(m) > TH["fd_signal_sigmas_min"] * sd)}
real = any(pos[k]["real_derivative"] for k in ("fd_x", "fd_y"))
pos["ad_is_zero"] = bool(all(v == 0.0 for v in g_p))
pos["verdict"] = ("POSITION GRADIENT ABSENT: autodiff returns exact zeros while finite differences show a real derivative"
                  if pos["ad_is_zero"] and real else
                  "position gradient present" if not pos["ad_is_zero"] else "inconclusive: no real derivative above noise")
out["position"] = pos
out["tools"] = {k: version(k) for k in ("sionna-rt", "mitsuba", "drjit", "numpy")} | {"python": platform.python_version(), "variant": a.variant}
out["host"] = {"platform": platform.platform(), "cpu": next((l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "?")}
out["scene"] = "sionna.rt.scene.simple_street_canyon"; out["samples_per_tx"] = a.samples; out["wall_s"] = round(time.time() - t0, 1)
out["script_sha256"] = hashlib.sha256(open(__file__, "rb").read()).hexdigest()
print(json.dumps(out, indent=1))
if a.out: open(a.out, "w").write(json.dumps(out, indent=1))
