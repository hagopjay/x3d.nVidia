"""The demos site (index.html, demos/): every demo's files exist, no scene is forgotten, and nothing breaks when the site sits in a folder."""
import json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SITE = json.loads((ROOT / "demos/demos.json").read_text())


def missing(site, scenes):
    """Scenes that are in no demo and not excused."""
    shown = {s["file"] for d in site["demos"] for s in d["scenes"]}
    return sorted(set(scenes) - shown - set(site["not_shown"]))


SCENES = [p.relative_to(ROOT).as_posix() for p in (ROOT / "scenes").rglob("*.x3d")]


def test_every_scene_is_shown_or_excused():
    assert missing(SITE, SCENES) == []
    assert missing(SITE, SCENES + ["scenes/nvidia/new.x3d"]) == ["scenes/nvidia/new.x3d"]   # the check can fail


def test_entries_are_complete():
    ids = [d["id"] for d in SITE["demos"]]
    assert len(ids) == len(set(ids))
    for d in SITE["demos"]:
        assert all(d[k].strip() for k in ("id", "title", "blurb", "by")) and d["scenes"]
        assert d.get("page") or d.get("about")
        for f in [d["picture"], *(s["file"] for s in d["scenes"]), *([d["page"] + "index.html"] if "page" in d else []), *([d["proof"]] if "proof" in d else [])]:
            assert (ROOT / f).is_file(), f
        assert (ROOT / d["picture"]).stat().st_size < 300_000
        assert all((ROOT / s["file"]).stat().st_size < 12_000_000 for s in d["scenes"])


def test_pages_work_in_a_subfolder_and_alone():
    assert (ROOT / ".nojekyll").exists()
    for p in [ROOT / "index.html", ROOT / "demos/view.html", *ROOT.glob("demos/*/index.html")]:
        links = re.findall(r'(?:src|href)="([^"#]+)"', p.read_text())
        for u in links:
            if u.startswith(("http", "data:")):
                assert u.startswith(("https://fonts.googleapis.com/", "https://github.com/hagopjay/", "data:")), f"{p.name}: {u}"
            else:
                assert not u.startswith("/"), f"{p.name}: {u}"
                assert (p.parent / u.split("?")[0]).exists(), f"{p.name}: {u}"


def test_page_demos_name_their_scenes():
    """The two pages with their own code ask for exactly the files their entry lists."""
    wind, objects = ((ROOT / f"demos/{k}/index.html").read_text() for k in ("wind", "objects"))
    entry = {d["id"]: {s["file"] for s in d["scenes"]} for d in SITE["demos"]}
    assert {f"scenes/nvidia/wind-{k}.x3d" for k in re.findall(r"\{k:'(\w+)'", wind)} == entry["wind"]
    assert {f"scenes/nvidia/{k}.x3d" for k in re.findall(r"\['(\w+)','", objects)} == entry["objects"]
