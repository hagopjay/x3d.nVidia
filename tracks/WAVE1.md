# x3d-nvidia-wave1: specification scaffold for three projects

Built 28 Dec 2026 for HagopJay. Target repo: drop the contents into `x3d.loom/` as siblings of `x3d.mol` and `x3d.physics`
(folder names `x3d.rf`, `x3d.fold`, `x3d.acoustic` follow the existing `x3d.<thing>` convention), or keep it as its own repo.

| Track | Project | One-line state |
|---|---|---|
| `x3d.rf` | Sionna RT radio coverage you can walk through | **Gate 0 run, and it changed the pitch:** orientation gradients work, position gradients do not (section "What changed" below) |
| `x3d.fold` | BoltzGen viewer of *published* designs | Spec complete; first ticket is to find where the designs are released (not assumed) |
| `x3d.acoustic` | Auralization spike | T60 estimator, image-source spike and an XSD-valid Convolver gate scene exist; the browser witness needs a headless browser |
| `fieldlayer` | Shared contract and code for scalar fields on geometry | Schemas and a colour map with a derived error bound exist |

## Read in this order
1. `AGENTS.md` (the rules every agent follows, including stop conditions and boundaries)
2. `VERIFIED.md` (what was actually run in this build, with commands, and the corrections to earlier claims)
3. `PLAN.md` (dependency graph, parallel lanes, definition of done for Wave 1, decisions still open), then `APPENDICES.md` (API cheat sheet, derivations, recipes, agent briefs, claims ledger, final insights)
4. `FIELD-LAYER.md`, then the track you were assigned: `x3d.<track>/SPEC.md` and `CARD.md`
5. `TICKETS.yaml` (the work, machine-readable). `python tools/tickets_lint.py` lists what is ready now.

## What changed in the plan because of measurement
- **Placement by gradient is not available for position.** On Sionna RT 2.2.1 (Mitsuba 3.9.1, Dr.Jit 1.5.0, CPU), autodiff through `RadioMapSolver`
  returns exact zeros for transmitter position while central finite differences show a real derivative; orientation autodiff matches finite differences to 0.26%.
  So "where should the antenna go" is a *search* problem over a fast solver, with gradient used for orientation. Receipt: `x3d.rf/gates/receipts/gate0-cpu-llvm-2026-12-28.json`.
- **The image-source shoebox does not match Sabine or Eyring** (they assume a diffuse field). Its mid-decay slope matches the floor-to-ceiling specular family (1.083 s predicted, 1.023 s measured), and the decay is multi-slope: later fit windows give 1.13 to 1.36 s. **A T60 without its fit window is not a measurement.** Reference: the axial formula in `x3d.acoustic/acousticlib/t60.py`.
- **Node names in the final X3D 4.0 are `BufferAudioSource` and `ListenerPointSource`** (the draft names `AudioBufferSource` and `ListenerPoint` fail the XSD), and `Convolver.normalize` defaults to **false**, unlike the Web Audio default of true.

## Layout
```
AGENTS.md  PLAN.md  VERIFIED.md  LICENCES.md  FIELD-LAYER.md  TICKETS.yaml
schemas/            JSON Schemas (field, receipt, design manifest, IR manifest) and examples/
fieldlayer/         colormap.py: value <-> colour with a derived bound and negative controls
tools/              tickets_lint.py, validate_examples.py
tests/              pytest for the above
x3d.rf/             SPEC.md CARD.md gates/gate0_gradients.py gates/receipts/ rflib/tworay.py tests/
x3d.fold/           SPEC.md CARD.md
x3d.acoustic/       SPEC.md CARD.md acousticlib/t60.py gates/{ism_spike.py,make_gate_scene.py,gate_scene.x3d} receipts/
```
Run everything that exists, from this directory: `python -m pytest -q && python tools/validate_examples.py && python tools/tickets_lint.py`
