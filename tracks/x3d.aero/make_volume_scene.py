"""The wake as a cloud: X3D volume rendering of how much of its energy the averaged air has lost. Heavier on a graphics card than the other wind scenes.

Run: python make_volume_scene.py --run DIR --out ../../scenes/nvidia/wind-volume.x3d
"""
import argparse, pathlib, sys
import numpy as np

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parent)]
from flow import Flow
from make_tunnel_scene import SHAPES, label, nums, png
from common import button, car_switch, field, route, stage

STEP = 2                                                             # solver cells per voxel
BOX = (-5.55, 2.95, -1.8, 1.8, 1.9)
FULL = 1.4                                                           # a loss of 1.4 wind pressures fills the scale
SCRIPT = '''ecmascript:
var shape = 0;
function initialize () { set_shape (0); }
function set_shape (v) { if (v < 0 || v > 4) return; shape = v; choice_changed = v; }
''' + "".join(f"function s{i} (v) {{ if (v) set_shape ({i}); }}\n" for i in range(5))


def build(run):
    m = np.load(run / "mesh.npz"); clouds = []
    t = np.linspace(0, 1, 64)
    rgb = np.stack([np.interp(t, [0, .25, .5, .75, 1], c) for c in ([.3, .2, .45, .95, 1], [.6, .55, .75, .6, .25], [.9, .95, .85, .25, .15])], 1)
    a = np.interp(t, [0, .12, .3, .6, 1], [0, 0, .035, .12, .3])
    tf = np.rint(np.concatenate([rgb, a[:, None]], 1) * 255).astype(np.uint8)[None].repeat(2, 0)
    for i, k in enumerate(SHAPES):
        w = Flow(run, k); lost = 1 - (w.cp + (w.vel ** 2).sum(-1))
        top, weight = w.air_only(lost); lost = np.where(weight < .5, 0, top / np.maximum(weight, 1e-3))
        ix = [int(round((BOX[j] - w.x0) / w.dx)) for j in (0, 1)]; iy = [int(round((BOX[j] - w.y0) / w.dx)) for j in (2, 3)]; iz = int(round(BOX[4] / w.dx))
        b = lost[:iz, iy[0]:iy[1], ix[0]:ix[1]]; n = [s // STEP for s in b.shape]
        b = b[:n[0] * STEP, :n[1] * STEP, :n[2] * STEP].reshape(n[0], STEP, n[1], STEP, n[2], STEP).mean((1, 3, 5))
        v = np.rint(np.clip(b / FULL, 0, 1) * 255).astype(int)
        v[v < 24] = 0                                                # below the see-through end of the map anyway
        v = v[:, ::-1]                                               # X3D: width = x, height = y (up), depth = z = -y of the car
        vox = v.transpose(1, 0, 2)                                   # (depth, height, width)
        size = np.array([n[2], n[0], n[1]]) * STEP * w.dx
        centre = [w.x0 + ix[0] * w.dx + size[0] / 2, size[1] / 2, -(w.y0 + iy[0] * w.dx + size[2] / 2)]
        style = f'<OpacityMapVolumeStyle DEF="Look"><ImageTexture containerField="transferFunction" repeatS="false" repeatT="false" url=\'"{png(tf, "RGBA")}"\'/></OpacityMapVolumeStyle>' if i == 0 else '<OpacityMapVolumeStyle USE="Look"/>'
        clouds.append(f'<Transform translation="{nums(centre)}"><VolumeData dimensions="{nums(size)}">{style}<PixelTexture3D containerField="voxels" image="1 {n[2]} {n[0]} {n[1]} {" ".join(map(str, vox.ravel()))}"/></VolumeData></Transform>')
    views = [("V0", "Three-quarter, from behind", (-6.6, 2.8, 5.8), (-1.4, 0.5, 0.3)), ("V1", "Side", (-1.4, 1.5, 9.0), (-1.4, 0.7, 0)), ("V2", "Above", (-1.4, 9.0, 2.2), (-1.4, 0, 0.3))]
    fields = field("set_shape", "inputOnly", "SFInt32") + "".join(field(f"s{i}", "inputOnly", "SFBool") for i in range(5)) + field("choice_changed", "outputOnly", "SFInt32")
    nl = "\n"
    return stage("The wake as a cloud", "Volume rendering of the total pressure the averaged air has lost round five shapes of the Gobbler GT: faint blue a little, red most. From our own lattice-Boltzmann run.", "tracks/x3d.aero/make_volume_scene.py", views,
                 '<component name="Texturing3D" level="2"/>\n<component name="VolumeRendering" level="2"/>\n') + f'''
{car_switch(m)}
<Switch DEF="Clouds" whichChoice="0">
{nl.join(clouds)}
</Switch>
{nl.join(button(f"S{i}", k.capitalize(), -3.2 + 1.6 * i, 3.0) for i, k in enumerate(SHAPES))}
<Script DEF="Volume">{fields}<![CDATA[{SCRIPT}]]></Script>
{nl.join([route(f"S{i}", "isActive", "Volume", f"s{i}") for i in range(5)] + [route("Volume", "choice_changed", a, "whichChoice") for a in ("Clouds", "CarShape")])}
</Scene>
</X3D>
'''


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--run", type=pathlib.Path, required=True); ap.add_argument("--out", type=pathlib.Path, required=True)
    a = ap.parse_args(); a.out.write_text(build(a.run)); print(a.out, a.out.stat().st_size, "bytes")
