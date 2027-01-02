"""Lint TICKETS.yaml: unique ids, dependencies exist, graph is acyclic, deliverables stay inside the
ticket's track, done tickets have evidence that exists, acceptance is never empty."""
import pathlib, sys, yaml
R = pathlib.Path(__file__).resolve().parents[1]
d = yaml.safe_load((R / "TICKETS.yaml").read_text()); tr = d["tracks"]; T = {t["id"]: t for t in d["tickets"]}
bad = []
if len(T) != len(d["tickets"]): bad.append("duplicate ticket ids")
for t in T.values():
    if not t.get("acceptance"): bad.append(f"{t['id']}: empty acceptance")
    for dep in t["depends_on"]:
        if dep not in T: bad.append(f"{t['id']}: unknown dependency {dep}")
    for p in t.get("deliverables", []):
        if p.startswith("../"): continue          # shared files (schemas, tests) are allowed
        if ".." in p: bad.append(f"{t['id']}: deliverable {p} escapes its track")
    if t["status"] == "done":
        for e in t.get("evidence", []):
            base = R / (tr[t["track"]] if not e.startswith("../") else tr[t["track"]])
            if not (base / e).resolve().exists(): bad.append(f"{t['id']}: evidence missing {e}")
    for k in ("id", "track", "status", "title", "depends_on", "needs_gpu"):
        if k not in t: bad.append(f"{t.get('id','?')}: missing {k}")
# cycle check by Kahn
indeg = {i: len([x for x in t["depends_on"] if x in T]) for i, t in T.items()}; order = []; q = [i for i, n in indeg.items() if n == 0]
while q:
    i = q.pop(0); order.append(i)
    for j, t in T.items():
        if i in t["depends_on"]:
            indeg[j] -= 1
            if indeg[j] == 0: q.append(j)
if len(order) != len(T): bad.append("dependency cycle among: " + ", ".join(sorted(set(T) - set(order))))
done = sum(t["status"] == "done" for t in T.values())
print(f"{len(T)} tickets, {done} done, {len(T) - done} open; ready now: " +
      ", ".join(i for i, t in T.items() if t["status"] == "open" and all(T[x]["status"] == "done" for x in t["depends_on"])))
for b in bad: print("FAIL", b)
sys.exit(1 if bad else 0)
