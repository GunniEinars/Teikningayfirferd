# EV-8A — Blind intake: does the app work on drawings it has never seen, in every discipline?

**Why (owner, 2026-11-13).** The app must be a jack-of-all-trades analyser: bulk drawings from different
offices and disciplines (burðarþol, lagnir, loftræsting, rafmagn, arkitekt, brunahönnun, götur/veitur,
scans) must be analysed correctly, not just the 10 families we have studied. Everything measured so far
(EV-1..EV-7A) is on those known families. The reviewer's research (`docs/deepseek/corpus/INTAKE_SOURCES.md`)
found that the existing corpus has almost no rafmagn (one family), no loftræsting, no brunahönnun, no civil,
no landscape and no scanned séruppdrættir. This phase brings in new, real, public sets and measures, BLIND
and read-only, how the unchanged app behaves on them. It changes no rule, threshold, schema or version.

**Owner authorisation (recorded 2026-11-13, in chat):** DeepSeek may download a limited set of PUBLIC drawing
PDFs for private local testing, within these limits: at most 12 new families, 80 PDF files and 2 GB in total;
only from the domains named in INTAKE_SOURCES.md (reykjavik.is incl. fundur.reykjavik.is, gardabaer.is,
kopavogur.is, reykjanesbaer.is, vegagerdin.is, grundarfjordur.is, mos.is, verkis.is, ust.is,
landsvirkjun.com, herak.is, uppsveitir.midja.is, langanesbyggd.is, and the US `.edu` bid pages named there).
No login, no registration, no CAPTCHA, no TendSign or other gated portal, no scripted crawling beyond direct
file URLs and at most one link hop on a listed tender/agenda page of the same domain, 1 request per second,
honour robots.txt, send a generic user agent with no personal details. **The Reykjavík scanned-drawing archive
(`skjalasafn.reykjavik.is/fotoweb`, `borgarvefsja.reykjavik.is`) is NOT to be touched by DeepSeek**: the owner
selects at most 5 files per discipline there by hand and places them in the intake folder; if such files are
present, treat them as families like any other.

**Depends on:** EV-7A accepted (reuses its renderer/census). Held-out family excluded. No network use other
than the downloads above; no provider, no OCR inference, no cloud. No change to any production file.

**Allowed new files only:** `snapshots/ev8/tools/ev8a_intake.py`, one unit test file,
`snapshots/ev8/results_8a.json` (counts, family codes, rule ids, class names only),
`docs/deepseek/reports/EV-8A.md`, `docs/deepseek/corpus/INTAKE_MANIFEST.md` (counts only: family code,
discipline label, producer code, source domain, format class, pages, bytes; no file names, no URLs of
individual files, no drawing text), and status notes (verified / unreachable / gated / wrong content) appended
to `docs/deepseek/corpus/INTAKE_SOURCES.md`. Raw PDFs go ONLY under
`C:\Users\goe\Build\drawing-corpus\intake-1\<family-code>\` (outside the repo, never committed, never copied
into the repo or `%TEMP%` reports). Private index, data roots and images under `%TEMP%\kilo\ev8a\`.
Tool/report output: counts and class names only; never drawing text, titles, file names, identifiers,
printed values or coordinates.

## Steps

1. **Acquire.** Work through INTAKE_SOURCES.md rows A–D. For each candidate URL: HEAD/GET check (type, size,
   reachability), skip gated or non-PDF, skip files over 150 MB, stop at the limits above. Record per file in
   a PRIVATE manifest: URL, final URL, bytes, SHA-256, date. A candidate whose content is not what the list
   claims is kept only if it is a real drawing set of ANOTHER discipline (relabel it); a wrong-content file is
   discarded and noted. Aim for at least 12 families covering every row of section E; where a row cannot be
   satisfied from the listed sources, say so (do not widen the domain list; the reviewer decides).
2. **Characterise (public counts).** Per family and per file class: pages, text-vs-raster pages (native text
   characters per page below a stated threshold = raster), page-size classes (A4..A0+, portrait/landscape),
   rotation, number of sheets per file (single or multi-sheet PDF), language hint (Icelandic / English by
   stopword counts), units hint (mm / imperial), CAD-export vs native-BIM hint from the PDF producer string
   (counted by class only: e.g. "revit-like", "autocad-like", "other", "scanner"), and the discipline label
   assigned by a fixed keyword list on sheet titles (burðarþol, lagnir, loftræsting, raf, arkitekt, lóð,
   götur/veitur, other, not-a-drawing). Label assignment is unverified; say so.
3. **Blind run.** For every family create a disposable data root under `%TEMP%\kilo\ev8a\` and run the
   ordinary production pipeline exactly as for the known families (scan, extract, index, detect, normal full
   review profile; no OCR inference). **Do not change, patch or tune anything.** If a stage crashes, hangs
   (use the production per-file timeout) or produces nothing, record the failure class (exception class name
   only), the stage and the time. Report pipeline outcome per family: completed / completed with errors /
   failed, seconds, peak working set.
4. **Measure per family and per discipline (counts only).**
   a. *Identity extraction:* share of drawing pages with an extracted drawing number, title, revision and
      project number (title-block extraction rate). This is the key generalisation metric.
   b. *Dimension funnel:* the EV-6A stage counts (reuse its helpers) per family.
   c. *Findings census:* per rule id and severity, from the latest completed run (reuse EV-7A census);
      all findings `unreviewed`.
   d. *Coverage honesty:* for each family x rule, examined/applicable/skipped from the persisted coverage
      records; count the pairs that show a clean result while examined = 0 (these would mislead a user) and
      the pairs that say "could not check". Report both counts.
   e. *Non-drawing negatives:* the number of drawing-rule findings on each text document (specification
      book, bill of quantities, fire report). Expected 0; list the rule ids that fire, if any.
   f. *Role/classification:* distribution of persisted page roles / view classes per discipline.
5. **Baseline comparison.** Put the same metrics for the 10 known families beside the new ones (reuse
   `results_6a.json`, `results_7a.json` and the EV-0A databases read-only).
6. **Reviewer overlays (private, same renderer and frame guard as EV-7A):** for every family, up to 8 of its
   findings (all findings if fewer; all of any rule with 5 or fewer findings across the new families),
   plus up to 6 dimension readings per family that the funnel marks `corroborated` and 6 that it marks
   `not_a_linear_dimension`. Index under `%TEMP%\kilo\ev8a\index.json`. Do not describe the images.
7. **Separation paragraph** (heading 3): per discipline, the largest defensible claim (for example "on N
   blind rafmagn sheets from K producers, title-block fields were extracted on x %"), where the app
   failed or went silent, which rules produced findings on text documents, and what is not established
   (small and non-random sample of public sets; discipline labels unverified; findings not adjudicated).
   Do not recommend building.
8. **Report** in the 10 headings; heading 3 carries the intake table, the per-discipline table and the
   baseline comparison. **Tests** on synthetic PDFs in `tmp_path`: raster/text classification; keyword
   discipline labelling incl. not-a-drawing; the manifest never contains a URL path or a file name; limit
   enforcement (80 files / 2 GB / 150 MB); a gated URL is skipped; privacy scan of `results_8a.json`
   and `INTAKE_MANIFEST.md`.

## Done when

`results_8a.json`, the report, `INTAKE_MANIFEST.md`, the private manifest/index/overlays exist and the
families cover section E of INTAKE_SOURCES.md or the report names exactly which rows could not be filled
and why. No commit/push/tag. Do not start any other entry. **Planned successor (not part of this entry):**
EV-8B repeats the EV-5A planted-error matrix on the blind families (the real generalisation recall).
