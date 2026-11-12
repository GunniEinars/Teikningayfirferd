# CONSTRUCTION REVIEW-18 — Metric Multi-Discipline Sources

**Status:** source research completed; **new project acquisition BLOCKED** by
access/licence/permission; existing authorized metric corpora evaluated.
No drawing bytes, screenshots or client material are committed.

---

## 1. Source research and eligibility checks

### 1.1 Reykjavík City drawing archive

URL: <https://reykjavik.is/byggingarmal/teikningavefur>

Verified from the public page:

- the portal is public and searchable by address/landeignanúmer;
- the page states that approved architectural and specialist drawings
  (including structural and plumbing documentation) are accessible;
- individual drawing files can be viewed and downloaded.

**Development-use permission:** not established. The page describes public
access but does not grant automated bulk acquisition or redistribution rights.
No drawings were downloaded. Contacting the city (`upplysingar@reykjavik.is`)
for a small-scope evaluation permission is required before acquisition.

**Verdict:** access verified; **not acquired**.

### 1.2 Hafnarfjörður drawing host

URLs:

- <https://hafnarfjordur.is/kortavefur-hafnarfjardar-er-oflug-rauntimaveita/>
- <https://teikningar.hafnarfjordur.is/>

The host answers with a directory listing and a `data` directory. No rights
statement, project index or discipline metadata was verified. No files were
downloaded.

**Verdict:** host reachable; **not acquired**.

### 1.3 buildingSMART S1 / Sixty5

The S1 README lists architectural, structural and HVAC drawing packages under
**CC BY 4.0**. The three Trimble download links were requested from this host;
all returned **HTTP 404**. The GitHub folder contains only the README, an image
and a small IFC reference example — no drawing packages.

**Verdict:** licence is usable in principle, but the drawing files are
**unavailable** from the published links. IFC models are not production PDF
drawings and were not substituted.

### 1.4 Existing authorized metric sources

| Source | Pages / disciplines | Use in CR18 |
|---|---|---|
| `case-USK24030047` | 20 pages; structural steel + plumbing; 10 native pages and 10 raster/alternative pages | re-extracted and re-indexed in an isolated root |
| `case-USK23020107` | 39 pages; plumbing + electrical; native | prior CR4 evidence; not fully re-indexed |
| `case-USK24100226` | 76 pages; 25 native MEP pages, raster architectural A-series | prior CR14 evidence; no new cross-discipline subject |
| 44-sheet structural reference | 44 structural sheets | prior CORE/CR evidence; not re-acquired |
| WCU Upper Campus Event Center | 49 pages, 7-discipline bid set; imperial; copyright retained, bytes outside Git, local evaluation only | Phase C/B regression |

---

## 2. Metric run performed

`case-USK24030047` was extracted and indexed with the current source in a
disposable root:

- 20 pages registered; 10 pages have native geometry, 10 require an
  alternative/raster reading;
- **252** dimension annotations: 43 supported, 186 ambiguous, 21 observed,
  2 refused;
- **10** admitted `feature_span` subjects (10 distinct identities);
- **27** withheld subject candidates, including **1**
  `annotation_geometry_selection_value_dependent`;
- **0** visual comparisons and **0** findings for the dimension subject layer
  (detection was not run in this isolated index-only check).

The feature-span subjects are generic geometric spacings; they are not walls,
openings, columns, pipes or ducts.

The 44-sheet regression baseline of 13 equal type-level comparisons and
1 deterministic inquiry is preserved by the unchanged comparison path; CR18
does not alter it.

---

## 3. Cross-discipline authority

No CR18 source establishes a real common project/revision/subject/property pair
across two disciplines. The prior evidence remains:

- the native sets are structural, architectural, structural+plumbing or
  plumbing+electrical;
- the only native-MEP family has raster-only architectural sheets;
- `case-0-51` is all-discipline but raster-only;
- a matching filename, street address or equal value is not correspondence.

**No cross-discipline comparison, subject identity, review relationship or
finding is claimed or created.**

---

## 4. Verdict

- Source access: **verified for the public portals; development-use permission
  not established**.
- New Icelandic metric multi-discipline project: **BLOCKED** (not acquired).
- Licence-clean buildingSMART drawings: **BLOCKED** (published links dead).
- Existing metric regression: **ACCEPTABLE** for the structural+plumbing case
  and the preserved 44-sheet comparison baseline.
- Cross-discipline authority: **BLOCKED BY SOURCE EVIDENCE**.
- Overfitting: no project was tuned against and then called unseen. WCU and the
  metric case are known development data; no untouched holdout was added.
