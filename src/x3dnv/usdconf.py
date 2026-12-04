"""usdconf: grade any X3D -> OpenUSD translator against the Phase 1 conformance pack.

    PYTHONPATH=src:<pxr> python -m x3dnv.usdconf run [--reference] [--cmd "TOOL {in} {out}"] [--lanes scene,physics,splats]
                                   [--loom PATH_TO_x3d.loom] [--name NAME] [--out receipts/]
    PYTHONPATH=src python -m x3dnv.usdconf mapping [--receipt receipts/usdconf-....json]     # writes docs/X3D-USD-MAPPING.md

--reference runs each case with this project's reference converter for its lane:
    scene   x3d.loom formats/usd/x3dusd.py to-usd     (needs --loom or $X3DNV_LOOM)
    physics x3dnv.x3d2usdphysics                      (needs lxml)
    splats  x3dnv.splats
--cmd runs one external translator on every case (or on --lanes): {in} is the X3D file, {out} the .usda to write.

A case's status:
    pass     every 'fail'-severity assertion holds
    fail     at least one does not
    refused  the translator exited non-zero or wrote no file (it declined the input; not a crash of this tool)
    null     the translator could not run here (missing dependency); never counted as pass or fail
    carried / lost   for probe cases, which never fail

Assertions read only USD facts, never prim names, so the pack grades any translator. See conformance/cases.json.
"""
from __future__ import annotations

import datetime as _dt
import json
import math
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / "conformance"
MISSING_DEP = re.compile(r"No module named '([^']+)'|ModuleNotFoundError: No module named (\S+)")


# --------------------------------------------------------------------------- translators

def reference_cmd(lane: str, loom: Path | None) -> list[str] | None:
    py = sys.executable
    if lane == "scene":
        if not loom:
            return None
        return [py, str(Path(loom) / "formats/usd/x3dusd.py"), "to-usd", "{in}", "{out}"]
    if lane == "physics":
        return [py, "-m", "x3dnv.x3d2usdphysics", "{in}", "{out}"]
    if lane == "splats":
        return [py, "-m", "x3dnv.splats", "{in}", "{out}"]
    if lane in ("behaviour", "instancing", "lights", "hanim", "proto", "geometry"):
        if not loom:
            return None
        return [py, "-m", "x3dnv.x3d2usdbehave", "{in}", "{out}", "--loom", str(loom)]
    raise ValueError(lane)


def scrub(text: str, src: Path, out: Path) -> str:
    """Receipts are published: replace local paths with placeholders."""
    for p, tag in ((out, "{out}"), (src, "{in}"), (out.parent, "{tmp}"), (ROOT, "{repo}"), (Path.home(), "~")):
        text = text.replace(str(p), tag)
    return text


def translate(cmd: list[str], src: Path, out: Path) -> dict:
    argv = [a.replace("{in}", str(src)).replace("{out}", str(out)) for a in cmd]
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(ROOT / "src")] + [p for p in [env.get("PYTHONPATH")] if p])
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=300, env=env, cwd=str(out.parent))
    except subprocess.TimeoutExpired:
        return {"status": "refused", "why": "timeout after 300 s"}
    tail = [scrub(x, src, out) for x in (p.stderr or p.stdout or "").strip().splitlines()[-3:]]
    if p.returncode != 0 or not out.exists():
        m = MISSING_DEP.search(p.stderr or "")
        if m:
            return {"status": "null", "why": f"missing dependency: {m.group(1) or m.group(2)}"}
        return {"status": "refused", "why": " | ".join(tail)[:300], "exit": p.returncode}
    return {"status": "written", "log": " | ".join(tail)[:300]}


# --------------------------------------------------------------------------- USD facts

def _prims(stage, a):
    from pxr import Usd
    for p in stage.Traverse(Usd.TraverseInstanceProxies()):
        t = p.GetTypeName()
        if a.get("type") and t != a["type"]:
            continue
        if a.get("type_prefix") and not (t.startswith(a["type_prefix"]) and t.endswith(a.get("type_suffix", ""))):
            continue
        if a.get("api") and not any(s.split(":")[0] == a["api"] for s in p.GetAppliedSchemas()):
            continue
        yield p


def _flat(v):
    """Any USD value -> a flat list of python scalars and strings."""
    if v is None:
        return []
    if isinstance(v, (str, bytes)):
        return [v]
    if isinstance(v, dict):
        return [x for k, w in v.items() for x in [k] + _flat(w)]
    try:
        return [x for w in v for x in _flat(w)]
    except TypeError:
        return [v]


def _close(got, want, tol):
    g, w = _flat(got), _flat(want)
    if len(g) != len(w):
        return False
    try:
        return all(math.isclose(float(a), float(b), rel_tol=0, abs_tol=tol) for a, b in zip(g, w))
    except (TypeError, ValueError):
        return False


def _value_anywhere(stage, value):
    want = value
    layer = stage.GetRootLayer()
    pools = [_flat(dict(layer.customLayerData or {}))]
    for p in stage.Traverse():
        pools.append(_flat(dict(p.GetCustomData() or {})))
        for at in p.GetAttributes():
            try:
                pools.append(_flat(at.Get()))
            except Exception:  # noqa: BLE001 - an unreadable attribute is just not a match
                pass
    for pool in pools:
        for x in pool:
            if isinstance(want, str) and isinstance(x, str) and want in x:
                return True
            if not isinstance(want, str) and not isinstance(x, (str, bytes)):
                try:
                    if math.isclose(float(x), float(want), abs_tol=1e-9):
                        return True
                except (TypeError, ValueError):
                    pass
    return False


_SKINNED = {}


def _skinned(stage):
    from pxr import Usd, UsdSkel
    if not any(p.IsA(UsdSkel.Root) for p in stage.Traverse()):
        return stage
    key = id(stage)
    if key not in _SKINNED:
        flat = Usd.Stage.Open(stage.Flatten())
        UsdSkel.BakeSkinning(flat.Traverse())
        _SKINNED[key] = (stage, flat)        # hold the source too, so its id is not reused while cached
    return _SKINNED[key][1]


def check(stage, a) -> tuple[bool, str]:
    from pxr import Gf, Usd, UsdGeom
    k = a["kind"]
    if k == "count":
        n = sum(1 for _ in _prims(stage, a))
        ok = n >= a.get("min", 0) and n <= a.get("max", 10 ** 9)
        return ok, f"{n} found"
    if k == "attr":
        seen = []
        for p in _prims(stage, a):
            at = p.GetAttribute(a["attr"])
            if not at or not at.HasValue():
                continue
            v = at.Get(Usd.TimeCode(stage.GetStartTimeCode() + a["t"] * stage.GetTimeCodesPerSecond())) \
                if "t" in a else at.Get()
            if v is None:
                continue
            seen.append(v)
            if "len" in a and len(v) == a["len"]:
                return True, f"len {len(v)} on {p.GetPath()}"
            if "approx" in a and _close(v, a["approx"], a.get("tol", 1e-6)):
                return True, f"{_flat(v)[:6]} on {p.GetPath()}"
        return False, f"values seen: {[(_flat(s)[:6]) for s in seen[:4]]}"
    if k == "any_of":
        notes = []
        for sub in a["of"]:
            ok, why = check(stage, sub)
            if ok:
                return True, why
            notes.append(why)
        return False, " / ".join(notes)
    if k == "value_anywhere":
        ok = _value_anywhere(stage, a["value"])
        return ok, "found" if ok else "absent"
    if k == "stage":
        mpu = UsdGeom.GetStageMetersPerUnit(stage)
        ok = math.isclose(mpu, a["metersPerUnit"], rel_tol=1e-9)
        return ok, f"metersPerUnit {mpu}, upAxis {UsdGeom.GetStageUpAxis(stage)}"
    if k == "bbox":
        cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_], useExtentsHint=False)
        r = cache.ComputeWorldBound(stage.GetPseudoRoot()).ComputeAlignedRange()
        if r.IsEmpty():
            return False, "empty bounds"
        size = [float(x) for x in r.GetSize()]
        up = UsdGeom.GetStageUpAxis(stage)
        ui = {"X": 0, "Y": 1, "Z": 2}[up]
        sx, sy, sz = a["x3d_size"]
        rest = sorted(size[i] for i in range(3) if i != ui)
        tol = a.get("tol", 1e-5)
        ok = math.isclose(size[ui], sy, abs_tol=tol) and all(
            math.isclose(g, w, abs_tol=tol) for g, w in zip(rest, sorted([sx, sz])))
        return ok, f"size {[round(s, 6) for s in size]} with upAxis {up}"
    if k == "center_at":
        # world bounding-box centre along X3D's x axis at t seconds (x is x in both Y-up and Z-up conversions).
        # A stage with UsdSkel is graded on its skinned result (UsdSkel.BakeSkinning on an in-memory copy), so a
        # translator may carry H-Anim as a skeleton or as plain animated Xforms.
        stage = _skinned(stage)
        tc = stage.GetStartTimeCode() + a["t"] * stage.GetTimeCodesPerSecond()
        # gprims only: a Skeleton's own extent (its joint positions) is not geometry
        cache = UsdGeom.BBoxCache(Usd.TimeCode(tc), [UsdGeom.Tokens.default_], useExtentsHint=False)
        r = Gf.Range3d()
        for p in stage.Traverse(Usd.TraverseInstanceProxies()):
            if p.IsA(UsdGeom.Gprim):
                r.UnionWith(cache.ComputeWorldBound(p).ComputeAlignedRange())
        if r.IsEmpty():
            return False, "empty bounds"
        cx = float(r.GetMidpoint()[0])
        return math.isclose(cx, a["x"], abs_tol=a.get("tol", 1e-3)), f"centre x {cx:.5f} at time code {tc:g}"
    if k == "visible_at":
        # gprims whose computed visibility is not 'invisible' at t seconds: how many, and the x centre of their bounds
        tc = Usd.TimeCode(stage.GetStartTimeCode() + a["t"] * stage.GetTimeCodesPerSecond())
        cache = UsdGeom.BBoxCache(tc, [UsdGeom.Tokens.default_], useExtentsHint=False)
        seen = [p for p in stage.Traverse(Usd.TraverseInstanceProxies()) if p.IsA(UsdGeom.Gprim)
                and UsdGeom.Imageable(p).ComputeVisibility(tc) != UsdGeom.Tokens.invisible]
        ok = len(seen) == a["count"]
        cx = None
        if seen and "center_x" in a:
            r = Gf.Range3d()
            for p in seen:
                r.UnionWith(cache.ComputeWorldBound(p).ComputeAlignedRange())
            cx = float(r.GetMidpoint()[0])
            ok = ok and math.isclose(cx, a["center_x"], abs_tol=a.get("tol", 1e-3))
        return ok, f"{len(seen)} visible" + (f", centre x {cx:.4f}" if cx is not None else "")
    if k == "prototypes":
        # USD instancing: how many shared prototypes the stage composes (X3D sharing that reached USD's own)
        n = len(stage.GetPrototypes())
        return a.get("min", 0) <= n <= a.get("max", 10 ** 9), f"{n} prototypes"
    if k == "def_kept":
        d = a["def"]
        for p in stage.Traverse():
            if p.GetName() == d or d in [str(v) for v in dict(p.GetCustomData() or {}).values()]:
                return True, f"at {p.GetPath()}"
        return False, "DEF not kept as a name or customData"
    raise ValueError(f"unknown assertion kind {k}")


def grade(usd_path: Path, case: dict) -> dict:
    from pxr import Usd
    stage = Usd.Stage.Open(str(usd_path))
    rows, failed = [], False
    for a in case["asserts"]:
        try:
            ok, why = check(stage, a)
        except Exception as e:  # noqa: BLE001 - a broken stage is a failed assertion, recorded
            ok, why = False, f"error: {e}"
        sev = a.get("severity", "fail")
        rows.append({"assert": a, "ok": ok, "why": why, "severity": sev})
        failed |= (not ok and sev == "fail")
    if case.get("probe"):
        status = "lost" if failed else "carried"
    else:
        status = "fail" if failed else "pass"
    return {"status": status, "asserts": rows}


# --------------------------------------------------------------------------- run

def run(cases_path: Path, cmd: list[str] | None, lanes: set[str] | None, loom: Path | None, name: str) -> dict:
    import pxr
    pack = json.loads(cases_path.read_text())
    results = []
    with tempfile.TemporaryDirectory(prefix="usdconf-") as td:
        for case in pack["cases"]:
            if lanes and case["lane"] not in lanes:
                continue
            c = cmd or reference_cmd(case["lane"], loom)
            src = cases_path.parent / "cases" / f"{case['id']}.x3d"
            out = Path(td) / f"{case['id']}.usda"
            row = {"id": case["id"], "lane": case["lane"], "covers": case["covers"], "probe": bool(case.get("probe"))}
            if c is None:
                row.update(status="null", why=f"no translator for lane {case['lane']} (pass --loom)")
            else:
                t = translate(c, src, out)
                if t["status"] != "written":
                    row.update(t)
                    if case.get("probe") and t["status"] == "refused":
                        row["status"] = "lost"
                else:
                    row.update(grade(out, case), log=t.get("log"))
            results.append(row)
            print(f"[usdconf] {row['status']:8} {case['id']}" + (f"  ({row.get('why')})" if row.get("why") else ""),
                  flush=True)
    tally = {}
    for r in results:
        tally[r["status"]] = tally.get(r["status"], 0) + 1
    pxr_ver = getattr(pxr, "__version__", None) or ".".join(map(str, pxr.Usd.GetVersion()))
    return {"schema": "x3dnv.usdconf-receipt/0.1", "name": name,
            "date": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
            "translator": "reference" if cmd is None else " ".join(cmd), "pack": pack["schema"],
            "tools": {"python": sys.version.split()[0], "pxr": pxr_ver,
                      "pxr_from": str(Path(pxr.__file__).parent).replace(str(Path.home()), "~")},
            "tally": tally, "cases": results}


# --------------------------------------------------------------------------- mapping doc

def mapping_doc(receipt: dict | None) -> str:
    idx = json.loads((ROOT / "spec/x3d-node-index.json").read_text())
    spec = json.loads((ROOT / "spec/mapping.json").read_text())
    rows = {r["x3d"]: r for r in spec["rows"]}
    measured = {}
    for c in (receipt or {}).get("cases", []):
        for n in c["covers"]:
            measured.setdefault(n, []).append((c["id"], c["status"]))
    nodes = idx["versions"]["4.1"]["nodes"]
    added = set(idx["added_in_4.1"])
    out = ["# X3D → OpenUSD mapping (generated)", "",
           f"*Generated by `python -m x3dnv.usdconf mapping` from `spec/mapping.json`, `spec/x3d-node-index.json` "
           f"(X3D 4.1 CD, {len(nodes)} concrete nodes, fetched {idx['fetched']})"
           + (f" and receipt `{receipt['name']}` ({receipt['date']}, pxr {receipt['tools']['pxr']})" if receipt else "")
           + ". Do not edit by hand.*", "",
           "Status: **measured** = a conformance case covering the node passed with the reference converter (or, for "
           "a probe, recorded what happened); **specified** = the mapping is written but no passing case covers it; "
           "**lost** = the reference converter reports the node as not carried; **out of Phase 1** = a lane later "
           "phases own; **unmapped** = no row yet.", ""]
    counts = {}
    table = ["| X3D node | 4.1 new | USD target | Lane | Status | Cases |", "|---|---|---|---|---|---|"]
    for n in nodes:
        r = rows.get(n)
        cases = measured.get(n, [])
        if r is None:
            status = "unmapped"
        elif r.get("status") in ("lost", "out of Phase 1"):
            status = r["status"]
        elif cases and all(s in ("pass", "carried") for _, s in cases):
            status = "measured"
        else:
            status = "specified"
        counts[status] = counts.get(status, 0) + 1
        if r is None:
            continue
        cs = ", ".join(f"{i} ({s})" for i, s in cases) or "—"
        table.append(f"| {n} | {'yes' if n in added else ''} | {r['usd']} | {r['lane']} | {status} | {cs} |")
    out += ["| Status | Nodes |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(counts.items())] + [""]
    out += ["Only nodes with a row are listed below; the other "
            f"{counts.get('unmapped', 0)} of {len(nodes)} are unmapped in Phase 1.", ""] + table + [""]
    if spec.get("notes"):
        out += ["## Notes", ""] + [f"- {x}" for x in spec["notes"]] + [""]
    return "\n".join(out)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="x3dnv-usdconf", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--reference", action="store_true")
    r.add_argument("--cmd", dest="tool")
    r.add_argument("--lanes")
    r.add_argument("--loom", default=os.environ.get("X3DNV_LOOM"))
    r.add_argument("--name")
    r.add_argument("--cases", default=str(PACK / "cases.json"))
    r.add_argument("--out", default=str(ROOT / "receipts"))
    m = sub.add_parser("mapping")
    m.add_argument("--receipt")
    m.add_argument("--out", default=str(ROOT / "docs/X3D-USD-MAPPING.md"))
    a = ap.parse_args(argv)
    if a.cmd == "run":
        if bool(a.reference) == bool(a.tool):
            ap.error("give exactly one of --reference or --cmd")
        cmd = shlex.split(a.tool) if a.tool else None
        day = _dt.date.today().strftime("%Y%m%d")
        name = a.name or ("reference" if a.reference else "external")
        rec = run(Path(a.cases), cmd, set(a.lanes.split(",")) if a.lanes else None,
                  Path(a.loom).expanduser() if a.loom else None, f"usdconf-{day}-{name}")
        Path(a.out).mkdir(parents=True, exist_ok=True)
        p = Path(a.out) / f"{rec['name']}.json"
        p.write_text(json.dumps(rec, indent=1, default=str) + "\n")
        print(f"[usdconf] {rec['tally']} -> {p}")
    else:
        rec = json.loads(Path(a.receipt).read_text()) if a.receipt else None
        Path(a.out).write_text(mapping_doc(rec))
        print(f"[usdconf] wrote {a.out}")


if __name__ == "__main__":
    main()
