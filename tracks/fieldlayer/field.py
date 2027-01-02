"""Write and read a loom.field/1 folder: field.json plus values.f32 (row 0 is the lowest second coordinate; NaN means the producer has no value there)."""
import hashlib, json, pathlib
import numpy as np
from . import colormap as cm

DECIMALS = 3


def stops_sha256() -> str:
    return hashlib.sha256(cm.STOPS.astype("<f8").tobytes()).hexdigest()


def write(folder, values, *, id, producer, quantity, origin, cell, vmin, vmax, frame, up_axis, inputs, seed, tools, extra=None):
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    v = np.asarray(values, dtype="<f4")
    raw = v.tobytes()
    (folder / "values.f32").write_bytes(raw)
    d = {"schema": "loom.field/1", "id": id, "producer": producer, "quantity": quantity,
         "domain": {"kind": "grid2d", "origin_m": list(origin), "cell_size_m": list(cell), "shape": [v.shape[1], v.shape[0]], "frame": frame, "up_axis": up_axis},
         "values": {"encoding": "f32le", "file": "values.f32", "count": int(v.size), "sha256": hashlib.sha256(raw).hexdigest()},
         "range": {"min": float(np.nanmin(v)), "max": float(np.nanmax(v))},
         "colormap": {"stops_sha256": stops_sha256(), "vmin": vmin, "vmax": vmax, "bits": None, "decimals": DECIMALS, "dt_bound": cm.derive_bound(bits=None, decimals=DECIMALS)["dt_bound"]},
         "provenance": {"inputs": inputs, "seed": seed, "tool_versions": tools, **(extra or {})}, "grade": "C"}
    (folder / "field.json").write_text(json.dumps(d, indent=1))
    return d


def read(folder):
    """(descriptor, values as (rows, columns)); refuses a values file that is not the one the descriptor names."""
    folder = pathlib.Path(folder)
    d = json.loads((folder / "field.json").read_text())
    raw = (folder / d["values"]["file"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != d["values"]["sha256"]:
        raise ValueError(f"{folder}: values file does not match its descriptor")
    nx, ny = d["domain"]["shape"]
    return d, np.frombuffer(raw, "<f4").reshape(ny, nx)
