"""The part the building was missing, ready to print:   python -m crossing.clip OUTDIR [SIZE_MM]

Omniverse showed that twelve glass panels of the lab touch nothing: 30 mm of air to every column. This clip bolts to the column with two
M10 screws and carries a panel's corner. The whole shape is one outline pushed straight up from the back plate, so a printer needs no
supports. Four clips hold a panel; the lower two carry the weight, all four share the wind."""
from __future__ import annotations
import json
import os
import sys
import zipfile
import numpy as np

# millimetres. x points from the column to the glass, y across the glass, z up
GAP, GLASS, PAD, BITE = 30.0, 30.0, 3.0, 25.0; PLATE, WIDE, TALL = 10.0, 110.0, 90.0; WALL, SHELF, RIB = 7.0, 10.0, 12.0; BOLT, BOLT_Y, BOLT_Z = 11.0, 40.0, 50.0; REACH = GAP + BITE; ROUND = 4.0; DROP = 10.0
PANEL = (4.2, 1.6, .03, 2500); WIND = 1000.0 * 1.2            # metres and kg/m3 from the building's own file; 40 m/s gust times a wall's pressure factor
WEIGHT_N = 1.35 * 9.81 * PANEL[0] * PANEL[1] * PANEL[2] * PANEL[3] / 2; WIND_N = 1.5 * WIND * PANEL[0] * PANEL[1] / 4
MATERIAL = {"aluminium AlSi10Mg, laser melted": {"E": 70e9, "nu": .33, "rho": 2670, "limit": 200e6 / 1.1, "limit_is": "yield 200 MPa, stress relieved (EOS data sheet), over 1.1"}, "nylon PA12, laser sintered": {"E": 1.65e9, "nu": .4, "rho": 930, "limit": 48e6 / 2 / 2.5, "limit_is": "tensile 48 MPa, halved for safety, over 2.5 for years of creep"}}


def draw(step=None, size=5.0):
    """(points mm, tetrahedra, surface triangles, exact volume mm3)."""
    import gmsh
    gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0); gmsh.model.add("clip"); o = gmsh.model.occ; h = GLASS / 2 + PAD; W = h + WALL
    plate = o.addBox(0, -WIDE / 2, -SHELF - DROP, PLATE, WIDE, TALL + SHELF + DROP); u = o.addBox(0, -W, -SHELF, REACH, 2 * W, TALL + SHELF); rib = o.addBox(0, -RIB / 2, -SHELF - DROP, REACH, RIB, DROP + 1)
    s = o.fuse([(3, plate)], [(3, u), (3, rib)])[0]; s = o.cut(s, [(3, o.addBox(PLATE, -h, 0, REACH, 2 * h, TALL + 1))])[0]
    p = [o.addPoint(*v) for v in ((PLATE, -W - 1, -SHELF - DROP - 1), (REACH + 1, -W - 1, -SHELF - DROP - 1), (REACH + 1, -W - 1, -SHELF))]; f = o.addPlaneSurface([o.addCurveLoop([o.addLine(p[i], p[(i + 1) % 3]) for i in range(3)])]); s = o.cut(s, [x for x in o.extrude([(2, f)], 0, 2 * W + 2, 0) if x[0] == 3])[0]
    s = o.cut(s, [(3, o.addCylinder(-1, y, BOLT_Z, PLATE + 2, 0, 0, BOLT / 2)) for y in (-BOLT_Y, BOLT_Y)])[0]; o.synchronize(); assert len(s) == 1
    inner = [e[1] for e in gmsh.model.getEntities(1) if (lambda b: abs(b[3] - b[0]) > 20 and abs(b[1] - b[4]) < 1e-3 and abs(b[2] - b[5]) < 1e-3 and abs(abs(b[1]) - h) < 1e-3 and abs(b[2]) < 1e-3)(gmsh.model.getBoundingBox(*e))]      # glass-side corners where cheek meets shelf
    inner += [e[1] for e in gmsh.model.getEntities(1) if (lambda b: abs(b[0] - PLATE) < 1e-3 and abs(b[3] - PLATE) < 1e-3 and ((abs(b[2]) < 1e-3 and abs(b[5]) < 1e-3 and b[4] - b[1] > 20) or (b[5] - b[2] > 40 and abs(b[1] - b[4]) < 1e-3 and abs(abs(b[1]) - h) < 1e-3)))(gmsh.model.getBoundingBox(*e))]
    s = o.fillet([s[0][1]], inner, [ROUND]); o.synchronize(); vol = o.getMass(3, s[0][1])
    if step: gmsh.write(str(step))
    gmsh.option.setNumber("Mesh.MeshSizeMax", size); gmsh.option.setNumber("Mesh.MeshSizeMin", size / 5); gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 24); gmsh.option.setNumber("Mesh.Algorithm3D", 10); gmsh.model.mesh.generate(3)
    t, x, _ = gmsh.model.mesh.getNodes(); at = np.zeros(int(t.max()) + 1, int); at[t.astype(int)] = np.arange(len(t)); P = x.reshape(-1, 3); T = at[gmsh.model.mesh.getElementsByType(4)[1].astype(int)].reshape(-1, 4); S = at[gmsh.model.mesh.getElementsByType(2)[1].astype(int)].reshape(-1, 3); gmsh.finalize(); use = np.unique(T); new = np.full(len(P), -1); new[use] = np.arange(len(use)); return P[use], new[T], new[S], vol


def bend(P, T, mat, held, pushes):
    """Linear elasticity with quadratic tetrahedra, SI units. `held(x)` picks the fixed surface, `pushes` is a list of load
    cases, each [(where(x), force)]. For every case: corner displacements, von Mises stress per corner, and the force the fixings feel."""
    from skfem import Basis, BilinearForm, ElementTetP2, ElementVector, FacetBasis, LinearForm, MeshTet
    from skfem.helpers import ddot, div, sym_grad
    from .stand import _solve
    m = MeshTet(P.T, T.T); e = ElementVector(ElementTetP2()); b = Basis(m, e, intorder=2); E, nu = mat["E"], mat["nu"]; lam, mu = E * nu / (1 + nu) / (1 - 2 * nu), E / 2 / (1 + nu); K = BilinearForm(lambda u, v, w: lam * div(u) * div(v) + 2 * mu * ddot(sym_grad(u), sym_grad(v))).assemble(b).tocsr(); F = np.zeros((len(pushes), b.N))
    for k, push in enumerate(pushes):
        for where, f in push: fb = FacetBasis(m, e, facets=m.facets_satisfying(where, boundaries_only=True), intorder=4); A = fb.dx.sum(); assert A > 0, "nothing to push on"; F[k] += LinearForm(lambda v, w: sum(v[i] * f[i] for i in range(3)) / A).assemble(fb)
    I = b.complement_dofs(b.get_dofs(held)); U = np.zeros_like(F); U[:, I] = _solve(K[I][:, I].tocsr(), F[:, I].T.copy(order="F")).T.reshape(len(pushes), -1); return [_read(b, m, P, K @ u - f, u, lam, mu) for u, f in zip(U, F)]


def _read(b, m, P, R, u, lam, mu):
    G = b.interpolate(u).grad; s = (G + np.swapaxes(G, 0, 1)) * mu; s = s - np.einsum("ij,...->ij...", np.eye(3), (s[0, 0] + s[1, 1] + s[2, 2]) / 3); vm = np.sqrt(1.5 * (s * s).sum((0, 1))); V = b.dx.sum(1); c = (vm * b.dx).sum(1) / V; at, w = np.zeros(len(P)), np.zeros(len(P))
    for q in m.t: np.add.at(at, q, c * V); np.add.at(w, q, V)
    return u[b.nodal_dofs].T, at / w, np.array([R[b.nodal_dofs[i]].sum() + (R[b.edge_dofs[i]].sum() if len(b.edge_dofs) else 0) for i in range(3)])


def write_3mf(path, P, S, name):
    """A 3MF file, the format printers read, straight from the 3MF core specification. Millimetres."""
    v = "".join(f'<vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}"/>' for x, y, z in P); t = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in S)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'); z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr("3D/3dmodel.model", f'<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><metadata name="Title">{name}</metadata><resources><object id="1" type="model"><mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh></object></resources><build><item objectid="1"/></build></model>')


def printable(P, S):
    """What a print shop asks first. The part stands on its back plate: x is up."""
    import trimesh
    t = trimesh.Trimesh(P, S, process=False); n = t.face_normals; low = t.triangles_center[:, 0] < .01; steep = (n[:, 0] < -np.cos(np.radians(45)) - 1e-6) & ~low; return {"closed": bool(t.is_watertight), "one_piece": len(t.split()) == 1, "volume_cm3": t.volume / 1000, "box_mm": np.ptp(P[:, [1, 2, 0]], 0).round(1).tolist(), "overhang_area_mm2": float(t.area_faces[steep].sum()), "thinnest_wall_mm": min(WALL, SHELF, PLATE, RIB)}


def main(outdir, size=6.0):
    os.makedirs(outdir, exist_ok=True); f = lambda n: os.path.join(outdir, n); P, T, S, vol = draw(f("glass-clip.step"), float(size)); used = np.unique(S); new = np.full(len(P), -1); new[used] = np.arange(len(used)); Q, S2 = P[used], new[S]; c = np.einsum("ij,ij->i", Q[S2[:, 0]], np.cross(Q[S2[:, 1]], Q[S2[:, 2]])).sum(); S2 = S2 if c > 0 else S2[:, ::-1]; up = Q[:, [1, 2, 0]]; up = up - up.min(0); write_3mf(f("glass-clip.3mf"), up, S2, "Glass clip, 30 mm gap"); r = {"print": printable(Q, S2), "cad_volume_cm3": vol / 1000, "loads_N": {"weight_on_a_lower_clip": WEIGHT_N, "wind_on_each_clip": WIND_N, "factors": "1.35 weight, 1.5 wind"}, "tetrahedra": len(T), "materials": {}}
    rim = lambda x: (x[0] < PLATE / 1000 + 1e-6) & (np.minimum(np.hypot(x[1] - BOLT_Y / 1000, x[2] - BOLT_Z / 1000), np.hypot(x[1] + BOLT_Y / 1000, x[2] - BOLT_Z / 1000)) < .010); h = (GLASS / 2 + PAD) / 1000
    seat = lambda x: (abs(x[2]) < 1e-6) & (x[0] > GAP / 1000); cheek = lambda x: (abs(x[1] - h) < 1e-6) & (x[0] > GAP / 1000) & (x[2] > .01)
    for n, m in MATERIAL.items():
        row = {}; cases = {"weight": [(seat, (0, 0, -WEIGHT_N))], "weight and wind": [(seat, (0, 0, -WEIGHT_N)), (cheek, (0, WIND_N, 0))]}
        for (case, push), (u, s, R) in zip(cases.items(), bend(P / 1000, T, m, rim, list(cases.values()))):
            want = np.sum([p[1] for p in push], 0); row[case] = {"peak_stress_MPa": float(np.sort(s)[-3:].mean()) / 1e6, "strength_used": float(np.sort(s)[-3:].mean() / m["limit"]), "sag_mm": float(-u[:, 2].min() * 1000), "worst_move_mm": float(np.linalg.norm(u, axis=1).max() * 1000), "balance_error_N": float(np.abs(R + want).max())}
            if n.startswith("alu"): np.savez(f(f"clip-{case.replace(' ', '-')}.npz"), P=P, T=T, S=S, u=u, stress=s)
        r["materials"][n] = {"grams": vol / 1e9 * m["rho"] * 1000, "limit": m["limit_is"], **row}
    json.dump(r, open(f("clip.json"), "w"), indent=1); print(json.dumps(r, indent=1)); return r


def fit(src, out):
    """The same building with four clips on every glass panel."""
    from . import blend
    X = blend.start(); P, _, S, _ = draw(None, 40.0); use = np.unique(S); new = np.full(len(P), -1); new[use] = np.arange(len(use)); P, S = P[use] / 1000, new[S]
    if np.einsum("ij,ij->i", P[S[:, 0]], np.cross(P[S[:, 1]], P[S[:, 2]])).sum() < 0: S = S[:, ::-1]
    L, k = [], 0
    for e in X.read_building(src):
        n = e["data"]["Name"]
        if not n.startswith("Glass panel"): continue
        q = np.array(e["points"])[:, [0, 2, 1]] * [1, -1, 1]; lo, hi = q.min(0), q.max(0); y = (lo[1] + hi[1]) / 2
        for right in (0, 1):
            for top in (0, 1):
                R = np.diag([-1.0 if right else 1.0, 1.0, 1.0]) @ np.diag([1.0, 1.0, -1.0 if top else 1.0]); R[1, 1] = np.linalg.det(R); V = P @ R.T + [hi[0] + GAP / 1000 if right else lo[0] - GAP / 1000, y, hi[2] + PAD / 1000 if top else lo[2] - PAD / 1000]; k += 1; M = lambda a, b: f'      <MetadataString containerField="value" name="{a}" value=\'"{b}"\'/>'
                L += [f'   <Shape DEF="CLIP{k:02d}">', '     <MetadataSet containerField="metadata" name="IfcDiscreteAccessory" reference="IFC4">', M("Name", f"Clip {n[12:]} {'right' if right else 'left'} {'top' if top else 'bottom'}"), M("Material", "Aluminium AlSi10Mg"), '      <MetadataDouble containerField="value" name="Density" value="2670"/>', M("DensitySource", "data sheet"), '     </MetadataSet>', '     <Appearance><Material diffuseColor=".95 .45 .19"/></Appearance>', f'     <IndexedTriangleSet solid="false" normalPerVertex="false" index="{" ".join(map(str, S.ravel()))}"><Coordinate point="{" ".join(f"{x:.6g}" for x in V.ravel())}"/></IndexedTriangleSet>', '   </Shape>']
    t = open(src, encoding="utf-8").read(); i = t.rindex("  </Transform>"); open(out, "w", encoding="utf-8").write(t[:i] + "\n".join(L) + "\n" + t[i:]); print(k, "clips", len(S), "triangles each")


if __name__ == "__main__": fit(*sys.argv[2:]) if sys.argv[1] == "fit" else main(*sys.argv[1:])
