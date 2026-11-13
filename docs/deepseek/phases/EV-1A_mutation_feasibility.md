# EV-1A — Can we plant a realistic single-value error in a real PDF? (feasibility only)

**Why.** To measure what the engine misses we plant known errors in disposable copies of real
drawings. First we must prove a printed number can be changed in place without disturbing
anything else, and that the engine still reads the changed number as native text at the same
place. If we cannot, the oracle must be built differently and we need to know before investing.

**Depends on:** EV-0B accepted (it names the families and identity classes).

**Allowed new files only:** `snapshots/ev1/tools/mutate_pdf.py`, one unit test for it,
`docs/deepseek/reports/EV-1A.md`. No production source change.

**Rules that matter most:** privacy (print booleans and counts only; never the text or numbers
of real drawings — the mutated values themselves go to a ledger file under `%TEMP%` that you do
not open), disposable copies only under `%TEMP%\kilo\ev1\`, held-out family excluded, no
network/provider/OCR.

## Steps

1. **Reuse first.** Grep `snapshots/` and `bim_review_engine/tests/` for existing value-change
   tooling (CR18 A/B text mutation, CR27/CR28 image-only derivatives and changed-overall tests,
   tests that materialise PDFs with PyMuPDF). In the report: what exists, what you reused. Do not
   duplicate existing infrastructure.
2. **Edit function.** Write `mutate_pdf.py` with `replace_native_text(pdf_in, pdf_out, page_index,
   bbox, old_text, new_text)` using PyMuPDF: redact the span, insert the new text at the same
   baseline/size with the original font if it is embeddable, else a same-size standard font.
   Return a result record (success, font_kept, bbox_before, bbox_after) — records only; never
   print the texts.
3. **Feasibility measurement.** For each present, non-held-out family (from `inventory.json`),
   take up to 40 numeric native text spans (printed dimensions, levels, property values — the
   classes EV-0B counted) from copies and attempt a mutation. For each attempt record:
   (a) edit succeeded; (b) the page still renders (PyMuPDF `get_pixmap` works) and ONLY the target
   region's pixels changed (pixel diff outside the bbox + margin is zero); (c) after re-extracting,
   the changed number is native text with a bbox overlapping the original within 2 pt; (d) the
   engine's own text-run extraction (use the production extractor function, find it by Grep)
   returns the new value for that page; (e) font kept or replaced. Failure reasons are grouped
   (subset font, Identity-H, rotated page, glyph missing, other).
4. **Report per family:** attempts, successes, success rate with denominators, font-kept
   share, failure-reason histogram. State honestly that a replaced font means the mutated value is
   still native text but is a small departure from a real drafting error.
5. **Gate in the report:** if success rate is < 50 % on EVERY family, set verdict `BLOCKED` with
   that finding and propose the smallest alternative (for example editing only spans with
   embeddable fonts, or generating derived PDFs from the engine's own fixtures). Do not build the
   alternative in this phase.
6. **Unit test:** a PDF generated in code with a few text spans; value changed; bbox preserved;
   all other text unchanged; non-target pixels identical.

## Done when

The tool and test exist, the per-family feasibility table is in the report, and the gate
statement is explicit.

## Report: `docs/deepseek/reports/EV-1A.md` (10 headings). Do not start EV-1B.

## Findings from EV-0B that change this phase (reviewer note)

- All 43 current comparisons are equalities on type-level/project-property/grid-span claims; the
  best mutation targets are therefore the printed values behind those equalities (levels, concrete
  cover, marked-element extents, grid spans, schedule values) and chain members. Include these
  classes in the feasibility sample (<= 40 spans per family still applies).
- The detectable-in-principle population is small (a few identities per class). Feasibility is
  about the edit tool, not about statistics: do not widen the sample to compensate.
- Privacy reminder from EV-0B: do not print identifier text or prefixes, not even from throwaway
  probes. Probes must emit counts/booleans only.
