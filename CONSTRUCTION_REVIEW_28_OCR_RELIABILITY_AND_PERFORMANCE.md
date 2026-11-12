# CONSTRUCTION REVIEW-28 — OCR operational reliability and performance

Date: 2026-11-10
Status: runtime evidence from the real local OCR stack; no new scheduler.

## Reliability probe

A two-page image-only project was indexed in two **separate processes** on the
same durable database.

### Phase `low` — near-zero per-page OCR budget

- `Config.ocr_page_time_budget_s = 0.001`.
- 2 pages; page 1 was interrupted with **6 planned regions still pending**;
  page 2 was not started.
- `ocr_timed_out=true`, `ocr_interrupted=true`, 0 completed regions, 0
  observations.
- Page 1 `index_states.status=pending`, error `OCR cancelled with unprocessed
  regions`; page 2 `pending`, 0 attempts.
- The process exited normally — **no crash and no hang**.

### Phase `high` — fresh process, normal budget

- Same run, `BIM_OCR_MODEL_DIR` unchanged, budget 300 s.
- Both pages indexed; page 1 resumed with **attempt 2**, page 2 with attempt 1.
- Both OCR runs completed with 6/6 regions and 14 lines per page.
- 2 raster-qualified chains: 1 exact (800 = 800) and 1 advisory disagreement
  (800 vs 810).
- No duplicate work, no lost page, no reviewer data involved.

### Answers

| Question | Answer | Evidence |
|---|---|---|
| Can one difficult page stall the whole project? | It can stop the page and the pass, but not hang or crash the process; the durable page remains resumable | low phase |
| Can the worker be safely stopped? | Existing page-budget/cancel path stops before the next region and records pending state | low phase |
| Does partial progress survive interruption? | Planned regions and pending page state survive in SQLite | low/high phases |
| Can remaining sheets continue? | A fresh process resumes the interrupted page and processes the remaining page | high phase |
| Does the job recover on restart? | Yes at the durable index/OCR-cache boundary; no page was lost | high phase |
| Are reviewer decisions preserved? | Review store is separate; native review acceptance persisted across reload (see native acceptance) | native acceptance |
| Are stalled processes cleaned up? | Existing page-budget/worker lease behavior unchanged; no new process manager | unchanged |
| Are OCR failures partial coverage? | Yes: interrupted/timeout is `partial/unread`, not a completed review | low phase |

### Residual limitation

A single ONNX inference call still has no hard per-region wall-clock boundary; the
existing page budget and cancellation are checked around regions. A genuinely
pathological region can delay until the page budget is observed. This remains an
**Engineering BETA reliability limitation** and is the recommended next priority.

## Performance (controlled clean image-only pages)

Measured on the 1191 × 842 pt sheet rasterised at 300 dpi and OCR'd at 200 dpi:

| Case | Index (incl. OCR) | OCR | Detection (R-J1) | Peak working set |
|---|---:|---:|---:|---:|
| clean single page, fresh process | 15.98 s | 15.36 s | 0.016–0.037 s | 844.2 MiB |
| suite `equal` | 15.16 s | 14.71 s | — | — |
| suite `changed` | 18.21 s | 17.53 s | — | — |
| suite `ambiguous_scale` | 23.25 s | 22.55 s | — | — |
| suite `missing_tick` | 24.32 s | 23.47 s | — | — |

The non-OCR pipeline (extraction, raster apparatus, indexing, persistence) is
about **0.45–0.85 s/page**; OCR inference dominates. R-J1 itself is
milliseconds. Peak working set includes the OCR model, PyMuPDF and OpenCV in one
process.

## Bulk estimate (labelled, not a guarantee)

A scanned folder is OCR-bound. At the measured clean-page range (about 12–25 s
per page) and a 0.5–0.9 s non-OCR pipeline:

- 20 pages: roughly 4–8 minutes.
- 100 pages: roughly 20–42 minutes.
- 200 pages: roughly 40–83 minutes.

Genuine historical scans measured in CR27 were substantially slower
(113–173 s/page), so a 200-sheet archival set can be hours, not minutes. These are
projections, not measured guarantees.

## Memory

A fresh single-case process peaked at **844.2 MiB**. The eight-case suite in one
process peaked at about 850–917 MiB cumulatively; per-page memory did not grow
materially across cases. The application remains usable but OCR is the dominant
resource consumer.

## Cancel/restart

- The page budget is checked before each region; an interruption leaves the page
  pending and the run incomplete.
- A fresh process reuses the durable database and OCR cache and completes the
  admitted work.
- The existing extraction-worker lease/run-recover behavior is unchanged.
