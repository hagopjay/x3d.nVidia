# x3d.aero SPEC: a car in the wind, in X3D

Status: first run done on our own solver. Next: the same five shapes through DoMINO on a rented card (GPU run list, step 3).

## What it does

```
car built in Blender (bpy) ── car_shapes.py ──> solid cells for five shapes + one light display mesh
solid cells ── solver/lbm.cpp ──> averaged velocity and pressure, force per step, 24 moments
flow.py reads those ── make_tunnel_scene.py  ──> wind-tunnel.x3d   pressure on the skin, moving air, a slice to drag
                    ├─ make_forces_scene.py  ──> wind-forces.x3d   pressure arrows, drag added up from nose to tail
                    ├─ make_wake_scene.py    ──> wind-wake.x3d     swirls moment by moment, the averaged wake of each shape
                    └─ make_volume_scene.py  ──> wind-volume.x3d   the wake as a cloud (X3D volume rendering)
witness.py opens wind-tunnel.x3d, reads pressures and speeds back, compares them with fields/
make_stl.py ──> one closed STL per shape, ready for DoMINO
```

## Shapes

| Name | What changes |
|---|---|
| road car | the reference, canopy on, wing level |
| open top | canopy off, seats and dash in the wind |
| no wing | wing and its two necks removed |
| air brake | wing turned 38 degrees about its own pivot |
| long tail | everything behind x = -1.55 m drawn out to 1.9 times its length and closed towards a point |

## The solver

`solver/lbm.cpp`: lattice Boltzmann, D3Q19, regularised collision, Smagorinsky constant 0.17, wind 0.08 cells a step, road moving with the wind, wheels not turning, free slip where the cells cannot hold the thin layer at the wall.

That last part has one knob, BETA: how far the wall moves along with the air beside it. It was chosen on the Ahmed body, whose drag is known, never on the car.

**Two faults found on the way, both of them a wobble between odd and even steps.** Check for it after any change: the mean force over even steps and over odd steps must agree (`force_parity` in `receipts.py`; the tests refuse a run where they do not).

1. *Slots one cell wide.* Air caught between two walls one cell apart bounces back and forth for ever. At 4 cm the car had enough of them to swing the force by plus and minus 1.4 m2 of drag area, as large as the drag itself. `car_shapes.py` now closes them.
2. *The wall model answering its own echo.* With BETA at 0.9 the wall moved with the air of the step before, which fed the same swing. It now uses the mean of two steps.

Both together still let a smaller swing grow once the flow sharpened, so every 25th step the solver replaces its state by the mean of two steps in a row, the usual cure for this lattice flip.

The averages also skip by five steps, not four, so they see odd and even steps alike.

## Field Layer, mesh fields and pictures (FL-06)

- **On a mesh** the value rides in the texture coordinate and a 256-wide picture of the colour map turns it into colour. The graphics card then blends values between corners, not colours, and the number is read straight back from the file. `CoordinateInterpolator2D` switches between shapes. `ColorInterpolator` cannot do this job: it gives one colour, not a list.
- **On a slice** each solver cell is one pixel of a PNG, and a see-through pixel means car.
- Each map passes the injectivity check in `fieldlayer/colormap.py`, so a colour can only mean one value.

## Result (`receipts/aero-20270102-shapes.json`)

The rules were fixed in `receipts.py` before the results were read. Change in drag against the road car, with its standard error:

| Shape | 4 cm grid | 5 cm grid | Verdict |
|---|---|---|---|
| air brake | +20.8% ± 0.8 | +21.0% ± 0.9 | more drag |
| no wing | -12.1% ± 1.0 | -11.1% ± 0.9 | less drag |
| open top | +5.6% ± 1.4 | +2.1% ± 0.9 | cannot tell |
| long tail | -2.5% ± 0.9 | -2.3% ± 0.7 | cannot tell |

Lift is not settled in absolute terms (0.15 and 0.58 m2 for the road car on the two grids), but its changes agree: the air brake takes away 1.0 m2 on both, and removing the wing adds 0.4 on both.

| Check | Result |
|---|---|
| odd against even steps | 0.003% apart at worst, limit 3% ✅ |
| undisturbed air keeps its energy | 1.1% rms at worst, limit 5%; the wake fails the same test, as it must ✅ |
| highest pressure on the nose, 1.0 to 1.2 | 4 cm: 1.12 to 1.15 ✅. **5 cm: 1.80 ❌**: one layer of cells lies between the moving road and the splitter, and the road does work on it. The same in all five shapes |
| Ahmed body, 25 degrees | 0.494 (4 cm) and 0.511 (5 cm) against 0.285 measured: **1.7 times too high** ❌ |
| Ahmed body, 25 to 35 degrees | measured drag falls about 9%, ours rises 2% ❌. So do not trust this solver on small changes at the rear, the long tail included |
| numbers read back from the scene | 143,535 pressures and 1,156,351 speeds within bounds; four planted errors refused ✅ |
| in X_ITE 16.9.3 | 19 clicks and one drag do what they should, no console errors. Headless Chrome, drawn in software: no frame rate measured on a graphics card ✅ |

## Two notes for X3D tools

- The X3D 4.0 and 4.1 XML schemas leave `transferFunction` out of the allowed `containerField` values, so a legal `OpacityMapVolumeStyle` fails validation (AE-05). X_ITE draws it.
- `x3d_mcp`'s semantic check reports the `-1` between strips of an `IndexedTriangleStripSet` as an index out of range. It is the separator the standard asks for.

## Run again

```bash
CAR_SRC=.../gobbler-gt/source/car python car_shapes.py --cell 0.04 --mesh --out RUN        # Python 3.13 with bpy 5.3; skin.py first
g++ -Ofast -march=native -fopenmp solver/lbm.cpp -o lbm
cd RUN && lbm vox-road-car.bin 304 175 99 7000 3500 50 24 road-car 1500 0.9               # about 9 minutes on 4 cores; other shapes with 0 in place of 24
python make_tunnel_scene.py --run RUN --fields fields --receipt ../../receipts/aero-20270102-shapes.json --out ../../scenes/nvidia/wind-tunnel.x3d
python witness.py ../../scenes/nvidia/wind-tunnel.x3d fields
```
