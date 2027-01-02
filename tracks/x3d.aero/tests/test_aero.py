import json, pathlib, sys
import numpy as np, pytest

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
pytest.importorskip("PIL"); pytest.importorskip("scipy")
import witness
from flow import Flow, vertex_normals
from make_tunnel_scene import CP, CP_RANGE, SPEED, SPEED_RANGE, ramp_coordinate, ramp_picture, ramp_value, thin_path
from fieldlayer import colormap as cm

SCENE, FIELDS = HERE.parents[1] / "scenes/nvidia/wind-tunnel.x3d", HERE / "fields"


@pytest.fixture
def block(tmp_path):
    """A 6 x 8 x 4 cell block off the floor in air whose pressure falls steadily from nose to tail and from floor to roof."""
    nx, ny, nz, dx = 30, 20, 16, 0.1
    solid = np.zeros((nz, ny, nx), np.uint8); solid[4:8, 6:14, 10:16] = 1
    z, y, x = np.meshgrid(*(np.arange(k) for k in (nz, ny, nx)), indexing="ij")
    mean = np.zeros((nz, ny, nx, 4), np.float32); mean[..., 0] = 1; mean[..., 3] = -0.02 * x - 0.03 * z
    solid.tofile(tmp_path / "vox-block.bin"); mean[solid > 0] = 0; mean.tofile(tmp_path / "block.mean")
    np.savetxt(tmp_path / "block.force", np.ones((64, 3)))
    (tmp_path / "vox.json").write_text(json.dumps({"n": [nx, ny, nz], "cell": dx, "x0": 0.0, "y0": 0.0, "shapes": {"block": {"frontal_m2": 0.32}}}))
    return Flow(tmp_path, "block")


def test_pressure_force_of_a_block(block):
    d, lift = block.pressure_force()
    # front and back faces are 7 cells apart in x, so the pressures differ by 0.14 over 0.32 m2; floor and roof 5 apart: 0.15 over 0.48 m2
    assert d.sum() == pytest.approx(0.14 * 0.32, rel=1e-5) and lift == pytest.approx(0.15 * 0.48, rel=1e-5)


def test_car_frame_and_surface_sampling(block):
    assert block.vel[~block.solid][:, 0] == pytest.approx(-1)                     # the wind blows towards the tail
    nose = np.array([[2.0, 1.0, 0.6]])                                            # the block spans x 1.4 to 2.0 in the car frame
    assert block.solid[:, :, 14:20].any() and not block.solid[:, :, 20:].any()
    for n in ([1.0, 0, 0], [-1.0, 0, 0]):                                         # either winding of the face finds the open side
        got = block.on_surface(nose, np.array([n]))[0]
        assert -0.35 < got < -0.25


@pytest.mark.parametrize("stops,rng", [(CP, CP_RANGE), (SPEED, SPEED_RANGE)])
def test_maps_carry_values(stops, rng):
    w = cm.roundtrip_witness(*rng, n=20001, stops=stops, bits=8)
    assert w["ok"] and w["bound"] < 0.012 * (rng[1] - rng[0]) / 1.5
    v = np.linspace(*rng, 999)
    assert np.abs(ramp_value(ramp_coordinate(v, rng)[:, 0], rng) - v).max() < 1e-12
    assert np.abs(cm.decode(ramp_picture(stops)[0], *rng, stops=stops) - np.linspace(*rng, 256)).max() < w["bound"]


def test_witness_and_scene_use_the_same_maps():
    assert np.array_equal(witness.CP_STOPS, CP) and np.array_equal(witness.SPEED_STOPS, SPEED) and (witness.CP, witness.SPEED) == (CP_RANGE, SPEED_RANGE)


def test_thinned_line_stays_close():
    t = np.linspace(0, 6, 400); p = np.stack([t, np.sin(t), 0 * t], 1); k = thin_path(p, 0.006)
    assert len(k) < 80 and k[0] == 0 and k[-1] == 399
    assert np.abs(np.interp(t, t[k], p[k, 1]) - p[:, 1]).max() < 0.0061


def test_normals_of_a_triangle():
    assert vertex_normals(np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0.0]]), np.array([[0, 1, 2]])) == pytest.approx(np.array([[0, 0, 1.0]] * 3))


@pytest.mark.skipif(not SCENE.exists(), reason="scene not built")
def test_committed_scene_reads_back_to_the_solver():
    r = witness.main(SCENE, FIELDS)
    assert r["ok"], r


def test_receipt_rules():
    from receipts import force_parity, verdicts
    class W: force = np.stack([np.tile([1.0, 1.1], 50)] * 3, 1)
    assert force_parity(W) == pytest.approx(0.1 / 1.05)
    g = lambda *v: {k: {"cda_m2": x, "cda_se": 0.01} for k, x in zip(("road car", "open top", "no wing", "air brake", "long tail"), v)}
    v = verdicts(g(1, 1.1, 0.9, 1.1, 1.02), g(1, 1.2, 0.8, 0.9, 1.1))
    assert [v[k]["verdict"] for k in ("open top", "no wing", "air brake", "long tail")] == ["more drag", "less drag", "cannot tell", "cannot tell"]
