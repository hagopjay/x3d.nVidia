"""X3D behaviour and instancing -> OpenUSD, around x3d.loom's scene converter (formats/usd/x3dusd.py).

    PYTHONPATH=src:<pxr> python -m x3dnv.x3d2usdbehave SCENE.x3d OUT.usda --loom PATH_TO_x3d.loom [--fps 24] [--report R.json]

Three passes:
  1. pre    strip TimeSensor / *Interpolator / ROUTE (loom refuses them) and turn every USE into a placeholder
            Group carrying MetadataString x3d_USE, so loom writes the static scene;
  2. loom   x3dusd.to_usd writes the stage (Y up, metres, one matrix op per Transform, customData x3d_DEF);
  3. post   (a) each USE placeholder gets a child prim "Instance" with an internal reference to the DEF'd prim,
                marked instanceable: USD's own sharing, not a copy;
            (b) each chain TimeSensor.fraction_changed -> Position|OrientationInterpolator.set_fraction ->
                value_changed -> Transform.set_translation|set_rotation|set_scale is baked into time samples of
                that Transform's matrix op: one sample per frame over one cycle (OrientationInterpolator by slerp,
                so the matrices between samples are close to true rotations).

What is not carried, and how it is said (never silently):
  - looping: USD holds the last sample. Each TimeSensor is listed in customLayerData x3d:behaviour with its
    cycleInterval and loop flag, so a runtime (or OmniGraph) can restore it;
  - any ROUTE that is not such a chain (sensors, scripts, events), ScalarInterpolator, ColorInterpolator, and
    TimeSensors with startTime/stopTime: listed in the report's "lost";
  - Transform.center / scaleOrientation on an animated Transform: refused (exit 2).

The OmniGraph mapping of live ROUTEs is documented in docs/STRATEGY-PHASE2.md, not written here.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

BEHAVIOUR = ("TimeSensor", "ROUTE")
ANIMATED_FIELDS = {"translation": "translation", "set_translation": "translation", "rotation": "rotation",
                   "set_rotation": "rotation", "scale": "scale", "set_scale": "scale"}


def _f(s, n=None, default=None):
    if s is None:
        return default
    v = [float(x) for x in s.replace(",", " ").split()]
    return v if n is None else v[:n]


def _is_behaviour(tag):
    return tag in BEHAVIOUR or tag.endswith("Interpolator")


# --------------------------------------------------------------------------- pass 1

def pre(root: ET.Element):
    """Return (static_root, behaviour) where behaviour lists the stripped nodes and ROUTEs, in document order."""
    root = copy.deepcopy(root)
    nodes, routes, uses = {}, [], []
    parents = {c: p for p in root.iter() for c in p}
    n_use = 0
    for e in list(root.iter()):
        if _is_behaviour(e.tag):
            if e.tag == "ROUTE":
                routes.append(dict(e.attrib))
            else:
                nodes[e.get("DEF") or f"_{e.tag}{len(nodes)}"] = (e.tag, dict(e.attrib))
            parents[e].remove(e)
        elif e.get("USE"):
            n_use += 1
            target = e.get("USE")
            ph = ET.Element("Group", {"DEF": f"{target}__use{n_use}"})
            ET.SubElement(ph, "MetadataString", {"name": "x3d_USE", "value": f'"{target}"'})
            p = parents[e]
            p.insert(list(p).index(e), ph)
            p.remove(e)
            uses.append(target)
    return root, {"nodes": nodes, "routes": routes, "uses": uses}


# --------------------------------------------------------------------------- maths

def quat_from_aa(r):
    ax = np.array(r[:3], float)
    n = np.linalg.norm(ax)
    if n < 1e-12:
        return np.array([1.0, 0, 0, 0])
    ax /= n
    h = r[3] / 2
    return np.array([math.cos(h), *(ax * math.sin(h))])          # w x y z


def slerp(q0, q1, t):
    d = float(np.dot(q0, q1))
    if d < 0:
        q1, d = -q1, -d
    if d > 0.9995:
        q = q0 + t * (q1 - q0)
        return q / np.linalg.norm(q)
    th = math.acos(d)
    return (math.sin((1 - t) * th) * q0 + math.sin(t * th) * q1) / math.sin(th)


def rot_m(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def trs(t, q, s):
    """Column-vector 4x4 for X3D T * R * S (center and scaleOrientation are refused when animated)."""
    m = np.eye(4)
    m[:3, :3] = rot_m(q) @ np.diag(s)
    m[:3, 3] = t
    return m


def interp(tag, a, frac):
    keys = _f(a.get("key"), default=[])
    kv = _f(a.get("keyValue"), default=[])
    width = 4 if tag == "OrientationInterpolator" else 3
    vals = [kv[i:i + width] for i in range(0, len(kv), width)]
    if not keys or len(vals) != len(keys):
        raise ValueError(f"{tag}: {len(keys)} keys vs {len(vals)} values")
    if frac <= keys[0]:
        i, u = 0, 0.0
    elif frac >= keys[-1]:
        i, u = len(keys) - 2, 1.0
    else:
        i = max(j for j in range(len(keys) - 1) if keys[j] <= frac)
        span = keys[i + 1] - keys[i]
        u = 0.0 if span == 0 else (frac - keys[i]) / span
    if len(keys) == 1:
        v0 = v1 = vals[0]
    else:
        v0, v1 = vals[i], vals[i + 1]
    if tag == "OrientationInterpolator":
        return ("q", slerp(quat_from_aa(v0), quat_from_aa(v1), u))
    return ("v", np.array(v0) + u * (np.array(v1) - np.array(v0)))


# --------------------------------------------------------------------------- pass 3

def _load_loom(loom: Path):
    spec = importlib.util.spec_from_file_location("x3dusd", Path(loom) / "formats/usd/x3dusd.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def chains(nodes, routes, defs):
    """The bakeable chains: TimeSensor.fraction_changed -> Position|OrientationInterpolator.set_fraction, whose
    value_changed reaches Transform.set_translation|set_rotation|set_scale.

    Returns (fraction_of {interp DEF: TimeSensor DEF}, tracks {Transform DEF: {field: interp DEF}}, used route indices).
    A fraction ROUTE counts as used only when its interpolator drives at least one Transform field."""
    fraction_of, frac_route = {}, {}
    for i, r in enumerate(routes):
        fn, ff, tn, tf = r.get("fromNode"), r.get("fromField"), r.get("toNode"), r.get("toField")
        if nodes.get(fn, ("",))[0] == "TimeSensor" and ff == "fraction_changed" and \
                nodes.get(tn, ("",))[0] in ("PositionInterpolator", "OrientationInterpolator") and \
                tf in ("set_fraction", "fraction"):
            fraction_of[tn] = fn
            frac_route.setdefault(tn, []).append(i)
    tracks, used = {}, set()
    for i, r in enumerate(routes):
        fn, ff, tn, tf = r.get("fromNode"), r.get("fromField"), r.get("toNode"), r.get("toField")
        if fn in fraction_of and ff in ("value_changed", "value") and tf in ANIMATED_FIELDS and \
                defs.get(tn) is not None and defs[tn].tag == "Transform":
            tracks.setdefault(tn, {})[ANIMATED_FIELDS[tf]] = fn
            used.add(i)
            used.update(frac_route[fn])
    driving = {i for f in tracks.values() for i in f.values()}
    fraction_of = {k: v for k, v in fraction_of.items() if k in driving}
    return fraction_of, tracks, used


def _prim_by_def(stage, name):
    for p in stage.Traverse():
        if p.GetCustomDataByKey("x3d_DEF") == name:
            return p
    for p in stage.Traverse():
        if p.GetName() == name:
            return p
    return None


def post(stage, src_root, beh, fps):
    from pxr import Gf, UsdGeom, Vt
    report = {"instances": 0, "animated": [], "lost": [], "timeSensors": []}

    # (a) instancing
    for p in list(stage.Traverse()):
        at = p.GetAttribute("x3d:meta:x3d_USE")
        if not at:
            continue
        target = list(at.Get())[0]
        d = _prim_by_def(stage, target)
        if d is None:
            report["lost"].append({"node": "USE", "DEF": target, "what": "DEF not found in the written stage"})
            continue
        p.RemoveProperty(at.GetName())
        p.SetCustomDataByKey("x3d_USE", target)
        inst = stage.DefinePrim(p.GetPath().AppendChild("Instance"))
        inst.GetReferences().AddInternalReference(d.GetPath())
        inst.SetInstanceable(True)
        report["instances"] += 1

    # (b) behaviour: resolve chains
    nodes, routes = beh["nodes"], beh["routes"]
    defs = {e.get("DEF"): e for e in src_root.iter() if e.get("DEF")}
    fraction_of, tracks, used = chains(nodes, routes, defs)
    for i, r in enumerate(routes):
        if i not in used:
            report["lost"].append({"node": "ROUTE", "what": f"{r.get('fromNode')}.{r.get('fromField')} -> "
                                                            f"{r.get('toNode')}.{r.get('toField')}"})
    for name, (tag, a) in nodes.items():
        if tag == "TimeSensor":
            loop = (a.get("loop", "false").lower() == "true")
            row = {"DEF": name, "cycleInterval": float(a.get("cycleInterval", 1)), "loop": loop}
            if float(a.get("startTime", 0) or 0) or a.get("stopTime") not in (None, "0", "0.0"):
                report["lost"].append({"node": "TimeSensor", "DEF": name, "what": "startTime/stopTime not baked"})
            report["timeSensors"].append(row)
        elif tag not in ("PositionInterpolator", "OrientationInterpolator") or name not in fraction_of:
            report["lost"].append({"node": tag, "DEF": name, "what": "not part of a bakeable chain"})

    if tracks:
        stage.SetTimeCodesPerSecond(fps)
        stage.SetStartTimeCode(0)
        end = 0
        for tdef, fields in tracks.items():
            e = defs[tdef]
            if any(e.get(k) for k in ("center", "scaleOrientation")):
                raise SystemExit(f"Transform {tdef}: center/scaleOrientation with animation: refused")
            prim = _prim_by_def(stage, tdef)
            if prim is None:
                report["lost"].append({"node": "Transform", "DEF": tdef, "what": "not found in the written stage"})
                continue
            t0 = np.array(_f(e.get("translation"), 3, [0, 0, 0]))
            q0 = quat_from_aa(_f(e.get("rotation"), 4, [0, 0, 1, 0]))
            s0 = np.array(_f(e.get("scale"), 3, [1, 1, 1]))
            cyc = max(float(nodes[fraction_of[i]][1].get("cycleInterval", 1)) for i in fields.values())
            frames = max(1, int(round(cyc * fps)))
            end = max(end, frames)
            xf = UsdGeom.Xformable(prim)
            xf.ClearXformOpOrder()
            op = xf.AddTransformOp(UsdGeom.XformOp.PrecisionDouble)
            for f in range(frames + 1):
                t, q, s = t0, q0, s0
                for field, idef in fields.items():
                    ts = fraction_of[idef]
                    c = float(nodes[ts][1].get("cycleInterval", 1))
                    frac = min(1.0, (f / fps) / c)
                    kind, v = interp(nodes[idef][0], nodes[idef][1], frac)
                    if field == "rotation" and kind == "q":
                        q = v
                    elif field == "translation" and kind == "v":
                        t = v
                    elif field == "scale" and kind == "v":
                        s = v
                m = trs(t, q, s)
                op.Set(Gf.Matrix4d(*m.T.flatten().tolist()), f)
            report["animated"].append({"DEF": tdef, "fields": sorted(fields), "frames": frames + 1})
        stage.SetEndTimeCode(end)
    layer = stage.GetRootLayer()
    cld = dict(layer.customLayerData or {})
    cld["x3d:behaviour"] = json.dumps({"timeSensors": report["timeSensors"], "lost": report["lost"]})
    layer.customLayerData = cld
    return report


def convert(src, out, loom, fps=24.0):
    from pxr import Usd
    src, out = Path(src), Path(out)
    root = ET.parse(src).getroot()
    static, beh = pre(root)
    tmp = out.with_suffix(".static.x3d")
    ET.ElementTree(static).write(tmp, encoding="utf-8", xml_declaration=True)
    try:
        _load_loom(loom).to_usd(tmp, out)
    finally:
        tmp.unlink(missing_ok=True)
    stage = Usd.Stage.Open(str(out))
    rep = post(stage, root, beh, fps)
    stage.GetRootLayer().Save()
    return rep


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="x3d2usdbehave", description=__doc__.split("\n")[0])
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--loom", required=True)
    ap.add_argument("--fps", type=float, default=24.0)
    ap.add_argument("--report")
    a = ap.parse_args(argv)
    rep = convert(a.src, a.out, a.loom, a.fps)
    if a.report:
        Path(a.report).write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: rep[k] for k in ("instances", "animated")}), len(rep["lost"]), "lost")


if __name__ == "__main__":
    main()
