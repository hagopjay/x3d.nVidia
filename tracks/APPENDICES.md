# APPENDICES

Grades C / L / S as in AGENTS.md. "C" here means run in this build (CPU container, 28 Dec 2026) unless a source is named.

---
## Appendix A. Verified API cheat sheet

### A1. Sionna RT 2.2.1 on Mitsuba 3.9.1 / Dr.Jit 1.5.0 (all C, used by `x3d.rf/gates/gate0_gradients.py`)
```python
import mitsuba as mi, drjit as dr
mi.set_variant("llvm_ad_mono_polarized")        # CPU; "cuda_ad_mono_polarized" on GPU (listed by Mitsuba, not run here)
import sionna.rt as rt
from sionna.rt import load_scene, PlanarArray, Transmitter, RadioMapSolver
scene = load_scene(rt.scene.simple_street_canyon, merge_shapes=True)
scene.frequency = 3.5e9
scene.tx_array = PlanarArray(num_rows=1, num_cols=1, pattern="tr38901", polarization="V")
scene.rx_array = PlanarArray(num_rows=1, num_cols=1, pattern="iso",     polarization="V")
scene.add(Transmitter(name="tx", position=mi.Point3f(0., 0., 10.), orientation=mi.Point3f(0., 0., 0.)))
solver = RadioMapSolver(); solver.loop_mode = "evaluated"      # default is "symbolic"; "evaluated" is what the gradient gate uses
rm = solver(scene, cell_size=(5., 5.), samples_per_tx=400_000, max_depth=3, seed=1)
rm.path_gain                                     # TensorXf, shape (1, 25, 38) on the canyon at 5 m cells
J = dr.mean(dr.ravel(rm.path_gain))              # a Dr.Jit scalar; float(J[0]) to read it
```
Autodiff: `p = mi.Point3f(0.,0.,0.); dr.enable_grad(p); tx.orientation = p; ... dr.backward(J); dr.grad(p)`.
Pitfalls found: `mi.Point3f(*numpy_array)` raises `TypeError` (numpy float64 is not accepted; pass Python floats). The orientation unit is assumed to be radians (L; verify in the Sionna docs before quoting "rad" anywhere user-facing). The gate treats h = 0.05 as that unit.
Package licence: sionna-rt is Apache-2.0 (C, package metadata). Mitsuba, Dr.Jit and pyroomacoustics metadata are empty (S).

### A2. X3D 4.0 Sound nodes, as the XSD accepts them (C: the gate scene validates; draft names are refused)
| Node | Fields used | Notes |
|---|---|---|
| `ListenerPointSource` | `position`, `trackCurrentView` | draft name `ListenerPoint` is refused |
| `SpatialSound` | `location`, `spatialize`, `enableHRTF`, `distanceModel`; children | children are the audio chain |
| `Convolver` | `buffer` (MFFloat), `normalize` (default **false**) | children feed it |
| `BufferAudioSource` | `buffer` (MFFloat), `sampleRate`, `numberOfChannels`, `loop`, `startTime` | draft name `AudioBufferSource` is refused |
Head: `<component name="Sound" level="3"/>`.

### A3. pyroomacoustics 0.11.1 (C)
`pra.ShoeBox(L, fs=16000, materials=pra.Material(energy_absorption=0.2), max_order=N); room.add_source([x,y,z]); room.add_microphone([x,y,z]); room.compute_rir(); ir = room.rir[0][0]`

---
## Appendix B. Derivations and measurements

### B1. Colour-map error bound (implemented, tested)
Piecewise-linear map C(t), speed s on each segment = |dC|/dt. Rounding all three channels to a step h gives a colour error of at most q = (sqrt 3 / 2) h (h = 1/255 for 8-bit, 10^-3 for three decimals). Nearest-table decoding with L entries adds at most s_max / (2 (L-1)). A colour within q of C(t) is within 2q + s_max/(2(L-1)) of C(t') for the nearest table point, so |dt| <= (2q + s_max/(2(L-1))) / s_min. Valid only if no segment is flat and the curve does not pass within the error radius of a far part of itself (check implemented with a declared factor K = 2 for corners).
Measured on an 80 dB range, 8-bit: 0.106 dB against a bound of 0.276 dB. Three decimals over a unit range: 3.7e-4 against 9.6e-4.

### B2. Radio references (implemented in `x3d.rf/rflib/tworay.py`, limits tested)
Friis power gain for isotropic antennas: G = (lambda / (4 pi d))^2. At 3.5 GHz and 100 m this is -83.33 dB (C, computed). The canyon's mean path gain of 2.0e-8 (-77 dB) is plausible for cells tens of metres away, and shadowed cells pull it lower; this is a sanity check, not a witness.
Two-ray: G = (lambda/4pi)^2 |e^(-jk d1)/d1 + Gamma e^(-jk d2)/d2|^2 with d1 = sqrt(d^2 + (ht-hr)^2), d2 = sqrt(d^2 + (ht+hr)^2), grazing angle psi = atan((ht+hr)/d), and for vertical polarisation Gamma = (eps_c sin psi - sqrt(eps_c - cos^2 psi)) / (eps_c sin psi + sqrt(eps_c - cos^2 psi)), eps_c = eps_r - j sigma/(2 pi f eps0).
Limits checked: vacuum gives Gamma = 0 and the direct term only; grazing gives Gamma -> -1; a good conductor gives |Gamma| > 0.999; Gamma = -1 gives the (ht hr / d^2)^2 law, exact to 1.6% at 5 km and 0.02% at 50 km (the residual is the sin^2 expansion).
A real ground (eps_r 15, sigma 0.03 S/m) departs from the ideal far-field law by -3.3% at 5 km; the first-order estimate (1 + Gamma ~ 2 psi eps/sqrt(eps-1) against k Delta) predicts an amplitude error of about 4% (power about 8%), distance independent. Over 20 to 60 m the ripple against the direct path is 5.4 dB (pseudo-Brewster dip near 14 degrees), 0.00 dB for vacuum.

### B3. Reverberation references (implemented in `acousticlib/t60.py`)
Sabine T = 0.161 V / A, Eyring T = 0.161 V / (-S ln(1 - alpha_bar)). Box 10x8x3 m, alpha 0.2: V = 240, S = 268, Sabine 0.721 s, Eyring 0.646 s.
Axial family between parallel walls span L: bounces per second c/(2L), loss -10 log10(1 - alpha) dB per bounce, so T = 60 / ((c/2L) (-10 log10(1-alpha))). Floor-ceiling 1.083 s, y-axial 2.888 s, x-axial 3.61 s.
Measured image-source decay is multi-slope. Order 120, fs 16 kHz, 3.5 s response, peak-to-tail 154 dB:
| Fit window (dB) | T60 (s) | vs floor-ceiling axial |
|---|---|---|
| -5 to -25 | 1.022 | -5.6% |
| -5 to -35 | 1.127 | +4.1% |
| -15 to -45 | 1.263 | +16.6% |
| -25 to -55 | 1.360 | +25.6% |
Reading: the early decay is dominated by the fastest-decaying populous families, the middle by floor-ceiling, and the tail slides toward the slower families. Whether the slope converges to the y-axial value deeper than -55 dB is not measured (S). Consequence for the product: auralization needs the whole decay curve, not one T60.
Estimator (Schroeder backward integration, linear fit of the energy decay curve): worst error on synthetic exponential-noise decays over 20 seeds: 3.5% (T60 0.3 s), 2.2% (0.6 s), 1.9% (1.2 s), 1.1% (2.5 s). Refused below 35 dB peak-to-noise.

### B4. Image-source order rule (derived, then measured)
An image of order n lies at least (n - 1) L_min from the receiver for an axis-aligned box, so all paths up to the fit end are covered when max_order >= c t_fit_end / L_min. With t_fit_end = 0.405 s (EDC at -25 dB), c = 343, L_min = 3: 46.
| max_order | T60 (s) | vs axial |
|---|---|---|
| 10 | 0.406 | -62.5% |
| 20 | 0.775 | -28.4% |
| 30 | 0.967 | -10.7% |
| 40 | 1.017 | -6.1% |
| 52 | 1.023 | -5.5% |
| 60 | 1.023 | -5.6% |
| 80 | 1.022 | -5.6% |
The rule is sufficient, not tight: order 40 is already within 0.6% of the converged value.

### B5. Inline float size (measured)
Generated scene: 697,122 bytes. IR attribute: 48,000 floats, 557,985 characters, 11.62 per float (noise has many exponent forms at 6 significant digits). Source attribute: 14,400 floats, 9.57 per float. With the documented ~10 MB single-tag limit in `x3d_mcp` (S for the exact figure; the docstring exists) one IR attribute holds about 0.86 million samples, 18 s of mono at 48 kHz. A stereo IR in one attribute halves that.

### B6. Monte Carlo and finite-difference protocol (used by the gate)
Noise floor: same configuration, seeds 1..5, relative std of the objective (0.17% at 400,000 samples, canyon). Finite differences use the **same seed** for the plus and minus evaluations (common random numbers); their own spread is measured over several seeds and a derivative counts as real only if |mean| exceeds 3 times that spread. Autodiff versus finite difference uses the smallest step that stays above noise: orientation at h = 0.05 gave 0.26%, at h = 0.2 about 4% (curvature).

### B7. The Convolver identity used by the browser witness
For a source that loops with period P and a downstream chain that is linear and time invariant (panning, gain, distance attenuation), the steady-state output with the Convolver equals the convolution of the output without it with the impulse response: y_with = h * y_bypass. After one IR length has passed the equality holds regardless of when playback started. Compare per channel after cross-correlation alignment. The control (a different IR) must increase the error by at least 10 times.

---
## Appendix C. Recipes for the open tickets

### C1. RF-03 objective study
Same scene, same seeds. For each objective (mean linear gain; mean dB; soft-minimum -T log sum exp(-g_i/T) for a stated T; 5th percentile; fraction of cells above a stated threshold) evaluate on a 2D grid of transmitter x,y at fixed height, plus orientation sweeps. Record for each: noise floor relative to its range, smoothness (is the surface piecewise constant?), position sensitivity versus orientation sensitivity, and the number of local maxima. Pick the objective whose position sensitivity exceeds its noise floor by the largest margin and say which optimiser it admits. Deliverable `docs/objective-study.md` with the tables and the receipt.

### C2. FO-00 release survey checklist
1. Search the BoltzGen repository, its releases, the project site, Hugging Face datasets and the preprint's data-availability text for the released **design structures** (not just example inputs). Record every URL.
2. For each downloadable file: licence text, size, sha256.
3. Record the ranking table's column names verbatim and where per-residue confidence is stored, if anywhere.
4. Record the sensorgram or Kd tables' format and which designs they cover.
5. If designs are not downloadable, write that in `docs/release-survey.md` and stop. Do not run the model.

### C3. AC-04 browser tap (UNRUN skeleton; no browser was available)
```js
// witness.html, executed BEFORE X_ITE starts
const rec = []; let node;
const origConnect = AudioNode.prototype.connect;
AudioNode.prototype.connect = function (dest, ...a) {
  const r = origConnect.call(this, dest, ...a);
  if (dest instanceof AudioDestinationNode && !this.__tapped) {
    this.__tapped = true;
    const ctx = this.context;
    ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([`
      class Rec extends AudioWorkletProcessor {
        process(inputs){ const c = inputs[0]; if (c.length) this.port.postMessage(c.map(x => x.slice())); return true; } }
      registerProcessor('rec', Rec);`], {type: 'text/javascript'}))).then(() => {
      node = new AudioWorkletNode(ctx, 'rec'); this.connect(node);
      node.port.onmessage = e => rec.push(e.data);          // collect 4 s, then POST or expose via window.__rec
    });
  }
  return r;
};
```
Launch Chromium with `--autoplay-policy=no-user-gesture-required`. Record the context sample rate and any console error. Do the same for the bypass scene. Then run the Python comparison of Appendix B7.

### C4. AC-05 real-time factor (UNRUN skeleton)
```js
async function rtf(irSeconds, nodes, fs = 48000, secs = 10) {
  const ctx = new OfflineAudioContext(2, fs * secs, fs);
  const noise = ctx.createBuffer(1, fs * secs, fs); for (const x of [noise.getChannelData(0)]) for (let i = 0; i < x.length; i++) x[i] = Math.random() * 2 - 1;
  const src = ctx.createBufferSource(); src.buffer = noise;
  for (let n = 0; n < nodes; n++) {
    const ir = ctx.createBuffer(1, Math.floor(irSeconds * fs), fs);
    const h = ir.getChannelData(0); for (let i = 0; i < h.length; i++) h[i] = (Math.random() * 2 - 1) * Math.exp(-6.9078 * i / (0.6 * fs));
    const c = ctx.createConvolver(); c.normalize = false; c.buffer = ir; src.connect(c); c.connect(ctx.destination);
  }
  src.start(); const t0 = performance.now(); await ctx.startRendering();
  return secs / ((performance.now() - t0) / 1000);
}
```
Run each cell of the grid several times, report median and spread, record browser and host.

---
## Appendix D. Draft failure-mode entries (numbers to be assigned by counting the table in LOOM-v1.md)
1. **Zero gradient taken as a zero derivative.** Autodiff through the radio map returned exact zeros for position while finite differences showed a real derivative (1.7e-10 per metre, std 1.2e-11 over seeds). Detect with finite differences and their own noise.
2. **numpy scalars into Mitsuba points.** `mi.Point3f(*np.array)` fails; pass Python floats.
3. **Draft node names.** `AudioBufferSource` and `ListenerPoint` fail X3D 4.0; use `BufferAudioSource` and `ListenerPointSource`.
4. **`normalize` default mismatch.** X3D `Convolver.normalize` is false, Web Audio's is true. Set it explicitly.
5. **T60 quoted without a window.** On a multi-slope decay it ranged from 1.02 to 1.36 s depending on the fit.
6. **Diffuse-field formula on a specular room.** Sabine and Eyring were 30 to 40% off for an empty image-source box.
7. **Truncated image-source order.** Order 10 gave a T60 62% low; derive the order from the fit end.
8. **Threshold from intuition.** A horizontal-polarisation intuition (10 dB ripple) met a measured 5.4 dB for vertical polarisation near its pseudo-Brewster angle. Explore, then declare.
9. **Size estimate not derived from the artefact.** 9 bytes per sample was wrong; the generated file gave 11.6.
10. **Package named `src` in two tracks.** Shadows under pytest; use unique package names.

---
## Appendix E. Agent briefs (paste as the first message of a lane)
**Lane A, Field Layer.** Read AGENTS.md, FIELD-LAYER.md, `fieldlayer/colormap.py`, `schemas/field.schema.json`. Do FL-03 then FL-04. Generator in Python writes X3D from a `loom.field/1` descriptor; the round-trip witness reads colours back with a parser that does not share code with the generator and decodes within `colormap.derive_bound`. Controls: edited corner colour refused; out-of-range value flagged. Validate with `x3d_mcp/src/x3d_mcp/validation/schemas/x3d-4.0.xsd`. Write a receipt. Do not touch other tracks.
**Lane B, Radio.** Read AGENTS.md, `x3d.rf/SPEC.md`, `CARD.md`, the Gate 0 receipt, `rflib/tworay.py`. First RF-03 (objective study, CPU), then RF-04 and RF-05 (need Blender 4.2+ and the add-ons; if unavailable write `not_run` receipts and stop those tickets). Position gradients are absent: do not build a gradient placement path. Declare W1 and W2 tolerances in CARD section 4 before running them.
**Lane C, Protein viewer.** Read AGENTS.md, `x3d.fold/SPEC.md`, then `x3d.mol/src/build.py`, `src/witness.py`, `NOTICE.md` in x3d.loom. Do FO-00 only until it is reviewed. If designs are not downloadable, report that and stop. Benign targets only; never run the model.
**Lane D, Acoustic.** Read AGENTS.md, `x3d.acoustic/SPEC.md`, Appendices B3, B5, B7, C3, C4. Do AC-04 and AC-05. If no headless Chromium exists, produce the `witness.html` and the Python comparison, mark the receipt `not_run`, and ask the human to run it once in Chrome. Name the fit window with every T60. Set `Convolver.normalize` explicitly.

---
## Appendix F. Claims ledger
| Claim | Grade | Evidence |
|---|---|---|
| Orientation autodiff matches finite difference (0.26%) | C | Gate 0 receipt |
| Position autodiff is exactly zero while the true derivative is real | C | Gate 0 receipt (FD_y 1.7e-10, std 1.2e-11) |
| Same on CUDA or newer Sionna | S | RF-02 |
| Mean path gain is a poor placement objective | C for this scene | Gate 0 numbers; RF-03 generalises |
| 2603.18026 says positional gradients do not propagate through radio maps | L | search result summary, not read in full |
| Colour-map bound derived and respected | C | `tests/test_colormap.py` |
| Two-ray model correct in its limits | C | `x3d.rf/tests/test_tworay.py` |
| Two-ray model agrees with Sionna | S | W1 not run |
| ISM mid-decay matches floor-ceiling axial to -5.6% | C | `receipts/ism-box-10x8x3.json`, B3, B4 |
| X3D draft node names refused, final names valid | C | gate scene run |
| X_ITE plays the Convolver chain correctly | S | AC-04 |
| ConvolverNode real-time cost acceptable | S | AC-05 |
| Released BoltzGen designs are downloadable | S | FO-00 |
| 6 of 9 novel targets with 15 or fewer designs | C | preprint, project page (not re-run) |
| SONIC 100% on 50 real motions; Earth-2 Nowcasting CONUS-only; medical physics sim open-sourced July 2026 | C/L | earlier dossier; out of Wave 1 |

---
## Appendix G. Reproduction
Environment: Linux container, CPU, Python 3.12.3; packages installed with `pip install --break-system-packages sionna-rt pyroomacoustics lxml jsonschema pyyaml pytest numpy scipy` (sionna-rt 2.2.1, mitsuba 3.9.1, drjit 1.5.0, pyroomacoustics 0.11.1).
```
python -m pytest -q                         # 24 tests
python tools/validate_examples.py           # 8 checks
python tools/tickets_lint.py                # 33 tickets
python x3d.rf/gates/gate0_gradients.py --out x3d.rf/gates/receipts/gate0-<host>-<date>.json    # ~15 s on CPU
python x3d.acoustic/gates/ism_spike.py --out x3d.acoustic/receipts/ism-box-10x8x3.json
python x3d.acoustic/gates/make_gate_scene.py --xsd <x3d_mcp>/src/x3d_mcp/validation/schemas/x3d-4.0.xsd
```
Gate 0 takes about 15 s because the solver is fast at this size; on a larger scene or with more samples budget accordingly.

---
## Appendix H. Final insights

1. **The most valuable result of the whole exercise was a negative one.** Measuring position gradients before writing the product spec changed "differentiable antenna placement" into "autodiff for orientation, search for position". That would have been a month of wrong building. Every pitch sentence of the form "X can be differentiated" deserves a 15-second gate.
2. **Autodiff returning zero is not evidence of zero.** The honest test pairs autodiff with a finite difference whose own noise is measured. Without the seed-to-seed spread, a derivative of 1.7e-10 next to a noise std of 3.4e-11 in the objective would have been dismissed.
3. **The objective, not the optimiser, decides whether placement works.** Per realistic step the mean gain moves 7.1% for a 0.05 rad tilt and 1.7% for a 2 m move (the raw derivatives, 2.9e-8 per radian and 1.7e-10 per metre, differ by about 170 times but have different units). Expect percentile or coverage objectives to carry the product, and expect them to be non-smooth, which favours search anyway.
4. **Every reference formula has a validity domain, and your tests must know it.** Sabine and Eyring failed for an empty specular box by 30 to 40%; the axial formula holds for one window; the far-field two-ray law holds only past a distance set by the sin^2 expansion. Writing the limiting-case tests found two wrong assumptions of mine within minutes.
5. **A single T60 is a lossy summary.** The image-source decay is multi-slope (1.02 to 1.36 s by window). For listening, the curve matters; for validation, the window must be stated. This is the strongest argument for keeping the impulse response, not a reverberation time, as the file's payload.
6. **The browser is the real unknown for the acoustic spike, not the GPU.** Whether X_ITE's Convolver reproduces offline convolution is a yes/no test that needs one headless run. The GPU only enters if the measured real-time factor fails at the target configuration. Do the cheap test first.
7. **Normalisation defaults are the quietest bug in the audio chain.** X3D false, Web Audio true. Peak-normalise in the generator and set the flag explicitly.
8. **Size limits are measured, not assumed.** My first estimate of the inline-float cost was 20% low. Read the number off the generated file, and keep the IR in a separate hashed asset when it approaches the single-attribute limit.
9. **One field contract serves three projects.** The Field Layer (descriptor, derived-bound colour map, round-trip witness, receipt) is what makes radio maps, aerodynamic pressure and weather rasters the same engineering problem. Its colour map, tested to 0.106 dB on an 80 dB range, is the part of Wave 1 that other projects will reuse first.
10. **The protein track is gated by a fact I could not find, so the spec says so.** Where the released designs live is S. The right behaviour for an agent is to find out on day one and stop if the answer is no. The safer design choice, viewing published designs of benign targets, is also the one that needs no GPU and no model run.
11. **Your claims about existing assets are now the largest unverified item.** The G1 rig in Blender, the car link and the 16-minute wind run could not be found in any repo I could clone. Point the agents at them early; three of the eight projects get cheaper if they exist.
12. **Process insight: tests with controls caught more of my errors than reading did.** Five wrong statements in this scaffold (9 bytes per sample, "exact late tail", 10 dB ripple, a too-tight injectivity limit, and a 170-times comparison that mixed units) were found by measurement or a failing control, or on a second look at the numbers, not by the first review. The rule "write the negative control first" earned its place in AGENTS.md.
