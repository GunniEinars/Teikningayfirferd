# EV-15B-8B — Coverage limitation sentences still written in English literals: catalogue messages in Icelandic and English (engine Python only)

**Why (reviewer + advisor, 2026-11-17).** EV-15B-2 moved the Icelandic coverage limitation sentences of `analysis_coverage.build_coverage_summary` into
the message catalogue (`messages/cat_coverage.py`, `locale=`). About 35 other limitation sentences in the same function were already produced in English
and were deliberately left byte-identical ("limitations that were already produced in English keep their exact bytes"). The result for an Icelandic user:
the Results coverage panel, both PDFs and the assistant show English sentences inside an Icelandic interface. This phase finishes the conversion.
**The Icelandic output changes by design** (an English sentence becomes an Icelandic one); the English output must stay byte-identical to today.

Read first: `bim_engine/messages/cat_coverage.py` and `messages/core.py` (the pattern: a message tree with `locale_pair`/glossary terms, catalogue snapshot),
`docs/deepseek/reports/EV-15B-2.md` (how the first 20 keys were done and tested), and `analysis_coverage.py` (every `limitations.append(...)` and `limitation = ...`
whose text is an English literal; list them all in the report with line numbers before and after).

## Rules

1. **English bytes unchanged.** Before editing, capture the current English text of every such sentence for a wide set of synthetic inputs (every branch;
   zero, one and many counts; use the existing coverage test fixtures) into a golden file under `tests/golden/`, using the capture tool pattern of EV-15B-2.
   After conversion, `locale="en"` must equal the golden byte for byte. Plural/singular: keep the existing English forms exactly ("page(s)").
2. **Icelandic is new text, written carefully.** Natural, professional Icelandic for a technical drafter (tækniteiknari); use the existing glossary terms for
   drawing, sheet number, title block, revision, reference, grid, OCR etc. (look at `messages/glossary.py` and the Icelandic sentences already in `cat_coverage.py` for tone).
   Counts keep digits. Where a sentence says "page(s)", use a correct Icelandic form that works for any count (for example "síður: 3" style or "3 síða/síður" is NOT acceptable; use
   a neutral construction such as "Fjöldi síðna: 3" or the singular/plural pair the catalogue already supports). The reviewer reads every Icelandic sentence.
3. **Never touch stored text.** `reasons_json` and other persisted strings are matched by English prefix in code; do not change them. Only the computed-on-read sentences.
   Before converting a sentence, grep the repo (`bim_engine`, `desktop/src`, `desktop/bridge`, `desktop/src-tauri/src`, `tests`) for that sentence or a prefix of it used as a key,
   filter or assertion; list each hit and how you handled it. Do not convert a sentence that code keys on; report it instead.
4. **No claim changes.** Each sentence keeps its meaning and its strength ("advisory", "not a clean result", "coverage is partial"). No new limitation, no removed limitation.
5. **Consumers.** The PDFs, the assistant (`_coverage_answer`, `_coverage_facts`), the contract `english_text` counts and `desktop/src` read these sentences. Run the catalogue integrity,
   the four assistant goldens, the report goldens and the i18n parity tests; update only the tests that assert the former English-in-Icelandic text, each with a one-line reason in the report.
6. **Versions.** Bump `COVERAGE_VERSION` one minor, `CONTRACT_VERSION` one patch, `REPORT_VERSION` one patch (Icelandic PDF text changes), `ASSISTANT_VERSION` one patch only if an assistant answer's text changes.
   Add the new keys to the catalogue snapshot; no schema or `INDEX_RULE_VERSION` change.

## Not allowed

No rule, finding, count or logic change; no desktop, Rust, schema or stored-data change; no sealed or held-out family, no `%LOCALAPPDATA%\Teikningayfirferd`,
no network. Root discovery for any census: first filter by the private family map (`docs/deepseek/WORKFLOW.md` rule 3); never open an unidentified database copy.
Do not stage `bim_engine/constants.py` except for the version update, and update the phase-5H/5I pinned hashes the same way EV-15B-8J did, saying so.

## Report

`docs/deepseek/reports/EV-15B-8B.md`: table of converted sentences (key, English, Icelandic), the unconverted ones with reasons, the prefix-key audit, tests and goldens, versions,
documentation updated (CHANGELOG, TESTING, ARCHITECTURE, AGENTS), declared gaps. Stop after the report.
