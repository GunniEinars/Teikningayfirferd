# CONSTRUCTION REVIEW-15 — Acceptance

Date: 2026-11-09
Statuses: `PROVEN FROM SOURCE` / `IMPLEMENTED` / `VERIFIED AT RUNTIME` / `PARTIAL`
/ `NOT VERIFIED` / `UNSUPPORTED`. This is a self-acceptance, not an independent
review or certification.

## Gate results

| gate | result | evidence |
|------|--------|----------|
| **A — Independent acquisition** | **PASS** | Source A (WCU, 54.3 MB real bid set) actually downloaded, hashed and run through the full-review path; Source F (TUM GNI, 221 MB, CC BY 4.0) downloaded and integrity-verified. Not just published links. |
| **B — Real multidiscipline evidence** | **PASS** | One coherent 49-sheet set spanning 7 disciplines (General, Structural, Arch-Demolition, Architectural, Plumbing, Mechanical, Electrical), with schedules (A800/M500/E200). |
| **C — Representation verification** | **PASS** | Measured, not assumed: 49/49 native text, 49/49 native vector, 49/49 raster; 3024x2160 pt; Bluebeam producer. |
| **D — Legal/provenance integrity** | **PASS** | Per-source rights records (`rights/SRC-*.json`), registry with hashes, bytes outside Git, no redistribution, no external upload. |
| **E — Benchmark independence** | **PARTIAL** | Project-disjoint splits defined and three lanes; validation reserved to GNI (different producer/domain). But only one real professional set was obtained: B/C/D returned HTTP 404/403 and no untouched **real** holdout exists. Recorded, not concealed. |
| **F — Current engine baseline** | **PASS** | Genuine full-review baseline established before any change (`reports/baseline-wcu-cr15.json`). |
| **G — Generalization direction** | **PASS** | Reusable metric↔imperial scale convention, tested across both conventions, no filename/code-specific rule. |
| **H — Real engineering advancement** | **PARTIAL — BLOCKED BY ENGINEERING EVIDENCE** | A verified reusable prerequisite was implemented (124/138 views now explicit scale where 0 before). No new cross-discipline *check*: the real set has `no_comparable_subjects`; inventing a subject would violate correctness. |
| **I — Correctness** | **PASS** | No invented physical-instance identity; 0 false comparisons/findings created; non-agreeing span refused; imperial linear units never admitted as mm. |
| **J — Production integration** | **PASS** (for the prerequisite) | Runs inside the normal `scan → extract → index → detect` path. There is no new engineering check to place in findings/reports; the prerequisite feeds the existing measurement chain. `NOT VERIFIED`: installed/frozen GUI and native Save As (not exercised this slice). |
| **K — Regression preservation** | **PASS** | Fresh focused batches: 29 + 49 + 168 + 39 + 163(+2 skipped, 1 documented pre-existing baseline) + 109 passed. No commit, push, reset, stash, tag, release, installer; MAIN/PILOT/USB untouched. |
| **L — Documentation** | **PASS** | Six CR15 records plus canonical `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `TESTING.md`, `CHANGELOG.md` updated in the same change. |

## Separate overall classifications

1. **Corpus acquisition / readiness — ACCEPTABLE.** A real, coherent, 7-discipline
   professional set and an open-licensed model corpus were actually obtained with
   recorded rights, hashes and measured representation. Breadth is limited (see 2).

2. **Generalization benchmark — PARTIAL.** Lanes A/B/C, project-disjoint splits and
   reproducible hashes exist. Only one real office-produced set was acquired and no
   untouched real-professional holdout exists because the additional public sources
   were unreachable (404/403). A benchmark of one real set cannot prove cross-office
   generalization.

3. **New engineering capability — PARTIAL (BLOCKED BY ENGINEERING EVIDENCE).** The
   imperial-scale prerequisite is implemented and verified at runtime. A new
   cross-discipline element/property check is **not** implemented because the
   acquired real evidence supplies no value-independent subject; doing so would be
   speculative.

This is **not** a claim that engineering generalization is complete. It is a claim
that acquisition + baseline + one defensible reusable prerequisite are complete and
that the next blocker is identified exactly.

## Explicit non-claims

- The imperial set is **not** engineering-verified; it is documentary-covered only.
- IFC/model material is **not** reported as professional documentation.
- 124 explicit views are **not** 124 comparisons; comparisons remain 0.
- The single real set does **not** prove cross-office generalization.
- No independent review or certification of this work exists.

## Outstanding blockers

1. **Real-professional holdout:** B/C/D unreachable from this host; needs another
   authorized coherent set from a different office.
2. **Value-independent subject on imperial/native drawings:** the next engineering
   capability requires an explicit subject (mark / component designation / grid
   axis) with a valid, matching unit basis.
3. **Imperial linear dimension units:** feet/inches are a distinct unit-authority
   slice; not implemented.
4. **US discipline classification:** the discipline field is blank on this set; a
   separate, independently actionable gap.
