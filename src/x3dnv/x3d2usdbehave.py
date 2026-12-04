"""X3D behaviour and instancing -> OpenUSD, around x3d.loom's scene converter (formats/usd/x3dusd.py).

    PYTHONPATH=src:<pxr> python -m x3dnv.x3d2usdbehave SCENE.x3d OUT.usda --loom PATH_TO_x3d.loom [--fps 24] [--report R.json]

Also: ColorInterpolator -> Material diffuseColor / PhysicalMaterial baseColor / *emissiveColor, and
ScalarInterpolator -> transparency, baked onto a UsdShade Material (UsdPreviewSurface) per DEF'd X3D material, bound
to every Shape that uses it (diffuse is mirrored to primvars:displayColor). Colours interpolate in HSV as X_ITE
16.7.0 does (shorter hue path; a grey endpoint borrows the other hue).

Also (2 Dec): DirectionalLight / PointLight / SpotLight -> UsdLux (Scalar/ColorInterpolator -> intensity / color);
HAnimHumanoid -> SkelRoot + Skeleton + SkelAnimation, segments bound rigidly to their joints; ProtoInstance expanded
first by x3dnv.protos (x3d.wgpu's rules). See docs/PHASE3.md.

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
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

BEHAVIOUR = ("TimeSensor", "ROUTE")
MATERIALS = ("Material", "PhysicalMaterial", "UnlitMaterial")
INTERPOLATORS = ("PositionInterpolator", "OrientationInterpolator", "ColorInterpolator", "ScalarInterpolator",
                 "CoordinateInterpolator")
SEQUENCERS = ("BooleanSequencer", "IntegerSequencer")
FRACTION_TARGETS = INTERPOLATORS + SEQUENCERS
VISIBLE_TARGETS = ("Transform", "Group", "Shape", "Switch")
LIGHTS = ("DirectionalLight", "PointLight", "SpotLight")
# X3D light field -> UsdLux input; fields with no UsdLux input are kept as custom x3d:light:<field> attributes
LIGHT_FIELDS = {"intensity": "intensity", "set_intensity": "intensity", "color": "color", "set_color": "color"}
LIGHT_KEPT = ("ambientIntensity", "attenuation", "radius", "beamWidth", "global")
JOINT_TARGETS = ("Transform", "HAnimJoint")
# X3D material field -> UsdPreviewSurface input (colours); transparency is written as opacity = 1 - transparency
MATERIAL_FIELDS = {"diffuseColor": "diffuseColor", "set_diffuseColor": "diffuseColor",
                   "baseColor": "diffuseColor", "set_baseColor": "diffuseColor",
                   "emissiveColor": "emissiveColor", "set_emissiveColor": "emissiveColor",
                   "transparency": "opacity", "set_transparency": "opacity"}
ANIMATED_FIELDS = {"translation": "translation", "set_translation": "translation", "rotation": "rotation",
                   "set_rotation": "rotation", "scale": "scale", "set_scale": "scale"}


def _f(s, n=None, default=None):
    if s is None:
        return default
    v = [float(x) for x in s.replace(",", " ").split()]
    return v if n is None else v[:n]


def _is_behaviour(tag):
    return tag in BEHAVIOUR or tag.endswith(("Interpolator", "Sequencer"))


# --------------------------------------------------------------------------- pass 1

def pre(root: ET.Element):
    """Return (static_root, behaviour) where behaviour lists the stripped nodes and ROUTEs, in document order."""
    from x3dnv import protos
    root = copy.deepcopy(root)
    proto_notes = protos.expand(root)
    src = copy.deepcopy(root)            # the expanded scene, with behaviour: what chains() and post() resolve DEFs in
    humanoids = _hanim_pre(root)
    _geometry_pre(root)
    lights = {}
    parents = {c: p for p in root.iter() for c in p}
    for e in [e for e in root.iter() if e.tag in LIGHTS and not e.get("USE")]:
        name = e.get("DEF") or f"__light{len(lights)}"
        lights[name] = (e.tag, dict(e.attrib))
        g = ET.Element("Group", {"DEF": name})
        p = parents[e]
        p.insert(list(p).index(e), g)
        p.remove(e)
    nodes, routes, uses = {}, [], []
    defs = {e.get("DEF"): e for e in root.iter() if e.get("DEF")}
    res = lambda e: defs.get(e.get("USE"), e) if e.get("USE") else e  # noqa: E731
    # tag every Shape with its material's DEF (through USE), so pass 3 can bind a UsdShade material to its prim
    for shape in [e for e in root.iter() if e.tag == "Shape"]:
        app = next((res(c) for c in shape if c.tag == "Appearance"), None)
        mat = next((res(c) for c in app if c.tag in MATERIALS), None) if app is not None else None
        if mat is not None and mat.get("DEF"):
            ET.SubElement(shape, "MetadataString", {"name": "x3d_material", "value": f'"{mat.get("DEF")}"'})
        geo = next((res(c) for c in shape if c.tag in ("IndexedTriangleSet", "IndexedFaceSet", "TriangleSet")), None)
        crd = next((res(c) for c in geo if c.tag == "Coordinate"), None) if geo is not None else None
        if crd is not None and crd.get("DEF"):
            ET.SubElement(shape, "MetadataString", {"name": "x3d_coord", "value": f'"{crd.get("DEF")}"'})
    parents = {c: p for p in root.iter() for c in p}
    # a USE inside a Shape or Appearance (shared appearance, material, geometry) has no prim of its own in USD:
    # copy the DEF'd node in place; the Shape tag above keeps the link to the shared material
    for e in list(root.iter()):
        if e.get("USE") and parents.get(e) is not None and parents[e].tag in ("Shape", "Appearance") \
                and e.get("USE") in defs:
            c = copy.deepcopy(defs[e.get("USE")])
            c.attrib.pop("DEF", None)
            if e.get("containerField"):
                c.set("containerField", e.get("containerField"))
            p = parents[e]
            p.insert(list(p).index(e), c)
            p.remove(e)
    # Switch -> Group whose children are each wrapped in a Group "<DEF>__choice<i>"; pass 3 shows only whichChoice
    switches = {}
    for sw in [e for e in root.iter() if e.tag == "Switch" and not e.get("USE")]:
        name = sw.get("DEF") or f"__switch{len(switches)}"
        kids = [c for c in sw if not c.tag.startswith("Metadata") and not _is_behaviour(c.tag)]
        switches[name] = (int(float(sw.get("whichChoice", "-1"))), len(kids))
        sw.tag = "Group"
        sw.set("DEF", name)
        sw.attrib.pop("whichChoice", None)
        for i, c in enumerate(kids):
            g = ET.Element("Group", {"DEF": f"{name}__choice{i}"})
            k = list(sw).index(c)
            sw.remove(c)
            g.append(c)
            sw.insert(k, g)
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
    return root, {"nodes": nodes, "routes": routes, "uses": uses, "switches": switches, "lights": lights,
                  "humanoids": humanoids, "protos": proto_notes, "src": src}


def _geometry_pre(root):
    """Geometry the loom scene lane does not write, passed through as Metadata so post() can author it:
      - IndexedLineSet in a Shape -> the Shape becomes a Group "<DEF or LineSet>" with MetadataDouble x3d_lines_points
        and MetadataInteger x3d_lines_index; post() writes a linear BasisCurves.
      - Normal under an IndexedTriangleSet -> MetadataDouble x3d_normals on the Shape; post() writes Mesh normals
        (vertex interpolation when normalPerVertex, else uniform)."""
    parents = {c: p for p in root.iter() for c in p}
    defs = {e.get("DEF"): e for e in root.iter() if e.get("DEF")}
    res = lambda e: defs.get(e.get("USE"), e) if e is not None and e.get("USE") else e  # noqa: E731
    k = 0
    for shape in [e for e in root.iter() if e.tag == "Shape" and not e.get("USE")]:
        ils = next((res(c) for c in shape if c.tag == "IndexedLineSet"), None)
        its = next((res(c) for c in shape if c.tag == "IndexedTriangleSet"), None)
        if ils is not None:
            crd = res(ils.find("Coordinate"))
            if crd is None:
                continue
            k += 1
            g = ET.Element("Group", {"DEF": shape.get("DEF") or f"__lines{k}"})
            ET.SubElement(g, "MetadataDouble", {"name": "x3d_lines_points", "value": crd.get("point", "")})
            ET.SubElement(g, "MetadataInteger", {"name": "x3d_lines_index", "value": ils.get("coordIndex", "")})
            for c in shape:
                if c.tag.startswith("Metadata"):
                    g.append(copy.deepcopy(c))
            p = parents[shape]
            p.insert(list(p).index(shape), g)
            p.remove(shape)
        elif its is not None:
            nrm = res(its.find("Normal"))
            if nrm is not None and nrm.get("vector"):
                ET.SubElement(shape, "MetadataDouble", {"name": "x3d_normals", "value": nrm.get("vector")})
                ET.SubElement(shape, "MetadataBoolean", {"name": "x3d_normalPerVertex",
                                                         "value": its.get("normalPerVertex", "true")})


def _geometry_post(stage, report):
    from pxr import Gf, UsdGeom, Vt
    n_lines = n_norm = 0
    for p in list(stage.Traverse()):
        pts, idx = p.GetAttribute("x3d:meta:x3d_lines_points"), p.GetAttribute("x3d:meta:x3d_lines_index")
        if pts and idx:
            xyz = list(pts.Get())
            counts, flat, run = [], [], []
            for i in list(idx.Get()) + [-1]:
                if i < 0:
                    if len(run) >= 2:
                        counts.append(len(run))
                        flat += run
                    run = []
                else:
                    run.append(int(i))
            c = UsdGeom.BasisCurves.Define(stage, p.GetPath().AppendChild("Lines"))
            c.CreateTypeAttr(UsdGeom.Tokens.linear)
            c.CreatePointsAttr(Vt.Vec3fArray([Gf.Vec3f(*xyz[3 * i:3 * i + 3]) for i in flat]))
            c.CreateCurveVertexCountsAttr(counts)
            c.CreateWidthsAttr([0.01])
            c.GetPrim().SetCustomDataByKey("x3d_node", "IndexedLineSet")
            p.RemoveProperty(pts.GetName())
            p.RemoveProperty(idx.GetName())
            n_lines += 1
        nv = p.GetAttribute("x3d:meta:x3d_normals")
        if nv and p.IsA(UsdGeom.Mesh):
            v = list(nv.Get())
            per_vertex = p.GetAttribute("x3d:meta:x3d_normalPerVertex")
            pv = bool(list(per_vertex.Get())[0]) if per_vertex else True
            m = UsdGeom.Mesh(p)
            m.CreateNormalsAttr(Vt.Vec3fArray([Gf.Vec3f(*v[i:i + 3]) for i in range(0, len(v), 3)]))
            m.SetNormalsInterpolation(UsdGeom.Tokens.vertex if pv else UsdGeom.Tokens.uniform)
            p.RemoveProperty(nv.GetName())
            if per_vertex:
                p.RemoveProperty(per_vertex.GetName())
            n_norm += 1
    report["lines"], report["normals"] = n_lines, n_norm


def _hanim_pre(root):
    """Each HAnimHumanoid -> a Transform (its own translation/rotation/scale) holding one Group per HAnimSegment
    ("<humanoid>__seg<k>"), so loom writes the segment geometry in humanoid space. The joint tree is returned for
    post(), which retypes the Transform as a SkelRoot and binds each segment rigidly to its joint.
    Skin (skinCoord weights), sites and the joints/segments USE lists are not carried and are reported."""
    out = {}
    parents = {c: p for p in root.iter() for c in p}
    for hum in [e for e in root.iter() if e.tag == "HAnimHumanoid" and not e.get("USE")]:
        name = hum.get("DEF") or f"__humanoid{len(out)}"
        joints, segs, lost = [], {}, []

        def joint(j, parent):
            k = len(joints)
            jn = re.sub(r"[^A-Za-z0-9_]", "_", j.get("name") or j.get("DEF") or f"joint{k}")
            path = f"{joints[parent]['path']}/{jn}" if parent is not None else jn
            joints.append({"path": path, "DEF": j.get("DEF"), "parent": parent, "attrib": dict(j.attrib)})
            for c in j:
                if c.tag == "HAnimJoint" and not c.get("USE"):
                    joint(c, k)
                elif c.tag == "HAnimSegment" and not c.get("USE"):
                    g = f"{name}__seg{len(segs)}"
                    segs[g] = (k, [x for x in c if x.tag not in ("Coordinate", "HAnimDisplacer")
                                   and x.get("containerField", "children") == "children"])
                elif c.tag == "HAnimSite" or c.tag.startswith("HAnimDisplacer"):
                    lost.append({"node": c.tag, "DEF": c.get("DEF"), "what": "not carried (rigid joints only)"})

        for c in hum:
            cf = c.get("containerField", "")
            if c.tag == "HAnimJoint" and not c.get("USE") and cf in ("skeleton", ""):
                joint(c, None)
            elif cf in ("skin", "skinCoord", "skinNormal") and not c.get("USE"):
                lost.append({"node": c.tag, "DEF": c.get("DEF"),
                             "what": f"humanoid {cf} not carried (skinning weights: S6 D3)"})
        t = ET.Element("Transform", {"DEF": name})
        for f in ("translation", "rotation", "scale", "center", "scaleOrientation"):
            if hum.get(f):
                t.set(f, hum.get(f))
        for g, (_, kids) in segs.items():
            ge = ET.SubElement(t, "Group", {"DEF": g})
            ge.extend(copy.deepcopy(kids))
        p = parents[hum]
        p.insert(list(p).index(hum), t)
        p.remove(hum)
        out[name] = {"joints": joints, "segments": {g: v[0] for g, v in segs.items()}, "lost": lost}
    return out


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
    width = {"OrientationInterpolator": 4, "ScalarInterpolator": 1}.get(tag, 3)
    if tag == "CoordinateInterpolator" and keys:
        width = len(kv) // len(keys)                    # every key holds the whole point list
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
    if tag == "ColorInterpolator":
        return ("c", hsv_lerp(v0, v1, u))
    if tag == "ScalarInterpolator":
        return ("s", v0[0] + u * (v1[0] - v0[0]))
    return ("v", np.array(v0) + u * (np.array(v1) - np.array(v0)))


def seq_value(tag, a, frac):
    """Boolean/IntegerSequencer: a step function, keyValue[i] for key[i] <= fraction < key[i+1] (first value before
    the first key, last value from the last key on)."""
    keys = _f(a.get("key"), default=[])
    raw = (a.get("keyValue") or "").replace(",", " ").split()
    vals = [w.lower() == "true" for w in raw] if tag == "BooleanSequencer" else [int(float(w)) for w in raw]
    if not keys or len(vals) != len(keys):
        raise ValueError(f"{tag}: {len(keys)} keys vs {len(vals)} values")
    i = max([j for j in range(len(keys)) if keys[j] <= frac] or [0])
    return vals[i]


def rgb_to_hsv(c):
    """X_ITE 16.7.0 Color3.getHSV: h in radians [0, 2 pi), s and v in [0, 1]; grey has h = s = 0."""
    r, g, b = c
    mx, mn = max(c), min(c)
    d = mx - mn
    if mx == 0 or d == 0:
        return [0.0, 0.0, mx]
    if r == mx:
        h = (g - b) / d
    elif g == mx:
        h = 2 + (b - r) / d
    else:
        h = 4 + (r - g) / d
    h *= math.pi / 3
    return [h + 2 * math.pi if h < 0 else h, d / mx, mx]


def hsv_to_rgb(h, s, v):
    s, v = max(s, 0.0), max(v, 0.0)
    if s == 0:
        return [v, v, v]
    h = (h / (math.pi / 3)) % 6
    i = int(math.floor(h))
    f = h - i
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    return [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i]


def hsv_lerp(c0, c1, u):
    """X3D ColorInterpolator interpolates in HSV (X3D Interpolation component). Like X_ITE 16.7.0 Color3.lerp, the hue
    takes the shorter way round, and a grey endpoint borrows the other endpoint's hue."""
    ha, sa, va = rgb_to_hsv(c0)
    hb, sb, vb = rgb_to_hsv(c1)
    if sa == 0:
        ha = hb
    if sb == 0:
        hb = ha
    rng = abs(hb - ha)
    if rng <= math.pi:
        h = ha + u * (hb - ha)
    else:
        step = (2 * math.pi - rng) * u
        h = ha - step if ha < hb else ha + step
        h = h + 2 * math.pi if h < 0 else (h - 2 * math.pi if h > 2 * math.pi else h)
    return hsv_to_rgb(h, sa + u * (sb - sa), va + u * (vb - va))


# --------------------------------------------------------------------------- pass 3

def _load_loom(loom: Path):
    spec = importlib.util.spec_from_file_location("x3dusd", Path(loom) / "formats/usd/x3dusd.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def chains(nodes, routes, defs):
    """The bakeable chains: TimeSensor.fraction_changed -> Position|OrientationInterpolator.set_fraction, whose
    value_changed reaches Transform.set_translation|set_rotation|set_scale.

    Also ColorInterpolator -> Material|PhysicalMaterial|UnlitMaterial colour fields, and ScalarInterpolator ->
    transparency (written as opacity).

    Returns (fraction_of {interp DEF: TimeSensor DEF}, tracks {Transform DEF: {field: interp DEF}}, used route indices,
    mtracks {material DEF: {UsdPreviewSurface input: interp DEF}},
    vtracks {node DEF: ("visible" | "whichChoice", sequencer DEF)}).
    A fraction ROUTE counts as used only when its interpolator drives at least one baked field."""
    fraction_of, frac_route = {}, {}
    for i, r in enumerate(routes):
        fn, ff, tn, tf = r.get("fromNode"), r.get("fromField"), r.get("toNode"), r.get("toField")
        if nodes.get(fn, ("",))[0] == "TimeSensor" and ff == "fraction_changed" and \
                nodes.get(tn, ("",))[0] in FRACTION_TARGETS and tf in ("set_fraction", "fraction"):
            fraction_of[tn] = fn
            frac_route.setdefault(tn, []).append(i)
    # ScalarInterpolator.value_changed -> Interpolator.set_fraction: a time remap (ease curves), followed until stable
    remap = {}
    changed = True
    while changed:
        changed = False
        for i, r in enumerate(routes):
            fn, ff, tn, tf = r.get("fromNode"), r.get("fromField"), r.get("toNode"), r.get("toField")
            if fn in fraction_of and nodes[fn][0] == "ScalarInterpolator" and ff in ("value_changed", "value") and \
                    nodes.get(tn, ("",))[0] in FRACTION_TARGETS and tf in ("set_fraction", "fraction") \
                    and tn not in fraction_of:
                fraction_of[tn], remap[tn] = fraction_of[fn], fn
                frac_route[tn] = frac_route.get(tn, []) + frac_route[fn] + [i]
                changed = True
    tracks, mtracks, vtracks, used = {}, {}, {}, set()
    for i, r in enumerate(routes):
        fn, ff, tn, tf = r.get("fromNode"), r.get("fromField"), r.get("toNode"), r.get("toField")
        if fn not in fraction_of or ff not in ("value_changed", "value") or defs.get(tn) is None:
            continue
        itag, ttag = nodes[fn][0], defs[tn].tag
        if ttag in JOINT_TARGETS and tf in ANIMATED_FIELDS and \
                itag in ("PositionInterpolator", "OrientationInterpolator"):
            tracks.setdefault(tn, {})[ANIMATED_FIELDS[tf]] = fn
        elif ttag in MATERIALS and tf in MATERIAL_FIELDS and \
                (itag == "ColorInterpolator") == (MATERIAL_FIELDS[tf] != "opacity") and \
                itag in ("ColorInterpolator", "ScalarInterpolator"):
            mtracks.setdefault(tn, {})[MATERIAL_FIELDS[tf]] = fn
        elif ttag == "Coordinate" and tf in ("point", "set_point") and itag == "CoordinateInterpolator":
            mtracks.setdefault(tn, {})["points"] = fn
        elif ttag in LIGHTS and tf in LIGHT_FIELDS and \
                itag == ("ColorInterpolator" if LIGHT_FIELDS[tf] == "color" else "ScalarInterpolator"):
            mtracks.setdefault(tn, {})[LIGHT_FIELDS[tf]] = fn
        elif itag == "BooleanSequencer" and tf in ("visible", "set_visible") and ttag in VISIBLE_TARGETS:
            vtracks[tn] = ("visible", fn)
        elif itag == "IntegerSequencer" and tf in ("whichChoice", "set_whichChoice") and ttag == "Switch":
            vtracks[tn] = ("whichChoice", fn)
        else:
            continue
        used.add(i)
        used.update(frac_route[fn])
    driving = {i for f in list(tracks.values()) + list(mtracks.values()) for i in f.values()}
    driving |= {s for _, s in vtracks.values()}
    for k in list(driving):                             # the scalars that remap a driving interpolator's time
        while k in remap:
            k = remap[k]
            driving.add(k)
    fraction_of = {k: v for k, v in fraction_of.items() if k in driving}
    remap = {k: v for k, v in remap.items() if k in driving}
    return fraction_of, tracks, used, mtracks, vtracks, remap


def _prim_by_def(stage, name):
    for p in stage.Traverse():
        if p.GetCustomDataByKey("x3d_DEF") == name:
            return p
    for p in stage.Traverse():
        if p.GetName() == name:
            return p
    return None


def _write_material(stage, mdef, e):
    """UsdShade Material + UsdPreviewSurface for one X3D material node, with its static values (X3D defaults).
    Colours are written as X3D gives them; X3D 4.0 does not declare a colour space for them."""
    from pxr import Gf, Sdf, UsdShade
    from_x3d = lambda k, d: _f(e.get(k), 3, d)  # noqa: E731
    looks = stage.DefinePrim("/World/Looks", "Scope")
    name = re.sub(r"[^A-Za-z0-9_]", "_", mdef)
    name = "_" + name if name[0].isdigit() else name
    mat = UsdShade.Material.Define(stage, looks.GetPath().AppendChild(name))
    mat.GetPrim().SetCustomDataByKey("x3d_node", e.tag)
    mat.GetPrim().SetCustomDataByKey("x3d_DEF", mdef)
    sh = UsdShade.Shader.Define(stage, mat.GetPath().AppendChild("Surface"))
    sh.CreateIdAttr("UsdPreviewSurface")
    if e.tag == "PhysicalMaterial":
        diffuse = from_x3d("baseColor", [1, 1, 1])
        sh.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(float(_f(e.get("metallic"), 1, [1])[0]))
        sh.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(float(_f(e.get("roughness"), 1, [1])[0]))
    elif e.tag == "UnlitMaterial":
        diffuse = [0, 0, 0]
    else:
        diffuse = from_x3d("diffuseColor", [0.8, 0.8, 0.8])
    emissive = from_x3d("emissiveColor", [1, 1, 1] if e.tag == "UnlitMaterial" else [0, 0, 0])
    sh.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*diffuse))
    sh.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*emissive))
    sh.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(1.0 - float(_f(e.get("transparency"), 1, [0])[0]))
    mat.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), "surface")
    return mat, sh


def _write_lights(stage, lights, report):
    """X3D lights -> UsdLux, as a child prim "Light" of the placeholder Group pre() left in the light's place.
    DirectionalLight -> DistantLight; PointLight -> SphereLight (treatAsPoint); SpotLight -> SphereLight
    (treatAsPoint) + ShapingAPI cone angle = cutOffAngle. Both shine down local -Z, so `direction` becomes a rotation
    of -Z onto it, and `location` a translation. intensity and color are written as given: both are unit-free
    multipliers in X3D and UsdLux (UsdLux adds exposure, default 0). on FALSE -> visibility invisible. Fields with no
    UsdLux input (ambientIntensity, attenuation, radius, beamWidth, global) are kept as x3d:light:<field>."""
    from pxr import Gf, Sdf, UsdGeom, UsdLux
    out = {}
    for name, (tag, a) in lights.items():
        holder = _prim_by_def(stage, name)
        if holder is None:
            report["lost"].append({"node": tag, "DEF": name, "what": "light holder not in the stage"})
            continue
        path = holder.GetPath().AppendChild("Light")
        light = UsdLux.DistantLight.Define(stage, path) if tag == "DirectionalLight" else \
            UsdLux.SphereLight.Define(stage, path)
        p = light.GetPrim()
        p.SetCustomDataByKey("x3d_node", tag)
        p.SetCustomDataByKey("x3d_DEF", name)
        holder.SetCustomDataByKey("x3d_node", tag + " holder")
        light.CreateIntensityAttr(float(_f(a.get("intensity"), 1, [1])[0]))
        light.CreateColorAttr(Gf.Vec3f(*_f(a.get("color"), 3, [1, 1, 1])))
        m = Gf.Matrix4d(1)
        if tag != "PointLight":
            d = Gf.Vec3d(*_f(a.get("direction"), 3, [0, 0, -1]))
            if d.GetLength() > 1e-12:
                m.SetRotateOnly(Gf.Rotation(Gf.Vec3d(0, 0, -1), d.GetNormalized()))
        if tag != "DirectionalLight":
            light.CreateTreatAsPointAttr(True)
            m.SetTranslateOnly(Gf.Vec3d(*_f(a.get("location"), 3, [0, 0, 0])))
        if m != Gf.Matrix4d(1):
            UsdGeom.Xformable(p).AddTransformOp(UsdGeom.XformOp.PrecisionDouble).Set(m)
        if tag == "SpotLight":
            cut = float(_f(a.get("cutOffAngle"), 1, [math.pi / 4])[0])
            UsdLux.ShapingAPI.Apply(p).CreateShapingConeAngleAttr(math.degrees(cut))
        if (a.get("on") or "true").lower() == "false":
            UsdGeom.Imageable(p).CreateVisibilityAttr(UsdGeom.Tokens.invisible)
        for f in LIGHT_KEPT:
            if a.get(f) is not None:
                p.CreateAttribute(f"x3d:light:{f}", Sdf.ValueTypeNames.String, custom=True).Set(a.get(f))
        out[name] = light
    report["lights"] = len(out)
    return out


def _joint_local(a, parent_center):
    """UsdSkel local transform of an X3D HAnimJoint, as (translation, quaternion wxyz, scale).

    X3D:   M = T(translation) T(center) R S T(-center), and the joint's frame is its parent's.
    USD:   put each skeleton joint at its X3D centre, W_usd(j) = W_x3d(j) T(center_j). Then the local transform
           is T(-c_parent) M T(c_j) = T(translation + center - c_parent) R S: the centre pivot cancels into a
           translation, which is what SkelAnimation's translations / rotations / scales hold.
    Skinning with bind = W_usd at rest gives W_x3d(t) W_x3d(rest)^-1 p: exactly X3D's rigid segment motion."""
    if a.get("scaleOrientation") and abs(_f(a["scaleOrientation"], 4)[3]) > 1e-12:
        raise SystemExit(f"HAnimJoint {a.get('DEF') or a.get('name')}: scaleOrientation refused")
    c = np.array(_f(a.get("center"), 3, [0, 0, 0]))
    t = np.array(_f(a.get("translation"), 3, [0, 0, 0])) + c - parent_center
    return t, quat_from_aa(_f(a.get("rotation"), 4, [0, 0, 1, 0])), np.array(_f(a.get("scale"), 3, [1, 1, 1]))


def _write_skeletons(stage, humanoids, joint_tracks, nodes, fraction_of, fps, report, fr):
    """Each humanoid: its Transform prim becomes a SkelRoot holding a Skeleton (joints at their X3D centres) and,
    when joints are animated, a SkelAnimation sampled once per frame (rotations by slerp). Every mesh under a
    segment Group is bound rigidly to its joint (one joint index, weight 1). Returns the last time code written."""
    from pxr import Gf, UsdGeom, UsdSkel, Vt
    end = 0
    for name, h in humanoids.items():
        report["lost"] += h["lost"]
        root = _prim_by_def(stage, name)
        if root is None or not h["joints"]:
            report["lost"].append({"node": "HAnimHumanoid", "DEF": name, "what": "no joints or not in the stage"})
            continue
        root.SetTypeName("SkelRoot")
        root.SetCustomDataByKey("x3d_node", "HAnimHumanoid")
        J = h["joints"]
        centers = [np.array(_f(j["attrib"].get("center"), 3, [0, 0, 0])) for j in J]
        pc = lambda k: centers[J[k]["parent"]] if J[k]["parent"] is not None else np.zeros(3)  # noqa: E731
        mat = lambda t, q, s: Gf.Matrix4d(*trs(t, q, s).T.flatten().tolist())  # noqa: E731
        rest = [mat(*_joint_local(j["attrib"], pc(k))) for k, j in enumerate(J)]
        world = []
        for k, j in enumerate(J):
            world.append(rest[k] * world[j["parent"]] if j["parent"] is not None else rest[k])  # Gf: row vectors
        skel = UsdSkel.Skeleton.Define(stage, root.GetPath().AppendChild("Skeleton"))
        tokens = [j["path"] for j in J]
        skel.CreateJointsAttr(tokens)
        skel.CreateJointNamesAttr([j["path"].split("/")[-1] for j in J])
        skel.CreateRestTransformsAttr(Vt.Matrix4dArray(rest))
        skel.CreateBindTransformsAttr(Vt.Matrix4dArray(world))
        sroot_w = UsdGeom.Xformable(root).ComputeLocalToWorldTransform(0).GetInverse()
        for g, k in h["segments"].items():
            sp = _prim_by_def(stage, g)
            if sp is None:
                continue
            sp.SetCustomDataByKey("x3d_node", "HAnimSegment")
            for m in [x for x in stage.Traverse() if x.GetPath().HasPrefix(sp.GetPath()) and x.IsA(UsdGeom.Mesh)]:
                b = UsdSkel.BindingAPI.Apply(m)
                b.CreateSkeletonRel().SetTargets([skel.GetPath()])
                b.CreateJointIndicesPrimvar(True, 1).Set([k])
                b.CreateJointWeightsPrimvar(True, 1).Set([1.0])
                b.CreateGeomBindTransformAttr(UsdGeom.Xformable(m).ComputeLocalToWorldTransform(0) * sroot_w)
        mine = {J.index(j): joint_tracks[j["DEF"]] for j in J if j["DEF"] in joint_tracks}
        if mine:
            stage.SetTimeCodesPerSecond(fps)
            stage.SetStartTimeCode(0)
            anim = UsdSkel.Animation.Define(stage, root.GetPath().AppendChild("Animation"))
            anim.CreateJointsAttr(tokens)
            UsdSkel.BindingAPI.Apply(skel.GetPrim()).CreateAnimationSourceRel().SetTargets([anim.GetPath()])
            cyc = max(float(nodes[fraction_of[i]][1].get("cycleInterval", 1)) for f in mine.values() for i in f.values())
            frames = max(1, int(round(cyc * fps)))
            end = max(end, frames)
            ta, ra, sa = anim.CreateTranslationsAttr(), anim.CreateRotationsAttr(), anim.CreateScalesAttr()
            for f in range(frames + 1):
                T, R, S = [], [], []
                for k, j in enumerate(J):
                    t, q, s = _joint_local(j["attrib"], pc(k))
                    for field, idef in mine.get(k, {}).items():
                        c = float(nodes[fraction_of[idef]][1].get("cycleInterval", 1))
                        kind, v = interp(nodes[idef][0], nodes[idef][1], fr(idef, f))
                        if field == "rotation" and kind == "q":
                            q = v
                        elif field == "translation" and kind == "v":
                            t = np.array(v) + centers[k] - pc(k)
                        elif field == "scale" and kind == "v":
                            s = v
                    T.append(Gf.Vec3f(*map(float, t)))
                    R.append(Gf.Quatf(float(q[0]), Gf.Vec3f(*map(float, q[1:]))))
                    S.append(Gf.Vec3h(*map(float, s)))
                ta.Set(Vt.Vec3fArray(T), f)
                ra.Set(Vt.QuatfArray(R), f)
                sa.Set(Vt.Vec3hArray(S), f)
            for k, fl in mine.items():
                report["animated"].append({"DEF": J[k]["DEF"], "fields": sorted(fl), "frames": frames + 1})
        report.setdefault("humanoids", []).append({"DEF": name, "joints": len(J), "segments": len(h["segments"])})
    return end


def _share_protos(stage, report):
    """PROTO instances -> one USD `class` prim per PROTO plus references (Phase 3 D2).

    The first expanded instance of each PROTO is copied to /X3DProtos/<Name> (specifier class, so it is not drawn),
    with the per-instance DEF prefix taken out of its prim names. Every instance whose prim tree matches then keeps
    only its own root prim spec, a reference to the class, and the attribute / relationship opinions that differ
    from the class (its IS-bound field values, its animation): USD's own sharing. An instance whose differences
    are all on its root prim is also marked instanceable, so identical bodies share one prototype. Instances whose
    tree differs (SFNode field values), or whose body holds references or paths into itself, stay expanded.
    Returns the number of classes written."""
    from pxr import Sdf
    layer = stage.GetRootLayer()
    roots = []
    for p in stage.Traverse():
        a = p.GetAttribute("x3d:meta:x3d_ProtoPrefix")
        if a and p.GetAttribute("x3d:meta:x3d_ProtoInstance"):
            roots.append((list(p.GetAttribute("x3d:meta:x3d_ProtoInstance").Get())[0], list(a.Get())[0], p.GetPath()))
    for _, _, path in roots:
        layer.GetPrimAtPath(path).RemoveProperty(layer.GetPropertyAtPath(path.AppendProperty("x3d:meta:x3d_ProtoPrefix")))
    paths = [r[2] for r in roots]
    roots = [r for r in roots if not any(r[2] != q and r[2].HasPrefix(q) for q in paths)]   # outermost only

    def snap(path, prefix):
        prims, props, ok = {}, {}, True
        top = layer.GetPrimAtPath(path)

        def walk(spec, rel):
            nonlocal ok
            prims[rel] = spec.typeName
            if spec.referenceList.prependedItems or spec.referenceList.explicitItems:
                ok = False
            for pr in spec.properties:
                if isinstance(pr, Sdf.AttributeSpec):
                    ts = layer.ListTimeSamplesForPath(pr.path)
                    v = ("a", pr.typeName, pr.variability, pr.custom, pr.default,
                         [(t, layer.QueryTimeSample(pr.path, t)) for t in ts])
                    key = repr((v[4], v[5]))
                else:
                    tg = list(pr.targetPathList.GetAddedOrExplicitItems())
                    if any(t.HasPrefix(path) for t in tg):
                        ok = False
                    v = ("r", pr.custom, tg)
                    key = repr(tg)
                props[(rel, pr.name)] = (key, v)
            for c in spec.nameChildren:
                walk(c, f"{rel}/{c.name.replace(prefix, '', 1)}")
        walk(top, "")
        return prims, props, ok

    groups = {}
    for name, prefix, path in roots:
        groups.setdefault(name, []).append((prefix, path))
    made = 0
    for name, members in groups.items():
        snaps = [snap(path, prefix) for prefix, path in members]
        if not snaps[0][2]:
            continue
        cls_prims, cls_props, _ = snaps[0]
        top = Sdf.CreatePrimInLayer(layer, "/X3DProtos")
        top.specifier = Sdf.SpecifierClass
        cpath = Sdf.Path("/X3DProtos").AppendChild(re.sub(r"[^A-Za-z0-9_]", "_", name))
        if layer.GetPrimAtPath(cpath):
            continue
        Sdf.CopySpec(layer, members[0][1], layer, cpath)
        cspec = layer.GetPrimAtPath(cpath)
        cspec.specifier = Sdf.SpecifierClass
        pre0 = members[0][0]

        def clean(spec):
            for c in list(spec.nameChildren):
                clean(c)
                if pre0 in c.name:
                    c.name = c.name.replace(pre0, "", 1)
            d = spec.customData.get("x3d_DEF")
            if d:
                spec.SetInfo("customData", dict(spec.customData, x3d_DEF=d.replace(pre0, "", 1)))
        clean(cspec)
        made += 1
        shared = 0
        for (prefix, path), (prims, props, ok) in zip(members, snaps):
            if not ok or prims != cls_prims or any(k not in props for k in cls_props):   # extra props are overrides
                continue
            diff = {k: v for k, (key, v) in props.items() if k not in cls_props or cls_props[k][0] != key}
            spec = layer.GetPrimAtPath(path)
            for c in list(spec.nameChildren):
                del spec.nameChildren[c.name]
            for pr in list(spec.properties):
                spec.RemoveProperty(pr)
            spec.referenceList.Prepend(Sdf.Reference(primPath=cpath))
            for (rel, pname), v in diff.items():
                ps = Sdf.CreatePrimInLayer(layer, path.AppendPath(rel.lstrip("/")) if rel else path)
                if v[0] == "a":
                    at = Sdf.AttributeSpec(ps, pname, v[1], v[2], v[3])
                    if v[4] is not None:
                        at.default = v[4]
                    for t, x in v[5]:
                        layer.SetTimeSample(at.path, t, x)
                else:
                    r = Sdf.RelationshipSpec(ps, pname, v[1])
                    r.targetPathList.explicitItems = v[2]
            if all(rel == "" for rel, _ in diff):
                spec.instanceable = True
                shared += 1
        report.setdefault("proto_sharing", []).append({"name": name, "instances": len(members),
                                                       "instanceable": shared})
    return made


def post(stage, src_root, beh, fps):
    from pxr import Gf, Sdf, UsdGeom, UsdShade, Vt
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

    # (a2) materials: a UsdShade Material with a UsdPreviewSurface per DEF'd X3D material, bound to its Shapes
    defs = {e.get("DEF"): e for e in beh.get("src", src_root).iter() if e.get("DEF")}
    report["lost"] += beh.get("protos", {}).get("problems", [])
    report["protos"] = len(beh.get("protos", {}).get("instances", []))
    lights = _write_lights(stage, beh.get("lights", {}), report)
    shaders, bound = {}, {}
    for p in list(stage.Traverse()):
        at = p.GetAttribute("x3d:meta:x3d_material")
        if not at:
            continue
        mdef = list(at.Get())[0]
        p.RemoveProperty(at.GetName())
        p.SetCustomDataByKey("x3d_material", mdef)
        if mdef not in shaders and defs.get(mdef) is not None:
            shaders[mdef] = _write_material(stage, mdef, defs[mdef])
        if mdef in shaders:
            UsdShade.MaterialBindingAPI.Apply(p).Bind(shaders[mdef][0])
            bound.setdefault(mdef, []).append(p)
    report["materials"] = len(shaders)
    meshes_of = {}
    for p in list(stage.Traverse()):
        at = p.GetAttribute("x3d:meta:x3d_coord")
        if at:
            cdef = list(at.Get())[0]
            p.RemoveProperty(at.GetName())
            p.SetCustomDataByKey("x3d_coord", cdef)
            meshes_of.setdefault(cdef, []).append(p)

    # (b) behaviour: resolve chains
    nodes, routes = beh["nodes"], beh["routes"]
    fraction_of, tracks, used, mtracks, vtracks, remap = chains(nodes, routes, defs)

    def fr(idef, f):
        """The fraction an interpolator sees at frame f: its TimeSensor's, through any ScalarInterpolator remaps."""
        u = min(1.0, (f / fps) / float(nodes[fraction_of[idef]][1].get("cycleInterval", 1)))
        if idef in remap:
            u = float(interp("ScalarInterpolator", nodes[remap[idef]][1], fr(remap[idef], f))[1])
        return u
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
        elif tag not in FRACTION_TARGETS or name not in fraction_of:
            report["lost"].append({"node": tag, "DEF": name, "what": "not part of a bakeable chain"})

    end = 0
    # static visibility: X3D visible FALSE, and each Switch's whichChoice
    vis = lambda p, on, f=None: UsdGeom.Imageable(p).CreateVisibilityAttr().Set(  # noqa: E731
        UsdGeom.Tokens.inherited if on else UsdGeom.Tokens.invisible, *([] if f is None else [f]))
    for e in src_root.iter():
        if e.get("DEF") and (e.get("visible") or "").lower() == "false" and e.tag in VISIBLE_TARGETS:
            p = _prim_by_def(stage, e.get("DEF"))
            if p is not None:
                vis(p, False)
    choice = {}
    for sw, (wc, n) in beh["switches"].items():
        choice[sw] = [_prim_by_def(stage, f"{sw}__choice{i}") for i in range(n)]
        for i, p in enumerate(choice[sw]):
            if p is not None:
                p.SetCustomDataByKey("x3d_node", "Switch choice")
                vis(p, i == wc)
    report["switches"] = len(choice)

    if tracks or mtracks or vtracks:
        stage.SetTimeCodesPerSecond(fps)
        stage.SetStartTimeCode(0)
    for mdef, fields in mtracks.items():
        if "points" in fields:
            idef = fields["points"]
            ms = meshes_of.get(mdef, [])
            if not ms:
                report["lost"].append({"node": "Coordinate", "DEF": mdef, "what": "animated points on no converted mesh"})
                continue
            frames = max(1, int(round(float(nodes[fraction_of[idef]][1].get("cycleInterval", 1)) * fps)))
            end = max(end, frames)
            for f in range(frames + 1):
                v = np.asarray(interp(nodes[idef][0], nodes[idef][1], fr(idef, f))[1], float).reshape(-1, 3)
                pts = Vt.Vec3fArray([Gf.Vec3f(*map(float, q)) for q in v])
                for m in ms:
                    UsdGeom.Mesh(m).GetPointsAttr().Set(pts, f)
            report["animated"].append({"DEF": mdef, "fields": ["points"], "frames": frames + 1})
            continue
        if mdef in lights:
            cyc = max(float(nodes[fraction_of[i]][1].get("cycleInterval", 1)) for i in fields.values())
            frames = max(1, int(round(cyc * fps)))
            end = max(end, frames)
            for inp, idef in fields.items():
                c = float(nodes[fraction_of[idef]][1].get("cycleInterval", 1))
                a = lights[mdef].GetColorAttr() if inp == "color" else lights[mdef].GetIntensityAttr()
                for f in range(frames + 1):
                    _, v = interp(nodes[idef][0], nodes[idef][1], fr(idef, f))
                    a.Set(Gf.Vec3f(*[float(x) for x in v]) if inp == "color" else float(v), f)
            report["animated"].append({"DEF": mdef, "fields": sorted(fields), "frames": frames + 1})
            continue
        if mdef not in shaders:
            report["lost"].append({"node": defs[mdef].tag, "DEF": mdef,
                                   "what": "animated material on no converted Shape"})
            continue
        shader = shaders[mdef][1]
        cyc = max(float(nodes[fraction_of[i]][1].get("cycleInterval", 1)) for i in fields.values())
        frames = max(1, int(round(cyc * fps)))
        end = max(end, frames)
        for inp, idef in fields.items():
            c = float(nodes[fraction_of[idef]][1].get("cycleInterval", 1))
            colour = inp != "opacity"
            a = shader.GetInput(inp) or shader.CreateInput(
                inp, Sdf.ValueTypeNames.Color3f if colour else Sdf.ValueTypeNames.Float)
            dc = [UsdGeom.Gprim(p).GetDisplayColorAttr() for p in bound.get(mdef, [])] \
                if inp == "diffuseColor" else []
            for f in range(frames + 1):
                kind, v = interp(nodes[idef][0], nodes[idef][1], fr(idef, f))
                if colour:
                    a.Set(Gf.Vec3f(*[float(x) for x in v]), f)
                    for d in dc:
                        d.Set(Vt.Vec3fArray([Gf.Vec3f(*[float(x) for x in v])]), f)
                else:
                    a.Set(float(1.0 - v), f)      # X3D transparency -> USD opacity
        report["animated"].append({"DEF": mdef, "fields": sorted(fields), "frames": frames + 1})

    joint_tracks = {k: v for k, v in tracks.items() if defs[k].tag == "HAnimJoint"}
    tracks = {k: v for k, v in tracks.items() if k not in joint_tracks}
    end = max(end, _write_skeletons(stage, beh.get("humanoids", {}), joint_tracks, nodes, fraction_of, fps, report, fr))
    if tracks:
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
                    frac = fr(idef, f)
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
    for tdef, (kind, sdef) in vtracks.items():
        c = float(nodes[fraction_of[sdef]][1].get("cycleInterval", 1))
        frames = max(1, int(round(c * fps)))
        end = max(end, frames)
        targets = [_prim_by_def(stage, tdef)] if kind == "visible" else choice.get(tdef, [])
        if not targets or any(p is None for p in targets):
            report["lost"].append({"node": defs[tdef].tag, "DEF": tdef, "what": f"{kind} target not in the stage"})
            continue
        for f in range(frames + 1):
            v = seq_value(nodes[sdef][0], nodes[sdef][1], fr(sdef, f))
            for i, p in enumerate(targets):
                vis(p, bool(v) if kind == "visible" else i == v, f)
        report["animated"].append({"DEF": tdef, "fields": [kind], "frames": frames + 1})
    if tracks or mtracks or vtracks or joint_tracks:
        stage.SetEndTimeCode(end)
    _geometry_post(stage, report)
    report["proto_classes"] = _share_protos(stage, report)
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
