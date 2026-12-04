# Phase 2 strategy: behaviour is the wedge

*2 Dec 2026. Inputs:*
- *Phase 1 (`docs/PHASE1.md`, PR #6);*
- *a Gemini "argon" session the owner ran on arena.ai ("USDphase1"), triaged below;*
- *the architecture thread's splat plan (`~/Projects/x3d/work/x3d-architecture/S6-SPLATS.md`).*

## 1. What changed since Phase 1

| | Phase 1 (1 Dec) | Now (2 Dec) | Source |
|---|---|---|---|
| Conformance cases | 14 | 19 (+ behaviour 3, instancing 2) | `conformance/cases.json` |
| Reference result | 13 / 13 pass, 1 probe lost | **17 / 17 pass, 2 probes lost** (DoubleAxisHingeJoint, TouchSensor ROUTE) | `receipts/usdconf-20261202-reference.json` |
| X3D nodes measured | 21 | 24 (+ TimeSensor, PositionInterpolator, OrientationInterpolator) | `docs/X3D-USD-MAPPING.md` |
| Tests | 49 | 52, including two new negative controls (a static stage; a two-key matrix lerp) | `tests/test_usdconf.py` |

New code: `src/x3dnv/x3d2usdbehave.py`. It bakes TimeSensor → Position/OrientationInterpolator → Transform chains into per-frame USD time samples, with orientations by slerp. Each USE becomes an instanceable internal reference. Loops and unbakeable ROUTEs are recorded in `customLayerData x3d:behaviour`, never dropped silently.

## 2. The Gemini session, triaged

The session could not open this repo ("The page failed to load"). Its "Repository State Matrix" marks six modules **SHIPPED**:
- `gpu_observatory/`
- `mcp_nim_bridge/spatial_assertions.py`
- `usd_x3d_transpiler/`
- `nim_scene_agent.py`
- two `index.html` workbenches

**None of them exist in hagopjay/x3d.nVidia** (tree listed 1–2 Dec). No agent should build on that table. The ideas are graded on their merits:

| Idea (Gemini) | Verdict | Why | Where it lands |
|---|---|---|---|
| X3D as "the zero-install behavioural runtime for OpenUSD" | **Adopt** | Same thesis as STRATEGY M2. Now backed by a measured lane | §3, this phase |
| TimeSensor + interpolators → USD `timeSamples` | **Adopt, built** | Bakeable, measurable, and nothing else in the stack does it | `x3d2usdbehave.py`, 2 cases pass |
| USE / PROTO → USD references / instancing | **Adopt; USE built, PROTO next** | USD instancing is native; X3D sharing should land on it | 2 cases pass; PROTO is §4 step 2 |
| Axis-angle ⇄ real-first quaternion contract | **Adopt (already true)** | The physics and behaviour writers both use it | covered by `behaviour-orientation-interp` |
| ROUTE → OmniGraph ActionGraph via `omni.x3d.route.EventBridge` | **Reject as written** | No such OmniGraph node type exists; the name was invented. A real mapping would target OmniGraph's own action nodes, and needs Kit to test | probe case `behaviour-probe-touch-route` keeps the gap visible (`lost`) |
| Invariant "our USD stages are +Y up" | **Reject for NVIDIA targets** | SimReady UN.006 requires Z up (measured in Q12 run 2). The pack accepts either axis if geometry agrees | PHASE1 §5.1 |
| "Cylinder defaults to Y in both" | **Wrong** | `UsdGeom.Cylinder.axis` defaults to Z. Set it explicitly | mapping note |
| Spatial guardrails for model-written scenes (floor grounding, AABB overlap, dangling ROUTE, ROUTE type check) | **Adapt; owner: x3d_mcp** | Dangling ROUTE and type checks exist in x3d_mcp. Grounding and overlap are new checks there, not a second validator here | proposal for x3d_mcp |
| "ROUTE graphs must be acyclic" | **Reject as stated** | X3D allows cycles; its event cascade rule (one event per field per timestamp) breaks loops. Flag cycles as a warning only | x3d_mcp note |
| NIM self-healing loop (model writes X3D, x3d_mcp feeds errors back, then USD) | **Adopt, keep thin** | Q3/Q16 already plan it. The new piece is the last hop: a scene that passes x3d_mcp is then graded by `usdconf` after conversion | §4 step 4 (needs the key holder) |
| Nsight Compute / SM crossbar observatory, Warp particle telemetry, Isaac 64-env PROTO grid | **Park** | Good demos, not interoperability. The Warp one overlaps the n-body work in `work/wgpu-nbody` and S6 D4 | QUESTS, later |
| Headless X_ITE benchmark | **Exists** | `tools/xite_render.mjs`, `rosetta_check.py` | — |
| A second MCP server (`x3d_nvidia_mcp`) | **Reject** | x3d_mcp is the validator (AGENTS.md lanes). Add tools there if needed | — |
| NVIDIA brand colours as "visual identity" | **Reject** | Pages must not look like NVIDIA's own | — |
| Volume → UsdVol / OpenVDB; Geo → Cesium for Omniverse | **Later rows** | Real mappings, but outside the validator rulebooks and the demos | mapping hints, Phase 3 |

## 3. Why behaviour is the wedge

- USD stores what things *are*. Interaction lives outside the file, in OmniGraph inside Kit.
- AOUSD's Characters, Motion and Interactivity group started in March 2026 to standardise exactly this (ATLAS §5b).
- X3D has had a standard event model for 20 years.

So three things count:
1. Every X3D behaviour that *can* be baked arrives in USD faithfully, and that is now measured.
2. Every behaviour that cannot be baked is **named** in the file, not lost. `x3d:behaviour` lists the TimeSensors (cycle, loop) and every ROUTE left over.
3. That list is the precise input AOUSD CMI needs: "these X3D event patterns have no USD home." This is STRATEGY M2's conformance pack, starting from receipts rather than a slide.

## 4. Next steps, ranked

1. **CMI gap list from real scenes (CPU, no new installs).** Run `x3d2usdbehave` over the behaviour gallery and demo corpus. Tally which ROUTE patterns bake and which are lost, by sensor and field type. Output: `receipts/behaviour-corpus-<date>.json` plus a table for AOUSD CMI and Web3D.
2. **PROTO → USD.** Expand ProtoInstance with its IS bindings. Each ProtoDeclare becomes a class prim, each instance an instanceable reference to it, with field values as overrides. Add 2 conformance cases.
3. **Scalar/Color/Coordinate interpolators.** Bake to the matching attributes (opacity, `displayColor`, `points`). Today they are reported as lost.
4. **The NIM last hop** (needs the key holder, per AGENTS.md): model writes X3D, x3d_mcp checks it, `usdconf` grades the USD. Every pass also gets a receipt from NVIDIA's validator, extending Q12.
5. **OmniGraph, for real** (needs Kit 110 on a GPU host and the owner's yes): author one ActionGraph by hand for `behaviour-probe-touch-route` using OmniGraph's own nodes, so that probe can flip from `lost` to `carried`.

## 4b. Step 1 done: the ROUTE census (2 Dec)

`tools/behaviour_corpus.py` scanned 828 unique X3D files (222 with ROUTEs, 13,521 ROUTEs) from the behaviour gallery, x3d.demo, the PhysX bridge, x3d.poc and x3d.STEM. It uses the converter's own `chains()` rules. Receipt `receipts/behaviour-corpus-20261202.json`; tables in `docs/BEHAVIOUR-CMI-GAPS.md`.

| What USD can do with it | ROUTEs | Share |
|---|---|---|
| Baked today (per-frame samples) | 6,711 | 49.6 % |
| Holdable as samples, not baked yet (colour, scalar, sequencer, H-Anim, 2D) | 4,104 | 30.4 % |
| Physics simulation wiring (UsdPhysics holds the state, a simulator the events) | 1,644 | 12.2 % |
| **Interaction: sensors, event logic, followers, clock control, scripts, other** | **1,062** | **7.9 %** |

Leaving out the 5 largest files (3,291 ROUTEs), the baked share stays at 49.1 %.

What it means:
1. **About four in five ROUTEs are a function of time**, which USD can carry today.
2. **The real AOUSD CMI gap is narrow and nameable.** It is the 1,062 interaction ROUTEs. The top patterns are TouchSensor/ProximitySensor `isActive`/`enterTime`/`touchTime` into BooleanFilter, TimeSensor `startTime` and `Transform.visible` (pattern tables in the gaps doc).
3. **Bias:** the corpus is this project's own demos, which are mostly auto-playing. Treat the interaction share as a floor, not an estimate for X3D at large. The Web3D example archive (4,000+ scenes) is the unbiased next sample and needs a download (owner's yes).

**Step 3.1 done (2 Dec, later):** ColorInterpolator → UsdShade colours (HSV as X_ITE 16.7.0) and ScalarInterpolator → opacity. The census moved from **49.6 % to 66.0 % baked** (8,928 of 13,521 ROUTEs; 62.7 % without the 5 largest files). Keyframe-next fell to 14.0 %. The pack has 23 cases, the reference passes 21 / 21 with 2 probes lost, and 57 tests pass, including an RGB-blend control that must fail.

**Step 3.2 done (2 Dec, later):**
- BooleanSequencer → held `visibility` samples, and IntegerSequencer → Switch, where each choice is a child prim shown by `visibility`.
- Static `visible FALSE` and static `whichChoice` are carried too.
- Census **71.4 % baked** (9,660 of 13,521; 67.0 % without the 5 largest files), keyframe-next 8.5 %.
- The pack has 26 cases and the reference passes 24 / 24. 59 tests pass, including a Switch-written-as-Group control that must fail.
- What remains to bake is led by OrientationInterpolator → HAnimJoint (UsdSkel; coordinate with S6 D3) and ScalarInterpolator → light intensity.

**Step 3 re-ranked by ROUTE count:**
1. **ColorInterpolator → material colours** (about 1,400 downstream ROUTEs into PhysicalMaterial base/emissive, Material diffuse, UnlitMaterial emissive). Needs the scene lane to write UsdShade materials, not just `displayColor`.
2. **Boolean/IntegerSequencer → `visibility` / Switch** as held samples (about 720 ROUTEs).
3. **Orientation/PositionInterpolator → HAnimJoint** as UsdSkel animation (240). This touches the architect's S6 D3 (H-Anim splats), so coordinate first.
4. ScalarInterpolator → opacity and other scalars; then Coordinate/Normal interpolators → `points`/`normals`.

**Steps 3.3–3.5 and 2 done (2 Dec, last):**
- HAnimJoint → UsdSkel (rigid), Scalar/Color → light intensity/colour, and PROTO expansion with x3d.wgpu's rules.
- Census **76.0 % baked**. The pack has 31 cases; the reference passes 29 / 29 and 64 tests pass.
- Results, the closing report and the Phase 3 spec are in [`docs/PHASE3.md`](PHASE3.md).

**Correction (4 Dec, D1).**
- On 1,017 scenes from Web3D's own example archives, only **33.5 %** of ROUTEs bake. **60.4 % are interaction**, and 41 % of all ROUTEs go through Script nodes.
- So the 76–77 % figures above describe this project's demos, not authored X3D.
- The wedge argument stands, and it is stronger than first stated. Details: `docs/PHASE3.md` § D1 result.

## 5. Coordination

- **Splats belong to the architecture thread (S6).** That thread covers the x3d.wgpu renderer (D0), x3d.wgpu in the Rosetta chain (D1, which will touch `tools/rosetta_check.py` here), the smart GLB, H-Anim splats, SPZ and perception. This branch does not touch `src/x3dnv/splats.py` or splat cases beyond the original `splats-three`.
- **Shared files** that both lines may edit: README.md, ATLAS.md, QUESTS.md. Rebase on whichever merges first.
