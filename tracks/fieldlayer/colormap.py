"""Colour map for the Field Layer: value -> colour -> value, with a DERIVED error bound.

Design rules (FIELD-LAYER.md section 4):
  * The map is piecewise linear in t = (v - vmin) / (vmax - vmin) clipped to [0, 1].
  * Colours leave this module either as 8-bit integers or as decimal text with `decimals`
    digits (the Loom export rule is 3 decimals).  Both are quantisations; the bound below
    is derived from the quantisation step, not guessed.
  * A map is usable only if (a) every segment has non-zero speed and (b) the curve does not
    come close to itself (injectivity).  Both are checked and both have negative controls.
  * Values outside [vmin, vmax] are FLAGGED (clipped mask), never silently decoded.
Only numpy and scipy are needed.
"""
from __future__ import annotations
import numpy as np
from scipy.spatial import cKDTree

# Own control points (t, r, g, b), channels in [0, 1].  Not a named colour map.
STOPS = np.array([
    [0.000, 0.05, 0.03, 0.30],
    [0.125, 0.10, 0.15, 0.60],
    [0.250, 0.05, 0.45, 0.80],
    [0.375, 0.05, 0.70, 0.65],
    [0.500, 0.35, 0.80, 0.30],
    [0.625, 0.75, 0.85, 0.15],
    [0.750, 0.95, 0.70, 0.10],
    [0.875, 0.95, 0.40, 0.10],
    [1.000, 0.70, 0.05, 0.10],
])
LUT_SIZE = 8192


class ColormapRefused(ValueError):
    """The map cannot carry values faithfully (flat segment or self-proximity)."""


def _check_stops(stops: np.ndarray) -> None:
    if stops.ndim != 2 or stops.shape[1] != 4 or len(stops) < 2:
        raise ColormapRefused("stops must be an (n>=2, 4) array of t,r,g,b")
    if stops[0, 0] != 0.0 or stops[-1, 0] != 1.0 or np.any(np.diff(stops[:, 0]) <= 0):
        raise ColormapRefused("t must start at 0, end at 1 and strictly increase")
    if np.any(stops[:, 1:] < 0.0) or np.any(stops[:, 1:] > 1.0):
        raise ColormapRefused("channels must lie in [0, 1] (values above 1 fail the X3D XSD)")


def colour_at(t: np.ndarray, stops: np.ndarray = STOPS) -> np.ndarray:
    t = np.clip(np.asarray(t, dtype=float), 0.0, 1.0)
    return np.stack([np.interp(t, stops[:, 0], stops[:, 1 + c]) for c in range(3)], axis=-1)


def segment_speeds(stops: np.ndarray = STOPS) -> np.ndarray:
    """Colour distance per unit t on each segment (constant: the map is piecewise linear)."""
    d = np.linalg.norm(np.diff(stops[:, 1:], axis=0), axis=1)
    return d / np.diff(stops[:, 0])


def quant_radius(bits: int | None = 8, decimals: int | None = None) -> float:
    """Worst-case colour-space error of rounding all three channels (Euclidean)."""
    if (bits is None) == (decimals is None):
        raise ValueError("give exactly one of bits or decimals")
    step = 1.0 / (2 ** bits - 1) if bits is not None else 10.0 ** (-decimals)
    return float(np.sqrt(3.0) * 0.5 * step)


def derive_bound(stops: np.ndarray = STOPS, bits: int | None = 8, decimals: int | None = None,
                 lut: int = LUT_SIZE) -> dict:
    """Derived worst-case |t_decoded - t_true|, valid only if the map passes the checks.

    A colour within q of C(t) lies within 2q + s_max/(2(lut-1)) of C(t'), t' the nearest LUT
    point, so |dt| <= (2q + s_max/(2(lut-1))) / s_min  (local-injectivity argument).
    """
    _check_stops(stops)
    s = segment_speeds(stops)
    s_min, s_max = float(s.min()), float(s.max())
    if s_min <= 1e-9:
        raise ColormapRefused(f"flat segment (min speed {s_min:.3g}): values are not recoverable")
    q = quant_radius(bits, decimals)
    dt = (2.0 * q + s_max / (2.0 * (lut - 1))) / s_min
    return {"s_min": s_min, "s_max": s_max, "q": q, "dt_bound": dt, "lut": lut}


def check_injective(stops: np.ndarray = STOPS, bits: int | None = 8, decimals: int | None = None,
                    lut: int = LUT_SIZE) -> dict:
    """Refuse a map whose curve passes within the error radius of a far-away part of itself."""
    b = derive_bound(stops, bits, decimals, lut)
    t = np.linspace(0.0, 1.0, lut)
    c = colour_at(t, stops)
    tree = cKDTree(c)
    radius = 2.0 * b["q"] + b["s_max"] / (lut - 1)
    worst = 0.0
    for j, nb in enumerate(tree.query_ball_point(c, radius)):
        far = np.abs(t[nb] - t[j]).max()
        worst = max(worst, far)
    # Along one straight segment, colours <= radius apart are <= radius/s_min apart in t.  Corners
    # between segments shorten the chord, so a declared factor K = 2 covers turning angles up to
    # 120 degrees; a part of the curve far away in t (a loop) exceeds this by orders of magnitude.
    K = 2.0
    local = K * radius / b["s_min"] + 2.0 / (lut - 1)
    if worst > local:
        raise ColormapRefused(
            f"self-proximity: colours {radius:.4g} apart map to t values {worst:.3g} apart "
            f"(local limit {local:.3g}); the map is ambiguous")
    return {**b, "radius": radius, "worst_neighbour_dt": float(worst), "local_limit": local}


def encode(values, vmin: float, vmax: float, stops: np.ndarray = STOPS,
           bits: int | None = 8, decimals: int | None = None):
    """Return (colours, clipped_mask).  colours: uint8 (bits=8) or float rounded to `decimals`."""
    v = np.asarray(values, dtype=float)
    if not vmax > vmin:
        raise ValueError("vmax must exceed vmin")
    clipped = (v < vmin) | (v > vmax) | ~np.isfinite(v)
    t = (np.where(np.isfinite(v), v, vmin) - vmin) / (vmax - vmin)
    c = colour_at(t, stops)
    if bits is not None and decimals is None:
        return np.rint(c * (2 ** bits - 1)).astype(np.uint8 if bits == 8 else np.uint16), clipped
    return np.round(c, decimals), clipped


def decode(colours, vmin: float, vmax: float, stops: np.ndarray = STOPS,
           bits: int | None = 8, decimals: int | None = None, lut: int = LUT_SIZE) -> np.ndarray:
    c = np.asarray(colours, dtype=float)
    if bits is not None and decimals is None:
        c = c / (2 ** bits - 1)
    t = np.linspace(0.0, 1.0, lut)
    _, idx = cKDTree(colour_at(t, stops)).query(c.reshape(-1, 3))
    return (vmin + t[idx] * (vmax - vmin)).reshape(c.shape[:-1])


def roundtrip_witness(vmin: float, vmax: float, n: int = 200001, stops: np.ndarray = STOPS,
                      bits: int | None = 8, decimals: int | None = None) -> dict:
    """Sweep the whole range, encode, decode, compare with the derived bound (in value units)."""
    info = check_injective(stops, bits, decimals)
    v = np.linspace(vmin, vmax, n)
    col, clipped = encode(v, vmin, vmax, stops, bits, decimals)
    back = decode(col, vmin, vmax, stops, bits, decimals)
    err = float(np.max(np.abs(back - v)))
    bound = info["dt_bound"] * (vmax - vmin)
    return {"max_error": err, "bound": bound, "ok": err <= bound and not clipped.any(),
            "n": n, "bits": bits, "decimals": decimals, **info}
