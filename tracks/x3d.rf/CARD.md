# Study card: x3d.rf (follow kit/templates/SCIENCE-STUDY-CARD.md headings when copying into x3d.loom)

## 1. Question
Can a Blender-built building be solved with Sionna RT and shown in X3D such that the displayed field equals the solver field within a derived bound, and can an optimiser move the transmitter to improve a stated objective?

## 2. Prior art
Sionna RT paper (differentiable ray tracing on Mitsuba 3, L). A 2026 IEEE 802.11 contribution reproduced a commercial-tool scenario with Sionna RT 2.0.1 via Blender to Mitsuba XML (L). SceneBaker (arXiv 2608.04546) on programmatic scene generation (L). Blender-Sionna-Bridge (GPL-3.0) validates the architecture (C, read earlier). A maintainer example in NVlabs/sionna discussion 1125 shows autodiff through the radio map for transmitter orientation with `loop_mode = "evaluated"` (L). arXiv 2603.18026 states positional gradients do not propagate through the radio map operator (L; now confirmed here for 2.2.1).

## 3. Method
Gate 0 (done) then the tickets in TICKETS.yaml. Fixed seeds, common random numbers for finite differences, receipts for everything.

## 4. Thresholds (declared)
| Quantity | Bound | Set |
|---|---|---|
| Orientation AD vs FD relative error | at most 2% at h = 0.05 rad | after the exploration in section 5 |
| "Real derivative" via finite differences | mean exceeds 3 times its seed-to-seed std | before the run |
| Colour-map round trip | the derived bound from `fieldlayer/colormap.py` (0.276 dB at 8-bit over 80 dB) | before the run |
| W1 two-ray agreement | reference exists (`rflib/tworay.py`, limits tested); **DECIDE**: set from the seed-variance experiment at the chosen sample count, written here before W1 runs | pending |
| W2 translation agreement | **DECIDE**: noise floor times a stated factor | pending |
| W7 optimiser margin | exceeds the noise floor of the objective (measured 0.17% for mean gain on the canyon scene) | before the run |

## 5. Exploration log (measured 28 Dec 2026, CPU, 400,000 samples)
- Noise floor: mean 2.03e-8, relative std 0.17% (5 seeds).
- Orientation (y component): AD 2.904e-8, FD 2.896e-8 at h = 0.05 (0.26%); in an earlier exploratory run FD at h = 0.2 was 4% off (curvature), so the bound was set to 2% at the smaller step.
- Position: AD exactly zero; FD along y 1.7e-10 consistent across h = 0.5, 2, 5 and across seeds (std 1.2e-11); along x within noise.
- Therefore the bound of 2% was chosen after seeing these numbers; a re-run must meet it.

## 6. Witnesses
See SPEC.md section 6 (W1 to W7), each with a control.

## 7. Risks
See SPEC.md section 7.

## 8. Evidence
`x3d.rf/gates/receipts/gate0-cpu-llvm-2026-12-28.json`, `../VERIFIED.md`.

## 9. Decisions
Hybrid optimiser (orientation by autodiff, position by search). Re-open on CUDA or a new release (RF-02).
