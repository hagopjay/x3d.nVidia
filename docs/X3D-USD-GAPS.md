# What X3D would need for NVIDIA's USD rulebooks: the gap ledger

*1 Dec 2026. Source of the 38 rules: x3d_mcp `docs/USD-VALIDATION-PARITY.md` at `80062f3` (27 Nov 2026), the "USD or Omniverse feature X3D 4.0 does not have" rows. The rulebooks are pinned there: usd-core 0.26.11, omniverse-asset-validator 1.18.0, NVIDIA/simready-foundation `c3bd1d8`. Node universe: `spec/x3d-node-index.json`.*

## Headline

- **"35 new nodes" has no source we could find.** See the assessment report of 1 Dec 2026. The searches covered the public x3d-public list (2025–2026), web3d.org, the Web3D 2026 USD talk, the 4.1 CD front matter and GitHub. They did not cover the members-only wiki, members-only mailing lists, AOUSD channels or private conversations.
- **X3D 4.1 adds 7 nodes over 4.0** (259 → 266, node indexes fetched 1 Dec 2026): EnvironmentLight, FontLibrary, GaussianSplats, HAnimPose, InlineGeometry, RenderedTexture, Tangent.
- **NVIDIA's three USD rulebooks need 38 rules' worth of features that X3D 4.0 lacks.** The rows below group them into **7 areas**. Read as candidate additions, they need **about 3 new nodes, about 3 new fields, and conventions for the rest**. That is far short of 35 (inferred: the "kind" column is our judgement, not a Web3D decision).
- **This lens is narrow.** It covers what USD *validators* check, not everything USD can express. Lights (UsdLux), skeletons (UsdSkel), cameras and composition are mapped or hinted in `docs/X3D-USD-MAPPING.md`, and none of them appears here. A full schema-by-schema comparison is not done.

## The 38 rules in 7 areas

| Area | Rules | Which | USD / NVIDIA construct | Candidate X3D addition | Kind | 4.1 already? |
|---|---|---|---|---|---|---|
| Articulations | 9 | SimReady BA.001; physics_joints/articulation, -no-nesting, -not-on-kinematic-body, -not-on-static-body; base_articulation/mujoco-…, newton-…; OAV ArticulationChecker; OpenUSD usdPhysicsValidators:ArticulationChecker | `PhysicsArticulationRootAPI` on the root of a joint tree | Mark the root of a reduced-coordinate chain: a field such as `RigidBody.articulationRoot` (SFBool), or `RigidBodyCollection` + a root reference | **new field** (no new node needed) | no |
| Fixed joint | 1 | SimReady OPT.001 | `PhysicsFixedJoint` | `FixedJoint` (X3DRigidJointNode with no free axis) | **new node** | no |
| Lidar + non-visual sensor materials | 10 | SimReady LI.001–004, NVM.001–006 | Omni lidar schema (`OmniLidar`), non-visual material attributes (`omni:simready:nonvisual:*`) | A ray-sensor node (`LidarSensor`, scan rate, emitter pattern), plus non-visual material attributes as metadata on Appearance | **new node** + profile metadata | no |
| IMU / joint state | 2 | SimReady PS.001, PS.002 | `IsaacImuSensor`, joint-state sensor on an articulation | An `ImuSensor` (accelerations, angular rates of a RigidBody). Joint state can come from existing joint output fields | **new node** (1) | no |
| Render products | 6 | SimReady RP.001–006 | `RenderProduct`, `RenderVar`, AOV compression | Pipeline output settings, not scene content: profile metadata on a Viewpoint (or RenderedTexture in 4.1) | profile metadata | partly (RenderedTexture) |
| MDL / MaterialX | 6 | OAV MaterialOldMdlSchemaChecker, MaterialPathChecker; SimReady materials/material-mdl-schema, -source-asset, -surface-present, OPT.004 | MDL and MaterialX shading networks | Reference an MDL or MaterialX material from X3D's existing `PackagedShader` (url + language), plus a profile rule for the language strings. No new node | **field values / profile** | no |
| Texture colour space | 4 | SimReady materials/material-texture-colorspace-mdl, -mdl-deprecated, -openpbr, -preview | `inputs:sourceColorSpace`, `colorSpace` metadata | A `colorSpace` field on texture nodes. X_ITE already has it as an extension, and 4.1 GaussianSplats has `colorSpace` | **new field** | partly (GaussianSplats only) |
| **Total** | **38** | | | **≈3 new nodes (FixedJoint, LidarSensor, ImuSensor), ≈3 fields (articulationRoot, texture colorSpace, PackagedShader language values), the rest conventions** | | |

## How to use this

1. **Before proposing nodes to Web3D,** run the Phase 1 pack on a translator that writes each candidate, so the proposal arrives with fixtures. The pack's `probe` cases are the place for this: a probe records `carried` or `lost` and never fails.
2. **The conventions (profile metadata) need no spec change.** The X3D SimReady profile (draft 2) already closes 20 rules this way. Render products, non-visual materials and MDL references fit the same pattern.
3. **FixedJoint is the cheapest real node:** one row in UsdPhysics, one rule, and every robotics asset uses it. It is also the cleanest first proposal.
