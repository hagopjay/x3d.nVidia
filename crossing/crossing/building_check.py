"""The referee for proof 2: the architect's IFC file against what Omniverse weighed and dropped, and one sum an engineer would do."""
from __future__ import annotations
import json
import os
import re
import numpy as np
from .ifc import density


def main(ifc, x3d, outdir, result, rules=None):
    import ifcopenshell
    import ifcopenshell.util.element as ue
    m = ifcopenshell.open(ifc); px = json.load(open(os.path.join(outdir, "physx.json"))); con = json.load(open(os.path.join(outdir, "contacts.json"))); key = lambda n: re.sub(r"[^A-Za-z0-9]+", "_", n).strip("_"); row, kg = {}, {}; seen = set()
    for e in m.by_type("IfcElement"):
        if e.is_a("IfcOpeningElement"): continue
        n = key(e.Name); n = n if n not in seen else f"{n}_{len(seen)}"; seen.add(n); v = (ue.get_psets(e).get("BaseQuantities") or {}).get("NetVolume"); mat = getattr(ue.get_material(e), "Name", None); kg[n] = (e, v, mat, v * density(mat) if v else None)
    both = [n for n in kg if n in px["mass"] and kg[n][3]]; row["elements"] = len(kg); row["weighed_against_the_files_own_volumes"] = len(both); row["worst_weight_error"] = max(abs(px["mass"][n] / kg[n][3] - 1) for n in both); row["total_t"] = sum(px["mass"].values()) / 1000
    if rules:
        ids = json.load(open(rules)); ids = next(v["ifc"] for k, v in ids.items() if k.endswith("building.usdc")); row["ids_kept"] = sum(e.GlobalId in ids and ids[e.GlobalId]["class"] == e.is_a() and ids[e.GlobalId]["label"] == [e.is_a()] and ids[e.GlobalId]["material"] == (mat or "") for e, _, mat, _ in kg.values())
    N = {i: set() for i in range(len(con["names"]))}; todo = list(con["held"]); ok = set(todo)
    for a, b, _ in con["pairs"]: N[a].add(b); N[b].add(a)
    while todo:
        for j in N[todo.pop()] - ok: ok.add(j); todo.append(j)
    loose = sorted(con["names"][i] for i in N if i not in ok); fell = sorted(n for n, d in px["moved_m"].items() if d > .01); row |= {"unsupported_by_contact": loose, "moved_in_omniverse": fell, "same": loose == fell, "worst_shift_of_the_rest_mm": 1000 * max(d for n, d in px["moved_m"].items() if n not in fell)}
    # the sum an engineer would do once weights exist: the roof on its timber beams, for the material the file declares
    roof = sum(px["mass"][n] for n in kg if n.startswith("Roof_light")); beams = [n for n in kg if n.startswith("Portal_beam")]; span, b, h, share = 12.0, .24, .40, 1 / 4; w = roof * 9.81 * share / span + 460 * 9.81 * b * h; M = w * span ** 2 / 8; sig = M / (b * h * h / 6); sag = 5 * w * span ** 4 / 384 / 12.6e9 / (b * h ** 3 / 12)
    row["roof"] = {"declared_material": kg["Roof_light_0"][2], "weight_t": roof / 1000, "beam": "GL28h 240 x 400 mm, 12 m, inner beam carries a quarter", "bending_MPa": sig / 1e6, "characteristic_strength_MPa": 28.0, "sag_mm": 1000 * sag, "span_over_sag": span / sag}
    heavy = [n for n in ("Mezzanine_stair",) if n in kg]; row["stair_t"] = {n: px["mass"][n] / 1000 for n in heavy}
    json.dump(row, open(result, "w"), indent=1); print(json.dumps(row, indent=1)); return row
