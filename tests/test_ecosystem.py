import sys, pathlib, urllib.error
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import ecosystem as e

BASE = {"head": "a", "date": "2026-01-01", "licence": "MIT", "notice": None}
ROWS = {"o/r": {"area": "usd", "verdict": "trial", "pypi": "pkg", "note": "n"}}


def test_catalogue_and_page_agree():
    import json
    rows, state = e.catalogue(), json.loads(e.STATE.read_text())
    assert set(rows) == set(state["repos"])
    assert e.PAGE.read_text() == e.render(rows, state)            # the page was not edited by hand or left behind


def test_changes_name_what_matters():
    new = {**BASE, "head": "b", "date": "2026-02-01", "version": "2", "notice": "This project is deprecated", "licence": None}
    got = "\n".join(e.changes({"o/r": {**BASE, "version": "1"}}, {"o/r": new}, ROWS))
    assert "release of pkg: 1 -> 2" in got and "deprecated" in got and "licence of o/r" in got and "new commits" in got
    assert e.changes({"o/r": BASE}, {"o/r": BASE}, ROWS) == []


def test_silence_is_not_an_archive(monkeypatch):
    monkeypatch.setattr(e, "look", lambda r: {"ok": False})
    monkeypatch.setattr(e, "package", lambda n: None)
    s = e.scan(ROWS, {"o/r": {**BASE, "version": "1", "released": "2026-01-01"}}, 1)["o/r"]
    assert s["unreachable"] and s["head"] == "a" and s["version"] == "1"


def test_find_lists_only_what_is_missing():
    def get(url):
        if "/blocked/" in url:
            raise urllib.error.URLError("no")
        return [{"full_name": "O/R"}, {"full_name": "o/new", "pushed_at": "2026-03-01T00:00:00Z"}, {"full_name": "o/fork", "fork": True}]
    got = e.find(ROWS, ["o", "blocked"], get)
    assert [g["repo"] for g in got["o"]] == ["o/new"] and got["blocked"] is None
