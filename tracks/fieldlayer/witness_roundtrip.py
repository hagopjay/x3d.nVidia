"""FL-04: read a field back out of an X3D file and compare it with what the producer wrote.

Shares nothing with x3d_field.py: its own XML reading, its own frame conversion, its own test for cells with no value. Only the colour map (the contract) is common.
Checks, per field: metadata names this values file; every cell decodes to the producer's value within the derived bound; a cell with no value is off the colour curve; cells sit where the
descriptor says. Run: python -m fieldlayer.witness_roundtrip scene.x3d FIELD_DIR [FIELD_DIR ...]
"""
import json, sys
import xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial import cKDTree
from . import colormap as cm, field


def read_back(path) -> dict:
    """{values sha256: everything the file says about that field}"""
    root, found = ET.parse(path).getroot(), {}
    for tr in root.iter("Transform"):
        shape = tr.find("Shape")
        meta = None if shape is None else shape.find("MetadataSet")
        if meta is None or meta.get("name") != "loomField1":
            continue
        say = {m.get("name"): m.get("value").strip('"') for m in meta}
        g = shape.find("ElevationGrid")
        found[say["valuesSha256"]] = {"say": say, "at": [float(v) for v in tr.get("translation").split()], "nx": int(g.get("xDimension")) - 1, "nz": int(g.get("zDimension")) - 1,
                                      "dx": float(g.get("xSpacing")), "dz": float(g.get("zSpacing")), "rgb": np.array(g.find("Color").get("color").split(), float).reshape(-1, 3)}
    return found


def check(path, folder) -> dict:
    d, want = field.read(folder)
    got = read_back(path).get(d["values"]["sha256"])
    if got is None:
        return {"field": d["id"], "ok": False, "why": "the file names no field with these values"}
    vmin, vmax = float(got["say"]["vmin"]), float(got["say"]["vmax"])
    ny, nx = want.shape
    if (got["nx"], got["nz"]) != (nx, ny):
        return {"field": d["id"], "ok": False, "why": f"{got['nx']} x {got['nz']} cells, expected {nx} x {ny}"}
    t = np.linspace(0, 1, cm.LUT_SIZE)
    off, at = cKDTree(cm.colour_at(t)).query(got["rgb"])
    seen = np.where(off > 0.02, np.nan, vmin + t[at] * (vmax - vmin))
    # cell centres from the file, back in the field's frame: y = -z
    k = np.arange(nx * ny)
    x = got["at"][0] + (k % nx + 0.5) * got["dx"]
    y = -(got["at"][2] + (k // nx + 0.5) * got["dz"])
    (x0, y0, z0), (dx, dy) = d["domain"]["origin_m"], d["domain"]["cell_size_m"]
    i, j = (x - x0) / dx - 0.5, (y - y0) / dy - 0.5
    place = float(max(np.abs(i - np.rint(i)).max() * dx, np.abs(j - np.rint(j)).max() * dy, abs(got["at"][1] - z0)))
    i, j = np.rint(i).astype(int), np.rint(j).astype(int)
    if i.min() < 0 or j.min() < 0 or i.max() >= nx or j.max() >= ny:
        return {"field": d["id"], "ok": False, "why": "cells outside the field's rectangle"}
    true = want[j, i].astype(float)
    bound = cm.derive_bound(bits=None, decimals=d["colormap"]["decimals"])["dt_bound"] * (vmax - vmin) + 1e-5
    both = np.isfinite(true) & np.isfinite(seen)
    err = float(np.abs(true - seen)[both].max()) if both.any() else 0.0
    gaps = int((np.isfinite(true) != np.isfinite(seen)).sum())
    return {"field": d["id"], "ok": err <= bound and gaps == 0 and place < 0.01, "cells": nx * ny, "max_error": err, "bound": float(bound), "unit": d["quantity"]["unit"], "gap_mismatches": gaps, "misplaced_m": place}


if __name__ == "__main__":
    rows = [check(sys.argv[1], f) for f in sys.argv[2:]]
    print(json.dumps(rows, indent=1))
    sys.exit(0 if rows and all(r["ok"] for r in rows) else 1)
