import subprocess, sys, pathlib, shutil, yaml, tempfile
R = pathlib.Path(__file__).resolve().parents[1]
def run(root): return subprocess.run([sys.executable, str(R / "tools/tickets_lint.py")], cwd=root, capture_output=True, text=True)
def test_real_file_is_clean():
    assert run(R).returncode == 0
def test_control_cycle_is_refused(tmp_path):
    (tmp_path / "tools").mkdir(); shutil.copy(R / "tools/tickets_lint.py", tmp_path / "tools/")
    d = yaml.safe_load((R / "TICKETS.yaml").read_text())
    for t in d["tickets"]:
        if t["id"] == "FL-03": t["depends_on"].append("FL-04")   # FL-04 already depends on FL-03
    (tmp_path / "TICKETS.yaml").write_text(yaml.safe_dump(d))
    r = subprocess.run([sys.executable, str(tmp_path / "tools/tickets_lint.py")], capture_output=True, text=True)
    assert r.returncode == 1 and "cycle" in r.stdout
