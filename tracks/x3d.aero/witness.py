"""Read the wind scenes back and compare with the solver's numbers (FL-06: fields on a mesh, and pictures of a slice).

It opens only the X3D file and the .npz the generator left; it does not import the generator. Three checks, each with a control that must fail:
  skin    the pressure at every vertex of every shape, from the texture coordinate, and again through the colour of the picture
  slices  the speed in every pixel of all 190 slice pictures, and which pixels are car
Run: python witness.py SCENE FIELDS_DIR
"""
import base64, io, json, pathlib, re, sys
import numpy as np
from lxml import etree
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from fieldlayer import colormap as cm

CP_STOPS = np.array([[0, .30, .10, .62], [.2, .13, .26, .82], [.4, .12, .62, .88], [.6, .90, .93, .92], [.75, .98, .76, .30], [.88, .95, .38, .14], [1, .70, .04, .12]])
SPEED_STOPS = np.array([[0, .36, .08, .55], [.2, .18, .18, .78], [.42, .10, .55, .85], [.667, .84, .95, .92], [.78, .99, .80, .32], [.9, .98, .46, .14], [1, .84, .08, .12]])
CP, SPEED = (-1.5, 1.0), (0.0, 1.5)


def load(path):
    return etree.parse(str(path), etree.XMLParser(huge_tree=True)).getroot()


def picture(node):
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(re.search(r"base64,([A-Za-z0-9+/=]+)", node.get("url")).group(1)))))


def skin(root, want):
    """Worst pressure error over the three skinned parts, by number and by colour, and the bounds both must keep."""
    get = lambda d: root.find(f".//*[@DEF='{d}']")
    row = picture(get("PressureMap"))[0].astype(float)
    worst = by_colour = 0.0; count = 0
    bound = (0.5e-4 * 256 / 255) * (CP[1] - CP[0]) + 2e-7         # four decimals in the file, single precision in the store
    cb = cm.derive_bound(CP_STOPS, 8)["dt_bound"] * (CP[1] - CP[0]) * 1.5 + bound
    for g, name in enumerate(("Body", "Canopy", "Wing")):
        ids = want["part"] == g
        v = np.array(get(name + "Pressure").get("keyValue").split(), float).reshape(5, -1, 2)
        for k, s in enumerate(want["shapes"]):
            true = want["cp_" + str(s).replace(" ", "_")][ids]
            if v.shape[1] != len(true):
                return {"ok": False, "why": f"{name}: {v.shape[1]} vertices, not {len(true)}"}
            read = CP[0] + (v[k, :, 0] * 256 - .5) / 255 * (CP[1] - CP[0])
            worst = max(worst, float(np.abs(read - true).max()))
            at = np.clip(v[k, :, 0] * 256 - .5, 0, 255); lo = np.minimum(at.astype(int), 254); f = (at - lo)[:, None]
            by_colour = max(by_colour, float(np.abs(cm.decode(row[lo] * (1 - f) + row[lo + 1] * f, *CP, stops=CP_STOPS, bits=8) - true).max()))
            count += len(true)
    return {"ok": worst <= bound and by_colour <= cb, "worst": worst, "bound": bound, "worst_by_colour": by_colour, "bound_by_colour": cb, "values": count}


def slices(root, want):
    pics = root.find(".//*[@DEF='Slices']").findall(".//ImageTexture")
    true = want["speed"].astype(float) / 1000
    if len(pics) != len(true):
        return {"ok": False, "why": f"{len(pics)} pictures, not {len(true)}"}
    bound = cm.derive_bound(SPEED_STOPS, 8)["dt_bound"] * SPEED[1] + 5.1e-4
    worst, wrong = 0.0, 0
    for p, t in zip(pics, true):
        a = picture(p)[::-1, ::-1]; car = a[..., 3] == 0
        wrong += int((car != (t < 0)).sum())
        if (~car & (t >= 0)).any():
            on = ~car & (t >= 0)
            worst = max(worst, float(np.abs(cm.decode(a[on][:, :3], *SPEED, stops=SPEED_STOPS, bits=8) - t[on]).max()))
    return {"ok": worst <= bound and wrong == 0, "worst": worst, "bound": bound, "pixels_car_or_air_wrong": wrong, "pictures": len(pics), "values": int((true >= 0).sum())}


def controls(path, a, b):
    """One pressure nudged by 0.01; two shapes swapped; one slice swapped with its neighbour; one pixel of car opened up. All must be refused."""
    out = {}
    r = load(path); n = r.find(".//*[@DEF='BodyPressure']"); v = n.get("keyValue").split(); v[1000 * 2] = f"{float(v[2000]) + 0.01 / 2.5:.4f}"; n.set("keyValue", " ".join(v)); out["one pressure moved by 0.01"] = not skin(r, a)["ok"]
    r = load(path); n = r.find(".//*[@DEF='BodyPressure']"); v = np.array(n.get("keyValue").split()).reshape(5, -1); v[[0, 1]] = v[[1, 0]]; n.set("keyValue", " ".join(v.ravel())); out["two shapes swapped"] = not skin(r, a)["ok"]
    r = load(path); p = r.find(".//*[@DEF='Slices']").findall(".//ImageTexture"); u = p[14].get("url"); p[14].set("url", p[15].get("url")); p[15].set("url", u); out["two slices swapped"] = not slices(r, b)["ok"]
    r = load(path); p = r.find(".//*[@DEF='Slices']").findall(".//ImageTexture")[15]; q = picture(p).copy(); y, x = np.argwhere(q[..., 3] == 0)[0]; q[y, x] = q[0, 0]; f = io.BytesIO(); Image.fromarray(q).save(f, "PNG")
    p.set("url", '"data:image/png;base64,' + base64.b64encode(f.getvalue()).decode() + '"'); out["one pixel of car painted as air"] = not slices(r, b)["ok"]
    return out


def main(scene, fields):
    a, b = (dict(np.load(pathlib.Path(fields) / f)) for f in ("skin-cp.npz", "slices-speed.npz"))
    root = load(scene)
    res = {"skin": skin(root, a), "slices": slices(root, b), "controls_refused": controls(scene, a, b)}
    res["ok"] = res["skin"]["ok"] and res["slices"]["ok"] and all(res["controls_refused"].values())
    return res


if __name__ == "__main__":
    r = main(*sys.argv[1:3]); print(json.dumps(r, indent=1)); sys.exit(not r["ok"])
