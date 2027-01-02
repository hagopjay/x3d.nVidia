# Tracks: NVIDIA science and simulation, shown in X3D

Each track takes one NVIDIA engine and ends in an X3D file anyone can open. They share one contract for numbers on surfaces, the **Field Layer** ([`FIELD-LAYER.md`](FIELD-LAYER.md)): the producer writes `field.json` plus raw values, a generator writes X3D, and a separate reader proves the colours on screen still hold the producer's numbers.

Ordered by what each adds to X3D. The order is a judgement.

| | Track | NVIDIA engine | What X3D gains | State | Needs |
|---|---|---|---|---|---|
| done first | [`x3d.rf`](x3d.rf/SPEC.md) radio coverage | Sionna RT | measured fields on the ground, clickable | ✅ scene: `scenes/nvidia/radio-street-canyon.x3d` | CPU |
| 1 | [`x3d.aero`](x3d.aero/SPEC.md) wind on a car | DoMINO in PhysicsNeMo, next; first run used our own solver | fields on any surface: heat, stress and weather reuse it | ✅ first run: four scenes, `scenes/nvidia/wind-*.x3d`; AE-03 next | 40 GB GPU for DoMINO |
| 2 | humanoid motion | SONIC, Kimodo, GEM | the H-Anim standard driven by robot policies (Q15) | G1 already in X3D in the two-humanoids project | to be measured |
| 3 | a room as robot training ground | 3DGRUT, Isaac Sim | one file with a splat scan and solid surfaces | splat bridge exists (ATLAS section 1) | NVIDIA GPU to train |
| 4 | [`x3d.acoustic`](x3d.acoustic/docs/spike-report.md) a building you hear | none needed so far | the Sound component proven in a browser | ✅ go; AC-10 next | CPU |
| 5 | local weather | Earth2Studio | fields over time on Geospatial terrain | after FL-07 | GPU |
| 6 | [`x3d.fold`](x3d.fold/SPEC.md) designed proteins | BioNeMo; BoltzGen itself is MIT, not NVIDIA's | provenance shown in the scene | FO-00 first: find downloadable designs | CPU |
| 7 | surgery viewer | Isaac for Healthcare | a teaching scene | education only, no patient data | 16 GB RTX GPU, 48 recommended |

`TICKETS.yaml` is the work list; `python tools/tickets_lint.py` prints what is ready. The plan as first written is [`WAVE1.md`](WAVE1.md), and the research behind all eight is [`DOSSIER.md`](DOSSIER.md).

## House rules here

The repository's [`AGENTS.md`](../AGENTS.md) wins where the two differ: receipts go in the top `receipts/` folder with its naming, and new NVIDIA repositories go in `ecosystem/catalogue.tsv`. From this folder's own `AGENTS.md`, keep the grades, thresholds set before a run, and a control that must fail.

## Corrections to the dossier (2 January 2027)

- **SONIC's video, text and music generator is released.** GENMO was renamed GEM: `NVlabs/GENMO` and `NVlabs/GEM-X`.
- **The G1 robot, the car and the wind run exist.** They are in the project's files (two-humanoids, gobbler-gt), not in a GitHub repository. In the wind run, a body of known drag came out twice too high, so use it to compare shapes, not for absolute drag.
- **The antenna result holds on a second machine.** Position gradient exactly zero, aim right to 0.26% (`receipts/rf-20270102-gradient-cpu.json`).
- **"Fixed seed gives an identical hash" is not true of Sionna on a CPU.** The same seed repeats to 0.00001 dB, not bit for bit. Compare with a tolerance. A different seed can move a single weak cell by 6 dB.
- **The best mast depends on the question.** In the canyon, mast 3 covers the most ground (62% at -85 dB or better) and mast 4 has the best weakest spots (-96 dB). Average gain separates the six by only 1.3 dB.
- **Our wind solver had an odd-even wobble.** Air caught in gaps one cell wide swung the force count by as much as the drag itself. Fixed in `x3d.aero`; the earlier wind film's run was not checked for it.

## Run

```bash
pip install -e ".[dev,tracks]" && pytest -q tracks      # from the repository root
pip install "sionna-rt==2.2.1" && python tracks/x3d.rf/gates/solve_canyon.py --out tracks/x3d.rf/fields/canyon   # 12 s on 4 cores
python tracks/x3d.rf/make_canyon_scene.py --fields tracks/x3d.rf/fields/canyon --out scenes/nvidia/radio-street-canyon.x3d
cd tracks && python -m fieldlayer.witness_roundtrip ../scenes/nvidia/radio-street-canyon.x3d x3d.rf/fields/canyon/mast-*
```
