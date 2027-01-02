# Study card: x3d.acoustic spike

## 1. Question
Does one X3D file with an inline impulse response reproduce, in X_ITE, the sound that offline convolution predicts, at a cost a CPU can carry?

## 2. Prior art
arXiv 2509.04390v2 (GPU partitioned convolution for loudspeaker auralization, C/L). X3D 4 Sound component (C). pyroomacoustics image-source method (C, run). Sabine and Eyring (textbook) with the caveat measured in this spike.

## 3. Method
AC-01..AC-03 (done), AC-04 browser witness, AC-05 RTF grid, AC-06 second renderer, AC-08 report.

## 4. Thresholds (declared)
| Quantity | Bound | Set |
|---|---|---|
| T60 estimator error on synthetic decays | at most 10% (measured worst 3.5%) | after the exploration in section 5 |
| Estimator refusal | peak-to-noise below 35 dB | before the run |
| ISM vs axial reference at converged order | **DECIDE**: measured -5.6% at order 60 with the T20 window; decide the bound before the geometry-based stage | pending |
| Browser NRMSE (match) | **DECIDE** after five repeats of match and control; control must exceed match by at least 10x | pending |
| RTF safety factor | at least 4 | before the run |

## 5. Exploration log (28 Dec 2026, CPU)
- Estimator on exponential-noise decays, 20 seeds each: worst error 3.5% (0.3 s), 2.2% (0.6 s), 1.9% (1.2 s), 1.1% (2.5 s).
- ISM 10x8x3 m, alpha 0.2, fs 16 kHz: order 10: 0.406 s; 20: 0.775 s; 40: 1.017 s; 60: 1.023 s. References: Sabine 0.721, Eyring 0.646, axial 1.083. Converges to the axial value for that window, not to Sabine/Eyring; later windows give 1.127, 1.263, 1.360 s (multi-slope decay).
- Gate scene: 697 kB, XSD 4.0 valid; draft-name control refused.

## 6. Witnesses
Estimator controls (noise refused, absorption shortens T60); axial hand value; browser witness with different-IR control; RTF grid; swap discontinuity with no-crossfade control.

## 7. Risks
SPEC.md section 10.

## 8. Evidence
`receipts/ism-box-10x8x3.json`, `gates/gate_scene.manifest.json`, `tests/test_t60.py`, `../VERIFIED.md`.

## 9. Decisions
`normalize` is always explicit. IR is peak-normalised in the generator. Axial formula is the ISM reference for the -5 to -25 dB window only; every T60 names its window. Spike ends in a go / no-go report.
