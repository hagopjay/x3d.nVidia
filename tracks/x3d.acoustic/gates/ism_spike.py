"""Spike A1: shoebox impulse response by image sources (pyroomacoustics) versus Sabine/Eyring.
Run: python x3d.acoustic/gates/ism_spike.py --out x3d.acoustic/receipts/ism-box-10x8x3.json
"""
import argparse, json, platform, hashlib, time
import numpy as np, pyroomacoustics as pra
from importlib.metadata import version
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from acousticlib import t60 as T

ap = argparse.ArgumentParser(); ap.add_argument("--out"); ap.add_argument("--fs", type=int, default=16000)
a = ap.parse_args()
L = (10.0, 8.0, 3.0); alpha = 0.2
vol, surf = T.box_surfaces(*L, alpha)
ref = {"sabine_s": T.sabine(vol, surf), "eyring_s": T.eyring(vol, surf),
       "axial_floor_ceiling_s": T.axial_t60(L[2], alpha), "axial_x_s": T.axial_t60(L[0], alpha), "axial_y_s": T.axial_t60(L[1], alpha)}
rows = []
for order in (10, 20, 40, 60):
    t0 = time.time()
    room = pra.ShoeBox(L, fs=a.fs, materials=pra.Material(energy_absorption=alpha), max_order=order)
    room.add_source([2.0, 3.0, 1.5]); room.add_microphone([7.0, 5.0, 1.2])
    room.compute_rir(); ir = np.asarray(room.rir[0][0])
    row = {"max_order": order, "len": int(len(ir)), "seconds": round(time.time() - t0, 2)}
    try:
        row.update(T.t60_from_ir(ir, a.fs))
        row["err_vs_eyring_pct"] = round(100 * (row["t60_s"] - ref["eyring_s"]) / ref["eyring_s"], 1)
        row["err_vs_axial_pct"] = round(100 * (row["t60_s"] - ref["axial_floor_ceiling_s"]) / ref["axial_floor_ceiling_s"], 1)
        row["err_vs_sabine_pct"] = round(100 * (row["t60_s"] - ref["sabine_s"]) / ref["sabine_s"], 1)
    except T.InsufficientDynamicRange as e:
        row["refused"] = str(e)
    rows.append(row)
out = {"schema": "loom.receipt/1", "what": "ISM shoebox T60 vs Sabine/Eyring", "room_m": L, "alpha": alpha,
       "fs": a.fs, "reference": ref, "rows": rows,
       "tools": {"pyroomacoustics": version("pyroomacoustics"), "numpy": np.__version__,
                 "python": platform.python_version()}, "host": platform.platform(),
       "script_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest()}
print(json.dumps(out, indent=1))
if a.out: open(a.out, "w").write(json.dumps(out, indent=1))
