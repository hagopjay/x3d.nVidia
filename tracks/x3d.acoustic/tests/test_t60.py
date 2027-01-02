import numpy as np, pytest
from acousticlib import t60 as T

@pytest.mark.parametrize("t60", [0.3, 0.6, 1.2, 2.5])
def test_estimator_recovers_synthetic_t60(t60):
    errs = [abs(T.t60_from_ir(T.synth_ir(t60, 16000, seed=s), 16000)["t60_s"] - t60) / t60 for s in range(20)]
    print("T60 %.1f s: worst relative error over 20 seeds %.3f" % (t60, max(errs)))
    assert max(errs) < 0.10          # declared after the exploration in CARD.md section 5

def test_sabine_and_eyring_hand_values():
    v, s = T.box_surfaces(10, 8, 3, 0.2)
    assert abs(v - 240) < 1e-9
    assert abs(T.sabine(v, s) - 0.161 * 240 / 53.6) < 1e-12      # 0.7209 s
    assert abs(T.eyring(v, s) - 0.161 * 240 / (-268 * np.log(0.8))) < 1e-12   # 0.6462 s

def test_control_noisy_decay_is_refused():
    ir = T.synth_ir(0.6, 16000, noise_floor_db_=-15.0)
    with pytest.raises(T.InsufficientDynamicRange):
        T.t60_from_ir(ir, 16000)

def test_control_more_absorption_shortens_t60():
    v, lo = T.box_surfaces(10, 8, 3, 0.1); _, hi = T.box_surfaces(10, 8, 3, 0.4)
    assert T.sabine(v, hi) < T.sabine(v, lo)

def test_axial_reference_hand_value():
    # 3 m span, alpha 0.2: 343/6 = 57.17 bounces/s * 0.9691 dB = 55.40 dB/s -> 1.083 s
    assert abs(T.axial_t60(3.0, 0.2) - 60 / (343 / 6 * -10 * np.log10(0.8))) < 1e-12
    assert 1.07 < T.axial_t60(3.0, 0.2) < 1.09
