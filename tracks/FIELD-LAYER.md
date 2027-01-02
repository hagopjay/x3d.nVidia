# FIELD-LAYER: one contract for scalar fields on geometry

Used by `x3d.rf` now, and by `x3d.aero` (DoMINO) and `x3d.wx` (Earth-2) later.

## 1. Pipeline
`producer (GPU, Python)` -> `field.json + values.f32` -> `generator (Python)` -> `X3D + receipt` -> `round-trip witness`.
Producers never write X3D. Generators never run solvers.

## 2. Descriptor
`schemas/field.schema.json` (`loom.field/1`). Required: producer name and version, quantity (name, unit, transform), domain
(`grid2d`, `mesh_corners` or `raster_time`, with origin, cell size, shape, frame, up axis), values file with sha256, range,
colormap (vmin, vmax, stops hash, bits or decimals, derived bound), provenance (input hashes, seed, tool versions, host).
Example: `schemas/examples/field.example.json`.

## 3. X3D encodings
| Domain | Encoding | Note |
|---|---|---|
| `grid2d` | `ElevationGrid` with per-vertex `Color`, height 0 (or terrain) | cell values sit at cell centres; vertices at corners need a declared rule (average of neighbours) and the witness must apply the same rule |
| `mesh_corners` | `IndexedFaceSet` with `Color` and `colorPerVertex=false` or per-corner index | colours per face corner, unlit, as in the bake-stage recipe |
| `raster_time` | `PixelTexture` or `ImageTexture` per frame, stepped by `TimeSensor` | one texture per time step; record step timestamps in `Metadata` |
Always: `Metadata` carries quantity, unit, transform, vmin, vmax, colormap name, and the receipt path. ROUTEs after their nodes. No colour channel above 1.

## 4. Colour map and error bound (implemented in `fieldlayer/colormap.py`)
Piecewise-linear map on t = (v - vmin)/(vmax - vmin). Colours leave as 8-bit or as decimal text. The bound on |t decoded - t true| is
`(2q + s_max/(2(L-1))) / s_min` with q the rounding radius of the colour quantisation (sqrt(3)/2 times the step), `L` the decode table size and
`s` the colour speed per segment. Refused if a segment is flat, if the curve comes near itself, or if a channel exceeds 1. Measured on an 80 dB range: 0.106 dB against a derived 0.276 dB (8-bit).
Values outside the range are flagged, never silently decoded.

## 5. Round-trip witness (FL-04)
Read the colours back out of the generated X3D with an independent parser, decode, compare with `values.f32` within the derived bound, with controls:
edit one corner colour (must fail), include an out-of-range value (must be flagged), swap two grid rows (must fail).

## 6. Receipts
`schemas/receipt.schema.json` (`loom.receipt/1`). Gate result is `pass`, `fail` or `not_run`.

## 7. Open design points
- Frame handling: the descriptor records frame and up axis; the generator performs the one conversion and the witness checks a marker cell.
- Time series size: long `raster_time` fields should be tiled or stored as video textures; measure before deciding (S).
- x3d_mcp tool names (FL-05) are proposals: `attach_field`, `field_colormap_check`, `field_roundtrip_witness`, `bake_receipt`.
