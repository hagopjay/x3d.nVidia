# Phase 1: the X3D ⇄ OpenUSD mapping, measured

*Drafted 1 Dec 2026. Builds on STRATEGY.md (26 Nov) and the read-only assessment of 1 Dec (`~/Projects/x3d/work/nvidia-assessment/REPORT.md`).*

## 1. The strategy in one paragraph

NVIDIA's stack (Omniverse, Isaac Sim, Newton, the SimReady validator) reads **OpenUSD**. USD loads foreign formats through **file-format plugins**: once a plugin for `.x3d` exists, every USD application (usdview, Omniverse Kit, Isaac Sim, Blender's USD path) can open an X3D file directly. The UND DREAM Lab (Ryker Ellingworth, Aaron Bergstrom, with Don Brutzman) is writing that plugin in C++ for the AOUSD/Adobe *USD-Fileformat-plugins* collection. Sources: x3d-public, 1 Jul 2026; web3d.org blog, 21 Jul 2026; Web3D 2026 talk.

So the most effective move is **not** to build a second translator. It is to own what a translator needs and nobody has written:
- **the mapping spec:** which X3D node becomes which USD prim, API schema and attribute, and what is lost;
- **a conformance pack:** fixtures plus translator-neutral assertions that any translator can be graded against, ours or theirs.

Our three Python converters become the reference implementation that proves the pack is satisfiable. This gets X3D into Omniverse through the official plugin route. Our work becomes the yardstick for that plugin. And the "which nodes would X3D need" question gets answered with a sourced list instead of a rumour.

## 2. Why this beats the other moves in STRATEGY.md

| Move | Cost | Depends on | Payoff now |
|---|---|---|---|
| **Phase 1: mapping + conformance pack** | CPU, days | nothing new (Blender's bundled `pxr` 26.08 runs it) | Measured mapping; a grading tool for the DREAM Lab plugin; the "new nodes" answer |
| M1 SimReady before export | done for 20 profile rules; 13/27 real assets pass | — | Already has receipts. Phase 1 reuses them |
| Q5/Q6 Omniverse RTX frames | GPU + Kit/ovrtx installs | Phase 1 files to render | Visual, but needs a USD file whose mapping is known first |
| M3 Newton/Isaac robots | GPU, Isaac installs | the physics lane of Phase 1 | Later |
| M4 NIM / Cosmos | key credits | none | Advocacy, not interoperability |

Phase 1 is the cheapest move, and the later phases build on it. Phase 2 is the Omniverse RTX and `hdParticleField` frames of the Phase 1 fixtures, compared with X_ITE and x3d.wgpu. Phase 3 is Isaac Sim loading the physics fixtures through the plugin.

## 3. Scope

**In.** X3D → USD for three lanes, each with a reference converter that already exists:

| Lane | Reference converter | Where |
|---|---|---|
| scene + semantics (Group, Transform, Shape, IndexedTriangleSet, Extrusion, Metadata*, WorldInfo) | `x3dusd.py to-usd` | x3d.loom `formats/usd/` |
| physics (RigidBodyCollection, RigidBody, CollidableShape/Offset, CollisionCollection, Ball/SingleAxisHinge/Slider joints, primitives, IFS/ITS, Appearance) | `x3dnv.x3d2usdphysics` | this repo |
| splats (GaussianSplats) | `x3dnv.splats` | this repo |

**Out (said, not hidden).**
- USD → X3D, except loom's semantic lane, which already round-trips.
- Animation, ROUTEs, sensors, scripts, H-Anim. These belong to the AOUSD CMI work, STRATEGY M2.
- Textures and PhysicalMaterial (the DREAM Lab plugin already does PhysicalMaterial → UsdPreviewSurface).
- GPU, Kit, RTX, Isaac and NIM.

## 4. Deliverables and definition of done

| # | Deliverable | File(s) | Done when |
|---|---|---|---|
| D1 | Pinned node universe | `spec/x3d-node-index.json` | 4.0 IS and 4.1 CD node lists, with URLs and sha256 (259 → 266; 4.1 adds 7) |
| D2 | Mapping spec | `spec/mapping.json` → `docs/X3D-USD-MAPPING.md` (generated) | Every one of the 266 nodes has a row: mapped / lost / out of scope / unmapped. Each mapped row names its USD target and the cases that measure it |
| D3 | Conformance pack | `conformance/cases.json`, `conformance/cases/*.x3d`, `src/x3dnv/usdconf.py` | Assertions are translator-neutral: prim types, API schemas, attribute values, stage units, and a world bounding box that is independent of up axis. Any translator runs through `--cmd "… {in} {out}"` |
| D4 | Reference receipt (done 1 Dec: 13/13 pass, DoubleAxisHinge probe lost) | `receipts/usdconf-<date>-reference.json` | Every case run with the reference converters, with pass/fail per assertion. A lane that cannot run (missing dependency) is recorded as `null`, never as a pass |
| D5 | Gap ledger | `docs/X3D-USD-GAPS.md` | The 38 "feature X3D 4.0 lacks" rules (x3d_mcp parity) grouped into candidate additions (new node / new field / profile metadata), checked against the 7 nodes 4.1 already adds |
| D6 | Outreach draft | kept outside the repo until the owner decides | Written, **not sent** (needs the owner's yes) |

## 5. Decisions the spec takes (and where the reference converters disagree)

1. **Up axis is the translator's choice; the pack checks geometry, not the axis.**
   - Loom writes Y up (X3D's frame). The physics writer writes Z up (SimReady UN.006, Newton).
   - The pack accepts either. Its bounding-box check compares **sorted** extents and the stage's declared `upAxis`, so a translator is only wrong if its geometry and its declared axis disagree.
   - Recommended default for NVIDIA targets: **Z up, rotation baked into points**. This is what SimReady validates. Either way, record it in `customLayerData`.
2. **Units:** `metersPerUnit` = the X3D `UNIT length` conversionFactor (default 1). Points are not rescaled.
3. **Nothing silently dropped:** a node a translator cannot carry is refused or reported as lost, never ignored. The pack's `lost` cases check that the converter does not crash and that it does not pretend to carry the node.
4. **Identity:** the X3D DEF is kept, as prim name or `customData`. The pack checks it as a warning, not a failure, because USD prim names have stricter rules.

## 6. Phase 2 and 3 (sketch, not built)

- **Phase 2, Omniverse frames.** Render the Phase 1 fixtures with `hdParticleField`/RTX (Kit 110.2+), and with X_ITE and x3d.wgpu from the same viewpoints, then compute a pixel delta. Needs a GPU box and the owner's yes for installs.
- **Phase 3, Isaac through the plugin.** Load the physics fixtures in Isaac Sim 6 and compare trajectories with the PhysX bridge's nine references. This is Q16's loop without NIM.
