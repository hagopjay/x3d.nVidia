"""A small frame solver: straight round Timoshenko beams in space, dead loads, vibration and buckling. NumPy and SciPy only.

It exists so that OpenSees can disagree with it (`opensees` below). Both get the same nodes and beams and share no code."""
from __future__ import annotations
import numpy as np
import scipy.sparse as sp

KAPPA = 0.9        # shear area of a solid round section over its area


class Frame:
    """xyz (n,3); beams (m,2) node pairs; radius, E, G, rho per beam; fix (n,6) booleans; mass (n,) extra lumps."""

    def __init__(self, xyz, beams, radius, E, G, rho, fix, mass=None):
        self.xyz, self.beams, self.r = np.asarray(xyz, float), np.asarray(beams, int), np.asarray(radius, float); m = len(self.beams); self.E, self.G, self.rho = (np.broadcast_to(np.asarray(v, float), m) for v in (E, G, rho)); self.fix = np.asarray(fix, bool); self.lump = np.zeros(len(self.xyz)) if mass is None else np.asarray(mass, float)
        d = self.xyz[self.beams[:, 1]] - self.xyz[self.beams[:, 0]]; self.L = np.linalg.norm(d, axis=1); x = d / self.L[:, None]; up = np.where(np.abs(x[:, 2:]) < .9, [[0, 0, 1.0]], [[1.0, 0, 0]]); y = np.cross(up, x); y /= np.linalg.norm(y, axis=1)[:, None]; self.R = np.stack([x, y, np.cross(x, y)], 1); self.A = np.pi * self.r ** 2; self.I = np.pi * self.r ** 4 / 4
        T = np.zeros((m, 12, 12))
        for k in range(4): T[:, 3 * k:3 * k + 3, 3 * k:3 * k + 3] = self.R
        self.T = T; self.free = np.flatnonzero(~self.fix.ravel()); self.K = self._sum(self._ke()); self._lu = None

    def _sum(self, ke):
        g = np.einsum("nji,njk,nkl->nil", self.T, ke, self.T); d = (6 * self.beams[:, :, None] + np.arange(6)).reshape(len(g), 12); i = np.repeat(d, 12, 1).ravel(); j = np.tile(d, (1, 12)).ravel(); n = 6 * len(self.xyz); return sp.csr_matrix((g.ravel(), (i, j)), (n, n))[self.free][:, self.free]

    def _ke(self):
        k = np.zeros((len(self.L), 12, 12)); L, E, G, A, I = self.L, self.E, self.G, self.A, self.I; f = 12 * E * I / (G * KAPPA * A * L ** 2); b = E * I / (1 + f)
        def put(i, j, v): k[:, i, j] = v; k[:, j, i] = v
        for i, v in ((0, E * A / L), (3, 2 * G * I / L)): put(i, i, v); put(i + 6, i + 6, v); put(i, i + 6, -v)
        for w, t, s in ((1, 5, 1), (2, 4, -1)):
            put(w, w, 12 * b / L ** 3); put(w + 6, w + 6, 12 * b / L ** 3); put(w, w + 6, -12 * b / L ** 3); put(w, t, s * 6 * b / L ** 2); put(w, t + 6, s * 6 * b / L ** 2); put(w + 6, t, -s * 6 * b / L ** 2); put(w + 6, t + 6, -s * 6 * b / L ** 2); put(t, t, (4 + f) * b / L); put(t + 6, t + 6, (4 + f) * b / L); put(t, t + 6, (2 - f) * b / L)
        return k

    def solve(self, F):
        from scipy.sparse.linalg import splu
        if self._lu is None: self._lu = splu(self.K.tocsc())
        u = np.zeros(self.fix.size); u[self.free] = self._lu.solve(np.asarray(F, float).ravel()[self.free]); return u.reshape(-1, 6)

    def forces(self, u):
        """End forces of every beam in its own axes: (m, 12) N and N m."""
        d = u[self.beams].reshape(len(self.L), 12); return np.einsum("nij,njk,nk->ni", self._ke(), self.T, d)

    def masses(self):
        m = self.rho * self.A * self.L / 2; M = self.lump.copy(); np.add.at(M, self.beams[:, 0], m); np.add.at(M, self.beams[:, 1], m); return M

    def periods(self, n=3):
        """The slowest natural periods, seconds."""
        from scipy.sparse.linalg import eigsh
        M = self.masses(); d = np.zeros((len(M), 6)); d[:, :3] = M[:, None]; d[:, 3:] = 1e-6 * M.max(); w = eigsh(self.K, n, sp.diags(d.ravel()[self.free]), sigma=0, which="LM")[0]; return 2 * np.pi / np.sqrt(np.sort(w))

    def buckling(self, u, n=1):
        """How many times this load could grow before the frame buckles, linear estimate. inf when nothing is in compression."""
        from scipy.sparse.linalg import eigsh, LinearOperator
        N = -self.forces(u)[:, 0]; L = self.L; k = np.zeros((len(L), 12, 12))
        def put(i, j, v): k[:, i, j] = v; k[:, j, i] = v
        for w, t, s in ((1, 5, 1), (2, 4, -1)):
            a = N / 30 / L; put(w, w, 36 * a); put(w + 6, w + 6, 36 * a); put(w, w + 6, -36 * a); put(w, t, s * 3 * L * a); put(w, t + 6, s * 3 * L * a); put(w + 6, t, -s * 3 * L * a); put(w + 6, t + 6, -s * 3 * L * a); put(t, t, 4 * L * L * a); put(t + 6, t + 6, 4 * L * L * a); put(t, t + 6, -L * L * a)
        KG = self._sum(k); self.solve(np.zeros(self.fix.size)); mu = eigsh(-KG, n, self.K, Minv=LinearOperator(KG.shape, self._lu.solve), which="LA", return_eigenvectors=False); return 1 / mu.max() if mu.max() > 0 else np.inf


def opensees(f, F, periods=0):
    """The same frame and loads in OpenSees: displacements, and the slowest periods if asked."""
    import openseespy.opensees as o
    o.wipe(); o.model("basic", "-ndm", 3, "-ndf", 6)
    for i, p in enumerate(f.xyz): o.node(i, *map(float, p))
    for i in np.flatnonzero(f.fix.any(1)): o.fix(int(i), *[int(v) for v in f.fix[i]])
    for i, (a, b) in enumerate(f.beams):
        o.geomTransf("Linear", i, *map(float, f.R[i, 2])); A, I = float(f.A[i]), float(f.I[i]); o.element("ElasticTimoshenkoBeam", i, int(a), int(b), float(f.E[i]), float(f.G[i]), A, 2 * I, I, I, KAPPA * A, KAPPA * A, i)
    o.timeSeries("Linear", 1); o.pattern("Plain", 1, 1)
    for i, v in enumerate(np.asarray(F).reshape(-1, 6)):
        if v.any(): o.load(i, *map(float, v))
    o.constraints("Plain"); o.numberer("RCM"); o.system("UmfPack"); o.test("NormDispIncr", 1e-9, 5); o.algorithm("Linear"); o.integrator("LoadControl", 1.0); o.analysis("Static"); assert o.analyze(1) == 0; u = np.array([o.nodeDisp(i) for i in range(len(f.xyz))]); T = None
    if periods:
        M = f.masses(); e = 1e-6 * M.max()
        for i, m in enumerate(M): o.mass(i, float(m), float(m), float(m), e, e, e)
        T = 2 * np.pi / np.sqrt(np.array(o.eigen(periods)))
    o.wipe(); return u, T
