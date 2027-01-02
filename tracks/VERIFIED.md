# What was actually run when this scaffold was built (28 Dec 2026)

Environment: Linux container, CPU only, Python 3.12.3, no GPU, no browser. Every line is C unless marked.

| Check | Command | Result |
|---|---|---|
| Schemas and examples valid, with a control per schema | `python tools/validate_examples.py` | 8 of 8 OK |
| Colour map: 8-bit round trip over an 80 dB range | `pytest tests/test_colormap.py -s` | measured 0.106 dB, derived bound 0.276 dB |
| Colour map: 3-decimal round trip | same | measured 3.7e-4 of range, derived bound 9.6e-4 |
| Colour map controls: flat segment, looping map, channel above 1 | same | all three refused |
| T60 estimator on synthetic decays (20 seeds each) | `pytest x3d.acoustic/tests -s` | worst error 3.5%, 2.2%, 1.9%, 1.1% at T60 0.3, 0.6, 1.2, 2.5 s |
| Estimator refuses a noisy decay | same | refused at 15 dB peak-to-noise (limit 35 dB) |
| Image-source shoebox 10x8x3 m, alpha 0.2 | `python x3d.acoustic/gates/ism_spike.py` | T60 1.023 s at order 60; Sabine 0.721, Eyring 0.646, axial floor-ceiling 1.083 (-5.6%) |
| Convolver gate scene | `python x3d.acoustic/gates/make_gate_scene.py --xsd .../x3d-4.0.xsd` | XSD 4.0 valid, 697 kB; draft node names refused |
| Sionna gradient gate | `python x3d.rf/gates/gate0_gradients.py --out ...` (CPU, `llvm_ad_mono_polarized`, 14.8 s) | orientation AD vs FD relative error 0.26%; position AD exactly 0.0, FD_y 1.7e-10 +- 1.2e-11 (real), FD_x not above noise; MC noise floor 0.17% |
| Ticket DAG | `python tools/tickets_lint.py` | 33 tickets, 6 done, no cycles; control: a cycle is refused |
| Two-ray model limits (vacuum gives Friis, grazing gives -1, conductor gives |G|>0.999, ideal far field exact to 0.1% at 50 km, ground ripple 5.4 dB vs 0.00 dB) | `pytest x3d.rf/tests` | pass; two of my first thresholds were wrong and were corrected from the measurement |
| ISM order sweep and fit-window sweep | see appendix B4, B3 | converged at order 40 to 52; window-dependent T60 1.02 to 1.36 s |
| Whole suite | `python -m pytest -q` | 24 passed |

**Not run, and why:** the X_ITE browser witness (no browser in this environment), any CUDA run, Blender export (Blender not installed here), any BoltzGen download (release location not yet found), the `x3d_mcp` semantic validator (only the XSD was used).

## Corrections to the earlier dossier (`x3d-nvidia-rd-legwork.md`)
1. It named the draft Sound nodes `AudioBufferSource` and `ListenerPoint`. In X3D 4.0 they are `BufferAudioSource` and `ListenerPointSource`. C (XSD refused the draft names).
2. It rated "gradient with respect to transmitter position through the radio map" as unverified. Now measured: **absent on Sionna 2.2.1**; orientation present. C for this scene and version.
3. It suggested Sabine/Eyring as the reference for an image-source shoebox. They are not valid there; use the axial reference for the mid-decay window and always name the window (later windows are slower). C. An earlier draft of this scaffold also called the axial value an "exact late-tail reference" and gave the inline-float cost as 9 bytes; both were wrong and are corrected (measured 11.6 bytes per noise sample, 10 MB near 18 s mono at 48 kHz).
4. It said X_ITE support for the Sound nodes was unverified. The X_ITE node list includes the Sound component (Convolver, BufferAudioSource, ListenerPointSource, SpatialSound), L from its documentation site; behaviour is still to be measured (AC-04).

## Since then (2 January 2027)
The browser witness, the real-time factor and the x3d_mcp semantic check have now been run, and the gradient gate was repeated on a second machine. Results: `README.md` here, `x3d.acoustic/docs/spike-report.md`, and the receipts in the repository's `receipts/`.
