# Upgrade proof for 0.10.0 on a copy of the live data (2026-11-15)

Scope: the 0.10.0 source (frozen commit `af9bf6e`, documentation-only commits after it) opened against a **copy** of the live
0.9.7 data root (`%LOCALAPPDATA%\Teikningayfirferd`: 16 projects, 18 databases, 2,856 files, 700,372,978 bytes). Measurement
done by the reviewer, not by the DeepSeek coder (the live data contains owner project material and is not coder data). Evidence
scripts and JSON are under `%TEMP%\kilo\upgrade010\` (not in the repository).

## Method
* The live root was fingerprinted by reading bytes only (SHA-256 of every file, size, mtime); no SQLite connection was ever opened
  on the live root. The copy excludes the `credentials` folder (it was empty) and was verified byte-identical to the live root.
* The source app was launched natively (Tauri/WebView2) with `BIM_APP_ROOT` = the copy, `BIM_ENGINE_DATA_ROOT` = the copy's
  `engine`, an isolated WebView2 profile, `DEEPSEEK_API_KEY` removed from the process environment (a real key exists in the
  user's environment on this machine; Settings showed "Enginn lykill" / "no key"), no V2/OCR/consent flags, no network access
  needed. Isolation was proven from the app's own Settings screen (data folder under `upgrade010`).
* Logical digests (row count and SHA-256 over every row of every table, `ORDER BY rowid`) and `PRAGMA integrity_check` were
  computed on scratch duplicates so the measurement never opened the copy.
* Driver: the EV-15A-N CDP driver attached to the single `http://127.0.0.1:1420/` target. For each of the 16 projects it selected
  the project, opened the project page, Results and Drawing Review. It clicked nothing that writes (no start, resume, recover,
  pause, stop, delete, save, export).

## Results
| Check | Result |
|---|---|
| Copy equals live root before the walk (2,856 files, all hashes) | PASS |
| Settings load (0.9.7 `settings.json`, `locale: "is"`, schema 1) | PASS (Icelandic UI, no key) |
| 16 projects opened, Results and Drawing Review loaded for each, no toast, no failed request | PASS (only the dev server's favicon 404) |
| Copy after the walk: files added/removed/content-changed | 0 / 0 / 0 |
| Copy after the walk: logical digest of every table of all 18 databases | identical |
| Copy after the walk: `PRAGMA integrity_check` | ok on all 18 |
| Only difference: `-shm` modification times of the 16 databases that were opened | expected (WAL open); content identical |
| Live root after the proof: size, mtime, SHA-256, file set | identical (strict) |
| Fresh analysis on a copied real project | NOT RUN: the one project chosen (smallest with a decision) had its start button disabled and I did not establish why; my path-existence check for the registered source folders was unreliable (several registered folders, e.g. the SLN21 folders, are shown in the installed app and may be reachable), so no claim is made about reachability. Re-queue and decision carry-over were proven on synthetic projects (EV-15A-N) and on a preserved 49-page root (EV-9F) |
| 0.9.7 engine reads a database touched by 0.10.0 | NOT RUN (schema v18 is unchanged; no migration exists in 0.10.0) |
| Resume notice on a resumable run, real data | NOT RUN: none of the 16 copied projects has a resumable (paused/running) run in the UI |

## Correction recorded honestly
The first walk used the copy's registry unchanged. `projects.json` stores **absolute** paths to each project's database folder, so
that walk opened the LIVE databases (not the copy). Result: the live databases' content, sizes and hashes were identical before
and after (2,856 files); only the modification time of the sixteen `-shm` files changed (the normal effect of opening a WAL
database, identical to what 0.9.7 does on every project open). No project, run, finding or decision changed. The copy's registry
was then repointed (the live root prefix replaced in the COPY's `projects.json` only: 16 of 16 paths) and the walk repeated;
that second walk is the proof in the table above, with the live root strictly unchanged (mtime included).

## Consequences for the release
* Opening any project or Results after the upgrade does not rewrite project data; the first analysis is what re-queues the index.
* The registry stores absolute database and source paths; a different install location or relink changes them (not part of 0.10.0).
* The first analysis time on real data was not measured here; EV-15A-N's synthetic 270-sheet run completed within minutes.
