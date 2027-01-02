"""One closed STL per shape from the solver's own solid cells, for DoMINO (docs/GPU-RUNLIST.md, step 3). Car frame turned so the wind runs along +x, z up, metres, wheels on z = 0.

Same solid as our solver saw, softened by about one cell, so the two rankings compare like with like. Refuses a surface that is not closed.
Run: python make_stl.py --run DIR --out DIR
"""
import argparse, json, pathlib
import numpy as np
from scipy.ndimage import gaussian_filter
from skimage.measure import marching_cubes

ap = argparse.ArgumentParser(); ap.add_argument("--run", type=pathlib.Path, required=True); ap.add_argument("--out", type=pathlib.Path, required=True); a = ap.parse_args()
i = json.loads((a.run / "vox.json").read_text()); nx, ny, nz = i["n"]; h = i["cell"]; a.out.mkdir(parents=True, exist_ok=True)
for name in i["shapes"]:
    tag = name.replace(" ", "-")
    s = np.pad((np.fromfile(a.run / f"vox-{tag}.bin", np.uint8).reshape(nz, ny, nx) > 0).astype(np.float32), 3)
    v, f, _, _ = marching_cubes(gaussian_filter(s, 0.7), 0.5)
    v = (v[:, ::-1] - 2.5) * h + [-(i["x0"] + nx * h), i["y0"], 0]
    v[:, 2] = np.maximum(v[:, 2], 0)
    e = np.sort(f[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1)
    if (np.unique(e, axis=0, return_counts=True)[1] % 2).any():
        raise SystemExit(f"{name}: surface is not closed")
    t = v[f].astype("<f4"); vol = float(np.einsum("ij,ij->i", t[:, 0].astype(float), np.cross(t[:, 1].astype(float), t[:, 2].astype(float))).sum() / 6)
    if vol < 0: t = t[:, ::-1]
    rec = np.zeros(len(t), np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])); rec["v"] = t
    with open(a.out / f"{tag}.stl", "wb") as o:
        o.write(b"x3d.aero".ljust(80)); o.write(np.uint32(len(t)).tobytes()); o.write(rec.tobytes())
    print(name, len(t), "triangles, volume %.2f m3 (cells: %.2f)" % (abs(vol), i["shapes"][name]["volume_m3"]))
