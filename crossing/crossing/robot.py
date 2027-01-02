"""Proof 1: a robot crosses from X3D to Omniverse and stays the same robot.

    python -m crossing.robot write HUB.x3d OUT.usda       in Blender's Python
    python -m crossing.robot judge OUT.usda PLAN.json OUT.npz     in Omniverse's Python
    python -m crossing.robot check ROBOT.urdf PLAN.json OUT.npz RESULT.json   in Blender's Python (Pinocchio)

`check` never reads our own files: it takes the maker's URDF into Pinocchio, a separate dynamics library, and compares the mass
matrix, the weight each motor holds, the path of the hand and the load on the floor."""
from __future__ import annotations
import json
import sys
import numpy as np

ARM = [f"fer_joint{i}" for i in range(1, 8)]; FINGERS = ["fer_finger_joint1", "fer_finger_joint2"]
GAINS = {**{j: (6e4, 6e2) for j in ARM[:4]}, **{j: (2e4, 1.2e2) for j in ARM[4:]}, **{j: (4e3, 80) for j in FINGERS}}   # N m/rad and N m s/rad (fingers N/m): stiff, so the arm follows its plan
DT, SUB = 1 / 240, 4; POSES = 60


def plan(path):
    """The recorded plan at 240 Hz: joint angles, joint speeds, when the cube is held."""
    from scipy.interpolate import CubicSpline
    d = json.load(open(path)); t = np.array(d["t"]); q = np.array(d["q"]); u = np.arange(0, t[-1], DT); s = CubicSpline(t, q); held = np.interp(u, t, np.array(d["carry"], float)) > .5; return u, s(u), s(u, 1), s(u, 2), held, d


def poses(limits):
    r = np.random.default_rng(7); lo, hi = np.array(limits).T; return lo + (hi - lo) * r.random((POSES, len(lo)))


def write(hub, out):
    from . import blend
    X = blend.start()
    import bpy
    X.import_robot(hub, drive=GAINS); sc = bpy.context.scene

    def box(name, size, at, kind, mass, mu, rgb):
        me = X._new_mesh(name, [(a * size[0] / 2, b * size[1] / 2, c * size[2] / 2) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = at
        me.materials.append(X._material(name, rgb)); rb = X._rigid(o, kind, "BOX", mass); rb.friction = mu; rb.linear_damping = rb.angular_damping = 0; return o
    box("cube", (.05, .05, .05), (.56, -.28, .025), "ACTIVE", .35, 1.0, (1, .55, .05)); box("floor", (2.4, 2.4, .05), (0, 0, -.025), "PASSIVE", 1, 1.0, (.2, .22, .26))
    for o in list(sc.objects):       # the floor stops at the robot's own base plate
        if o.name in ("fer_leftfinger", "fer_rightfinger"): o.rigid_body.friction = 1.0
    blend.write(out); print(*X.report(), sep="\n")


def judge(usd, planfile, out):
    from .omni import World
    w = World(usd); J = "ARTICULATION_JOINT"; K = "ARTICULATION_LINK"; order = [p.split("/")[-1] for p in w.get(J, "jointPosition")["jointPosition"][0]]
    m = w.get(K, "mass")["mass"]; lim = w.get(J, "jointLimit")["jointLimit"]; lim = {p.split("/")[-1]: v * (np.pi / 180 if "finger" not in p else 1) for p, v in zip(*lim)}
    res = {"links": np.array([p.split("/")[-1] for p in m[0]]), "mass": m[1], "order": np.array(order), "limits": np.array([lim[j] for j in order])}
    unit = lambda j: 180 / np.pi if "finger" not in j else 1.0

    def set_state(a, v):
        w.put(J, "jointPosition", lambda p: a[order.index(p.split("/")[-1])] * unit(p)); w.put(J, "jointVelocity", lambda p: v[order.index(p.split("/")[-1])] * unit(p))
    # 1. the robot itself: mass matrix and holding torques at random poses, read straight out of PhysX
    Q = poses(res["limits"]); M, G, X = [], [], []; w.step(1e-6)
    for a in Q:
        set_state(a, 0 * a); w.px.update_articulations_kinematic() if hasattr(w.px, "update_articulations_kinematic") else None
        r = w.get("ARTICULATION", "massMatrix", "gravityForce"); M.append(r["massMatrix"][1][0]); G.append(r["gravityForce"][1][0]); X.append(w.get(K, "position", "orientation"))
    res |= {"Q": Q, "M": np.array(M), "G": np.array(G), "P": np.array([x["position"][1] for x in X]), "R": np.array([x["orientation"][1] for x in X]), "Plinks": np.array([p.split("/")[-1] for p in X[0]["position"][0]])}
    if planfile == "-": np.savez(out, **res); print("PhysX total", res["mass"].sum()); return
    # 2. the robot at work: motors follow the plan, the cube is held by friction alone
    u, q, qd, _, held, d = plan_np(planfile); col = [ARM.index(j) if j in ARM else 7 for j in order]; w.close(); w = World(usd); s0 = q[0][col]; set_state = None
    w.put(J, "jointPosition", lambda p: s0[order.index(p.split("/")[-1])] * unit(p)); w.put(J, "jointPositionTarget", lambda p: s0[order.index(p.split("/")[-1])] * unit(p))
    log = {k: [] for k in ("hand", "handR", "cube", "base", "q", "tau")}
    grip = np.where(q[:, 7] < .03, q[:, 7] - .006, q[:, 7])       # ask for 6 mm less than the cube is wide, so the fingers press
    for i in range(len(u)):
        a = np.r_[q[i, :7], grip[i]][col]; v = qd[i][col]; w.put(J, "jointPositionTarget", lambda p: a[order.index(p.split("/")[-1])] * unit(p)); w.put(J, "jointVelocityTarget", lambda p: (v[order.index(p.split("/")[-1])] if "finger" not in p else 0) * unit(p)); w.step(DT)
        if i % SUB: continue
        r = w.get(K, "position", "orientation", "linkIncomingJointForce"); n = [p.split("/")[-1] for p in r["position"][0]]; h = n.index("fer_hand"); b = [p.split("/")[-1] for p in r["linkIncomingJointForce"][0]].index("fer_link1")
        log["hand"].append(r["position"][1][h]); log["handR"].append(r["orientation"][1][h]); log["base"].append(r["linkIncomingJointForce"][1][b]); c = w.get("RIGID_BODY", "position", "orientation"); k = [p.split("/")[-1] for p in c["position"][0]].index("cube"); log["cube"].append(np.r_[c["position"][1][k], c["orientation"][1][k]])
        z = w.get(J, "jointPosition"); at = {p.split("/")[-1]: x / unit(p) for p, x in zip(*z["jointPosition"])}; log["q"].append([float(np.ravel(at[j])[0]) for j in order])
    res |= {k: np.array(v) for k, v in log.items() if v}; res["t"] = u[::SUB][:len(log["hand"])]; np.savez(out, **res); w.close(); print("PhysX total", res["mass"].sum(), "steps", len(u))


def plan_np(path):
    """`plan` without SciPy (Omniverse's Python has only NumPy): cubic Hermite through the 60 Hz samples."""
    d = json.load(open(path)); t = np.array(d["t"]); q = np.array(d["q"]); u = np.arange(0, t[-1], DT); m = np.gradient(q, t, axis=0); k = np.clip(np.searchsorted(t, u, "right") - 1, 0, len(t) - 2); h = (t[k + 1] - t[k])[:, None]; s = (u[:, None] - t[k][:, None]) / h; a, b, c, e = q[k], q[k + 1], m[k] * h, m[k + 1] * h
    x = (2 * s ** 3 - 3 * s ** 2 + 1) * a + (s ** 3 - 2 * s ** 2 + s) * c + (-2 * s ** 3 + 3 * s ** 2) * b + (s ** 3 - s ** 2) * e; v = ((6 * s ** 2 - 6 * s) * a + (3 * s ** 2 - 4 * s + 1) * c + (-6 * s ** 2 + 6 * s) * b + (3 * s ** 2 - 2 * s) * e) / h; acc = ((12 * s - 6) * a + (6 * s - 4) * c + (-12 * s + 6) * b + (6 * s - 2) * e) / h ** 2
    return u, x, v, acc, np.interp(u, t, np.array(d["carry"], float)) > .5, d


if __name__ == "__main__":
    {"write": write, "judge": judge}[sys.argv[1]](*sys.argv[2:]) if sys.argv[1] != "check" else __import__("crossing.robot_check", fromlist=["main"]).main(*sys.argv[2:])
