"""The Gobbler GT in the wind as one X3D file: five shapes, pressure on the skin, moving air, and a slice you drag through the flow.

Reads the solver folder (flow.py) and writes the scene plus, beside it, the numbers the scene claims to show (fields/*.npz, for witness.py).
Run: python make_tunnel_scene.py --run DIR --fields fields --out ../../scenes/nvidia/wind-tunnel.x3d
"""
import argparse, base64, hashlib, io, json, pathlib, sys
import numpy as np
from PIL import Image
from xml.sax.saxutils import quoteattr

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from fieldlayer import colormap as cm
from flow import Flow, vertex_normals, checks

SHAPES = ["road car", "open top", "no wing", "air brake", "long tail"]
# pressure: suction violet to cyan, still air pale, push amber to red. Speed: stopped air violet, slow blue, wind speed pale, fast amber to red.
CP, CP_RANGE = np.array([[0, .30, .10, .62], [.2, .13, .26, .82], [.4, .12, .62, .88], [.6, .90, .93, .92], [.75, .98, .76, .30], [.88, .95, .38, .14], [1, .70, .04, .12]]), (-1.5, 1.0)
SPEED, SPEED_RANGE = np.array([[0, .36, .08, .55], [.2, .18, .18, .78], [.42, .10, .55, .85], [.667, .84, .95, .92], [.78, .99, .80, .32], [.9, .98, .46, .14], [1, .84, .08, .12]]), (0.0, 1.5)
PLANES = np.round(np.linspace(2.6, -4.8, 38), 3)                 # slice positions, car frame x
SLICE_Y, SLICE_Z = 2.4, 2.2
PERIOD = 1.5                                                     # metres of undisturbed wind between two pulses of smoke


def nums(a, d=3):
    s = np.char.mod(f"%.{d}f", np.asarray(a, float).reshape(-1))
    s = np.char.rstrip(np.char.rstrip(s, "0"), ".")
    s = np.where(s == "-0", "0", s)
    return " ".join(s.tolist())


to_x3d = lambda p: np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1)   # (x, y, z) Z up -> (x, z, -y) Y up


def viewpoint(name, title, eye, at, fov=0.72):
    """A Viewpoint at `eye` looking at `at`, level with the horizon."""
    f = np.subtract(at, eye).astype(float); f /= np.linalg.norm(f)
    r_ = np.cross(f, [0, 1, 0]); r_ /= np.linalg.norm(r_); u = np.cross(r_, f)
    m = np.stack([r_, u, -f], 1)
    a = np.arccos(np.clip((np.trace(m) - 1) / 2, -1, 1))
    k = np.array([m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1]]) / max(2 * np.sin(a), 1e-9)
    k = k if np.linalg.norm(k) > 0.5 else np.array([1.0, 0, 0])
    return f'<Viewpoint DEF="{name}" description="{title}" position="{nums(eye)}" orientation="{nums([*k, a], 5)}" centerOfRotation="{nums(at)}" fieldOfView="{fov}"/>'


def png(a, mode):
    b = io.BytesIO()
    Image.fromarray(a, mode).save(b, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


RAMP = 256


def ramp_coordinate(v, rng):
    """(n, 2) texture coordinates: the value's place among the texel centres of a RAMP-wide picture."""
    t = (np.clip(v, *rng) - rng[0]) / (rng[1] - rng[0])
    return np.stack([(0.5 + t * (RAMP - 1)) / RAMP, np.full(len(t), 0.5)], -1)


def ramp_value(s, rng):
    return rng[0] + (np.asarray(s, float) * RAMP - 0.5) / (RAMP - 1) * (rng[1] - rng[0])


def ramp_picture(stops):
    return np.repeat(np.rint(cm.colour_at(np.linspace(0, 1, RAMP), stops) * 255).astype(np.uint8)[None], 2, 0)


def encode8(v, rng, stops):
    return cm.encode(np.clip(v, *rng), *rng, stops=stops, bits=8)[0]


def thin_path(p, tol=0.006, gap=36):
    """Keep the points needed to stay within tol metres, and at least one every `gap` steps."""
    keep, i, n = [0], 0, len(p)
    while i < n - 1:
        j, lo = min(i + gap, n - 1), i + 1
        while j > lo:
            k = np.arange(i + 1, j)
            d = p[j] - p[i]
            t = (k - i)[:, None] / (j - i)
            if np.abs(p[k] - (p[i] + t * d)).max() <= tol:
                break
            j = i + max(1, (j - i) * 2 // 3)
        keep.append(j); i = j
    return np.array(keep)


def tubes(w, lines, step, r=0.0075):
    """Three-sided tubes. Texture s = travel time in periods, t = local speed: one picture then holds both the smoke pulse and the colour map."""
    P, T, I, n0 = [], [], [], 0
    rng = np.random.default_rng(4)
    for p, k in lines:
        if len(p) < 12:
            continue
        keep = thin_path(p)
        q = p[keep]
        d = np.gradient(q, axis=0); d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        a = np.cross(d, [0, 0, 1.0]); bad = np.linalg.norm(a, axis=1) < 0.05; a[bad] = [0, 1, 0]
        a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(d, a)
        speed = np.linalg.norm(np.stack([w.at(w.vel[..., c], q) for c in range(3)], -1), axis=1)
        s = k[keep] * step / PERIOD + rng.random()
        v = np.clip(speed / SPEED_RANGE[1], 0.004, 0.996)
        for j in range(3):
            an = 2 * np.pi * j / 3
            P.append(q + r * (np.cos(an) * a + np.sin(an) * b)); T.append(np.stack([s, v], 1))
        m = len(q)
        for j in range(3):
            A, B = n0 + j * m + np.arange(m), n0 + (j + 1) % 3 * m + np.arange(m)
            I.append(np.stack([A, B], 1).reshape(-1)); I.append([-1])
        n0 += 3 * m
    return np.concatenate(P), np.concatenate(T), np.concatenate(I)


def seeds():
    y, z = np.meshgrid(np.linspace(-1.2, 1.2, 13), [0.07, 0.22, 0.38, 0.55, 0.72, 0.88, 1.02, 1.16, 1.32])
    ahead = np.stack([np.full(y.size, 3.7), y.ravel(), z.ravel()], 1)
    rng = np.random.default_rng(1)
    ahead[:, 1:] += rng.normal(0, 0.018, (len(ahead), 2)); ahead[:, 2] = np.maximum(ahead[:, 2], 0.05)
    y, z = np.meshgrid([-0.7, -0.42, -0.14, 0.14, 0.42, 0.7], [0.3, 0.5, 0.7])
    behind = np.stack([np.full(y.size, -2.5), y.ravel(), z.ravel()], 1)
    return ahead, behind


def label(t, size, at, colour="0.92 0.94 0.95", just="MIDDLE", face="0 0 0 0", d=""):
    return (f'<Transform translation="{at}" rotation="{face}"><Shape><Appearance><UnlitMaterial emissiveColor="{colour}"/></Appearance><Text {d} string={quoteattr(" ".join(chr(34) + x + chr(34) for x in t))} solid="false">'
            f'<FontStyle family=\'"SANS"\' size="{size}" justify=\'"{just}" "MIDDLE"\'/></Text></Shape></Transform>')


SCRIPT = '''ecmascript:
var shape = 0, t0 = [0, 0], t1 = [0, 0], now = [0, 0], col = 0;
function clamp (v, a, b) { return Math .max (a, Math .min (b, v)); }
function initialize () { apply (); }
function apply ()
{
   colour_fraction = shape / 4;
   stream_changed = show [1] ? shape : -1;
   slice_changed = show [2] ? shape * COLUMNS + col : -1;
   look_changed = show [0] ? 0 : 1;
   canopy_changed = shape == 1 ? -1 : 0;
   wing_changed = shape == 2 ? -1 : 0;
   number_changed = shape;
   rail_changed = show [2] ? 0 : -1;
}
function set_shape (v)
{
   if (v < 0 || v > 4) return;
   shape = v; t0 = [now [0], now [1]]; t1 = [v == 4 ? 1 : 0, v == 3 ? 1 : 0];
   start = Date .now () / 1000; apply ();
}
function morph (f)
{
   var e = f * f * (3 - 2 * f);
   now = [t0 [0] + (t1 [0] - t0 [0]) * e, t0 [1] + (t1 [1] - t0 [1]) * e];
   tail_fraction = now [0]; flap_fraction = now [1];
}
function set_show (v) { show = v; apply (); }
function set_handle (p)
{
   col = clamp (Math .round ((FIRST - p .x) / PITCH), 0, COLUMNS - 1);
   if (show [2]) slice_changed = shape * COLUMNS + col;
}
'''
SCRIPT += "".join(f"function s{i} (v) {{ if (v) set_shape ({i}); }}\n" for i in range(5))
SCRIPT += "".join(f"function l{i} (v) {{ if (v) {{ show [{i}] = ! show [{i}]; apply (); }} }}\n" for i in range(3))


def unsure(receipt):
    """Shapes whose change the two grids do not settle (receipts.py); the scenes say so beside the number."""
    return {k for k, v in json.loads(receipt.read_text())["against_road_car_percent"].items() if v["verdict"] == "cannot tell"} if receipt else set()


def build(run, fields_dir, doubt=()):
    m = np.load(run / "mesh.npz")
    part, F = m["part"], m["f"]
    for q in (np.round(m["v"], 3), np.round(m["v_tail"], 3)):                              # drop slivers with no area
        F = F[np.linalg.norm(np.cross(q[F[:, 1]] - q[F[:, 0]], q[F[:, 2]] - q[F[:, 0]]), axis=1) > 1e-7]
    flows = {k: Flow(run, k) for k in SHAPES}
    verts = {k: m["v_tail"] if k == "long tail" else m["v_brake"] if k == "air brake" else m["v"] for k in SHAPES}
    # ---- pressure on the skin
    cp, beyond = {}, {}
    for k in SHAPES:
        raw = flows[k].on_surface(verts[k], vertex_normals(verts[k], F))[part <= 2]
        beyond[k] = {"lowest_cp": float(raw.min()), "highest_cp": float(raw.max()), "clipped_share": float(((raw < CP_RANGE[0]) | (raw > CP_RANGE[1])).mean())}
        cp[k] = np.clip(flows[k].on_surface(verts[k], vertex_normals(verts[k], F)), *CP_RANGE).astype(np.float32)
    fields_dir.mkdir(parents=True, exist_ok=True)
    groups, colourers = {}, []
    for g, name in ((0, "Body"), (1, "Canopy"), (2, "Wing")):
        ids = np.where(part == g)[0]; back = np.full(len(part), -1); back[ids] = np.arange(len(ids))
        tri = back[F[(part[F] == g).all(1)]]
        # the value itself rides in the texture coordinate and a one-row picture of the colour map turns it into colour,
        # so a graphics card blends pressures between vertices, not colours, and the number can be read straight back
        keys = np.stack([ramp_coordinate(cp[k][ids], CP_RANGE) for k in SHAPES])
        colourers.append(f'<CoordinateInterpolator2D DEF="{name}Pressure" key="0 0.25 0.5 0.75 1" keyValue="{nums(keys, 4)}"/>')
        rest = m["v"][ids]
        start = keys[0]
        point = to_x3d(rest)
        if g == 2:
            point = point - [-2.02, 1.045, 0]                # the wing turns about its own pivot
        coord = f'<Coordinate DEF="{name}Points" point="{nums(point)}"/>'
        its = lambda c, colour: f'<IndexedTriangleSet solid="false" index="{" ".join(map(str, tri.ravel()))}">{c}{colour}</IndexedTriangleSet>'
        paint = {"Body": '<PhysicalMaterial baseColor="0.05 0.16 0.15" metallic="0.6" roughness="0.28"/>', "Canopy": '<PhysicalMaterial baseColor="0.16 0.2 0.22" metallic="0.1" roughness="0.08" transparency="0.55"/>',
                 "Wing": '<PhysicalMaterial baseColor="0.03 0.03 0.035" metallic="0.2" roughness="0.4"/>'}[name]
        groups[name] = (f'<Switch DEF="{name}Look" whichChoice="0"><Shape><Appearance><Material diffuseColor="1 1 1" ambientIntensity="0.62" specularColor="0.08 0.08 0.08" shininess="0.3"/>' + ('<ImageTexture DEF="PressureMap" repeatS="false" repeatT="false" url=\'"' + png(ramp_picture(CP), "RGB") + '"\'/>' if g == 0 else '<ImageTexture USE="PressureMap"/>') + '</Appearance>'
                        + its(coord, f'<TextureCoordinate DEF="{name}Values" point="{nums(start, 4)}"/>') + f'</Shape><Shape><Appearance>{paint}</Appearance>' + its(f'<Coordinate USE="{name}Points"/>', "") + '</Shape></Switch>')
        if g < 2:
            colourers.append(f'<CoordinateInterpolator DEF="{name}Tail" key="0 1" keyValue="{nums(point)} {nums(to_x3d(m["v_tail"][ids]))}"/>')
    plain = ""
    for g, mat in ((3, '<Material diffuseColor="0.07 0.07 0.075" ambientIntensity="0.4" specularColor="0.25 0.25 0.25"/>'), (4, '<Material diffuseColor="0.2 0.13 0.1" ambientIntensity="0.4"/>')):
        ids = np.where(part == g)[0]; back = np.full(len(part), -1); back[ids] = np.arange(len(ids))
        tri = back[F[(part[F] == g).all(1)]]
        plain += f'<Shape><Appearance>{mat}</Appearance><IndexedTriangleSet solid="false" index="{" ".join(map(str, tri.ravel()))}"><Coordinate point="{nums(to_x3d(m["v"][ids]))}"/></IndexedTriangleSet></Shape>'
    # ---- moving air
    u = (np.arange(128) + 0.5) / 128
    alpha = np.where(u < 0.94, 0.10 + 0.90 * np.clip((u - 0.25) / 0.69, 0, 1) ** 2.2, 1 - 0.9 * (u - 0.94) / 0.06)
    ramp = encode8((np.arange(64) + 0.5) / 64 * SPEED_RANGE[1], SPEED_RANGE, SPEED)
    smoke = np.zeros((64, 128, 4), np.uint8); smoke[..., :3] = ramp[::-1, None]; smoke[..., 3] = np.rint(alpha * 255)
    streams, ahead_behind = [], seeds()
    step = 0.02
    stream_points = 0
    for k in SHAPES:
        lines = flows[k].trace(ahead_behind[0], step, 520, 0) + flows[k].trace(ahead_behind[1], step, 420, 160)
        p, t, i = tubes(flows[k], lines, step)
        stream_points += len(p)
        streams.append(f'<Shape DEF="Air{SHAPES.index(k)}"><Appearance><UnlitMaterial/><ImageTexture {"DEF" if not streams else "USE"}="Smoke"' + (f' url=\'"{png(smoke, "RGBA")}"\' repeatT="false"/>' if not streams else "/>")
                       + ('<TextureTransform DEF="SmokeMove"/>' if not streams else '<TextureTransform USE="SmokeMove"/>')
                       + f'</Appearance><IndexedTriangleStripSet solid="false" normalPerVertex="true" index="{" ".join(map(str, i.tolist()))}"><TextureCoordinate point="{nums(t)}"/><Coordinate point="{nums(to_x3d(p))}"/></IndexedTriangleStripSet></Shape>')
    # ---- slices
    w = flows[SHAPES[0]]
    ys = np.arange(w.ny)[np.abs((np.arange(w.ny) + .5) * w.dx + w.y0) < SLICE_Y]; zs = np.arange(int(round(SLICE_Z / w.dx)))
    ylo, yhi, zhi = ys[0] * w.dx + w.y0, (ys[-1] + 1) * w.dx + w.y0, (zs[-1] + 1) * w.dx
    slices, kept = [], []
    for k in SHAPES:
        f = flows[k]; speed = np.linalg.norm(f.vel, axis=-1)
        col = np.clip(np.rint((PLANES - f.x0) / f.dx - .5).astype(int), 0, f.nx - 1)
        for j, c in enumerate(col):
            s, hole = speed[np.ix_(zs, ys, [c])][..., 0], f.solid[np.ix_(zs, ys, [c])][..., 0]
            s = np.clip(s, *SPEED_RANGE).astype(np.float32); s[hole] = np.nan
            kept.append(s)
            rgba = np.zeros((*s.shape, 4), np.uint8); rgba[..., :3] = encode8(np.nan_to_num(s), SPEED_RANGE, SPEED); rgba[..., 3] = np.where(hole, 0, 235)
            # picture left = +y = the -z side in X3D; picture top = high
            x = (c + .5) * f.dx + f.x0
            slices.append(f'<Transform translation="{x:.3f} 0 0"><Shape><Appearance><UnlitMaterial/><ImageTexture repeatS="false" repeatT="false" url=\'"{png(rgba[::-1, ::-1], "RGBA")}"\'/></Appearance><IndexedFaceSet USE="Pane"/></Shape></Transform>')
    pane = (f'<IndexedFaceSet DEF="Pane" solid="false" coordIndex="0 1 2 3 -1"><Coordinate point="0 0 {-yhi:.3f} 0 0 {-ylo:.3f} 0 {zhi:.3f} {-ylo:.3f} 0 {zhi:.3f} {-yhi:.3f}"/><TextureCoordinate point="0 0 1 0 1 1 0 1"/></IndexedFaceSet>')
    slices[0] = slices[0].replace('<IndexedFaceSet USE="Pane"/>', pane)
    # ---- the numbers
    res = {k: dict(zip(("cda", "cda_se", "cla"), flows[k].drag()), frontal=flows[k].frontal, **checks(flows[k]), **beyond[k]) for k in SHAPES}
    base = res["road car"]["cda"]
    words = []
    for k in SHAPES:
        d = 100 * (res[k]["cda"] / base - 1)
        words.append(k.capitalize() + (": the reference" if k == "road car" else f": {d:+.0f}% drag" + (", too close to call" if k in doubt else "")))
    np.savez_compressed(fields_dir / "skin-cp.npz", part=part, shapes=SHAPES, **{"cp_" + k.replace(" ", "_"): cp[k] for k in SHAPES})
    np.savez_compressed(fields_dir / "slices-speed.npz", planes=PLANES, shapes=SHAPES, speed=np.rint(np.nan_to_num(np.array(kept), nan=-1) * 1000).astype(np.int16))
    (fields_dir / "summary.json").write_text(json.dumps(res, indent=1))
    buttons = []
    for i, k in enumerate(SHAPES):
        buttons.append(f'<Transform translation="{-3.2 + 1.6 * i:.2f} 0.02 3.0"><Group><TouchSensor DEF="S{i}" description="{k}"/><Shape><Appearance><Material diffuseColor="0.16 0.18 0.2" ambientIntensity="0.5"/></Appearance><Box size="1.5 0.04 0.42"/></Shape>'
                       + label([k.capitalize()], 0.19, "0 0.035 0", face="1 0 0 -1.5708") + "</Group></Transform>")
    for i, k in enumerate(("Pressure", "Moving air", "Slice")):
        buttons.append(f'<Transform translation="{-1.6 + 1.6 * i:.2f} 0.02 3.55"><Group><TouchSensor DEF="L{i}" description="{k} on or off"/><Shape><Appearance><Material diffuseColor="0.1 0.2 0.22" ambientIntensity="0.5"/></Appearance><Box size="1.5 0.04 0.42"/></Shape>'
                       + label([k], 0.19, "0 0.035 0", "0.75 0.93 0.95", face="1 0 0 -1.5708") + "</Group></Transform>")

    def bar(stops, rng, ticks, at, title):
        n = 48
        c = cm.encode(np.linspace(*rng, n), *rng, stops=stops, bits=None, decimals=3)[0]
        q = f'<Transform translation="{at}" rotation="1 0 0 -1.5708"><Shape><Appearance><UnlitMaterial/></Appearance><IndexedTriangleStripSet solid="false" index="{" ".join(map(str, range(2 * n)))} -1"><Color color="{nums(np.repeat(c, 2, 0))}"/><Coordinate point="{nums(np.stack([np.repeat(np.linspace(0, 2.6, n), 2), np.tile([0.14, 0], n), np.zeros(2 * n)], 1))}"/></IndexedTriangleStripSet></Shape>'
        q += label([title], 0.13, "1.3 0.26 0")
        return q + "".join(label([t], 0.11, f"{2.6 * (v - rng[0]) / (rng[1] - rng[0]):.3f} -0.1 0", "0.7 0.74 0.76") for v, t in ticks) + "</Transform>"
    first, pitch = float(PLANES[0]), float(PLANES[0] - PLANES[1])
    code = SCRIPT.replace("COLUMNS", str(len(PLANES))).replace("FIRST", f"{first:g}").replace("PITCH", f"{pitch:g}")
    fld = lambda n, a, t, v="": f'<field name="{n}" accessType="{a}" type="{t}"' + (f' value="{v}"' if v else "") + "/>"
    script = ('<Script DEF="Tunnel">' + fld("set_shape", "inputOnly", "SFInt32") + fld("set_show", "inputOnly", "MFBool") + fld("show", "initializeOnly", "MFBool", "true true false") + fld("set_handle", "inputOnly", "SFVec3f") + fld("morph", "inputOnly", "SFFloat")
              + "".join(fld(f"s{i}", "inputOnly", "SFBool") for i in range(5)) + "".join(fld(f"l{i}", "inputOnly", "SFBool") for i in range(3))
              + "".join(fld(n, "outputOnly", t) for n, t in (("colour_fraction", "SFFloat"), ("tail_fraction", "SFFloat"), ("flap_fraction", "SFFloat"), ("start", "SFTime"), ("stream_changed", "SFInt32"), ("slice_changed", "SFInt32"), ("look_changed", "SFInt32"),
                        ("canopy_changed", "SFInt32"), ("wing_changed", "SFInt32"), ("number_changed", "SFInt32"), ("rail_changed", "SFInt32"))) + f"<![CDATA[{code}]]></Script>")
    R = lambda a, b, c, d: f'<ROUTE fromNode="{a}" fromField="{b}" toNode="{c}" toField="{d}"/>'
    routes = [R(f"S{i}", "isActive", "Tunnel", f"s{i}") for i in range(5)] + [R(f"L{i}", "isActive", "Tunnel", f"l{i}") for i in range(3)]
    for g in groups:
        routes += [R("Tunnel", "colour_fraction", g + "Pressure", "set_fraction"), R(g + "Pressure", "value_changed", g + "Values", "point"), R("Tunnel", "look_changed", g + "Look", "whichChoice")]
    for g in ("Body", "Canopy"):
        routes += [R("Tunnel", "tail_fraction", g + "Tail", "set_fraction"), R(g + "Tail", "value_changed", g + "Points", "point")]
    routes += [R("Tunnel", "flap_fraction", "Flap", "set_fraction"), R("Flap", "value_changed", "WingPivot", "rotation"), R("Tunnel", "start", "Morph", "startTime"), R("Morph", "fraction_changed", "Tunnel", "morph"),
               R("Tunnel", "stream_changed", "Streams", "whichChoice"), R("Tunnel", "slice_changed", "Slices", "whichChoice"), R("Tunnel", "canopy_changed", "CanopyOn", "whichChoice"), R("Tunnel", "wing_changed", "WingOn", "whichChoice"),
               R("Tunnel", "number_changed", "Numbers", "whichChoice"), R("Tunnel", "rail_changed", "Rail", "whichChoice"), R("Blow", "fraction_changed", "SmokeSlide", "set_fraction"), R("SmokeSlide", "value_changed", "SmokeMove", "translation"),
               R("Grab", "translation_changed", "Handle", "translation"), R("Grab", "translation_changed", "Tunnel", "set_handle")]
    grid = []
    for x in np.arange(-6, 6.1, 1): grid += [x, 0.002, -4, x, 0.002, 4]
    for z in np.arange(-4, 4.1, 1): grid += [-6, 0.002, z, 6, 0.002, z]
    meta = {"title": "A car in the wind, five shapes", "generator": "tracks/x3d.aero/make_tunnel_scene.py",
            "description": "Averaged airflow round the Gobbler GT from a lattice-Boltzmann solver. Click a shape; switch pressure, moving air and the slice; drag the yellow handle to move the slice. Compare shapes only: absolute drag comes out too high on this grid."}
    nl = "\n"
    views = nl.join([viewpoint("V0", "Three-quarter", (4.3, 2.3, 6.9), (-0.35, 0.55, 0.7)), viewpoint("V1", "Side", (-0.6, 1.5, 9.4), (-0.6, 0.75, 0)), viewpoint("V2", "Behind", (-7.2, 2.4, 4.4), (-1.6, 0.55, 0)),
                     viewpoint("V3", "Above", (-0.6, 9.4, 2.2), (-0.6, 0, 0.35)), viewpoint("V4", "Nose", (6.2, 1.1, 1.6), (0, 0.6, 0))])
    return res, stream_points, f'''<?xml version="1.0" encoding="UTF-8"?>
<X3D profile="Immersive" version="4.0" xmlns:xsd="http://www.w3.org/2001/XMLSchema-instance" xsd:noNamespaceSchemaLocation="http://www.web3d.org/specifications/x3d-4.0.xsd">
<head><component name="Interpolation" level="3"/>
<component name="Texturing" level="1"/>
<component name="Shape" level="2"/>
{nl.join(f'<meta name="{k}" content={quoteattr(v)}/>' for k, v in meta.items())}
</head>
<Scene>
<Background skyColor="0.055 0.065 0.08"/>
<NavigationInfo type='"EXAMINE" "ANY"' headlight="false"/>
<DirectionalLight direction="-0.35 -1 -0.35" intensity="0.9" ambientIntensity="0.5"/>
<DirectionalLight direction="0.6 -0.25 -0.8" intensity="0.5"/>
<DirectionalLight direction="0.2 -0.1 1" intensity="0.35"/>
{views}
<Shape><Appearance><Material diffuseColor="0.1 0.115 0.135" ambientIntensity="0.5"/></Appearance><IndexedFaceSet solid="false" coordIndex="0 1 2 3 -1"><Coordinate point="-6 0 4 6 0 4 6 0 -4 -6 0 -4"/></IndexedFaceSet></Shape>
<Shape><Appearance><UnlitMaterial emissiveColor="0.17 0.2 0.23"/></Appearance><LineSet vertexCount="{" ".join(["2"] * (len(grid) // 6))}"><Coordinate point="{nums(grid)}"/></LineSet></Shape>
<Group DEF="Car">{groups["Body"]}<Switch DEF="CanopyOn" whichChoice="0"><Group>{groups["Canopy"]}</Group></Switch><Switch DEF="WingOn" whichChoice="0"><Transform DEF="WingPivot" translation="-2.02 1.045 0">{groups["Wing"]}</Transform></Switch>{plain}</Group>
<Switch DEF="Streams" whichChoice="0">
{nl.join(streams)}
</Switch>
<Switch DEF="Slices" whichChoice="-1">
{nl.join(slices)}
</Switch>
<Switch DEF="Rail" whichChoice="-1"><Group><Transform translation="{(PLANES[0] + PLANES[-1]) / 2:g} 0.05 {-ylo + 0.1:.3f}"><Shape><Appearance><Material diffuseColor="0.4 0.42 0.45"/></Appearance><Box size="{PLANES[0] - PLANES[-1]:g} 0.03 0.03"/></Shape></Transform>
<Group><PlaneSensor DEF="Grab" description="Drag to move the slice" minPosition="{PLANES[-1]:g} 0" maxPosition="{PLANES[0]:g} 0" offset="{PLANES[0]:g} 0 0"/><Transform DEF="Handle" translation="{PLANES[0]:g} 0 0"><Transform translation="0 0.16 {-ylo + 0.1:.3f}"><Shape><Appearance><Material diffuseColor="0.98 0.78 0.16" emissiveColor="0.3 0.22 0.02"/></Appearance><Sphere radius="0.13"/></Shape></Transform></Transform></Group></Group></Switch>
<Switch DEF="Numbers" whichChoice="0">{"".join(label([t], 0.3, "0 2.25 -2.6") for t in words)}</Switch>
{nl.join(buttons)}
{bar(CP, CP_RANGE, [(-1.5, "-1.5 suction"), (0, "0"), (1, "1 push")], "-4.1 0.01 4.25", "Pressure on the skin")}
{bar(SPEED, SPEED_RANGE, [(0, "stopped"), (1, "wind speed"), (1.5, "1.5 times")], "2.9 0.01 4.25", "Speed of the air")}
<OrientationInterpolator DEF="Flap" key="0 1" keyValue="0 0 1 0 0 0 1 {np.radians(38):.5f}"/>
<TimeSensor DEF="Morph" cycleInterval="0.9"/>
<TimeSensor DEF="Blow" cycleInterval="1.1" loop="true"/>
<PositionInterpolator2D DEF="SmokeSlide" key="0 1" keyValue="0 0 -1 0"/>
{nl.join(colourers)}
{script}
{nl.join(routes)}
</Scene>
</X3D>
'''


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=pathlib.Path, required=True)
    ap.add_argument("--fields", type=pathlib.Path, required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--receipt", type=pathlib.Path)
    a = ap.parse_args()
    res, pts, text = build(a.run, a.fields, unsure(a.receipt))
    a.out.write_text(text)
    print(a.out, a.out.stat().st_size, "bytes;", pts, "stream vertices")
    for k, r in res.items():
        print(k, {q: round(v, 4) for q, v in r.items()})
