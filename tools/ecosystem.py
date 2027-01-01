#!/usr/bin/env python3
"""The NVIDIA-side repositories, judged by what they do for X3D, and a way to see what changed since last time.

    python tools/ecosystem.py scan      # look at every repository in ecosystem/catalogue.tsv; writes state.json, prints the changes
    python tools/ecosystem.py find      # repositories in the watched organisations that the catalogue does not list yet
    python tools/ecosystem.py render    # catalogue.tsv + state.json -> ECOSYSTEM.md

Standard library and git only. `scan` needs no account: it reads each repository's newest commit (a clone with no files), its
licence and the first lines of its README, and each package's newest release on PyPI. `find` uses GitHub's public API (60 calls
an hour without an account; set GITHUB_TOKEN for more). Judgement stays in catalogue.tsv, by hand; facts stay in state.json.
A repository that did not answer keeps its old facts and is reported, never written down as gone.
"""
from __future__ import annotations
import argparse, datetime, json, os, pathlib, re, subprocess, tempfile, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
CAT, STATE, PAGE = ROOT / "ecosystem/catalogue.tsv", ROOT / "ecosystem/state.json", ROOT / "ECOSYSTEM.md"
VERDICTS = {"use": "Used here", "trial": "Worth a quest next", "watch": "Watch", "skip": "No X3D job", "gone": "Archived, deprecated or moved"}
AREAS = {"assets": "Assets and generators", "usd": "OpenUSD tools", "physics": "Physics", "render": "Rendering", "splats": "Splats and capture",
         "motion": "People and motion", "robots": "Robots", "web": "To the browser", "kit": "Omniverse apps", "remix": "RTX Remix",
         "models": "Models and agents", "compute": "GPU computing and science", "infra": "Servers and devices"}
ORGS = ["NVIDIA-Omniverse", "NVIDIAGameWorks", "NVIDIA", "NVlabs", "nv-tlabs", "newton-physics", "isaac-sim", "NVIDIA-RTX", "NVIDIA-ISAAC-ROS", "nvidia-isaac",
        "NVIDIA-AI-Blueprints", "NVIDIA-Omniverse-blueprints", "NVIDIA-NeMo", "nvidia-cosmos", "nvpro-samples", "nvidia-holoscan", "isaac-for-healthcare", "rapidsai"]
NOTICE = re.compile(r"[^.\n>|]*(?:repository|project|library|code|version|toolkit|bindings?|this|evaluator|skills)[^.\n|]*\b(deprecated|archived|no longer (?:actively )?maintained|end of life|has moved|have moved|been moved|superseded|now read-only|upstreamed|final release)\b[^.\n]*", re.I)


def catalogue(path=CAT) -> dict:
    rows = {}
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cells = line.split("\t")
        if len(cells) != 5:
            raise SystemExit(f"{path.name}:{n}: five tab-separated cells expected, {len(cells)} found")
        repo, area, verdict, pypi, note = cells
        if area not in AREAS or verdict not in VERDICTS or repo in rows or not note:
            raise SystemExit(f"{path.name}:{n}: unknown area or verdict, a repeated repository, or no note: {line[:80]}")
        rows[repo] = {"area": area, "verdict": verdict, "pypi": pypi or None, "note": note}
    return rows


def fetch(url, limit=400_000):
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ecosystem-scan"}), timeout=20).read(limit).decode("utf8", "replace")
    except (urllib.error.URLError, OSError):
        return None


def licence(text):
    """SPDX-style guess from a licence file's own words; None when it is not one of these."""
    t = " ".join((text or "").split())[:6000]
    for name, pat in (("Apache-2.0", r"Apache License,? Version 2\.0|Apache-2\.0 license"), ("MPL-2.0", "Mozilla Public License"), ("LGPL", "LESSER GENERAL PUBLIC"), ("GPL", "GNU GENERAL PUBLIC LICENSE"),
                      ("NVIDIA, proprietary", r"NVIDIA (?:Omniverse|Software) License|LICENSE AGREEMENT FOR NVIDIA|NVIDIA.{0,60}(?:proprietary|End User License)"),
                      ("non-commercial", r"non-?commercial"), ("MIT", "Permission is hereby granted, free of charge"), ("BSD-3-Clause", "Redistribution and use in source and binary forms.*(?:Neither|nor) the name"),
                      ("BSD-2-Clause", "Redistribution and use in source and binary forms"), ("Zlib", "provided 'as-is', without any express")):
        if re.search(pat, t, re.I):
            return name
    return None


def look(repo) -> dict:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "true", "GIT_LFS_SKIP_SMUDGE": "1"}
    with tempfile.TemporaryDirectory() as t:
        try:                                                     # one commit, no folders, no files
            p = subprocess.run(["git", "clone", "-q", "--bare", "--depth", "1", "--filter=tree:0", f"https://github.com/{repo}", t + "/r"], env=env, capture_output=True, text=True, timeout=45)
            if p.returncode:
                return {"ok": False}
            head, date = subprocess.run(["git", "-C", t + "/r", "log", "-1", "--format=%h %cs"], env=env, capture_output=True, text=True, timeout=20).stdout.split()
        except (subprocess.TimeoutExpired, ValueError):
            return {"ok": False}
    raw = f"https://raw.githubusercontent.com/{repo}/HEAD/"
    lic = next((x for x in (fetch(raw + f) for f in ("LICENSE", "LICENSE.md", "LICENSE.txt", "LICENSE.rst", "license.txt", "COPYING")) if x), None)
    readme = (fetch(raw + "README.md") or fetch(raw + "README.rst") or "")[:1500]
    m = NOTICE.search(re.sub(r"[*_`#]|<[^>]+>|\]\([^)]*\)|[\[\]]", "", readme))
    return {"ok": True, "head": head[:10], "date": date, "licence": licence(lic) or ("see its licence file" if lic else None), "notice": " ".join(m.group(0).split())[:200] if m else None}


def package(name):
    try:
        d = json.loads(fetch(f"https://pypi.org/pypi/{name}/json", 40_000_000) or "")
        v = d["info"]["version"]
        up = d["releases"].get(v) or []
        return {"version": v, "date": up[0]["upload_time"][:10] if up else None}
    except (ValueError, KeyError):
        return None


def changes(old, new, rows) -> list[str]:
    out = []
    for r, n in new.items():
        o = old.get(r)
        if o is None:
            out.append(f"new in the catalogue: {r}")
            continue
        if n.get("unreachable") and not o.get("unreachable"):
            out.append(f"did not answer: {r} (moved, private or a passing fault)")
        if n.get("notice") and n["notice"] != o.get("notice"):
            out.append(f"notice on {r}: {n['notice']}")
        if n.get("licence") != o.get("licence"):
            out.append(f"licence of {r}: {o.get('licence')} -> {n.get('licence')}")
        if n.get("version") and n["version"] != o.get("version"):
            out.append(f"release of {rows[r]['pypi']}: {o.get('version')} -> {n['version']}")
        if n.get("head") != o.get("head") and rows[r]["verdict"] in ("use", "trial"):
            out.append(f"new commits in {r} ({rows[r]['verdict']}): {o.get('date')} -> {n.get('date')}")
    return out + [f"left the catalogue: {r}" for r in old if r not in new]


def scan(rows, old, workers=16) -> dict:
    with ThreadPoolExecutor(workers) as ex:
        looks = dict(zip(rows, ex.map(look, rows)))
        names = [v["pypi"] for v in rows.values() if v["pypi"]]
        packs = dict(zip(names, ex.map(package, names)))
    out = {}
    for r, v in rows.items():
        s = looks[r]
        row = {k: x for k, x in s.items() if k != "ok"} if s["ok"] else {**{k: old.get(r, {}).get(k) for k in ("head", "date", "licence", "notice")}, "unreachable": True}
        if v["pypi"]:
            p = packs[v["pypi"]] or {"version": old.get(r, {}).get("version"), "date": old.get(r, {}).get("released")}
            row["version"], row["released"] = p["version"], p["date"]
        out[r] = row
    return out


def find(rows, orgs=ORGS, get=None) -> dict:
    """Repositories the catalogue lacks, or None for an organisation GitHub would not list."""
    def api(url):
        h = {"User-Agent": "ecosystem-scan", "Accept": "application/vnd.github+json"}
        if os.environ.get("GITHUB_TOKEN"):
            h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
        return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30).read())
    known, out = {r.lower() for r in rows}, {}
    for o in orgs:
        got, page = [], 1
        try:
            while True:
                part = (get or api)(f"https://api.github.com/orgs/{o}/repos?per_page=100&sort=pushed&page={page}")
                got += part
                if len(part) < 100:
                    break
                page += 1
        except (urllib.error.URLError, OSError, ValueError):
            out[o] = None
            continue
        out[o] = [{"repo": g["full_name"], "about": g.get("description"), "pushed": (g.get("pushed_at") or "")[:10], "archived": g.get("archived")} for g in got
                  if g["full_name"].lower() not in known and not g.get("fork")]
    return out


def render(rows, state) -> str:
    st, n = state["repos"], {v: sum(r["verdict"] == v for r in rows.values()) for v in VERDICTS}
    down = sum(bool(s.get("unreachable")) for s in st.values())
    o = ["# ECOSYSTEM: NVIDIA's repositories, judged by what they do for X3D", "",
         "*Written by `python tools/ecosystem.py render`. Edit `ecosystem/catalogue.tsv`, not this page.*", "",
         f"{len(rows)} repositories, looked at on {state['scanned']}" + (f"; {down} did not answer, and show their last known facts" if down else "") + ". The reading of what it all means is in [`docs/NVIDIA-ECOSYSTEM.md`](docs/NVIDIA-ECOSYSTEM.md).", "",
         "| Verdict | Repositories |", "|---|---|", *[f"| **{VERDICTS[v]}** | {k} |" for v, k in n.items()], "",
         "Date is the newest commit. Package is the newest release on PyPI that day. Licence is read from the repository's own file and is a guess where the text is unusual: read it before shipping anything.", ""]

    def table(pick):
        t = ["| Repository | Date | Package | Licence | For X3D |", "|---|---|---|---|---|"]
        for r in sorted(pick, key=str.lower):
            s, v = st.get(r, {}), rows[r]
            t.append(f"| [{r}](https://github.com/{r}) | {s.get('date') or 'unknown'} | {(v['pypi'] + ' ' + (s.get('version') or '')).strip() if v['pypi'] else ''} | {s.get('licence') or 'none found'} | {v['note']} |")
        return t + [""]
    for v in ("use", "trial"):
        o += [f"## {VERDICTS[v]}", ""] + table([r for r in rows if rows[r]["verdict"] == v])
    o += ["## Watch", ""]
    for a, title in AREAS.items():
        pick = [r for r in rows if rows[r]["verdict"] == "watch" and rows[r]["area"] == a]
        if pick:
            o += [f"### {title}", ""] + table(pick)
    for v in ("gone", "skip"):
        o += [f"## {VERDICTS[v]}", ""]
        for a, title in AREAS.items():
            pick = sorted((r for r in rows if rows[r]["verdict"] == v and rows[r]["area"] == a), key=str.lower)
            if pick:
                o += [f"- **{title}:** " + "; ".join(f"[{r}](https://github.com/{r}) ({rows[r]['note']})" for r in pick)]
        o.append("")
    return "\n".join(o).rstrip() + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0]); ap.add_argument("what", choices=["scan", "find", "render"])
    what, rows = ap.parse_args(argv).what, catalogue()
    state = json.loads(STATE.read_text()) if STATE.exists() else {"scanned": None, "repos": {}}
    if what == "scan":
        new = {"scanned": datetime.date.today().isoformat(), "repos": scan(rows, state["repos"])}
        if state["repos"]:
            print("\n".join(changes(state["repos"], new["repos"], rows)) or "nothing changed")
        odd = [r for r, s in new["repos"].items() if s.get("notice") and rows[r]["verdict"] != "gone"]
        print(f"\n{len(rows)} repositories, {sum(bool(s.get('unreachable')) for s in new['repos'].values())} did not answer. Notices on ones not marked gone:", *[f"  {r}: {new['repos'][r]['notice']}" for r in odd], sep="\n")
        STATE.write_text(json.dumps(new, indent=1, sort_keys=True) + "\n")
        PAGE.write_text(render(rows, new))
    elif what == "render":
        PAGE.write_text(render(rows, state))
    else:
        for o, got in find(rows).items():
            print(f"{o}: " + ("GitHub would not list it (rate limit or no access)" if got is None else f"{len(got)} not in the catalogue"))
            for g in got or []:
                print(f"  {g['repo']}  {g['pushed']}{'  archived' if g['archived'] else ''}  {(g['about'] or '')[:110]}")


if __name__ == "__main__":
    main()
