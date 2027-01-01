"""The finite element part against a beam formula, and the clip against what a print shop asks."""
import numpy as np
import pytest
pytest.importorskip("gmsh"); pytest.importorskip("skfem")
from crossing import clip


def test_cantilever_against_beam_formula():
    import gmsh
    L, b, h = 200.0, 10.0, 20.0; gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0); gmsh.model.occ.addBox(0, 0, 0, L, b, h); gmsh.model.occ.synchronize(); gmsh.option.setNumber("Mesh.MeshSizeMax", 8); gmsh.model.mesh.generate(3); t, x, _ = gmsh.model.mesh.getNodes(); at = np.zeros(int(t.max()) + 1, int); at[t.astype(int)] = np.arange(len(t)); T = at[gmsh.model.mesh.getElementsByType(4)[1].astype(int)].reshape(-1, 4); P = x.reshape(-1, 3) / 1000; gmsh.finalize()
    m = {"E": 70e9, "nu": .33}; F = 100.0; u, s, R = clip.bend(P, T, m, lambda x: x[0] < 1e-9, [[(lambda x: x[0] > L / 1000 - 1e-9, (0, 0, -F))]])[0]; I = b * h ** 3 / 12 * 1e-12; G = m["E"] / 2 / 1.33; want = F * .2 ** 3 / 3 / m["E"] / I + F * .2 / (5 / 6 * G * b * h * 1e-6)
    assert -u[P[:, 0] > .2 - 1e-9, 2].mean() == pytest.approx(want, rel=.01); assert R == pytest.approx([0, 0, F], abs=1e-6)


def test_clip_is_printable(tmp_path):
    trimesh = pytest.importorskip("trimesh"); P, T, S, vol = clip.draw(tmp_path / "c.step", 12); use = np.unique(S); new = np.full(len(P), -1); new[use] = np.arange(len(use)); Q, F = P[use], new[S]; t = trimesh.Trimesh(Q, F, process=False); F = F if t.volume > 0 else F[:, ::-1]; r = clip.printable(Q, F)
    assert r["closed"] and r["one_piece"] and r["overhang_area_mm2"] == 0; assert r["volume_cm3"] == pytest.approx(vol / 1000, rel=5e-3)
    clip.write_3mf(tmp_path / "c.3mf", Q, F, "c"); g = trimesh.load(tmp_path / "c.3mf"); g = g.to_geometry() if hasattr(g, "to_geometry") else g.dump(True); assert g.is_watertight and g.volume == pytest.approx(r["volume_cm3"] * 1000, rel=1e-5)
