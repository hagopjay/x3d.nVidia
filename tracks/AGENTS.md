# AGENTS.md: operating contract for any agent working in this tree

You are continuing work specified by a human who wants measured, reproducible results. These rules are short on purpose.

## Rules
1. **Generator, not file.** Every X3D, JSON receipt and field file is written by a script that is committed beside it. Never hand-edit a generated file; edit the generator and rerun.
2. **Grade every claim C / L / S.** C = you ran it or read the primary source this session. L = secondary source or reasoned. S = not verified. Write the grade next to the claim. Never upgrade a grade without a receipt.
3. **Declare thresholds before the run.** Put the pass bound in the study card (`CARD.md` section 4) before you measure. If exploration is needed to choose a bound, record the exploration and say the bound was set after it (as `x3d.rf/CARD.md` does).
4. **Every witness has a control that must fail.** A test that cannot fail proves nothing. Write the negative control first.
5. **Valid is not visible.** An XSD-valid scene can render black. Capture frames; retake a black frame, never score it. Open the browser console and record errors.
6. **A receipt beside every asset**, validating against `schemas/receipt.schema.json`: tool versions, generator script sha256, file sha256, seed, host (CPU, GPU), and each gate with result and grade. `not_run` is a legal result; a faked pass is not.
7. **Units and frames are measured, not assumed.** Blender is Z-up, X3D is Y-up. Metres. Record both in the descriptor. Use marker objects to measure a frame conversion.
8. **Do not paper over a missing resource.** No GPU, no browser, no network: write the receipt as `not_run` with the reason and stop that ticket. Do not substitute a different test and call it the same gate.
9. **Stay in your track.** Edit only the directory of your ticket plus the shared files the ticket names. Changes to `schemas/` or `fieldlayer/` need a note in `PLAN.md` decision log.
10. **Unique Python package names per track** (`acousticlib`, `rflib`, `foldlib`, `fieldlayer`). Never create a package called `src`: two tracks doing so shadow each other under pytest.
11. **Lint before merge:** `python tools/tickets_lint.py`, `python -m pytest -q`, `python tools/validate_examples.py`.

## Stop conditions (stop and write a note for the human)
- A licence you cannot read, or a dependency that would put GPL-3.0 code into a non-GPL repo, or the reverse. `x3d-blender-io` is GPL-3.0: call it as a separate process or exchange files; do not copy third-party code into it.
- Any real patient data, personal photos or other people's private data.
- A request to run new protein design against a pathogen- or toxin-related target. This tree only *visualises published designs* of benign targets (see `x3d.fold/SPEC.md` section 9).
- Hardware control of a physical robot or any real-world actuator.
- A measured result that contradicts the spec. Record it, do not massage it. (Gate 0 did this; see README.)

## Repo conventions to follow (read the originals first)
- `x3d.loom`: `LOOM-v1.md` (laws, ten-step loop, grades), `kit/templates/` (study card, gate checklist, report-in, handoff), `kit/loom` witnesses, `SCIENCE-PLAYBOOK.md` (witness patterns), the Blender bake-stage recipe (per-corner colour, unlit, sRGB applied in Python, channels at most 1, ROUTEs after nodes).
- `x3d_mcp`: `src/x3d_mcp/tools/claims.py` and `scene_evidence.py` for the receipt idiom; validation lives in `src/x3d_mcp/validation/`.
- Failure modes: continue the numbering in `LOOM-v1.md` (count the existing rows; do not type a number from memory).
- Branch per ticket; commit message starts with the ticket id; the PR body is the REPORT (use `kit/templates/REPORT-IN.md`).
