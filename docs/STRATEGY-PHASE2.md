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

## 5. Coordination

- **Splats belong to the architecture thread (S6).** That thread covers the x3d.wgpu renderer (D0), x3d.wgpu in the Rosetta chain (D1, which will touch `tools/rosetta_check.py` here), the smart GLB, H-Anim splats, SPZ and perception. This branch does not touch `src/x3dnv/splats.py` or splat cases beyond the original `splats-three`.
- **Shared files** that both lines may edit: README.md, ATLAS.md, QUESTS.md. Rebase on whichever merges first.
