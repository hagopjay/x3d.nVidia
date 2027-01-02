# What NVIDIA's ecosystem means for X3D

*1 January 2027. The repository list, with a verdict on each, is [`ECOSYSTEM.md`](../ECOSYSTEM.md). Facts there are read by machine; the judgements here are ours.*

## Short answer

Yes, it is useful. NVIDIA now makes a great many 3D objects with working parts: robots, appliances, machines. They all end in OpenUSD, and moving their parts takes Isaac Sim, Omniverse or Newton. Among the first 356 repositories we listed, we found none that opens such an object in a plain web page with its joints live. X3D has had the nodes for that as an ISO standard for decades, so this repository now does it: [`docs/USD-TO-X3D.md`](USD-TO-X3D.md).

That gives X3D a clear job on NVIDIA's ground: **the page where a simulated object can be handled by anyone.** It fits move M5 in `STRATEGY.md`, and it does not ask anyone to leave USD.

## Where NVIDIA meets X3D

| Part of the ecosystem | What is there | X3D's place |
|---|---|---|
| **Making objects** | USDCraft, usd-content-agents, CAD and robot converters | every one of them ends in USD with joints, which we can now open in a page |
| **Physics** | Newton, Warp, PhysX | independent judges of X3D physics. All three run on an ordinary processor for this work |
| **Checking** | usd-validate, SimReady Foundation | rules x3d_mcp can answer before export |
| **Rendering** | ovrtx, ANARI with barney, the Vulkan glTF and splat viewers | reference pictures for X3D browsers. Most need an RTX card |
| **Capture and splats** | 3DGRUT, Lyra, ViPE | sources for X3D 4.1 splats. Our splat writer and NVIDIA's agree to rounding |
| **People** | Kimodo, ARDY | motion from text, a natural source for H-Anim |
| **Live robots** | nvblox, ROS 2 control on MuJoCo | X3D as the light web view |
| **Agents** | NVIDIA skills, NeMo Gym, Kit's MCP servers | x3d_mcp as a tool and as an exact scorer |
| **Model training and serving, Kubernetes, data tables** | TensorRT, Megatron, Triton, RAPIDS and more | no X3D job. Listed so nobody has to look again |

## The second job, added 2 January 2027: showing what simulations found

The first job was handling objects. The second is **seeing and hearing results**: radio coverage, wind, weather, sound, motion. NVIDIA's engines for these mostly write arrays, images and notebook previews. One contract now carries any such numbers into X3D with proof that the picture still holds them, and the first two tracks have results. The eight tracks, ordered by what they add to X3D, are in [`tracks/README.md`](../tracks/README.md).

This is the part of the repository that can outgrow the rest, so it is built to: a track is one folder with a question, a work list and receipts, and a new engine adds a folder, not a new viewer.

## What is changing at NVIDIA

- **Omniverse is coming apart into small libraries.** Rendering, physics, sensors, storage and streaming are each a Python package now. That helps us: we can use one piece without installing the whole platform.
- **Physics is open.** Newton belongs to the Linux Foundation, and Isaac Sim's source is public.
- **Things are retired quickly.** 63 of the 356 repositories are archived, deprecated or moved. Much of the GameWorks group is history; PhysX, Flow and Blast live on under Omniverse. Build on packages with releases, and check the list before starting.
- **The web route on offer is streaming.** NVIDIA draws on a server and sends pictures to the page. X3D sends the object itself. The first suits photoreal scenes; the second suits anything that must be cheap, linkable or offline.

## What to do next, in order

1. **USDCraft objects as X3D pages.** Convert a batch of its published objects and count what is lost. Writing new objects needs an OpenAI key and a budget.
2. **CAD in.** `usd-convert-cad`, then our converter: an engineer's STEP file becomes a page.
3. **Two judges instead of one.** The crossing (Q18, 24 December) already runs X3D through `ovphysx` on an ordinary processor and passes nine of nine exact references. Use it as a second judge beside Newton for these converted objects.
4. **Behaviour proposals.** Take the measured mapping to OpenUSD-proposals and the AOUSD interactivity group.
5. **Motion for H-Anim** from Kimodo.
6. **The RTX frame** from `ovrtx` (Q5), when there is an RTX card.

## Cautions

- **Licences differ inside one family.** PhysX's source is BSD, but the ready-made `ovphysx` package is under NVIDIA's Omniverse licence, as are ovrtx, ovstage and ovsensors. Read before shipping.
- **USDCraft runs the Python a model writes, with no sandbox.** Run it in a container.
- **The DREAM Lab is building a C++ USD and X3D translator** for geometry, materials and lights. We found no mention of joints in it. Offer this work and its tests rather than compete.
- **X3D is not a replacement for USD here.** It is where USD's moving objects can be shown.

## What was not checked

- Nothing needing a graphics card was run: ovrtx, Isaac Sim, USDCraft's own physics tests, splat training.
- GitHub would not give a full listing from here. NVIDIA's main organisation has hundreds of repositories, and only those named in the brief or known to touch 3D are listed. About half of the NVIDIA-RTX group and a few from Omniverse and GameWorks may be missing. `python tools/ecosystem.py find` prints them from any ordinary machine.
- "Watch" and "skip" verdicts rest on each repository's own description, not on running it.

## Keeping it current

`python tools/ecosystem.py scan` takes under a minute, needs no account, and prints what changed: new releases, retirements, licence changes, and new commits in what we use. Run it monthly, and before building on anything NVIDIA.
