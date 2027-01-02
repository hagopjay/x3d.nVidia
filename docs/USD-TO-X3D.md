# USD with joints to X3D you can drag

`python -m x3dnv.usd2x3d ASSET.usd OUT.x3d --demo` turns every UsdPhysics joint into the X3D sensor that does the same job. No server, no graphics card, no Omniverse.

| USD | X3D |
|---|---|
| hinge with limits | `CylinderSensor` with `minAngle`, `maxAngle` |
| slide with limits | `PlaneSensor` held to one line |
| ball joint | `SphereSensor` (X3D has no cone limit: reported as lost) |
| a joint that follows another | driven by its leader through a `Script` and interpolators |
| a closed loop, such as a gas strut or a gripper linkage | solved here and baked into interpolators the driver plays |
| `UsdPreviewSurface`, and the plain values of NVIDIA's MDL | `PhysicalMaterial` |
| semantic labels | `MetadataSet`, in the X3D SimReady profile's form |

`--physics` writes X3D rigid-body nodes instead, the form `x3d2usdphysics` reads, so an asset can go to X3D and back.

## How well it agrees (1 January 2027)

| Check | Result | Receipt |
|---|---|---|
| Joint by joint against NVIDIA's Newton 1.9.0, 20 random poses each | **28 of 28 files pass** (22 different assets, 6 of them also slimmed). Worst body position 8.2e-7 of the asset's size, worst angle 2.4e-6 rad | `receipts/usd2x3d-20270101-newton.json` |
| The same check with every joint frame turned 2 degrees | fails, as it must | same |
| A real pointer in X_ITE 16.9.3 | joints move in all nine scenes, and no browser errors. A blind grid of presses, so a small knob it missed is not proof of a fault | `receipts/usd2x3d-20270101-drag.json` |
| USD to X3D physics to USD, six assets | 58 moving joints: hinge anchors within 1.7e-7 m, axes within 6.1e-8 rad, limits within 9.1e-9 | `receipts/usd2x3d-20270101-roundtrip.json` |
| x3d_mcp on the nine scenes | schema valid, 0 errors; 4 warnings on the SO-101, from normals in the source meshes | run by hand, no receipt |
| NVIDIA's `usd-validate` 1.24.0 on the chest after the round trip | the same single remark as NVIDIA's own file: text should be binary | run by hand, no receipt |

The judge (`tools/usd2x3d_judge.py`) reads the X3D with its own small reader, not with the writer's code, and asks Newton where each body should be.

## What is lost, and said so

Cone limits on ball joints; limits wider than one turn (X3D stops at 2 pi; some robot joints go further); D6 and distance joints; motors, friction and damping in the drag form; fixed joints in the `--physics` form; textures whose USD names no file. `--report` lists each one. Newton 1.9.0 refuses a joint written child first; this converter accepts it, and a hand-worked test covers it.

## Environments

`usd-core` and `usd-exchange` each bring their own USD and cannot share an environment. `usd-optimize` needs Python 3.12. `urdf-usd-converter` 0.4.0 needs `tinyobjloader==2.0.0rc13`.
