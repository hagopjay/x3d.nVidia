"""W1 and W5 for the radio track: Sionna against the closed-form two-ray model over a flat ground, and repeatability with one seed.

W1 uses PathSolver, which has no Monte Carlo noise for specular paths. Ground: 2 km square, ITU concrete at 3.5 GHz, permittivity and conductivity read back from Sionna.
Measure: the error in field amplitude as a share of the direct ray. Bound, derived: each ray's phase is 2 pi f tau with tau in single precision, so it is off by up to 2 pi f tau 2^-24, and two
rays add. A first bound of 0.01 dB on the total was wrong and failed at 0.085 dB: in the nulls the two rays nearly cancel, so a fixed phase error becomes a large decibel error.
Control: the model with no ground reflection must miss by 100 times the bound.
Run: python physics_witness.py --out receipt.json
"""
import argparse, json, pathlib, platform, sys, tempfile
from importlib.metadata import version
import numpy as np
import mitsuba as mi
mi.set_variant("llvm_ad_mono_polarized")
import sionna.rt as rt
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from rflib import tworay

F, HT, HR = 3.5e9, 10.0, 1.5
XML = '''<scene version="2.1.0"><bsdf type="itu-radio-material" id="ground"><string name="type" value="concrete"/><float name="thickness" value="0.5"/></bsdf>
<shape type="rectangle" id="floor"><transform name="to_world"><scale value="1000"/></transform><ref id="ground" name="bsdf"/></shape></scene>'''


def two_ray():
    with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False) as f:
        f.write(XML)
    s = rt.load_scene(f.name)
    s.frequency = F
    s.tx_array = s.rx_array = rt.PlanarArray(num_rows=1, num_cols=1, pattern="iso", polarization="V")
    s.add(rt.Transmitter("tx", position=mi.Point3f(0.0, 0.0, HT)))
    d = np.geomspace(12.0, 400.0, 60)
    for i, x in enumerate(d):
        s.add(rt.Receiver(f"rx{i:03d}", position=mi.Point3f(float(x), 0.0, HR)))
    p = rt.PathSolver()(s, max_depth=1, los=True, specular_reflection=True, diffuse_reflection=False, refraction=False, synthetic_array=True)
    re, im = p.a
    a = (re.numpy() + 1j * im.numpy()).reshape(len(d), -1)
    tau = np.maximum(p.tau.numpy().reshape(len(d), -1).astype(float), 0)
    got = np.abs((a * np.exp(-2j * np.pi * F * tau)).sum(1)) ** 2
    m = list(s.radio_materials.values())
    g = [x for x in m if x.name == "ground"][0]
    eps, sig = float(g.relative_permittivity[0]), float(g.conductivity[0])
    ref = tworay.two_ray_gain(d, HT, HR, F, tworay.eps_complex(eps, sig, F))
    free = tworay.friis_gain(np.hypot(d, HT - HR), F)
    miss = lambda model: float((np.abs(np.sqrt(got) - np.sqrt(model)) / np.sqrt(free)).max())
    bound = float(2 * 2 * np.pi * F * tau.max() * 2.0 ** -24)
    return {"eps_r": eps, "sigma": sig, "distances_m": [12, 400], "receivers": len(d), "error": miss(ref), "bound": bound, "control_no_ground": miss(free),
            "max_db": float(np.abs(10 * np.log10(got / ref)).max()), "pass": miss(ref) <= bound and miss(free) > 100 * bound}


def repeat():
    def once(seed):
        s = rt.load_scene(rt.scene.simple_street_canyon)
        s.frequency = F
        s.tx_array = s.rx_array = rt.PlanarArray(num_rows=1, num_cols=1, pattern="iso", polarization="V")
        s.add(rt.Transmitter("tx", position=mi.Point3f(0.0, 0.5, 10.0)))
        return rt.RadioMapSolver()(s, cell_size=(4.0, 4.0), samples_per_tx=4_000_000, max_depth=4, seed=seed).path_gain.numpy().astype(float)
    a, b, c = once(1), once(1), once(2)
    ok = (a > 0) & (b > 0) & (c > 0)
    db = lambda x, y: float(np.abs(10 * np.log10(x[ok] / y[ok])).max())
    return {"bit_identical": bool((a == b).all()), "same_seed_max_db": db(a, b), "other_seed_max_db": db(a, c)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out"); a = ap.parse_args()
    r = {"what": "Sionna RT physics witnesses", "two_ray": two_ray(), "repeat": repeat(), "tools": {k: version(k) for k in ("sionna-rt", "mitsuba", "drjit", "numpy")} | {"python": platform.python_version()}}
    print(json.dumps(r, indent=1))
    if a.out: pathlib.Path(a.out).write_text(json.dumps(r, indent=1))
