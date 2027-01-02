# NVIDIA objects you can handle in a web page

Nine USD assets turned into X3D by `x3dnv.usd2x3d`. Open any of them in an X3D browser such as X_ITE and drag: doors, lids, knobs, keys and arm joints move within the limits the USD file sets. They move by themselves until you touch one.

| File | Object | Comes from | Licence |
|---|---|---|---|
| `so101.x3d` | SO-101 robot arm | newton-assets, slimmed to 0.3 mm | Apache-2.0 |
| `robotiq.x3d` | Robotiq 2F-85 gripper; the finger linkage is a closed loop and follows | newton-assets, slimmed to 0.3 mm | BSD, ROS-Industrial |
| `chest.x3d` | chest whose gas strut follows the lid | USDCraft v2 example | Apache-2.0 |
| `appliance.x3d` | oven with a door and knobs | USDCraft v1 example | Apache-2.0 |
| `drawer.x3d` | drawer | USDCraft v1 example | Apache-2.0 |
| `mixer.x3d` | stand mixer | USDCraft v1 example, slimmed | Apache-2.0 |
| `midi.x3d` | MIDI keyboard, 42 moving parts | USDCraft v1 example | Apache-2.0 |
| `telescope.x3d` | radio telescope | USDCraft v1 example, slimmed | Apache-2.0 |
| `crane.x3d` | tower crane | USDCraft v1 example, slimmed | Apache-2.0 |

Changed from the originals: converted to X3D, and the slimmed ones have fewer triangles. Each file's head names its exact source. Licence texts and NVIDIA's notice are in `licences/`.

Make one again: `python tools/usd_slim.py in.usda slim.usdc --tolerance-mm 0.3` (needs `usd-optimize`, Python 3.12, its own environment), then `python -m x3dnv.usd2x3d slim.usdc out.x3d --demo`.

## Radio coverage

`radio-street-canyon.x3d`: how well a 3.5 GHz signal reaches the ground of a street from six antenna positions. Click a numbered pin to switch. Colours are NVIDIA Sionna RT's numbers, one flat square per 4 m cell, and grey means no signal arrives. Simulated with isotropic antennas, not measured. The buildings are Sionna's `simple_street_canyon` scene (Apache-2.0). Made by `tracks/x3d.rf/make_canyon_scene.py`.

## A car in the wind

Five shapes of the Gobbler GT (road car, open top, no wing, air brake, long tail) in averaged air from this project's own wind solver, not NVIDIA's. Click a shape on the floor keys.

| File | What you see |
|---|---|
| `wind-tunnel.x3d` | pressure on the skin, moving air at its true relative speed, and a slice you drag through the flow |
| `wind-forces.x3d` | an arrow for the push or pull at each spot, and a curtain that adds the pressure drag up from nose to tail |
| `wind-wake.x3d` | the swirls behind the road car moment by moment, and the spent air behind each shape |
| `wind-volume.x3d` | the lost energy as a cloud (X3D volume rendering). Heavy: leave it for a good graphics card |

Compare shapes only: on a body of known drag this solver reads about 1.7 times too high. Made by `tracks/x3d.aero/`. `wind-volume.x3d` is legal X3D but fails the published XML schema, which leaves `transferFunction` out of a list (ticket AE-05).
