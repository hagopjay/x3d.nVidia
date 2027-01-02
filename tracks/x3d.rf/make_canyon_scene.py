"""The street canyon with its six radio maps as one X3D file (RF-10, scene half). Click a numbered pin: the street shows the coverage from there.

Reads only the field folders solve_canyon.py wrote, so it needs numpy and no solver. Interaction is TouchSensor, IntegerTrigger and Switch: no script.
Run: python make_canyon_scene.py --fields fields/canyon --out ../../scenes/nvidia/radio-street-canyon.x3d
"""
import argparse, json, pathlib, sys
import numpy as np
from xml.sax.saxutils import quoteattr

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from fieldlayer import field, x3d_field as xf

PAINT = {"glass": "0.55 0.68 0.78", "wood": "0.62 0.5 0.38", "marble": "0.78 0.77 0.74", "brick": "0.62 0.4 0.34", "concrete": "0.28 0.29 0.31"}
PIN = 60.0    # the clickable head stands above the tallest roof (50.9 m); the antenna itself is the ball at 10 m


def text(s, size, at, colour="1 1 1", justify="MIDDLE"):
    return (f'<Transform translation="{at}"><Billboard axisOfRotation="0 0 0"><Shape><Appearance><UnlitMaterial emissiveColor="{colour}"/></Appearance><Text string={quoteattr(" ".join(chr(34) + x + chr(34) for x in s))} solid="false">'
            f'<FontStyle size="{size}" justify=\'"{justify}"\'/></Text></Shape></Billboard></Transform>')


def building(m):
    v = np.array(m["vertices"]).reshape(-1, 3)[:, [0, 2, 1]] * (1, 1, -1)
    faces = np.array(m["faces"]).reshape(-1, 3)
    return (f'<Shape><MetadataString containerField="metadata" name="radioMaterial" value=\'"{m["material"]}"\'/><Appearance><Material diffuseColor="{PAINT[m["material"]]}" ambientIntensity="0.4" transparency="0.3"/></Appearance>'
            f'<IndexedFaceSet solid="false" coordIndex="{" ".join(f"{a} {b} {c} -1" for a, b, c in faces)}"><Coordinate point="{" ".join(xf.num(x) for x in v.reshape(-1))}"/></IndexedFaceSet></Shape>')


def build(fields: pathlib.Path) -> str:
    geo, summary = json.loads((fields / "canyon.json").read_text()), json.loads((fields / "summary.json").read_text())
    rows, best = summary["rows"], summary["best_mast_by_objective"]
    maps, masts, routes = [], [], []
    for k, r in enumerate(rows):
        d, v = field.read(fields / f"mast-{k + 1}")
        x, y, z = r["position_m"]
        note = "   best for covered area" if best["covered"] == k + 1 else "   best for the worst spots" if best["p5_db"] == k + 1 else ""
        label = text([f"Mast {k + 1}: {100 * r['covered']['mean']:.0f}% of the ground at -85 dB or better{note}", f"weakest 5% of spots: " + ("no signal" if r['p5_db']['mean'] <= d["colormap"]["vmin"] else f"{r['p5_db']['mean']:.0f} dB or less")], 5, "0 78 -20")
        maps.append(f'<Group>{xf.grid_shape(d, v, f"Map{k + 1}", "receipts/rf-20270102-canyon.json")}{label}'
                    f'<Transform translation="{x:g} {z:g} {-y:g}"><Shape><Appearance><UnlitMaterial emissiveColor="1 1 1"/></Appearance><Sphere radius="2.4"/></Shape></Transform>'
                    f'<Transform translation="{x:g} {PIN} {-y:g}"><Shape><Appearance><UnlitMaterial emissiveColor="1 1 1"/></Appearance><Sphere radius="4.9"/></Shape></Transform></Group>')
        masts.append(f'<Group><TouchSensor DEF="Touch{k + 1}" description="Mast {k + 1}"/><Transform translation="{x:g} {PIN / 2:g} {-y:g}"><Shape><Appearance><Material diffuseColor="0.95 0.95 0.95"/></Appearance>'
                     f'<Cylinder radius="0.25" height="{PIN:g}"/></Shape></Transform><Transform translation="{x:g} {z:g} {-y:g}"><Shape><Appearance><Material diffuseColor="0.9 0.25 0.2" emissiveColor="0.35 0.05 0.04"/></Appearance><Sphere radius="2"/></Shape></Transform>'
                     f'<Transform translation="{x:g} {PIN:g} {-y:g}"><Shape><Appearance><Material diffuseColor="0.9 0.25 0.2" emissiveColor="0.35 0.05 0.04"/></Appearance><Sphere radius="4.6"/></Shape>{text([str(k + 1)], 5, "0 6.5 0")}</Transform></Group>'
                     f'<IntegerTrigger DEF="Pick{k + 1}" integerKey="{k}"/>')
        routes.append(f'<ROUTE fromNode="Touch{k + 1}" fromField="isActive" toNode="Pick{k + 1}" toField="set_boolean"/><ROUTE fromNode="Pick{k + 1}" fromField="triggerValue" toNode="Maps" toField="whichChoice"/>')
    c = d["colormap"]
    first = best["covered"] - 1
    meta = {"title": "Radio coverage of a street canyon, six mast positions", "generator": "tracks/x3d.rf/make_canyon_scene.py",
            "description": "Path gain at 1.5 m above ground, 3.5 GHz, isotropic antennas, solved by NVIDIA Sionna RT. Click a red pin to see its coverage. A simulation, not a site survey.",
            "source": "sionna.rt.scene.simple_street_canyon, sionna-rt " + d["producer"]["version"] + " (Apache-2.0)"}
    nl = "\n"
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<X3D profile="Immersive" version="4.0" xmlns:xsd="http://www.w3.org/2001/XMLSchema-instance" xsd:noNamespaceSchemaLocation="http://www.web3d.org/specifications/x3d-4.0.xsd">
<head>
{nl.join(f'<meta name="{k}" content={quoteattr(v)}/>' for k, v in meta.items())}
</head>
<Scene>
<Background skyColor="0.09 0.1 0.12"/>
<NavigationInfo type='"EXAMINE" "ANY"' headlight="false"/>
<DirectionalLight direction="-0.4 -0.8 -0.5" intensity="0.8" ambientIntensity="0.35"/>
<DirectionalLight direction="0.7 -0.3 0.5" intensity="0.35"/>
<Viewpoint description="Above the street" position="0 158 158" orientation="1 0 0 -0.76" centerOfRotation="0 0 0" fieldOfView="0.8"/>
<Viewpoint description="Standing in the street" position="-70 5 3" orientation="0 1 0 -1.5708" centerOfRotation="0 2 0"/>
<Group DEF="Buildings">
{nl.join(building(m) for m in geo["meshes"] if m["name"] != "floor")}
</Group>
<Switch DEF="Maps" whichChoice="{first}">
{nl.join(maps)}
</Switch>
{nl.join(masts)}
<Transform DEF="Legend" translation="-60 1.5 66" scale="12 12 12">{xf.legend(c["vmin"], c["vmax"], d["quantity"]["unit"], [-130, -110, -85, -60])}{text(["grey: no signal"], 0.4, "12.1 0 0.9")}</Transform>
{nl.join(routes)}
</Scene>
</X3D>
'''


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fields", type=pathlib.Path, required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    a = ap.parse_args()
    a.out.write_text(build(a.fields))
    print(a.out, a.out.stat().st_size, "bytes")
