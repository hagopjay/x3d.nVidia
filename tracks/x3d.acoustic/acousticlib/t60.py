"""Reverberation time from an impulse response (Schroeder backward integration) plus the
two textbook predictions used as exact references.  numpy only.

Declared limits: broadband estimate; T20 fit from -5 dB to -25 dB extrapolated to -60 dB;
the estimate is REFUSED if the decay curve does not span `min_range_db` above the noise floor.
"""
from __future__ import annotations
import numpy as np

class InsufficientDynamicRange(ValueError):
    pass

LN1000 = float(np.log(1000.0))   # amplitude falls by 1e-3 (-60 dB energy) over T60

def edc_db(ir: np.ndarray) -> np.ndarray:
    e = np.asarray(ir, dtype=float) ** 2
    c = np.cumsum(e[::-1])[::-1]
    return 10.0 * np.log10(np.maximum(c / c[0], 1e-300))

def noise_floor_db(ir: np.ndarray, tail_fraction: float = 0.1) -> float:
    e = np.asarray(ir, dtype=float) ** 2
    n = max(1, int(len(e) * tail_fraction))
    return 10.0 * np.log10(max(float(np.mean(e[-n:])) / float(np.max(e)), 1e-300))

def t60_from_ir(ir, fs: float, lo_db: float = -5.0, hi_db: float = -25.0,
                min_range_db: float = 35.0) -> dict:
    ir = np.asarray(ir, dtype=float)
    floor = noise_floor_db(ir)
    if -floor < min_range_db:
        raise InsufficientDynamicRange(
            f"peak-to-noise {-floor:.1f} dB < {min_range_db} dB: the decay is not measurable")
    d = edc_db(ir)
    i0 = int(np.argmax(d <= lo_db)); i1 = int(np.argmax(d <= hi_db))
    if i1 <= i0 + 2:
        raise InsufficientDynamicRange("fit window empty")
    t = np.arange(i0, i1) / fs
    slope, intercept = np.polyfit(t, d[i0:i1], 1)          # dB per second (negative)
    return {"t60_s": float(-60.0 / slope), "slope_db_per_s": float(slope),
            "dynamic_range_db": float(-floor), "fit_db": [lo_db, hi_db]}

def synth_ir(t60: float, fs: int = 16000, duration: float | None = None, seed: int = 0,
             noise_floor_db_: float | None = None) -> np.ndarray:
    """Gaussian noise with an exponential envelope: energy falls 60 dB in exactly t60 seconds."""
    duration = duration or 2.0 * t60 + 0.2
    n = int(duration * fs); t = np.arange(n) / fs
    rng = np.random.default_rng(seed)
    ir = rng.standard_normal(n) * np.exp(-LN1000 * t / t60)
    if noise_floor_db_ is not None:
        ir = ir + rng.standard_normal(n) * 10 ** (noise_floor_db_ / 20.0)
    return ir

def sabine(volume_m3: float, surfaces_m2_alpha: list[tuple[float, float]]) -> float:
    a = sum(s * al for s, al in surfaces_m2_alpha)
    return 0.161 * volume_m3 / a

def eyring(volume_m3: float, surfaces_m2_alpha: list[tuple[float, float]]) -> float:
    s = sum(s for s, _ in surfaces_m2_alpha)
    abar = sum(s_ * al for s_, al in surfaces_m2_alpha) / s
    return 0.161 * volume_m3 / (-s * np.log(1.0 - abar))

def box_surfaces(lx: float, ly: float, lz: float, alpha: float):
    s = [(2 * lx * ly, alpha), (2 * lx * lz, alpha), (2 * ly * lz, alpha)]
    return lx * ly * lz, s

def axial_t60(span_m: float, alpha: float, c: float = 343.0) -> float:
    """T60 of one family of specular paths in an EMPTY shoebox: a ray bouncing
    only between two parallel walls `span_m` apart loses -10log10(1-alpha) dB per bounce and
    bounces c/(2*span) times per second.  Sabine/Eyring assume a diffuse field and do not
    apply to a specular empty box. For the floor-ceiling family this matches the MID-decay slope of image-source output (-5 to -25 dB window, -5.6%); later windows approach the slower families, so name the window."""
    return 60.0 / ((c / (2.0 * span_m)) * (-10.0 * np.log10(1.0 - alpha)))
