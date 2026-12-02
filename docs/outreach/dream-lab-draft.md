# DRAFT, not sent: note to the UND DREAM Lab (X3D ⇄ USD translator)

*Status: draft for the owner. Nothing has been sent. Channel to decide: x3d-public reply on the July thread, or direct email. To: Aaron Bergstrom, Ryker Ellingworth; cc Don Brutzman.*

---

**Subject:** A conformance pack for the X3D ⇄ USD translator

Hi Aaron, Ryker,

Thanks for the July update and the Web3D 2026 talk on X3DCPPSAIL and the USD translator. We've been working on the same bridge from the other side, in Python: X3D → OpenUSD for scene and metadata, RigidBodyPhysics → UsdPhysics, and GaussianSplats → ParticleField3DGaussianSplat. NVIDIA's own validators (OpenUSD, the Omniverse Asset Validator, SimReady) judge the output.

One piece may help your plugin directly: a **translator-neutral conformance pack**. It is a set of small X3D fixtures plus checks that read only USD facts: prim types, API schemas, attribute values, units, and a bounding box that works with either up axis. Any translator runs through it with a command line such as `"your-tool {in} {out}"`, and it writes a JSON receipt with pass/fail per check. Our own converters pass the scene and splat cases today. The physics cases are written. A "translator" that writes an empty stage fails every case, which is what tells us the pack isn't fooled by valid-but-wrong files.

Repo: https://github.com/hagopjay/x3d.nVidia, `conformance/` and `docs/X3D-USD-MAPPING.md`. The Phase 1 branch is not public yet.

Two questions:
1. Would a run of the pack against your plugin be useful? Your fixtures (robot arm, spiral tower, solar system) would make good additions.
2. Up axis: we see Y up (X3D's frame) in one converter and Z up (SimReady's) in another. Which does the plugin write? The pack accepts both, as long as the geometry agrees with the declared axis.

Best,
Jason

---

*Before sending: confirm the branch is pushed, or attach the receipt; the owner signs.*
