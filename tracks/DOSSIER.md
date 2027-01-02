# X3D x NVIDIA: eight R&D legwork dossiers

Prepared 28 Dec 2026 for HagopJay. Scope: legwork only, no builds. Every claim carries a grade: **C** (Confirmed: I read the source or ran a command), **L** (Likely: secondary source or reasoned), **S** (Suspected: not verified, needs a gate). Where a number comes from a vendor page I say so.

## 0. Verdict in one screen

| # | Project | Claim holds? | Biggest unknown | Wave |
|---|---|---|---|---|
| 1 | Radio coverage (Sionna RT) | Yes, Blender to Mitsuba XML is the standard path | Is the radio-map solver differentiable w.r.t. transmitter pose in Sionna RT 2.x? (S) | 1 |
| 8 | Hear the building | Half. The paper convolves a *given* impulse response; it does not simulate the room | Who generates the impulse response; does X_ITE implement the X3D 4 Sound nodes? (S) | 1 |
| 7 | Designed proteins (BoltzGen) | Yes: 6 of 9 novel targets, MIT licence | None for a viewer of *published* designs | 1 |
| 2 | Wind tunnel (DoMINO) | Mostly. Model is RANS-trained; interactive latency unverified | Does drag move correctly under roofline edits, and how fast is one inference? (S) | 2 |
| 3 | Room to robot ground (COLMAP, 3DGUT, Isaac Sim) | Yes, official NVIDIA workflow | Metric scale, collision mesh; "hours" is not in the source (S) | 2 |
| 5 | Local weather (Earth-2) | Partly. Nowcasting is trained on GOES over CONUS at kilometre scale | One valley is a handful of pixels without downscaling (L) | 2 |
| 4 | Dance into a humanoid (SONIC) | Yes for 100% on 50 real motions; "from music" is not turnkey | Release status of the video/text/music generator (S) | 3 |
| 6 | Surgery rehearsals | Open-sourced July 2026; patient-scan rehearsal not shown in what I read | Clinical, privacy, regulatory framing (L) | 3 |

**Two facts about your own repos that change the plan.**

1. The repo is `hagopjay/x3d-blender-io` (hyphen). `x3d.blender_io` does not resolve for an unauthenticated clone. It is GPL-3.0, version 2.9.1, Blender 4.2 minimum (C). Code copied *into* it from a non-GPL-compatible source is a licence problem; tools it *calls* as separate processes are not.
2. I found **no G1 rig, no CFD run and no radio code** in x3d.loom, x3d_mcp, x3d-blender-io, x3d.demo or x3d.music. "Unitree" appears only in `x3d.physics/mujoco-bridge/src/data/lessons.ts` and two `x3d-mujoco-bridge` demo pages (C). So "we already have the G1 rigged in Blender", "the same robot that drives our car" and "our own wind run took 16 minutes a shape" are **S** from my side. They may live in a repo I cannot see. Point me at them and I will re-grade.

**The question that gates everything:** which GPU do you have? Projects 2, 3, 4 and 5 need CUDA hardware; the DoMINO NIM lists 40 GB as the minimum (C).

## 1. What already exists in your stack (reuse map)

All Confirmed by cloning at the HEADs listed.

- **x3d.loom** (6b001d4, 24 Dec 2026): Loom v1 (44 laws, ten-step loop, grades C/L/S, receipts, failure-mode numbering, `kit/loom` witnesses). Relevant folders: `x3d.physics` (MuJoCo bridge, URDF bridge held to MuJoCo to 1e-15 m, Rapier, PhysX, Forge), `x3d.geo` (Cesium leg), `x3d.mol`, `x3d.compute`, `x3d.roam`, `x3d.anim`, `x3d.springbone`. Read first: `SCIENCE-PLAYBOOK.md` (nine witness patterns, units, controls that must fail), `LEARNINGS-atlas-bridge*.md` (splats and Blender with real numbers), `LEARNINGS-flywheel-turn-3/4.md` (OpenUSD, Omniverse Asset Validator and SimReady rules mapped onto X3D; Newton 1.8 as a second physics check), `LEARNINGS-dance.md`, `LEARNINGS-springbone.md`, `LEARNINGS-medical-provenance.md`.
- **x3d_mcp** (422ae50, 19 Dec 2026): 38 tools; XSD, semantic and Schematron validation; `splats.py`, `simready_checks.py`, `usd_checks.py`, `mujoco_bridge/`, `claims.py`, `scene_evidence.py`. New field and receipt tools should copy the idiom in `claims.py` and `scene_evidence.py` (not yet read; first task).
- **x3d-blender-io** (2.9.1): X3D 4.0 export with PhysicalMaterial, ColorRGBA from the active colour attribute, animation sampling, HAnim, and an X3D 4.1 draft `GaussianSplats` option that X_ITE 16.4.3 renders, including a 500,000-splat scene (README).
- **x3d.music** (355af58): score-true generator pipeline, audio renderer, witnesses, GitHub Pages. Your nearest audio witness stack.
- **Blender bake-stage recipe** (Loom skill): per-corner colour carries baked values, unlit, sRGB curve applied in Python; channels above 1 fail the XSD; ROUTEs after their nodes; a black frame is retaken, never scored; a receipt beside every asset (Blender version, exporter commit, script and file sha256). Radio dBm, surface pressure and precipitation can all reuse this.

## 2. Shared architecture: the Field Layer

Projects 1, 2 and 5 produce a scalar or vector field on geometry. Build one contract and three producers, not three viewers.

**Contract (proposal):**

1. A producer runs outside the browser (Python, GPU) and writes `field.json` plus a binary: values, units, grid or mesh id, timestamps, solver name and version, model hash, input hash, seed.
2. A generator (Python, never hand-edited) turns it into X3D: a mesh with `Color`/`ColorRGBA` per face corner, an `ElevationGrid` with `Color`, or a `PixelTexture`/`ImageTexture` for rasters; time series through `TimeSensor` plus interpolators; ROUTEs after their nodes.
3. The colour map is declared in `Metadata` (name, min, max, units, transform) so a witness can invert pixel to value. Clamp explicitly: the Earth export failed the XSD at channel values 1.0059 and 1.0511.
4. A receipt beside the asset. Gate: XSD plus semantic, then X_ITE with the console open.
5. **Round-trip witness:** read colours back from the exported X3D, invert the colour map, compare with the solver output. The pass bound is the quantisation error you derive from the colour depth, not an eyeballed number.

**Candidate x3d_mcp tools** (names are proposals): `attach_field`, `field_colormap_check`, `field_roundtrip_witness`, `bake_receipt`.

**Proposed folders in x3d.loom:** `x3d.rf`, `x3d.aero`, `x3d.recon`, `x3d.humanoid`, `x3d.wx`, `x3d.surg`, `x3d.acoustic`, plus a `x3d.fold` extension of x3d.mol.

## 3. Licence and access matrix

| Component | Licence / terms | Grade | Note |
|---|---|---|---|
| Sionna RT | Apache 2.0 (stated in the Sionna RT paper) | L | Confirm in the 2.0.1 repo before vendoring |
| Mitsuba-Blender add-on | not read | S | Needed for the XML exporter |
| Blender-Sionna-Bridge (third party) | GPL-3.0-or-later, validated on Blender 5.2.2 LTS | C | Prior art; study, do not copy into non-GPL code |
| DoMINO NIM | NVIDIA NIM terms; model about 52 MB | C (size), S (terms) | Read the NIM licence page |
| DrivAerML dataset | CC-BY-SA | C | Share-alike on derived data |
| 3DGRUT | not read | S | nv-tlabs/3dgrut |
| SONIC weights | NVIDIA Open Model License (commercial use with attribution, Trustworthy AI terms) | C | Code is dual-licensed; see repo LICENSE |
| Earth-2 models | not read | S | Check each Hugging Face card |
| Medical Physics Sim | Apache 2.0 code; weights under NVIDIA Open Model License | L | Secondary report; confirm on the repo |
| BoltzGen | MIT, including weights, code and all designs | C | Paper and project page agree |

## 4. Project dossiers

### Project 1. Radio coverage you can walk through (Sionna RT)

**Confirmed (C).** Sionna RT is an open, hardware-accelerated, differentiable ray tracer for radio propagation, built on Mitsuba 3. It loads Mitsuba XML, and scenes are made in Blender with the Mitsuba-Blender add-on (NVIDIA tutorial). A July 2026 IEEE 802.11 contribution re-implemented a Wireless InSite urban-canyon scenario in **Sionna RT 2.0.1** with `RadioMapSolver`, via Blender to Mitsuba XML, and reports validation against the commercial tool. SceneBaker (arXiv 2608.04546) describes a programmatic OSM-to-Sionna pipeline and notes that the Blender route needs post-export repair.

**Prior art (C).** `peagothedreamer/Blender-Sionna-Bridge` exports visible meshes, sites and EM properties to Mitsuba XML, PLY and JSON, runs the solver in a separate process and draws the strongest path back into Blender. GPL-3.0. It validates the architecture and shows pitfalls: materials need ITU names, thickness is in metres, `scene.xml` must stay beside `meshes/`.

**The unknown that decides the pitch (S).** "Ask where to put an antenna" needs the gradient of a coverage objective with respect to transmitter position. The paper says Sionna RT is differentiable. I did not verify that `RadioMapSolver` gradients with respect to transmitter pose work in 2.0.1. **Gate 0:** a 20-line notebook that computes a radio map, back-propagates a mean-dBm objective, and compares the gradient with a finite difference on the transmitter x coordinate.

**Design.**
- One `.blend` is the source of truth. Mitsuba-Blender feeds the solver; x3d-blender-io feeds the viewer. Material names are the join key and stay in X3D `Metadata`, so the viewer can show why a wall attenuates.
- Radio map: a regular grid at receiver height, in dBm, mapped to an `ElevationGrid` or plane texture. Strongest paths as `IndexedLineSet`.
- Optimisation: gradient descent on transmitter position, trajectory exported as a `PositionInterpolator`, so the antenna visibly walks to its optimum.

**Witnesses (SCIENCE-PLAYBOOK patterns).**
1. *Exact reference:* free-space path loss against Friis for an empty scene, with a tolerance derived from solver sampling.
2. *Metamorphic:* translate the whole scene; the map must translate with it.
3. *Control that must fail:* swap concrete for vacuum and the shadow behind the wall must vanish; an unknown material name must make strict export refuse.
4. *Display chain:* the colour-map inversion from section 2.
5. *Determinism:* fixed seed, same hash twice on one host.

**Risks.** A GPU is probably needed for useful speed (S; I did not check the CPU Mitsuba variant). ITU material models are frequency-limited, so record carrier frequency in the receipt. A simulated map is not a site survey.

**First tasks.** (a) Gate 0 gradient test. (b) Export Sionna's `simple_street_canyon` both ways and diff the geometry. (c) Write `x3d.rf/build_map.py`.

### Project 2. A wind tunnel that answers while you drag (DoMINO)

**Confirmed (C).** DoMINO learns local geometry encodings from a **point cloud** and predicts PDE solutions on points with stencils, for surface and volume fields (NIM overview, updated 5 Jun 2026). The PhysicsNeMo example reports **drag R-squared 0.983 (surface only) and 0.975 (combined)** on DrivAerML: 500 parametrically morphed DrivAer notchbacks, CC-BY-SA. Training takes a couple of days on one H100 node, or just over 4 hours on eight H100s.

**Constraints from the NIM docs (C).**
- Input is a **single combined STL** (separate body, wheels and spoiler files must be merged). A known SDF issue limits STLs to roughly 3 to 20 million cells depending on GPU memory.
- Best accuracy for inlet speed **20 to 50 m/s**; higher STL resolution gives higher accuracy.
- Outputs in the quickstart: surface coordinates, surface pressure, wall shear stress, drag force, lift force, bounding box.
- Optimised on H100 80 GB, A100 40/80 GB, L40S 48 GB and RTX PRO 6000 Blackwell 96 GB (FP32). Unoptimised: any x86 NVIDIA GPU with compute capability 7.5 or higher and 40 GB. ARM unsupported. 64 GB disk.
- **The NIM is trained on RANS data and intended to give RANS-like predictions; NVIDIA says comparing it directly with LES datasets such as DrivAerML is not appropriate.** Reconcile this with your "16 minutes a shape" run: if that was LES or a different RANS setup, absolute drag will not match and only *deltas* are meaningful.

**Not verified (S).** "Fast enough to push the roofline in Blender and watch drag move." I did not read the NIM performance page, so I have no inference latency. Absolute drag from a surrogate is the wrong headline. The useful question is whether it gets the **sign and rank of a design change** right.

**Design.**
- Blender edits the body; Python merges meshes, triangulates, exports STL, posts to the NIM, receives surface pressure and force.
- Viewer: surface pressure as per-corner colour on the *same* mesh (index-aligned with the STL, so the witness is exact), plus a drag number with an uncertainty note. Streamlines only if volume fields turn out to be exposed (S).
- Interaction: a Blender edit is a committed change followed by a round trip. Do not claim "while you drag" until the measured round trip meets a latency budget you set.

**Witnesses.**
1. *Delta fidelity:* N roofline morphs, your own CFD for each, sign agreement and Spearman rank of the drag change.
2. *Out-of-distribution guard:* a brick must trip a warning, not return a confident number.
3. *Units:* a 1000x-scaled copy of the same car must fail loudly (metres vs millimetres is a classic silent failure).
4. *Latency:* p50 and p95 over 100 calls, cold and warm, host and GPU in the receipt.

**First tasks.** Pull the NIM quickstart, run the DrivAerML STL it points to, record latency, then run Witness 1 on 10 morphs of your own car.

### Project 3. Your room as a robot training ground (COLMAP, 3DGUT, Isaac Sim)

**Confirmed (C).** NVIDIA's documented route: capture, COLMAP (feature extraction, matching, mapper), 3DGUT training in `3dgrut` with `export_usdz.enabled=true`, then load in **Isaac Sim 5.0 or later**. The docs state the reconstructed scene is **visual geometry only with no collision**, so you add a ground plane and a proxy mesh, and they list wrong scale as a known problem fixed by manually scaling the scene root.

**Adjacent facts (C).** 3DGRUT has an `add_mesh_to_usdz` script with `--set_collision` for putting a collision mesh in the USDZ. A third-party project (NemoReconstruct) chains ffmpeg, COLMAP, 3DGRUT and a collision mesh. The USDZ is an Omniverse and Isaac Sim beta format extending `UsdVolVolume`, not plain USD, so general USD viewers will not draw it.

**"Hours, not weeks" (S).** The sources I read give no time. Measure capture, COLMAP, training and export on your hardware, with iteration count in the receipt.

**X3D leg.** Your fork writes the draft `GaussianSplats` node and X_ITE 16.4.3 renders it. The shareable version is trained PLY to `GaussianSplats` (positions, scales, orientations, opacities, SH coefficients) plus a separate collision mesh as an ordinary `IndexedFaceSet`, which MuJoCo or PhysX bridges can also consume. Your Atlas bridge notes (2,000,000 refined splats a median 37.8 mm from X3D solids) are a template for the splat-versus-geometry witness.

**Witnesses.**
1. *Metric scale:* a tape-measured object (a door height) within a tolerance set before the run.
2. *Collision versus visual:* drop a rigid sphere; it must rest on the floor mesh within a derived bound, and fall through when collision is removed (the control).
3. *Splat-to-mesh distance*, as in the Atlas bridge.
4. *Format round trip:* USDZ splat count equals X3D splat count.

**Risks.** Privacy: a room contains faces, documents and screens; scrub before publishing. 3DGRUT licence unverified (S). Monocular scale ambiguity is fundamental.

### Project 4. Dance into a humanoid (SONIC on a Unitree G1)

**Confirmed (C).** The SONIC paper (arXiv 2511.07820v2) trains a motion-tracking controller on 100M+ frames (700 hours) of mocap. On the **real G1, 50 diverse trajectories including dance, jumps and loco-manipulation, it succeeded on all 50 (100%), zero-shot.** Video, text and music control go through a separate multimodal generator (GENMO) that produces human motion which SONIC then tracks. Policy loop 50 Hz; planner under 5 ms on a laptop. (The paper quotes both 9k and 32,000 GPU hours for training; quote neither without a footnote.)

**Release status.** `NVlabs/GR00T-WholeBodyControl` releases training code, deployment framework, G1 checkpoints and a VR teleoperation stack (C). Two checkpoints (default; low-latency with about 80 ms lookahead) in `nvidia/GEAR-SONIC`, weights under the NVIDIA Open Model License (C). Supported inputs in the model card: SMPL pose, G1 motion reference, VR three-point (C). **I did not find GENMO listed as released, so "plain video, text or music" as a turnkey path is S.** Community work (a fine-tune that fixes a stock-policy fall at 5.06 s on a stomp-dance clip) is evidence both that the base is usable and that stock SONIC fails some fast dance moves.

**Reading "100%" honestly.** It is 50 trajectories, success means not falling and tracking within a threshold, and the same paper's VLA demo is 95% over 20 trials. Strong evidence, not a guarantee for your choreography.

**Design (sim first, robot optional).**
- Motion in: video to SMPL to G1 retarget, or an existing mocap clip.
- Run SONIC in MuJoCo or Isaac Lab; record joint angles at 50 Hz.
- Export to X3D as an HAnim humanoid with `HAnimMotion` or interpolators; `x3d.physics/urdf-bridge` and `LEARNINGS-dance.md` cover URDF-to-X3D and dancer physics checks.
- Rig: you need a G1 URDF or MJCF; I did not verify which public source is licence-compatible (S), and your Blender rig is not in the repos I can see.

**Witnesses.** Forward kinematics of the exported X3D versus MuJoCo link frames (you already do this to 1e-15 m for UR5 and Panda); fall detection as a gate; a deliberately infeasible motion must produce a fall (control). Physical-robot runs are out of scope for legwork and need an e-stop, tether and clear floor.

### Project 5. Weather on one machine (Earth-2)

**Confirmed (C).** On 26 Jan 2026 NVIDIA released Earth-2 open models: **Medium Range** (Atlas, up to 15 days, 70+ variables, global) and **Nowcasting** (StormScope, kilometre-scale, **0 to 6 hours**), via Earth2Studio, Hugging Face and GitHub. A data-assimilation model (HealDA) was announced for later in 2026. The released Nowcasting model is **trained on GOES imagery over the contiguous US**; NVIDIA says it could be trained for other regions with similar satellite coverage.

**Where the pitch overreaches.** "Point them at one valley" runs into resolution: a kilometre-scale model gives a valley a few to a few dozen pixels. It is useful as a regional nowcast draped on terrain, not as a valley-resolved forecast. The launch post lists downscaling among Earth-2 capabilities; check whether a released downscaling model covers your valley before promising valley detail (S). "Nobody is selling" is a market claim I did not test. The 6-hour limit and precipitation focus make this a storm viewer; the 15-day product is global and coarse.

**Design.** Nowcast rasters (precipitation or a reflectivity proxy) as a time-animated texture on a `GeoElevationGrid` terrain (x3d.geo Cesium leg), updated by a generator job, not live inference in the browser. Medium Range wind and temperature as per-vertex fields at coarse cells.

**Witnesses.** Hindcast a past storm against the observed GOES-derived field with a metric chosen before running (for example critical success index at fixed thresholds); the persistence baseline must be beaten or the claim is dropped; a known landmark must land on the right terrain vertex.

**First tasks.** Pick the valley, confirm CONUS coverage, pull one Earth2Studio nowcast, check GPU memory (not verified, S).

### Project 6. Surgery rehearsals (Medical Physics Simulation)

**Confirmed (C/L).** NVIDIA open-sourced its Medical Physics Simulation framework inside Isaac for Healthcare in late July 2026. It includes an Endoluminal Simulation Module (generally available) for catheter and guidewire navigation through vessels under simulated fluoroscopy; classical mechanics via Warp and Newton; and a generative model (Cosmos-H-Dreams) for soft-tissue and imaging effects. Reported speedup (an RL task from about 5 hours to under 2 minutes with 8,192 parallel environments) comes from news write-ups of the vendor announcement (L), as does the licence split of Apache 2.0 code and Open Model License weights (L).

**Not found.** Any statement that a patient's own scan becomes a practice run. The announcement describes generating anatomical digital twins and training robot policies; patient-specific rehearsal is your extrapolation (S), and it is where the legal and clinical risk concentrates.

**Recommendation: split the project.**
- **6a (do first):** an educational X3D viewer of the simulator's own public or synthetic anatomy and catheter motion, with provenance metadata (you have `LEARNINGS-medical-provenance.md`). No patient data, no clinical claim, a visible banner saying it is an educational simulation.
- **6b (defer):** anything ingesting a real scan needs de-identification, consent or IRB review, data-protection compliance, and a clear statement that it is not a medical device and not clinically validated. I would not start 6b without a clinician and a compliance owner. That is a boundary I am drawing, not a technical limit.

**Witnesses for 6a.** Watertightness and unit checks on the vessel mesh; catheter tip trajectory in X3D versus the simulator log; control: a rigid-wall catheter must not bend.

### Project 7. Designed proteins you can look at (BoltzGen)

**Confirmed (C).** BoltzGen is an all-atom generative model for binder design; training code, inference code, weights and all designs are **MIT licensed**. On a panel of nine novel targets (under 30% sequence similarity to anything with a known bound structure), testing **15 or fewer designs per target** gave nanomolar binders for **6 of 9 targets (66%)**, for both nanobodies and proteins. Best Kd values are single-digit nanomolar. The same preprint reports, on a separate set of 10 novel targets, 60% for nanobodies and 50% for proteins, so quote the 6 of 9 with its panel.

**Cost (L).** A third-party summary gives roughly 30 to 60 seconds per design for a few hundred residues and under 100 designs per GPU-hour.

**The cheap, strong version.** You do not need to run the model to build the explainer: the released designs are MIT. Start from published binder-target complexes in your `x3d.mol` stack (Blender scenes, animation witness): binding interface, residue contacts, confidence scores, the design specification. The value you add is the explanation layer, the weak spot you identified.

**Witnesses.** Atom count and coordinates round trip against the source structure; chain and residue labels preserved in `Metadata`; every AI-made element labelled (x3d.music rule 4); a confidence-colour legend matching the source scale.

**Boundary.** Visualising published designs against benign targets is fine. New design campaigns against pathogen- or toxin-related targets are a different conversation, and I would not build that pipeline.

### Project 8. A building you hear before it is built (GPU auralization)

**Confirmed (C).** arXiv 2509.04390v2 presents a real-time multichannel *loudspeaker-based* auralization system using GPU-accelerated uniform partitioned convolution with feedback cancellation, in Python 3.13, aimed at concert halls and historic worship spaces. An independent review notes that "real-time" means mean per-block processing time stayed under buffer latency over 10,000 random filter trials, **not** a continuous audio-device loop (L).

**What that means for the pitch.** The paper solves convolution speed for a *given* impulse response. It does not compute the impulse response from a building model. "Hear it before it is built" needs a second stage that does: geometric acoustics, a wave solver, or measured responses (S; not researched). pyroomacoustics is a common open Python option (L; not verified here).

**The X3D side is better than the GPU story.** The X3D 4 working-draft Sound component lists `AudioBufferSource`, `Convolver`, `BiquadFilter`, `ListenerPoint`, `SpatialSound` and others modelled on the Web Audio API (C, ISO/IEC 19775-1 v4 WD2). Browsers implement `ConvolverNode` natively, so a single-listener stereo or binaural room may not need a GPU at all; the GPU matters for many channels or very long responses. **Whether X_ITE implements those nodes is unverified (S) and is the first gate.**

**Design.** Blender room, impulse response generated offline per source and listener position, stored as WAV, played through `Convolver` in the X3D scene, with a `ProximitySensor` swapping responses between rooms. Reuse the x3d.music audio renderer and its witnesses.

**Witnesses.** T60 derived from the impulse response against the Sabine estimate for a simple box room, with a tolerance from the solver's own sampling error; a control with absorbent material that must shorten T60; a sample-rate match check (the Web Audio convolver needs equal rates); latency measured on a real audio output, since the paper's evidence skipped that.

## 5. Recommended order

- **Wave 1 (no exotic hardware, existing infrastructure):** Project 1 gates first because it establishes the Field Layer; Project 7 as a viewer of published designs; Project 8 as a spike with a Sabine box room.
- **Wave 2 (needs a CUDA GPU, 40 GB or more for some):** Project 2 (DoMINO), Project 3 (splats), Project 5 (Earth-2).
- **Wave 3:** Project 4 needs a rig and, for hardware, a robot and safety setup; Project 6 is 6a only until a clinical and compliance partner exists.

## 6. Immediate task list (agent-ready, ordered)

1. Read `x3d_mcp/src/x3d_mcp/tools/claims.py` and `scene_evidence.py`; write `FIELD-LAYER.md` from section 2.
2. Project 1 Gate 0: Sionna RT 2.x radio-map gradient versus finite difference; commit the notebook and receipt.
3. Project 8 gate: does X_ITE draw `Convolver` and `ListenerPoint`? A 30-line scene and a console capture.
4. Project 7: pick one published binder complex, build the `x3d.mol` scene, run the round-trip witness.
5. Project 2: obtain the NIM, record latency, run the delta-fidelity witness on 10 roofline morphs.
6. Project 3: one phone capture of a small object (not a room, for privacy and speed); measure total time and scale error.
7. Resolve the open questions in section 7 with the owner.

## 7. Open questions

- Which GPU, and how much memory? (Gates 2, 3, 4, 5.)
- Where are the G1 Blender rig and the 16-minute CFD run? A link or path, and I will fold them in and re-grade.
- Is `x3d-blender-io`'s GPL-3.0 acceptable for new exporters, or should solver glue live in a separate repo that only exchanges files?
- Is Project 6 meant for education, or for anything involving real patients?

## 8. Sources

NVIDIA Sionna RT tutorial and the Sionna RT paper (arXiv 2303.11103); IEEE 802.11-26/1333 and 1427 contributions (July 2026); SceneBaker (arXiv 2608.04546); peagothedreamer/Blender-Sionna-Bridge; NVIDIA DoMINO-Automotive-Aero NIM overview, support matrix, quickstart and usability guide; PhysicsNeMo DoMINO example README; NVIDIA developer blog and NuRec docs on COLMAP plus 3DGUT to Isaac Sim; nv-tlabs/3dgrut; SONIC paper (arXiv 2511.07820v2) and the NVlabs/GR00T-WholeBodyControl model card; Earth-2 launch coverage and Hugging Face blog (26 Jan 2026); NVIDIA developer blog on medical physics simulation (28 Jul 2026) and press coverage (23 Jul 2026); BoltzGen paper (bioRxiv 2025.11.20.689494) and project page; arXiv 2509.04390 and an independent review; X3D v4 draft Sound component (web3d.org). Repos read: hagopjay/x3d.loom, x3d_mcp, x3d-blender-io, x3d.demo, x3d.music.
