# Phase 25 — Professional finish, authentic Verkís branding and Icelandic presentation

Date: 2026-10-19
Baseline: accepted MAIN **0.7.2**; Phase 24 documentation HEAD `b9692ce`.

This phase is product completion and release hardening. It does not add an
engineering detection family and does not change comparison admission, evidence
authority, numeric calculation or stored result states.

## 1. Repository ancestry

| Item | Value |
|---|---|
| Authoritative root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| `git rev-parse --show-toplevel` | matches the authoritative root |
| Phase 25 starting HEAD | `b9692ce` (Phase 24 documentation HEAD) |
| Phase 24 fix commit present | `255796d92bee5ca03f1021d7bf0aeb124f03ba81` |
| Uninstalled 0.7.3 candidate | `f839b5a793a9e976af73b5ec528450cbedadcdb5` — not installed, not tagged, not reused |
| Phase 25 code commit | recorded after the qualified commit (see final section) |

The working tree was clean at inspection. No project database, installed MAIN
data, consent record, usage ledger, PDF artifact or backup was modified during
development or report generation.

## 2. Authentic Verkís logo

### 2.1 Provenance

The operator supplied the approved logo directly in this phase:

1. First attachment: 1024×253 PNG (a larger rendering with a visible depth
   treatment).
2. Follow-up attachment described by the operator as “a better one”: **188×54
   PNG**, flat/clean official artwork. This is the authoritative source used for
   the release.

It was extracted byte-for-byte from the supplied conversation attachment, not
downloaded and not recreated.

| Field | Value |
|---|---|
| Approved source | operator-supplied `verkis-logo.png` |
| Format | PNG, 188×54 px |
| SHA-256 | `f2969ea6f5a042fbd0a636850890eb8d87e0eef48ce9dd80170e3d3cdbd38e19` |
| Packaged copy | `bim_review_engine/bim_engine/assets/verkis-logo.png` |
| Packaging | `desktop/packaging/bim_bridge.spec` → `bim_engine/assets/verkis-logo.png` |
| Conversion | none; the exact bytes are packaged |
| Rendering | PyMuPDF `insert_image` in a 24 pt-high rectangle, width derived from the 188:54 aspect ratio (≈83.56 pt) |

The asset is embedded in the frozen engine. Installed export does not depend on
a developer-only path. `verkis_logo_path()` re-hashes the packaged file on every
export; a missing or modified file raises `ReportBrandingError` and no report is
written.

### 2.2 Why the previous mark was inaccurate

The previous implementation did not use an asset. `_draw_verkis_logo()` redrew
the mark from generic vector primitives: an eight-pointed star polygon, two
thick red lines forming a “V”, and the word `VERKÍS` in a text font. That
approximation could not reproduce the official mark’s facet geometry, letter
shapes, spacing or colour. It has been removed.

### 2.3 Layout

Both report kinds share the Verkís template:

- authentic logo left, inside the header band;
- document title centred;
- report number, project number and date right;
- consistent footer with `Verkís hf. - Teikningayfirferð ...`, `Bls. X af Y`
  and project/revision/date;
- no clipping, stretch or rotation; the source aspect ratio is preserved.

Automated proof asserts the decoded pixels of the placed image equal the source
pixels on every page, not merely that a file exists.

## 3. Icelandic presentation contract

### 3.1 Single source of truth

`desktop/src/presentation_is.json` is read by:

- `desktop/src/presentation.ts` for Results, comparison detail, dimension detail,
  view-reference detail and drawing-set labels;
- `bim_review_engine/bim_engine/presentation_is.py` for both PDF report kinds.

The frozen engine receives the JSON through the PyInstaller spec. There is no
second translation table in the report writer.

Internal identifiers are never rewritten. Examples retained in storage and in
the explicit **Tæknileg skráning** view: `concrete_cover`, `comparable_equal`,
`equal_comparable`, `native_text`, `dimension_consistency`, `verified_native`,
`native_text_level_annotation`, `level_notation_metres`.

### 3.2 Normal labels versus evidence

| Context | Presentation |
|---|---|
| `concrete_cover` | **Steypuhula** |
| `cross_section_width` | **Þverbreidd** |
| `column` | **Súla** |
| `level_notation_metres` | **hæðarritun í metrum** |
| `native_text_specification_note` | **staðbundin textaskýring** |
| `project:21031` | **verkefnisviðmið 21031** |
| inventory `extracted` | **Unnin** |
| reference `column` / `wall_column` | **Súla** / **Veggsúla** |
| finding `(gerð: unknown)` | **`(gerð: óþekkt)`** |
| `not_applicable` direction | omitted from the normal element label |
| `section` / `detail` / `elevation` / `view` marker kind | **snið / deili / hæð / sýn** |
| `native_text_axis_span` | **staðbundin mæling á ás** |
| `COLUMN TYPE S2` | kept verbatim: original drawing text |
| drawing identifiers, filenames, raw source values | kept verbatim |
| unknown English engine prose | Icelandic fallback; raw text only under **Tæknileg skráning** |

The stored `reason` is not mutated. The example reported by the operator:

```
Skráð: deterministic comparison: the same element/property/direction resolves
to equal values under a compatible unit basis (and datum basis where applicable)
```

now displays as:

> Vélrænn samanburður staðfesti að sama eining, eiginleiki og stefna gefa sama
> gildi á samanlegum einingargrunni (og viðmiðsgrunni þar sem við á).

### 3.3 Comparison status and human review

| Internal state | User-facing label |
|---|---|
| `comparable_equal` | **Samanburði lokið — gildi samsvara** |
| `comparable_different` | **Mögulegur munur — krefst yfirferðar** |
| `not_comparable` | **Ekki sambærilegt — samanburði hafnað** |
| `model_claim_unsupported` | **Ekki sambærilegt — fullyrðing líkans studd ekki** |
| `insufficient_evidence` | **Sönnun ekki næg — mat ekki lokið** |
| `conflicting_source_observations` | **Misræmi í upprunagögnum — krefst yfirferðar** |
| `model_verdict_conflicts_with_evidence` | **Niðurstaða líkans stangast á við sönnun — krefst yfirferðar** |
| `incomplete_or_failed` | **Ófullnægjandi eða mistókst — mat ekki lokið** |
| unknown | **Niðurstaða óskilgreind** |

Only `comparable_equal` receives the green `status-accepted` badge. Unresolved
and incomplete states use open/inquiry badges.

The human-review area is headed **Takmarkanir og yfirferð verkfræðings** and
states:

> Niðurstaðan staðfestir samræmi tilgreindra skráðra gilda milli heimilda, en ekki
> réttmæti hönnunarinnar í heild.

The management report additionally states that the number of comparisons is not
the number of confirmed defects. Its subject table keeps refused comparisons
separate from unresolved/incomplete ones, and the detailed report retains a
labelled **Tæknileg skráning** row with `property_name`, `comparison_type`,
`comparison_state`, `outcome`, `evidence_authority` and any unmapped raw reason.

## 4. Report content verification

Reports were exported read-only from the accepted 116-PDF project
(`prj-d69dfa2c00464a72`, run `run-20261019-095222-4aa71031`, 330 comparisons).

Interim export before the final wording commit:

| Report | Pages | Findings | Evidence crops | Logo pages |
|---|---|---|---|---|
| management | 6 | 38 | 4 | 6/6 |
| detailed | 275 | 38 | 160 | 275/275 |

Text scan found no `deterministic comparison`, `Native`, `Datum`,
`Normaliserað`, `Native texti`, `equal_comparable`, `comparable_equal`,
`not_comparable`, `concrete_cover`, `native_text`, `level_notation_metres`,
`project:21031`, `numeric_measurement` or `elevation_level`. The only English
match was `COLUMN TYPE S2`, which is original drawing text and is retained as
exact evidence.

Rendered page crops were inspected at 150 DPI: cover, second page and a
comparison-detail page in both report kinds. The logo is sharp, unclipped and
correctly proportioned; the equality wording, human-review caveat, property
names, basis and values are Icelandic.

## 5. Automated tests

| Suite | Result |
|---|---|
| Python `pytest tests -q` | 1871 passed, 6 skipped, 0 failed (7:18) |
| Rust `cargo test` | 143 library/shell passed, 0 failed, 1 ignored; 3 credential/redaction integration passed |
| TypeScript `npm run typecheck` | clean |
| Layout `npm run test:layout` | 97/97 passed |
| Localization `npm run test:localization` | 8 states, 31 reasons, 10 dimension clauses |
| Branding/presentation pytest | 18 passed |
| Packaging guards | workspace paths, release publication, qualification channel, toolchain provenance all passed |

## 6. Installed DEV acceptance

Pending: build a DEV qualification installer from the qualified commit, install
side-by-side, and exercise:

- Results → Finding → Drawing Review → Back to Results at three deep offsets;
- delayed Results rendering and repeated navigation;
- comparison detail, dimension detail and view-reference detail;
- both report exports through the installed GUI;
- restart persistence;
- no provider dispatch.

## 7. MAIN candidate

Pending: build a new immutable MAIN version (proposed **0.7.4**, because 0.7.3
was built but never installed or tagged) from the qualified commit.

## 8. Limitations

- The authentic asset is a 188×54 PNG, not a vector. At the 24 pt header height
  it renders at effectively ~160 DPI. It is crisp in the inspected pages, but a
  vector original would be preferable if the operator supplies one.
- Unknown future English reason text is not machine-translated; it receives the
  Icelandic fallback and remains available in **Tæknileg skráning**.
- Live DeepSeek remains **NOT VERIFIED** in this phase. No live request was made.
- The second-computer installer remains out of scope until MAIN is accepted.
