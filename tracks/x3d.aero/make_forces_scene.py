"""Where the drag comes from: arrows for the pressure on the skin, and a curtain beside the car that adds the drag up from nose to tail.

Run: python make_forces_scene.py --run DIR --out ../../scenes/nvidia/wind-forces.x3d
"""
import argparse, json, pathlib, sys
import numpy as np
from scipy.ndimage import gaussian_filter1d

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parent)]
from flow import Flow, vertex_normals
from make_tunnel_scene import CP, CP_RANGE, SHAPES, label, nums, png, ramp_coordinate, ramp_picture, to_x3d, unsure
from common import button, car_switch, clean_faces, field, route, stage

ARROW = 0.42                     # metres of arrow for a pressure coefficient of 1
BACK, BASE = -1.25, 1.42         # the curtain hangs over the far side of the car: X3D z, and y of its foot
HEIGHT = 1.05                    # metres of curtain for the road car's whole drag


def sample(v, f, n, gap, rng):
    """About n points spread evenly over a surface, none closer than gap."""
    a = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)
    t = rng.choice(len(f), n * 12, p=a / a.sum()); b = rng.dirichlet([1, 1, 1], len(t))
    p = (v[f[t]] * b[..., None]).sum(1); keep = []
    cells = {}
    for i, q in enumerate(p):
        c = tuple((q // gap).astype(int))
        if all(np.linalg.norm(q - p[j]) >= gap for d in np.ndindex(3, 3, 3) for j in cells.get((c[0] + d[0] - 1, c[1] + d[1] - 1, c[2] + d[2] - 1), ())):
            keep.append(i); cells.setdefault(c, []).append(i)
        if len(keep) == n: break
    return p[keep], t[keep]


def arrows(p, n, cp):
    """Arrows ending on the skin where the air pushes and leaving it where the air pulls."""
    L = np.abs(cp) * ARROW; ok = L > 0.03
    p, n, cp, L = p[ok], n[ok], cp[ok], L[ok]
    a = np.cross(n, [0, 0, 1.0]); bad = np.linalg.norm(a, axis=1) < .1; a[bad] = [0, 1, 0]; a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(n, a)
    tail = p + n * (np.where(cp > 0, L + .015, .015))[:, None]; tip = p + n * (np.where(cp > 0, .015, L + .015))[:, None]
    d = (tip - tail) / L[:, None]; head = np.minimum(.075, L * .5); neck = tip - d * head[:, None]
    P, I = [], []
    ring = lambda c, r: [c + r * (np.cos(t) * a + np.sin(t) * b) for t in 2 * np.pi * np.arange(4) / 4]
    V = ring(tail, .006) + ring(neck, .006) + ring(neck, .024) + [tip]
    P = np.stack(V, 1); k = P.shape[1]
    f = [[i, (i + 1) % 4, 4 + i] for i in range(4)] + [[(i + 1) % 4, 4 + (i + 1) % 4, 4 + i] for i in range(4)] + [[8 + i, 8 + (i + 1) % 4, 12] for i in range(4)] + [[8, 10, 9], [8, 11, 10]]
    I = np.array(f)[None] + (np.arange(len(P)) * k)[:, None, None]
    return P.reshape(-1, 3), I.reshape(-1, 3), np.repeat(ramp_coordinate(cp, CP_RANGE), k, 0)


SCRIPT = '''ecmascript:
var shape = 0;
function initialize () { set_shape (0); }
function set_shape (v) { if (v < 0 || v > 4) return; shape = v; choice_changed = v; }
''' + "".join(f"function s{i} (v) {{ if (v) set_shape ({i}); }}\n" for i in range(5))


def build(run, doubt=()):
    m = np.load(run / "mesh.npz"); F = clean_faces(m); part = m["part"]; rng = np.random.default_rng(2)
    skin = F[part[F[:, 0]] <= 2]; pic = png(ramp_picture(CP), "RGB")
    curves, groups, out = {}, [], {}
    for k in SHAPES:
        w = Flow(run, k); d, lift = w.pressure_force()
        x = (np.arange(w.nx) + 1) * w.dx + w.x0
        run_sum = np.cumsum(d[::-1])[::-1]                         # from the nose backwards
        curves[k] = (x, gaussian_filter1d(run_sum, 0.8), gaussian_filter1d(d, 1.2) / w.dx)
        out[k] = {"cda_pressure": float(run_sum[0]), "cla_pressure": lift, "cda_solver": w.drag()[0], "cda_se": w.drag()[1], "cla_solver": w.drag()[2]}
    scale = HEIGHT / out["road car"]["cda_pressure"]
    for i, k in enumerate(SHAPES):
        w = Flow(run, k); v = m["v_tail"] if k == "long tail" else m["v_brake"] if k == "air brake" else m["v"]
        f = skin[part[skin[:, 0]] != 1] if k == "open top" else skin[part[skin[:, 0]] != 2] if k == "no wing" else skin
        p, t = sample(v, f, 900, 0.13, rng)
        n = np.cross(v[f[t, 1]] - v[f[t, 0]], v[f[t, 2]] - v[f[t, 0]]); n /= np.linalg.norm(n, axis=1, keepdims=True)
        hit = lambda s: sum(w.at(w.solid.astype(np.float32), p + s * n * q, 0) for q in (.1, .16, .24, .34, .48))
        side = np.where(hit(1) <= hit(-1), 1, -1); clear = np.minimum(hit(1), hit(-1)) == 0
        p, n = p[clear], (n * side[:, None])[clear]
        P, I, T = arrows(p, n, np.clip(w.on_surface(p, n), *CP_RANGE))
        g = f'<Shape><Appearance><UnlitMaterial/><ImageTexture {"DEF" if i == 0 else "USE"}="PressureMap"' + (f' repeatS="false" repeatT="false" url=\'"{pic}"\'' if i == 0 else "") + f'/></Appearance><IndexedTriangleSet solid="false" index="{" ".join(map(str, I.ravel()))}"><TextureCoordinate point="{nums(T, 4)}"/><Coordinate point="{nums(to_x3d(P))}"/></IndexedTriangleSet></Shape>'
        x, c, rate = curves[k]; on = (x > (-3.3 if k == "long tail" else -2.6)) & (x < 2.6); x, c, rate = x[on], c[on], rate[on]
        pts = np.stack([np.repeat(x, 2), np.stack([np.full(len(x), BASE), BASE + np.maximum(c * scale, .004)], 1).ravel(), np.full(2 * len(x), BACK)], 1)
        colour = ramp_coordinate(np.repeat(np.clip(rate / 1.1, -1.5, 1), 2), CP_RANGE)
        g += f'<Shape><Appearance><UnlitMaterial/><ImageTexture USE="PressureMap"/></Appearance><IndexedTriangleStripSet solid="false" index="{" ".join(map(str, range(len(pts))))} -1"><TextureCoordinate point="{nums(colour, 4)}"/><Coordinate point="{nums(pts)}"/></IndexedTriangleStripSet></Shape>'
        change = 100 * (out[k]["cda_solver"] / out["road car"]["cda_solver"] - 1)
        g += label([f"{k.capitalize()}: " + ("the reference, 100" if k == "road car" else f"{100 + change:.0f}") + " units of drag" + (", too close to call" if k in doubt else "")], .24, f"-0.2 2.95 {BACK}")
        groups.append(f"<Group>{g}</Group>")
    lines = ""
    for k in SHAPES:
        x, c, _ = curves[k]; on = (x > -3.3) & (x < 2.6); lines += f'<Shape><Appearance><UnlitMaterial emissiveColor="0.62 0.67 0.7"/></Appearance><LineSet vertexCount="{on.sum()}"><Coordinate point="{nums(np.stack([x[on], BASE + np.maximum(c[on] * scale, 0), np.full(on.sum(), BACK - .01)], 1))}"/></LineSet></Shape>'
    lines += f'<Shape><Appearance><UnlitMaterial emissiveColor="0.62 0.67 0.7"/></Appearance><LineSet vertexCount="2"><Coordinate point="-3.3 {BASE} {BACK} 2.6 {BASE} {BACK}"/></LineSet></Shape>'
    fields = field("set_shape", "inputOnly", "SFInt32") + "".join(field(f"s{i}", "inputOnly", "SFBool") for i in range(5)) + field("choice_changed", "outputOnly", "SFInt32")
    R = [route(f"S{i}", "isActive", "Forces", f"s{i}") for i in range(5)] + [route("Forces", "choice_changed", a, "whichChoice") for a in ("Push", "CarShape")]
    views = [("V0", "Three-quarter", (3.9, 2.4, 6.6), (-0.3, 0.75, -0.2)), ("V1", "Side", (-0.4, 1.5, 9.0), (-0.4, 1.0, 0)), ("V2", "Nose", (6.0, 1.6, 2.2), (0.6, 0.6, 0)), ("V3", "Tail", (-6.6, 1.9, 2.8), (-1.4, 0.7, 0))]
    nl = "\n"
    text = stage("Where the drag comes from", "Arrows are the averaged air pressure on the skin: pushing in where warm, pulling out where blue. The curtain above the car adds the drag up from nose to tail: it climbs where the shape costs and falls where the air gives some back.",
                 "tracks/x3d.aero/make_forces_scene.py", views) + f'''
{car_switch(m)}
<Switch DEF="Push" whichChoice="0">
{nl.join(groups)}
</Switch>
{lines}
{label(["Pressure drag added up from nose to tail"], .15, f"1.5 {BASE - .13:g} {BACK}", "0.7 0.74 0.76")}
{nl.join(button(f"S{i}", k.capitalize(), -3.2 + 1.6 * i, 3.0) for i, k in enumerate(SHAPES))}
<Script DEF="Forces">{fields}<![CDATA[{SCRIPT}]]></Script>
{nl.join(R)}
</Scene>
</X3D>
'''
    return text, out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=pathlib.Path, required=True); ap.add_argument("--out", type=pathlib.Path, required=True); ap.add_argument("--json", type=pathlib.Path)
    ap.add_argument("--receipt", type=pathlib.Path)
    a = ap.parse_args()
    text, out = build(a.run, unsure(a.receipt))
    a.out.write_text(text); print(a.out, a.out.stat().st_size, "bytes"); print(json.dumps(out, indent=1))
    if a.json: a.json.write_text(json.dumps(out, indent=1))
