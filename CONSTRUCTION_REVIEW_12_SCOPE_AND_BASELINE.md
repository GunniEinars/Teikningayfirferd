# CONSTRUCTION REVIEW-12 — SCOPE AND BASELINE

**Date:** 2026-11-09  
**Status:** source acceptance slice, unreleased, not pushed, not independently reviewed  
**Scope:** integrated engineering acceptance, source integrity and bulk-review
stabilisation of the accumulated ADAPTIVE ENGINE-2A and CONSTRUCTION REVIEW-1 –
CR11 source state. CR12 adds no new engineering discipline, rule family,
scheduler, provider, OCR model or installer policy.

---

## 1. Canonical source baseline

| Item | Value |
|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD at CR12 start | `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b` |
| Working tree | authoritative; AE-2A and CR1–CR12 changes are uncommitted |
| Schema | v18 |
| `INDEX_RULE_VERSION` | 2.9.12 |
| Release state | MAIN 0.9.5 and PILOT 0.5.3 were not installed over, modified or uninstalled; USB and installed user data were not touched |

### 1.1 Durable recovery checkpoint

A source-only, non-destructive checkpoint was created before any CR12 source
edit:

`C:\Users\goe\Build\_archive\teikningayfirferd\cr12-source-checkpoint-20261109T1450Z`

Contents:

- `worktree/` — tracked and untracked source, tests and documentation, excluding
  `.git`, `.kilo`, `.venv-ocr`, `bim_review_engine/data`,
  `desktop/node_modules`, `desktop/dist`, `desktop/artifacts`,
  `desktop/src-tauri/engine`, `desktop/src-tauri/target`, root `dist`,
  `__pycache__` and `.pytest_cache`.
- `patches/working-tree.patch` — `git diff HEAD --binary`.
- `patches/staged.patch` — `git diff --cached --binary` (empty).
- `bundle/all-refs.bundle` — all repository refs.
- `bundle/all-refs-with-backup.bundle` — all refs plus temporary refs for the
  dangling stash/dangling commits, so they survive garbage collection.
- `meta/` — HEAD, status, branches, tags, stash list, log, fsck.
- `MANIFEST.sha256` / `MANIFEST.json` — 2 306 files, 233 MB, verified with 0
  hash mismatches.
- `README.md` — recovery instructions.

The checkpoint contains no client drawings, credentials, installed data, private
databases or release artifacts.

A second, post-change source-only checkpoint
`C:\Users\goe\Build\_archive\teikningayfirferd\cr12-source-final-20261109T1659Z`
preserves the final CR12 working tree (2 319 files, 0 hash mismatches). Both
copies are external recovery material, not a release and not a substitute for an
authorized commit.

### 1.2 Dangling stash finding

`git stash list` is empty. A dangling stash commit
`6a9071bca6f6e941c0cbd7ed92d12cf613a9e427` (2026-11-09 13:38Z) exists, but it is
an **earlier** snapshot: patch-id `5008bd59` versus the current working-tree
patch-id `18cc3938` (7 167 versus 7 592 insertions), and it has only two parents
so it did not contain untracked files. The current working tree is authoritative
and was copied verbatim. The dangling commit was nevertheless preserved in the
backup-ref bundle.

No reset, stash, discard, global reformat, stage, commit, push, tag or release
was performed without authorization.

---

## 2. Environment

| Tool | Version |
|---|---|
| Python (base) | 3.12.x (`python` on PATH) |
| OCR qualification environment | `.venv-ocr` (separate; OCR-specific evidence only) |
| Node | v24.12.0 |
| Rust/Cargo | installed; MinGW target used by the desktop build |
| Native application | actual Tauri/WebView2 debug source app, isolated `BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` / `WEBVIEW2_USER_DATA_FOLDER` |

The local OCR cold-index cost remains the known CR6 limitation and was not
re-optimised in CR12.

---

## 3. Version truth after CR12

| Contract | Version |
|---|---|
| `RULE_SET_VERSION` | **3.10.0** |
| `CONTRACT_VERSION` | **1.50.0** |
| `COVERAGE_VERSION` | **1.18.0** |
| `REPORT_VERSION` | **1.5.24** |
| `ASSISTANT_VERSION` | **1.3.12** |
| `OPENING_PROPERTY_VERSION` | **1.0.1** |
| `OPENING_SCHEDULE_VERSION` | 1.0.1 |
| `INDEX_RULE_VERSION` | 2.9.12 (unchanged) |
| Schema | v18 (unchanged) |

The Phase 5H/5I tracked `constants.py` and dependent artifact hashes were
re-baselined through the existing logged generators, not hand-edited.

---

## 4. Capability inventory

Status vocabulary: **IMPLEMENTED** (production source), **EXECUTED** (run on
real or production-shaped data in this acceptance), **TESTED** (automated and/or
native journey), **PARTIAL** (bounded evidence or known limitation), **NOT
VERIFIED** (no CR12 execution), **UNSUPPORTED** (not claimed).

| Capability | Registered production path | CR12 status |
|---|---|---|
| Native text/vector extraction | extract → index | IMPLEMENTED, EXECUTED on 75/116/39/20/91-page collections, TESTED |
| Local OCR evidence | feature-flagged offline OCR path | IMPLEMENTED, PARTIAL (CR6 mixed 20-page evidence; cold cost open) |
| Drawing identity / revision qualification | identity layer + `drawing_identities` | IMPLEMENTED, EXECUTED, TESTED; PARTIAL (ambiguous/unresolved pages disclosed) |
| Reference and view relationships | `references.py`, `reconcile.py`, `view_references.py` | IMPLEMENTED, EXECUTED on the corpus cases; PARTIAL (navigation-only relationship class; no value-independent subject binding in the reference projection) |
| R-D1 documentary reference inquiry | rule lifecycle | IMPLEMENTED, EXECUTED (39-page case: 4 advisory inquiries), TESTED |
| R-D2 qualified OCR documentary inquiry | CR6 qualification layer | IMPLEMENTED, EXECUTED in CR6 evidence (20-page mixed), TESTED; CR12 did not re-run OCR |
| Grid-axis classification / correspondence | CORE-Q10/Q12 read-only | IMPLEMENTED, TESTED in prior slices; NOT RE-RUN in CR12 |
| Grid-subject comparison | CONSTRUCTION REVIEW-1/2 | IMPLEMENTED, TESTED in prior slices; NOT RE-VERIFIED on a fresh comparison run |
| Explicit project-property consistency | CONSTRUCTION REVIEW-3 | IMPLEMENTED, TESTED in prior slices; NOT RE-VERIFIED on a fresh comparison run |
| R-J1 dimension-chain integrity | `dimension_chain.py` | IMPLEMENTED, EXECUTED (116-sheet: 114 checks; 91-page archive: 20; 20-page: 2), TESTED |
| R-J2 foundation type/plan consistency | `foundation_pads.py` | IMPLEMENTED, EXECUTED (116-sheet: 6 types, 34 occurrences, 34 checks), TESTED |
| R-J3 architectural type/schedule membership | `opening_schedule.py` | IMPLEMENTED, EXECUTED (75-page: 1 schedule, 11 types, 128 occurrences), TESTED |
| R-J4 opening-property consistency | `opening_property_consistency.py` | IMPLEMENTED, EXECUTED (75-page: 2 checks/2 claims; fixture: 2 checks/1 different), TESTED; corrected in CR12 |
| CR9 distinct-issue grouping | `bulk_review.py` | IMPLEMENTED, EXECUTED (archive: 1 034 occurrences → 25 issues; 116-sheet: 38 → 30), TESTED |
| Review lifecycle / persistence | review service + append-only audit | IMPLEMENTED, EXECUTED natively (accept/save/restart), TESTED |
| Coverage and report projection | contract + both PDFs | IMPLEMENTED, VERIFIED natively (5-page management, 9-page detailed) |
| Deterministic assistant | `review_assistant.py` | IMPLEMENTED, VERIFIED natively (offline answer consistent with coverage) |
| V1/V2 provider path | existing provider boundary | Not exercised; no provider request or network was made in CR12 |

---

## 5. What CR12 deliberately did not change

- No new engineering rule family, comparator, evidence store, scheduler,
  provider, OCR model, VLM path, installer or release.
- No schema migration and no `INDEX_RULE_VERSION` change.
- No installed MAIN/PILOT database, USB artifact or client drawing was modified.
- No commit, push, tag or distribution.

---

## 6. Method

1. Record and checkpoint the exact working tree.
2. Read the canonical documentation and current implementation.
3. Re-run R-J3/R-J4 read-only on the preserved real CR11 run and prove the
   comparison-independence defect.
4. Add a production-path regression fixture and correct only the demonstrated
   defect.
5. Re-run focused suites after each edit.
6. Exercise the actual Tauri/WebView2 source app against four isolated projects.
7. Exercise the native Save As dialog for both report kinds and cancellation.
8. Re-run the app and verify accepted review decisions persist.
9. Run the complete isolated Python suite on the final tree.
10. Reconcile documentation with the verified state and preserve historical
    claims as historical.
