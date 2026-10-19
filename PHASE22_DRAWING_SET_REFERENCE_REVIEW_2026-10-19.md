# Phase 22 — Actionable drawing-set quality review

**Reference completeness, evidence traceability and multi-discipline readiness**

Date: 2026-10-19  
Branch: `feat/element-bound-column-dimensions`  
Starting HEAD: `9da49c7` (reported Phase 21 final)  
Source under test: commit `267dea29ed8a94e692378cc619723b7762c70d6d`  
DEV artifact: `qual-phase22-20261019-267dea2` (see §14)  
Production: MAIN `Teikningayfirferð 0.6.16` unchanged

## 0. Verdict

**DRAWING-SET REFERENCE REVIEW VERIFIED — ACTIONABLE LOCAL VALUE**

The package review is evidence-grounded, read-only, deterministic, grouped and
drillable to original PDF evidence. It does not manufacture structural
discrepancies, does not promote missing files to design errors and does not
change the 330 historical comparisons. Actionability is limited to document
coordination and package completeness; revision authority and non-structural
disciplines remain unvalidated because the supplied corpus does not contain
them.

---

## 1. Commits and branch

| Item | Value |
|---|---|
| Branch | `feat/element-bound-column-dimensions` |
| Starting HEAD | `9da49c7` |
| Implementation commit | `267dea29ed8a94e692378cc619723b7762c70d6d` |
| Final HEAD at delivery | acceptance commit on top of `267dea2` (exact SHA in the final delivery response) |
| Merged to MAIN | no |
| Production release | no |

The working tree was clean at start. No concurrent source work was present.

## 2. Reconciled reference counts (fresh 116-drawing project)

The Phase 21 raw totals reconcile without moving records between categories:

| Category | Records |
|---|---:|
| Evaluated reference records | **970** |
| Title-block drawing identities (excluded from package references) | 116 |
| Printed reference records | **854** |
| — printed callout references | 608 |
| — other printed document references (note/body) | 246 |
| Admitted view links (Phase 21 total) | **222** |
| — cross-drawing admitted view links | 218 |
| — same-drawing admitted view links (self) | 4 |
| Self-reference records (callout + body, excluding title block) | 41 |
| Document-level references resolved to a supplied drawing | 241 |
| Review occurrences (grouped issues) | **354** |
| Accounted records | **970** |

Reconciliation:

```
116 title-block identities
+ 41 self references
+ 218 cross-drawing admitted view links
+ 241 resolved document-level references
+ 354 review occurrences
= 970 evaluated records
```

The 222 admitted Phase 21 links are preserved; the review exposes 218
cross-drawing links and four same-drawing links separately. The fresh Phase 21
project has **0** property comparisons; it is not required to reproduce the
historical 330 comparisons from another run.

### Review groups

| Category | Groups | Occurrences | Affected source drawings |
|---|---:|---:|---:|
| Referenced target not supplied | 6 | 34 | 13 |
| Identifier variant supplied | 7 | 34 | 17 |
| Referenced outside project series | 1 | 1 | 1 |
| Incomplete identifier | 4 | 12 | 7 |
| Ambiguous target drawing | 0 | 0 | 0 |
| Target resolution incomplete | 0 | 0 | 0 |
| Target drawing supplied, target view not located | 40 | 200 | 44 |
| Source view not grounded | 21 | 73 | 21 |
| Revision authority unresolved | 0 | 0 | 0 |
| Ambiguous view relationship | 0 | 0 | 0 |
| Unresolved view relationship | 0 | 0 | 0 |
| **Total** | **79** | **354** | — |

## 3. Distinct referenced targets and supplied coverage

- Supplied drawings: **116**.
- Distinct printed target identifiers (non-title-block): **98**.
- Exact target identifiers supplied: **80**.
- Distinct exact targets not supplied: **14**.
  - exact absent with no one-segment variant: **6**
  - exact absent with a one-segment supplied variant: **7**
  - outside-project series: **1**
- Distinct incomplete/ambiguous target identifiers: **4**.
- Callout target identifiers: **87**.

Those 14 absent exact targets involve **31 source drawings** and **69 referring
locations**. The review shows target count, source-drawing count and location
count separately; it does not count 69 references as 69 document problems.

## 4. Verified missing-from-package examples

The review category is `referenced_target_not_supplied`; the wording is
“not found in the supplied package”, never “missing required deliverable” or
“design error”.

| Printed target | Locations | Source drawings | Example source evidence |
|---|---:|---:|---|
| `21031-TC-902-20200-3-20-002` | 9 | 3 | refs #515/#516/#518 on `21031-TC-902-20000-1-20-A44` p1; #293-#296 on `...-1-20-B41` p1 |
| `21031-TC-902-20200-3-20-003` | 8 | 2 | verified in the evidence pack |
| `21031-TC-902-20200-3-20-004` | 5 | 2 | verified in the evidence pack |
| `21031-TC-902-20200-3-50-001` | 6 | 1 | verified in the evidence pack |
| `21031-TC-902-20200-3-50-002` | 5 | 4 | verified in the evidence pack |
| `21031-TC-902-20200-3-50-003` | 1 | 1 | verified in the evidence pack |

No drawing list or package-scope authority was available, so none of these is
called a required deliverable.

### Identifier variants (review question, not confirmed missing)

| Printed target | Supplied variant | Locations |
|---|---|---:|
| `21031-TC-902-20100-5-S1-002` | `21031-TC-902-20100-3-S1-002` | 5 |
| `21031-TC-902-20100-5-S1-004` | `21031-TC-902-20100-3-S1-004` | 2 |
| `21031-TC-902-20100-5-S1-006` | `21031-TC-902-20100-3-S1-006` | 1 |
| `21031-TC-902-20200-3-10-001` | `21031-TC-902-20100-3-10-001` | 5 |
| `21031-TC-902-20200-3-20-001` | `21031-TC-902-20100-3-20-001` | 6 |
| `21031-TC-902-20200-3-30-001` | `21031-TC-902-20100-3-30-001` | 6 |
| `21031-TC-902-20200-3-40-001` | `21031-TC-902-20100-3-40-001` | 9 |

The one-segment rule is conservative: same segment count, same final two
segments, exactly one different segment. It is evidence for a review question,
not proof of a typo or of the same document.

**Outside project series:** ref #687 prints `31031-TC-902-20100-3-00-005`;
`21031-TC-902-20100-3-00-005` is supplied. The project prefix differs. The review
says “outside project series / package scope unconfirmed”, not “missing”.

## 5. Ambiguous, incomplete and refused examples

### Incomplete printed identifier (12 records, 4 identifiers)

| Printed identifier | Locations | Source drawings |
|---|---:|---:|
| `21031-TC-902-20100-3-001` | 3 | 1 |
| `21031-TC-902-20100-3-003` | 1 | 1 |
| `21031-TC-902-20100-3-004` | 2 | 2 |
| `21031-TC-902-20100-3-005` | 6 | 4 |

These are printed short forms that match several full supplied identifiers. The
review does not select one target. Example source refs: #707-#709 on
`21031-TC-902-20000-1-00-A43` p1.

### Target view not located (40 groups, 200 records)

The target drawing exists; no unique printed target-view heading matched the
callout label under the existing Phase 21 view evidence. Examples:

- `21031-TC-902-20000-1-00-A43`, callout labels 1/2/3/4/5/6… — 19 records,
  4 source drawings.
- `21031-TC-902-20000-1-10-A43`, same family — 19 records, 6 source drawings.
- `21031-TC-902-20000-3-ZZ-004`, labels 8… — 15 records, 1 source drawing.

This category is an application-resolution question, never proof that the view is
absent from the printed sheet. The source crop for a representative case shows
the printed callout `1 SNIÐ` and target `21031-TC-902-20000-1-20-A41`; the target
page is a plan with no matching printed `1 SNIÐ` heading.

### Source view not grounded (21 groups, 73 records)

The printed callout exists, but the source callout could not be assigned to a
grounded view without distance guessing. Examples:

- `21031-TC-902-20100-3-XX-004`: 6 records.
- `21031-TC-902-20100-3-XX-005`: 3 records.
- `21031-TC-902-20000-3-ZZ-010`: 2 records with target
  `21031-TC-902-20000-3-ZZ-010`.

### Refused references

Phase 21 recorded 91 refused links. Of these, 73 are present-target source-view
refusals and 8 are absent-target records whose source view was also unresolved;
10 are self-target refusals. The review assigns each record one primary category,
so the absent-target category owns the eight absent-target records and the
source-view category does not double-count them.

### Revision authority

No real revision conflict exists in the fresh corpus: all resolved source/target
revisions are explicitly `T01`, and `revision_authority_unresolved` is 0. The
category is implemented and synthetically tested for a T02/T01 mismatch, but it
is **not** claimed as a real-corpus finding. This is a limitation, not silent
success.

## 6. Incorrect-reference negative controls

The review does not treat ordinary drawing content as a package reference:

- 3,269 dimension annotations are outside the reference projection; they do not
  become missing-drawing groups.
- 116 title-block identities are excluded from printed reference counts.
- 41 self references are excluded from package issues.
- 246 note/body document mentions are resolved at document level, not reported
  as missing documents when the target is supplied.
- `1:50`, `200`, `B41`, `K10`, `Ø16 c/c 200` and reinforcement notation are not
  matched as drawing identifiers.
- The direct PyMuPDF scan found **0** full printed identifiers missing from the
  persisted reference set across 116 pages and 528 direct identifier
  occurrences. This is a false-negative control for full identifiers, not a
  claim that every human-recognisable reference was parsed.
- Four short printed identifiers remain unresolvable; they are reported as
  incomplete identifiers, not as missing drawings.

No real corpus example of a full printed identifier rejected by the current
parser was found in the direct scan. Partial/short forms are captured and
reported. This is a **negative result**, not evidence of parser completeness.

## 7. Distinct actionable review groups

- **79** distinct review groups.
- **354** referring locations.
- **14** distinct exact absent targets (6 not supplied, 7 variant, 1 outside
  project series).
- **4** incomplete identifiers.
- **40** target-view groups.
- **21** source-view groups.
- **31** source drawings affected by absent targets.
- **69** referring locations to absent targets.

The UI shows category → group → all occurrences, so repeated references to one
target are not separate Findings.

## 8. Source PDF evidence and navigation

Each occurrence retains:

- source drawing identifier and revision;
- exact printed reference text and marker label;
- source page UID/index, relative PDF path, SHA-256 and size;
- source reference-text bbox and callout marker bbox;
- target printed identifier, exact target page (when supplied), target view
  status and candidate context;
- checked / why / resolve-with text and the raw technical reason.

Navigation:

- a missing target opens **only** the source PDF at the exact callout/marker
  bbox;
- a variant or ambiguous target is **not** opened as if it were exact;
- a supplied exact target opens the target page, and the target pane focuses the
  target heading bbox when the target view is resolved;
- a target view that was not located opens the target sheet only, with an
  explicit “view not located” note;
- no invented or unrelated target PDF is shown.

The evidence tool verified all 40 sampled groups (20 reviewed + 20 held-out) at
occurrence level: source PDF present, source page in range, source text and bbox
contain the printed reference, source marker bbox contains the label, source
filename matches the identity, exact target absence/variant/incomplete
multi-match or supplied target page is supported, and source/target PDF SHA-256
and size match persisted evidence.

## 9. Package absence vs confirmed document defect

**Package absence** (`referenced_target_not_supplied`): the exact printed
identifier is not among the 116 supplied drawings. This is a verified
observation about the supplied collection.

**Confirmed missing required deliverable**: not produced. It requires a separate
authoritative drawing list, issue sheet or package-scope record. None was
available.

**Confirmed document defect**: not produced. An unresolved extraction or an
unlocated target view is not proof of a faulty printed reference or a design
error.

The UI strings say “ekki í pakkanum”, “staðfest pakkaathugun” and
“ekki fullyrðing um að skjalið vanti eða að hönnun sé röng”. They never say
“hönnunarvilla”.

## 10. GUI review and report/export behavior

DEV-only Results card: **Teikningapakkinn (DEV)**.

- Summary: supplied drawings, distinct referenced targets, exact supplied
  targets, absent targets, absent-target source drawings and locations,
  ambiguous identifiers/records, callout count, resolved references, admitted
  view links, document-level resolved references, references needing review and
  group count.
- Reconciliation line: accounted / evaluated records.
- Category groups with description and counts.
- Group detail: evidence state, review status (`unreviewed`), availability,
  checked/why/resolve-with, technical reason and all occurrences.
- Occurrence detail: exact reference, source/target identifiers, target view,
  bboxes, and source/target PDF panes.
- No new Findings are written; package review is a separate issue class.
- **Report/export:** no Phase 22 section was added to the existing PDF report.
  Existing report semantics and 330 historical comparison records are untouched.
  The review is available in the DEV inspector only. This is an intentional scope
  boundary for this milestone, not a claim of report integration.

## 11. Measured processing cost and UI responsiveness

Recorded on the fresh 116-drawing Phase 21 project, read-only:

| Measurement | Value |
|---|---:|
| Phase 22 review build | ~0.2 s |
| `view-references` bridge response | ~1.24 s |
| Full response payload | 2,645,745 bytes |
| Review object | 1,444,479 bytes |
| SQLite file before/after | 61,480,960 / 61,480,960 bytes |
| SQLite SHA-256 before/after | identical |
| Added SQLite growth | 0 bytes |
| Provider calls | 0 |

The response is bounded to 79 groups and 354 occurrences; it does not rescan
native vectors or PDFs per UI filter. Occurrence detail is rendered only when a
group is opened. In the installed DEV GUI on the 116-drawing project, clicking
“Hlaða tengslum” rendered the complete package summary in **2.28 s**, and a
group modal opened in **63 ms**. The source/target PDF panes finished loading in
about **6 s** for the two real sheets (PDF rendering, not review projection);
the target sheet opened sheet-only at 13% and the source sheet at 187% with the
callout highlighted.

## 12. Held-out and software-review results

Evidence pack: outside Git at
`C:\Users\goe\AppData\Local\Temp\kilo\phase22-evidence\` (contains customer
identifiers/crops; never commit).

- Reviewed subset: **20/20 groups** passed all occurrence-level checks.
- Held-out subset: **20/20 groups** passed all occurrence-level checks.
- Stratification: absent targets, variants, outside-project, incomplete,
  target-view and source-view categories; 40 disjoint groups total.
- Direct false-negative scan: 116/116 pages opened and hash-verified, 528 direct
  full identifiers, 0 unmatched persisted-reference pages.
- Crops: 40 source crops generated outside Git and visually spot-checked
  (absent, variant and target-view cases).

**Limitations:** no qualified-engineer labels were supplied. These are
developer/software checks, not a corpus-wide precision/recall estimate. The
held-out subset is not engineer-adjudicated ground truth. Target-view absence and
source-view grounding remain application claims, not independent proof about the
printed sheet. No non-structural discipline was validated.

Independent adversarial review was performed twice. The first pass found five
blocking edge cases (non-terminal target statuses, nondeterministic ties,
unscanned evidence, stale-evidence tool behavior, ambiguous-target UI wording);
all were fixed and re-reviewed. The second pass closed B1-B5 and found only
should-fix/nits; the remaining should-fix items were addressed before delivery.
No blocker remains.

## 13. Preservation of historical engineering comparisons

- Historical Phase 20 qualification database:
  `C:\Users\goe\AppData\Local\Temp\kilo\phase20\reconcile.sqlite3`,
  SHA-256 `823877D5C903C68CA44053D6806CBB6359FA04F1504678C05C946D85B5804BE3`,
  **330** `visual_comparisons`, all `equal_comparable`; unchanged and read-only.
- Fresh Phase 21 project: **0** property comparisons; unchanged.
- Phase 22 writes no comparison and no finding.
- S2 type-level semantics and comparison admission gates are unchanged.
- No S4 source-side dimension was inferred; no new cross-drawing property
  comparison was attempted.

## 14. Installed DEV acceptance

Qualification build (DEV only; never tagged or published):

| Item | Value |
|---|---|
| Qualification id | `qual-phase22-20261019-267dea2` |
| Source commit | `267dea29ed8a94e692378cc619723b7762c70d6d` |
| Source dirty | `false` |
| Build time | 2026-10-19T08:50:06Z |
| Installer | `dist/qualification/qual-phase22-20261019-267dea2/Teikningayfirferd-Setup-0.5.3-qual-qual-phase22-20261019-267dea2-x64.exe` |
| Installer SHA-256 | `A2261F4F8E89E34AC6C198BA55073801B2D4D0DE695E7E81E6617A9654F9377A` |
| DEV exe SHA-256 | `CE7E47AA687894D67D288CF0A9C194A312736C442D97DAEF5B9671A928899000` |
| Engine SHA-256 | `44923961A39DF2512083F54580146B1A4BB90E594DFB43233E06B879D2469C68` |
| Installation identity | `Teikningayfirferð DEV` / `is.bimreview.teikningar.dev` / `TeikningayfirferdDEV.exe` |
| Mutable data root | `%LOCALAPPDATA%\Teikningayfirferd-DEV` |

Installed-GUI acceptance used the existing registered 116-PDF DEV project
`prj-18df52389f284df4` (run `run-20261017-125300-aaa2df24`), reindexed by the
installed DEV app in deterministic basic mode. No cloud consent, provider call,
V2 analysis or comparison was requested.

Verified in the installed GUI:

- package summary: 116 supplied, 98 referenced target identifiers, 80 supplied
  exact, 14 not supplied, 31 affected source drawings, 69 referring locations,
  4 ambiguous identifiers / 12 records, 608 callouts, 459 resolved references,
  222 admitted view links, 241 document-level references, 354 review occurrences,
  79 groups, reconciliation 970/970;
- missing target `21031-TC-902-20200-3-20-002`: group shows 9 occurrences,
  3 source drawings; occurrence #1485 opens **only** the source PDF at the exact
  callout bbox, with “Engin mark-PDF er í pakkanum”;
- supplied target `21031-TC-902-20000-1-00-A41`: group shows target in package,
  no target view located; occurrence #1174 opens the source sheet at 187% with
  the callout highlighted and the target sheet sheet-only at 13%, with an
  explicit “marksýnin fannst ekki” note; no unrelated target was invented;
- package review load 2.28 s; group modal 63 ms; PDF pane render about 6 s;
- `view-references` on the installed project was read-only:
  before/after SHA-256 equal and size 55,672,832 bytes unchanged;
- fresh project `visual_comparisons = 0`; no new property comparison;
- MAIN `Teikningayfirferð 0.6.16` remains installed at
  `%LOCALAPPDATA%\Teikningayfirferð` (exe SHA-256
  `ACB7E05DCCF8420590293EF2D1BAE0B0986A983259CC8582B5D3ADE8DDDBE254`) and was
  not modified.

## 15. Test and independent-review evidence

- Python: **1840 passed, 6 skipped, 0 failed** (full suite).
- Rust: **146 passed, 0 failed, 1 ignored**.
- TypeScript typecheck: clean.
- Layout contract: **78/78 passed**.
- Packaging guards: workspace paths, release publication, qualification channel
  and toolchain provenance all passed.
- Phase 22 tests: 27 targeted tests (model, bridge read-only/stale gate,
  evidence-tool guard).
- Independent adversarial review: two passes; blockers fixed and re-reviewed.
- No live DeepSeek dispatch, no bSDD/IFC/external dictionary call, no customer
  data transmission.

## 16. Future multi-discipline data requirements

The common layer is discipline-neutral. It uses only printed drawing identifiers,
target availability and existing view evidence; it does not assume S-marks,
structural columns or dimensions use.

For each future discipline, collect a local, permission-cleared evaluation set:

| Discipline | Required inputs | Positive examples | Negative controls |
|---|---|---|---|
| Architectural | plans, sections, details, drawing list, revisions | detail/section callouts to supplied and absent sheets | room numbers, door/window tags, grid labels, scale legends |
| Plumbing/drainage/heating | plans, risers/system diagrams, schedules, details | cross-sheet equipment/riser references | pipe sizes, slopes, fixture tags |
| HVAC/mechanical | plans, schematics, equipment schedules, details | duct/equipment detail references | airflow values, duct sizes, equipment numbers |
| Electrical | plans, single-line/system diagrams, schedules, details | panel/feeder/detail references | circuit numbers, cable sizes, device tags |
| Mixed package | all of the above plus drawing list and issue/revision record | cross-discipline references | discipline-specific notation |

Each set needs multiple revisions where available, local-development permission,
and a held-out subset. Do not infer discipline-specific logic before that data
exists.

## 17. One narrowly defined next engineering-value opportunity

**Integrate an authoritative drawing-list/issue-sheet comparison** for the
missing/variant target groups: import a user-supplied drawing list and classify
each `referenced_target_not_supplied` group as “listed but not transmitted”,
“listed and supplied under a variant identifier”, or “not in the contractual
list”. This is the smallest next step that turns package absence into a
defensible completeness conclusion without inferring design errors.

---

**Final verdict: DRAWING-SET REFERENCE REVIEW VERIFIED — ACTIONABLE LOCAL VALUE**
