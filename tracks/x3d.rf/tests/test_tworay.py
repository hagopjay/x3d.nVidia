import numpy as np
from rflib import tworay as R
F = 3.5e9

def test_vacuum_ground_gives_no_reflection_and_equals_friis_on_direct_path():
    d = np.linspace(10, 200, 50); ht, hr = 10.0, 1.5
    assert np.allclose(R.gamma_tm(1.0 + 0j, np.linspace(0.01, 1.5, 9)), 0.0, atol=1e-12)
    d1 = np.hypot(d, ht - hr)
    assert np.allclose(R.two_ray_gain(d, ht, hr, F, 1.0 + 0j), R.friis_gain(d1, F), rtol=1e-12)

def test_grazing_incidence_gives_minus_one():
    g = R.gamma_tm(R.eps_complex(15.0, 0.03, F), 1e-6)
    assert abs(g + 1) < 1e-3

def test_good_conductor_reflects_almost_fully():
    assert abs(R.gamma_tm(R.eps_complex(1.0, 5.8e7, F), np.radians(30))) > 0.999

def test_far_field_inverse_fourth_power_law_is_exact_for_gamma_minus_one():
    d, ht, hr = 50000.0, 10.0, 1.5     # at 5 km the sin^2 term is still 1.6% off; at 50 km it is 0.02%
    g = float(R.two_ray_gain(d, ht, hr, F, 1.0 + 0j, gamma=-1.0))
    assert abs(g / (ht * hr / d ** 2) ** 2 - 1) < 1e-3           # (ht hr / d^2)^2, independent of frequency

def test_real_ground_departs_from_the_ideal_law_by_a_derived_amount():
    # 1 + Gamma ~ 2 psi eps/sqrt(eps-1) against k*Delta = 4 pi ht hr/(lambda d): the amplitude error is distance independent
    d, ht, hr = 5000.0, 10.0, 1.5; e = R.eps_complex(15.0, 0.03, F); lam = R.C0 / F
    predicted_amp = abs(2 * (ht + hr) * e / np.sqrt(e - 1)) / (4 * np.pi * ht * hr / lam)
    ideal = (ht * hr / d ** 2) ** 2; real = float(R.two_ray_gain(d, ht, hr, F, e))
    assert 0.03 < predicted_amp < 0.06 and abs(real / ideal - 1) < 3 * predicted_amp   # first-order estimate, factor-3 envelope

def test_control_ground_ripple_exists_and_vanishes_without_reflection():
    d = np.linspace(20, 60, 4001); ht, hr = 10.0, 1.5
    ripple = lambda e: np.ptp(10 * np.log10(R.two_ray_gain(d, ht, hr, F, e) / R.friis_gain(np.hypot(d, ht - hr), F)))
    # measured 5.4 dB, not 10: vertical polarisation passes near the pseudo-Brewster angle (about 14 degrees here), where the reflection is weak
    assert ripple(R.eps_complex(15.0, 0.03, F)) > 3.0
    assert ripple(1.0 + 0j) < 0.01
