"""Read the wind solver's files and take from them what the scenes show. Everything leaves in the car frame: x forward, y left, z up, metres; speeds as shares of the wind speed.

mean file:  float32 (z, y, x, 4) = velocity / U and pressure coefficient Cp, averaged over the second half of the run; the wind runs along +x of the array, the car faces -x.
"""
import json, pathlib
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates


class Flow:
    def __init__(self, folder, name):
        folder, tag = pathlib.Path(folder), name.replace(" ", "-")
        i = json.loads((folder / "vox.json").read_text())
        self.nx, self.ny, self.nz = i["n"]
        self.dx, self.x0, self.y0 = i["cell"], i["x0"], i["y0"]
        self.frontal = i["shapes"][name]["frontal_m2"]
        shape = (self.nz, self.ny, self.nx)
        self.solid = np.fromfile(folder / f"vox-{tag}.bin", np.uint8).reshape(shape)[:, :, ::-1] > 0
        m = np.fromfile(folder / f"{tag}.mean", np.float32).reshape(*shape, 4)[:, :, ::-1]
        self.vel = m[..., :3] * np.float32([-1, 1, 1])          # car frame: still-air wind is (-1, 0, 0)
        self.cp = m[..., 3]
        self.force = np.loadtxt(folder / f"{tag}.force")

    def index(self, p):
        """Car-frame points to fractional (z, y, x) array indices."""
        p = np.asarray(p, float)
        return np.stack([p[..., 2] / self.dx - 0.5, (p[..., 1] - self.y0) / self.dx - 0.5, (p[..., 0] - self.x0) / self.dx - 0.5], 0)

    def drag(self):
        """(CdA, its standard error from eight blocks, lift ClA), m2, over the second half of the run."""
        h = self.force[len(self.force) // 2:] * self.dx ** 2
        b = h[: len(h) // 8 * 8].reshape(8, -1, 3).mean(1)
        return float(h[:, 0].mean()), float(b[:, 0].std(ddof=1) / 8 ** 0.5), float(h[:, 2].mean())

    def pressure_force(self):
        """Drag and lift from the averaged pressure alone, face by face over the solid cells: (drag area per column of cells from nose to tail, lift area). Independent of the solver's own force count."""
        cp, a = np.where(self.solid, 0, self.cp), self.dx ** 2
        s = self.solid
        ahead = s[:, :, :-1] & ~s[:, :, 1:]                      # open air on the nose side of a solid cell
        behind = ~s[:, :, :-1] & s[:, :, 1:]
        d = np.zeros(self.nx)
        d[:-1] += (cp[:, :, 1:] * ahead).sum((0, 1)) * a
        d[1:] -= (cp[:, :, :-1] * behind).sum((0, 1)) * a
        lift = a * float((cp[:-1] * (~s[:-1] & s[1:])).sum() - (cp[1:] * (s[:-1] & ~s[1:])).sum())
        return d, lift

    def air_only(self, a, sigma=1.0):
        """(blurred a * air, blurred air): a smooth that never mixes in the zeros inside the car."""
        air = (~self.solid).astype(np.float32)
        return gaussian_filter(a * air, sigma, mode="nearest"), gaussian_filter(air, sigma, mode="nearest")

    def on_surface(self, v, normals):
        """Cp at each vertex: the air within about one cell of a point 1.5 cells off the surface, on whichever side is open air."""
        top, weight = self.air_only(self.cp)
        best, out = np.full(len(v), -1.0), np.zeros(len(v))
        for side in (1, -1):
            for off in (1.5, 2.5):
                q = self.index(v + side * off * self.dx * normals)
                w = map_coordinates(weight, q, order=1, mode="nearest")
                t = map_coordinates(top, q, order=1, mode="nearest")
                score = w - 0.15 * (off > 2) - 0.1 * (side < 0)
                take = score > best + 0.02
                best[take], out[take] = score[take], (t / np.maximum(w, 1e-3))[take]
        return out

    def at(self, a, p, order=1):
        return map_coordinates(a, self.index(p), order=order, mode="nearest")

    def trace(self, seeds, step=0.02, n=700, back=150):
        """Streamlines by midpoint steps of fixed TIME (car lengths are not equal per step: fast air covers more). Returns a list of (points, step index from the seed)."""
        def run(h, count):
            p = seeds.copy(); alive = np.ones(len(p), bool); path = [p.copy()]; live = [alive.copy()]
            vel = lambda q: np.stack([self.at(self.vel[..., c], q) for c in range(3)], -1)
            for _ in range(count):
                k = vel(p); m = vel(p + 0.5 * h * k); q = p + h * m
                inside = map_coordinates(self.solid.astype(np.float32), self.index(q), order=0, mode="nearest") > 0
                edge = (q[:, 0] < self.x0 + 0.1) | (q[:, 0] > 5.2) | (q[:, 2] < 0.01) | (np.abs(q[:, 1]) > 3.3) | (q[:, 2] > 3.7)
                alive = alive & ~inside & ~edge & (np.linalg.norm(m, axis=1) > 0.01)
                p = np.where(alive[:, None], q, p); path.append(p.copy()); live.append(alive.copy())
            return np.array(path), np.array(live)
        f, lf = run(step, n); b, lb = run(-step, back)
        out = []
        for i in range(len(seeds)):
            kf, kb = int(lf[:, i].sum()), int(lb[:, i].sum())
            pts = np.concatenate([b[1:kb, i][::-1], f[:kf, i]])
            out.append((pts, np.arange(len(pts)) - max(kb - 1, 0)))
        return out


def snapshots(folder, name, n):
    """The n stored moments of a run, one at a time: (velocity / U in the car frame, Cp)."""
    i = json.loads((pathlib.Path(folder) / "vox.json").read_text())
    nx, ny, nz = i["n"]
    a = np.memmap(pathlib.Path(folder) / f"{name.replace(' ', '-')}.snap", np.int16, "r").reshape(-1, nz, ny, nx, 4)
    for k in range(min(n, len(a))):
        q = np.asarray(a[k][:, :, ::-1], np.float32) / 8000
        yield q[..., :3] * np.float32([-1, 1, 1]), q[..., 3]


def vertex_normals(v, f):
    n = np.zeros_like(v, dtype=float)
    c = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for k in range(3):
        np.add.at(n, f[:, k], c)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def checks(w: Flow) -> dict:
    """Two laws the solver was never told: in air that has lost no energy Cp + speed squared is 1, and no steady pressure exceeds the stagnation value."""
    speed2 = (w.vel ** 2).sum(-1)
    total = w.cp + speed2
    z, y, x = np.meshgrid((np.arange(w.nz) + 0.5) * w.dx, (np.arange(w.ny) + 0.5) * w.dx + w.y0, (np.arange(w.nx) + 0.5) * w.dx + w.x0, indexing="ij")
    clean = ~w.solid & (x > -1.0) & (x < 4.2) & ((z > 1.5) | (np.abs(y) > 1.6)) & (np.abs(y) < 3.0) & (z < 3.3) & (z > 0.3)
    wake = ~w.solid & (x < -2.6) & (x > -3.6) & (np.abs(y) < 0.6) & (z > 0.3) & (z < 0.9)
    nose = ~w.solid & (x > 2.0) & (x < 3.0) & (np.abs(y) < 0.4) & (z < 0.8)
    e = total[clean] - 1
    return {"bernoulli_rms": float(np.sqrt((e ** 2).mean())), "bernoulli_bias": float(e.mean()), "cells": int(clean.sum()), "fastest_there": float(np.sqrt(speed2[clean].max())), "slowest_there": float(np.sqrt(speed2[clean].min())),
            "control_wake_total": float(total[wake].mean()), "stagnation_cp": float(np.percentile(w.cp[nose], 99.9))}
