# The crossing: X3D, through Blender, into NVIDIA Omniverse

X3D already carries weights, joints, motors and building data. Blender's own USD export drops all of it. This folder adds the missing bridge, then puts it to work three times, on a robot, a building and a structure. Every proof has a referee that shares no code with it.

Everything here ran on a plain computer with no graphics card, inside NVIDIA's real Omniverse physics engine (`ovphysx` 0.8.1). What it cannot do is draw in Omniverse: the RTX renderer needs an NVIDIA RTX card. The pictures are Blender Cycles.

## What was found

| Proof | Result | Referee |
|---|---|---|
| **The bridge** | nine of nine exact physics tests pass, X3D to Blender to USD to Omniverse | textbook formulas |
| **Robot** (Franka Panda, from `x3d.robotics`) | picks a cube up by friction alone, sets it down 0.32 mm from the target, hand within 0.64 mm of the plan; all 8 checks pass | the maker's own URDF in Pinocchio 4.1 |
| **Its steel stand** | under 1 % of its strength used, yet the hand misses by up to 0.22 mm on a light stand and 0.03 mm on a sturdy one. The robot itself repeats to 0.1 mm. Stiffness decides, not strength | second mesh, under 3 % change |
| **Building** (robotics lab, 62 parts) | every part keeps its IFC id, class, material and label; weights within 0.05 % of the IFC file. Switch gravity on and **12 glass panels fall**: there are 30 mm of air between them and every column | the contact list, worked out separately |
| **Printed clip** | 540 g of aluminium, no supports needed, 53 % of its strength used under weight and a 40 m/s gust. With 48 fitted, **nothing falls**. In nylon the same clip is overloaded about 4 to 10 times: use nylon for a test fit only | beam formula for the solver, 3MF read back by a second library |
| **Structure** (the Loomhall, 799 parts) | everything is connected, but as drawn **it falls**: overloaded more than 100 times, and it would buckle at 14 % of its own weight. A changed version stands in wind from eight directions, worst timber at 97 % | OpenSees 3.8, same answer to 0.00003 mm |

Three things to know about the source models:
1. The robot file published in `x3d.robotics` weighs 16.9 kg on paper and **31.9 kg inside Omniverse**. Fifteen empty marker frames are written as bodies with no mass, and the engine gives each one 1 kg. The bridge does not write them.
2. The lab's roof lights are labelled concrete: 84 tonnes, which would put 49 MPa on timber beams that break at 28. Its mezzanine stair is a solid 20-tonne block of steel.
3. The Loomhall's head is 34 tonnes of solid copper, its glass is drawn about 60 mm thick, and its Music feather touches only its neighbours' glass.

## What it took for the Loomhall to stand
Glass at 12 mm laminated and copper as 3 mm sheet brings 104 tonnes of skin down to 14. Strands 2.2 times thicker, ring beams 1.6, feather spines 2.2, branches 1.2, legs 1.6. New timber: a cup of 12 columns under the weave, one arch through the feather roots and one through their middles, 12 props with cross braces behind the fan, and a strut from the trunk to the neck. The fan is a 400 m² sail and needs its own legs.

This is **not a design**. Every joint is assumed perfectly stiff, the wind is a round number (40 m/s) because the file names no site, and no fire, fatigue, foundation or connection was checked. A "no" from this model is a no. A "yes" still needs an engineer who signs.

## Use it

**In Blender 5:** Preferences, Add-ons, Install from Disk, `blender/x3d_omniverse.py`. Then File, Import, *X3D for simulation*, and File, Export, *Universal Scene Description*. Physics goes along by itself. `x3d_omniverse.report()` lists anything the export could not carry.

**From the command line** (three separate Pythons, because Blender, Omniverse and the validators each bring their own OpenUSD):

```bash
python3.13 -m venv blender-py && blender-py/bin/pip install -r requirements-blender.txt
python3.12 -m venv omni-py    && omni-py/bin/pip    install -r requirements-omniverse.txt
python3.12 -m venv rules-py   && rules-py/bin/pip   install -r requirements-rules.txt

for s in x3d usd; do blender-py/bin/python -m crossing.refs $s refs ../../x3d-blender-io/source; done   # nine exact tests
omni-py/bin/python -m crossing.refs physx refs && blender-py/bin/python -m crossing.refs grade refs refs.json

blender-py/bin/python -m crossing.robot write hub.x3d cell.usdc              # x3d.robotics/data/hub.x3d
omni-py/bin/python    -m crossing.robot judge cell.usdc trajectory.json log.npz
blender-py/bin/python -m crossing.robot check panda.urdf trajectory.json log.npz robot.json

blender-py/bin/python -m crossing.ifc IN.ifc OUT.x3d                         # any IFC building
blender-py/bin/python -m crossing.building write scenes/robotics-lab.x3d lab # who touches whom
omni-py/bin/python    -m crossing.building judge lab                         # gravity on
blender-py/bin/python -m crossing.clip out                                   # STEP, 3MF, strength
blender-py/bin/python -m crossing.hall HALL.x3d hall/contacts.json hall.json
rules-py/bin/python   -m crossing.rules rules.json cell.usdc lab/building.usdc
rules-py/bin/python   -m crossing.second newton.json cell.usdc lab/shake.usdc
blender-py/bin/python -m pytest -q tests
```

## Doors to other engines

| Door | State |
|---|---|
| **Omniverse, Isaac Sim** | Physics engine: tested here. The Isaac Sim application itself: not tested, it needs an RTX card. Same file, same engine family |
| **Newton** | Tested. Newton 1.9.0 reads the robot (16.895 kg, 9 joints, same limits) and the building (447.28 t). Its importer repeats every body once per articulation; the copies weigh nothing |
| **Blender Cycles** | Tested, that is where the films come from |
| **3D printing** | 3MF and STEP written and read back; not printed |
| **Unreal** | Not tested. Epic staff say USD [collision shapes are read since 5.4](https://forums.unrealengine.com/t/usd-collision-in-5-4/1790068). I found nothing from Epic on USD joints or motors, so expect shapes and colliders, and rebuild the joints |
| **Unity** | Not tested. The USD importer's [list of limits](https://docs.unity3d.com/Packages/com.unity.importer.usd@1.0/manual/NotesLimitationsIssues.html) does not mention physics at all. For robots use Unity's own [URDF Importer](https://github.com/Unity-Technologies/URDF-Importer), which makes articulated bodies, with `panda.urdf` |

## Lessons that cost time
- **Glue one path, not every contact.** With all 1,896 contacts of the Loomhall glued, the solver tore the building apart. Gluing one path to the ground per part makes Omniverse articulations, and 799 parts then hold still to a thousandth of a millimetre.
- **Put glue where parts touch**, not halfway between their centres. A six metre lever on a 100 kg paver is enough to launch it.
- **Give every solid its own inertia.** Without it the engine guesses from the collision shape, and with collisions off it has nothing to guess from.
- **A curved strand's convex hull swallows its neighbours.** Switch those colliders off.
- **Omniverse applies gravity several times within a step.** That is more accurate, and it does not match textbook step-by-step answers until `enableExternalForcesEveryIteration` is off.
- **Test wind from all eight directions.** A design that passed four failed the diagonals.
- **Blender's `rigidbody.constraint_add` refreshes the whole scene each time**: 0.2 s per joint. Linking into the constraints collection takes microseconds.

## Next, small and separate
1. The stand as six springs inside Omniverse, so the robot really feels it bend.
2. A joint for the Loomhall: the force at its worst crossing, then a steel or printed node that carries it.
3. Raise the Loomhall in Omniverse in building order and check that every half-built state stands.
4. Two robots passing a part, with the lab's columns as real obstacles.
5. One X3D file graded on every door above, Unreal and Unity included, once someone runs those two editors.

## Credits
Franka Panda description: Franka Robotics, Apache 2.0. Lab and Loomhall: this project, made in Bonsai. The add-on `blender/x3d_omniverse.py` is GPL-3.0-or-later because it runs inside Blender. AlSi10Mg yield of 200 MPa is from [EOS's data sheet](https://eos.info/metal-solutions/metal-materials/data-sheets/mds-eos-aluminium-alsi10mg), stress relieved; the PA12 figures are typical values, not from a sheet I could open. Panda repeatability: [data sheet](https://www.generationrobots.com/media/panda-franka-emika-datasheet.pdf).
