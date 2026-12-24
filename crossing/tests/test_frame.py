"""The frame solver against formulas any engineer can check, and against OpenSees when it is installed."""
import numpy as np
import pytest
from crossing.frame import KAPPA, Frame, opensees

E, G, R, L = 12.6e9, 6.5e8, .1, 4.0
A, I = np.pi * R ** 2, np.pi * R ** 4 / 4


def column(n=16, axis=(0, 0, 1), top=None):
    fix = np.zeros((n + 1, 6), bool); fix[0] = True
    if top is not None: fix[-1] = top
    return Frame(np.linspace(0, L, n + 1)[:, None] * np.array(axis, float), [(i, i + 1) for i in range(n)], [R] * n, E, G, 460, fix)


@pytest.mark.parametrize("axis,load", [((1, 0, 0), 2), ((0, 0, 1), 0), ((0, 1, 0), 0)])
def test_cantilever_tip(axis, load):
    f = column(axis=axis); F = np.zeros((17, 6)); F[-1, load] = 1000
    assert f.solve(F)[-1, load] == pytest.approx(1000 * L ** 3 / 3 / E / I + 1000 * L / (KAPPA * A * G), rel=1e-8)


def test_root_moment_and_stretch():
    f = column(); F = np.zeros((17, 6)); F[-1] = [1000, 0, 5000, 0, 0, 0]; u = f.solve(F); s = f.forces(u)
    assert u[-1, 2] == pytest.approx(5000 * L / E / A, rel=1e-8); assert np.hypot(s[0, 4], s[0, 5]) == pytest.approx(1000 * L, rel=1e-8); assert s[0, 6] == pytest.approx(5000, rel=1e-8)


def test_euler_buckling():
    f = column(); F = np.zeros((17, 6)); F[-1, 2] = -1000; P = np.pi ** 2 * E * I / (2 * L) ** 2; P /= 1 + P / (KAPPA * A * G)
    assert f.buckling(f.solve(F)) * 1000 == pytest.approx(P, rel=2e-3)
    F[-1, 2] = 1000; assert f.buckling(f.solve(F)) > 1e6 or np.isinf(f.buckling(f.solve(F)))


def test_first_period():
    f = column(40); w = 1.8751 ** 2 * np.sqrt(E * I / (460 * A * L ** 4)); assert f.periods(1)[0] == pytest.approx(2 * np.pi / w, rel=1e-2)


def test_opensees_agrees_on_a_crooked_frame():
    pytest.importorskip("openseespy.opensees"); g = np.random.default_rng(3); X = np.cumsum(g.normal(size=(12, 3)), 0); B = [(i, i + 1) for i in range(11)] + [(0, 5), (3, 9), (2, 11)]; fix = np.zeros((12, 6), bool); fix[0] = True; fix[7, :3] = True
    f = Frame(X, B, g.uniform(.05, .2, len(B)), E, G, 460, fix); F = g.normal(size=(12, 6)) * 1000; F[fix] = 0; u, T = opensees(f, F, 2); assert np.allclose(f.solve(F), u, rtol=1e-6, atol=1e-9); assert np.allclose(f.periods(2), T, rtol=1e-3)
