"""Pieces every wind scene uses: the painted car in its five shapes, floor, lights, views, buttons."""
import numpy as np
from make_tunnel_scene import SHAPES, label, nums, to_x3d, viewpoint

PAINT = {0: '<PhysicalMaterial baseColor="0.05 0.16 0.15" metallic="0.5" roughness="0.35"/>', 1: '<PhysicalMaterial baseColor="0.16 0.2 0.22" metallic="0.1" roughness="0.1" transparency="0.5"/>', 2: '<PhysicalMaterial baseColor="0.03 0.03 0.035" metallic="0.2" roughness="0.4"/>',
         3: '<Material diffuseColor="0.07 0.07 0.075" ambientIntensity="0.4" specularColor="0.25 0.25 0.25"/>', 4: '<Material diffuseColor="0.2 0.13 0.1" ambientIntensity="0.4"/>'}


def clean_faces(m):
    F = m["f"]
    for q in (np.round(m["v"], 3), np.round(m["v_tail"], 3)):
        F = F[np.linalg.norm(np.cross(q[F[:, 1]] - q[F[:, 0]], q[F[:, 2]] - q[F[:, 0]]), axis=1) > 1e-7]
    return F


def car_switch(m, name="CarShape"):
    """A Switch with the car in each of the five shapes; the parts they share are stored once."""
    part, F = m["part"], clean_faces(m)

    def shape(g, v, d):
        ids = np.where(part == g)[0]; back = np.full(len(part), -1); back[ids] = np.arange(len(ids))
        tri = back[F[(part[F] == g).all(1)]]
        return f'<Shape DEF="{d}"><Appearance>{PAINT[g]}</Appearance><IndexedTriangleSet solid="false" index="{" ".join(map(str, tri.ravel()))}"><Coordinate point="{nums(to_x3d(v[ids]))}"/></IndexedTriangleSet></Shape>'
    u = lambda d: f'<Shape USE="{d}"/>'
    rest = u("Wheels") + u("Cabin")
    return (f'<Switch DEF="{name}" whichChoice="0"><Group>{shape(0, m["v"], "Body")}{shape(1, m["v"], "Glass")}{shape(2, m["v"], "Wing")}{shape(3, m["v"], "Wheels")}{shape(4, m["v"], "Cabin")}</Group>'
            f'<Group>{u("Body")}{u("Wing")}{rest}</Group><Group>{u("Body")}{u("Glass")}{rest}</Group><Group>{u("Body")}{u("Glass")}{shape(2, m["v_brake"], "WingUp")}{rest}</Group>'
            f'<Group>{shape(0, m["v_tail"], "BodyLong")}{shape(1, m["v_tail"], "GlassLong")}{u("Wing")}{rest}</Group></Switch>')


def button(name, text, x, z, wide=1.5, colour="0.16 0.18 0.2", d=""):
    return (f'<Transform translation="{x:.2f} 0.02 {z}"><Group><TouchSensor DEF="{name}" description="{d or text}"/><Shape><Appearance><Material diffuseColor="{colour}" ambientIntensity="0.5"/></Appearance><Box size="{wide} 0.04 0.42"/></Shape>'
            + label([text], 0.19, "0 0.035 0", face="1 0 0 -1.5708") + "</Group></Transform>")


def stage(title, about, generator, views, extra_components=""):
    grid = []
    for x in np.arange(-6, 6.1, 1): grid += [x, 0.002, -4, x, 0.002, 4]
    for z in np.arange(-4, 4.1, 1): grid += [-6, 0.002, z, 6, 0.002, z]
    from xml.sax.saxutils import quoteattr
    head = f'''<?xml version="1.0" encoding="UTF-8"?>
<X3D profile="Immersive" version="4.0" xmlns:xsd="http://www.w3.org/2001/XMLSchema-instance" xsd:noNamespaceSchemaLocation="http://www.web3d.org/specifications/x3d-4.0.xsd">
<head>{extra_components}<component name="Shape" level="2"/>
<meta name="title" content={quoteattr(title)}/>
<meta name="generator" content={quoteattr(generator)}/>
<meta name="description" content={quoteattr(about)}/>
</head>
<Scene>
<Background skyColor="0.055 0.065 0.08"/>
<NavigationInfo type='"EXAMINE" "ANY"' headlight="false"/>
<DirectionalLight direction="-0.35 -1 -0.35" intensity="0.9" ambientIntensity="0.5"/>
<DirectionalLight direction="0.6 -0.25 -0.8" intensity="0.5"/>
<DirectionalLight direction="0.2 -0.1 1" intensity="0.35"/>
'''
    floor = f'''
<Shape><Appearance><Material diffuseColor="0.1 0.115 0.135" ambientIntensity="0.5"/></Appearance><IndexedFaceSet solid="false" coordIndex="0 1 2 3 -1"><Coordinate point="-6 0 4 6 0 4 6 0 -4 -6 0 -4"/></IndexedFaceSet></Shape>
<Shape><Appearance><UnlitMaterial emissiveColor="0.17 0.2 0.23"/></Appearance><LineSet vertexCount="{" ".join(["2"] * (len(grid) // 6))}"><Coordinate point="{nums(grid)}"/></LineSet></Shape>
'''
    return head + "\n".join(viewpoint(*v) for v in views) + floor


field = lambda n, a, t, v="": f'<field name="{n}" accessType="{a}" type="{t}"' + (f' value="{v}"' if v else "") + "/>"
route = lambda a, b, c, d: f'<ROUTE fromNode="{a}" fromField="{b}" toNode="{c}" toField="{d}"/>'
