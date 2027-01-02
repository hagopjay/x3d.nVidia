"""Gather the wind runs into one receipt and decide, by rules set before the runs finished, which shape changes the solver can tell apart.

Rules (fixed 2 January 2027, before any result at either grid was read):
  parity    mean drag over odd steps and over even steps within 3% of each other
  air       in the undisturbed air round the car, total pressure even to 0.05 rms about its own mean; the same measure in the wake must fail this
  nose      highest pressure on the nose between 1.0 and 1.2 wind pressures
  ranking   a shape's change from the road car counts only if it has the same sign on both grids and is larger than three standard errors on each
Run: python receipts.py --fine DIR --coarse DIR --out ../../receipts/aero-DATE-shapes.json [--witness JSON] [--browser JSON]
"""
import argparse, hashlib, json, pathlib, sys
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from flow import Flow, checks

SHAPES = ["road car", "open top", "no wing", "air brake", "long tail"]
AHMED = {"ahmed 25": 0.285, "ahmed 35": 0.260}        # drag coefficients measured by Ahmed, Ramm and Faltin, SAE 840300 (1984), as commonly quoted


def force_parity(w):
    h = w.force[len(w.force) // 2:, 0]
    even, odd = h[::2].mean(), h[1::2].mean()
    return float(abs(even - odd) / abs(h.mean()))


def one(folder, name):
    w = Flow(folder, name); cda, se, cla = w.drag(); d, lift = w.pressure_force(); c = checks(w)
    r = {"cda_m2": cda, "cda_se": se, "cla_m2": cla, "cd": cda / w.frontal, "frontal_m2": w.frontal, "parity": force_parity(w), "cda_pressure_only": float(d.sum()), "cla_pressure_only": lift, "steps": len(w.force)}
    if not name.startswith("ahmed"):
        r |= {"total_pressure_mean": 1 + c["bernoulli_bias"], "total_pressure_rms": float(np.sqrt(max(c["bernoulli_rms"] ** 2 - c["bernoulli_bias"] ** 2, 0))), "cells": c["cells"], "wake_total_pressure": c["control_wake_total"], "nose_cp": c["stagnation_cp"]}
    return r


def verdicts(fine, coarse):
    out = {}
    for k in SHAPES[1:]:
        row = {}
        for tag, g in (("fine", fine), ("coarse", coarse)):
            a, b = g[k], g["road car"]; row[tag] = 100 * (a["cda_m2"] / b["cda_m2"] - 1); row[tag + "_se"] = 100 * float(np.hypot(a["cda_se"], b["cda_se"])) / b["cda_m2"]
        sure = row["fine"] * row["coarse"] > 0 and all(abs(row[t]) > 3 * row[t + "_se"] for t in ("fine", "coarse"))
        out[k] = row | {"verdict": ("more drag" if row["fine"] > 0 else "less drag") if sure else "cannot tell"}
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("fine", "coarse", "out"): ap.add_argument("--" + k, type=pathlib.Path, required=True)
    for k in ("witness", "browser"): ap.add_argument("--" + k, type=pathlib.Path)
    a = ap.parse_args(); root = pathlib.Path(__file__).resolve().parents[2]
    grids = {}
    for tag, folder, extra in (("fine", a.fine, ["ahmed 25"]), ("coarse", a.coarse, ["ahmed 25", "ahmed 35"])):
        i = json.loads((folder / "vox.json").read_text())
        grids[tag] = {"cell_m": i["cell"], "cells": i["n"], "shapes": {k: one(folder, k) for k in SHAPES + extra}}
    f, c = grids["fine"]["shapes"], grids["coarse"]["shapes"]; cars = [g[k] for g in (f, c) for k in SHAPES]
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    r = {"what": "Wind round five shapes of the Gobbler GT, own lattice-Boltzmann solver, shown in X3D", "host": {"cores": 4, "gpu": None}, "solver": {"source": "tracks/x3d.aero/solver/lbm.cpp", "sha256": sha(root / "tracks/x3d.aero/solver/lbm.cpp"), "beta": 0.9, "wheels_turning": False, "road_moving": True},
         "grids": grids, "against_road_car_percent": verdicts(f, c),
         "gates": {"parity": {"worst": max(x["parity"] for g in (f, c) for x in g.values()), "limit": 0.03}, "air": {"worst_rms": max(x["total_pressure_rms"] for x in cars), "limit": 0.05, "control_wake_deficit": min(1 - x["wake_total_pressure"] for x in cars)},
                   "nose": {t: {"lowest": min(g[k]["nose_cp"] for k in SHAPES), "highest": max(g[k]["nose_cp"] for k in SHAPES)} for t, g in (("fine", f), ("coarse", c))} | {"limits": [1.0, 1.2]}},
         "known_body": {k: {"measured_cd": v, **{t: round(g[k]["cd"], 3) for t, g in (("fine", f), ("coarse", c)) if k in g}} for k, v in AHMED.items()},
         "assets": {p.name: {"bytes": p.stat().st_size, "sha256": sha(p)} for p in sorted((root / "scenes/nvidia").glob("wind-*.x3d"))}}
    g = r["gates"]; g["parity"]["ok"] = g["parity"]["worst"] <= .03; g["air"]["ok"] = g["air"]["worst_rms"] <= .05 and g["air"]["control_wake_deficit"] > .05; 
    for t in ("fine", "coarse"): g["nose"][t]["ok"] = g["nose"][t]["lowest"] >= 1 and g["nose"][t]["highest"] <= 1.2
    g["nose"]["note"] = "On the 5 cm grid one layer of cells lies between the moving road and the front splitter. The road drags air into it and does work on it, so its pressure passes the limit, by the same amount in all five shapes. The scenes use the 4 cm grid."
    r["limits_of_use"] = "The Ahmed body's measured drag falls about 9% from a 25 to a 35 degree slant; here it rises 2%. Do not trust this solver on small changes at the rear of a car."
    for k in ("witness", "browser"):
        r[k] = json.loads(getattr(a, k).read_text()) if getattr(a, k) else None
    a.out.write_text(json.dumps(r, indent=1) + "\n"); print(json.dumps({k: r[k] for k in ("against_road_car_percent", "gates", "known_body")}, indent=1))
