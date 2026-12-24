"""A second reader for the same USD files: NVIDIA's Newton. A file tuned to one engine would show here.
    python -m crossing.second OUT.json ROBOT.usd* BUILDING.usd*      in a Python with newton and usd-core"""
import json
import sys


def main(out, robot, building):
    import newton
    def load(p): b = newton.ModelBuilder(); b.add_usd(p); return b.finalize("cpu")
    m = load(robot); n = [x.split("/")[-1] for x in m.body_label]; w = m.body_mass.numpy(); k = [i for i, x in enumerate(n) if x != "cube"]; lo, hi = m.joint_limit_lower.numpy(), m.joint_limit_upper.numpy(); real = abs(lo) < 1e6
    r = {"tool": f"newton {newton.__version__}", "robot": {"links": len(k), "mass_kg": float(w[k].sum()), "joints_with_limits": int(real.sum()), "limits": [[float(a), float(b)] for a, b in zip(lo[real], hi[real])]}}
    m = load(building); w = m.body_mass.numpy(); r["building"] = {"parts_with_weight": int((w > 0).sum()), "mass_kg": float(w.sum()), "weightless_copies": int((w == 0).sum()), "note": "Newton 1.9.0 repeats every body once per articulation; the copies weigh nothing"}; json.dump(r, open(out, "w"), indent=1); print(json.dumps(r))


if __name__ == "__main__": main(*sys.argv[1:])
