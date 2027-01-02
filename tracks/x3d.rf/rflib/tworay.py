"""Closed-form references for witness W1 (SPEC section 6): Friis free space and the two-ray ground model.

Conventions (stated, then tested by limiting cases in tests/test_tworay.py):
  * isotropic antennas, vertical (TM, parallel) polarisation, time dependence exp(+j w t), so a spherical wave is exp(-j k r)/r
  * psi is the GRAZING angle at the reflection point; complex permittivity eps_c = eps_r - j sigma/(2 pi f eps0)
  * Gamma_TM = (eps_c sin psi - sqrt(eps_c - cos^2 psi)) / (eps_c sin psi + sqrt(eps_c - cos^2 psi))
Returns POWER GAIN (linear), the quantity Sionna calls path_gain for isotropic antennas.
"""
import numpy as np
C0 = 299792458.0
EPS0 = 8.8541878128e-12

def eps_complex(eps_r: float, sigma: float, f: float) -> complex:
    return eps_r - 1j * sigma / (2.0 * np.pi * f * EPS0)

def gamma_tm(eps_c, psi):
    s, root = np.sin(psi), np.sqrt(eps_c - np.cos(psi) ** 2)
    return (eps_c * s - root) / (eps_c * s + root)

def friis_gain(d, f):
    lam = C0 / f
    return (lam / (4.0 * np.pi * np.asarray(d, dtype=float))) ** 2

def two_ray_gain(d, ht, hr, f, eps_c, gamma=None):
    """`gamma` overrides the Fresnel coefficient (for idealised limits such as gamma = -1)."""
    d = np.asarray(d, dtype=float); lam = C0 / f; k = 2.0 * np.pi / lam
    d1 = np.hypot(d, ht - hr); d2 = np.hypot(d, ht + hr); psi = np.arctan2(ht + hr, d)
    g = gamma_tm(eps_c, psi) if gamma is None else gamma
    field = np.exp(-1j * k * d1) / d1 + g * np.exp(-1j * k * d2) / d2
    return (lam / (4.0 * np.pi)) ** 2 * np.abs(field) ** 2
