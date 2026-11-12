# CONSTRUCTION REVIEW-21 — REAL PROJECT SOURCE EVALUATION

Date: 2026-11-10
Policy: source bytes and provenance stay outside Git under
`C:\Users\goe\Build\_teikningayfirferd_benchmarks\`. No drawing content is
committed, uploaded, sent to a provider or embedded in a release.

## 1. Independent acquisition result

| ID | Source | Status | Rights | Use |
|---|---|---|---|---|
| A | SUNY Purchase College, `SU-062518 Interior Renovation Music Sound Stage` (2018 procurement archive) | **Metadata-only**. The published architectural, structural and electrical PDF URLs return HTTP 200 / `application/pdf`; bytes were **not** stored. | Public procurement availability does **not** establish unrestricted development or redistribution rights. Not proven. | Not used as benchmark evidence. Candidate registry only. |
| B | University of Maryland, Solar Decathlon `reACT` final / 90 % / as-built drawings (DRUM repository) | **Not acquired**. Page identified; file representation, revision relationship and development-use rights were not verified in this slice. | Unverified. | Not used. Do not treat the three issue stages as the same revision. |
| C | Wikimedia Commons, **Farmhouse Drawing Set V-001** by Amatect | **Acquired and verified** | **CC BY-SA 3.0 Unported**; attribution and share-alike retained; local evaluation only. | Evaluated with the existing full review. |
| D | Existing open metric sources (Nordic BIM4LCA CC BY-SA 4.0, TUM GNI CC BY 4.0, authorized Icelandic collections) | Preserved from earlier slices | Open / authorized | Not re-run here; CR20's BIM4LCA result is preserved. |

Source registry record (outside Git):
`C:\Users\goe\Build\_teikningayfirferd_benchmarks\registry\SRC-G-WIKIMEDIA-AMATECT-FARMHOUSE.json`.

## 2. Candidate C — verified source identity

| Property | Value |
|---|---|
| Source page | `https://commons.wikimedia.org/wiki/File:Farmhouse_Drawing_Set_V-001.pdf` |
| Original file URL | `https://upload.wikimedia.org/wikipedia/commons/5/57/Farmhouse_Drawing_Set_V-001.pdf` |
| Acquired through | Internet Archive mirror (Wikimedia's upload host returned HTTP 429 to this IP) |
| Bytes | **2 660 844** (matches the Wikimedia page metadata exactly) |
| SHA-256 | `5D3C5552F4FC5710E1BEF0B92C6C5F35F460DA47B22E7A80E9E4183B56DBFDBF` |
| SHA-1 | `BEA8A1911B9CEBFFADAEBEE5C603DFA360A41ECE` — **matches Wikimedia's published SHA-1** |
| Format / pages | PDF 1.6, **25 pages**, 1224 × 792 pt |
| Producer | AutoCAD 2014 English / pdfplot11.hdi 11.1.18.0 |
| Representation | native text **and** native vector geometry on every page (page 1: 3 869 text chars / 3 127 drawing items) |
| Scope | single-discipline **architectural** educational construction documentation — **not** a multi-discipline professional bid set |
| Disciplines | architecture only |

This is an unfamiliar producer, an unfamiliar sheet-numbering convention and an
imperial drawing set. It is a legitimate independent evaluation source; it is
**not** professional multi-discipline evidence and is never described as such.

## 3. Existing full review, unchanged (before the correction)

Run: `run-20261110-034323-2fa322c9`, engine CLI + production bridge detect with
`--native-dimension-comparison`, isolated engine root.

| Metric | Result |
|---|---|
| Pages / identities | 25 / 25 (`titleblock_only`, consistent A0.0–A5.0 series) |
| Reconstructed groups / markers / references | 260 / 1 / 3 |
| Reference resolution | 3 `target_absent` (`X-00` ×2, `F-62` ×1) |
| Views | **25**, all `page_scope_no_declaration` |
| View scale | **25 unresolved** |
| Dimension annotations | 0 `supported`; the rest `observed`/`ambiguous`/`refused` |
| V1 comparisons | **0** |
| Findings | **0** |
| Engineering coverage | available rules ran; coverage partial (no discipline, no subject) |

The drawings print `SCALE: 1/4" =1'-0"` (and variants) on the sheets. The span
geometry agrees with the printed values; the scale parser was the only blocker.

## 4. Existing full review, after the shared-parser correction

Same source, same run, `INDEX_RULE_VERSION 2.9.18`, re-indexed from the source
bytes (not a reinterpretation of stored rows).

| Metric | Before | After |
|---|---|---|
| Views | 25 | **50** |
| View scale | 25 unresolved | **45 explicit**, 1 ambiguous, 4 unresolved |
| Dimension annotations supported | **0** | **9** |
| Annotations ambiguous / observed / refused | (not supported) | 23 / 396 / 4 |
| Scale-corroborated values (examples) | — | `3'`@1:24, `2'`@1:24, `4'`@1:48, `24"`@1:48, `4'-6"`@1:48, `20'`@1:192 |
| V1 comparisons | 0 | **0** |
| Findings | 0 | **0** |
| Engineering coverage | partial | partial (same reasons) |

The 9 supported rows have measured-span scale errors at or below ~0.17 %, most
exact. They are genuine geometry-corroborated readings, not value-only claims.

Per-sheet view inventory (one line per identity; compact):

```
A0.0  unresolved (cover, no scale printed)
A0.1  unresolved (project-information sheet)
A0.2  unresolved (notes sheet)
A1.0  explicit 192
A1.1–A1.6 explicit 48 (six sheets)
A1.7  4 explicit views at 24 (detail plans, geometry_cluster)
A2.0–A2.3 explicit 48
A2.4–A2.5 4 + 4 explicit views at 24 (geometry_cluster)
A3.0–A3.2 explicit 48
A4.0  7 explicit 8/16 anchors
A4.1  5 explicit 16 + 1 ambiguous
A4.2  6 explicit 8/16/24 anchors
A4.3  2 explicit 48
A5.0  unresolved (no scale label)
```

The remaining 4 unresolved views are truthful: no supported standalone scale is
printed on those sheets (A0.0/A0.1/A0.2/A5.0) and none was invented. A page-1
site-plan label `SCALE: 1"=100'` is **out of the engine's supported scale range**
(denominator 1200 > 500); it remains unresolved rather than being coerced.

## 5. Real engineering subjects, references and candidates

| Class | Real result |
|---|---|
| Engineering element/type subjects | **0** same-type cross-sheet subjects. The set has no explicit element/type mark family shared across pages. |
| Measurement subjects | **1** value-independent `feature_span` subject, 1 distinct identity, **0** comparison-admitted |
| Withheld measurement subjects | **8** (4 no unique feature line, 2 no feature at boundary, 2 value-dependent geometry) |
| Printed view/reference relationships | 1 callout, 2 note references; all 3 target absent (`X-00`, `F-62`) |
| Admitted view links | **0** |
| Qualified comparisons | **0** |
| Refused opportunities | 3 references + 8 withheld subjects + 1 ambiguous view |
| False associations observed | **0** |
| Missed eligible relationships identified | none established. The set is architectural only; no cross-drawing element identity exists at the required evidence level. |

This is the honest result: the scale correction unlocks real measured evidence,
but it does not manufacture engineering correspondence. A zero-comparison result
is reported as partial coverage, not as a clean review.

## 6. Holdout integrity

- Candidate C is a **new** independent source, not used to tune any rule.
- This slice changed only the scale parser; no subject, comparison or finding
  rule was tuned on the farmhouse set.
- The 44-sheet structural reference remains the metric regression set; the WCU
  imperial set (CR15–CR19) remains a separate professional-development set.
- Model-derived (BIM4LCA/TUM), educational (farmhouse), professional
  (WCU/SUNY) and synthetic evidence are recorded separately and are never pooled
  into one “generalization” claim.
