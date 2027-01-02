"""Radio maps of Sionna's street canyon from six mast positions, written as Field Layer descriptors (RF-08).

Needs sionna-rt. Writes <out>/mast-K/{field.json,values.f32} (path gain in dB, NaN where no path arrives), <out>/canyon.json (the building meshes, Sionna frame, Z up) and
<out>/summary.json (each mast's score under four objectives, over outdoor cells, with the seed-to-seed spread).
Run: python solve_canyon.py --out ../fields/canyon
"""
import argparse, hashlib, json, pathlib, platform, sys
from importlib.metadata import version
import numpy as np
import mitsuba as mi
import drjit as dr

mi.set_variant("llvm_ad_mono_polarized")
import sionna.rt as rt
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from fieldlayer import colormap as cm, field

MASTS = [(-80.0, 0.5, 10.0), (-46.0, 0.5, 10.0), (-23.0, 0.5, 10.0), (0.0, 0.5, 10.0), (24.0, 0.5, 10.0), (48.0, 0.5, 10.0)]
FREQ, CELL, SAMPLES, DEPTH, SEEDS = 3.5e9, 4.0, 4_000_000, 4, (1, 2, 3)
VMIN, VMAX, COVERED = -130.0, -60.0, -85.0      # wide enough for every cell of every map: the generator refuses values outside


def solve(pos, seed):
    s = rt.load_scene(rt.scene.simple_street_canyon, merge_shapes=False)
    s.frequency = FREQ
    s.tx_array = s.rx_array = rt.PlanarArray(num_rows=1, num_cols=1, pattern="iso", polarization="V")
    s.add(rt.Transmitter("tx", position=mi.Point3f(*pos)))
    rm = rt.RadioMapSolver()(s, cell_size=(CELL, CELL), samples_per_tx=SAMPLES, max_depth=DEPTH, seed=seed)
    return s, rm.path_gain.numpy()[0].astype(float), rm.cell_centers.numpy()


def indoor(scene, centres):
    """A cell is indoors if something is straight above it."""
    c = centres.reshape(-1, 3)
    ray = mi.Ray3f(o=mi.Point3f(c[:, 0], c[:, 1], c[:, 2]), d=mi.Vector3f(0.0, 0.0, 1.0))
    return scene.mi_scene.ray_intersect(ray).is_valid().numpy().reshape(centres.shape[:2])


def scores(gain, outside):
    g = gain[outside]
    db = 10 * np.log10(np.maximum(g, 1e-20))
    return {"mean_gain_db": float(10 * np.log10(g.mean())), "mean_of_db": float(np.clip(db, VMIN, None).mean()),
            "p5_db": float(np.percentile(np.clip(db, VMIN, None), 5)), "covered": float((db >= COVERED).mean())}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    out = pathlib.Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    tools = {k: version(k) for k in ("sionna-rt", "mitsuba", "drjit", "numpy")} | {"python": platform.python_version()}
    xml = pathlib.Path(rt.scene.simple_street_canyon)
    rows, outside = [], None
    for k, pos in enumerate(MASTS, 1):
        runs = [solve(pos, seed) for seed in SEEDS]
        scene, gain, centres = runs[0]
        if outside is None:
            outside = ~indoor(scene, centres)
            meshes = []
            for name, o in scene.objects.items():
                m = o.mi_mesh
                meshes.append({"name": name, "material": o.radio_material.name,
                               "vertices": [round(float(v), 4) for v in m.vertex_positions_buffer().numpy()], "faces": [int(i) for i in m.faces_buffer().numpy()]})
            (out / "canyon.json").write_text(json.dumps({"up_axis": "Z", "meshes": meshes}))
        db = np.where(gain > 0, 10 * np.log10(np.maximum(gain, 1e-30)), np.nan)
        origin = [float(centres[0, 0, 0] - CELL / 2), float(centres[0, 0, 1] - CELL / 2), float(centres[0, 0, 2])]
        field.write(out / f"mast-{k}", db, id=f"canyon-mast-{k}", producer={"name": "sionna-rt", "version": tools["sionna-rt"], "variant": "llvm_ad_mono_polarized"},
                    quantity={"name": "path_gain", "unit": "dB", "transform": "10log10"}, origin=origin, cell=(CELL, CELL), vmin=VMIN, vmax=VMAX, frame="sionna scene", up_axis="Z",
                    inputs=[{"path": "sionna.rt.scene.simple_street_canyon/" + xml.name, "sha256": hashlib.sha256(xml.read_bytes()).hexdigest()}], seed=SEEDS[0], tools=tools,
                    extra={"mast_m": pos, "frequency_hz": FREQ, "samples_per_tx": SAMPLES, "max_depth": DEPTH, "antenna": "isotropic, vertical"})
        per = [scores(g, outside) for _, g, _ in runs]
        rows.append({"mast": k, "position_m": pos, **{n: {"mean": float(np.mean([p[n] for p in per])), "std": float(np.std([p[n] for p in per], ddof=1))} for n in per[0]}})
        print(rows[-1], flush=True)
    best = {n: max(rows, key=lambda r: r[n]["mean"])["mast"] for n in ("mean_gain_db", "mean_of_db", "p5_db", "covered")}
    again = solve(MASTS[0], SEEDS[0])[1]
    first = solve(MASTS[0], SEEDS[0])[1]
    (out / "summary.json").write_text(json.dumps({"rows": rows, "best_mast_by_objective": best, "covered_means": f"path gain of at least {COVERED} dB", "outdoor_cells": int(outside.sum()),
                                                  "cells": int(outside.size), "seeds": SEEDS, "same_seed_same_map": bool((again == first).all()), "tools": tools}, indent=1))
    print(best, "same seed, same map:", bool((again == first).all()))
