"""The three proofs on film. Every motion is read from a solver's log; nothing here is keyed by hand.

    python -m crossing.film SCENE FIRST LAST OUTDIR      SCENE: robot | fall | clips | sag | stands      (stills: FIRST = LAST)
Data folders come from the environment: CELL (npz, urdf, hub), LAB, HALL."""
from __future__ import annotations
import json
import os
import pickle
import sys
import numpy as np

W, H, FPS = 854, 480, 24; ENV = os.environ


def setup(eye, at, lens=35, sun=3.0):
    import bpy
    from mathutils import Vector
    s = bpy.context.scene; s.render.engine = "CYCLES"; s.cycles.device = "CPU"; s.cycles.samples = 14; s.cycles.denoising_quality = "FAST"; s.cycles.use_denoising = True; s.cycles.denoising_prefilter = "NONE"; s.cycles.max_bounces = 4; s.render.use_persistent_data = True; s.render.resolution_x, s.render.resolution_y = W, H; s.render.threads_mode = "FIXED"; s.render.threads = 2; s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 95; s.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.72, .80, .92, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .55
    l = bpy.data.lights.new("sun", "SUN"); l.energy = sun; l.angle = .05; l.color = (1, .95, .87); o = bpy.data.objects.new("sun", l); s.collection.objects.link(o); o.rotation_euler = (.75, .15, .6)
    c = bpy.data.cameras.new("cam"); c.lens = lens; k = bpy.data.objects.new("cam", c); s.collection.objects.link(k); s.camera = k
    def look(eye, at): k.location = eye; k.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    look(eye, at); return look


def ground(z=0.0, rgb=(.42, .43, .45), size=400):
    import bpy
    me = bpy.data.meshes.new("ground"); a = size / 2; me.from_pydata([(-a, -a, z), (a, -a, z), (a, a, z), (-a, a, z)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new("ground", me); bpy.context.scene.collection.objects.link(o); m = bpy.data.materials.new("ground"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = .8; me.materials.append(m); return o


def smooth(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def robot(X):
    import bpy
    import pinocchio as pin
    from mathutils import Matrix, Quaternion
    X.import_robot(ENV["HUB"]); d = np.load(ENV["CELL"]); m = pin.buildModelFromUrdf(ENV["URDF"]); g = m.createData(); cols = list(d["order"]); names = [str(n) for n in d["links"]]
    me = X._new_mesh("cube", [(a * .025, b * .025, c * .025) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]); cube = bpy.data.objects.new("cube", me); bpy.context.scene.collection.objects.link(cube); me.materials.append(X._material("cube", (1, .42, .05))); ground(-.002)
    look = setup((1.75, -1.55, 1.15), (.15, 0, .42), 38)
    def pose(f):
        t = 3.4 + f / FPS; i = int(np.argmin(abs(d["t"] - t))); q = pin.neutral(m)
        for j in range(1, m.njoints): q[m.joints[j].idx_q] = d["q"][i][cols.index(m.names[j])]
        pin.framesForwardKinematics(m, g, q)
        for n in names: o = bpy.data.objects[n]; o.matrix_world = Matrix(g.oMf[m.getFrameId(n)].homogeneous.tolist())
        c = d["cube"][i]; cube.matrix_world = Matrix.Translation(c[:3]) @ Quaternion((c[6], *c[3:6])).to_matrix().to_4x4(); a = -.75 + .25 * f / 240; look((1.95 * np.cos(a) + .3, 1.95 * np.sin(a), .95), (.33, 0, .33))
    return pose


def _lab(X, folder, x3d):
    import bpy
    from mathutils import Matrix, Quaternion
    X.import_building(x3d); z = np.load(os.path.join(folder, "shake.npz")); ground(-.301, (.35, .40, .33)); g = bpy.data.materials.new("glass"); g.use_nodes = True; b = g.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.30, .62, .78, 1); b.inputs["Roughness"].default_value = .05; b.inputs["Alpha"].default_value = .55
    for o in bpy.data.objects:
        if o.name.startswith("Glass_panel"): o.data.materials.clear(); o.data.materials.append(g)
    def at(k):
        for i, n in enumerate(z["names"]):
            o = bpy.data.objects.get(str(n))
            if o and ("Glass" in o.name): p, q = z["pos"][k, i], z["rot"][k, i]; o.matrix_world = Matrix.Translation(p) @ Quaternion((q[3], *q[:3])).to_matrix().to_4x4()
    return at


def fall(X):
    at = _lab(X, ENV["FALL"], ENV["LAB_X3D"]); look = setup((-13.5, -17, 4.2), (-1, -5, 2.0), 32)
    def pose(f): at(int(np.clip((f - 12) / FPS * 30, 0, 90))); s = f / 120; look((-13.5 + 3 * s, -17, 4.2), (-1 + s, -5, 2.0))
    return pose


def clips(X):
    at = _lab(X, ENV["CLIPPED"], ENV["CLIPPED_X3D"]); look = setup((-5.6, -7.2, 2.3), (-4.5, -6, 1.7), 40)
    def pose(f): at(int(np.clip(f / FPS * 30, 0, 90))); s = smooth(f / 80); a = np.array((-5.35, -7.0, 2.15)); b = np.array((-13, -17, 4.2)); c = np.array((-4.5, -6.0, 1.68)); e = np.array((-.5, -5, 2.0)); look(tuple(a + (b - a) * s), tuple(c + (e - c) * s))
    return pose


def _hall(X, key, scale):
    import bpy
    z = np.load(os.path.join(ENV["HALL"], "shapes.npz")); line, solid, _ = pickle.load(open(os.path.join(ENV["HALL"], "sk.pkl"), "rb")); new = key == "new"; xyz, B, r = z[f"{key}_xyz"], z[f"{key}_beams"], z[f"{key}_r"]; u = z["new_wind_u"] if new else z["drawn_u"]; k = 8; a = 2 * np.pi * np.arange(k) / k; d = xyz[B[:, 1]] - xyz[B[:, 0]]; d /= np.linalg.norm(d, axis=1)[:, None]; up = np.where(np.abs(d[:, 2:]) < .9, [[0, 0, 1.0]], [[1.0, 0, 0]]); y = np.cross(up, d); y /= np.linalg.norm(y, axis=1)[:, None]; w = np.cross(d, y)
    ring = (np.cos(a)[None, :, None] * y[:, None] + np.sin(a)[None, :, None] * w[:, None]) * r[:, None, None]; V = np.concatenate([xyz[B[:, 0]][:, None] + ring, xyz[B[:, 1]][:, None] + ring], 1).reshape(-1, 3); node = np.concatenate([np.repeat(B[:, :1], k, 1), np.repeat(B[:, 1:], k, 1)], 1).ravel(); base = 2 * k * np.arange(len(B))[:, None, None]; i = np.arange(k); F = (base + np.stack([i, (i + 1) % k, (i + 1) % k + k, i + k], 1)[None]).reshape(-1, 4)
    me = bpy.data.meshes.new("timber"); me.from_pydata(V.tolist(), [], F.tolist()); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); ob = bpy.data.objects.new("timber", me); bpy.context.scene.collection.objects.link(ob); m = bpy.data.materials.new("timber"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .55; b.inputs["Base Color"].default_value = (.62, .38, .19, 1); me.materials.append(m); move = [(me, V, u[node])]
    if new:      # what was added, in the house orange
        m2 = bpy.data.materials.new("added"); m2.use_nodes = True; m2.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.90, .20, .03, 1); me.materials.append(m2); me.polygons.foreach_set("material_index", np.repeat([int(str(o).startswith(("Cup", "Prop", "Fan", "Root_arch", "Neck_strut"))) for o in z["new_owner"]], k))
    look_ = {"Laminated glass": ((.25, .60, .72), .15), "Glass": ((.9, .75, .4), .2), "Photovoltaic glass": ((.04, .07, .20), .2), "Copper": ((.72, .33, .16), .35), "Concrete": ((.62, .61, .58), .8), "Terracotta": ((.60, .30, .19), .8)}; mats = {}
    for n, (c, ro) in look_.items(): q = bpy.data.materials.new(n); q.use_nodes = True; p = q.node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (*c, 1); p.inputs["Roughness"].default_value = ro; mats[n] = q
    from scipy.spatial import cKDTree
    tree = cKDTree(xyz); groups = {}
    for n, s in solid.items():
        if n in line: continue
        g = groups.setdefault(s["material"], ([], [], [])); o = sum(map(len, g[0])); still = n.startswith(("Paver", "Terrace", "Root", "Seed")); j = tree.query(s["P"].mean(0))[1]; g[0].append(s["P"]); g[1].extend([[o + v for v in f] for f in s["faces"]]); g[2].append(np.zeros((len(s["P"]), 3)) + (0 if still else u[j]))
    for n, (P, f, d_) in groups.items(): me = bpy.data.meshes.new(n); P = np.concatenate(P); me.from_pydata(P.tolist(), [], f); me.materials.append(mats[n]); o = bpy.data.objects.new(n, me); bpy.context.scene.collection.objects.link(o); move.append((me, P, np.concatenate(d_)))
    ground(-.46, (.33, .40, .28))
    def at(s):
        for me, P, D in move: me.vertices.foreach_set("co", (P + D * s * scale).astype(np.float32).ravel()); me.update()
    return at


def sag(X):
    at = _hall(X, "drawn", .12); look = setup((22, -27, 9), (0, 0, 9), 28)
    def pose(f): at(smooth((f - 18) / 66) ** 2); a = -.90 + .12 * f / 120; look((38 * np.cos(a), 38 * np.sin(a), 9), (0, 0, 9.3))
    return pose


def stands(X):
    at = _hall(X, "new", 10.0); look = setup((22, 27, 9), (0, 0, 9), 28)
    def pose(f): at(smooth(f / 24) * (.75 + .25 * np.sin(2 * np.pi * f / 40))); a = -.90 + 1.95 * smooth(f / 144); look((40 * np.cos(a), 40 * np.sin(a), 10), (0, 1, 10))
    return pose


def main(scene, first, last, out):
    from . import blend
    X = blend.start(); import bpy
    pose = globals()[scene](X); os.makedirs(out, exist_ok=True); s = bpy.context.scene
    for f in range(int(first), int(last) + 1):
        p = os.path.join(out, f"{scene}-{f:04d}.jpg")
        if os.path.exists(p): continue
        pose(f); bpy.context.view_layer.update(); s.render.filepath = p; bpy.ops.render.render(write_still=True)


if __name__ == "__main__": main(*sys.argv[1:])
