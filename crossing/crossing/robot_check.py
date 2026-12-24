"""The referee for proof 1: the maker's own URDF in Pinocchio, against what PhysX said about our file."""
from __future__ import annotations
import json
import re
import numpy as np
import pinocchio as pin
from .robot import ARM, FINGERS, plan

LIMITS = {"mass_kg": 1e-3, "mass_matrix": 1e-4, "holding_torque_Nm": 1e-2, "link_place_mm": .01, "hand_path_mm": 1.0, "cube_place_mm": 2.0, "base_force_rms_N": 1.6, "base_torque_rms_Nm": .42}   # the last two: one per cent of the robot's weight and of its largest tipping moment


def model(urdf, payload=None):
    """The robot from the maker's URDF, meshes left out. `payload` adds a point-ish cube (mass, side) at the tool point."""
    m = pin.buildModelFromXML(re.sub(r"<(visual|collision)\b.*?</\1>", "", open(urdf).read(), flags=re.S))
    if payload:
        f = m.frames[m.getFrameId("fer_hand_tcp")]; k, a = payload; m.appendBodyToJoint(f.parentJoint, pin.Inertia(k, np.zeros(3), np.eye(3) * k * a * a / 6), f.placement)
    return m


def base_load(m, q, v, a):
    """Force and torque the robot puts on what it stands on, at the base plate, in N and N m (world axes, z up)."""
    d = m.createData(); out = []
    for x, y, z in zip(q, v, a):
        pin.rnea(m, d, x, y, z); f = d.liMi[1].act(d.f[1]); I = m.inertias[0]; w = np.array([0, 0, 9.81 * I.mass]); out.append(-np.r_[f.linear + w, f.angular + np.cross(I.lever, w)])
    return np.array(out)


def main(urdf, planfile, npz, result):
    from scipy.spatial.transform import Rotation as R
    d = np.load(npz); m = model(urdf); D = m.createData(); names = [str(j) for j in d["order"]]; at = [m.idx_qs[m.getJointId(j)] for j in names]; total = pin.computeTotalMass(m) + m.inertias[0].mass; lim = np.array([[m.lowerPositionLimit[i], m.upperPositionLimit[i]] for i in at])
    row = {"mass_kg": abs(d["mass"].sum() - total), "joint_limits": float(abs(lim - d["limits"]).max())}; eM, eG, eP, sM = [], [], [], []
    for k, a in enumerate(d["Q"]):
        q = np.zeros(m.nq); q[at] = a; M = pin.crba(m, D, q); M = np.triu(M) + np.triu(M, 1).T; M = M[np.ix_(at, at)]; g = pin.computeGeneralizedGravity(m, D, q)[at]; eM.append(abs(M - d["M"][k]).max()); sM.append(abs(M).max()); eG.append(abs(g - d["G"][k]).max()); pin.framesForwardKinematics(m, D, q)
        eP.append(max(np.linalg.norm(D.oMf[m.getFrameId(str(l))].translation - p) for l, p in zip(d["Plinks"], d["P"][k])))
    row |= {"mass_matrix": float(max(eM)), "mass_matrix_largest": float(max(sM)), "holding_torque_Nm": float(max(eG)), "link_place_mm": 1000 * float(max(eP))}
    u, q, v, a, held, raw = plan(planfile); n = len(d["t"]); i = np.minimum(np.arange(n) * 4, len(u) - 1); full = lambda x: np.array([[*r[:7], r[7], r[7]] for r in x])[:, np.argsort([m.idx_qs[m.getJointId(j)] for j in ARM + FINGERS])]
    Q, V, A = full(q[i]), full(v[i]), full(a[i]); hand = []
    for x in Q: pin.framesForwardKinematics(m, D, x); hand.append(D.oMf[m.getFrameId("fer_hand")].translation.copy())
    e = np.linalg.norm(np.array(hand) - d["hand"], axis=1) * 1000; settle = d["t"] > .5; row["hand_path_mm"] = float(e[settle].max()); row["hand_path_rms_mm"] = float(np.sqrt((e[settle] ** 2).mean())); row["cube_place_mm"] = 1000 * float(np.linalg.norm(d["cube"][-1, :3] - np.array(raw["cube"]["place"]))); row["cube_top_m"] = float(d["cube"][:, 2].max())
    free, load = base_load(m, Q, V, A), base_load(model(urdf, (raw["cube"]["mass"], raw["cube"]["size"])), Q, V, A); ref = np.where(held[i][:, None], load, free)
    # PhysX reports what passes through the first joint in that joint's own frame (USD localRot1), here the axes of link 1. Bring it to the plate, add link 0.
    c = np.cos(Q[:, 0]); s = np.sin(Q[:, 0]); Z = np.zeros((n, 3, 3)); Z[:, 0, 0] = c; Z[:, 0, 1] = -s; Z[:, 1, 0] = s; Z[:, 1, 1] = c; Z[:, 2, 2] = 1; F = np.einsum("nij,nj->ni", Z, d["base"][:, :3]); T = np.einsum("nij,nj->ni", Z, d["base"][:, 3:]); o = np.array([0, 0, .333]); I = m.inertias[0]; w = np.array([0, 0, 9.81 * I.mass]); got = -np.c_[F + w, T + np.cross(o, F) + np.cross(I.lever, w)]
    calm = np.array([not any(abs(t - x) < .12 for x in np.flatnonzero(np.diff(held.astype(int))) * (u[1] - u[0])) for t in d["t"]]) & settle; e = abs(got - ref)
    row |= {"base_force_N": float(e[calm, :3].max()), "base_torque_Nm": float(e[calm, 3:].max()), "base_force_rms_N": float(np.sqrt((e[calm, :3] ** 2).mean())), "base_torque_rms_Nm": float(np.sqrt((e[calm, 3:] ** 2).mean())), "base_torque_peak_Nm": float(np.linalg.norm(ref[:, 3:5], axis=1).max()), "base_down_N": float(-ref[:, 2].mean())}
    row["pass"] = {k: bool(row[k] <= v) for k, v in LIMITS.items()}; row["limits"] = LIMITS; json.dump(row, open(result, "w"), indent=1); np.savez(result.replace(".json", ".npz"), t=d["t"], ref=ref, got=got, hand=np.array(hand), cube=d["cube"], q=Q); print(json.dumps(row, indent=1)); return row
