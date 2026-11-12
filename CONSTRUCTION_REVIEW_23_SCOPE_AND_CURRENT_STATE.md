# CONSTRUCTION REVIEW-23 — scope and current state

Date: 2026-11-10. Author: DeepSeek V4.1 Flash 1017 (development agent).
Status: **completed technical readiness audit; no installer built or installed.**

This record is the entry point for the CR23 release-readiness and Engineering
BETA assessment. It does not replace the canonical architecture documents.

## Repository state at the start of CR23

| Item | Value |
|---|---|
| Canonical root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD | `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b` |
| Working-tree entries | 240 (72 tracked modifications, 168 untracked) |
| Uncommitted production work | CR1–CR22 accumulated changes; no CR23 feature work |
| Source checkpoint | `C:\Users\goe\Build\_archive\teikningayfirferd\cr23-source-rc-20261110T0915Z` (2,103 files, 0 missing, 0 SHA-256 mismatch) |

The working tree contains substantial uncommitted source. It must not be
mistaken for the historical HEAD: a build from `dab60c9` alone would omit every
CR1–CR22 capability and every CR23 correction. The CR23 snapshot above includes
tracked and untracked source, tests, canonical Markdown, sanitized evidence,
dependency locks, tool versions and the approved OCR model payload.

## Actual pipeline (source and installed boundaries)

```
folder → inspect/registration → source SHA-256 manifest → extraction
→ indexing (native + optional local OCR) → identity/title block
→ references and relationship graph → deterministic rules (R-A…R-J4)
→ V1 native comparison (type-level, grid, revision, duplicate submission)
→ V2 local engineering plan/execution → comparisons/findings lifecycle
→ Results/Review (human decision) → management/detailed PDF → grounded assistant
```

The fresh CR23 run exercised the production path end to end with four real
drawings (20 pages), native extraction on 10 pages, local OCR on 16 required
pages (12 completed, 4 incomplete), 415 dimension annotations, 33 views, 14
references, 6 advisory R-D1 inquiries, 0 visual comparisons, 0 provider
responses, a saved human review decision, restart persistence, both report
builders and the deterministic assistant. See
`CONSTRUCTION_REVIEW_23_NATIVE_ACCEPTANCE.md`.

## Capability boundary (do not conflate these)

| Capability | Source/development | PILOT distribution | Frozen/installed build |
|---|---|---|---|
| Native PDF extraction, identity, views, rules | present | present | present if the frozen engine contains the same source |
| Local offline OCR | present; needs `requirements-ocr` and approved models | present when packaged with the qualification OCR authority | only with the compiled OCR qualification marker and approved model payload |
| V2 local engineering runtime | `BIM_V2_DEV=1` plus a synthetic/qualification data root in a portable source app | enabled for the isolated PILOT data root; live V2 consent refused | same as PILOT only in a build compiled with the pilot/installed capability |
| V2 live provider | explicit DEV/consent path only | refused | refused unless the release-specific live consent path is deliberately used |
| DEV dimension/view-reference inspectors | present | view-reference inspector only; dimension inspector refused | build dependent |
| Review decisions, PDFs, assistant | present | present | present if the frozen assets match the source |
| Raster engineering geometry | **not implemented** (OCR text only; raster geometry `DEFER`) | same | same |

The source-development Tauri/WebView2 app used for CR23 is **not** the frozen
Windows application. Passing a source test is not evidence that the frozen
installer contains the same code, assets, OCR models or WebView2 runtime.
`CONSTRUCTION_REVIEW_23_PACKAGING_PREFLIGHT.md` records the preflight result and
the authorization-gated step that remains.

## CR23 product-direction update

The next delivery target is a **POWERFUL ENGINEERING BETA INSTALLER**, not the
smallest possible PILOT. This changes the readiness decision, not the code
architecture:

- Technical installer readiness and Engineering BETA product readiness are
  separate verdicts (`CONSTRUCTION_REVIEW_23_ACCEPTANCE.md`).
- The existing deterministic engine, V1/V2 integration, review workspace, PDFs
  and assistant are the base; no new recognition subsystem was added in CR23.
- Engineering BETA requires demonstrated substantive value on real unfamiliar
  sets, not only extraction, equal-value verification or synthetic fixtures.
- This CR23 audit found one demonstrable truth/accounting defect and corrected it
  (`CONSTRUCTION_REVIEW_23_ACCOUNTING_TRUTH.md`). No other production defect was
  demonstrated within the bounded CR23 evidence.

## CR23 corrections

Only one production correction was made:

- `bim_engine/input_accountability.py` and `bim_engine/review_contract.py`: a
  deferred **local** V2 task is no longer reported as an “uncertain external
  request”. The real fresh run reported 10 uncertain external requests in
  Results and the detailed PDF while the durable provider accounting recorded 0
  and `visual_model_responses` was empty. After the correction both UI and PDF
  report 0, while 34 local tasks/questions remain truthfully visible.
- Contract version `1.54.0 → 1.54.1`; report version `1.5.28 → 1.5.29`.
- Regression test: `tests/test_construction_review_23_accounting_truth.py`.
- A stale frontend test expectation (`ASSISTANT_VERSION 1.3.0` vs the actual
  `1.3.13`) was corrected; the assistant behaviour did not change.

No comparator, OCR model, provider, schema, scheduler, installer policy or
installed data was changed.

## Documentation and preservation

- Prior PILOT/MAIN release records are preserved unchanged.
- Installed MAIN, DEV and PILOT data were not written. The newest installed
  database timestamp observed during CR23 is older than the session start, and
  `dist/` was not modified.
- CR23 evidence is sanitized under `snapshots/construction_review_23/`; real
  drawing PDFs and drawing-content evidence images are not committed.
