# EV-15B — Bilingual engine text: design, decisions and slice plan

Status: PLAN (reviewer + advisor, 2026-11-15). Release 0.10.0 is installed and immutable; this work ships as 0.10.1.
Owner request: the Icelandic/English toggle must be finished end to end (findings, coverage sentences, assistant answers,
both PDF reports), not interface-only. Icelandic stays the default and the authority.

## 1. Inventory by surface (what is stored, what is built on demand)

| Surface | Where text is made | Stored? | Needs |
|---|---|---|---|
| Finding title/summary/detail/reviewer action/uncertainty | rule modules (`rules.py`, `native_dimension_comparison.py`, `drawing_set_review.py`, `adaptive_analysis.py`, ...) via `FindingCandidate.*_is` | YES: `findings` columns `title_is`, `summary_is`, `detail_is`, `reviewer_action_is`, `uncertainty_is` | message key + params persisted next to the Icelandic text |
| Rule titles/descriptions | `rule_definitions.title_is/description_is` | yes | rendered from the catalogue by rule id (no persistence needed) |
| Visual findings | `visual_findings.title_is/...` | yes | same mechanism if reachable from the UI; otherwise documented limit |
| Coverage sentences, limitations | `analysis_coverage.py` | no (derived on read) | `locale` parameter |
| Review contract labels and projections | `review_contract.py` | no | `locale` parameter / additive `*_en` siblings |
| Assistant answers and suggested questions | `review_assistant.py` | no | `locale` parameter, English intent keywords |
| Both PDF reports | `report_pdf.py`, `visual_reporting.py`, `findings_report.py`, `reporting.py` | no | `locale` parameter |
| Bridge/user-facing errors | bridge + Rust | no | catalogue keys |

Only the first row (and the two tables carrying `title_is`) needs a persistence home. Everything else is a locale
parameter defaulting to `is`.

## 2. Core design: language-independent messages, rendered at read time

A message is `Msg(key, params)` where `params` are JSON scalars, lists, or nested `Msg`. The catalogue
(`bim_engine/messages/catalogue_is.py`, `catalogue_en.py`, one dict each) maps `key -> template`. `render(msg, locale)` is
pure and deterministic; a missing English template falls back to Icelandic and records the fallback (never silent).

Why store key + params and not the English string:
- English wording can be corrected in a later release without re-analysing any project;
- a future third language costs a catalogue, not a re-detection;
- the Icelandic text column stays exactly what it was, so fingerprints, review carry and every consumer of `*_is` are
  unaffected.

Persistence (owner approved 2026-11-15; AS BUILT in EV-15B-0): additive schema v19 table
`message_index(text_sha256 PRIMARY KEY, msg_json, catalog_version, created_at)`. The key is the SHA-256 of the exact
Icelandic text stored in a `*_is` column; the value is the message document (`{"k": key, "p": params}`) that rendered
it. This replaced the first idea (a per-finding side table) because it cannot attach English to different Icelandic
text whatever merged, replaced or re-produced the stored finding (the visual-finding store merges several producers and
picks a canonical text by evidence quality). `Msg.icelandic()` records text -> message in a process buffer; the buffer
is written, append-only, inside the transaction of every finding upsert (`FindingsStore.upsert_finding`,
`VisualStore` upsert). Created with `CREATE TABLE IF NOT EXISTS`; no existing row is touched; v18 databases upgrade
(with the existing verified pre-migration backup) by adding the empty table. Rejected alternative: a reserved key inside
`comparison_json` (consumed by `review_carry` and about 15 modules). Findings written before 0.10.1 have no row and
render Icelandic in English mode; the contract says so (`english_text.icelandic_only`).

Consequences to remember: 0.10.0 cannot open a v19 database ("newer than this engine supports"), so the data of a
project opened by 0.10.1 is not readable by 0.10.0 (the pre-migration backup is the way back). Text that reaches a
producer as a plain Icelandic string from an unconverted module is embedded as a flagged `untranslated` literal
(`known()`), so English output may contain Icelandic fragments until that module is converted; the census reports the count.

Review carry stays intact: no `RULE_SET_VERSION` bump merely because messages were added. EV-15B-0 must prove with a test
that a decision recorded on a 0.10.0-style finding still produces a `candidate` after re-analysis (carry requires equal
rule/rule-set/index/engine versions). A rule whose wording or semantics genuinely changes still bumps its own version.

Icelandic invariance is the gate for every slice: rendering any message in `is` must equal the string the old f-string
produced, byte for byte, across fixtures AND the disposable-copy census (digests of all Icelandic text fields and
fingerprints before == after; extracted text of the Icelandic PDFs identical). A static test checks every key has both
templates with equal placeholder sets and that no English template is empty.

## 3. English wording policy (reviewer owns it)

- Glossary: reuse `desktop/src/presentation_en.json`; any new term is added there first. Examples of fixed terms: "possible
  inconsistency" (not "error"), "requires review", "evidence insufficient", "not comparable".
- Claim-bearing sentences (uncertainty, reviewer action, advisory/inquiry wording, coverage limitations, "does not confirm the
  design is correct") are written or approved by the reviewer. DeepSeek converts mechanically and may propose English for the
  rest; the reviewer samples every rule family.
- An English sentence must never be stronger, weaker or more certain than its Icelandic source. No new engineering claim.
- Plurals/lists/numbers: the template system supports `{n}` pluralisation by explicit forms (`one`/`other` in English; Icelandic
  keeps its own rule) and locale decimal formatting (Icelandic comma, English point) in one place.

## 4. Slice plan

| ID | Owner | Content | Notes |
|---|---|---|---|
| EV-15B-0 | reviewer (me) | `messages` package (Msg, render, fallback, glossary hooks), schema v19 side table + store plumbing, contract `*_en` siblings, parity harness and census tool, pattern on the hardest producer (`native_dimension_comparison`: composed fragments, joined lists, decimals) | gate for everything else |
| EV-15B-1a | DeepSeek | persisted-finding producers batch A (`rules.py`, `drawing_set_review.py`, property-consistency modules, opening/foundation modules) | mechanical, parity gated |
| EV-15B-1b | DeepSeek | batch B (`dimension_chain*`, `skill_dimension`, `duplicate_dimension`, `adaptive_analysis`, `drafter_pilot`, remaining `title_is` producers) | |
| EV-15B-2 | DeepSeek | `analysis_coverage.py` + `review_contract.py` labels with `locale` | claim sentences by reviewer |
| EV-15B-3a..d | DeepSeek | `report_pdf.py` by section (268 KB; 200-line reads), `findings_report.py`, `reporting.py`, `visual_reporting.py`; bridge passes locale | split table written after 3a inventories sections |
| EV-15B-4 | DeepSeek | assistant: English intent keywords, suggested questions, answers, `locale` | intents currently match Icelandic wording |
| EV-15B-5 | DeepSeek | desktop: use `*_en` when locale is `en`, replace the "stays Icelandic" notices, settings text | |
| EV-15B-6 | reviewer | native acceptance (both PDFs, assistant in English, language switch during a running job), full gates, upgrade proof for schema v19 on a copy, build 0.10.1, install, backup, USB | no cosmetic-only rebuilds |

Parallel track (no dependency on the mechanism):
- EV-16A (DeepSeek, READY): capture every page in both languages at two window sizes, root-cause the 3 known
  project-page layout failures and the clipped Icelandic pane titles, list UI defects. Capture and diagnosis only.
- EV-16B (reviewer writes after EV-16A): UI fixes (pane titles, layout failures, case 14 reload).
- Reviewer, early: end-to-end run of the installed 0.10.0 on an isolated data root (new project, full analysis, review,
  both PDFs, resume notice, language switch during a running job). Its findings define what else goes into 0.10.1.

## 5. Not part of this plan (honest scope)

- No new detection capability. The measured blind spots (planted C2 5/12, C7 0/6, scanned sheets without a number) are a
  separate value track (EV-13C and later); only the owner's pilot feedback justifies prioritising them.
- Signing remains an owner/vendor decision; Windows will warn on the unsigned installer.
- Historical findings are not rewritten. English appears for them only after a fresh review.
