# CONSTRUCTION REVIEW-24 — OPEN MULTIDISCIPLINE SOURCE ACQUISITION

Date: 2026-11-10
Classification: **model-derived controlled evidence**, not professional drawing
generalization.

## 1. Source and licence

Source: buildingSMART Community Sample Test Files, Medical-Dental Clinic.

- Repository:
  `https://github.com/buildingsmart-community/Community-Sample-Test-Files`
- Directory:
  `IFC 2.3.0.1 (IFC 2x3)/Medical-Dental Clinic`
- Files fetched through the Git LFS media endpoint (the GitHub contents API
  returns 132–133-byte LFS pointer files, not the model bytes).
- Licence: **CC BY 4.0**, as stated in the source README:
  "BSI (2020) 'Medical-Dental Test Files,' buildingSMART International."
  Attribution and an indication of changes are recorded in the generated PDF
  metadata and in this document.

The repackaged Hugging Face three-discipline version
(`sylvainHellin/ifc-bench`, `projects/dental_clinic`) was inspected as a
secondary candidate but was **not used**; the original buildingSMART files were
used directly so the provenance is the primary source.

## 2. Verified files and hashes

All five discipline models are IFC2X3 and were opened with IfcOpenShell.

| Key | File | Bytes | SHA-256 |
|---|---|---:|---|
| arch | `Clinic_Architectural.ifc` | 13,003,205 | `2AC970CE065ECAC4E0C9E5F453A257169E90D0067F419B7E33533A64EF837880` |
| struct | `Clinic_Structural.ifc` | 19,058,175 | `325287B375F154DC79504C4BBF67B40C501F458F23A8C4BA13B27171E00533D8` |
| hvac | `Clinic_HVAC.ifc` | 26,914,597 | `39C88A79F48FBE56DA86AFB0FB3EBD188F8930DF3DF7DBFBD9ECAA535AAEAB9B` |
| plumb | `Clinic_Plumbing.ifc` | 55,834,520 | `E662A8D0273694B745A313FC18EE8D4916DB03453CAA8F9D00D4D80B62BB6E23` |
| elec | `Clinic_Electrical.ifc` | 6,800,204 | `70C436DE1F1E8A860ACFBA61B68DA1C9243D18DCBBDDB98B88B550A642D95D32` |

The model bytes are stored outside Git under
`C:\Users\goe\Build\_teikningayfirferd_benchmarks\sources\buildingsmart_medical_dental_clinic\`.
They are not committed and are not distributed.

## 3. Unit and alignment verification

| Model | Length unit | Storeys |
|---|---|---|
| Architectural | metre | 0.000, 4.570, 9.250 (plus TOF Footing −1.000) |
| Structural | metre | 0.000, 4.570, 9.250 (plus TOF Footing −1.000) |
| HVAC | millimetre | 0, 4,570, 9,250 (plus TOF Footing −1,000) |
| Plumbing | millimetre | 0, 4,570 (plus TOF Footing −1,000) |
| Electrical | metre | 0, 4.570 |

Architectural and structural storey elevations agree exactly in metres. The
selected Level 2 structural column and the architectural space that contains its
world-space centre share the same coordinate ranges. This is an alignment check
for the selected column/space context, **not** a full building alignment claim.

The MEP models use different length units (HVAC/plumbing millimetres) and their
model project identifiers differ (`100001`, `123456789`, placeholder
`Project Number`). They were acquired and inspected but were **not used for an
engineering comparison**. No claim is made that the MEP models are aligned or
coordinated.

## 4. Selected model-derived subject

| Field | Value |
|---|---|
| IFC GlobalId | `3jMXdawx93suHqay4NiXjh` |
| Name | `M_W-Wide Flange-Column:W250X67:W250X67:216503` |
| Object type | `W250X67` |
| Storey | Second Floor |
| World-space plan size | **204 mm × 257 mm** |
| Height | 4,680 mm |
| Architectural context | `1AC1 CENTRAL WAITING` (synthetic plan context) |

The column was chosen because it is a real native structural object on Level 2
inside an architectural space. The architectural plan's column enclosure is a
**controlled representation** of the structural column, not an independently
authored architectural column.

The generic controlled title block used by the benchmark does not populate the
engine's `discipline` field (the extra `Fagsvið` label interferes with the
revision extraction of the generic layout). The A/S identity in this benchmark is
therefore established by the printed drawing identifiers (`A-101`, `S-101`) and
the oracle, not by an engine discipline classification. The CR24 admission gate
does not require discipline equality and makes no hidden discipline claim; the
comparison payload records `source_discipline=null`/`target_discipline=null` for
this benchmark.

## 5. Generated PDF set

The benchmark-preparation tool is
`snapshots/construction_review_24/tools/build_clinic_benchmark.py`. It reads the
IFC models outside the application and writes PDFs to the external benchmark
workspace. The production application receives **only PDFs**.

Five pages per variant:

- `A-101` architectural Level 2 plan (Rev C)
- `S-101` structural Level 2 framing plan (Rev B)
- `A-201` architectural section (Rev C)
- `S-201` structural section (Rev B)
- `M-101` HVAC schematic plan (Rev A; input coverage only)

The plans carry a declared `1:50` scale, a native dimension line with two
termination ticks, a closed column footprint with the printed mark `K1`, the
model-derived 204 mm width, and reciprocal printed references
`SJÁ TEIKNINGU S-101` / `SJÁ TEIKNINGU A-101`. The sections carry the model
storey levels `+0.000 ST1`, `+4.570 ST2`, `+9.250 ST3`.

Seven variants were produced:

| Variant | A width | S width | Mark | Reference | Intended result |
|---|---:|---:|---|---|---|
| `equal` | 204 | 204 | K1/K1 | yes | 1 equal cross-drawing comparison |
| `changed` | 190 | 204 | K1/K1 | yes | 1 advisory different comparison |
| `different_mark` | 204 | 204 | K2/K1 | yes | no K1 comparison |
| `unrelated_equal` | 204 (+ Z9 204) | 204 | K1/K1 | yes | exactly one K1 comparison |
| `no_reference` | 204 | 204 | K1/K1 | no | no K1 comparison |
| `same_base` | 204 | 204 | K1/K1 | no | no cross-drawing K1 comparison |
| `wrong_project` | 204 | 204 | K1/K1 | yes, projects differ | refusal |

The **hidden oracle** is
`snapshots/construction_review_24/clinic-oracle.json`. It contains the model
hashes, selected GlobalId, expected values and variant expectations. It is not
read by the production engine and is not embedded in the PDFs.

## 6. Hidden-oracle and PDF separation

Verified on all generated PDFs:

- the selected IFC GlobalId appears in **0** PDF text and **0** PDF metadata;
- PDF metadata identifies the files as model-derived controlled drawings with
  the CC BY 4.0 source attribution;
- the PDF text contains only drawing numbers, project number, revision, scale,
  grid labels, marks, dimension values, room/section labels and the declared
  synthetic note.

## 7. Legitimate classification

These are **model-derived controlled drawings**. They use real model geometry,
model storey elevations and a real model column size, but the plan/section
conventions, title block, grid labels, marks and drawings are synthetic. They are
not independently authored professional drawings, not a professional design
review and not evidence of population-wide precision or recall.

No new legally usable professional collection was acquired in CR24. The real
professional evidence remains the preserved 44-sheet structural set, the WCU
imperial set and the Icelandic mixed set, with their recorded limitations.
