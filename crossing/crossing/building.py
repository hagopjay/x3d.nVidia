"""Proof 2: a building crosses with its weights and its data, and then we shake it out.

    python -m crossing.building write LAB.x3d OUTDIR        in Blender's Python
    python -m crossing.building judge OUTDIR                in Omniverse's Python
    python -m crossing.building check LAB.ifc LAB.x3d OUTDIR RESULT.json    in Blender's Python

The shake-out: every element gets its true weight and is glued only to what it touches; whatever touches the ground is held. Then
gravity is switched on in Omniverse. A part that falls is a part the model leaves hanging in the air. No drawing check shows that.
Parts do not collide here, only the glue holds: a curved strand's convex hull would swallow its neighbours and throw them out."""
from __future__ import annotations
import json
import os
import sys
import numpy as np

TOUCH = .010       # two elements closer than this count as touching, metres


def _touching(obs):
    """(a, b, place) for objects that touch, overlap or contain one another, from their triangles."""
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    D, M = [], []
    for o in obs:
        bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world); bmesh.ops.triangulate(bm, faces=bm.faces); long = [e for e in bm.edges if e.calc_length() > .5]
        for _ in range(3):
            if long: bmesh.ops.subdivide_edges(bm, edges=long, cuts=2); bmesh.ops.triangulate(bm, faces=bm.faces)
            long = [e for e in bm.edges if e.calc_length() > .5]
        P = [v.co.copy() for v in bm.verts] + [f.calc_center_median() for f in bm.faces]; Q = np.array(P); D.append((BVHTree.FromBMesh(bm), P, Q.min(0), Q.max(0))); M.append(Q[len(bm.verts):]); bm.free()
    A = [np.array(d[1]) for d in D]
    def near(a, b):
        hit = []
        for i in np.flatnonzero(((A[a] >= D[b][2] - TOUCH) & (A[a] <= D[b][3] + TOUCH)).all(1)):
            p = D[a][1][i]
            c, n, _, d = D[b][0].find_nearest(p)
            if d is not None and (d <= TOUCH or (p - c).dot(n) < 0 and _inside(D[b][0], p)): hit.append(A[a][i])
        return hit
    def _inside(t, p):
        n, o, d = 0, p.copy(), Vector((.577, .211, .789)).normalized()
        while n < 64:
            h = t.ray_cast(o, d)
            if h[0] is None: break
            n += 1; o = h[0] + d * 1e-5
        return n % 2 == 1
    out = []
    for a in range(len(obs)):
        for b in range(a + 1, len(obs)):
            if (D[a][2] - TOUCH > D[b][3]).any() or (D[b][2] - TOUCH > D[a][3]).any(): continue
            cut = D[a][0].overlap(D[b][0]); at = [M[a][i] / 2 + M[b][j] / 2 for i, j in cut] or near(a, b) + near(b, a)
            if at: out.append((a, b, np.mean(at, 0).tolist()))
    return out


def write(x3d, outdir, ground=None):
    from . import blend
    import importlib
    os.makedirs(outdir, exist_ok=True); X = blend.start(); import bpy
    obs = X.import_building(x3d); blend.write(os.path.join(outdir, "building.usdc")); lost = X.report()
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    X.LOST.clear(); obs = X.import_building(x3d, dynamic=True); bpy.context.view_layer.update(); pairs = _touching(obs); lows = [min((o.matrix_world @ v.co).z for v in o.data.vertices) for o in obs]; lo = min(lows) if ground is None else float(ground); held = [i for i, z in enumerate(lows) if z <= lo + TOUCH]
    N = {i: [] for i in range(len(obs))}; w = bpy.context.scene.rigidbody_world; w.constraints = w.constraints or bpy.data.collections.new("RigidBodyConstraints")
    for a, b, at in pairs: N[a].append((b, at)); N[b].append((a, at))
    for o in obs: o["x3d_no_collision"] = True
    for i in held: obs[i].rigid_body.kinematic = True
    # One path to the ground per part, not every contact. Glue all 1896 contacts of a big hall and the solver, which works joint by joint, tears
    # it apart; as trees they become Omniverse articulations, which are rigid by construction.
    seen, todo = set(held), list(held)
    while todo:
        a = todo.pop(0)
        for b, at in N[a]:
            if b in seen: continue
            seen.add(b); todo.append(b); e = bpy.data.objects.new(f"glue_{a:03d}_{b:03d}", None); bpy.context.scene.collection.objects.link(e); e.location = at
            w.constraints.objects.link(e)      # makes a FIXED constraint at once; the operator does the same but refreshes the whole scene each time
            c = e.rigid_body_constraint; c.object1 = None if a in held else obs[a]; c.object2 = obs[b]; c.disable_collisions = True; e[X.SIM] = json.dumps({"joint": e.name, "articulation": obs[b].name, "grounded": a in held})
    bpy.context.view_layer.update(); blend.write(os.path.join(outdir, "shake.usdc")); json.dump({"names": [o.name for o in obs], "pairs": pairs, "held": held, "lost": lost + X.report()}, open(os.path.join(outdir, "contacts.json"), "w"))
    print(len(obs), "elements,", len(pairs), "touching pairs,", len(held), "on the ground; no path to the ground:", [obs[i].name for i in range(len(obs)) if i not in seen])


def judge(outdir, seconds=3.0):
    seconds = float(seconds)
    from .omni import World
    w = World(os.path.join(outdir, "shake.usdc")); r = w.all("position", "mass"); n = [p.split("/")[-1] for p in r["position"][0]]; mass = dict(zip([p.split("/")[-1] for p in r["mass"][0]], r["mass"][1].ravel().tolist())); P0 = r["position"][1]; frames = [w.all("position", "orientation")]; dt = 1 / 240
    for i in range(int(seconds / dt)):
        w.step(dt)
        if i % 8 == 7: frames.append(w.all("position", "orientation"))
    q = frames[-1]["position"]; assert [p.split("/")[-1] for p in q[0]] == n; drop = P0[:, 2] - q[1][:, 2]; moved = np.linalg.norm(P0 - q[1], axis=1)
    json.dump({"mass": mass, "drop_m": dict(zip(n, drop.tolist())), "moved_m": dict(zip(n, moved.tolist()))}, open(os.path.join(outdir, "physx.json"), "w"), indent=1); np.savez(os.path.join(outdir, "shake.npz"), names=np.array(n), pos=np.array([f["position"][1] for f in frames]), rot=np.array([f["orientation"][1] for f in frames])); print("PhysX:", len(n), "bodies,", round(sum(mass.values()), 1), "kg; fell:", sum(d > .1 for d in drop)); w.close()


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "check":
        from .building_check import main
        main(*a[2:])
    else: {"write": write, "judge": judge}[a[1]](*a[2:])
