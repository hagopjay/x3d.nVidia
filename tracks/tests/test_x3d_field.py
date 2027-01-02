import re
import numpy as np, pytest
from fieldlayer import field, witness_roundtrip as wit, x3d_field as xf


@pytest.fixture
def made(tmp_path):
    rng = np.random.default_rng(3)
    v = rng.uniform(-119, -61, (5, 7)).astype("f4")
    v[2, 3] = np.nan
    d = field.write(tmp_path / "f", v, id="t", producer={"name": "test", "version": "1"}, quantity={"name": "path_gain", "unit": "dB", "transform": "10log10"}, origin=[-10, 4, 1.5],
                    cell=(4, 2), vmin=-120, vmax=-60, frame="t", up_axis="Z", inputs=[], seed=3, tools={})
    def scene(edit=lambda s: s):
        p = tmp_path / "s.x3d"
        p.write_text("<X3D><Scene>" + edit(xf.grid_shape(d, field.read(tmp_path / "f")[1], "M")) + "</Scene></X3D>")
        return wit.check(p, tmp_path / "f")
    return d, v, scene, tmp_path


def rows(s, f):
    """Apply f to the list of cell colours in the file."""
    c = re.search(r'<Color color="([^"]*)"', s).group(1)
    n = c.split()
    return s.replace(c, " ".join(x for cell in f([n[i:i + 3] for i in range(0, len(n), 3)]) for x in cell))


def test_reads_back_within_the_bound(made):
    r = made[2]()
    assert r["ok"] and r["cells"] == 35 and r["max_error"] <= r["bound"]


def test_control_one_edited_colour_is_refused(made):
    assert not made[2](lambda s: rows(s, lambda c: [["0.95", "0.7", "0.1"]] + c[1:]))["ok"]


def test_control_swapped_rows_are_refused(made):
    assert not made[2](lambda s: rows(s, lambda c: c[7:14] + c[:7] + c[14:]))["ok"]


def test_control_moved_by_half_a_cell_is_refused(made):
    assert not made[2](lambda s: s.replace('translation="-10 ', 'translation="-8 '))["ok"]


def test_control_hidden_gap_is_refused(made):
    assert not made[2](lambda s: rows(s, lambda c: [["0.35", "0.8", "0.3"] if x == ["0.35"] * 3 else x for x in c]))["ok"]


def test_out_of_range_is_refused_unless_clipped(made):
    d, v, _, _ = made
    w = v.copy(); w[0, 0] = -10
    with pytest.raises(xf.OutOfRange):
        xf.grid_shape(d, w, "M")
    assert 'name="clippedCells" value="1"' in xf.grid_shape(d, w, "M", clip=True)


def test_values_file_must_match_its_descriptor(made):
    f = made[3] / "f" / "values.f32"
    f.write_bytes(f.read_bytes()[:-4] + b"\0\0\0\0")
    with pytest.raises(ValueError, match="does not match"):
        field.read(made[3] / "f")


def test_shipped_canyon_scene_reads_back():
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    folders = sorted((root / "x3d.rf/fields/canyon").glob("mast-*"))
    got = [wit.check(root.parent / "scenes/nvidia/radio-street-canyon.x3d", f) for f in folders]
    assert len(got) == 6 and all(r["ok"] for r in got)
