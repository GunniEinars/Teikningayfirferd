# CONSTRUCTION REVIEW-17 — SCOPE AND BASELINE

Date: 2026-11-09
Status: implemented in source, **uncommitted, unreleased, not independently reviewed**

## Scope

CR17 asks one question: **can the engine determine what a printed measurement
refers to, independently of the numerical value it is asked to validate?**

CR16 proved that the quantity model recognises both metric and imperial printed
lengths. It did not prove that a supported dimension is attached to the right
drawing feature. CR17 audits that gap and implements one bounded, reusable
advance: a **value-independent native feature-span subject**.

The slice does not add a building-element classifier, a vision model, a provider,
a schema migration, a scheduler, a bridge command, an installer or an installed
data change.

## Canonical source state

| Item | Value |
|---|---|
| Canonical root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD (unchanged by CR17) | `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b` |
| Working tree | dirty: the accumulated AE-2A and CR1–CR16 source plus the CR17 changes |
| External recovery checkpoint | `C:\Users\goe\Build\_archive\teikningayfirferd\cr17-source-checkpoint-20261109T2005Z` |
| Checkpoint manifest | `_checkpoint-manifest.json` (SHA-256 per file; 5,074 files, 692.5 MB) |

No reset, stash, discard, stage, commit, push, tag, installer or release was
performed. MAIN, PILOT, the USB artifact and installed databases were not touched.
The WCU and metric evaluation used disposable copies of preserved databases under
`%TEMP%\kilo`, never the originals.

## Version baseline

### Before CR17 (CR16 / CR10-CR12 baseline)

| Constant | Value |
|---|---|
| `INDEX_RULE_VERSION` | 2.9.14 |
| `RULE_SET_VERSION` | 3.10.0 |
| `DIMENSION_ANNOTATION_VERSION` | 2.17.0 |
| `MEASUREMENT_SUBJECT_VERSION` | 1.0.0 |
| `SUBJECT_BINDING_VERSION` / `EVIDENCE_STAGE_VERSION` | 1.4.0 |
| `COVERAGE_VERSION` | 1.18.0 |
| `CONTRACT_VERSION` | 1.50.0 |
| `REPORT_VERSION` | 1.5.24 |
| `ASSISTANT_VERSION` | 1.3.12 |
| Schema | v18 |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | 1.18.0 |

### After CR17

| Constant | Value | Why |
|---|---|---|
| `INDEX_RULE_VERSION` | **2.9.15** | every indexed page is re-examined for the additive feature-span evidence |
| `RULE_SET_VERSION` | **3.11.0** | R-J1/R-I1 consume CR16-normalised explicit imperial quantities |
| `DIMENSION_ANNOTATION_VERSION` | **2.18.0** | the persisted annotation evidence layer gains the `feature_span` payload |
| `MEASUREMENT_SUBJECT_VERSION` | **1.1.0** | new subject class |
| `SUBJECT_BINDING_VERSION` / `EVIDENCE_STAGE_VERSION` | **1.5.0** | stage-E projection of the new class |
| `FEATURE_SPAN_SUBJECT_VERSION` | **1.0.0** | behavioural version of the reconstruction |
| `COVERAGE_VERSION` | **1.19.0** | class-aware subject coverage text |
| `CONTRACT_VERSION` | **1.51.0** | additive coverage projection |
| `REPORT_VERSION` | **1.5.25** | reads the same coverage |
| `ASSISTANT_VERSION` | **1.3.13** | reads the same coverage |
| Schema | v18 (unchanged) | no migration |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | 1.18.0 (unchanged) | comparator untouched |

The Phase 5H/5I tracked `constants.py` hash was re-baselined through the logged
`tools/generate_phase5h_artifacts.py` + `tools/generate_phase5i_artifacts.py`
mechanism; the Phase 5H/5I tests pass 49/49 afterwards.

## CR16 baseline to be explained (not assumed)

CR16's real 49-page WCU run reported:

| Metric | CR15 | CR16 |
|---|---:|---:|
| Dimension annotation rows | 288 | 1,073 |
| Supported observations | 0 | 244 |
| Geometric associations | 0 | 39 |
| Completed comparisons | 0 | 0 |
| Documentary findings | 3 | 3 |

CR17 must explain exactly what "244 supported" and "39 geometric associations"
mean. That explanation is in `CONSTRUCTION_REVIEW_17_GEOMETRY_ASSOCIATION_AUDIT.md`;
the headline is that **"supported" is measurement authority, not subject
identity**, and all 244 rows have `comparison_eligible = 0`.
