"""The wake as shapes you can walk round: the swirls behind the road car moment by moment, and for each of the five shapes the whole region where the air has lost half its energy.

Run: python make_wake_scene.py --run DIR --out ../../scenes/nvidia/wind-wake.x3d [--frames 24 --every 50]
"""
import argparse, pathlib, sys
import numpy as np
from scipy.ndimage import gaussian_filter, zoom
from skimage.measure import marching_cubes, label as blobs

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parent)]
from flow import Flow, snapshots
from make_tunnel_scene import SHAPES, SPEED, SPEED_RANGE, label, nums, png, ramp_coordinate, ramp_picture, to_x3d
from common import button, car_switch, field, route, stage

LOST = 0.5                       # the averaged wake: total pressure (Cp + speed squared) below this share of the free wind's
SWIRL = 1.2                      # Q, in (wind speeds per metre) squared


def spin(vel, dx):
    """Q criterion: how far rotation beats stretching. Positive in the core of a vortex."""
    g = [np.gradient(vel[..., c], dx) for c in range(3)]          # g[c][axis], axes z y x
    d = lambda c, k: g[c][2 - k]
    return -0.5 * sum(d(i, j) * d(j, i) for i in range(3) for j in range(3))


def surface(a, level, w, solid, step, box, flip=1, smallest=40):
    """Isosurface of a on a grid of `step` cells inside box (car frame x0 x1 y0 y1 z1), small crumbs removed."""
    ix = np.clip(((np.array(box[:2]) - w.x0) / w.dx).astype(int), 0, w.nx); iy = np.clip(((np.array(box[2:4]) - w.y0) / w.dx).astype(int), 0, w.ny); iz = int(box[4] / w.dx)
    b = a[:iz, iy[0]:iy[1], ix[0]:ix[1]]
    b = b[: b.shape[0] // step * step, : b.shape[1] // step * step, : b.shape[2] // step * step]
    b = b.reshape(b.shape[0] // step, step, b.shape[1] // step, step, b.shape[2] // step, step).mean((1, 3, 5))
    parts = blobs(b > level, connectivity=1)
    small = np.bincount(parts.ravel()) < smallest; small[0] = False
    b = np.where(small[parts], level * 0.2, b)
    b = np.pad(b, 1, constant_values=min(float(b.min()), level * 0.2))
    v, f, _, _ = marching_cubes(b, level)
    h = step * w.dx
    p = np.stack([(v[:, 2] - 1 + .5) * h + w.x0 + ix[0] * w.dx, (v[:, 1] - 1 + .5) * h + w.y0 + iy[0] * w.dx, (v[:, 0] - 1 + .5) * h], 1)
    p[:, 2] = np.maximum(p[:, 2], 0.005)
    r = np.round(p, 3); keep = np.linalg.norm(np.cross(r[f[:, 1]] - r[f[:, 0]], r[f[:, 2]] - r[f[:, 0]]), axis=1) > 1e-9
    f = f[keep]; used = np.unique(f); back = np.full(len(p), -1); back[used] = np.arange(len(used))
    return p[used], back[f]


def mesh(p, f, t, look):
    """look: an Appearance, or the DEF name of one already written."""
    look = look if look.startswith("<") else f'<Appearance USE="{look}"/>'
    return f'<Shape>{look}<IndexedTriangleSet solid="false" index="{" ".join(map(str, f.ravel()))}"><TextureCoordinate point="{nums(t, 3)}"/><Coordinate point="{nums(to_x3d(p))}"/></IndexedTriangleSet></Shape>'


SCRIPT = '''ecmascript:
var shape = 0, live = true;
function initialize () { apply (); }
function apply ()
{
   live_changed = live ? 0 : -1;
   wake_changed = live ? -1 : shape;
   car_changed = live ? 0 : shape;
   words_changed = live ? 0 : shape + 1;
   enabled_changed = live;
}
function set_shape (v) { if (v < 0 || v > 4) return; shape = v; live = false; apply (); }
function set_live (v) { live = v; apply (); }
function s5 (v) { if (v) set_live (true); }
''' + "".join(f"function s{i} (v) {{ if (v) set_shape ({i}); }}\n" for i in range(5))


def build(run, frames, every):
    m = np.load(run / "mesh.npz")
    w0 = Flow(run, "road car"); scene_frames, tris = [], []
    box = (-5.6, 2.6, -1.9, 1.9, 1.9)
    pic = png(ramp_picture(SPEED), "RGB")
    look = lambda d, tr: f'<Appearance DEF="{d}"><Material diffuseColor="1 1 1" ambientIntensity="0.6" transparency="{tr}"/><ImageTexture repeatS="false" repeatT="false" url=\'"{pic}"\'/></Appearance>'
    for vel, _ in snapshots(run, "road car", frames):
        vel = np.stack([gaussian_filter(np.where(w0.solid, 0, vel[..., c]), 0.8) for c in range(3)], -1)
        q = spin(vel, w0.dx)
        near = gaussian_filter(w0.solid.astype(np.float32), 1.0) > 0.02   # the sheet hugging the skin is staircase, not swirl
        q[near] = 0; q = gaussian_filter(q, 0.9)
        p, f = surface(q, SWIRL, w0, w0.solid, 2, box)
        speed = np.linalg.norm(np.stack([w0.at(vel[..., c], p) for c in range(3)], -1), axis=1)
        scene_frames.append(mesh(p, f, ramp_coordinate(speed, SPEED_RANGE), "SwirlLook" if scene_frames else look("SwirlLook", 0))); tris.append(len(f))
    wakes, facts = [], {}
    for k in SHAPES:
        w = Flow(run, k); lost = 1 - (w.cp + (w.vel ** 2).sum(-1)); lost[w.solid] = 0
        top, weight = w.air_only(lost); lost = np.where(w.solid, 0, top / np.maximum(weight, 1e-3))
        p, f = surface(lost, LOST, w, w.solid, 2, (-5.6, -1.3, -1.9, 1.9, 1.9), smallest=200)
        speed = np.linalg.norm(np.stack([w.at(w.vel[..., c], p) for c in range(3)], -1), axis=1)
        wakes.append(mesh(p, f, ramp_coordinate(speed, SPEED_RANGE), "WakeLook" if wakes else look("WakeLook", 0.25)))
        behind = (lost > LOST) & ~w.solid
        x = (np.arange(w.nx) + .5) * w.dx + w.x0
        facts[k] = float(behind[:, :, (x < -3.0) & (x > -5.6)].sum() * w.dx ** 3)
    base = facts["road car"]
    dt = every * 0.08 * w0.dx / 40                                # seconds per frame at 40 m/s: U is 0.08 cells a step
    slow = frames * 0.09
    words = [f"Swirls behind the road car, slowed about {0.09 / dt:.0f} times at 144 km/h"] + [f"{k.capitalize()}: {facts[k]:.1f} cubic metres of spent air behind it" for k in SHAPES]
    fields = (field("set_shape", "inputOnly", "SFInt32") + field("set_live", "inputOnly", "SFBool") + "".join(field(f"s{i}", "inputOnly", "SFBool") for i in range(6))
              + "".join(field(n, "outputOnly", "SFInt32") for n in ("live_changed", "wake_changed", "car_changed", "words_changed")) + field("enabled_changed", "outputOnly", "SFBool"))
    R = [route(f"S{i}", "isActive", "Wake", f"s{i}") for i in range(6)] + [route("Wake", a, b, "whichChoice") for a, b in (("live_changed", "Live"), ("wake_changed", "Wakes"), ("car_changed", "CarShape"), ("words_changed", "Words"))]
    R += [route("Wake", "enabled_changed", "Clock", "enabled"), route("Clock", "fraction_changed", "Pick", "set_fraction"), route("Pick", "value_changed", "Frames", "whichChoice")]
    views = [("V0", "Three-quarter, from behind", (-7.9, 2.5, 5.6), (-2.5, 0.45, 0.3)), ("V1", "Side", (-2.2, 1.5, 9.4), (-2.2, 0.7, 0)), ("V2", "Above", (-1.6, 9.2, 2.2), (-1.6, 0, 0.3)), ("V3", "In the wake", (-5.4, 1.0, 0.9), (0, 0.6, 0))]
    nl = "\n"
    text = stage("The wake of a car, moment by moment and on average", "Swirling air behind the Gobbler GT (surfaces of equal Q) and, for five shapes, the region where the averaged air has lost half its total pressure. Colour is speed. From our own lattice-Boltzmann run.",
                 "tracks/x3d.aero/make_wake_scene.py", views) + f'''
{car_switch(m)}
<Switch DEF="Live" whichChoice="0"><Switch DEF="Frames" whichChoice="0">
{nl.join(scene_frames)}
</Switch></Switch>
<Switch DEF="Wakes" whichChoice="-1">
{nl.join(wakes)}
</Switch>
<Transform translation="-2.4 2.3 -1.6"><Billboard><Switch DEF="Words" whichChoice="0">{"".join(label([t], 0.24, "0 0 0") for t in words)}</Switch></Billboard></Transform>
{button("S5", "Live swirls", -4.8, 3.0, colour="0.1 0.2 0.22")}
{nl.join(button(f"S{i}", k.capitalize(), -3.2 + 1.6 * i, 3.0) for i, k in enumerate(SHAPES))}
<TimeSensor DEF="Clock" cycleInterval="{slow:g}" loop="true"/>
<IntegerSequencer DEF="Pick" key="{nums(np.arange(frames) / frames, 4)}" keyValue="{" ".join(map(str, range(frames)))}"/>
<Script DEF="Wake">{fields}<![CDATA[{SCRIPT}]]></Script>
{nl.join(R)}
</Scene>
</X3D>
'''
    return text, tris, facts


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=pathlib.Path, required=True); ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--frames", type=int, default=24); ap.add_argument("--every", type=int, default=50)
    a = ap.parse_args()
    text, tris, facts = build(a.run, a.frames, a.every)
    a.out.write_text(text)
    print(a.out, a.out.stat().st_size, "bytes; triangles per moment", min(tris), "to", max(tris)); print(facts)
