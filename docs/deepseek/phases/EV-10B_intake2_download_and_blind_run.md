# EV-10B — Second intake, stage 2: download the approved list and run the unchanged app blind

**Why.** Intake 1 could not validate fixes: its sealed families hold 9 pages and its open families were mostly
text or mixed projects. This intake is one project per family and fills the gaps (rafmagn, lagnir/loftræsing,
structural, US imperial MEP). EV-9C (title-block reader) and EV-9E (project scoping) can only be promoted if a
frozen reader is run on families that nobody tuned on. This stage only acquires and measures. It changes no
rule, threshold, schema or version.

**Authorisation (owner, chat, 2026-11-13 for the limits and hosts; 2026-11-14 for the reviewer-added URLs, the
answer is recorded in INTAKE2_SOURCES.md):** up to 15 families (one project each), 100 PDFs, 2.5 GB in total,
150 MB per file; only the URLs in the section "Reviewer decision after EV-10A" of
`docs/deepseek/corpus/INTAKE2_SOURCES.md` plus rows A1, A3, A4, A5, A6, A8 and C1 of that file (family `i2-f10`
has two files of one project);
only hosts reykjavik.is (incl. korpuskoli.), gardabaer.is, ust.is, vegagerdin.is, oa.mo.gov. No login,
registration, CAPTCHA, crawling, directory enumeration or scanned archive; 1 request per second per host,
robots.txt honoured, generic user agent with no personal details; a redirect to another host is not followed.
Never contact skjalasafn.reykjavik.is, borgarvefsja, TendSign, Doffin, Mercell, TED or portlavaca.*.

**Depends on:** EV-10A accepted, EV-9A-F code in the tree, seal committed. Held-out family `case-USK23080234`
untouched. No provider, cloud or OCR inference. No change to any production file.

**SEALED families (counts only, hard rule):** `i2-f02`, `i2-f03`, `i2-f08`, `i2-f09`, `i2-f11`. For these
five you may run the pipeline and record family-level counts, but you must NOT render, crop, print, list,
sample or describe any page, title, text, identifier, file name or finding of them, build no overlay and no
per-page output, and must not use their numbers to change anything. Their private data roots exist only so
the reviewer can run a frozen reader later. OPEN families: `i2-f01`, `i2-f04`, `i2-f05`, `i2-f06`, `i2-f07`,
`i2-f10`, `i2-f12`, `i2-f13`, `i2-f14`, `i2-f15`.

**Allowed new files only:** `snapshots/ev10/tools/ev10b_intake2.py` (may import from
`snapshots/ev8/tools/ev8a_intake.py`; do not edit that file), one unit test file,
`snapshots/ev10/results_10b.json` (counts, family codes, rule ids, class names only),
`docs/deepseek/reports/EV-10B.md`, `docs/deepseek/corpus/INTAKE2_MANIFEST.md` (counts only per family: code,
sealed/open, discipline hint, source host class, pages, files, bytes; no file names or URLs), status notes
appended to `INTAKE2_SOURCES.md`, and one QUEUE.md status cell. Raw PDFs ONLY under
`C:\Users\goe\Build\drawing-corpus\intake-2\<code>\` (outside the repo, never committed). Private data roots
and images under `%TEMP%\kilo\ev10b\`. Public output: counts and class names only.

## Steps

1. **Acquire.** For each of the 15 rows: HEAD, then a streamed GET that aborts at 150 MB. Accept only a PDF
   (content type or `%PDF` signature) on an allowed host. Record in a PRIVATE manifest: URL, final URL, bytes,
   SHA-256, time. A failed row (unreachable, not PDF, over 150 MB, gated, wrong host, or "wrong content" defined only by counts:
fewer than 50 % of its pages larger than A4 and fewer than 3 pages in total; nobody opens a sealed family to
judge it) is replaced by the next
   replacement in order (A2, A9, A7) and takes the failed family's code; say which in the report. Do not widen
   the list. Check the 100-file / 2.5 GB totals; stop if reached.
2. **Characterise (counts).** Reuse `ev8a_intake.characterise_pdf` and the EV-8A classes: pages, text vs raster
   pages, size classes, rotation, language and units hints, producer class, sheet-title discipline label
   (unverified). Report pooled per discipline hint and per family for OPEN families. For SEALED families the
   public result may carry, per family: pages, files, bytes, text/raster page counts, page-size class counts and
   pipeline outcome; everything else about them is pooled over the five. The sealed floor rule needs these.
3. **Blind run.** For every family create a disposable root under `%TEMP%\kilo\ev10b\roots\<code>\data` and run
   the ordinary production pipeline exactly as for EV-8A (scan, extract, index, detect, normal full review;
   no OCR inference). Change nothing. Record per family: outcome (completed / completed with errors / failed),
   seconds, peak working set, failure class and stage if any.
4. **Measure (counts only), per family for OPEN, pooled for SEALED:**
   a. identity extraction rates (drawing number, title, revision, project number) over pages that EV-8A's
      page classes call drawing pages;
   b. findings census per rule id and severity (all `unreviewed`);
   c. coverage honesty: pairs with a clean result while examined = 0, and pairs saying "could not check";
   d. drawing-rule findings on text-only pages (expected 0; list rule ids if any);
   e. the EV-6A dimension funnel counts per family.
   For the SEALED group report only pooled totals of (a)-(e) over the five families, never per family
   (the per-family exceptions are exactly those listed in step 2).
   f. *Overlap check (counts only, all 15 families):* for every pair of families the number of extracted sheet
      numbers and of project numbers they share (a pair sharing any is a probable same-project pair). Report the
      pair counts as numbers; never print the shared values. Also report whether the sealed set meets the floor
      rule in INTAKE2_SOURCES.md (drawing-format pages, distinct projects) and, if not, which codes the rule seals
      next.
5. **Baseline beside it:** the same pooled metrics for the 10 known families and the 8 open intake-1 families
   from existing result files.
6. **Reviewer overlays (private):** only for OPEN families, same renderer and frame guard as EV-8A step 6, at
   most 8 findings per family (all of any rule with 5 or fewer across the open families). Index under
   `%TEMP%\kilo\ev10b\index.json`. Do not describe images.
7. **Tests** on synthetic data and a loopback HTTP server only: host allow-list, streamed cap at the limit,
   redirect off-host refused, replacement order, SEALED output guard (a unit test that the public result and
   the manifest contain no per-family numbers for sealed codes beyond page/byte totals), privacy scan.
8. **Report** in the 10 headings. Heading 3: the per-family OPEN table, the pooled SEALED row, the quota
   outcome (how many rafmagn, lagnir/loftræsing, structural, US MEP families were actually obtained), the
   replacements used, and the largest defensible claim per discipline hint. Do not recommend building.

## Done when

`results_10b.json`, the manifest, the report and the status notes exist; raw PDFs are outside the repo; the
queue entry is AWAITING_REVIEW. No commit/push/tag. Do not start any other entry. The reviewer then writes
EV-9C (frozen reader, scored by the reviewer's scorer) and, after it, the blind promotion test on the sealed
families.
