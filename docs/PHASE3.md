# X3D ⇄ OpenUSD: where Phases 1–2 ended, and Phase 3

*2 Dec 2026. Closes the research line started in `docs/PHASE1.md` and `docs/STRATEGY-PHASE2.md` (PR #6).
Each number below names its receipt. Status words: **verified** (a receipt or a test shows it), **inferred** (reasoned from verified facts), **not checked**.*

## 1. Final state

| | Phase 1 (1 Dec) | End of Phase 2 (2 Dec) | Source |
|---|---|---|---|
| Conformance cases | 14 | **31** (scene 5, physics 8, splats 1, behaviour 11, instancing 2, lights 1, hanim 1, proto 2) | `conformance/cases.json` |
| Reference result | 13 / 13, 1 probe lost | **29 / 29 pass, 2 probes lost** (DoubleAxisHingeJoint, TouchSensor ROUTE) | `receipts/usdconf-20261202-reference.json` |
| X3D nodes measured | 21 | **36** of 266 (4.1 CD); 9 specified, 5 lost, 4 later | `docs/X3D-USD-MAPPING.md` (generated) |
| Tests | 49 | **64**, each new lane with a negative control that must fail | `tests/` |
| ROUTEs bakeable into USD | — | **76.0 %** (10,272 of 13,520), **73.0 %** without the 5 largest files | `receipts/behaviour-corpus-20261202b.json` |

The census moved as each step landed (same 828 files, verified):

| Step | Baked share |
|---|---|
| Position/Orientation → Transform | 49.6 % |
| + Color/Scalar → UsdShade materials | 66.0 % |
| + Boolean/IntegerSequencer, Switch → visibility | 71.4 % |
| + HAnimJoint → UsdSkel, Scalar/Color → light, PROTO expansion | **76.0 %** |

What is left of the 13,520 ROUTEs (receipt `…20261202b`):

| Class | ROUTEs | Share | Who can carry it |
|---|---|---|---|
| Physics wiring | 1,644 | 12.2 % | UsdPhysics holds the state; a simulator makes the events |
| **Interaction** (sensors, event logic, followers, clock control, scripts, other) | **1,061** | **7.8 %** | nothing in core USD: the **AOUSD CMI gap** |
| Keyframe-next | 543 | 4.0 % | USD time samples, not baked yet. Top patterns: ComposedShader uniforms (42), Coordinate­Interpolator → points (63), interpolator chains (18), 2D interpolators |

Notes on the last step:
- The ROUTE total fell by one (13,521 → 13,520) because PROTO bodies are now counted once per instance, not once per declaration.
- Over the corpus, PROTO expansion ran with no errors: 1,291 instances in 5 files, and 8 ExternProtoDeclare named as lost. It also reached 25 humanoids and 1,073 lights.
- That run is `pre()` only, not full conversion. The loom scene lane still refuses most primitives (Box, Sphere, IndexedFaceSet), so whole-scene conversion of the corpus is **not checked**.

## 2. What the three closing steps built (2 Dec)

**Lights.** These are the *lights* lane and the case `behaviour-scalar-light-intensity`.

| X3D | USD |
|---|---|
| DirectionalLight | `DistantLight` |
| PointLight | `SphereLight` with treatAsPoint |
| SpotLight | `SphereLight` + `ShapingAPI`, cone angle = cutOffAngle |

- `direction` becomes a rotation of the light's −Z, and `location` a translation.
- intensity and color are written as given. Both are unit-free multipliers, and UsdLux adds exposure (default 0).
- ScalarInterpolator → `inputs:intensity`, and ColorInterpolator → `inputs:color` (HSV).
- ambientIntensity, attenuation, radius, beamWidth and global have no UsdLux input. They are kept as `x3d:light:*` attributes.
- Negative control: a static light must fail.
- **Not checked:** how bright a rendered USD light looks next to X3D. "Intensity 1 in both" is a convention, not a calibration.

**H-Anim → UsdSkel.** This is the *hanim* lane.
- An HAnimHumanoid becomes a `SkelRoot` holding a `Skeleton` and a `SkelAnimation`.
- Each joint sits at its X3D `center`. With that choice the pivot cancels into a translation: `local = T(translation + center − parent centre) · R · S`.
- Each segment's meshes are bound rigidly (one joint index, weight 1).
- The case grades the **skinned** result through `UsdSkel.BakeSkinning`, so a translator that writes plain animated Xforms passes as well.
- Negative control: rotating about the origin instead of the shoulder must fail.
- Skin weights (skinCoord), sites and displacers are reported lost. The architecture thread confirmed on 2 Dec that S6 D3 has no USD or UsdSkel work: it is rigid per bone (one splat cloud per limb), judged in X_ITE and x3d.wgpu only. Rigid-only here matches it, and skinning is Phase 3 D5.
- **Not checked:** the stage shown in usdview or Omniverse. The evidence is the BakeSkinning maths only.

**PROTO.** This is `src/x3dnv/protos.py`.
- Each ProtoInstance is expanded with x3d.wgpu's rules from `crates/x3d-scene/src/proto.rs`:
  - a per-instance DEF prefix;
  - IS takes the fieldValue, else the default;
  - interface ROUTEs are rewritten;
  - later roots are hidden.
- So the browser engine and the USD path read a PROTO the same way.
- Each instance root keeps `x3d_ProtoInstance` and its fieldValues as `x3d:meta` attributes.
- Negative control: a writer that ignores fieldValues must fail.
- **Not done:** USD class prims with per-instance overrides (Phase 3, D2).

## 3. Answers the research set out to find

1. **The "≈35 new X3D nodes for USD alignment" claim has no findable source** (`work/nvidia-assessment/REPORT.md`). What the sources do support:
   - X3D 4.1 CD adds 7 nodes over 4.0.
   - The 38 SimReady/Omniverse feature rules come to about 3 nodes plus 3 fields (`docs/X3D-USD-GAPS.md`).
2. **Strategy: be the yardstick, not a second translator.** UND DREAM Lab (Ellingworth, Bergstrom, Brutzman) is building the C++ plugin for the AOUSD/Adobe file-format plugins. `usdconf --cmd` can grade it unchanged, and that is verified with external-tool and empty-stage controls.
3. **Behaviour is the wedge.**
   - Three ROUTEs in four (76 %) are a function of time, and USD carries them today.
   - The genuine standards gap is narrow and named: 1,061 interaction ROUTEs. Their patterns are tabled in `docs/BEHAVIOUR-CMI-GAPS.md`.
   - That table is the input AOUSD CMI needs.
   - Bias: the corpus is this project's own, mostly auto-playing demos. Treat 7.8 % as a floor.

## 4. Phase 3: from yardstick to standard input

**Goal.** By the end of Phase 3, a translator built by someone else is graded by this pack, and the CMI gap list stands on an unbiased sample. Translator-neutral grading stays the rule: assertions read USD facts only.

| # | Deliverable | Done when | Needs | Gate |
|---|---|---|---|---|
| D1 | **Unbiased census**: sample the Web3D example archive (4,000+ scenes) | receipt over ≥ 1,000 archive files; interaction share with a 95 % interval; gap table re-generated | download (~GBs) | owner's yes (download) |
| D2 | **PROTO as USD classes**: each ProtoDeclare a `class` prim of its default expansion; each instance a reference to it, with IS-bound fields as overrides and instanceable when it has none | `proto-instances` still passes; new case: 100 identical instances share one prototype (`Usd.Stage.GetPrototypes()` = 1) | — | — |
| D3 | **Keyframe tail**: CoordinateInterpolator → `points`, NormalInterpolator → `normals`, interpolator chains, 2D interpolators → texture transform | keyframe-next < 1 %; one case per target with a negative control | — | — |
| D4 | **Light calibration**: one X3D scene and its USD rendered side by side, X_ITE against Storm/RTX, luminance compared | a measured ratio per light type; mapping rows cite it | Rosetta referee (`tools/rosetta_check.py`); RTX needs a GPU host | GPU host |
| D5 | **Skinned H-Anim**: skinCoord weights → `jointIndices`/`jointWeights` per vertex | a skinned case with a rigid-binding control that must fail | a skinned fixture; the D3 figure `splat-hanim/figure-segments.x3d` (11 joints, rigid) can be copied in as a second rigid case | owner's yes to copy it |
| D6 | **Grade an outside translator**: run the pack against the DREAM Lab plugin (or any second translator) and publish the receipt | a receipt with that translator's name and commit | their build, or a public release | owner's yes to send the outreach draft (`work/nvidia-phase1/dream-lab-draft.md`) |
| D7 | **Interaction, for real**: author OmniGraph action graphs for the top 3 CMI patterns (TouchSensor → BooleanFilter, ProximitySensor → TimeSensor.startTime, Transform.visible) | `behaviour-probe-touch-route` flips from lost to carried in Kit | Kit 110 on a GPU host | owner's yes |
| D8 | **NVIDIA's own grade**: Omniverse Asset Validator on every reference output | validator receipt per case; failures mapped to `X3D-USD-GAPS.md` rows | validator install | owner's yes (install) |

### Progress (4 Dec)

**D2 done.**
- Each PROTO is also written as a `class` prim, `/X3DProtos/<Name>`, holding its first expansion with the per-instance DEF prefix removed.
- Each instance keeps only its root prim, a reference to that class, and the opinions that differ from it.
- When every difference is on the instance's root prim, the instance is also marked instanceable. In case `proto-shared`, 3 instances that differ only by `offset` share **one** USD prototype.
- In `proto-instances`, a colour bound below the root keeps the reference but cannot be instanced.
- Bodies with SFNode field values, internal references or paths into themselves stay expanded.

**D3 mostly done.**
- CoordinateInterpolator → mesh `points` samples.
- ScalarInterpolator → `set_fraction` of another interpolator, composed as a time remap (ease curves). Its negative control is a writer that ignores the ease.
- Census: **77.0 % baked** (10,408 of 13,520; 74.3 % without the 5 largest files). Keyframe-next is 3.0 % (`receipts/behaviour-corpus-20261204.json`).
- The "< 1 %" target is **not met**. What is left is mostly:
  - ComposedShader uniforms (≈ 74). These need a shader target in USD, not UsdPreviewSurface.
  - CoordinateInterpolator2D → TextureCoordinate (≈ 33). This waits on the loom lane writing UVs.
  - Position/Orientation into non-Transform targets.
- Those move into D3b, below D6 in priority.

**Pack:** 34 cases; the reference passes 32 / 32 with 2 probes lost, and 67 tests pass (`receipts/usdconf-20261204-reference.json`).

### D1 result (4 Dec): the Web3D archive reverses the picture

**Sample.**
- Downloaded with the owner's yes: `X3dExamplesX3dForWebAuthors.zip` (204 MB) and `X3dExamplesBasic.zip` (537 MB), sha256 in the receipt.
- They hold 1,017 unique `.x3d` scenes. 307 of them have ROUTEs, 4,044 ROUTEs in all.
- Receipt: `receipts/behaviour-corpus-web3d-20261204.json`. Tables: `docs/BEHAVIOUR-CMI-GAPS-WEB3D.md`.
- 95 % intervals are a file-level bootstrap (2,000 resamples, seed 1). They are verified from the receipt.

| Share of ROUTEs | Own demos (13,520) | Web3D archive (4,044) | 95 % interval (archive) |
|---|---|---|---|
| Baked today | 77.0 % | **33.5 %** | 25.2–43.7 % |
| Baked + keyframe-next | 80.0 % | 38.8 % | 29.6–50.0 % |
| **Interaction** (script, sensor, event logic, clock, follower, other) | 7.8 % | **60.4 %** | 48.9–69.3 % |
| of which **Script** | 0.2 % | **41.1 %** | 28.6–52.9 % |
| Physics wiring | 12.2 % | 0.8 % | — |

- 208 of the 307 archive files with ROUTEs have at least one interaction ROUTE.
- Leaving out the 5 largest files (1,455 ROUTEs: a keyboard, three Follower demos, a timeline), baked is 44.5 %.
- Web Authors alone is 60.8 % baked; Basic leans on Scripts.

**What it changes.**
1. **"Three in four ROUTEs are a function of time" was a property of this project's demos, not of X3D.** In authored X3D content, about a third bake and **most behaviour is interaction**. The earlier floor warning was right, and the gap is about 8× larger.
2. **Script is the single biggest gap** (41 % of ROUTEs). Top patterns:
   - Script → Material colours;
   - Script → Coordinate.point;
   - Script → Switch.whichChoice.
3. **Sensors come next** (13 %). Top patterns:
   - TouchSensor.touchTime → TimeSensor.startTime / AudioClip.startTime;
   - PlaneSensor → Transform.translation;
   - TouchSensor.isActive → BooleanFilter.
4. **The AOUSD CMI case gets stronger, not weaker.** Core USD cannot carry most authored X3D behaviour, so a standard event model has to cover sensors plus scripted logic. Two consequences:
   - **D7** (OmniGraph for the top sensor patterns) rises in value.
   - A new item, **D9: Script**, has two options to study, neither built:
     - (a) bake Script outputs that turn out to be functions of time alone, by running the script headless over one cycle;
     - (b) carry the script as code: the architecture thread's Wasm Script (x3d.wgpu S1) into an OmniGraph script node.

**Node coverage, weighted by use** (new in the census):
- 187 node types are used 59,057 times. **75.6 % of those uses have a row** in `spec/mapping.json` (measured or specified).
- 19.5 % have none, 4.0 % are "out of Phase 1", and 0.9 % are lost.
- The most used types with no row point to the next rows. Each has a USD target:

| X3D node types | Uses | USD target |
|---|---|---|
| Text + FontStyle | 2,685 | no core USD text: the CMI/annotation question |
| Anchor | 1,093 | an interaction gap |
| NURBS | 962 + 159 | `NurbsCurves` / `NurbsPatch` |
| Normal | 921 | `Mesh.normals` |
| IndexedLineSet | 814 | `BasisCurves` linear |
| Geo nodes | 1,080 | Cesium for Omniverse |
| Background | 388 | `DomeLight` / sky |

  This is **D10: the row backlog by use**, CPU only.

**Not checked:**
- The other four archives: ConformanceNist, Advanced Modeling, HumanoidAnimation (896 MB) and Savage (1.92 GB). Those need another download yes.
- The census counts ROUTEs and node types. Whole-scene conversion is not attempted.

### D9 study (4 Dec): how much Script could be baked

`tools/script_census.py` classes every Script in the archive sample by where its inputs come from (receipt `receipts/script-census-web3d-20261204.json`). The analysis is static.

| Class | Scripts | Output ROUTEs | Meaning |
|---|---|---|---|
| init-only | 391 | 689 | no input ROUTEs: the outputs are set once and could be baked as static values |
| time-only | 29 | 107 | every input traces back to a TimeSensor: a headless run over one cycle bakes them |
| dynamic | 17 | 14 | time-driven, but the code calls Browser / createX3D / addRoute / random |
| interactive | 167 | 534 | at least one input comes from a sensor or is untraceable: needs the code at run time |

- **The ROUTE counts are concentrated.** 3 Follower demos hold 606 of the 689 init-only output ROUTEs.
- Leaving those 3 files out, headless baking (option (a)) would recover about **a quarter** of Script outputs: 190 of 738.
- By files, interactive Scripts are in 87 files, init-only in 48 and time-only in 20.
- **Conclusion: Script mostly needs option (b), carrying the code.** Option (a) is a cheap add-on, not the answer.

### D10 started (4 Dec): rows by use

| X3D | USD | Lane | Negative control |
|---|---|---|---|
| IndexedLineSet | `BasisCurves`, linear; runs split at −1 | geometry | writing both runs as one polyline must fail |
| Normal (in IndexedTriangleSet) | `Mesh.normals`, vertex or uniform | geometry | — |

- **IndexedLineSet:** X3D lines have no width, so widths are set to 0.01 and the case allows a 0.02 bbox tolerance.
- **Background stays a hint, on purpose.** A `DomeLight` shows the sky but also lights the scene, which X3D Background never does. Choosing between camera-only visibility and a render-settings colour needs the GPU-batch render (D4).
- **Pack:** 36 cases; the reference passes 34 / 34 with 2 probes lost, and 68 tests pass. 39 node types are measured.
- **Coverage by use:** the archive sample rose from 75.6 % to **78.5 %**, and the own corpus is 87.7 %.
- **Still unmapped, by use:** Text/FontStyle, Anchor, NURBS, the Geo nodes, NavigationInfo, Script, TextureCoordinate, Color.

**Order agreed with the coordinating session (4 Dec):**
1. **D1 first.** Its counts re-weight every later step. It also adds a node-frequency table, so that mapping coverage can be stated as "share of node *uses* in real scenes", not just "36 of 266 node types".
2. **D6 second.** Outreach replies take time, and the grade means more once the census is in.
3. **The GPU batch (D4, D7, D8) last**, unless a local GPU is available, in which case it can move up.

Each step still needs the owner's own yes.

**D1 source** (checked 4 Dec with HEAD requests on web3d.org; the zips hold every encoding plus images, and only `.x3d` is read):

| Archive | File | Size | Last modified |
|---|---|---|---|
| X3D for Web Authors | `X3dExamplesX3dForWebAuthors.zip` | 204 MB | 4 Jul 2025 |
| Basic | `X3dExamplesBasic.zip` | 537 MB | 30 Jul 2026 |
| ConformanceNist | `X3dExamplesConformanceNist.zip` | 383 MB | 20 Apr 2026 |
| X3D for Advanced Modeling | `X3dExamplesX3dForAdvancedModeling.zip` | 574 MB | 3 Sep 2025 |
| HumanoidAnimation | `X3dExamplesHumanoidAnimation.zip` | 896 MB | 26 Nov 2026 |
| Savage | `X3dExamplesSavage.zip` | 1.92 GB | 30 Aug 2025 |
| Vrml2.0Sourcebook | (404 on 4 Dec) | — | — |

All files are under `https://www.web3d.org/x3d/content/examples/`.

- **Proposed first sample: Web Authors + Basic** (0.74 GB). These are general authoring examples, and the least skewed of the six. ConformanceNist is one node per scene by design, so it is counted separately.
- All six come to 4.5 GB.
- Unpack into `~/Projects/x3d/work/web3d-archive/<archive>/` (not in this repo), and run the census with `python -I`.

**Order (original reasoning).**
1. D2 and D3 first: CPU only, no gates, and they finish the converter.
2. D1 next, since it re-weights everything else.
3. D6 is the strategic one: the moment the yardstick grades someone else.
4. D4, D7 and D8 share a GPU host, so batch them.

**Out of scope for Phase 3:**
- Splats: S6, architecture thread.
- Nsight/Warp observatories.
- A second MCP server.
- The NIM self-healing loop beyond its last hop (that needs the key holder, `docs/handoff-keyed-agent.md`).

## 5. Not checked, all phases

- No output was opened in usdview, Omniverse or Isaac. Every claim rests on pxr reads, BakeSkinning and BBoxCache.
- Colour space: colours are written raw, and X3D 4.0 declares none.
- Light brightness parity (D4).
- Whole-scene conversion of the corpus: the census is ROUTE-only.
- The DREAM Lab plugin's actual output (D6).
