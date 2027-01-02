# PLAN: Wave 1 sequencing, lanes and definition of done

## Lanes (can run in parallel; owners only touch their directory)
| Lane | Tickets | Needs | Blocked by |
|---|---|---|---|
| A. Field Layer | FL-03, FL-04, FL-05 | Python, XSD from x3d_mcp | nothing (FL-01, FL-02 done) |
| B. Radio | RF-03, RF-04..RF-07, RF-08, RF-09, RF-10, RF-11 | Python CPU is enough for everything but RF-02 | RF-10 needs FL-03; RF-05..07 need Blender 4.2+ |
| C. Protein viewer | FO-00 .. FO-07 | network; Python; X_ITE | FO-00 gates the rest (does a downloadable release exist?) |
| D. Acoustic spike | AC-04..AC-08 | headless Chromium (or a human with Chrome) | AC-04 and AC-05 need a browser |

Ready now (from `tools/tickets_lint.py`): FL-03, RF-02 (needs CUDA), RF-03, RF-04, RF-08, FO-00, AC-04, AC-05.

## Merge order
Schemas and `fieldlayer/` first (already merged here). Then FL-03 before RF-10. FO and AC lanes are independent of FL except for the receipt schema.

## Definition of done for Wave 1
1. **Radio:** one scene (generated Blender room) goes Blender to Mitsuba XML and to X3D with a geometry-equality witness; a radio map is shown in X_ITE with a round-trip witness inside the derived colour bound; physics witnesses (two-ray, translation, material control, determinism) pass with tolerances declared beforehand; the optimiser moves an antenna and beats a random-walk baseline by more than the noise floor.
2. **Protein viewer:** three published designs of benign targets shown with a three-tier provenance legend; interface sets agree between two implementations; all negative controls fail as designed; or FO-00 records that no downloadable designs exist and the track stops there.
3. **Acoustic spike:** go / no-go report against the criteria in `x3d.acoustic/SPEC.md` section 8 with a receipt for each.
4. Every asset has a receipt; every claim in a user-facing page carries a grade.

## Decision log (append only; newest last)
- 2026-12-28: Position gradients through `RadioMapSolver` are absent (Gate 0). Placement uses search; orientation uses autodiff. Revisit at RF-02 (CUDA) and on each Sionna release.
- 2026-12-28: Image-source reference is the axial formula for the -5 to -25 dB window, not Sabine/Eyring; every T60 states its window.
- 2026-12-28: X3D 4.0 final node names are used everywhere (`BufferAudioSource`, `ListenerPointSource`).
- 2026-12-28: BoltzGen track visualises published designs only. No design generation in this tree.
- 2027-01-02: Moved into x3d.nVidia as `tracks/`. Grid cells are drawn as flat quads, not corner averages, so the file holds the solver's own numbers (FL-03, FL-04).
- 2027-01-02: Acoustic spike is a go. Sources travel as a `data:` WAV in `url`, and a Script re-sends the response once, until X_ITE changes.
- 2027-01-02: Question 1 answered: a card of the RTX 6000 class will be rented. Order of work: `docs/GPU-RUNLIST.md`.

## Open questions for the human
1. Which GPU and memory do you have? RF-02 and everything in Wave 2 depend on it.
2. Is the existing `x3d.mol` viewer the right home for design layers, or should `x3d.fold` have its own viewer?
3. Is a GPL-3.0 add-on dependency acceptable for the Blender-side steps of RF-05..RF-07 (they call the add-on as a separate process)?
4. Is a human with Chrome acceptable for AC-04 until headless Chromium is available to the agents?

## Risk register
| Risk | Likelihood | Effect | Mitigation |
|---|---|---|---|
| Position gradient stays absent | high (measured) | no gradient placement | search optimiser, orientation by autodiff; objective study RF-03 |
| MC noise hides small effects | medium | false conclusions | seed-variance floor before any comparison; common random numbers |
| Blender frame mix-ups (Z-up vs Y-up) | high | silently rotated scenes | RF-05 marker measurement before anything else |
| IR too large for the XSD or libxml2 start-tag limit | medium | validator refuses scene | AC-04 note: measure the size at which `x3d_mcp` validation fails; fall back to a WAV via `url` if the Convolver accepts it (S) |
| Released designs not downloadable | unknown | track stops | FO-00 decides on day one |
| Browser autoplay blocks audio | high | witness hangs | headless flag `--autoplay-policy=no-user-gesture-required`; click gesture in the page |
