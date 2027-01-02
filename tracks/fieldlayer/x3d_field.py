"""loom.field/1 grid to X3D (FL-03). One grid cell is one ElevationGrid quad with its own flat, unlit colour, so the file holds exactly the producer's cells: no averaging at corners.

The field's frame is Z up (rows run along +y); X3D is Y up. A point (x, y, z) becomes (x, z, -y), so row 0 of the ElevationGrid is the LAST row of the field.
A cell with no value is NO_DATA grey, which is off the colour curve; a value outside [vmin, vmax] is refused unless the caller clips it on purpose.
"""
from xml.sax.saxutils import quoteattr
import numpy as np
from . import colormap as cm

NO_DATA = (0.35, 0.35, 0.35)


class OutOfRange(ValueError):
    pass


def num(x) -> str:
    return f"{x:.6g}"


def cell_colours(values, vmin, vmax, decimals, clip=False):
    colours, outside = cm.encode(values, vmin, vmax, bits=None, decimals=decimals)
    empty = ~np.isfinite(values)
    if (outside & ~empty).any() and not clip:
        raise OutOfRange(f"{int((outside & ~empty).sum())} cells outside [{vmin}, {vmax}]")
    colours[empty] = NO_DATA
    return colours


def metadata(d: dict, receipt: str, clipped: int) -> str:
    c, q = d["colormap"], d["quantity"]
    pairs = [("quantity", q["name"]), ("unit", q["unit"]), ("transform", q.get("transform", "none")), ("producer", d["producer"]["name"] + " " + d["producer"]["version"]),
             ("valuesSha256", d["values"]["sha256"]), ("colormapStopsSha256", c["stops_sha256"]), ("receipt", receipt)]
    nums = [("vmin", c["vmin"]), ("vmax", c["vmax"]), ("decodeBound", c["dt_bound"] * (c["vmax"] - c["vmin"])), ("clippedCells", clipped)]
    return (f'<MetadataSet containerField="metadata" name="loomField1" reference={quoteattr(d["id"])}>'
            + "".join(f'<MetadataString containerField="value" name="{k}" value={quoteattr(chr(34) + v + chr(34))}/>' for k, v in pairs)
            + "".join(f'<MetadataDouble containerField="value" name="{k}" value="{num(v)}"/>' for k, v in nums) + "</MetadataSet>")


def grid_shape(d: dict, values: np.ndarray, name: str, receipt: str = "", clip: bool = False) -> str:
    """A Transform holding the field as one unlit ElevationGrid."""
    dom, c = d["domain"], d["colormap"]
    if dom["kind"] != "grid2d" or dom["up_axis"] != "Z":
        raise NotImplementedError("grid2d fields in a Z-up frame only (FL-06 adds the other kinds)")
    colours = cell_colours(values, c["vmin"], c["vmax"], c["decimals"], clip)[::-1]
    clipped = int((np.isfinite(values) & ((values < c["vmin"]) | (values > c["vmax"]))).sum())
    (nx, ny), (dx, dy), (x0, y0, z0) = dom["shape"], dom["cell_size_m"], dom["origin_m"]
    text = " ".join(num(v) for v in colours.reshape(-1))
    return (f'<Transform DEF="{name}" translation="{num(x0)} {num(z0)} {num(-(y0 + ny * dy))}"><Shape>{metadata(d, receipt, clipped)}<Appearance><UnlitMaterial/></Appearance>'
            f'<ElevationGrid DEF="{name}_Grid" xDimension="{nx + 1}" zDimension="{ny + 1}" xSpacing="{num(dx)}" zSpacing="{num(dy)}" colorPerVertex="false" solid="false" '
            f'height="{" ".join(["0"] * ((nx + 1) * (ny + 1)))}"><Color color="{text}"/></ElevationGrid></Shape></Transform>')


def legend(vmin, vmax, unit, ticks, n=64) -> str:
    """A 10 x 0.6 bar drawn from the same colour map, labelled underneath."""
    col = cm.encode(np.linspace(vmin, vmax, n), vmin, vmax, bits=None, decimals=3)[0]
    out = (f'<Shape><Appearance><UnlitMaterial/></Appearance><ElevationGrid xDimension="{n}" zDimension="2" xSpacing="{num(10 / (n - 1))}" zSpacing="0.6" solid="false" height="{" ".join(["0"] * 2 * n)}">'
           f'<Color color="{" ".join(num(v) for v in np.concatenate([col, col]).reshape(-1))}"/></ElevationGrid></Shape>')
    for t in ticks:
        out += (f'<Transform translation="{num(10 * (t - vmin) / (vmax - vmin))} 0 1.3" rotation="1 0 0 -1.5708"><Shape><Appearance><UnlitMaterial emissiveColor="1 1 1"/></Appearance>'
                f'<Text string={quoteattr(chr(34) + f"{t:g} {unit}" + chr(34))} solid="false"><FontStyle size="0.55" justify=\'"MIDDLE"\'/></Text></Shape></Transform>')
    return out
