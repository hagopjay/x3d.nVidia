"""Phase 3 D9 study: which X3D Script nodes could be baked into USD time samples.

    PYTHONPATH=src python tools/script_census.py OUT.json NAME=DIR [NAME=DIR ...]

A Script's outputs are a function of time alone when every event that reaches it comes, through any chain of
interpolators, sequencers and other such scripts, from a TimeSensor's fraction_changed / time / elapsedTime, and its
own code reads no browser state beyond that. Then running it headless over one cycle and sampling its outputs is a
faithful bake (option (a) in docs/PHASE3.md D9). Anything fed by a sensor, a user event or Browser.* calls needs the
script itself at run time (option (b)).

Classes per Script (static, from ROUTEs and the script text):
  time-only   every input is time-driven, and the code has no Browser / createX3D / loadURL / addRoute calls
  init-only   no input ROUTEs at all: outputs set once in initialize() (bakeable as static values)
  dynamic     time-only by ROUTEs, but the code changes the scene graph or calls the browser
  interactive at least one input traces back to a sensor (Touch, Plane, Proximity, Keyboard, ...) or is untraceable
The ROUTEs counted per class are those leaving the Script (its outputs), which are the ROUTEs the census calls 'script'.
"""
from __future__ import annotations

import collections
import datetime as dt
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from x3dnv.x3d2usdbehave import pre

TIME_SOURCES = {("TimeSensor", f) for f in ("fraction_changed", "time", "elapsedTime", "cycleTime")}
PASS_THROUGH = ("Interpolator", "Sequencer", "Filter", "Script")   # carry time onwards when their inputs are time
DYNAMIC = re.compile(r"Browser\.|createX3DFromString|createX3DFromURL|loadURL|addRoute|deleteRoute|replaceWorld|"
                     r"Math\.random|new Date|Date\.now")


def classify(root):
    _, beh = pre(root)
    src = beh["src"]
    defs = {e.get("DEF"): e for e in src.iter() if e.get("DEF")}
    routes = beh["routes"]
    into = collections.defaultdict(list)
    for r in routes:
        into[r.get("toNode")].append((r.get("fromNode"), r.get("fromField")))
    memo = {}

    def time_driven(node, seen=()):
        if node in memo:
            return memo[node]
        if node in seen:
            return True                                    # a loop through time-driven nodes stays time-driven
        ins = into.get(node, [])
        ok = True
        for fn, ff in ins:
            e = defs.get(fn)
            if e is None:
                ok = False
            elif (e.tag, ff) in TIME_SOURCES:
                continue
            elif any(k in e.tag for k in PASS_THROUGH) and e.tag != "TimeSensor":
                ok = ok and time_driven(fn, seen + (node,))
            else:
                ok = False
            if not ok:
                break
        memo[node] = ok
        return ok

    out = []
    for name, e in defs.items():
        if e.tag != "Script":
            continue
        outs = sum(1 for r in routes if r.get("fromNode") == name)
        code = "".join(e.itertext()) + (e.get("url") or "")
        if not into.get(name):
            cls = "init-only"
        elif not time_driven(name):
            cls = "interactive"
        elif DYNAMIC.search(code):
            cls = "dynamic"
        else:
            cls = "time-only"
        out.append({"DEF": name, "class": cls, "inputs": len(into.get(name, [])), "output_routes": outs})
    return out


def run(out, sources):
    seen, rows = set(), []
    for spec in sources:
        name, _, d = spec.partition("=")
        for f in sorted(Path(d).expanduser().rglob("*.x3d")):
            b = f.read_bytes()
            h = hashlib.sha256(b).hexdigest()
            if h in seen or b"Script" not in b:
                continue
            seen.add(h)
            try:
                root = ET.fromstring(b)
            except ET.ParseError:
                continue
            for s in classify(root):
                rows.append(dict(s, source=name, path=str(f.relative_to(Path(d).expanduser()))))
    by = collections.Counter()
    for r in rows:
        by[r["class"]] += r["output_routes"]
    rec = {"schema": "x3dnv.script-census/0.1", "date": dt.date.today().isoformat(), "scripts": len(rows),
           "scripts_by_class": dict(collections.Counter(r["class"] for r in rows)),
           "output_routes_by_class": dict(by.most_common()), "rows": rows}
    Path(out).write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps({k: rec[k] for k in ("scripts", "scripts_by_class", "output_routes_by_class")}))


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2:])
