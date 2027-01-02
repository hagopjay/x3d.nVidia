import importlib.util, pathlib
import numpy as np
from scipy.signal import fftconvolve
spec = importlib.util.spec_from_file_location("compare_witness", pathlib.Path(__file__).resolve().parents[1] / "gates/compare_witness.py")
cw = importlib.util.module_from_spec(spec); spec.loader.exec_module(cw)

def test_recovers_a_known_gain_and_lag_and_refuses_another_response():
    rng = np.random.default_rng(1); P = 1440
    one, ir = rng.standard_normal(P), rng.standard_normal(4800) * np.exp(-np.arange(4800) / 900)
    dry = np.tile(one, 20); wet = 0.25 * fftconvolve(dry, ir)[: len(dry)]
    two = lambda x: np.stack([x, x], 1)
    r = cw.compare(two(wet[14400 + 77:]), two(dry[14400:]), ir, P)
    assert r["nrmse"] < 1e-10 and abs(r["gain"] - 0.25) < 1e-10
    assert cw.compare(two(wet[14400:]), two(dry[14400:]), ir[::-1], P)["nrmse"] > 0.1
