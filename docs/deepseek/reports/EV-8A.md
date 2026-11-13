# EV-8A — Blind intake: does the unchanged app work on drawings it has never seen?

## 1. Phase and goal

Acquire a small, owner-authorised public corpus of real drawings from disciplines and producers the
project has never studied, and measure — blind, read-only, without changing any rule, threshold,
schema or version — how the ordinary production pipeline behaves on them.

## 2. Files changed, and files deliberately left untouched

New files:

| Path | Reason |
|---|---|
| `snapshots/ev8/tools/ev8a_intake.py` | Acquisition, public characterisation, production run, census, overlays. Imports the EV-6A/EV-6B/EV-7A helpers; copies none of them. |
| `snapshots/ev8/tools/test_ev8a_intake.py` | 18 synthetic tests (classification, labels, limits, gating, privacy). |
| `snapshots/ev8/results_8a.json` | Published counts, family codes, rule ids, class names only. |
| `docs/deepseek/corpus/INTAKE_MANIFEST.md` | Per-family counts: code, discipline label, producer code, domain, format, pages, bytes. |

Edited: `docs/deepseek/corpus/INTAKE_SOURCES.md` (status section appended) and one status cell in
`docs/deepseek/QUEUE.md`.

Private, outside the repository: the raw PDFs under
`%USERPROFILE%\Build\drawing-corpus\intake-1\`, and the private manifest, run state, stage logs,
overlay index and 112 PNGs under `%TEMP%\kilo\ev8a\`.

Deliberately untouched: every production file (`bim_engine/**`, `desktop/bridge`, desktop UI, Rust),
the schema, rules, thresholds, versions and all existing tests; `dist/`, existing `snapshots/`
evidence, the installed application and `%LOCALAPPDATA%\Teikningayfirferd`; the held-out family.

## 3. Behaviour

No user-visible behaviour change: this is measurement only. Nothing in the application was changed,
patched or tuned for the blind run.

### Intake actually acquired

12 families, 19 PDF files, 149,122,210 bytes (limits 12 / 80 / 2 GB / 150 MB per file: respected).
626 pages, 609 with native text, 17 raster. Languages: 598 pages Icelandic, 3 English, 25 other.
Source rows that could not be filled: Sæbraut (261 MB, over the per-file limit), Reykjanesbær
(3 URLs, HTTP 404), Mosfellsbær (404), Langanesbyggð fire report (404), Uppsveitir (unreachable),
Landsvirkjun/Verkís/MIK-GRE (not attempted: family cap). No scanned family and no foreign imperial
MEP family is in this intake. Landscape is one family; brunahönnun one family.

"Producer" below is a code for the **PDF producer-string class**, not an office name; the code is not
a producer identity across families. Discipline is the fixed keyword label on the first characters
of each page and is **noisy and unverified** (the specification book is labelled rafmagn/lagnir).

| Family | Declared discipline hint | Producer class | Format | Pages | Title-block no. | Annotations | Findings | Qualified chains |
|---|---|---|---|---|---|---|---|---|
| i1-f01 | multi (specification books) | other | mixed | 407 | 0 | 223 | 0 | 0 |
| i1-f02 | burðarþol, lóð, rafmagn | other | native | 33 | 29 | 398 | 1 | 0 |
| i1-f03 | rafmagn (tender text) | office | native | 1 | 0 | 0 | 0 | 0 |
| i1-f04 | rafmagn, loftræsting (tender text) | office | native | 2 | 0 | 0 | 0 | 0 |
| i1-f05 | loftræsting | autocad | native | 6 | 0 | 114 | 0 | 0 |
| i1-f06 | arkitekt/burðarþol/lagnir/raf/loft | other | native | 3 | 0 | 67 | 0 | 0 |
| i1-f07 | götur/veitur | other | mixed | 44 | 39 | 862 | 22 | 0 |
| i1-f08 | götur/veitur | vector | mixed | 68 | 61 | 3,751 | 9 | 0 |
| i1-f10 | arkitekt | autocad | native | 5 | 2 | 204 | 2 | 0 |
| i1-f12 | arkitekt, brunahönnun | other | native | 5 | 0 | 354 | 0 | 0 |
| i1-f13 | industrial, rafmagn, veitur | vector | native | 6 | 0 | 107 | 0 | 0 |
| i1-f16 | arkitekt (permit/description text) | other | native | 46 | 0 | 2,475 | 0 | 0 |

### Per-discipline summary (counts only)

| Discipline (declared) | Families | Pages | Title-block numbers | Findings |
|---|---|---|---|---|
| arkitekt / building permit | f10, f12, f16 (+f06) | 59 | 2 | 2 |
| burðarþol | f02 (+f06 hint) | 33 | 29 | 1 |
| lagnir | f04, f06, f07, f08 | 117 | 100 | 31 |
| loftræsting | f04, f05, f06 | 11 | 0 | 0 |
| rafmagn | f02, f03, f04, f13 | 42 | 29 | 1 |
| götur/veitur (civil) | f07, f08 | 112 | 100 | 31 |
| landslag (lóð) | f02 only | 33 | 29 | 1 |
| brunahönnun | f12 only | 5 | 0 | 0 |
| scanned séruppdrættir | none | 0 | 0 | 0 |
| foreign imperial MEP | none | 0 | 0 | 0 |

(The discipline rows overlap: one family can carry several labels. Labels are unverified.)

### Baseline comparison (same metrics, known families, read-only)

| Metric | 21 known families (10 native + 11 raster) | 12 blind families |
|---|---|---|
| Pages | 643 | 626 |
| Title-block drawing numbers | 283 (44 % of all pages; 76 % of the 374 pages of the 7 native non-raster families) | 131 (21 % of all pages; 77 % of the 170 pages of the 8 drawing-capable families) |
| Dimension annotations | 9,683 | 8,555 |
| Qualified chains (R-J1/R-J7 scope) | 253 in 73 chains (2.6 %) | **0** |
| Findings | 38 | 34 |

The blind families split sharply: four real drawing sets (f02, f07, f08, f10) extract a title-block
number on 131 of 150 pages (87 %), while four others (f05, f06, f12, f13) extract **none** on 20
pages. The title-project number is extracted on 88 pages, revision on 40, title on 41.

### Where the dimension layer stops (EV-6A funnel, blind corpus)

| Stage | Count | Share |
|---|---|---|
| annotations | 8,555 | 100 % |
| not a linear dimension | 5,112 | 60 % |
| unit not millimetre or unresolved | 2,855 | 33 % |
| no usable extension-line pair | 273 | 3 % |
| not corroborated | 259 | 3 % |
| corroborated but not in a qualified chain | 56 | 0.7 % |
| **qualified chain** | **0** | **0 %** |

The 56 chain-eligible readings (f02 2, f06 12, f07 35, f08 1, f10 6) are spread across five
families; none forms a chain. No R-J1 or R-J7 finding exists on any blind family.

### Coverage honesty and non-drawing negatives

5,283 persisted rule-evaluation pairs. Exactly one pair per family (12 in total) reports a **clean
result while examining nothing**: R-D2, an OCR-only rule that has no OCR evidence here. 36 pairs say
"could not check" (R-C1 visual deferred, R-F1 and R-G1 insufficient evidence), i.e. 3 per family.
The 407-page specification book produced 0 findings; the 1- and 2-page tender texts produced 0 and
have 0 dimension annotations. No drawing-rule finding fired on any text document after the final
(realistic) run.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Acquisition within limits | `python snapshots\ev8\tools\ev8a_intake.py acquire` | 19 files, 149,122,210 bytes, 12 families; 1 file refused at 261 MB (over 150 MB), 5 HTTP 404, 1 unreachable |
| Public characterisation | `... characterise` | 12 families, 626 pages, 609 native / 17 raster; privacy scan `{}` |
| Blind production run | `... run` | 12/12 completed, 0 failed; 2.2–48.0 s per family, 124.7 s total; peak working set 416.5 MB; no timeout, crash or empty run |
| Measurement | `... census --out snapshots\ev8\results_8a.json` | 8,555 annotations, 34 findings (24 inquiry / 10 warning), 0 chains; 5,283 coverage pairs; privacy scan `{}` |
| Private overlays | `... overlays` | 26 findings sampled, 84 dimension readings (24 corroborated, 60 not-a-dimension), 112 images; every reading passed the frame guard; 5 finding crops frame-ok, 21 page overviews, 0 frame failures |
| Unit tests | `python -m pytest snapshots\ev8\tools\test_ev8a_intake.py -q` | **18 passed** (synthetic PDFs only) |
| Privacy of published artefacts | parametrised test over `results_8a.json`, `INTAKE_MANIFEST.md`, this report | 0 URLs, 0 file-name suffixes, 0 user paths |

Findings by rule: R-H1 identifier-convention inconsistency 19, R-E1 duplicate sheet identifier 10,
R-D1 unresolved/external reference 5; all `unreviewed`.

## 5. Not verified / limitations / assumptions

- Small, non-random, public sample: 12 families, 19 files, 626 pages. It is a blind *smoke* corpus,
  not a statistical estimate; no per-discipline rate is established.
- Discipline labels are a fixed keyword list over page-head text and are demonstrably noisy; the
  "per-discipline" table is indicative only. Producer codes are PDF producer-string classes, not the
  title-block office, so "two producers" is not proven per discipline.
- The raster lane is not tested: 17 raster pages, no OCR inference was run.
- No scanned séruppdrættir, no foreign imperial MEP, landscape one family, brunahönnun one family,
  fire-report negative not acquired (404). These rows of section E of `INTAKE_SOURCES.md` are unfilled
  and were not widened to other domains.
- A 261 MB candidate was refused by the per-file limit, so its convention is untested.
- Findings and overlay images were **not adjudicated** by me. Whether R-H1/R-E1/R-D1 findings are
  right is the reviewer's eye, as in EV-7A.
- The funnel is a replay over persisted rows using the EV-6A helpers, not a re-run of the extractor;
  the chain stage uses the production grouping functions imported unchanged.
- Coverage counts depend on the persisted `rule_evaluations` vocabulary observed here
  (`evaluated_clean`, `not_applicable`, `insufficient_evidence`, `deferred_visual`,
  `candidate_detected`); a different outcome name would fall outside the two reported buckets.
- The first blind run renamed the raw files to neutral names. That manufactured 131 R-A1
  ("filename vs title block") warnings even though the title-block extraction itself was unchanged.
  It was discarded; the final run uses the real file names restored from the private manifest.
  This proves R-A1 is filename-sensitive and is a caveat for any future anonymised corpus.
- No native GUI, PDF report, assistant or installed-app acceptance; the phase does not ask for them.

## 6. Engineering-claim audit

| Claim | Stored evidence |
|---|---|
| "131 of 626 blind pages carry a title-block drawing number" | `drawing_identities.titleblock_identifier` non-empty per `run_pages`, latest run per disposable root; `results_8a.json` → `families.*.identity.with_titleblock_number` |
| "Four drawing families extract none" | same query, per family; 20 pages, 0 non-empty title-block identifiers |
| "0 qualified chains on 8,555 annotations" | EV-6A funnel replayed over persisted `dimension_annotations`; production `build_chains` count per family |
| "60 % not linear / 33 % unit unresolved" | persisted `annotation_kind`, `unit_status`, `printed_unit`; same gates as production |
| "One clean-but-unexamined rule pair per family" | `rule_evaluations` of the latest detection: `outcome = evaluated_clean` and `records_examined = 0` |
| "No finding on the 407-page specification book" | current findings (`last_seen_detection_id`) per family = 0 |
| "No crash / no timeout" | run state: return codes 0, stage wall times, peak working set |
| Overlay frames | EV-7A guard: native words under the persisted box; 84/84 reading crops frame-ok |

No user-visible claim was added to the product. The findings themselves are the unchanged
application's own output; the phase does not assert that any of them is a real drafting error.

## 7. Documentation updated

- `docs/deepseek/reports/EV-8A.md` (this file).
- `docs/deepseek/corpus/INTAKE_MANIFEST.md` — per-family counts (generated, counts only).
- `docs/deepseek/corpus/INTAKE_SOURCES.md` — appended status section, anchored at
  "sheets, page size classes, single or multi-sheet files."
- `docs/deepseek/QUEUE.md` — EV-8A status cell only.
- No `CHANGELOG.md` / `TESTING.md` / `AGENTS.md` line: no production behaviour changed. The manual's
  documentation gate applies to behaviour changes; this phase is measurement only.

## 8. Version/schema changes and pinned tests updated

None. No `CONTRACT_VERSION`, `RULE_SET_VERSION`, `INDEX_RULE_VERSION`, `REPORT_VERSION` or assistant
version changed; no test that pins a version string was edited. The disposable roots were created
fresh at schema v18. No migration, no production database opened.

## 9. Observations and risks

1. **The product's main engineering checks do not fire on unseen sets.** Zero qualified chains in
   8,555 annotations; R-J1/R-J7 produced no finding. This is consistent with EV-6A (2.6 % on known
   families) but here it is zero, and it is the largest generalisation risk: on these blind sets the
   dimension layer is present but never becomes checkable.
2. **Title-block extraction is bimodal.** Four sets 87 % of pages, four sets zero. All four zero
   families still produce annotations, so the failure is identity-only; but identity is what many
   cross-sheet checks key on. Investigate the four title-block styles before drawing conclusions
   about discipline coverage.
3. **Identity evidence is filename-sensitive.** Neutral file names manufactured 131 R-A1 warnings.
   Any anonymised corpus (or a user renaming files) will inflate identity-conflict findings. This is
   a precision risk for R-A1, not a defect of this phase.
4. **60 % of blind numeric annotations are not classified as linear dimensions and 33 % of the rest
   have unresolved units.** On imperial/unitless/civil conventions the classifier rejects most
   readings before any check. This is the practical ceiling on generalisation, not a rule bug.
5. **Page role is "drawing" for every annotation, including 223 on a 407-page specification book.**
   The non-drawing guard came from `not_a_linear_dimension`, not from page role. A page-role
   correction would reduce wasted work and is the honest presentation lever named in EV-7A.
6. **R-D2 reports clean while examining nothing** (one pair per family) — the exact misleading-clean
   shape EV-3C/EV-6A warned about, now reproduced on 12 independent sets.
7. **R-E1 fires 10 times on multi-file sets** (f02, f07, f08). It may be a real duplicate sheet or two
   PDFs carrying the same sheet; unadjudicated. Covered by the private overlays.
8. `INTAKE_SOURCES.md` source quality is mixed: 5 of 26 attempted candidates were 404 and one was
   over the size limit; the tendering links are mostly text, not drawings. Future intake should
   budget for that (outside this phase's scope).
9. No privacy incident in the published artefacts (tests scan them). One transient tool bug (double-
   encoded source literals) was found and fixed before the final characterisation; it never affected
   the production pipeline, which runs from the repository's unchanged code.

## 10. Confirmation

No production data was opened or modified; `%LOCALAPPDATA%\Teikningayfirferd`, the installed 0.9.7
app, MAIN/PILOT data and the USB installer were not touched. The held-out family
(`case-USK23080234`) was not indexed, opened or counted, and is absent from all artefacts. No
network use beyond the owner-authorised public downloads (no provider, no OCR inference, no cloud
API). No installer, no `build_release.ps1`, no install. Nothing was committed, pushed, tagged or
staged. No other queue entry was started. Raw PDFs exist only outside the repository.

VERDICT: PASS (self-acceptance only, not independent review).
