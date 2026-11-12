# CONSTRUCTION REVIEW-20 — BIM4LCA ALIGNMENT AND CONTROLLED BENCHMARK

Status: read-only model alignment plus a model-derived controlled benchmark.
Unreleased; not independently reviewed.

## 1. Source selection and licence

- Dataset: Nordic BIM4LCA, Office Timber BuildingPermit variant (CC BY-SA 4.0;
  Nordic Innovation; model authors Huvila Oy, Gravicon Oy and Granlund Oy).
- Files used, outside Git:
  - ARCH: `ARK_NordicLCA_Office_Timber_BuildingPermit_Revit.ifc`, 80,494,660
    bytes, SHA-256 `DF2ABFFBCE24E40AF83C7FECACCD6CCF0E8C18AA0E9AB1C4F635B25D1FCB02F5`.
  - STRUCTURAL: `STRUC_NordicLCA_Office_Timber_BuildingPermit.ifc`, 2,459,650
    bytes, SHA-256 `3BEFF5C872C55184E0747E5C5FAF17BBB5CD6877D8A26A653C4BE98A3BF7C25D`.
- The structural model is **study-grade geometry** created for BIM4LCA; it was
  not fully structurally calculated or checked. It is used as controlled
  geometric evidence, not as certified design truth.
- No Timber/Concrete variant mixture and no BuildingPermit/AsBuilt mixture was
  used.

## 2. Same-variant verification

| Property | ARCH | STRUCTURAL |
|---|---|---|
| Schema | IFC4 | IFC4 |
| Project | `TYÖNRO` | `Trimble` |
| Length unit | millimetre | millimetre |
| Storeys | 10, elevations 51000–87000 mm | 1 (`Unknown`, elevation 0) |
| Site placement | rotation cos/sin 0.76232885 / −0.64718987 | identity |
| Projected CRS | `EPSG:3879` | none declared |
| `IfcMapConversion` | identity eastings/northings/height, scale 1 | none declared |
| Element counts | 586 walls, 59 slabs, 340 columns, 71 beams, 266 doors, 265 windows, 306 spaces, 16 stairs | 85 beams, 257 columns, 77 footings, 162 slabs, 422 walls |

The differing site rotations and the absence of a structural CRS mean that a
declared coordinate system alone is **not** sufficient. Alignment was therefore
proven on independent geometry.

## 3. Coordinate/geometry alignment

The ARCH Level_02 storey and the structural column set were compared by the
world-coordinate centre of each `IfcColumn` geometry (IfcOpenShell, world
coordinates, no fitted transform).

- ARCH Level_02 columns: 48. Structural columns: 257 (all storeys).
- **48/48 Level_02 architectural column centres coincide with structural column
  centres within 0.001 mm**; median and maximum centre distance were 0.0 mm in
  the measured probe.
- The corresponding column geometry is identical: local extent
  **495.2519 × 480.260 mm** in both models.
- The alignment was established from column positions before any dimension
  property was compared. No best-fit transform was derived from the property
  pair that the benchmark later checks.

Classification: **VERIFIED** for ARCH ↔ STRUCTURAL at Level_02. This is not a
claim that every discipline or every storey is aligned; HVAC/ELE were not used
for a comparison in CR20.

## 4. Generated controlled drawings

The production reviewer sees only generated PDFs. The benchmark preparation
reads IFC outside the reviewer.

- A1 landscape, 1:50, metric.
- ARCH plan: `arch_plan.pdf`, 4,107 bytes, SHA-256
  `49A22789B2400A78E24C72878BEC04255C3E86DDBCC68C2ED322A7769C9A3CF1`.
- STRUCT plan: `struct_plan.pdf`, 4,105 bytes, SHA-256
  `4A030EDD5D19F52617A3AB70C48A91BF1913929749183C15B41B42048D3D3A38`.
- Section/title sheet: `section.pdf`, 3,183 bytes, SHA-256
  `72AF2174F4E2DE9C51B9267BA6598DC2AF0081B24552F30E3D5BBC3130298F00`.
- Both plans show the **same** model column occurrence as mark `K1`, with a real
  dimension of the 495.25 mm local extent (printed 495 mm), plus a plausible
  title block and a reciprocal printed drawing reference.
- The title block, the printed reference and the mark are documented as
  **controlled synthetic drawing conventions**, not architect-authored facts.
- The generated drawings are model derivatives kept outside Git; they are not a
  professional construction set.

## 5. Oracle separation

The oracle is `oracle3.json` outside the PDFs and outside Git. It records the
model GlobalIds, the model-derived width, the expected equality and the
alignment evidence. The PDFs contain no IFC GUIDs, no machine-readable object
correspondence and no expected answer. The oracle cannot certify design
correctness; it only names the model elements and geometric truth used to build
the controlled scene.

## 6. Production-pipeline result and sensitivity

The production bridge was run without edge injection, provider or OCR:
`scan → extract → index → detect --native-dimension-comparison`.

| Variant | Comparisons | Outcome | Findings |
|---|---:|---|---:|
| equal | 1 | `comparable_equal`, `TYPELEVEL:K1`, 495 = 495 | 0 |
| changed value | 1 | `comparable_different`, 505 vs 495 | 1 `conflicting_dimension` inquiry |
| different mark (K2) | 0 | no subject match | 0 |
| unrelated equal object (Z9, 495) | 0 | equal value did not create a match | 0 |
| no printed reference | 0 | no page relationship, no comparison | 0 |
| extra unrelated equal object with K1 present | 1 | the K1 equal comparison survived; Z9 produced no second match | 0 |

The primary comparison carries:

- `scope=type_level`, `element_identifier=TYPELEVEL:K1`,
  `property_name=marked_element_extent`;
- source/target page identities, drawing numbers, values, units, view keys,
  annotation keys and point locations;
- `relationship={}` (CORE-Q7: no view relationship is claimed) and a separate
  `page_relationship` with `edge_type=drawing_mentions_drawing`,
  `resolution_status=resolved_unique`, `reference_type=note_reference`,
  `view_relationship_established=false`,
  `physical_instance_correspondence=false`,
  `value_used_for_correspondence=false`.

## 7. What this proves and does not prove

**Proven at the production path:** a printed reference can join two pages, the
existing general-annotation adapter can establish a value-independent type-level
subject pair, the unchanged comparator can compare the two model-derived
observations, and a changed property value reaches the comparison while an
unrelated equal value and a different mark do not.

**Not proven:** real professional cross-discipline generalization; a
physical-instance correspondence; a V2 materialized comparison; HVAC/ELE
comparison; a second real producer/project; a difference in a real project.
The benchmark is a **controlled demonstration**, not evidence that arbitrary
building drawings will produce the same result.
