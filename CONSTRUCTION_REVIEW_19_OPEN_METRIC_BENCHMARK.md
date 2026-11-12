# CONSTRUCTION REVIEW-19 — Open-licensed metric multi-discipline benchmark

**Status:** acquisition and validation performed outside Git; production source
is unchanged by benchmark preparation. The benchmark PDF is **model-derived** and
is not a professional construction drawing.

---

## 1. Source and licence

| Item | Value |
|---|---|
| Publisher | Nordic Innovation / Nordic Sustainable Construction |
| Publication page | `https://www.nordicsustainableconstruction.com/knowledge/2024/august/bim4lca-files` |
| Research page | `https://cris.vtt.fi/en/publications/bim-files-to-download/` |
| Licence | **CC BY-SA 4.0** |
| Copyright | © 2024 Nordic Innovation; design team Huvila Oy (architecture), Gravicon Oy (structure), Granlund Oy (HVAC and electrical) |
| Obligations | attribution, licence notice, share-alike for distributed adaptations; no source bytes are committed to Git or included in a product installer |

The publisher's page was fetched and the licence text recorded. The dataset
contains two Finnish building examples (residential and office) with timber and
concrete alternatives. CR19 selected one coherent variant:

**Office Timber — BuildingPermit.**

---

## 2. Archive acquisition

The three publisher-listed ZIP URLs were verified by HTTP `HEAD`:

| Archive | URL | HTTP | Content-Length |
|---|---|---|---|
| ARCH | `https://www.nordicsustainableconstruction.com/Media/638593249820446520/ARCH.zip` | 200 | 1,579,459,850 |
| STRUCTURAL | `https://www.nordicsustainableconstruction.com/Media/638615141390369983/STRUCTURAL.zip` | 200 | 45,202,774 |
| HVAC | `https://www.nordicsustainableconstruction.com/Media/638596535832776143/HVAC.zip` | 200 | 869,825,296 |

The publisher redirects to an nginx CDN
(`cdn2.gopublic.dk/socialboligstyrelsennordic/Media/...`). The CDN advertises
`Accept-Ranges: bytes`.

### STRUCTURAL — full download and integrity

| Item | Value |
|---|---|
| downloaded ZIP | `STRUCTURAL.zip`, 45,202,774 bytes |
| SHA-256 | `A13EAE2A9B284CE5EF4A7B3E3D7308D1175A8B5A807CDCA0FD4FD01B4A0F9F93` |
| `zipfile.testzip()` | `None` (no corrupt member) |
| entries | 4 IFC variants (Office/Housing × Concrete/Timber) |

### ARCH and HVAC — ranged ZIP extraction

The 1.58 GB ARCH and 870 MB HVAC archives were not downloaded in full because the
CDN transfer rate in this environment was too low for a bounded session. Their
ZIP central directories are readable with HTTP range requests, so the exact
Office Timber BuildingPermit members were extracted from the remote archives and
CRC-checked by `zipfile`/zlib. This is a deliberate, bounded acquisition, not a
claim that the whole archive was downloaded.

| Extracted member | Bytes | SHA-256 |
|---|---|---|
| `ARCH/IFC/ARK_NordicLCA_Office_Timber_BuildingPermit_Revit.ifc` | 80,494,660 | `DF2ABFFBCE24E40AF83C7FECACCD6CCF0E8C18AA0E9AB1C4F635B25D1FCB02F5` |
| `HVAC/IFC/HVAC_NordicLCA_Office_Timber_BuildingPermit.ifc` | 403,631,472 | `571151EE41CCB89A83811E3808DC2F424339272136AABD4D2BC73F2B28636CEB` |
| `HVAC/IFC/ELE_NordicLCA_Office_Timber_BuildingPermit.ifc` | 6,253,677 | `11425D5974688B966799A78491E13D696A702D0E724347E29B976450C3F7D9F4` |
| `STRUCTURAL/IFC/STRUC_NordicLCA_Office_Timber_BuildingPermit.ifc` | 2,459,650 | `3BEFF5C872C55184E0747E5C5FAF17BBB5CD6877D8A26A653C4BE98A3BF7C25D` |

The ARCH As-Built IFC was also extracted
(`F99B62CCADD9D625C64C4B68F89EDA544EA8CAC5986970D0A21473D9FCB3FD76`,
81,357,305 bytes) but is a different design stage and is **not** mixed with the
BuildingPermit variant.

---

## 3. Model validation (IfcOpenShell 0.9.0.post1, isolated temp venv)

All four BuildingPermit models are IFC4 and contain real element geometry.

### Architecture (Office Timber BuildingPermit)

1 project, 1 site, 1 building, 10 storeys; 586 walls, 59 slabs, 340 columns,
71 beams, 266 doors, 265 windows, 306 spaces, 16 stairs, 1 roof. Geometry is in
metres; the selected storey is `Level_01` (elevation 55.5 m) and the plan cut is
56.7 m.

### Structure

1 project, 1 building, 1 storey; 85 beams, 257 columns, 77 footings, 162 slabs,
422 walls. Geometry in metres; columns/walls around z 59.5–63.4 m, footings
around z 50.2–50.8 m.

### HVAC

1 project, 1 building, 8 storeys; 17,667 `IfcPipeSegment`, 4,323
`IfcDuctSegment`. IFC4, geometry present.

### Electrical

1 project, 1 building, 7 storeys; 1,190 cable-carrier segments, 1,411 light
fixtures, 188 outlets, 1,599 flow terminals, 10 systems. IFC4, geometry present.

**Cross-discipline geometric alignment is not claimed.** The four models are
coherent by project/variant naming and are the publisher's coordinated design
set, but CR19 did not establish a shared origin, storey mapping or element
correspondence. That requires a separate correspondence gate and is **not
verified**.

---

## 4. Model-derived 2D benchmark PDF

### Preparation separation

* Benchmark preparation reads IFC with IfcOpenShell in an isolated temp venv.
* The production reviewer receives **only the generated PDF**.
* No IFC GUID, model object id, oracle relationship or expected result is embedded
  in the PDF, its metadata or its text.
* The hidden oracle is a separate JSON file outside the repository and outside
  the PDF.

### Generation

`C:\Users\goe\AppData\Local\Temp\kilo\cr19_generate_plan.py` (outside Git):

1. opens the ARCH BuildingPermit IFC;
2. selects `Level_01`;
3. slices native triangles at 56.7 m (1.2 m above the storey elevation);
4. keeps walls and columns (196 elements, 5,118 segments);
5. draws the plan on A1 at **1:150**;
6. adds a printed view heading `GRUNNMYND` and a separate `1:150` declaration;
7. adds a four-segment printed dimension chain whose values are the exact model
   X distances (32,700 / 15,300 / 18,500 / 21,900 mm);
8. writes the PDF and a separate oracle JSON.

The four chain values are the distances between model boundaries, not values
chosen to make a detector pass.

### Output

| Item | Value |
|---|---|
| PDF | `office_timber_arch_plan.pdf` (base) / `office_timber_arch_plan_heading3.pdf` (view heading) |
| bytes | 595,787 |
| SHA-256 | `545D8513ADAE40A0872F719EB4EDFDBD960A9E2853F795FFB7B7BEF254FBF2C8` |
| hidden oracle | `office_timber_arch_plan.oracle.json` (separate; not committed) |
| oracle source IFC hash | `DF2ABFFB…B02F5` |
| scale | 1:150 |

### Engine result on the model-derived PDF

The production pipeline (`scan -> extract -> index -> detect
--native-dimension-comparison`) on the generated sheet:

* page identified as native text/vector, 1 page;
* view `GRUNNMYND`, explicit scale 1:150, `page_scope_single_declaration`;
* **2** dimension annotations detected (`15300`, `18500`);
* both `supported`, scale 150, relative error ≈ 1.8e-7 / 2.8e-7;
* 0 comparisons, 0 findings, coverage truthfully partial.

The other two chain labels were not admitted by the annotation detector in this
bounded test. The result proves the model-derived text/vector/scale path, not a
complete four-segment chain.

### What this benchmark does and does not prove

**Proves**

* a real open-licensed metric model can produce a deterministic 2D PDF with
  printed scale and dimensions;
* the production engine reads that PDF, resolves the view scale and corroborates
  the model-derived values;
* oracle separation is possible and was maintained.

**Does not prove**

* generalization to office-produced construction PDFs;
* cross-discipline model alignment;
* a structural/MEP drawing benchmark (not generated in the bounded window);
* an engineering comparison or finding (none was manufactured).

The model-derived PDF is therefore recorded as a **controlled geometry/scale
sensitivity benchmark**, not as professional drawing evaluation.

---

## 5. Secondary controlled metric dataset

The previously acquired GNI BIM dataset (CC BY 4.0; 8 projects / 16 IFC models,
Lane B model ground truth) remains available outside Git. It was not re-used as
a professional drawing benchmark and is not mixed with the BIM4LCA corpus.

---

## 6. Limitations

* Full ARCH/HVAC archive bytes were not downloaded; only the selected members
  were range-extracted and CRC/hash verified.
* No structural or MEP 2D PDF was generated in the bounded window.
* Cross-model coordinate alignment is not established.
* The model-derived PDF admitted 2 of 4 printed chain labels.
* No real professional drawing was used to validate this benchmark.

---

## 7. Acquisition verdict

**ACCEPTABLE / PARTIAL.** A legitimate CC BY-SA 4.0 metric multi-discipline
BuildingPermit model collection was acquired and validated with exact hashes, and
one model-derived 2D PDF was generated and processed by the production engine.
Full-archive download and cross-discipline alignment remain open.
