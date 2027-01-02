"""Blender half of the wind track: five versions of the Gobbler GT as solid cells for the solver, and one light display mesh.

Needs bpy 5.3 and the car's own source (the project's gobbler-gt/source/car, unpacked at CAR_SRC, with skin.py already run). Writes into --out:
  vox-NAME.bin   uint8 cells, z slowest then y then x, wind along +x (the car is turned round)
  vox.json       grid, origin, frontal areas
  mesh.npz       display mesh in the car frame (x forward, y left, z up): verts, tris, part id per vertex, one vertex array per shape
Run: python car_shapes.py --cell 0.04 --out DIR
"""
import argparse, json, math, os, sys
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--cell", type=float, default=0.04)
ap.add_argument("--out", required=True)
ap.add_argument("--mesh", action="store_true")
a = ap.parse_args()
sys.path.insert(0, os.environ.get("CAR_SRC", "/root/car/src"))
import bpy
from bl import *
import car
from scipy.ndimage import label

SHAPES = ["road car", "open top", "no wing", "air brake", "long tail"]
X0, Y0, SIZE = -6.75, -3.51, (12.15, 7.02, 3.96)
dx = a.cell
n = [int(round(l / dx)) for l in SIZE]
s = fresh()
K = car.build()
bpy.context.view_layer.update()
canopy = {o.name for o in K["canopy"].children_recursive}
wing = {o.name for o in K["wing"].children_recursive}


def long_tail(p):
    """Everything behind x = -1.55 is drawn out to 1.9 times its length and closes towards a point, as a land-speed car's does."""
    q = p.copy()
    b = np.clip(-1.55 - p[:, 0], 0, None)
    far = b * 1.9
    k = np.clip(far / 1.35, 0, 1) ** 1.5
    q[:, 0] = np.where(b > 0, -1.55 - far, p[:, 0])
    q[:, 1] = p[:, 1] * (1 - 0.38 * k)
    q[:, 2] = np.where(b > 0, 0.48 + (p[:, 2] - 0.48) * (1 - 0.45 * k), p[:, 2])
    return q


def tris(o):
    e = o.evaluated_get(dg)
    m = e.to_mesh()
    m.calc_loop_triangles()
    v = np.empty(len(m.vertices) * 3, np.float32); m.vertices.foreach_get("co", v)
    f = np.empty(len(m.loop_triangles) * 3, np.int32); m.loop_triangles.foreach_get("vertices", f)
    M = np.array(e.matrix_world)
    v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    e.to_mesh_clear()
    return v, f.reshape(-1, 3)


def mark(g, v, f):
    """Mark every cell the triangles pass through, by points no further apart than 0.45 cells."""
    if not len(f):
        return
    A, B, C = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    d = np.maximum(np.linalg.norm(B - A, axis=1), np.maximum(np.linalg.norm(C - A, axis=1), np.linalg.norm(C - B, axis=1)))
    k = np.clip(np.ceil(d / (dx * 0.45)).astype(int), 1, 400)
    for q in np.unique(k):
        i = np.where(k == q)[0]
        u, w = np.meshgrid(np.arange(q + 1), np.arange(q + 1))
        ok = u + w <= q
        u, w = u[ok] / q, w[ok] / q
        for j in range(0, len(i), 100000):
            r = i[j:j + 100000]
            p = (A[r][:, None] * (1 - u - w)[None, :, None] + B[r][:, None] * u[None, :, None] + C[r][:, None] * w[None, :, None]).reshape(-1, 3)
            c = np.floor((p - [X0, Y0, 0]) / dx).astype(int)
            c = c[((c >= 0) & (c < n)).all(1)]
            g[c[:, 2], c[:, 1], c[:, 0]] = True


def solid(g):
    """Fill what the outside air cannot reach, then hollows closed along all three axes below 1 m (the original car recipe)."""
    air, _ = label(~g)
    g = ~(air == air[-1, 0, 0])
    both = lambda m, ax: (np.maximum.accumulate(m, ax), np.flip(np.maximum.accumulate(np.flip(m, ax), ax), ax))
    for _ in range(2):
        b = np.ones_like(g)
        for ax in range(3):
            u, w = both(g, ax)
            b &= u & w
        b[(np.arange(n[2]) + 0.5) * dx > 1.0] = False
        g = g | b
    return close_slots(g)


def close_slots(g):
    """Fill gaps one cell wide. Air in such a slot only bounces from wall to wall and back, for ever, and its push on the walls swamps the force count."""
    while True:
        b = g.copy()
        for ax in range(3):
            lo = np.zeros_like(g); hi = np.zeros_like(g)
            i = [slice(None)] * 3; j = [slice(None)] * 3; i[ax], j[ax] = slice(1, None), slice(None, -1)
            lo[tuple(i)] = g[tuple(j)]; hi[tuple(j)] = g[tuple(i)]
            b |= lo & hi
        if (b == g).all():
            return g
        g = b


def ahmed(slant):
    """The Ahmed reference body at 4.27 times model size, so its length matches the car's."""
    sc = 4.27
    c = lambda k: (np.arange(n[k]) + 0.5) * dx + [X0, Y0, 0][k]
    z, y, x = np.meshgrid(c(2), c(1), c(0), indexing="ij")
    l, w, h, g0, xf, r = 1.044 * sc, 0.389 * sc, 0.288 * sc, 0.05 * sc, 2.23, 0.1 * sc
    xb = xf - l
    C = (x < xf) & (x > xb) & (abs(y) < w / 2) & (z > g0) & (z < g0 + h)
    ls, t = 0.222 * sc, math.radians(slant)
    C &= ~((x < xb + ls * math.cos(t)) & (z > g0 + h - (xb + ls * math.cos(t) - x) * math.tan(t)))
    q = xf - r
    dy = np.maximum(abs(y) - (w / 2 - r), 0)
    dz = np.maximum(np.maximum(z - (g0 + h - r), (g0 + r) - z), 0)
    C &= ~((x > q) & (((x - q) ** 2 + dy ** 2 > r * r) | ((x - q) ** 2 + dz ** 2 > r * r)))
    for sy in (1, -1):
        for px in (xf - 0.25 * l, xf - 0.75 * l):
            C |= (np.hypot(x - px, y - sy * 0.1635 * sc) < 0.06) & (z < g0 + 0.05)
    return C


def scene_tris(skip=frozenset()):
    global dg
    dg = bpy.context.evaluated_depsgraph_get()
    return {o.name: tris(o) for o in s.objects if o.type in ("MESH", "CURVE", "FONT") and o.name not in skip and "mesh" not in o.name}


parts = scene_tris()
K["wing"].rotation_euler = (0, math.radians(-38), 0)      # trailing edge up
bpy.context.view_layer.update()
braked = {k: v for k, v in scene_tris().items() if k in wing}
K["wing"].rotation_euler = (0, 0, 0)
bpy.context.view_layer.update()
rolling = {k for k in parts if any(k.startswith(p) for p in ("tyre", "rim", "hub", "centre lock", "disc", "caliper"))}

out = a.out
os.makedirs(out, exist_ok=True)
info = {"n": n, "cell": dx, "x0": X0, "y0": Y0, "shapes": {}}
for name in SHAPES + ["ahmed 25", "ahmed 35"]:
    if name.startswith("ahmed"):
        g = ahmed(int(name.split()[1]))
    else:
        g = np.zeros(n[::-1], bool)
        for k, (v, f) in parts.items():
            if (name == "open top" and k in canopy) or (name == "no wing" and k in wing):
                continue
            if name == "air brake" and k in braked:
                v, f = braked[k]
            if name == "long tail" and k not in rolling and k not in wing:
                v = long_tail(v)
            mark(g, v, f)
        g = solid(g)
    info["shapes"][name] = {"frontal_m2": float(g.any(2).sum() * dx * dx), "volume_m3": float(g.sum() * dx ** 3)}
    g[:, :, ::-1].astype(np.uint8).tofile(f"{out}/vox-{name.replace(' ', '-')}.bin")
    print(name, info["shapes"][name], flush=True)
json.dump(info, open(f"{out}/vox.json", "w"), indent=1)

if a.mesh:
    HIDE = ("lining", "lamp bucket", "duct", "mesh", "seat edge", "piping", "dash screen", "yoke boss", "yoke screen", "column", "grab", "wheel well", "strake", "floor top", "name", "caliper", "disc", "hub", "centre", "light blade", "rim barrel", "tyre line")
    KEEP = {"tyre": 700, "rim blades": 1200, "floor": 1600, "wing": 2200, "swan neck": 120, "front clam": 3000, "rear clam": 4600, "sill panel": 900, "door": 2600, "tub skin": 1500, "windscreen": 1000, "canopy glass": 3000,
            "canopy border": 900, "windscreen border": 500, "canopy spine": 600, "cabin lining": 900, "seat": 500, "dash": 200, "yoke rim": 200, "tunnel": 60}
    CABIN = ("cabin", "seat", "dash", "yoke", "tunnel")
    V, F, P, names = [], [], [], []
    VB = []
    count = 0
    for o in list(s.objects):
        if o.type not in ("MESH", "CURVE") or any(h in o.name for h in HIDE) or " rim" in o.name:
            continue
        key = max((k for k in KEEP if o.name.startswith(k)), key=len, default=None)
        want = KEEP.get(key, 400)
        have = len(parts[o.name][1])
        if have > want:
            m = o.modifiers.new("light", "DECIMATE"); m.ratio = want / have
        names.append((o.name, have, want))
    light = scene_tris()
    K["wing"].rotation_euler = (0, math.radians(-38), 0); bpy.context.view_layer.update()
    light_b = scene_tris()
    for name, have, want in names:
        v, f = light[name]
        vb = light_b[name][0] if name in wing else v
        if len(vb) != len(v): raise SystemExit(f"{name}: wing decimated differently")
        V.append(v); VB.append(vb); F.append(f + count); count += len(v)
        kind = 1 if name in canopy or name.startswith("windscreen") else 2 if name in wing else 3 if name in rolling else 4 if name.startswith(CABIN) else 0
        P.append(np.full(len(v), kind, np.uint8))
    V, VB, F, P = np.concatenate(V), np.concatenate(VB), np.concatenate(F), np.concatenate(P)
    body = (P == 0) | (P == 1)
    L = V.copy(); L[body] = long_tail(V[body])
    np.savez_compressed(f"{out}/mesh.npz", v=V.astype(np.float32), v_brake=VB.astype(np.float32), v_tail=L.astype(np.float32), f=F.astype(np.int32), part=P)
    print("display mesh", len(V), "vertices", len(F), "triangles", len(names), "parts")
