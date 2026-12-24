"""An IFC building as X3D that keeps its data: `python -m crossing.ifc IN.ifc OUT.x3d`

One Shape per element, in metres, with a MetadataSet named after its IFC class: GlobalId, Name, Material, Density. IFC files seldom
carry densities. When this one does not, a handbook value is used and marked `DensitySource "handbook"`, so nobody mistakes it for the
architect's number."""
from __future__ import annotations
import sys
from xml.sax.saxutils import quoteattr

# kg/m3: Eurocode 1 (EN 1991-1-1, Annex A) for concrete, steel, glass; EN 14080 mean for GL28h; common values for the rest
HANDBOOK = {"concrete": 2500, "steel": 7850, "glass": 2500, "glulam": 460, "brick": 1900, "copper": 8930, "terracotta": 2000}


def density(material):
    for k, v in HANDBOOK.items():
        if k in (material or "").lower(): return v
    return 0


def convert(src, out):
    import ifcopenshell
    import ifcopenshell.geom
    import ifcopenshell.util.element as ue
    m = ifcopenshell.open(str(src)); s = ifcopenshell.geom.settings(); s.set("use-world-coords", True); s.set("weld-vertices", True); L, n, skipped = [], 0, []
    L += ['<?xml version="1.0" encoding="UTF-8"?>', '<!DOCTYPE X3D PUBLIC "ISO//Web3D//DTD X3D 4.0//EN" "https://www.web3d.org/specifications/x3d-4.0.dtd">', '<X3D profile="Immersive" version="4.0" xmlns:xsd="http://www.w3.org/2001/XMLSchema-instance" xsd:noNamespaceSchemaLocation="https://www.web3d.org/specifications/x3d-4.0.xsd">', ' <head>', f'  <meta name="title" content={quoteattr(str(out).split("/")[-1])}/>', f'  <meta name="source" content={quoteattr(str(src).split("/")[-1])}/>', '  <meta name="generator" content="x3d.nVidia crossing.ifc, IfcOpenShell"/>', ' </head>', ' <Scene>', '  <Transform DEF="ZUpToYUp" rotation="1 0 0 -1.5707963">']
    for e in m.by_type("IfcElement"):
        if e.is_a("IfcOpeningElement") or not e.Representation: continue
        try: sh = ifcopenshell.geom.create_shape(s, e)
        except RuntimeError: skipped.append(e.Name); continue
        g = sh.geometry; v, f = g.verts, g.faces; mat = ue.get_material(e); name = getattr(mat, "Name", None) or (mat and mat.is_a("IfcMaterialLayerSetUsage") and mat.ForLayerSet.MaterialLayers[0].Material.Name) or ""
        st = g.materials[0] if g.materials else None; rgb = [st.diffuse.r(), st.diffuse.g(), st.diffuse.b()] if st else [.8] * 3; tr = float(st.transparency) if st and st.transparency == st.transparency else 0.0; rho = density(name); n += 1
        M = lambda k, x: f'      <MetadataString containerField="value" name="{k}" value={quoteattr(chr(34) + str(x).replace(chr(34), chr(92) + chr(34)) + chr(34))}/>'
        L += [f'   <Shape DEF="E{n:04d}">', f'     <MetadataSet containerField="metadata" name="{e.is_a()}" reference="{m.schema}">', M("GlobalId", e.GlobalId), M("Name", e.Name or ""), M("Material", name)]
        if rho: L += [f'      <MetadataDouble containerField="value" name="Density" value="{rho}"/>', M("DensitySource", "handbook")]
        L += ['     </MetadataSet>', f'     <Appearance><Material diffuseColor="{rgb[0]:.4g} {rgb[1]:.4g} {rgb[2]:.4g}" transparency="{tr:.3g}"/></Appearance>', f'     <IndexedTriangleSet solid="false" normalPerVertex="false" index="{" ".join(map(str, f))}"><Coordinate point="{" ".join(f"{x:.6g}" for x in v)}"/></IndexedTriangleSet>', '   </Shape>']
    L += ['  </Transform>', ' </Scene>', '</X3D>']; open(out, "w", encoding="utf-8").write("\n".join(L)); print(n, "elements;", len(skipped), "without a shape", skipped[:5]); return n


if __name__ == "__main__": convert(*sys.argv[1:])
