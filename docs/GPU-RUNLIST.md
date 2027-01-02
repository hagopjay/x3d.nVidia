# What to run when a graphics card is rented

*2 January 2027. Nothing here has been run. Times are left out because none was measured; write them in as they come.*

## The card

| Card | Memory | Verdict |
|---|---|---|
| RTX PRO 6000 Blackwell | 96 GB | the one to rent; on NVIDIA's tested list for the DoMINO service, per the dossier's reading of its support matrix |
| RTX 6000 Ada | 48 GB | above DoMINO's 40 GB floor, not on that list |
| Quadro RTX 6000 | 24 GB | too small for DoMINO |

An x86 machine, not ARM: DoMINO's service does not support ARM. Cards without ray-tracing cores (A100, H100) cannot do steps 5 and 6. First command on the machine, and into every receipt: `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`.

## Order: quick checks first, so a bad machine is found early

| | Run | Ready today? | Ends in |
|---|---|---|---|
| 1 | Sionna on CUDA: `tracks/x3d.rf/gates/gate0_gradients.py --variant cuda_ad_mono_polarized` (RF-02) | **yes** | does position have a gradient there? |
| 2 | Newton judge on CUDA: Q13's open half (`newton/README.md`) | after a look at its runner, which has only used `cpu` | same answers as the CPU, or not |
| 3 | DoMINO on our car shapes (Q22, AE-03) | **yes, inputs ready**: `tracks/x3d.aero/make_stl.py` writes one closed STL per shape, and our own ranking is in `receipts/aero-20270102-shapes.json` | does it rank shape changes the way our solver does? |
| 4 | SONIC on the G1, then motion to X3D (Q15) | no: needs the motion writer | a G1 performing in a page |
| 5 | The same X3D scenes drawn by RTX and by X_ITE (Q5, Q6, Phase 3 D4) | needs the install checked | a measured light ratio, splats side by side |
| 6 | TouchSensor behaviour in Kit (Phase 3 D7) | needs the owner's yes | one pattern moves from lost to carried |
| 7 | 3DGRUT on a set of photos of one object, then X3D (Q4) | no: needs the photos. An object first, not a room, for privacy | a splat scene with solid surfaces |
| 8 | One Earth-2 storm forecast | no: needs FL-07 for rasters, and a place | weather moving over terrain |

Steps marked "no" are prepared on an ordinary machine before the card is paid for. Receipts go in `receipts/` as they finish: a rented machine is erased.
