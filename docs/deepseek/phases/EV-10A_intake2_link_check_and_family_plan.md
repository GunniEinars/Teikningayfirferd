# EV-10A — Second intake, stage 1: link-check and one-project-per-family plan (NO DOWNLOADS)

**Why.** Intake 1 spent its 12-family authorisation on text documents and unrelated projects mixed into one
family, so electrical, ventilation, building plumbing, scans and foreign MEP are still unmeasured, and the
sealed families (9 pages) cannot validate fixes. A second intake is needed to PROMOTE the title-block reader
(EV-9C) and the R-E1/R-H1 scoping fix (EV-9E). This stage only checks that the sources exist and are drawings,
and plans the families. Downloading happens in EV-10B only after the reviewer approves the exact list.

**Depends on:** EV-8A accepted. **No file is downloaded in this entry.** Allowed network use: HTTP `HEAD`
requests (and, only if a server rejects HEAD, a `GET` with `Range: bytes=0-0`) to the exact URLs in
`docs/deepseek/corpus/INTAKE2_SOURCES.md`, at most one request per second per host, honouring robots.txt, a
generic user agent with no personal details. No login, registration, CAPTCHA, crawling or link-following.
Hosts allowed: reykjavik.is (incl. fundur., korpuskoli.), gardabaer.is, ust.is, vegagerdin.is, oa.mo.gov,
portlavaca.org. Do NOT contact skjalasafn.reykjavik.is, borgarvefsja, TendSign, Doffin, Mercell or TED. Held-out
family and sealed families untouched. No production change.

**Allowed new files only:** `snapshots/ev10/tools/ev10a_link_check.py`, one unit test file,
`snapshots/ev10/results_10a.json` (counts, host classes, status classes only),
`docs/deepseek/reports/EV-10A.md`, and an appended status section in
`docs/deepseek/corpus/INTAKE2_SOURCES.md` (per candidate: reachable / 404 / gated / wrong type / over 150 MB /
unknown size, with the content length in bytes; URLs already in that file may stay). Private working files under
`%TEMP%\kilo\ev10a\`.

## Steps

1. **Link-check** every candidate URL in INTAKE2_SOURCES.md sections A–E (HEAD only): status, content type,
   `Content-Length`, redirect target host (must stay on the allowed host list; a redirect to another host is
   reported as `offsite_redirect` and not followed). Classify: `ok_pdf`, `not_pdf`, `404`, `gated_or_login`,
   `too_large` (over 150 MB), `size_unknown`, `unreachable`.
2. **Directory pages are not crawled.** Where the list says "look for sibling files" or "other sets under",
   do NOT enumerate; report those rows as `needs_reviewer_url` and list nothing.
3. **Plan the families** from the `ok_pdf` set only: one family per project. A file belongs to a family by
   its source folder and a project marker from the URL path/file name (never from reading the PDF). List
   per planned family: code `i2-fNN` (sorted by URL hash, not by quality), host class, number of files, total
   bytes, expected discipline hint from the file name (unverified), and whether it looks like drawings
   (`teikningasett/uppdrættir/E-,M-,P-,S-` marker) or text (`útboðsbók/verklýsing/specs`).
4. **Check the quotas** of section I of INTAKE2_SOURCES.md against the plan and report which quota rows are
   NOT satisfiable from verified URLs (these are the rows for which the reviewer must find new sources).
5. **Budget statement:** total bytes and file count of the plan versus the proposed limits (15 families,
   100 files, 2.5 GB, 150 MB per file).
6. **Tests** on a local HTTP server in `tmp_path` (loopback only): HEAD classification for pdf/not-pdf/404/
   redirect-offsite/over-size; no request to a host outside the allowed list is ever made; no body is
   downloaded; privacy scan of `results_10a.json` (counts and classes only).
7. **Report** in the 10 headings; heading 3 carries the per-candidate class table (counts), the planned
   families table and the unsatisfied quota rows. Do not download anything and do not read any PDF.

## Done when

`results_10a.json`, the report and the status section in INTAKE2_SOURCES.md exist. No commit/push/tag. Do not
start any other entry. The reviewer then approves the list, draws the seal for the new families
deterministically BEFORE any run, and releases EV-10B (download + blind run, counts only, sealed families
never opened).
