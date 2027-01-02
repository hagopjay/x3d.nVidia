# ECOSYSTEM: NVIDIA's repositories, judged by what they do for X3D

*Written by `python tools/ecosystem.py render`. Edit `ecosystem/catalogue.tsv`, not this page.*

369 repositories, looked at on 2027-01-02. The reading of what it all means is in [`docs/NVIDIA-ECOSYSTEM.md`](docs/NVIDIA-ECOSYSTEM.md).

| Verdict | Repositories |
|---|---|
| **Used here** | 18 |
| **Worth a quest next** | 39 |
| **Watch** | 129 |
| **No X3D job** | 120 |
| **Archived, deprecated or moved** | 63 |

Date is the newest commit. Package is the newest release on PyPI that day. Licence is read from the repository's own file and is a guess where the text is unusual: read it before shipping anything.

## Used here

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [google-deepmind/mujoco_warp](https://github.com/google-deepmind/mujoco_warp) | 2026-12-21 | mujoco-warp 4.2.0 | Apache-2.0 | the contact solver inside Newton (Q13) |
| [newton-physics/mujoco-usd-converter](https://github.com/newton-physics/mujoco-usd-converter) | 2026-12-14 | mujoco-usd-converter 0.11.0 | Apache-2.0 | any MuJoCo model to USD, then to X3D. Drops lights and sensors |
| [newton-physics/newton](https://github.com/newton-physics/newton) | 2026-12-30 | newton 1.9.0 | Apache-2.0 | the open physics engine. The judge for this work: 28 of 28 assets agree with it joint by joint |
| [newton-physics/newton-assets](https://github.com/newton-physics/newton-assets) | 2026-12-14 |  | Apache-2.0 | 21 robots and props, licence per folder. 12 of them convert to X3D and agree with Newton |
| [newton-physics/newton-usd-schemas](https://github.com/newton-physics/newton-usd-schemas) | 2026-12-18 | newton-usd-schemas 0.9.0 | Apache-2.0 | how USD says "this joint follows that one"; the converter reads it |
| [newton-physics/urdf-usd-converter](https://github.com/newton-physics/urdf-usd-converter) | 2026-12-18 | urdf-usd-converter 0.4.0 | Apache-2.0 | any URDF robot to USD, then to X3D. Needs tinyobjloader 2.0.0rc13 |
| [NVIDIA-NeMo/Nemotron](https://github.com/NVIDIA-NeMo/Nemotron) | 2026-12-18 |  | Apache-2.0 | the open models behind our X3D-writing probes |
| [NVIDIA-Omniverse/PhysX](https://github.com/NVIDIA-Omniverse/PhysX) | 2026-11-30 | ovphysx 0.8.1.45833638316 | BSD-3-Clause | PhysX 5. ovphysx runs it from Python on a plain CPU with no Isaac Sim, and the crossing (Q18) already uses it. The source is BSD; the ready-made ovphysx package carries NVIDIA's Omniverse licence |
| [NVIDIA-Omniverse/usd-convert-gsplat](https://github.com/NVIDIA-Omniverse/usd-convert-gsplat) | 2026-11-05 | usd-convert-gsplat 0.2.1 | Apache-2.0 | splat file to USD. Same result as our own writer, to rounding |
| [NVIDIA-Omniverse/usd-exchange](https://github.com/NVIDIA-Omniverse/usd-exchange) | 2026-12-10 | usd-exchange 3.1.0 | Apache-2.0 | NVIDIA's helpers for writing USD well. Bundles its own USD, so it needs an environment apart from usd-core |
| [NVIDIA-Omniverse/usd-optimize](https://github.com/NVIDIA-Omniverse/usd-optimize) | 2026-11-05 | usd-optimize 1.4.0 | Apache-2.0 | cuts meshes to a stated error: a robot arm went from 17.1 MB to 0.40 MB of X3D at 0.3 mm. Python 3.12 |
| [NVIDIA-Omniverse/usd-validate](https://github.com/NVIDIA-Omniverse/usd-validate) | 2026-12-02 | usd-validate 1.24.0 | Apache-2.0 | the current validator. Our round-tripped chest gets the same single remark as NVIDIA's own file (text instead of binary) |
| [NVIDIA/simready-foundation](https://github.com/NVIDIA/simready-foundation) | 2026-11-23 |  | Apache-2.0 | the rules Isaac Sim checks assets against; x3d_mcp answers the 41 X3D can break |
| [NVIDIA/warp](https://github.com/NVIDIA/warp) | 2027-01-01 | warp-lang 1.20.1 | Apache-2.0 | GPU physics and geometry from Python; runs Newton here on a CPU |
| [NVlabs/sionna](https://github.com/NVlabs/sionna) | 2026-12-08 |  | Apache-2.0 | radio links and waves; its ray tracer is sionna-rt, which drew scenes/nvidia/radio-street-canyon.x3d |
| [NVlabs/sionna-rt](https://github.com/NVlabs/sionna-rt) | 2026-12-16 | sionna-rt 2.2.1 | Apache-2.0 | radio ray tracer, Apache-2.0, runs on a CPU; aim can be optimised by gradient, position cannot (Q20) |
| [NVlabs/USDCraft](https://github.com/NVlabs/USDCraft) | 2027-01-01 |  | Apache-2.0 | words or a picture to a jointed USD object, as Python code. Our best source of things to make interactive in X3D: 8 of its examples convert and pass. Writing new ones needs an OpenAI key; compiling its code does not. Code lives on branches v1 and v2, not main |
| [PixarAnimationStudios/OpenUSD](https://github.com/PixarAnimationStudios/OpenUSD) | 2026-12-24 | usd-core 26.11 | see its licence file | the standard itself; every converter here sits on usd-core |

## Worth a quest next

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [KhronosGroup/ANARI-SDK](https://github.com/KhronosGroup/ANARI-SDK) | 2026-12-02 |  | Apache-2.0 | the standard renderer interface from the same people as glTF; an X3D browser on it gets NVIDIA, Intel and AMD back ends |
| [nv-tlabs/3dgrut](https://github.com/nv-tlabs/3dgrut) | 2026-12-14 |  | Apache-2.0 | trains and ray traces splats and writes USD; its output is a direct test of our splat bridge |
| [nv-tlabs/ardy](https://github.com/nv-tlabs/ardy) | 2026-10-15 |  | Apache-2.0 | motion written as you type: an H-Anim figure that follows instructions |
| [nv-tlabs/kimodo](https://github.com/nv-tlabs/kimodo) | 2026-10-15 |  | Apache-2.0 | text to human and humanoid motion, trained on licensed capture: a source for H-Anim |
| [nv-tlabs/lyra](https://github.com/nv-tlabs/lyra) | 2026-07-20 |  | Apache-2.0 | one picture to a splat world (Q4) |
| [nv-tlabs/vipe](https://github.com/nv-tlabs/vipe) | 2026-12-11 |  | Apache-2.0 | camera path and depth from any video: a video becomes an X3D Viewpoint tour |
| [nv-tlabs/vomp](https://github.com/nv-tlabs/vomp) | 2026-10-13 |  | Apache-2.0 | guesses stiffness and density inside a mesh or splat: the physics values most X3D files leave out |
| [NVIDIA-ISAAC-ROS/isaac_ros_nvblox](https://github.com/NVIDIA-ISAAC-ROS/isaac_ros_nvblox) | 2026-12-21 |  | Apache-2.0 | a robot's live 3D map; X3D can be its web view |
| [NVIDIA-ISAAC-ROS/mujoco_ros2_control](https://github.com/NVIDIA-ISAAC-ROS/mujoco_ros2_control) | 2026-10-07 |  | Apache-2.0 | ROS 2 controllers on MuJoCo: joint states could drive the same robot in X3D over a socket |
| [NVIDIA-NeMo/DataDesigner](https://github.com/NVIDIA-NeMo/DataDesigner) | 2026-12-18 |  | Apache-2.0 | builds training sets: X3D scenes with validator verdicts |
| [NVIDIA-NeMo/Gym](https://github.com/NVIDIA-NeMo/Gym) | 2027-01-02 |  | Apache-2.0 | scores agents on tasks: x3d_mcp as the scorer makes "write valid X3D" a published benchmark |
| [NVIDIA-Omniverse/ANARI-USD](https://github.com/NVIDIA-Omniverse/ANARI-USD) | 2026-08-19 |  | Apache-2.0 | turns any ANARI renderer call into USD: a route from X3D browsers that speak ANARI |
| [NVIDIA-Omniverse/kit-app-template](https://github.com/NVIDIA-Omniverse/kit-app-template) | 2026-12-10 |  | NVIDIA, proprietary | the starting point for an Omniverse app; an X3D import button would live here |
| [NVIDIA-Omniverse/kit-usd-agents](https://github.com/NVIDIA-Omniverse/kit-usd-agents) | 2026-12-21 |  | Apache-2.0 | MCP servers for Kit and USD: pairs with x3d_mcp (Q16) |
| [NVIDIA-Omniverse/ovclash](https://github.com/NVIDIA-Omniverse/ovclash) | 2026-11-20 |  | Apache-2.0 | finds parts that run into each other: checks a jointed X3D through its whole swing |
| [NVIDIA-Omniverse/ovfmi](https://github.com/NVIDIA-Omniverse/ovfmi) | 2026-11-19 |  | Apache-2.0 | engineering behaviour models stepped from a USD stage: X3D Scripts and ROUTEs are the browser side of the same idea |
| [NVIDIA-Omniverse/ovrtx](https://github.com/NVIDIA-Omniverse/ovrtx) | 2026-11-13 | ovrtx 0.7.0.1794596436 | NVIDIA, proprietary | Omniverse's renderer as a library: the RTX frame to compare with X_ITE (Q5). Needs an RTX card; proprietary |
| [NVIDIA-Omniverse/ovspatialquery](https://github.com/NVIDIA-Omniverse/ovspatialquery) | 2026-11-18 | ovspatialquery 0.1.1 | Apache-2.0 | ray, sweep and overlap tests on a CPU: a judge for X3D picking sensors |
| [NVIDIA-Omniverse/ovstream](https://github.com/NVIDIA-Omniverse/ovstream) | 2026-10-13 | ovstream 0.5.7 | NVIDIA, proprietary | sends rendered pixels to a browser and input back: X3D in the page, RTX behind it |
| [NVIDIA-Omniverse/PhysicalAI-SimReady-Materials](https://github.com/NVIDIA-Omniverse/PhysicalAI-SimReady-Materials) | 2026-06-11 |  | MIT | MaterialX and OpenPBR materials in USD: a test set for materials to X3D PhysicalMaterial |
| [NVIDIA-Omniverse/usd-content-agents](https://github.com/NVIDIA-Omniverse/usd-content-agents) | 2026-10-21 |  | Apache-2.0 | agents that build, enrich and validate USD, physics included: a second source of jointed assets beside USDCraft |
| [NVIDIA-Omniverse/usd-convert-asset](https://github.com/NVIDIA-Omniverse/usd-convert-asset) | 2026-11-05 | usd-convert-asset 2.0.0 | Apache-2.0 | glTF, FBX and OBJ to USD: a second opinion on x3d.lab's Foundry exports |
| [NVIDIA-Omniverse/usd-convert-cad](https://github.com/NVIDIA-Omniverse/usd-convert-cad) | 2026-11-19 | usd-convert-cad 0.4.0 | NVIDIA, proprietary | STEP and other CAD to USD, and through us to X3D: the industrial way in |
| [NVIDIA-Omniverse/usd-search](https://github.com/NVIDIA-Omniverse/usd-search) | 2026-11-20 |  | Apache-2.0 | find a 3D asset by describing it, now open source: intake for X3D scenes |
| [NVIDIA/barney](https://github.com/NVIDIA/barney) | 2026-12-28 |  | Apache-2.0 | a path tracer behind the ANARI standard, for scientific data: a second witness for X3D frames |
| [NVIDIA/cosmos](https://github.com/NVIDIA/cosmos) | 2026-12-28 |  | MIT | world model that can see, predict and generate: second judge of X3D frames, and realistic video from an X3D scene (Q7) |
| [NVIDIA/earth2studio](https://github.com/NVIDIA/earth2studio) | 2026-12-29 |  | Apache-2.0 | weather models: rasters over time on Geospatial terrain (tracks/, after FL-06) |
| [NVIDIA/MDL-SDK](https://github.com/NVIDIA/MDL-SDK) | 2026-12-14 |  | BSD-3-Clause | NVIDIA's material language. We read its common constants; this would bake the rest to textures |
| [NVIDIA/physicsnemo](https://github.com/NVIDIA/physicsnemo) | 2026-12-27 |  | Apache-2.0 | learned physics, including the DoMINO wind model: pressure on a car body through the Field Layer (tracks/, FL-06) |
| [NVIDIA/physicsnemo-cfd](https://github.com/NVIDIA/physicsnemo-cfd) | 2026-11-19 |  | Apache-2.0 | benchmarks and metrics for DoMINO and its relatives: the judge for the wind track |
| [NVIDIA/SkillEvaluator](https://github.com/NVIDIA/SkillEvaluator) | 2027-01-02 |  | Apache-2.0 | tests such a skill before it ships |
| [NVIDIA/skills](https://github.com/NVIDIA/skills) | 2026-12-31 |  | none found | NVIDIA's public library of agent skills: the format an X3D skill should ship in |
| [NVlabs/curobo](https://github.com/NVlabs/curobo) | 2026-12-20 |  | Apache-2.0 | arm motion planning: plans become X3D interpolators on the converted arm |
| [NVlabs/GEM-X](https://github.com/NVlabs/GEM-X) | 2026-11-02 |  | Apache-2.0 | the newer GEM models; weights on Hugging Face |
| [NVlabs/GENMO](https://github.com/NVlabs/GENMO) | 2026-06-23 |  | non-commercial | human motion from video, text or music, now called GEM; feeds SONIC and H-Anim |
| [NVlabs/GR00T-WholeBodyControl](https://github.com/NVlabs/GR00T-WholeBodyControl) | 2026-11-02 |  | Apache-2.0 | SONIC: a released policy that makes a Unitree G1 follow human motion; the humanoid track and Q15 |
| [nvpro-samples/vk_gaussian_splatting](https://github.com/nvpro-samples/vk_gaussian_splatting) | 2026-11-26 |  | Apache-2.0 | a splat viewer comparing several methods, with USD and ray tracing: a witness for the X3D splat node |
| [nvpro-samples/vk_gltf_renderer](https://github.com/nvpro-samples/vk_gltf_renderer) | 2026-12-24 |  | Apache-2.0 | a path tracer and material reference for glTF, so for X3D's PhysicalMaterial too |
| [PixarAnimationStudios/OpenUSD-proposals](https://github.com/PixarAnimationStudios/OpenUSD-proposals) | 2026-12-11 |  | none found | where changes to USD are argued: behaviour and interactivity are where X3D has something to show |

## Watch

### Assets and generators

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [nv-tlabs/LLaMA-Mesh](https://github.com/nv-tlabs/LLaMA-Mesh) | 2025-03-28 |  | non-commercial | meshes by chatting; a comparison for model-written X3D |
| [nv-tlabs/XCube](https://github.com/nv-tlabs/XCube) | 2026-06-17 |  | non-commercial | large voxel scenes from a prompt |
| [NVIDIA-Omniverse/RC-Car-CAD](https://github.com/NVIDIA-Omniverse/RC-Car-CAD) | 2022-12-06 |  | MIT | CAD for a small car; a possible jointed sample |
| [NVIDIA-Omniverse/simready-central](https://github.com/NVIDIA-Omniverse/simready-central) | 2026-12-29 |  | Apache-2.0 | the intake queue for NVIDIA's SimReady catalogue: where an X3D-made prop would be submitted |
| [NVlabs/PartPacker](https://github.com/NVlabs/PartPacker) | 2025-06-26 |  | none found | one picture to an object already split into parts, which is what joints need |

### OpenUSD tools

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [NVIDIA-Omniverse/aif-pipeline-samples](https://github.com/NVIDIA-Omniverse/aif-pipeline-samples) | 2026-03-13 |  | MIT | a worked CAD to SimReady pipeline with metadata |
| [NVIDIA-Omniverse/cae-openusd-plugins](https://github.com/NVIDIA-Omniverse/cae-openusd-plugins) | 2026-09-29 |  | Apache-2.0 | engineering data formats opened as USD; the pattern for an .x3d file-format plug-in |
| [NVIDIA-Omniverse/LearnOpenUSD](https://github.com/NVIDIA-Omniverse/LearnOpenUSD) | 2026-12-29 |  | Apache-2.0 | the course; useful for naming X3D ideas in USD words |
| [NVIDIA-Omniverse/omniverse-labs](https://github.com/NVIDIA-Omniverse/omniverse-labs) | 2026-12-08 |  | Apache-2.0 | experiments, including the nanousd family: small USD readers that could one day load USD in a page |
| [NVIDIA-Omniverse/OpenUSD](https://github.com/NVIDIA-Omniverse/OpenUSD) | 2026-07-17 |  | see its licence file | NVIDIA's fork; upstream is the one to follow |
| [NVIDIA-Omniverse/OpenUSD-Code-Samples](https://github.com/NVIDIA-Omniverse/OpenUSD-Code-Samples) | 2026-10-31 |  | Apache-2.0 | short USD recipes |
| [NVIDIA-Omniverse/ParaViewConnector](https://github.com/NVIDIA-Omniverse/ParaViewConnector) | 2026-10-31 |  | MIT | ParaView to USD; ParaView also writes X3D, so the two can be compared |
| [NVIDIA-Omniverse/usd-brep](https://github.com/NVIDIA-Omniverse/usd-brep) | 2026-12-19 | usd-brep 2.0.0 | Apache-2.0 | exact CAD surfaces in USD; X3D's CAD and NURBS nodes are the other half |
| [NVIDIA-Omniverse/usd-exchange-samples](https://github.com/NVIDIA-Omniverse/usd-exchange-samples) | 2026-12-10 |  | MIT | sample converters: the house style a USD to X3D plug-in would be judged against |
| [NVIDIA-Omniverse/usd-exporter-revit](https://github.com/NVIDIA-Omniverse/usd-exporter-revit) | 2026-10-29 |  | Apache-2.0 | Revit buildings to USD; X3D has the web viewer side |
| [NVIDIA-Omniverse/usd-mesh-operations](https://github.com/NVIDIA-Omniverse/usd-mesh-operations) | 2026-10-16 |  | NVIDIA, proprietary | the mesh engine under the scene optimizer |

### Physics

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [newton-physics/newton-calibration](https://github.com/newton-physics/newton-calibration) | 2026-12-23 |  | Apache-2.0 | fits simulation values to real recordings |
| [newton-physics/newton-governance](https://github.com/newton-physics/newton-governance) | 2026-11-27 |  | Apache-2.0 | how the Linux Foundation project is run; where to take an X3D importer |
| [newton-physics/newton-neural](https://github.com/newton-physics/newton-neural) | 2026-12-16 |  | Apache-2.0 | learned robot motion for Newton, in preview |
| [NVIDIA-Omniverse/ovnewton](https://github.com/NVIDIA-Omniverse/ovnewton) | 2026-11-18 | ovnewton 0.3.0 | Apache-2.0 | Newton inside the Omniverse libraries; experimental |
| [NVIDIAGameWorks/Blast](https://github.com/NVIDIAGameWorks/Blast) | 2026-09-28 |  | none found | breaking objects; now also inside the PhysX repo. X3D has no fracture, so it would be baked |
| [NVIDIAGameWorks/Flow](https://github.com/NVIDIAGameWorks/Flow) | 2025-03-31 |  | see its licence file | fire and smoke; now also inside the PhysX repo. Bakes to X3D volume nodes |
| [NVIDIAGameWorks/NvCloth](https://github.com/NVIDIAGameWorks/NvCloth) | 2024-01-10 |  | none found | cloth solver; Newton and Warp cover it now |

### Rendering

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [mitsuba-renderer/mitsuba-blender](https://github.com/mitsuba-renderer/mitsuba-blender) | 2026-09-23 |  | BSD-3-Clause | not NVIDIA; Blender to the scene format sionna-rt reads |
| [NVIDIA-Omniverse/ovannotators](https://github.com/NVIDIA-Omniverse/ovannotators) | 2026-11-24 |  | Apache-2.0 | labels for training pictures; X3D metadata could feed it |
| [NVIDIA-Omniverse/ovperf](https://github.com/NVIDIA-Omniverse/ovperf) | 2026-12-08 |  | Apache-2.0 | repeatable speed tests for Omniverse |
| [NVIDIA-Omniverse/ovsensors](https://github.com/NVIDIA-Omniverse/ovsensors) | 2026-11-19 | ovsensors 0.2.0.1794902779 | NVIDIA, proprietary | camera, lidar and radar simulation; proprietary |
| [NVIDIA-Omniverse/ovstage](https://github.com/NVIDIA-Omniverse/ovstage) | 2026-11-13 | ovstage 0.4.0.1794520352 | NVIDIA, proprietary | shared scene memory between the Omniverse libraries; proprietary |
| [NVIDIA-RTX/Donut](https://github.com/NVIDIA-RTX/Donut) | 2026-11-23 |  | MIT | small renderer behind the RTX samples |
| [NVIDIA-RTX/godot](https://github.com/NVIDIA-RTX/godot) | 2026-11-02 |  | MIT | path-traced Godot fork; Godot also exports to the web |
| [NVIDIA-RTX/NRD](https://github.com/NVIDIA-RTX/NRD) | 2026-12-29 |  | see its licence file | cleans up noisy ray tracing; native engines only |
| [NVIDIA-RTX/RTXCR](https://github.com/NVIDIA-RTX/RTXCR) | 2026-09-10 |  | none found | skin and hair; the H-Anim look, natively |
| [NVIDIA-RTX/RTXMG](https://github.com/NVIDIA-RTX/RTXMG) | 2026-11-06 |  | see its licence file | dense geometry for ray tracing |
| [NVIDIA-RTX/RTXNS](https://github.com/NVIDIA-RTX/RTXNS) | 2026-11-23 |  | none found | small neural nets in shaders |
| [NVIDIA-RTX/RTXNTC](https://github.com/NVIDIA-RTX/RTXNTC) | 2026-11-03 |  | see its licence file | neural texture compression; no browser decoder to rely on yet |
| [NVIDIA-RTX/RTXPT](https://github.com/NVIDIA-RTX/RTXPT) | 2026-10-24 |  | see its licence file | path tracing sample; a reference frame if ovrtx does not serve |
| [NVIDIA-RTX/WaveWorks](https://github.com/NVIDIA-RTX/WaveWorks) | 2026-12-03 |  | MIT | ocean simulation; X3D has no water node, so it would be baked |
| [NVIDIA-RTX/Whitepapers](https://github.com/NVIDIA-RTX/Whitepapers) | 2026-12-17 |  | see its licence file | NVIDIA's rendering papers |
| [NVIDIA/OptiX_Apps](https://github.com/NVIDIA/OptiX_Apps) | 2026-12-09 |  | BSD-3-Clause | OptiX samples |
| [NVIDIA/OWL](https://github.com/NVIDIA/OWL) | 2026-12-27 |  | Apache-2.0 | makes OptiX easier; only if we write our own ray tracer |
| [NVIDIAGameWorks/Falcor](https://github.com/NVIDIAGameWorks/Falcor) | 2026-09-21 |  | BSD-3-Clause | research renderer that reads USD |
| [NVIDIAGameWorks/NVIDIAImageScaling](https://github.com/NVIDIAGameWorks/NVIDIAImageScaling) | 2022-08-22 |  | none found | MIT upscaler in plain shaders; could be ported to WebGPU |
| [nvpro-samples/vk_lod_clusters](https://github.com/nvpro-samples/vk_lod_clusters) | 2026-12-04 |  | Apache-2.0 | detail levels for huge meshes; an idea for x3d.wgpu |

### Splats and capture

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [AcademySoftwareFoundation/openvdb](https://github.com/AcademySoftwareFoundation/openvdb) | 2026-12-18 |  | Apache-2.0 | the volume format; X3D's volume nodes need a slice or texture step |
| [colmap/colmap](https://github.com/colmap/colmap) | 2027-01-01 |  | BSD-3-Clause | not NVIDIA; finds camera positions from photos, the first step to a splat room |
| [nv-tlabs/ArtiFixer](https://github.com/nv-tlabs/ArtiFixer) | 2026-12-02 |  | Apache-2.0 | repairs and extends captured scenes |
| [nv-tlabs/Difix3D](https://github.com/nv-tlabs/Difix3D) | 2025-06-27 |  | non-commercial | repairs bad views of a captured scene |
| [nv-tlabs/flexicubes](https://github.com/nv-tlabs/flexicubes) | 2025-04-04 |  | Apache-2.0 | clean meshes from learned shapes |
| [nv-tlabs/GEN3C](https://github.com/nv-tlabs/GEN3C) | 2026-06-15 |  | Apache-2.0 | camera-controlled video with 3D memory |
| [nv-tlabs/NKSR](https://github.com/nv-tlabs/NKSR) | 2026-08-24 |  | non-commercial | point cloud to surface |
| [nv-tlabs/TokenGS](https://github.com/nv-tlabs/TokenGS) | 2026-12-09 |  | Apache-2.0 | splats from a feed-forward model |
| [NVIDIAGameWorks/kaolin](https://github.com/NVIDIAGameWorks/kaolin) | 2026-12-31 | kaolin 0.1 | Apache-2.0 | 3D deep-learning toolbox with USD input and a browser viewer |
| [NVlabs/BundleSDF](https://github.com/NVlabs/BundleSDF) | 2025-07-10 |  | non-commercial | object shape from a handheld video |
| [NVlabs/Fast-FoundationStereo](https://github.com/NVlabs/Fast-FoundationStereo) | 2026-09-11 |  | non-commercial | the same, real time |
| [NVlabs/FoundationPose](https://github.com/NVlabs/FoundationPose) | 2026-04-29 |  | non-commercial | tracks a known object: real object drives its X3D twin |
| [NVlabs/FoundationStereo](https://github.com/NVlabs/FoundationStereo) | 2025-12-18 |  | non-commercial | depth from two cameras |
| [NVlabs/instant-ngp](https://github.com/NVlabs/instant-ngp) | 2026-02-02 |  | non-commercial | the fast NeRF; splats are the form X3D can show |
| [NVlabs/neuralangelo](https://github.com/NVlabs/neuralangelo) | 2023-10-02 |  | non-commercial | video to detailed surface mesh |
| [NVlabs/nvdiffrast](https://github.com/NVlabs/nvdiffrast) | 2025-12-05 |  | non-commercial | differentiable rendering: fits X3D materials to photographs |
| [NVlabs/nvdiffrec](https://github.com/NVlabs/nvdiffrec) | 2026-08-12 |  | non-commercial | mesh, material and light from photographs |
| [openvdb/fvdb-core](https://github.com/openvdb/fvdb-core) | 2026-12-21 | fvdb-core 0.7.0 | Apache-2.0 | huge sparse volumes and splats |

### People and motion

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [NVIDIA-AI-Blueprints/digital-human](https://github.com/NVIDIA-AI-Blueprints/digital-human) | 2025-07-24 |  | Apache-2.0 | talking avatar reference; X3D H-Anim could be the light front end |
| [nvidia-isaac/WBC-AGILE](https://github.com/nvidia-isaac/WBC-AGILE) | 2026-11-15 |  | none found | humanoid training recipes |
| [NVIDIA/audio2face-3d](https://github.com/NVIDIA/audio2face-3d) | 2025-09-24 |  | none found | face movement from speech; X3D has H-Anim displacers for faces |
| [NVlabs/ProtoMotions](https://github.com/NVlabs/ProtoMotions) | 2026-12-01 |  | Apache-2.0 | simulated people; its motion could be baked to H-Anim |

### Robots

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [isaac-for-healthcare/i4h-physics-simulation](https://github.com/isaac-for-healthcare/i4h-physics-simulation) | 2026-12-28 |  | Apache-2.0 | medical physics, catheters in vessels: the surgery viewer would start here |
| [isaac-for-healthcare/i4h-sensor-simulation](https://github.com/isaac-for-healthcare/i4h-sensor-simulation) | 2026-12-10 |  | Apache-2.0 | simulated ultrasound |
| [isaac-for-healthcare/i4h-workflows](https://github.com/isaac-for-healthcare/i4h-workflows) | 2026-12-16 |  | Apache-2.0 | surgical robots and a patient-twin tool; needs a 16 GB RTX card, 48 recommended |
| [isaac-sim/IsaacLab](https://github.com/isaac-sim/IsaacLab) | 2027-01-02 | isaaclab 3.1.0 | BSD-3-Clause | robot learning; its assets are USD and so convertible |
| [isaac-sim/IsaacLab-Arena](https://github.com/isaac-sim/IsaacLab-Arena) | 2026-12-22 |  | Apache-2.0 | robot skill tests |
| [isaac-sim/IsaacSim](https://github.com/isaac-sim/IsaacSim) | 2026-12-17 | isaacsim 6.3.0.0 | Apache-2.0 | the robot simulator. Source now open; needs an RTX card. Loads what our X3D to USD path writes |
| [isaac-sim/IsaacSim-ros_workspaces](https://github.com/isaac-sim/IsaacSim-ros_workspaces) | 2026-12-17 |  | Apache-2.0 | ROS 2 workspaces |
| [NVIDIA-ISAAC-ROS/isaac_ros_cumotion](https://github.com/NVIDIA-ISAAC-ROS/isaac_ros_cumotion) | 2026-12-21 |  | see its licence file | arm planning on a robot |
| [NVIDIA-ISAAC-ROS/isaac_ros_pose_estimation](https://github.com/NVIDIA-ISAAC-ROS/isaac_ros_pose_estimation) | 2026-12-21 |  | Apache-2.0 | object pose on a robot |
| [NVIDIA-ISAAC-ROS/isaac_ros_visual_slam](https://github.com/NVIDIA-ISAAC-ROS/isaac_ros_visual_slam) | 2026-12-21 |  | Apache-2.0 | camera tracking; the path draws as an X3D line and Viewpoint |
| [nvidia-isaac/cuVSLAM](https://github.com/nvidia-isaac/cuVSLAM) | 2026-12-24 |  | see its licence file | the tracker under it |
| [nvidia-isaac/nvblox](https://github.com/nvidia-isaac/nvblox) | 2026-10-23 |  | Apache-2.0 | the mapper under it |
| [NVIDIA/Isaac-GR00T](https://github.com/NVIDIA/Isaac-GR00T) | 2026-12-08 |  | Apache-2.0 | the robot foundation model; X3D could replay its actions on a converted robot |
| [NVIDIA/ncore](https://github.com/NVIDIA/ncore) | 2026-12-25 |  | Apache-2.0 | multi-sensor recordings; X3D could replay them |
| [NVlabs/alpamayo-recipes](https://github.com/NVlabs/alpamayo-recipes) | 2026-12-29 |  | Apache-2.0 | driving model recipes |
| [NVlabs/alpamayo2-edge-robotics](https://github.com/NVlabs/alpamayo2-edge-robotics) | 2026-12-18 |  | Apache-2.0 | navigation model for small robots |
| [NVlabs/vla0](https://github.com/NVlabs/vla0) | 2026-02-21 |  | non-commercial | a simple robot action model |

### To the browser

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [NVIDIA-Omniverse/apple-configurator-sample](https://github.com/NVIDIA-Omniverse/apple-configurator-sample) | 2026-01-22 |  | NVIDIA, proprietary | product configurator on Vision Pro: X3D does configurators without a GPU server |
| [NVIDIA-Omniverse/ovxr](https://github.com/NVIDIA-Omniverse/ovxr) | 2026-11-19 |  | NVIDIA, proprietary | headset output from RTX |
| [NVIDIA-Omniverse/streaming-self-hosted](https://github.com/NVIDIA-Omniverse/streaming-self-hosted) | 2026-12-16 |  | see its licence file | agent skills to host the streaming yourself |
| [NVIDIA-Omniverse/web-viewer-sample](https://github.com/NVIDIA-Omniverse/web-viewer-sample) | 2026-06-09 |  | NVIDIA, proprietary | the older streamed viewer; NVIDIA now points to its OV Web SDK sample |

### Omniverse apps

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [NVIDIA-Omniverse-blueprints/digital-twins-for-fluid-simulation](https://github.com/NVIDIA-Omniverse-blueprints/digital-twins-for-fluid-simulation) | 2026-09-19 |  | NVIDIA, proprietary | live wind-tunnel demo; X3D could be its web view |
| [NVIDIA-Omniverse-blueprints/earth2-weather-analytics](https://github.com/NVIDIA-Omniverse-blueprints/earth2-weather-analytics) | 2026-04-27 |  | NVIDIA, proprietary | Omniverse weather viewer: the closest thing to compare an X3D weather page with |
| [NVIDIA-Omniverse/connection-editor-example](https://github.com/NVIDIA-Omniverse/connection-editor-example) | 2024-12-23 |  | NVIDIA, proprietary | draws USD connections; the nearest thing to a ROUTE editor |
| [NVIDIA-Omniverse/iot-samples](https://github.com/NVIDIA-Omniverse/iot-samples) | 2024-09-04 |  | MIT | live sensor values into USD; X3D does this with ROUTEs |
| [NVIDIA-Omniverse/kit-app-template-launchable](https://github.com/NVIDIA-Omniverse/kit-app-template-launchable) | 2026-08-12 |  | Apache-2.0 | the same, in a rented browser session: no local RTX card needed |
| [NVIDIA-Omniverse/kit-cae](https://github.com/NVIDIA-Omniverse/kit-cae) | 2026-10-29 |  | NVIDIA, proprietary | engineering results in USD |
| [NVIDIA-Omniverse/kit-extension-template-cpp](https://github.com/NVIDIA-Omniverse/kit-extension-template-cpp) | 2026-03-10 |  | Apache-2.0 | the C++ version |
| [NVIDIA-Omniverse/kit-osc](https://github.com/NVIDIA-Omniverse/kit-osc) | 2023-09-28 |  | Apache-2.0 | control messages from music gear; X3D sensors could send the same |
| [NVIDIA-Omniverse/kit-sample-extensions](https://github.com/NVIDIA-Omniverse/kit-sample-extensions) | 2026-11-19 |  | NVIDIA, proprietary | how extensions are written |
| [NVIDIA-Omniverse/omniverse-kit](https://github.com/NVIDIA-Omniverse/omniverse-kit) | 2026-11-18 |  | NVIDIA, proprietary | the application framework, now being rebuilt on the separate libraries |
| [NVIDIA-Omniverse/omniverse-performance](https://github.com/NVIDIA-Omniverse/omniverse-performance) | 2026-11-30 |  | Apache-2.0 | performance advice written for agents |
| [NVIDIA-Omniverse/ovpackage](https://github.com/NVIDIA-Omniverse/ovpackage) | 2026-12-17 |  | Apache-2.0 | versioned packages of assets; a way to publish X3D-made ones |
| [NVIDIA-Omniverse/ovstorage](https://github.com/NVIDIA-Omniverse/ovstorage) | 2026-12-17 | ovstorage 0.5.0 | Apache-2.0 | one way to read files from disk, web or cloud |
| [NVIDIA-Omniverse/synthetic-data-examples](https://github.com/NVIDIA-Omniverse/synthetic-data-examples) | 2026-09-01 |  | BSD-3-Clause | training pictures from 3D |

### RTX Remix

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [NVIDIAGameWorks/ComfyUI-RTX-Remix](https://github.com/NVIDIAGameWorks/ComfyUI-RTX-Remix) | 2026-10-23 |  | Apache-2.0 | AI texture upgrades for its assets |
| [NVIDIAGameWorks/rtx-remix](https://github.com/NVIDIAGameWorks/rtx-remix) | 2026-10-21 |  | MIT | remasters old games and stores them as USD; a captured scene could be shown in X3D where the rights allow |
| [NVIDIAGameWorks/toolkit-remix](https://github.com/NVIDIAGameWorks/toolkit-remix) | 2026-12-18 |  | Apache-2.0 | its editor |

### Models and agents

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [NVIDIA-AI-Blueprints/nemotron-voice-agent](https://github.com/NVIDIA-AI-Blueprints/nemotron-voice-agent) | 2026-12-04 |  | Apache-2.0 | voice in and out: talk to an X3D world |
| [NVIDIA-AI-Blueprints/video-search-and-summarization](https://github.com/NVIDIA-AI-Blueprints/video-search-and-summarization) | 2026-12-31 |  | Apache-2.0 | asks questions of video; could watch a running X3D scene |
| [NVIDIA-NeMo/Automodel](https://github.com/NVIDIA-NeMo/Automodel) | 2027-01-02 |  | Apache-2.0 | fine-tuning recipes |
| [NVIDIA-NeMo/eval-author](https://github.com/NVIDIA-NeMo/eval-author) | 2026-12-22 |  | Apache-2.0 | writes test cases for agents |
| [NVIDIA-NeMo/RL](https://github.com/NVIDIA-NeMo/RL) | 2027-01-01 |  | Apache-2.0 | trains a model on that score; needs GPUs |
| [NVIDIA/cosmos-framework](https://github.com/NVIDIA/cosmos-framework) | 2026-12-31 |  | MIT | training code for Cosmos |
| [NVIDIA/Model-Optimizer](https://github.com/NVIDIA/Model-Optimizer) | 2027-01-02 |  | Apache-2.0 | shrinks models; only if we train one |
| [NVIDIA/NemoClaw](https://github.com/NVIDIA/NemoClaw) | 2026-12-31 |  | Apache-2.0 | deploys agents from a file |
| [NVIDIA/NOCA](https://github.com/NVIDIA/NOCA) | 2026-12-30 |  | Apache-2.0 | runs agents across desktops |
| [NVlabs/kda](https://github.com/NVlabs/kda) | 2026-12-23 |  | Apache-2.0 | agents speed up CUDA code against an isolated judge: the same loop as our fidelity flywheel, pointed at GPU code |
| [NVlabs/LongLive](https://github.com/NVlabs/LongLive) | 2026-12-29 |  | Apache-2.0 | long interactive video |
| [NVlabs/Sana](https://github.com/NVlabs/Sana) | 2026-12-26 |  | Apache-2.0 | fast pictures and video: reference images for X3D scenes |
| [NVlabs/VILA](https://github.com/NVlabs/VILA) | 2026-03-12 |  | Apache-2.0 | small vision models that could judge frames locally |

### GPU computing and science

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [HannesStark/boltzgen](https://github.com/HannesStark/boltzgen) | 2026-12-13 | boltzgen 0.3.2 | MIT | not NVIDIA; protein binder design, MIT. We show published designs only |
| [jwohlwend/boltz](https://github.com/jwohlwend/boltz) | 2026-05-29 | boltz 2.2.1 | MIT | not NVIDIA; structure prediction that BoltzGen builds on |
| [NVIDIA/cuda-python](https://github.com/NVIDIA/cuda-python) | 2026-12-30 |  | Apache-2.0 | CUDA from Python |
| [NVIDIA/cuopt](https://github.com/NVIDIA/cuopt) | 2026-12-31 |  | Apache-2.0 | route planning; results draw well as X3D lines |
| [NVIDIA/physicsnemo-curator](https://github.com/NVIDIA/physicsnemo-curator) | 2026-10-20 |  | Apache-2.0 | prepares simulation data for physicsnemo training |
| [rapidsai/cugraph](https://github.com/rapidsai/cugraph) | 2026-12-14 |  | Apache-2.0 | graph layouts that X3D could show in 3D |

### Servers and devices

| Repository | Date | Package | Licence | For X3D |
|---|---|---|---|---|
| [NVIDIA-AI-IOT/deepstream_python_apps](https://github.com/NVIDIA-AI-IOT/deepstream_python_apps) | 2026-04-01 |  | Apache-2.0 | camera analytics; detections could place objects in an X3D twin |
| [NVIDIA-AI-IOT/jetson-generative-ai-playground](https://github.com/NVIDIA-AI-IOT/jetson-generative-ai-playground) | 2026-12-23 |  | MIT | models on a Jetson board |
| [NVIDIA-BioNeMo/bionemo-framework](https://github.com/NVIDIA-BioNeMo/bionemo-framework) | 2026-12-18 |  | none found | biology models; the x3d.fold track shows published protein designs, not new ones |
| [nvidia-holoscan/holohub](https://github.com/nvidia-holoscan/holohub) | 2026-12-16 |  | Apache-2.0 | its example library |
| [nvidia-holoscan/holoscan-sdk](https://github.com/nvidia-holoscan/holoscan-sdk) | 2026-12-09 | holoscan 5.1.0 | Apache-2.0 | live sensor pipelines, often medical; X3D could be the remote view |
| [NVIDIA/data-federation-mesh](https://github.com/NVIDIA/data-federation-mesh) | 2026-11-17 |  | Apache-2.0 | serves weather data to that viewer |
| [NVIDIA/dgx-spark-playbooks](https://github.com/NVIDIA/dgx-spark-playbooks) | 2026-12-31 |  | Apache-2.0 | step-by-step local setups if a DGX Spark turns up |

## Archived, deprecated or moved

- **Assets and generators:** [isaac-for-healthcare/i4h-asset-catalog](https://github.com/isaac-for-healthcare/i4h-asset-catalog) (archived; content moved); [NVIDIA-AI-Blueprints/3d-object-generation](https://github.com/NVIDIA-AI-Blueprints/3d-object-generation) (deprecated February 2026 (ATLAS section 2))
- **OpenUSD tools:** [NVIDIA-Omniverse/nanousd](https://github.com/NVIDIA-Omniverse/nanousd) (a small, independent USD reader; could load USD in a page without the full library; now in omniverse-labs); [NVIDIA-Omniverse/nanousd-labs](https://github.com/NVIDIA-Omniverse/nanousd-labs) (its experiments; now in omniverse-labs); [NVIDIA-Omniverse/nanousd-metal-renderer](https://github.com/NVIDIA-Omniverse/nanousd-metal-renderer) (its Mac drawing; now in omniverse-labs); [NVIDIA-Omniverse/nanousd-opengl-renderer](https://github.com/NVIDIA-Omniverse/nanousd-opengl-renderer) (its OpenGL drawing; now in omniverse-labs); [NVIDIA-Omniverse/nanousd-python](https://github.com/NVIDIA-Omniverse/nanousd-python) (its Python side; now in omniverse-labs); [NVIDIA-Omniverse/nanousd-vulkan-renderer](https://github.com/NVIDIA-Omniverse/nanousd-vulkan-renderer) (its Vulkan drawing; now in omniverse-labs); [NVIDIA-Omniverse/nanousdview](https://github.com/NVIDIA-Omniverse/nanousdview) (its viewer; now in omniverse-labs); [NVIDIA-Omniverse/OpenUSD-plugin-samples](https://github.com/NVIDIA-Omniverse/OpenUSD-plugin-samples) (no longer maintained; still the clearest example of a file-format plug-in); [NVIDIA-Omniverse/usd-developer-skillgraph](https://github.com/NVIDIA-Omniverse/usd-developer-skillgraph) (USD know-how written for agents; now in omniverse-labs); [NVIDIA-Omniverse/usd-profiles-nvidia](https://github.com/NVIDIA-Omniverse/usd-profiles-nvidia) (archived; folded into usd-validate); [NVIDIA-Omniverse/USD-proposals](https://github.com/NVIDIA-Omniverse/USD-proposals) (old copy; the live one is PixarAnimationStudios/OpenUSD-proposals); [NVIDIA-Omniverse/USD-Tutorials-And-Examples](https://github.com/NVIDIA-Omniverse/USD-Tutorials-And-Examples) (moved to NVIDIA's learning path); [NVIDIA-Omniverse/usd-validation-nvidia](https://github.com/NVIDIA-Omniverse/usd-validation-nvidia) (now a thin layer over usd-validate); [NVIDIA-Omniverse/usdsearch-client](https://github.com/NVIDIA-Omniverse/usdsearch-client) (deprecated; use usd-search)
- **Physics:** [newton-physics/newton-actuators](https://github.com/newton-physics/newton-actuators) (moved into Newton); [NVIDIA-Omniverse/clash-detection-samples](https://github.com/NVIDIA-Omniverse/clash-detection-samples) (archived; see ovclash); [NVIDIAGameWorks/FleX](https://github.com/NVIDIAGameWorks/FleX) (particle physics from 2017; Newton replaces it); [NVIDIAGameWorks/osim-rl](https://github.com/NVIDIAGameWorks/osim-rl) (a 2017 contest); [NVIDIAGameWorks/PhysX](https://github.com/NVIDIAGameWorks/PhysX) (PhysX 4; the live one is NVIDIA-Omniverse/PhysX); [NVIDIAGameWorks/PhysX-3.4](https://github.com/NVIDIAGameWorks/PhysX-3.4) (2018); [NVIDIAGameWorks/UnityPhysXPlugin](https://github.com/NVIDIAGameWorks/UnityPhysXPlugin) (PhysX 4 in Unity)
- **Rendering:** [NVIDIAGameWorks/Displacement-MicroMap-BaryFile](https://github.com/NVIDIAGameWorks/Displacement-MicroMap-BaryFile) (file format for the above); [NVIDIAGameWorks/Displacement-MicroMap-SDK](https://github.com/NVIDIAGameWorks/Displacement-MicroMap-SDK) (archived; its Vulkan extension is gone); [NVIDIAGameWorks/Displacement-MicroMap-Toolkit](https://github.com/NVIDIAGameWorks/Displacement-MicroMap-Toolkit) (archived; its Vulkan extension is gone); [NVIDIAGameWorks/FaceWorks](https://github.com/NVIDIAGameWorks/FaceWorks) (2013 skin shading; see RTXCR); [NVIDIAGameWorks/heightmap_rtx](https://github.com/NVIDIAGameWorks/heightmap_rtx) (archived; its Vulkan extension is gone); [NVIDIAGameWorks/KickstartRT](https://github.com/NVIDIAGameWorks/KickstartRT) (no current release); [NVIDIAGameWorks/KickstartRT_demo](https://github.com/NVIDIAGameWorks/KickstartRT_demo) (demo for the above); [NVIDIAGameWorks/RTXGI-DDGI](https://github.com/NVIDIAGameWorks/RTXGI-DDGI) (replaced by NVIDIA-RTX/RTXGI)
- **Splats and capture:** [NVIDIA/gvdb-voxels](https://github.com/NVIDIA/gvdb-voxels) (superseded by NanoVDB)
- **Robots:** [isaac-sim/IsaacGymEnvs](https://github.com/isaac-sim/IsaacGymEnvs) (Isaac Gym era); [isaac-sim/isaacsim-app-template](https://github.com/isaac-sim/isaacsim-app-template) (final release was 5.1); [isaac-sim/IsaacSimZMQ](https://github.com/isaac-sim/IsaacSimZMQ) (archived; now inside Isaac Sim); [isaac-sim/OmniIsaacGymEnvs](https://github.com/isaac-sim/OmniIsaacGymEnvs) (replaced by Isaac Lab); [NVIDIA-Omniverse/IsaacLab](https://github.com/NVIDIA-Omniverse/IsaacLab) (development branch; isaac-sim/IsaacLab is the home); [NVIDIA-Omniverse/IsaacSim-dockerfiles](https://github.com/NVIDIA-Omniverse/IsaacSim-dockerfiles) (deprecated); [NVlabs/alpamayo](https://github.com/NVlabs/alpamayo) (no longer maintained; see alpamayo-recipes)
- **To the browser:** [NVIDIA-Omniverse/configurator-samples](https://github.com/NVIDIA-Omniverse/configurator-samples) (deprecated January 2026. The job is still a fair head-to-head: X3D Switch and TouchSensor make a configurator in a plain page)
- **RTX Remix:** [NVIDIAGameWorks/bridge-remix](https://github.com/NVIDIAGameWorks/bridge-remix) (moved into dxvk-remix); [NVIDIAGameWorks/UE4GitDepsPacker](https://github.com/NVIDIAGameWorks/UE4GitDepsPacker) (old Unreal tool); [NVIDIAGameWorks/USD](https://github.com/NVIDIAGameWorks/USD) (old USD fork)
- **Models and agents:** [NVIDIA-AI-Blueprints/rag](https://github.com/NVIDIA-AI-Blueprints/rag) (deprecated October 2026); [nvidia-cosmos/cosmos-cookbook](https://github.com/nvidia-cosmos/cosmos-cookbook) (points to Cosmos 3); [nvidia-cosmos/cosmos-predict2.5](https://github.com/nvidia-cosmos/cosmos-predict2.5) (replaced by Cosmos 3); [nvidia-cosmos/cosmos-reason2](https://github.com/nvidia-cosmos/cosmos-reason2) (replaced by Cosmos 3); [nvidia-cosmos/cosmos-rl](https://github.com/nvidia-cosmos/cosmos-rl) (moved to NVIDIA/cosmos-framework); [nvidia-cosmos/cosmos-transfer2.5](https://github.com/nvidia-cosmos/cosmos-transfer2.5) (replaced by Cosmos 3); [NVIDIA-NeMo/Evaluator](https://github.com/NVIDIA-NeMo/Evaluator) (to be archived; use Gym); [NVIDIA-NeMo/Megatron-Bridge](https://github.com/NVIDIA-NeMo/Megatron-Bridge) (read-only); [NVIDIA-NeMo/Skills](https://github.com/NVIDIA-NeMo/Skills) (deprecated; use Gym); [NVIDIA/DeepLearningExamples](https://github.com/NVIDIA/DeepLearningExamples) (old examples); [NVIDIA/FastPhotoStyle](https://github.com/NVIDIA/FastPhotoStyle) (2018; non-commercial); [NVIDIA/flownet2-pytorch](https://github.com/NVIDIA/flownet2-pytorch) (2017); [NVIDIA/NeMo-Agent-Toolkit](https://github.com/NVIDIA/NeMo-Agent-Toolkit) (end of life); [NVIDIA/pix2pixHD](https://github.com/NVIDIA/pix2pixHD) (2018); [NVIDIA/vid2vid](https://github.com/NVIDIA/vid2vid) (2018); [NVlabs/SPADE](https://github.com/NVlabs/SPADE) (2019 image generator)
- **GPU computing and science:** [NVIDIA/NvPipe](https://github.com/NVIDIA/NvPipe) (deprecated); [NVIDIA/physicsnemo-sym](https://github.com/NVIDIA/physicsnemo-sym) (merged into physicsnemo); [NVIDIA/VideoProcessingFramework](https://github.com/NVIDIA/VideoProcessingFramework) (replaced by PyNvVideoCodec); [rapidsai/cuspatial](https://github.com/rapidsai/cuspatial) (final release April 2025)

## No X3D job

- **Assets and generators:** [nv-tlabs/GET3D](https://github.com/nv-tlabs/GET3D) (2022 textured mesh generator, overtaken)
- **OpenUSD tools:** [NVIDIA-Omniverse/connect-samples](https://github.com/NVIDIA-Omniverse/connect-samples) (Nucleus client samples); [NVIDIA-Omniverse/houdini-connector](https://github.com/NVIDIA-Omniverse/houdini-connector) (Nucleus paths inside Houdini); [NVIDIA-Omniverse/usd-resolver](https://github.com/NVIDIA-Omniverse/usd-resolver) (finds files on Nucleus servers); [NVIDIA-Omniverse/usd_scene_construction_utils](https://github.com/NVIDIA-Omniverse/usd_scene_construction_utils) (early USD scene helpers); [NVIDIA-Omniverse/usdsearch-samples](https://github.com/NVIDIA-Omniverse/usdsearch-samples) (scripts for the old search service); [NVIDIA-Omniverse/vfi-samples](https://github.com/NVIDIA-Omniverse/vfi-samples) (factory CAD scripts)
- **Physics:** [newton-physics/newton-asv](https://github.com/newton-physics/newton-asv) (Newton's own speed charts)
- **Rendering:** [NVIDIA-RTX/MathLib](https://github.com/NVIDIA-RTX/MathLib) (maths for shaders); [NVIDIA-RTX/NRD-Sample](https://github.com/NVIDIA-RTX/NRD-Sample) (sample for NRD); [NVIDIA-RTX/NRI](https://github.com/NVIDIA-RTX/NRI) (graphics plumbing for C++ engines); [NVIDIA-RTX/NRIFramework](https://github.com/NVIDIA-RTX/NRIFramework) (sample framework); [NVIDIA-RTX/NRISamples](https://github.com/NVIDIA-RTX/NRISamples) (samples for NRI); [NVIDIA-RTX/NVIGI](https://github.com/NVIDIA-RTX/NVIGI) (runs AI models inside games); [NVIDIA-RTX/NVIGI-Core](https://github.com/NVIDIA-RTX/NVIGI-Core) (its core); [NVIDIA-RTX/NVIGI-Plugins](https://github.com/NVIDIA-RTX/NVIGI-Plugins) (its plug-ins); [NVIDIA-RTX/NVRHI](https://github.com/NVIDIA-RTX/NVRHI) (graphics plumbing for C++ engines); [NVIDIA-RTX/OMM](https://github.com/NVIDIA-RTX/OMM) (ray tracing speed-up for cut-out textures); [NVIDIA-RTX/Real-Time-BVH-Viewer](https://github.com/NVIDIA-RTX/Real-Time-BVH-Viewer) (debugging tool); [NVIDIA-RTX/RTXDI](https://github.com/NVIDIA-RTX/RTXDI) (many-light sampling for native engines); [NVIDIA-RTX/RTXDI-Library](https://github.com/NVIDIA-RTX/RTXDI-Library) (library part of RTXDI); [NVIDIA-RTX/RTXGI](https://github.com/NVIDIA-RTX/RTXGI) (indirect light for native engines); [NVIDIA-RTX/RTXMG-Sample-Assets](https://github.com/NVIDIA-RTX/RTXMG-Sample-Assets) (art for RTXMG); [NVIDIA-RTX/RTXNTC-Library](https://github.com/NVIDIA-RTX/RTXNTC-Library) (library part of RTXNTC); [NVIDIA-RTX/RTXPT-Assets](https://github.com/NVIDIA-RTX/RTXPT-Assets) (art for RTXPT); [NVIDIA-RTX/RTXTF](https://github.com/NVIDIA-RTX/RTXTF) (texture filtering method); [NVIDIA-RTX/ShaderMake](https://github.com/NVIDIA-RTX/ShaderMake) (shader build tool); [NVIDIA-RTX/SHARC](https://github.com/NVIDIA-RTX/SHARC) (light cache for path tracers); [NVIDIA-RTX/Streamline](https://github.com/NVIDIA-RTX/Streamline) (plugs DLSS into games); [NVIDIA-RTX/Streamline_Sample](https://github.com/NVIDIA-RTX/Streamline_Sample) (sample for Streamline); [NVIDIA-RTX/WaveWorks-Library](https://github.com/NVIDIA-RTX/WaveWorks-Library) (library part of WaveWorks); [NVIDIA/DLSS](https://github.com/NVIDIA/DLSS) (upscaler for native engines; not in browsers); [NVIDIA/Q2RTX](https://github.com/NVIDIA/Q2RTX) (Quake II ray traced); [NVIDIAGameWorks/DxrTutorials](https://github.com/NVIDIAGameWorks/DxrTutorials) (DirectX lessons); [NVIDIAGameWorks/GettingStartedWithRTXRayTracing](https://github.com/NVIDIAGameWorks/GettingStartedWithRTXRayTracing) (DirectX lessons); [NVIDIAGameWorks/HBAOPlus](https://github.com/NVIDIAGameWorks/HBAOPlus) (2010s ambient occlusion); [NVIDIAGameWorks/nas-sample](https://github.com/NVIDIAGameWorks/nas-sample) (variable-rate shading sample); [NVIDIAGameWorks/Path-Tracing-SDK-Media](https://github.com/NVIDIAGameWorks/Path-Tracing-SDK-Media) (art for the path tracing sample); [nvpro-samples/nvpro_core2](https://github.com/nvpro-samples/nvpro_core2) (the samples' own framework)
- **Splats and capture:** [NVIDIA-Omniverse/ext-openvdb](https://github.com/NVIDIA-Omniverse/ext-openvdb) (build copy); [NVIDIAGameWorks/kaolin-wisp](https://github.com/NVIDIAGameWorks/kaolin-wisp) (neural-field viewer, quiet); [NVlabs/tiny-cuda-nn](https://github.com/NVlabs/tiny-cuda-nn) (the net inside instant-ngp); [NVlabs/VoxFormer](https://github.com/NVlabs/VoxFormer) (driving research)
- **Robots:** [isaac-sim/IsaacAutomator](https://github.com/isaac-sim/IsaacAutomator) (puts Isaac on a cloud); [NVIDIA-ISAAC-ROS/isaac_ros_common](https://github.com/NVIDIA-ISAAC-ROS/isaac_ros_common) (build tools); [NVIDIA-Omniverse/sample-ackermann-amr](https://github.com/NVIDIA-Omniverse/sample-ackermann-amr) (old steering sample); [NVlabs/alpamayo2](https://github.com/NVlabs/alpamayo2) (driving model)
- **To the browser:** [NVIDIA-Omniverse/kit-xr-samples](https://github.com/NVIDIA-Omniverse/kit-xr-samples) (headset samples for Kit); [NVIDIA-Omniverse/ov-streaming-portal-sample](https://github.com/NVIDIA-Omniverse/ov-streaming-portal-sample) (portal for hosted streaming); [NVIDIAGameWorks/GeForceNOW-SDK](https://github.com/NVIDIAGameWorks/GeForceNOW-SDK) (cloud gaming)
- **Omniverse apps:** [NVIDIA-Omniverse/.github](https://github.com/NVIDIA-Omniverse/.github) (organisation page); [NVIDIA-Omniverse/deep-dive-into-microservices](https://github.com/NVIDIA-Omniverse/deep-dive-into-microservices) (course files); [NVIDIA-Omniverse/ext-7z](https://github.com/NVIDIA-Omniverse/ext-7z) (build copy); [NVIDIA-Omniverse/ext-cchardet](https://github.com/NVIDIA-Omniverse/ext-cchardet) (build copy); [NVIDIA-Omniverse/ext-eigen](https://github.com/NVIDIA-Omniverse/ext-eigen) (build copy); [NVIDIA-Omniverse/ext-libiconv](https://github.com/NVIDIA-Omniverse/ext-libiconv) (build copy); [NVIDIA-Omniverse/ext-qt5](https://github.com/NVIDIA-Omniverse/ext-qt5) (build copy); [NVIDIA-Omniverse/kit-automation-sample](https://github.com/NVIDIA-Omniverse/kit-automation-sample) (Kit interface tests); [NVIDIA-Omniverse/kit-extension-sample-apiconnect](https://github.com/NVIDIA-Omniverse/kit-extension-sample-apiconnect) (a small Kit extension lesson); [NVIDIA-Omniverse/kit-extension-sample-asset-search](https://github.com/NVIDIA-Omniverse/kit-extension-sample-asset-search) (a small Kit extension lesson); [NVIDIA-Omniverse/kit-extension-sample-csv-reader](https://github.com/NVIDIA-Omniverse/kit-extension-sample-csv-reader) (a small Kit extension lesson); [NVIDIA-Omniverse/kit-extension-sample-defectsgen](https://github.com/NVIDIA-Omniverse/kit-extension-sample-defectsgen) (a small Kit extension lesson); [NVIDIA-Omniverse/kit-extension-sample-excel-connection](https://github.com/NVIDIA-Omniverse/kit-extension-sample-excel-connection) (a small Kit extension lesson); [NVIDIA-Omniverse/kit-extension-sample-gestures](https://github.com/NVIDIA-Omniverse/kit-extension-sample-gestures) (a small Kit extension lesson); [NVIDIA-Omniverse/kit-extension-sample-reticle](https://github.com/NVIDIA-Omniverse/kit-extension-sample-reticle) (a small Kit extension lesson); [NVIDIA-Omniverse/kit-extension-sample-scatter](https://github.com/NVIDIA-Omniverse/kit-extension-sample-scatter) (a small Kit extension lesson); [NVIDIA-Omniverse/kit-extension-sample-spawn-prims](https://github.com/NVIDIA-Omniverse/kit-extension-sample-spawn-prims) (a small Kit extension lesson); [NVIDIA-Omniverse/kit-extension-sample-ui-scene](https://github.com/NVIDIA-Omniverse/kit-extension-sample-ui-scene) (a small Kit extension lesson); [NVIDIA-Omniverse/kit-extension-sample-ui-window](https://github.com/NVIDIA-Omniverse/kit-extension-sample-ui-window) (a small Kit extension lesson); [NVIDIA-Omniverse/ovui](https://github.com/NVIDIA-Omniverse/ovui) (Omniverse's interface toolkit); [NVIDIA-Omniverse/python-osc](https://github.com/NVIDIA-Omniverse/python-osc) (build copy); [NVIDIA-Omniverse/shrinkwrap-sample](https://github.com/NVIDIA-Omniverse/shrinkwrap-sample) (convex hull sample)
- **RTX Remix:** [NVIDIAGameWorks/ComfyUI](https://github.com/NVIDIAGameWorks/ComfyUI) (fork); [NVIDIAGameWorks/dxvk-remix](https://github.com/NVIDIAGameWorks/dxvk-remix) (its renderer); [NVIDIAGameWorks/dxvk-remix-test](https://github.com/NVIDIAGameWorks/dxvk-remix-test) (test copy); [NVIDIAGameWorks/rtx-remix-stats](https://github.com/NVIDIAGameWorks/rtx-remix-stats) (statistics); [NVIDIAGameWorks/rtx-remix-test](https://github.com/NVIDIAGameWorks/rtx-remix-test) (test copy); [NVIDIAGameWorks/test-dxvk-remix](https://github.com/NVIDIAGameWorks/test-dxvk-remix) (test copy); [NVIDIAGameWorks/test-toolkit-remix](https://github.com/NVIDIAGameWorks/test-toolkit-remix) (test copy)
- **Models and agents:** [NVIDIA-NeMo/Curator](https://github.com/NVIDIA-NeMo/Curator) (cleans training text); [NVIDIA-NeMo/Guardrails](https://github.com/NVIDIA-NeMo/Guardrails) (chat safety rules); [NVIDIA-NeMo/NeMo](https://github.com/NVIDIA-NeMo/NeMo) (speech models now); [NVIDIA/apex](https://github.com/NVIDIA/apex) (PyTorch training add-ons); [NVIDIA/garak](https://github.com/NVIDIA/garak) (attacks models to find holes); [NVIDIA/Megatron-LM](https://github.com/NVIDIA/Megatron-LM) (trains very large models); [NVIDIA/TensorRT](https://github.com/NVIDIA/TensorRT) (fast model serving); [NVIDIA/TensorRT-LLM](https://github.com/NVIDIA/TensorRT-LLM) (fast model serving); [NVIDIA/TensorRT-Model-Connect](https://github.com/NVIDIA/TensorRT-Model-Connect) (Hugging Face to TensorRT); [NVlabs/edm](https://github.com/NVlabs/edm) (diffusion research); [NVlabs/HMAR](https://github.com/NVlabs/HMAR) (image research); [NVlabs/MambaVision](https://github.com/NVlabs/MambaVision) (vision research); [NVlabs/stylegan3](https://github.com/NVlabs/stylegan3) (2021 image generator)
- **GPU computing and science:** [NVIDIA/cccl](https://github.com/NVIDIA/cccl) (C++ CUDA libraries); [NVIDIA/cuda-quantum](https://github.com/NVIDIA/cuda-quantum) (quantum); [NVIDIA/cuEquivariance](https://github.com/NVIDIA/cuEquivariance) (maths for molecule models); [NVIDIA/cutlass](https://github.com/NVIDIA/cutlass) (matrix maths); [NVIDIA/DALI](https://github.com/NVIDIA/DALI) (loads training data); [NVIDIA/earth2mip](https://github.com/NVIDIA/earth2mip) (an older weather model runner, last changed January 2026; earth2studio is the live one); [NVIDIA/Fuser](https://github.com/NVIDIA/Fuser) (PyTorch compiler); [NVIDIA/gdrcopy](https://github.com/NVIDIA/gdrcopy) (memory copies); [NVIDIA/matx](https://github.com/NVIDIA/matx) (array maths in C++); [NVIDIA/nccl](https://github.com/NVIDIA/nccl) (links between GPUs); [NVIDIA/nvImageCodec](https://github.com/NVIDIA/nvImageCodec) (fast JPEG and friends); [NVIDIA/NVTX](https://github.com/NVIDIA/NVTX) (profiler marks); [NVIDIA/spark-rapids](https://github.com/NVIDIA/spark-rapids) (data processing); [NVIDIA/stdexec](https://github.com/NVIDIA/stdexec) (C++ scheduling); [rapidsai/cudf](https://github.com/rapidsai/cudf) (tables on the GPU); [rapidsai/cuml](https://github.com/rapidsai/cuml) (classic machine learning); [rapidsai/cuvs](https://github.com/rapidsai/cuvs) (vector search); [rapidsai/raft](https://github.com/rapidsai/raft) (building blocks for the above)
- **Servers and devices:** [nvidia-holoscan/holoscan-sensor-bridge](https://github.com/nvidia-holoscan/holoscan-sensor-bridge) (sensor hardware); [NVIDIA/gpu-operator](https://github.com/NVIDIA/gpu-operator) (GPUs in Kubernetes); [NVIDIA/k8s-device-plugin](https://github.com/NVIDIA/k8s-device-plugin) (GPUs in Kubernetes); [NVIDIA/nvidia-container-toolkit](https://github.com/NVIDIA/nvidia-container-toolkit) (GPUs in containers); [NVIDIA/open-gpu-kernel-modules](https://github.com/NVIDIA/open-gpu-kernel-modules) (the Linux driver); [triton-inference-server/backend](https://github.com/triton-inference-server/backend) (its plug-in interface); [triton-inference-server/client](https://github.com/triton-inference-server/client) (its client); [triton-inference-server/dali_backend](https://github.com/triton-inference-server/dali_backend) (its image step); [triton-inference-server/server](https://github.com/triton-inference-server/server) (model server); [triton-inference-server/triton_cli](https://github.com/triton-inference-server/triton_cli) (its command line)
