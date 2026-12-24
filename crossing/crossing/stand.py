"""Would the robot miss because its stand bends?

A steel stand (base plate, square tube, top plate, four gussets) is drawn from five numbers by gmsh's CAD kernel, solved with quadratic
tetrahedra, and reduced to six springs at the robot's feet. The loads the robot really makes (from `robot_check`) then move the
hand. The column alone is checked against the beam formula, because a finite element answer needs a second opinion too."""
from __future__ import annotations
import json
import sys
import numpy as np

E, NU, RHO, YIELD = 210e9, .3, 7850.0, 355e6            # structural steel S355, the grade in the lab's own IFC file


def solid(side, wall, H=.60, plate=.012, foot=.30, top=.22, gusset=.0, size=.012, step=None):
    """The stand as tetrahedra (points, cells). It stands on z = 0 and is held by a ring round each of four M12 bolts."""
    import gmsh
    gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0); gmsh.model.add("stand"); o = gmsh.model.occ; box = lambda a, b: o.addBox(*a, *[y - x for x, y in zip(a, b)]); h = side / 2; i = h - wall
    parts = [box((-foot / 2,) * 2 + (0,), (foot / 2,) * 2 + (plate,)), box((-top / 2,) * 2 + (H - plate,), (top / 2,) * 2 + (H,))]; tube = o.cut([(3, box((-h, -h, plate), (h, h, H - plate)))], [(3, box((-i, -i, plate), (i, i, H - plate)))])[0]
    if gusset:
        for k in range(4):
            r = h + min(gusset, foot / 2 - h - .005); w = .004; z = plate; p = [o.addPoint(h, -w, z), o.addPoint(r, -w, z), o.addPoint(h, -w, z + gusset)]; l = [o.addLine(p[a], p[(a + 1) % 3]) for a in range(3)]; f = o.addPlaneSurface([o.addCurveLoop(l)]); g = [x for x in o.extrude([(2, f)], 0, 2 * w, 0) if x[0] == 3]; o.rotate(g, 0, 0, 0, 0, 0, 1, k * np.pi / 2); parts += [g[0][1]]
    s = o.fuse([(3, parts[0])], [(3, p) for p in parts[1:]] + tube)[0]; b = foot / 2 - .03
    s = o.cut(s, [(3, o.addCylinder(x, y, -.01, 0, 0, .05, .0065)) for x in (-b, b) for y in (-b, b)])[0]; o.synchronize()
    if step: gmsh.write(str(step))
    gmsh.option.setNumber("Mesh.MeshSizeMax", size); gmsh.option.setNumber("Mesh.MeshSizeMin", size / 4); gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 10); gmsh.option.setNumber("Mesh.Algorithm3D", 10); gmsh.model.mesh.generate(3)
    t, x, _ = gmsh.model.mesh.getNodes(); T = gmsh.model.mesh.getElementsByType(4)[1]; at = np.zeros(int(t.max()) + 1, int); at[t.astype(int)] = np.arange(len(t)); P = x.reshape(-1, 3); C = at[T.astype(int)].reshape(-1, 4); gmsh.finalize(); used = np.unique(C); back = np.full(len(P), -1); back[used] = np.arange(len(used)); return P[used], back[C]


def _solve(K, F):
    """A direct solver: thin steel walls are too stiff one way and too soft the other for an iterative one."""
    try:
        from pypardiso import PyPardisoSolver
        return PyPardisoSolver(mtype=11).solve(K, F)
    except ImportError:
        from scipy.sparse.linalg import splu
        return splu(K.tocsc()).solve(F)


def springs(P, C, H=.60, foot=.30, pad=.095):
    """Six unit loads on the robot's round foot. Returns the 6x6 compliance (metres and radians per N and N m) and the solution."""
    from skfem import Basis, BilinearForm, ElementTetP2, ElementVector, FacetBasis, LinearForm, MeshTet
    from skfem.helpers import ddot, div, sym_grad
    m = MeshTet(P.T, C.T); e = ElementVector(ElementTetP2()); b = Basis(m, e, intorder=2); lam, mu = E * NU / (1 + NU) / (1 - 2 * NU), E / 2 / (1 + NU)
    K = BilinearForm(lambda u, v, w: lam * div(u) * div(v) + 2 * mu * ddot(sym_grad(u), sym_grad(v))).assemble(b); fb = FacetBasis(m, e, facets=m.facets_satisfying(lambda x: (x[2] > H - 1e-6) & (x[0] ** 2 + x[1] ** 2 < pad ** 2), boundaries_only=True), intorder=4)
    x = fb.global_coordinates().value; w = fb.dx; A = w.sum(); J = ((x[0] ** 2 + x[1] ** 2) * w).sum(); I = np.array([(x[1] ** 2 * w).sum(), (x[0] ** 2 * w).sum()])
    unit = [lambda v, w: v[0] / A, lambda v, w: v[1] / A, lambda v, w: v[2] / A, lambda v, w: v[2] * w.x[1] / I[0], lambda v, w: -v[2] * w.x[0] / I[1], lambda v, w: (v[1] * w.x[0] - v[0] * w.x[1]) / J]; F = np.array([LinearForm(f).assemble(fb) for f in unit]); r = foot / 2 - .03
    held = b.get_dofs(lambda x: (x[2] < 1e-6) & (np.hypot(abs(x[0]) - r, abs(x[1]) - r) < .0135)); I_ = b.complement_dofs(held); Kf = K[I_][:, I_].tocsr(); X = np.zeros((6, b.N)); X[:, I_] = _solve(Kf, F[:, I_].T).T
    if np.linalg.norm(Kf @ X[:, I_].T - F[:, I_].T) > 1e-8 * np.linalg.norm(F[:, I_]): raise RuntimeError("the linear solver did not converge")
    return F @ X.T, (b, X, m, lam, mu)


def stress(sol, load):
    """Von Mises stress at the corners for one load (six numbers at the robot's feet)."""
    b, X, m, lam, mu = sol; G = b.interpolate(np.asarray(load) @ X).grad; e = (G + np.swapaxes(G, 0, 1)) / 2; tr = e[0, 0] + e[1, 1] + e[2, 2]; s = 2 * mu * e + lam * np.einsum("ij,...->ij...", np.eye(3), tr); s = s - np.einsum("ij,...->ij...", np.eye(3), (s[0, 0] + s[1, 1] + s[2, 2]) / 3); vm = np.sqrt(1.5 * (s * s).sum((0, 1))); V = b.dx.sum(1); cell = (vm * b.dx).sum(1) / V; at, w = np.zeros(m.p.shape[1]), np.zeros(m.p.shape[1])
    for c in m.t: np.add.at(at, c, cell * V); np.add.at(w, c, V)
    return at / w, float(vm.max())


def column(side, wall, L):
    """What the beam formula says the tube alone gives, for a sideways push at its top and for a moment."""
    i = side - 2 * wall; I = (side ** 4 - i ** 4) / 12; G = E / 2 / (1 + NU); A = side ** 2 - i ** 2; return {"push": L ** 3 / 3 / E / I + L / (G * A * .44), "moment": L / E / I, "moment_push": L ** 2 / 2 / E / I}


def miss(C, load, hand):
    """How far the hand moves when the feet move: shift plus tilt times reach. `load` is on the stand, metres out."""
    u = load @ C.T; return u[:, :3] + np.cross(u[:, 3:], hand)


def first_ring(C, urdf, q):
    """The lowest note of robot on stand, Hz: the robot frozen in a pose, riding on the six springs."""
    import pinocchio as pin
    from .robot_check import model
    from scipy.linalg import eigh
    m = model(urdf); d = m.createData(); pin.forwardKinematics(m, d, q); I = sum((d.oMi[i].act(m.inertias[i]) for i in range(1, m.njoints)), m.inertias[0]); M = I.matrix(); return float(np.sqrt(eigh(np.linalg.inv((C + C.T) / 2), M, eigvals_only=True)[0]) / 2 / np.pi)


STANDS = {"light": (.08, .003, .0), "light_gussets": (.08, .003, .09), "sturdy": (.15, .006, .0)}   # tube side, wall, gusset height, metres


def study(robot_npz, urdf, result, step=None, size=.012):
    d = np.load(robot_npz); t = d["t"]; load, hand = d["ref"], d["hand"] + 0; k = t > .5; rows = {}
    for name, a in STANDS.items():
        P, T = solid(a[0], a[1], gusset=a[2], size=float(size), step=(step and name == "light_gussets" and step) or None); C, sol = springs(P, T); u = miss(C, load, hand); base = u[0]; e = np.linalg.norm(u - base, axis=1)[k] * 1000; i = int(np.linalg.norm(load[:, 3:5], axis=1)[k].argmax()) + int(np.argmax(k)); s, peak = stress(sol, load[i]); v = abs(np.einsum("ij,ij->i", np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), P[T[:, 3]] - P[T[:, 0]])).sum() / 6
        pick, place = [int(np.argmin(abs(t - x))) for x in (5.8, 11.9)]
        rows[name] = {"tube_mm": [1000 * a[0], 1000 * a[1]], "gusset_mm": 1000 * a[2], "kg": v * RHO, "tetrahedra": len(T), "unknowns": int(sol[0].N), "miss_max_mm": float(e.max()), "miss_at_pick_mm": 1000 * float(np.linalg.norm(u[pick] - base)), "miss_at_place_mm": 1000 * float(np.linalg.norm(u[place] - base)), "stress_MPa": float(np.percentile(s, 99.9)) / 1e6, "first_ring_Hz": first_ring(C, urdf, d["q"][pick]), "tilt_per_Nm_urad": 1e6 * float(C[4, 4]), "column_only_urad": 1e6 * column(a[0], a[1], .576)["moment"], "asymmetry": float(abs(C - C.T).max() / abs(C).max())}; print(name, json.dumps(rows[name]), flush=True)
        np.savez(str(result).replace(".json", f"-{name}.npz"), P=P, T=T, stress=s, C=C, miss=u - base, t=t, load=load[i], X=(load[i] @ sol[1])[sol[0].nodal_dofs].T)
    json.dump(rows, open(result, "w"), indent=1); return rows


if __name__ == "__main__": study(*sys.argv[1:])
