"""Proof 3: would this building stand up?   python -m crossing.hall HALL.x3d CONTACTS.json RESULT.json [FORCES.npz]

An architect's model says where the timber is. It does not say whether the timber holds. This reads the solids that crossed into Blender,
finds the centre line of every curved timber, joins them where they touch, and asks a frame model (`frame.py`) with OpenSees as referee.

Kind assumptions, all in the building's favour: every joint is perfectly stiff, the ground does not move, the timber has no knots beyond its
grade. A "no" from this model is a no. A "yes" would still need joints, fire, fatigue and an engineer who signs."""
from __future__ import annotations
import collections
import json
import os
import pickle
import re
import sys
import numpy as np
from .frame import Frame, opensees

# GL28h, EN 14080: mean stiffness, characteristic strengths (Pa). EN 1995: gamma_M 1.25, k_mod .6 permanent and .9 wind (service class 2)
GL28 = {"E": 12.6e9, "G": 6.5e8, "bend": 28e6, "tension": 22.3e6, "compression": 28e6}; GAMMA_M, KMOD = 1.25, {"weight": .6, "wind": .9}
WIND = .5 * 1.25 * 40 ** 2      # Pa: a 40 m/s gust, 1.0 kPa. The site is not in the file, so this is a stated round number, not a code value
CF = {"timber": 1.2, "glass": 1.8}      # drag: cylinder; free-standing panel (EN 1991-1-4, 7.4.3)
STEEL = (210e9, 81e9); TOUCH = .010
TIMBER = ("Trunk", "Branch", "Leg", "Warp_strand", "Weft_strand", "Ring_beam", "Neck", "spine")


def tube(P, faces):
    """The rings of a swept solid, end to end, found from its triangles alone. None if it is not a swept solid."""
    T = [(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)]; N = np.array([np.cross(P[b] - P[a], P[c] - P[a]) for a, b, c in T]); N /= np.linalg.norm(N, axis=1)[:, None] + 1e-30; near, edge = collections.defaultdict(set), collections.defaultdict(list); seen, best = set(), None
    for i, t in enumerate(T):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])): near[a].add(b); near[b].add(a); edge[frozenset((a, b))].append(i)
    for i in range(len(T)):
        if i in seen: continue
        flat, todo = {i}, [i]; seen.add(i)
        while todo:
            t = T[todo.pop()]
            for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                for k in edge[frozenset((a, b))]:
                    if k not in seen and N[k] @ N[i] > .99999: seen.add(k); flat.add(k); todo.append(k)
        rings = [{v for k in flat for v in T[k]}]; done = set(rings[0])
        while True:
            nxt = {w for v in rings[-1] for w in near[v]} - done
            if not nxt: break
            rings.append(nxt); done |= nxt
        if len(rings) > 1 and len(done) == len(P) and len({len(r) for r in rings}) == 1 and (best is None or len(rings) > len(best)): best = rings
    if best is None: return None
    C = np.array([P[list(r)].mean(0) for r in best]); return C, np.array([np.linalg.norm(P[list(r)] - c, axis=1).mean() for r, c in zip(best, C)])


def closest(A, B):
    """Where two polylines come close: [(segment, fraction, segment, fraction, distance)], one row per local approach."""
    p, u = A[:-1, None], (A[1:] - A[:-1])[:, None]; q, v = B[None, :-1], (B[1:] - B[:-1])[None]; w = p - q; a, b, c, d, e = (u * u).sum(-1), (u * v).sum(-1), (v * v).sum(-1), (u * w).sum(-1), (v * w).sum(-1); D = a * c - b * b + 1e-15; s = np.clip((b * e - c * d) / D, 0, 1); t = np.clip((b * s + e) / c, 0, 1); s = np.clip((b * t - d) / a, 0, 1); g = np.linalg.norm(w + s[..., None] * u - t[..., None] * v, axis=-1); return s, t, g


class Skeleton:
    def __init__(self, x3d, contacts, X):
        El = X.read_building(x3d); con = json.load(open(contacts)); key = lambda n: re.sub(r"[^A-Za-z0-9]+", "_", n).strip("_"); up = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float); self.line, self.solid = {}, {}
        for e in El:
            n = key(e["data"]["Name"]); P = np.array(e["points"]) @ up.T; vol, com, _ = X._solid(P, e["faces"], 1.0); self.solid[n] = {"P": P, "faces": e["faces"], "mass": vol * e["data"].get("Density", 0), "com": np.array(com), "material": e["data"].get("Material")}
            if any(n.startswith(k) or n.endswith(k) for k in TIMBER): self.line[n] = tube(P, e["faces"]); assert self.line[n], n
        self.pairs = [(con["names"][a], con["names"][b]) for a, b, _ in con["pairs"]]; self.build()

    def build(self, extra=(), feet=()):
        """Nodes and beams. `extra`: [(member, end 0 or -1, other member)] joints the drawing lacks. `feet`: members whose low end stands on the ground."""
        cut = {n: [(i, 0.0) for i in range(len(C) - 1)] + [(len(C) - 2, 1.0)] for n, (C, _) in self.line.items()}; join = []
        for a, b in self.pairs:
            if a not in self.line or b not in self.line: continue
            (A, ra), (B, rb) = self.line[a], self.line[b]; s, t, g = closest(A, B); reach = ra[:-1, None] * (1 - s) + ra[1:, None] * s + rb[None, :-1] * (1 - t) + rb[None, 1:] * t; ok = [(g[i, j], i, j) for i, j in np.argwhere(g <= reach + TOUCH)] or [(g.min(), *np.unravel_index(g.argmin(), g.shape))]; taken = []
            for d, i, j in sorted(ok):
                p = A[i] + s[i, j] * (A[i + 1] - A[i])
                if all(np.linalg.norm(p - x) > max(1.0, 3 * reach[i, j]) for x in taken): taken.append(p); join.append((a, (int(i), float(s[i, j])), b, (int(j), float(t[i, j])), False))
        for a, end, b in extra:
            C = self.line[a][0]; B, _ = self.line[b]; p = C[end]; s, t, g = closest(np.array([p, p + 1e-6]), B); j = int(g[0].argmin()); join.append((a, (0, 0.0) if end == 0 else (len(C) - 2, 1.0), b, (j, float(t[0, j])), True))
        for a, i, b, j, _ in join: cut[a].append(i); cut[b].append(j)
        xyz, beams, rad, owner, self.at = [], [], [], [], {}
        for n, cs in cut.items():
            C, r = self.line[n]; last, rl = None, 0.0
            for i, s in sorted(set(cs), key=sum):
                p = C[i] + s * (C[i + 1] - C[i]); ri = r[i] + s * (r[i + 1] - r[i])
                if last is None or np.linalg.norm(p - xyz[last]) > .02:
                    xyz.append(p); k = len(xyz) - 1
                    if last is not None: beams.append((last, k)); rad.append((ri + rl) / 2); owner.append(n)
                    last, rl = k, ri
                self.at[n, i, s] = last
        same = np.arange(len(xyz)); links = []
        def root(i):
            while same[i] != i: i = same[i]
            return i
        for a, i, b, j, new in join:
            p, q = self.at[(a, *i)], self.at[(b, *j)]
            if np.linalg.norm(xyz[p] - xyz[q]) < .02: same[max(root(p), root(q))] = min(root(p), root(q))
            else: links.append((p, q, min(self.line[a][1].min(), self.line[b][1].min(), .15), f"{a} + {b}"))
        m = np.array([root(i) for i in range(len(xyz))]); beams = [(m[a], m[b]) for a, b in beams]; ok = [i for i, (a, b) in enumerate(beams) if a != b]; beams = [beams[i] for i in ok]; rad = [rad[i] for i in ok]; owner = [owner[i] for i in ok]; self.timber = len(beams)
        for p, q, r, n in links:
            if m[p] != m[q]: beams.append((m[p], m[q])); rad.append(r); owner.append(n)
        use = np.unique(np.array(beams)); new = np.full(len(xyz), -1); new[use] = np.arange(len(use)); self.xyz = np.array(xyz)[use]; self.beams = new[np.array(beams)]; self.rad = np.array(rad); self.owner = owner; self.node = {k: new[m[v]] for k, v in self.at.items()}; self.members = {n: np.unique([self.node[k] for k in self.node if k[0] == n]) for n in self.line}
        self.fix = np.zeros((len(use), 6), bool); base = [i for n in self.members if n.startswith(("Trunk", "Cup", "Prop")) for i in self.members[n] if self.xyz[i, 2] < 0]; self.fix[base] = True
        for n in feet: i = self.members[n]; self.fix[i[self.xyz[i, 2].argmin()], :3] = True
        E = np.full(len(self.beams), GL28["E"]); G = np.full(len(E), GL28["G"]); E[self.timber:], G[self.timber:] = STEEL; rho = np.zeros(len(E)); L = np.linalg.norm(self.xyz[self.beams[:, 1]] - self.xyz[self.beams[:, 0]], axis=1); w = collections.defaultdict(float)
        for i in range(self.timber): w[owner[i]] += np.pi * self.rad[i] ** 2 * L[i]
        for i in range(self.timber): rho[i] = self.solid[owner[i]]["mass"] / w[owner[i]]      # so each member weighs exactly what its solid weighs
        self.lumps = []
        for n, s in self.solid.items():
            if n in self.line or n.startswith(("Paver", "Root", "Seed", "Terrace")): continue
            host = n.split("_feather")[0].split("_eye")[0] + "_feather_spine" if ("feather" in n or "_eye_" in n) and not n.startswith("Eye") else "Neck"; i = self.members[host]; self.lumps.append((n, i[np.linalg.norm(self.xyz[i] - s["com"], axis=1).argmin()], s))
        M = np.zeros(len(self.xyz))
        for n, i, s in self.lumps: M[i] += s["mass"]
        self.f = Frame(self.xyz, self.beams, self.rad, E, G, rho, self.fix, M); return self

    def loose(self):
        """Timbers with no path of timber to the ground. Whatever holds them is glass."""
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        n = len(self.xyz); _, c = connected_components(coo_matrix((np.ones(len(self.beams)), self.beams.T), (n, n)), False); ok = {c[i] for i in np.flatnonzero(self.fix.any(1))}; return sorted(k for k, i in self.members.items() if c[i[0]] not in ok)

    def root(self, n):
        """The joint a loose timber lacks: from its end nearest any other timber to that timber."""
        C = self.line[n][0]; return min(((np.linalg.norm(D - C[e], axis=1).min(), (n, e, m)) for m, (D, _) in self.line.items() if m != n and not m.endswith("spine") for e in (0, -1)))

    def load(self, weight=1.0, wind=0.0, to=(0, 1, 0)):
        F = np.zeros((len(self.xyz), 6)); f = self.f; to = np.asarray(to, float)
        def push(i, p, v): F[i, :3] += v; F[i, 3:] += np.cross(p - self.xyz[i], v)
        m = f.rho * f.A * f.L / 2 * 9.81 * weight
        for k in (0, 1): np.add.at(F[:, 2], f.beams[:, k], -m)
        if wind:
            c = np.cross(f.R[:, 0], to); q = CF["timber"] * WIND * wind * 2 * f.r * f.L * np.linalg.norm(c, axis=1) / 2; q[self.timber:] = 0
            for k in (0, 1): np.add.at(F[:, :3], f.beams[:, k], q[:, None] * to)
        for n, i, s in self.lumps:
            push(i, s["com"], np.array([0, 0, -9.81 * s["mass"] * weight]))
            if wind:
                T = np.array([(t[0], t[j], t[j + 1]) for t in s["faces"] for j in range(1, len(t) - 1)]); P = s["P"]; a = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]) / 2; push(i, s["com"], CF["glass"] * WIND * wind * (np.abs(a @ to)[:, None] * a * np.sign(a @ to)[:, None] / (np.linalg.norm(a, axis=1)[:, None] + 1e-12)).sum(0) / 2)      # pressure pushes along a panel's normal, not along the wind
        return F

    def used(self, u, case):
        """Share of its design strength each timber uses, worst end of each beam: axial plus bending."""
        s = self.f.forces(u)[:self.timber]; r = self.rad[:self.timber]; A, W = np.pi * r ** 2, np.pi * r ** 3 / 4; k = KMOD[case] / GAMMA_M; out = 0
        for e, sg in ((0, -1), (6, 1)): N = sg * s[:, e]; out = np.maximum(out, np.abs(N) / A / (np.where(N > 0, GL28["tension"], GL28["compression"]) * k) + np.hypot(s[:, e + 4], s[:, e + 5]) / W / (GL28["bend"] * k))
        return out


def verdict(S, referee=True):
    f = S.f; row = {"nodes": len(S.xyz), "beams": S.timber, "joints": len(S.beams) - S.timber, "carried_t": f.masses().sum() / 1000, "cases": {}, "wind_directions": "0 is sideways, 90 blows from the head to the tail, 270 from the tail to the head"}; G = S.load(); u = f.solve(G); row["sway_under_own_weight_mm"] = 1000 * float(np.linalg.norm(u[:, :3], axis=1).max()); row["where"] = S.owner[int(np.argmax([np.linalg.norm(u[b[0], :3]) for b in S.beams[:S.timber]]))]; row["buckling_factor_own_weight"] = float(f.buckling(u)); row["periods_s"] = f.periods(3).tolist()
    if referee: v, T = opensees(f, G, 3); row["opensees"] = {"worst_displacement_difference_mm": 1000 * float(np.abs(u - v)[:, :3].max()), "worst_period_difference": float(np.abs(f.periods(3) / T - 1).max())}
    for name, case, a in (("weight", "weight", (1.35, 0)), *((f"wind towards {k} degrees", "wind", (1.35, 1.5, (np.cos(np.radians(k)), np.sin(np.radians(k)), 0))) for k in range(0, 360, 45))):
        u = f.solve(S.load(*a)); q = S.used(u, case); by = collections.defaultdict(float)
        for n, x in zip(S.owner, q): by[n] = max(by[n], float(x))
        top = sorted(by.items(), key=lambda t: -t[1]); lam = float(f.buckling(u)); row["cases"][name] = {"strength_used": top[0][1], "with_second_order": top[0][1] / (1 - 1 / lam) if lam > 1 else None, "first_to_fail": [(n, round(x, 2)) for n, x in top[:6]], "members_over_100_percent": sum(x > 1 for x in by.values()), "sway_mm": 1000 * float(np.linalg.norm(u[:, :3], axis=1).max()), "buckling_factor": lam}
    return row


def area(s):
    P = s["P"]; T = np.array([(t[0], t[j], t[j + 1]) for t in s["faces"] for j in range(1, len(t) - 1)]); return float(np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1).sum() / 2)


def lighten(S):
    """Skins at buildable thickness instead of solid blocks: glass 2 x 6 mm laminated, the copper head as 3 mm sheet."""
    for n, s in S.solid.items():
        if n in S.line or s["material"] in ("Concrete", "Terracotta", "Glulam"): continue
        if s["material"] == "Copper": s["mass"] = area(s) * .003 * 8930
        elif "feather" in n or "eye" in n.lower(): s["mass"] = area(s) / 2 * .012 * 2500


def add(S, name, points, radius, to):
    """A new round timber through `points`, joined at its closest approach to each member in `to`."""
    C = np.asarray(points, float); r = np.full(len(C), radius); S.line[name] = (C, r); S.solid[name] = {"mass": 460 * np.pi * radius ** 2 * np.linalg.norm(np.diff(C, axis=0), axis=1).sum()}; S.pairs += [(name, m) for m in to]


def resize(S, part, k):
    for n, (C, r) in S.line.items():
        if part in n: S.line[n] = (C, r * k); S.solid[n]["mass"] *= k * k


def ring(S, n):
    C = S.line[f"Ring_beam_{n}"][0]; return np.hypot(C[:, 0], C[:, 1]).mean(), C[:, 2].mean()


def brace(S, cup=.14, arch=.15, prop=.2):
    """The members the drawing lacks: a cup of 12 leaning columns under the weave, an arch that ties the 12 feather roots together, and ties
    from the tree's branch tips and the toes to what they almost reach."""
    r1, z1 = ring(S, 2); r4, z4 = ring(S, 4)
    for i in range(12): a = 2 * np.pi * (i + .5) / 12; d = np.array([np.cos(a), np.sin(a), 0]); add(S, f"Cup_{i + 1:02d}", [d * r1 + [0, 0, -.1], d * (r1 + r4) / 2 + [0, 0, z4 / 2], d * r4 + [0, 0, z4]], cup, ["Ring_beam_4", "Ring_beam_2"])
    C = S.line["Trunk"][0]; add(S, "Neck_strut", [C[-1], S.line["Neck"][0][0], S.line["Neck"][0][2]], .2, ["Trunk", "Neck", "Ring_beam_5"])
    # the fan of glass feathers is a sail: it stands on its own raking props, tied across at mid length
    sp = [n for n in S.line if n.endswith("spine")]; sp.sort(key=lambda n: np.arctan2(S.line[n][0][-1, 0], S.line[n][0][-1, 2] - 8)); add(S, "Root_arch", [S.line[n][0][0] for n in sp], arch, sp + [n for n in S.line if n.startswith("Ring")]); mid = [S.line[n][0][6] for n in sp]; add(S, "Fan_arch", mid, arch, sp)
    for n, p in zip(sp, mid): add(S, "Prop_" + n.split("_feather")[0], [p, (p + [p[0] * .9, 13, -.1]) / 2, [p[0] * .8, 13.0, -.1]], prop, [n, "Fan_arch"])
    foot = {n: S.line["Prop_" + n.split("_feather")[0]][0][-1] for n in sp}
    for i in range(0, len(sp) - 2, 2): add(S, f"Fan_brace_{i // 2 + 1}", [mid[i], (mid[i] + foot[sp[i + 2]]) / 2, foot[sp[i + 2]]], prop, [sp[i], "Prop_" + sp[i + 2].split("_feather")[0]]); add(S, f"Fan_brace_{i // 2 + 6}", [mid[i + 2], (mid[i + 2] + foot[sp[i]]) / 2, foot[sp[i]]], prop, [sp[i + 2], "Prop_" + sp[i].split("_feather")[0]])
    web = [n for n in S.line if n.startswith(("Warp", "Weft", "Ring"))]
    for n in sp + [n for n in S.line if n.startswith("Branch")]:
        C = S.line[n][0]; near = sorted((closest(C, S.line[m][0])[2].min(), m) for m in web); S.pairs += [(n, m) for d, m in near[:3] if d < .8 and (n, m) not in S.pairs and (m, n) not in S.pairs]


SIZES = {"strand": 2.2, "Ring_beam": 1.6, "spine": 2.2, "Branch": 1.2, "Leg": 1.6}      # times the drawn thickness
FEET = [f"Leg_{s}{i}" for s in "LR" for i in (1, 2, 3)]


def stand_up(S, sizes=SIZES):
    """The smallest set of changes found that passes. Not a design; a list of what an engineer would raise at the first meeting."""
    lighten(S); brace(S, .18, .17, .2)
    for k, v in sizes.items(): resize(S, k, v)
    return S.build(feet=FEET)


def main(x3d, contacts, result, shapes=None):
    from . import blend
    X = blend.start(); S = Skeleton(x3d, contacts, X)
    if shapes: pickle.dump((S.line, S.solid, S.pairs), open(os.path.join(os.path.dirname(shapes) or ".", "sk.pkl"), "wb"))      # for film.py
    loose = S.loose(); fix = [S.root(n) for n in loose]; S.build([a for _, a in fix]); r = {"held_by_glass_only": {n: {"nearest_timber": a[2], "gap_m": round(float(d), 3)} for n, (d, a) in zip(loose, fix)}, "assumed": {"wind_Pa": WIND, "drag": CF, "timber": GL28, "k_mod": KMOD, "gamma_M": GAMMA_M, "load_factors": {"weight": 1.35, "wind": 1.5}, "joints": "perfectly stiff"}, "weight_t": {}}
    for k, t in (("glass_and_solar", lambda n, s: s["material"] in ("Laminated glass", "Glass", "Photovoltaic glass")), ("copper_head", lambda n, s: s["material"] == "Copper"), ("timber", lambda n, s: n in S.line)): r["weight_t"][k] = sum(s["mass"] for n, s in S.solid.items() if t(n, s)) / 1000
    r["as_drawn"] = verdict(S); out = {"drawn_xyz": S.xyz, "drawn_beams": S.beams[:S.timber], "drawn_u": S.f.solve(S.load())[:, :3], "drawn_r": S.rad[:S.timber]}
    S.pairs += [(a[0], a[2]) for _, a in fix]; stand_up(S); r["changed"] = verdict(S); r["changed"]["sizes"] = SIZES; r["changed"]["added"] = {k: {"count": len(v), "diameter_mm": round(2000 * float(S.line[v[0]][1][0])), "length_m": round(float(sum(np.linalg.norm(np.diff(S.line[n][0], axis=0), axis=1).sum() for n in v)), 1)} for k in ("Cup", "Root_arch", "Fan_arch", "Prop", "Fan_brace", "Neck_strut") for v in [[n for n in S.line if n.startswith(k)]]}
    r["changed"]["weight_t"] = {"timber": sum(S.solid[n]["mass"] for n in S.line) / 1000, "skins": sum(s["mass"] for _, _, s in S.lumps) / 1000}; u = S.f.solve(S.load(1.35, 1.5, (0, -1, 0))); out |= {"new_xyz": S.xyz, "new_beams": S.beams[:S.timber], "new_r": S.rad[:S.timber], "new_owner": np.array(S.owner[:S.timber]), "new_u": S.f.solve(S.load())[:, :3], "new_wind_u": u[:, :3], "new_used": S.used(u, "wind")}
    if shapes: np.savez(shapes, **out)
    json.dump(r, open(result, "w"), indent=1); return r


if __name__ == "__main__": main(*sys.argv[1:])
