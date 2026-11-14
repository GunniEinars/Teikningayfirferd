# EV-10A â€” Second intake, stage 1: link check and one-project-per-family plan

## 1. Phase and goal

Check, with `HEAD` only, that the candidate sources in `INTAKE2_SOURCES.md` sections Aâ€“E exist and
serve documents, then plan one family per project from the verified set and report the quota gaps â€”
without downloading or opening anything.

## 2. Files changed and files deliberately left untouched

New:

| Path | Reason |
|---|---|
| `snapshots/ev10/tools/ev10a_link_check.py` | HEAD link check, redirect/robots/throttle gates, family plan, quota and budget statements, public/private split. |
| `snapshots/ev10/tools/test_ev10a_link_check.py` | 23 synthetic tests on a loopback server: classes, redirects, robots, no-body, limits, plan, quotas, privacy, candidate-table guards. |
| `snapshots/ev10/results_10a.json` | Public counts, host classes and status classes only; privacy scan empty. |
| `docs/deepseek/reports/EV-10A.md` | This report. |

Edited:

| Path | Reason |
|---|---|
| `docs/deepseek/corpus/INTAKE2_SOURCES.md` | Appended status section per candidate (ids, classes, content lengths); existing candidate lines unchanged. |
| `docs/deepseek/QUEUE.md` | Status cell only. |

Private, outside the repository and never opened in the session: the per-URL working file under
`%TEMP%\kilo\ev10a\`.

Deliberately untouched: every production file (`bim_engine/**`, bridge, desktop UI, Rust), the
schema, rules, thresholds, versions and all existing tests; `dist/`, existing `snapshots/` evidence,
the installed application and its data root; the held-out family; sections F (manual scanned
archive), G (owner folders) and H (registration/tender systems).

## 3. Behaviour

None: measurement only. Nothing in the application was changed, tuned or rebuilt. No document was
downloaded or opened.

### Per-candidate classes (18 rows, HEAD only)

| id | section | host class | status class | content length (bytes) |
|---|---|---|---|---|
| A1 | A | reykjavik.is | ok_pdf | 21,345,162 |
| A2 | A | reykjavik.is | ok_pdf | 4,628,019 |
| A3 | A | korpuskoli.reykjavik.is | ok_pdf | 30,924,928 |
| A4 | A | korpuskoli.reykjavik.is | ok_pdf | 17,626,363 |
| A5 | A | reykjavik.is | ok_pdf | 6,313,299 |
| A6 | A | reykjavik.is | ok_pdf | 9,490,972 |
| A7 | A | reykjavik.is | ok_pdf | 1,565,155 |
| A8 | A | reykjavik.is | ok_pdf | 3,511,227 |
| A9 | A | reykjavik.is | ok_pdf | 14,373,189 |
| B1 | B | gardabaer.is | size_unknown | â€” |
| B2 | B | gardabaer.is | needs_reviewer_url | â€” |
| B3 | B | gardabaer.is | needs_reviewer_url | â€” |
| C1 | C | ust.is | ok_pdf | 631,635 |
| C2 | C | ust.is | needs_reviewer_url | â€” |
| D1 | D | vegagerdin.is | size_unknown | â€” |
| D2 | D | vegagerdin.is | needs_reviewer_url | â€” |
| E1 | E | oa.mo.gov | needs_reviewer_url | â€” |
| E2 | E | portlavaca.org | offsite_redirect (to portlavaca.gov) | â€” |

Counts: `ok_pdf` 10, `size_unknown` 2, `offsite_redirect` 1, `needs_reviewer_url` 5; no `404`,
`not_pdf`, `too_large`, `gated_or_login` or `unreachable` in the final run.

`ok_pdf` means the server declared a portable-document content type and a content length at or
below 150 MB. It does not mean the file is a drawing set; no document was opened.

### Planned families (one per project marker, sorted by URL hash)

| code | host class | files | bytes | discipline hint (filename-only, unverified) | kind hint |
|---|---|---|---|---|---|
| i2-f01 | reykjavik.is | 1 | 21,345,162 | unknown | drawings |
| i2-f02 | reykjavik.is | 1 | 4,628,019 | unknown | drawings |
| i2-f03 | korpuskoli.reykjavik.is | 1 | 17,626,363 | unknown | drawings |
| i2-f04 | reykjavik.is | 1 | 3,511,227 | landscape | drawings |
| i2-f05 | korpuskoli.reykjavik.is | 1 | 30,924,928 | unknown | drawings |
| i2-f06 | reykjavik.is | 1 | 14,373,189 | unknown | drawings |
| i2-f07 | reykjavik.is | 1 | 1,565,155 | landscape | drawings |
| i2-f08 | reykjavik.is | 1 | 9,490,972 | unknown | drawings |
| i2-f09 | reykjavik.is | 1 | 6,313,299 | unknown | drawings |
| i2-f10 | ust.is | 1 | 631,635 | lagnir | drawings |

Grouping uses the source folder and a four-to-six digit project token in the name (a bare calendar
year is ignored), never the document contents. The nine A rows became nine families because their
names carry different project numbers or different folders. All hints are filename-derived and
unverified; "drawings" only means the name contains a drawing word.

### Quotas (section I) against verified URLs

| quota row | required | planned from verified URLs | satisfiable now |
|---|---|---|---|
| rafmagn | 3 | 0 | no |
| lagnir / loftrÃ¦sting | 3 | 1 | no |
| burÃ°arÃ¾ol | 2 | 0 | no |
| civil / landscape | 2 | 2 | yes, but from filename hints only |
| foreign imperial MEP | 2 | 0 | no |
| scanned / OCR lane | owner-provided (no minimum) | 0 | not URL-verifiable (manual archive) |
| non-drawing negatives | 2 | 0 | not from these URLs; two text documents already exist in the intake-1 corpus |

Rows the reviewer must supply new exact addresses for: rafmagn (3), lagnir/loftrÃ¦sting (2 more),
burÃ°arÃ¾ol (2) and foreign imperial MEP (2). Scanned material remains owner-provided only. The two
non-drawing negatives can be taken from files already downloaded in intake 1, not from this list.

### Budget

10 families, 10 files, 110,409,949 bytes against limits of 15 families, 100 files, 2.5 GB total and
150 MB per file: satisfied. This excludes B1 and D1 (size not declared), any sibling files behind
the five directory rows, and all owner-provided material.

## 4. Verified

| Command | Result |
|---|---|
| `python -m pytest "snapshots\ev10\tools\test_ev10a_link_check.py" -q` | 23 passed. |
| `python "snapshots\ev10\tools\ev10a_link_check.py"` (final run, 2026-11-13T23:55:52Z) | 18 candidates classified; `ok_pdf` 10, `size_unknown` 2, `offsite_redirect` 1, `needs_reviewer_url` 5; planned families 10; privacy scan `{}`. |
| `git status --short` | Only `docs/deepseek/QUEUE.md` modified and `snapshots/ev10/` untracked; no production file changed. |

The tests prove: HEAD classification for document/other type/404/oversize, same-host redirects are
followed, an off-site redirect is reported and never followed, a rejected HEAD falls back to a
one-byte range GET, no body is read on HEAD, a literal space in a documented address is
percent-encoded, a disallowed host is refused before any connection, robots disallow prevents the
file request, directory rows make no request, the plan is one-per-project and URL-free, quotas and
budget are computed, and the public payload passes the privacy scan.

Run history, stated for honesty: the first live run classified C1 `unreachable` because the tool
sent a literal space in the request path and `http.client` rejected it, and it mis-labelled two
service-station names as structural from a short token. Both were tool defects, fixed and covered
by tests before the final run; the final figures above are from the fixed tool. No other class
changed between runs.

## 5. Not verified / limitations / assumptions

* No document was downloaded or opened, so whether a file is a drawing set, and which discipline it
  actually contains, is not verified. The discipline and kind columns are filename hints only.
* `HEAD` metadata can differ from a later `GET`; the two `size_unknown` rows are exactly that case.
* The one-project-per-family plan is an assumption from URL folder and project-token markers, not
  confirmed contents. Section A is documented as one project per bullet, and the tokens separate the
  nine A files, but this is not proven until stage 2.
* The E2 target is a project-manual name and may be a text document even after a usable address is
  found.
* The link check is a point-in-time observation (2026-11-13); hosts, robots rules and files may
  change.
* robots.txt was fetched with a bounded `GET` (the phase requires honouring robots); no document
  body was fetched.
* Sections F and H were out of scope; the owner intake-2 folder did not exist at check time, so no
  owner or scanned family is in the plan.
* No statistical claim is made about source quality or about how much of the quota the plan fills;
  it is a count of verified addresses.

## 6. Engineering-claim audit

| Statement | Evidence it rests on |
|---|---|
| Each status class | The HTTP status, declared content type and declared size of one HEAD response (or one one-byte range GET after a rejected HEAD). |
| Content lengths | The server's `Content-Length` (or the total in `Content-Range`); `size_unknown` where no length was declared. |
| Off-site redirect | The `Location` host class resolved from the response; the target was not requested. |
| One family per project | The source folder plus a project-number token in the URL name; no document content. |
| Discipline / kind hints | Fixed filename keyword classes, explicitly labelled unverified. |
| Quota gaps and budget | Arithmetic over the verified `ok_pdf` set only. |

No user-visible claim about any drawing, dimension, rule or finding is made; this slice only
inspects addresses and headers.

## 7. Documentation updated

* `docs/deepseek/corpus/INTAKE2_SOURCES.md` â€” appended section anchored at "Status after EV-10A link
  check (HEAD only, 2026-11-13)"; the candidate lines above it were not edited.
* `docs/deepseek/reports/EV-10A.md` â€” this report.
* `docs/deepseek/QUEUE.md` â€” EV-10A status cell only.

No `CHANGELOG.md`/`TESTING.md`/`AGENTS.md` line was added: there is no behaviour, rule, version or
application change to document, and the phase limits the allowed files.

## 8. Version/schema changes and pinned tests updated

None. No production code, schema, rule, threshold, contract, report or assistant version changed;
no pinned test string was touched.

## 9. Observations and risks

* The second intake as currently listed cannot meet its own discipline quotas: no verified rafmagn,
  no verified loftrÃ¦sting, no verified building burÃ°arÃ¾ol and no foreign imperial MEP family. Only
  one plumbing family and two possible civil/landscape families are verified, and the latter rest on
  filename hints.
* Five of eighteen rows are directory or sibling rows. They cannot be link-checked without
  enumeration, which the phase forbids; exact addresses are required from the reviewer.
* E2 redirects from the authorised `portlavaca.org` host to `portlavaca.gov`, which is not on the
  owner-authorised list. A direct address or an owner decision is required; the redirect was not
  followed.
* B1 and D1 return the right document type but no length, so the 150 MB limit cannot be verified by
  HEAD. Stage 2 should either accept a bounded first-byte request with reviewer approval or replace
  them.
* Nine of the ten planned files come from one municipality's tender pages. That improves civil and
  landscape coverage but does not fix the electrical, ventilation, structural-building, scanned and
  foreign-MEP gaps.
* The tool defect found on the first run (literal space rejected before the request left the
  machine) shows that a raw `unreachable` can be the tool's own error; the final run keeps the
  error-class distinction, and the test now covers the case.
* No candidate was 404 in this run, unlike five of twenty-six in intake 1; the reviewer research for
  this list is materially better linked.

## 10. Confirmation

No production data, no installed project, no held-out family, no owner corpus folder, no network
outside the allowed hosts and the required robots fetch, no document download, no installer, no
build, nothing committed, staged or pushed, and no other queue entry started. The report is
self-acceptance only, not independent review.

VERDICT: PASS
self-acceptance only, not independent review
