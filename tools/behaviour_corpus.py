"""Which X3D behaviours reach OpenUSD? A ROUTE census over real scenes, with the same rules as x3d2usdbehave.

    PYTHONPATH=src python -I tools/behaviour_corpus.py OUT.json NAME=DIR[@REPO@COMMIT] ...
    PYTHONPATH=src python -I tools/behaviour_corpus.py --md OUT.json > docs/BEHAVIOUR-CMI-GAPS.md

Static: it parses each .x3d (XML encoding), resolves ROUTE endpoints to node types through DEF, and asks
x3d2usdbehave.chains() which ROUTEs it would bake. It does not convert geometry (x3d.loom's scene lane refuses
most primitives), so "baked" means "the behaviour lane would bake this ROUTE", not "this file converts".
Files are deduplicated by sha256; the first source listed wins.

Every other ROUTE gets one class, in this order (first match):
  script         a Script at either end
  physics        a RigidBodyPhysics node at either end (RigidBody*, physics *Joint, CollisionSensor, CollidableShape)
  sensor         from a pointing / environment / key sensor (Touch, Proximity, Visibility, Plane, Cylinder,
                 Sphere, Key, String, Load, Transform, Collision, Pick sensors)
  event-logic    an event utility at either end (Boolean*/Integer* filters, toggles, triggers, sequencers, TimeTrigger)
  clock          TimeSensor outputs other than a baked fraction_changed (isActive, cycleTime, time, ...) or
                 inputs (set_startTime, enabled, ...)
  follower       a Chaser or Damper at either end (smooths live values; needs a runtime)
  keyframe-next  an interpolator output that USD could hold as time samples on some attribute
                 but the lane does not bake yet (Scalar, Color, Coordinate, Normal, 2D interpolators; Position/
                 Orientation driving a non-Transform field, e.g. HAnimJoint -> UsdSkel animation; Boolean/IntegerSequencer
                 output or a TimeSensor fraction into one, i.e. a step function of time -> held samples)
  audio          a sound node at either end
  other          anything else (named in the pattern table)
"""
from __future__ import annotations

import collections
import datetime as dt
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from x3dnv.x3d2usdbehave import chains, pre

PHYSICS = ("RigidBody", "RigidBodyCollection", "CollidableShape", "CollidableOffset", "CollisionCollection",
           "CollisionSensor", "CollisionSpace", "Contact")
SENSORS = ("TouchSensor", "ProximitySensor", "VisibilitySensor", "PlaneSensor", "CylinderSensor", "SphereSensor",
           "KeySensor", "StringSensor", "LoadSensor", "TransformSensor", "GeoTouchSensor", "GeoProximitySensor",
           "LinePickSensor", "PointPickSensor", "PrimitivePickSensor", "VolumePickSensor")
EVENT_LOGIC = ("BooleanFilter", "BooleanToggle", "BooleanTrigger", "BooleanSequencer", "IntegerSequencer",
               "IntegerTrigger", "TimeTrigger")
AUDIO = ("Sound", "SpatialSound", "AudioClip", "BufferAudioSource", "OscillatorSource", "Gain", "AudioDestination",
         "StreamAudioSource", "MicrophoneSource", "ListenerPointSource")


def node_type(e):
    return f"ProtoInstance:{e.get('name')}" if e.tag == "ProtoInstance" else e.tag


def classify(ft, ff, tt, tf):
    ends = (ft, tt)
    if "Script" in ends:
        return "script"
    if any(t in PHYSICS or (t.endswith("Joint") and not t.startswith("HAnim")) for t in ends):
        return "physics"
    if ft in SENSORS:
        return "sensor"
    if ft in ("BooleanSequencer", "IntegerSequencer") or (ft == "TimeSensor" and ff == "fraction_changed"
                                                          and tt in ("BooleanSequencer", "IntegerSequencer")):
        return "keyframe-next"           # a sequencer is a step function of time: held USD samples (visibility, ...)
    if any(t in EVENT_LOGIC for t in ends):
        return "event-logic"
    if "TimeSensor" in ends and not (ft == "TimeSensor" and ff == "fraction_changed"):
        return "clock"
    if tt.endswith(("Chaser", "Chaser2D", "Damper", "Damper2D")) or ft.endswith(("Chaser", "Chaser2D", "Damper", "Damper2D")):
        return "follower"
    if "Interpolator" in ft or (ft == "TimeSensor" and ff == "fraction_changed"):
        return "keyframe-next"
    if any(t in AUDIO for t in ends):
        return "audio"
    return "other"


def census(root):
    _, beh = pre(root)                     # expands PROTOs: ROUTEs are counted per instance, as they run
    defs = {}
    for e in beh["src"].iter():
        if e.get("DEF") and e.get("DEF") not in defs:
            defs[e.get("DEF")] = e
    fraction_of, tracks, used, *_ = chains(beh["nodes"], beh["routes"], defs)
    rows = []
    for i, r in enumerate(beh["routes"]):
        fe, te = defs.get(r.get("fromNode")), defs.get(r.get("toNode"))
        ft = node_type(fe) if fe is not None else "?"
        tt = node_type(te) if te is not None else "?"
        ff, tf = r.get("fromField", "?"), r.get("toField", "?")
        cls = "baked" if i in used else classify(ft, ff, tt, tf)
        rows.append((cls, f"{ft}.{ff} -> {tt}.{tf}"))
    scene = beh["src"].find("Scene")
    nodes = collections.Counter(e.tag for e in (scene.iter() if scene is not None else []) if not e.get("USE"))
    return rows, len(beh["uses"]), nodes


def run(out, sources):
    seen, files, tally, patterns = {}, [], collections.Counter(), collections.defaultdict(collections.Counter)
    node_uses, node_files = collections.Counter(), collections.Counter()
    meta = []
    for spec in sources:
        name, _, rest = spec.partition("=")
        d, *prov = rest.split("@")
        meta.append({"name": name, "repo": prov[0] if prov else None, "commit": prov[1] if len(prov) > 1 else None,
                     "dir": Path(d).name})
        for f in sorted(Path(d).expanduser().rglob("*.x3d")):
            if "node_modules" in f.parts or ".git" in f.parts:
                continue
            b = f.read_bytes()
            h = hashlib.sha256(b).hexdigest()
            if h in seen:
                continue
            seen[h] = 1
            rec = {"source": name, "path": str(f.relative_to(Path(d).expanduser())), "sha256": h[:16]}
            try:
                root = ET.fromstring(b)
            except ET.ParseError as e:
                rec["parse_error"] = str(e)[:120]
                files.append(rec)
                continue
            rows, uses, nodes = census(root)
            node_uses.update(nodes)
            node_files.update(set(nodes))
            rec["routes"] = len(rows)
            rec["uses"] = uses
            rec["classes"] = dict(collections.Counter(c for c, _ in rows))
            files.append(rec)
            for c, p in rows:
                tally[c] += 1
                patterns[c][p] += 1
    with_routes = [f for f in files if f.get("routes")]
    receipt = {
        "schema": "x3dnv.behaviour-corpus/0.1", "date": dt.date.today().isoformat(),
        "tool": "tools/behaviour_corpus.py (rules: x3d2usdbehave.chains)", "sources": meta,
        "files_unique": len(files), "parse_errors": sum(1 for f in files if "parse_error" in f),
        "files_with_routes": len(with_routes),
        "files_fully_baked": sum(1 for f in with_routes if f["classes"].get("baked", 0) == f["routes"]),
        "files_with_any_baked": sum(1 for f in with_routes if f["classes"].get("baked")),
        "files_with_use": sum(1 for f in files if f.get("uses")),
        "routes": sum(tally.values()), "classes": dict(tally.most_common()),
        "by_source": {s: dict(sum((collections.Counter(f["classes"]) for f in with_routes if f["source"] == s),
                                  collections.Counter())) for s in [m["name"] for m in meta]},
        "classes_without_5_largest": dict(sum((collections.Counter(f["classes"]) for f in
                                               sorted(with_routes, key=lambda f: -f["routes"])[5:]),
                                              collections.Counter()).most_common()),
        "top_patterns": {c: patterns[c].most_common(12) for c, _ in tally.most_common()},
        "node_uses": dict(node_uses.most_common()),     # element tags in Scene after PROTO expansion, USE excluded
        "node_files": dict(node_files.most_common()),
        "files": files,
    }
    Path(out).write_text(json.dumps(receipt, indent=1) + "\n")
    print(json.dumps({k: receipt[k] for k in ("files_unique", "files_with_routes", "files_fully_baked",
                                             "routes", "classes")}))


CLASS_NOTE = {
    "baked": "baked by the behaviour lane today (per-frame time samples)",
    "keyframe-next": "USD can hold it as time samples; the lane does not bake it yet (Phase 2 step 3)",
    "sensor": "user or environment input: needs a runtime graph (AOUSD CMI gap)",
    "event-logic": "event utilities (filters, toggles, triggers, sequencers): needs a runtime graph (CMI gap)",
    "clock": "TimeSensor control and status (start, stop, isActive, cycleTime): needs a runtime (CMI gap)",
    "script": "Script: code, not data (CMI gap; OmniGraph script node at best)",
    "follower": "Chaser/Damper smoothing of live values: needs a runtime",
    "physics": "simulation outputs and inputs: UsdPhysics holds state, not event wiring",
    "audio": "sound: no USD audio graph",
    "other": "unclassified: see patterns",
}


def coverage(r):
    """Mapping coverage weighted by how often each X3D node type is used in the corpus (spec/mapping.json rows)."""
    if not r.get("node_uses"):
        return []
    root = Path(__file__).resolve().parents[1]
    known = set(json.loads((root / "spec/x3d-node-index.json").read_text())["versions"]["4.1"]["nodes"])
    rows = {x["x3d"]: x.get("status", "mapped") for x in json.loads((root / "spec/mapping.json").read_text())["rows"]}
    uses = {k: v for k, v in r["node_uses"].items() if k in known}
    total = sum(uses.values()) or 1
    by = collections.Counter()
    for k, v in uses.items():
        by[rows.get(k, "unmapped")] += v
    out = ["## Mapping coverage by node use", "",
           f"{len(uses)} X3D node types occur {total} times (Scene elements after PROTO expansion; USE not counted). "
           "Share of those uses whose type has a row in `spec/mapping.json`:", "",
           "| Row status | Uses | Share |", "|---|---|---|"]
    out += [f"| {k} | {v} | {100 * v / total:.1f} % |" for k, v in by.most_common()]
    top = [(k, v) for k, v in sorted(uses.items(), key=lambda kv: -kv[1]) if rows.get(k, "unmapped") == "unmapped"][:15]
    out += ["", "Most used node types with no row yet:", "", "| Node | Uses | Files |", "|---|---|---|"]
    out += [f"| {k} | {v} | {r['node_files'].get(k, 0)} |" for k, v in top]
    return out + [""]


def md(receipt_path):
    r = json.loads(Path(receipt_path).read_text())
    n = r["routes"] or 1
    out = ["# X3D behaviour that reaches OpenUSD: a ROUTE census (generated)", "",
           f"*Generated by `tools/behaviour_corpus.py --md` from `{Path(receipt_path).name}` ({r['date']}). "
           "Static analysis with the behaviour lane's own rules; do not edit by hand.*", "",
           "## Corpus", "", "| Source | Repo | Commit |", "|---|---|---|"]
    out += [f"| {s['name']} | {s['repo'] or 'local, no remote'} | {s['commit'] or '—'} |" for s in r["sources"]]
    out += ["", f"{r['files_unique']} unique `.x3d` files (sha256), {r['parse_errors']} not parseable as XML; "
                f"**{r['files_with_routes']} have ROUTEs**, {r['routes']} ROUTEs in all. "
                f"{r['files_fully_baked']} files would have every ROUTE baked; {r['files_with_any_baked']} at least one. "
                f"{r['files_with_use']} files use DEF/USE (carried as instanceable references).", "",
            "## Where each ROUTE lands", "", "| Class | ROUTEs | Share | Meaning |", "|---|---|---|---|"]
    out += [f"| {c} | {k} | {100 * k / n:.1f} % | {CLASS_NOTE.get(c, '')} |" for c, k in r["classes"].items()]
    big = r["classes_without_5_largest"]; nb = sum(big.values()) or 1
    out += ["", f"Robustness: leaving out the 5 largest files (they hold {n - nb} ROUTEs), the baked share is "
                f"{100 * big.get('baked', 0) / nb:.1f} % and keyframe-next {100 * big.get('keyframe-next', 0) / nb:.1f} %.", "",
            "## By source", "", "| Source | " + " | ".join(r["classes"]) + " |", "|---|" + "---|" * len(r["classes"])]
    out += [f"| {s} | " + " | ".join(str(c.get(k, 0)) for k in r["classes"]) + " |" for s, c in r["by_source"].items()]
    out += ["", "## Most common patterns per class", ""]
    for c, pats in r["top_patterns"].items():
        out += [f"**{c}**", "", "| Pattern (fromType.field → toType.field) | Count |", "|---|---|"]
        out += [f"| `{p}` | {k} |" for p, k in pats]
        out += [""]
    out += coverage(r)
    out += ["## Reading it", "",
            "- **baked + keyframe-next** is what USD can carry as time samples: the share USD *can* hold without a "
            "runtime.",
            "- **sensor, event-logic, clock, script** is interaction: the precise list of X3D event patterns with no "
            "USD home, which is the input AOUSD's Characters, Motion and Interactivity group is defining.",
            "- Static only: geometry conversion is not attempted, PROTO bodies are scanned with their DEF names "
            "unscoped, and a ROUTE whose endpoint DEF is missing shows as `?`.", ""]
    return "\n".join(out)


if __name__ == "__main__":
    if sys.argv[1] == "--md":
        print(md(sys.argv[2]))
    else:
        run(sys.argv[1], sys.argv[2:])
