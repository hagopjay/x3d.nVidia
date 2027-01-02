# Study card: x3d.fold

## 1. Question
Can published binder designs be shown in X3D so that structure, interface and labelled provenance tiers are exactly those of the source files, and a non-specialist can tell what was designed, predicted and measured?

## 2. Prior art
BoltzGen preprint and project page (C). x3d.mol (C, your repo): deterministic builds, independent witness, pins, NOTICE. Third-party summaries of the validation panel (L).

## 3. Method
FO-00 survey, pins, ingest, two-implementation interface, build, independent witness, page.

## 4. Thresholds (declared)
| Quantity | Bound |
|---|---|
| Atom position round trip | 0.002 A (the x3d.mol POS_TOL) |
| Interface residue sets A vs B | exact equality |
| Interface cutoff | 4.0 A heavy-atom, declared convention, shown in the page |
| Controls | each must fail with a specific message (list in tests) |

## 5. Exploration log
None yet. FO-00 appends the release survey here.

## 6. Witnesses
SPEC.md section 7, F1 to F6.

## 7. Risks
SPEC.md section 10.

## 8. Evidence
Pending (FO-00 onward).

## 9. Decisions
Published designs of benign targets only. Three provenance tiers always visible. No design generation in this tree.
