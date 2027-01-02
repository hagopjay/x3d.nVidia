# x3d.fold SPEC: a viewer of published BoltzGen designs

Status: spec only. First ticket (FO-00) decides whether the track can proceed. Grades C/L/S.

## 1. Goal and non-goals
**Goal.** For a few *published* binder designs against *benign* targets, show in X3D what was designed, what was predicted, and what was measured, with the three kept visibly apart. The value is the explanation layer.
**Non-goals.** Running BoltzGen; generating new designs; ranking designs; affinity prediction; any claim about therapeutic value.

## 2. Facts (from the preprint and project pages; C/L as marked)
- BoltzGen is MIT licensed with code, weights and designs released (C).
- On nine novel targets, 15 or fewer designs per target gave nanomolar binders for 6 of 9 (C, paper). Other panels in the same preprint report different rates; always quote the panel.
- Candidate target names from a third-party summary of the paper: PMVK, RFK, MZB1, AMBP (L). Treat as leads for FO-00, not as pins.
- The paper's measured binding data are in sensorgram tables on a Hugging Face dataset (L; verify in FO-00).
- Pipeline output of a BoltzGen run includes ranked designs as structure files plus a metrics table (L). **Column names, file layout and confidence storage are not assumed anywhere in this spec; FO-00 records them verbatim.**
- Where the *released designs* live (repository, dataset, archive) is **S** until FO-00.

## 3. Reuse from x3d.mol (all C, read this session)
`x3d.mol/src/build.py` builds one validated X3D per structure and is deterministic (same bytes twice); `src/xmol/{structure,mesh,ss,x3dwrite}.py` hold the geometry; `src/witness.py` is an **independent** checker with its own PDB/mmCIF parser (imports neither gemmi nor `xmol`) using tolerances 0.002 A for atom positions; `data/pdb/` and `data/afdb/` carry pins with sha256; `NOTICE.md` records licences (PDB entries are CC0, AlphaFold DB is CC-BY 4.0). Follow that pattern: pins file, deterministic build, independent witness, NOTICE entry per data source.

## 4. Provenance tiers (the core idea)
Every design carries three explicit tiers, stored in `loom.fold.design/1` and drawn differently:
1. `target_structure`: `experimental` (a deposited PDB entry) or `predicted`.
2. `complex`: always `predicted` (the designed binder bound to the target is a model).
3. `binding`: `measured` (a published assay, with assay name, units and source) or `none`.
The viewer never shares a colour legend between a predicted confidence and a measured number, and every AI-made element is labelled as such in `Metadata` (same rule as x3d.music).

## 5. Pipeline
```
release files (pinned, hashed) -> ingest.py -> loom.fold.design/1 manifest
 -> interface.py (two independent implementations; must agree) -> build_design.py (extends x3d.mol build) -> X3D + receipt
 -> witness (independent parser) -> viewer page with tier legend and Evidence panel
```

## 6. Interface residues
Declared parameter: heavy-atom distance cutoff between a binder atom and a target atom. Default 4.0 A (a convention, **declared not derived**; record it in the card and show it in the page). Implementation A: gemmi neighbour search. Implementation B: numpy and scipy KD-tree written separately. The residue sets must be identical; any disagreement is a bug to resolve, not a tolerance.

## 7. Witnesses
| ID | Witness | Control that must fail |
|---|---|---|
| F1 | Atom count, element and coordinates in X3D equal the source within 0.002 A (as in x3d.mol) | shift the binder 5 A: refused |
| F2 | Chain and residue labels in `Metadata` equal the source | swap two chain ids: refused |
| F3 | Interface sets A and B agree for every pin | shift the binder 5 A: the set must change |
| F4 | Tier labelling present for every design and rendered distinct | remove the tier field: build refuses |
| F5 | Measured values match the source table (value, unit, assay) | alter one value: refused |
| F6 | Deterministic build: same bytes twice | change a pin hash: refused |

## 8. Viewer
Layers: target, binder, interface residues, per-residue confidence (only if FO-00 finds where it is stored), complex origin. A side panel states, per design: what was designed, what was predicted, what was measured, and where each came from. Reuse the `x3d.mol/viewer` conventions.

## 9. Boundaries
- Visualisation of published designs against benign targets only. Do not run BoltzGen. Do not assemble design campaigns. If FO-00 finds that the only route to designs is running the model, stop and ask the human.
- Choose targets whose biology is non-hazardous (enzymes, cell-surface or secreted proteins with ordinary function). Document each target's function in one sentence in `docs/pins.md`.
- Never imply therapeutic or clinical meaning.

## 10. Risks
Release not downloadable (stop); file formats differ from expectation (record in FO-00); confidence not stored with the structure (drop that layer, say so); licence differences per file (record each).
