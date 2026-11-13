# PHASE 3.0 — Decision carry-over: READ-ONLY AUDIT + DESIGN

Status: design only. No source, test, i18n, schema, installer, release or installed data changed.
The only files created are this document and `snapshots/phase3_0/phase3_0_synthetic_counts.json`
(counts only). The synthetic experiment used isolated SQLite databases under `%TEMP%` and
synthetic page descriptions, never real drawings.

## Scope and method

The audit inspected the production review, detection, bridge, Rust shell and Results/Review
projections. Every claim below cites the code path that implements it. The experiment in Q8 used
the production `tests/_seed.py -> IndexingController.index_run -> DetectionController.detect`
path, the production `FindingsStore.upsert_finding` and the production
`review_mutation.apply_review`. It is a feasibility demonstration, not an accuracy claim.

---

## Q1 — Reviewable record kinds and decision storage

### 1.1 The two reviewable namespaces

`constants.py:511-516` defines exactly two review namespaces:

- `REVIEW_KIND_PHASE3 = "phase3_finding"` — rows in `findings`, produced by the `R-*` rules.
- `REVIEW_KIND_VISUAL = "visual_finding"` — rows in `visual_findings`, produced by the
  native/comparison/V2 producers.

`review_mutation.py:201` maps each kind to its table and fingerprint column through
`_KIND_TABLE`; `review_mutation.py:204-213` loads the row and enforces
`row.run_id == run_id` before any mutation. A guessed integer id cannot cross a run boundary.

### 1.2 Columns that hold a human decision

`findings` (`storage.py:495-525`):

- `review_status` (default `unreviewed`)
- `review_note`
- `reviewed_by`
- `reviewed_at`
- `review_revision` — added additively by the v8 migration, `storage.py:978-989`
- `machine_status` is a machine state, not a human decision.

`visual_findings` (`storage.py:821-855`):

- `review_status`, `review_note`, `reviewed_by`, `reviewed_at`
- `review_revision` — same v8 migration, `storage.py:989`
- `duplicate_of_finding_id`, `duplicate_group_key` are dedupe provenance, not review state.

`review_events` (`storage.py:991-1008`) — append-only audit:

```
event_id, run_id, finding_kind, finding_id, visual_run_id,
finding_fingerprint, previous_status, new_status, previous_note, note,
reviewed_by, reviewed_at, expected_revision, resulting_revision,
origin, created_at
```

There is **no** `event_type` and **no** structured `details`/JSON column in `review_events`.
The closest provenance field is `origin`; the only origin values currently written are
`human_reviewer_local` (`constants.py:521`) and `machine_claim_changed`
(`visual_store.py:1012`). The table has append-only UPDATE/DELETE triggers
(`storage.py:1014-1023`).

`finding_evidence` (`storage.py:554-573`) and `finding_drawings` (`storage.py:543-552`) carry
page/evidence identity but no review columns. Comparison rows carry no review columns.

### 1.3 Exact writers

- `review_mutation.apply_review` (`review_mutation.py:305`) and
  `apply_review_batch` (`review_mutation.py:406`) both delegate to the single transactional
  writer `_apply_review_in_transaction` (`review_mutation.py:176-303`).
- That writer:
  - checks the expected revision (`review_mutation.py:230-234`);
  - validates the status transition (`review_mutation.py:236`, `constants.py:531-549`);
  - updates `review_status`, `review_note`, `reviewed_by`, `reviewed_at`, `review_revision`
    (`review_mutation.py:257-266`);
  - inserts one `review_events` row with `origin = REVIEW_ORIGIN_HUMAN_LOCAL`
    (`review_mutation.py:271-284`).
- `FindingsStore.set_review_status` (`findings_store.py:462-487`) and
  `VisualStore.set_visual_finding_review` (`visual_store.py:1076-1095`) are wrappers that call
  `apply_review`; they do not write review columns directly.
- `FindingsStore.upsert_finding` (`findings_store.py:245-312`) is the only phase3 detection
  writer. On insert it sets `review_status = unreviewed` (`findings_store.py:273-281`). On
  re-detection its UPDATE list (`findings_store.py:289-308`) contains no `review_*` column.
  **Confirmed: re-detection never changes `review_status`, `review_note`, `reviewed_by`,
  `reviewed_at` or `review_revision` for a phase3 finding.**
- `VisualStore.upsert_visual_finding` is different: it normally preserves review fields
  (`visual_store.py:980-986`), but if the machine claim digest changes it resets the review to
  `unreviewed` and appends a `machine_claim_changed` event (`visual_store.py:987-1018`). This is
  a second write site for review state, but never a human decision. Carry must not treat a
  machine event as a human decision.
- A cross-run re-analysis does not reuse a finding row: the new run has its own `runs.run_id`,
  and both `findings` and `visual_findings` are unique on `(run_id, fingerprint)`
  (`storage.py:524`, `storage.py:852`). The new row starts unreviewed.

Consequence: decisions are per-run rows. The old run remains untouched; there is no built-in
cross-run decision field.

---

## Q2 — Fingerprints: exact tokens and token classes

### 2.1 `page_uid` is content-addressed and run-independent

`identity.py:14-16`:

```python
def page_uid(sha256: str, page_index: int) -> str:
    payload = f"{sha256}:{page_index}"
    return hashlib.sha256(payload).hexdigest()
```

`controller.py:409-411` calls it with the source file SHA-256 and the zero-based page index.

Therefore:

- The same source bytes at the same page index produce the same `page_uid` in every run.
- It changes when the source file bytes change (SHA changes) or when the page index inside that
  file changes (page inserted, deleted or reordered). A file rename does **not** change it;
  `rel_path` is not part of the payload.
- Two different files with identical bytes and the same index collide intentionally (content
  identity, not document identity). Any carry design must not treat a page_uid as a document id.

### 2.2 Token classes

- **(a) page_uid**: content-addressed page identity as above.
- **(b) logical identifier**: printed/filename drawing number, mark, series, project number,
  normalized identifier, reference key derived from the page and printed text.
- **(c) other**: values, geometry, direction, scale, view key, class, authority, flags.

### 2.3 Phase 3 rules

| Rule | Fingerprint seed (source) | Token classes | Notes |
|---|---|---|---|
| R-A1 identity disagreement | `("identity_disagreement", puid, norm(tb), norm(fn))` — `rules.py:330` | (a) puid; (b) titleblock + filename identifiers | Local page anomaly. |
| R-B1 marker/target conflict | `("marker_target_conflict", page_uid, kind, label, tuple(targets))` — `rules.py:457` | (a) page; (b) marker label and target identifiers; (c) marker kind | Targets are resolution outcomes, not target pages. |
| R-C1 | none — stub, no candidate (`rules.py:472-506`) | — | No fingerprint exists. |
| R-D1 unresolved reference | `("unresolved_reference", ident, cls)` — `rules.py:703` | (b) identifier; (c) class | No page_uid at all. |
| R-D2 OCR documentary | `("ocr_documentary_reference", normalized, target_page)` — `rules.py:1546-1550` | (b) normalized code; (a) target page | OCR/qualification tier. |
| R-E1 duplicate identity | `("duplicate_identity", norm)` — `rules.py:833` and `:959` | (b) normalized identifier only | No page set in the fingerprint. |
| R-E2 conflicting target | `("conflicting_target", reference_key, tuple(targets))` — `rules.py:1012` | (b/a) page-scoped reference key; (a) target page_uids | Targets are page_uids. |
| R-F1 reciprocal mismatch | `("reciprocal_mismatch", reference_key, tuple(sorted(different)))` — `rules.py:1144` | (b/a) reference key; (a) different target page_uids | Set of back-targets. |
| R-G1 | none — stub, no candidate (`rules.py:1172-1200`) | — | No fingerprint exists. |
| R-H1 set convention | `("set_convention", puid, norm(full))` — `rules.py:1319` | (a) page; (b) full identifier | Meaning depends on the whole set's majority. |
| R-I1 duplicate dimension | `("duplicate_dimension", page_uid, view, orientation, footprint, values)` — `duplicate_dimension.py:780-787` | (a) page; (c) view/orientation/geometry/values | Local page evidence. |
| R-J1 dimension chain | `("dimension_chain", page_uid, view, orientation, scale, authority, chain_low, chain_high, segments, overall)` — `dimension_chain.py:1271-1281` | (a) page; (c) geometry/scale/values/authority | Local page/view evidence. |
| R-J2 foundation pad | `("foundation_pad", project, mark, occurrence_page, occurrence_footprint)` — `foundation_pads.py:1323-1332` | (b) project/mark; (a) occurrence page; (c) footprint | Type-definition page is **not** in the fingerprint. |
| R-J3 opening schedule | `("opening_schedule", series, mark, occurrence_page, x0, y0)` — `opening_schedule.py:1190-1197` | (b) series/mark; (a) occurrence page; (c) text position | Schedule page/definitions are **not** in the fingerprint. |
| R-J4 opening property | `("opening_property", project, series, mark, property, basis, source_page, target_page, source_rect, target_rect)` — `opening_property_consistency.py:1917-1934` | (b) project/series/mark/property; (c) basis; (a) both pages; (c) rectangles | Pair-local; set selection caveat. |
| R-J6 level consistency | `("level_consistency", series, project, rank, source_page, target_page, source_mm, target_mm)` — `level_consistency.py:1286-1295` | (b) series/project; (c) rank; (a) both pages; (c) values | Rank alignment depends on each page's full level set. |

`RuleCandidate.fingerprint()` hashes the seed with `stable_hash`; `rule_version` is stored on
the finding but is deliberately **not** in the seed (`findings.py`; `findings_store.py:504`).

### 2.4 Visual-finding producers

| Producer | Fingerprint | Token classes | Notes |
|---|---|---|---|
| Provider visual discovery | `stable_hash("vfind", category, source_page_uid, target_identifier, evidence_text, explanation[:200])` — `visual_discovery.py:377-385` | (a) source page; (b) target identifier; (c) text/explanation | Not a native deterministic producer. |
| Native dimension comparison (generic) | `stable_hash("vfind", VCAT_DIMENSION_CONFLICT, subject, direction, norm(src id), norm(tgt id), src value, tgt value)` — `skill_dimension.py:2734-2743` | (b) subject/identifiers; (c) direction/values | **No page_uid.** |
| Cross-view (CORE 3A) | base + `("vfind-cross-view", candidate.fingerprint, source_view_key, target_view_key)` — `native_dimension_comparison.py:4569-4577` | (b/c) base; (c) view keys | Same-sheet pair. |
| Cross-revision (CORE 3B) | base + `("vfind-revision-change", candidate.fingerprint, base_identifier, source_revision, target_revision)` — `native_dimension_comparison.py:4190-4196` | (b) base/revisions; rest (c/b) | Two pages, no page_uids in fp. |
| Duplicate submission (G4A) | base + `("vfind-duplicate-submission", candidate.fingerprint, element_identifier, project_identity_sha256, drawing_title_sha256)` — `native_dimension_comparison.py:4338-4344` | (b) element; (c) hashes | Two-document pair; no page_uids in fp. |
| V2 materialization | `candidate.fingerprint` from the planner payload — `specialist_planning.py:2461`; consumed at `v2_finding_materialization.py:137,199` | same as the underlying native candidate | Folded into the canonical V1 claim. |
| Project property conflict | `stable_hash("vfind", VCAT_PROPERTY_CONFLICT, element, property, direction, source_page, target_page, source_value, target_value)` — `project_property_consistency.py:1010-1020` | (b) element/property; (a) pages; (c) values | Cross-page. |
| Same-page property conflict | `stable_hash("vfind", VCAT_PROPERTY_CONFLICT, "same_page", element, property, page_uid, values)` — `project_property_consistency.py:1090-1098` | (a) page; (b) element/property; (c) values | Local page. |
| Project identity majority | `stable_hash("vfind", VCAT_PROJECT_IDENTITY, page_uid, page_project, dominant_project, series_key)` — `project_property_consistency.py:1192-1199` | (a) page; (b) project/series | Majority context. |
| Grid subject (CR1/CR2) | base generic candidate fingerprint — `native_dimension_comparison.py:5006-5019` | (b) axis-pair subject; (b/c) identifiers/direction/values | Correspondence is external (CORE-Q12). |

Consequences:

1. The phase3 page-keyed rules are run-independent **only because** page_uid is content-addressed.
2. R-D1 and R-E1 have **no page** in their fingerprint. They can keep the same fingerprint
   after the cited page changes or after a set change. A fingerprint match is not sufficient.
3. All visual fingerprints use logical identifiers/values, not page_uids. A changed page can keep
   the same visual fingerprint if the printed identifiers and values survive.
4. `rule_version` is excluded from the fingerprint by design, so version equality must be added
   to any carry predicate.

---

## Q3 — Decision-validity classes

### 3.1 Definitions used here

- **EVIDENCE-LOCAL**: the finding is fully determined by the page content it cites. If every
  cited page has the same `page_uid` and the same qualifying versions, the same finding is the
  same claim.
- **SET-DEPENDENT**: the finding depends on other pages, on absence, on a majority/alignment, or
  on a relationship graph. Adding/removing a sheet can change the claim although every cited
  page is byte-identical.

### 3.2 Classification and required carry context

| Rule / producer | Class | Why | Minimal extra context that must match | Stored fields providing it |
|---|---|---|---|---|
| R-A1 | EVIDENCE-LOCAL | Filename vs title block on one page. | Source page_uid + both identifiers (already in fp) + rule_version. | `finding_evidence.page_uid`, `finding_drawings.page_uid`, `comparison_json`, `rule_version`. |
| R-B1 | SET-DEPENDENT | Target identifiers are resolved against the imported collection; a new/removed duplicate sheet can change resolution. | Source page + sorted resolved target page_uids + target identifiers + resolution status + rule_version. | `finding_evidence`/`finding_drawings`; comparison target fields; reference candidates. No single stored "consulted set" field. |
| R-C1 | N/A | Stub; never produces a candidate. | — | — |
| R-D1 | SET-DEPENDENT | "Missing" is an absence claim; adding the target, a same-prefix sheet or a competing identifier changes it. | Identifier + class + collection prefix/series membership + exact-target page set + resolution status + rule_version. | Fingerprint + `comparison_json`; run identity set in `drawing_identities`; reference candidates. No single stored set digest. |
| R-D2 | SET-DEPENDENT | A reference is only documentary if the target is imported and OCR observations repeat. | Normalized code + target page_uid + source observation page set + OCR/qualification versions + rule_version. | Fingerprint; `finding_evidence`; comparison observation/qualification fields; OCR generation. |
| R-E1 | SET-DEPENDENT | Duplicate identity is a relation between all pages carrying the identifier; adding/removing a duplicate changes the meaning. | Sorted page_uid set of every page carrying the identifier + source document roles/hashes + rule_version. | `comparison_json.pages` if present; otherwise `finding_drawings` for the finding plus a recomputed identity query. |
| R-E2 | SET-DEPENDENT | Target resolution can become ambiguous when another exact target appears. | Reference key + exact target page tuple (in fp) + resolution status + rule_version. | Fingerprint; `finding_evidence`; `reference_candidates`. |
| R-F1 | SET-DEPENDENT | Reciprocal existence depends on the back-target set. | Reference key + sorted different target page set (in fp) + full back-target set + rule_version. | Fingerprint; `finding_evidence`; reference/marker tables. |
| R-G1 | N/A | Stub; never produces a candidate. | — | — |
| R-H1 | SET-DEPENDENT | The flag is defined by the set's dominant convention and arity. | Dominant prefix/signature, `prefix_is_convention`, arity, threshold counts + full set membership + rule_version. | `comparison_json` stores the dominant fields; the full set is recomputable from `drawing_identities`. |
| R-I1 | EVIDENCE-LOCAL | Same page, view, footprint and values. | Source page_uid + view/scale + all fp geometry + INDEX_RULE_VERSION/rule_version. | Fingerprint; `finding_evidence`; annotation geometry generation. |
| R-J1 | EVIDENCE-LOCAL | A page-local chain of terminations. | Source page_uid + view/scale + all fp geometry/values + INDEX_RULE_VERSION/rule_version + evidence authority. | Fingerprint; `comparison_json`; chain rows. |
| R-J2 | SET-DEPENDENT | The occurrence is compared with a type definition that may live on another page; adding a competing type page can change the chosen definition. | Occurrence page + project/mark + footprint (in fp) + type page_uid + type footprint + tolerance + rule_version. | `comparison_json` has `type_page_uid`, `type_footprint`, `tolerance_mm`. |
| R-J3 | SET-DEPENDENT | "Defined by the schedule" depends on schedule selection and the schedule's defined mark set. | Occurrence page + series/mark + schedule page_uid + defined-mark set/digest + rule_version. | `comparison_json` has `schedule_page_uid` and `defined_marks`. |
| R-J4 | EVIDENCE-LOCAL to the cited pair; SET-DEPENDENT selection caveat | Both readings are fixed by the two cited pages; the rule's schedule/basis selection could change if a new schedule page appears. | Source and target page_uids + both rectangles + basis + property + rule_version; add schedule/basis provenance if later persisted. | Fingerprint; `comparison_json` (pages, rectangles, basis, property, values). |
| R-J6 | SET-DEPENDENT | Rank alignment and corroboration depend on each page's full level set and set membership. | Both page_uids + full source/target level arrays + rank + level_count + project/series + tolerance + rule_version. | `comparison_json` has `source_levels_mm`, `target_levels_mm`, `rank`, `level_count`. |
| Native dimension comparison | SET-DEPENDENT | The claim depends on the correspondence graph (shared mark, callout, shared section, revision/duplicate context), not only the two readings. | Both page_uids + correspondence basis/relationship + pipeline/scope + producer version. | `visual_findings.source_page_uid`, `target_page_uids_json`, `comparison_json`. |
| Cross-view | EVIDENCE-LOCAL | Same sheet; the two views and scale are page-local. | Source page_uid + source/target view keys + producer version. | Fingerprint; `comparison_json`. |
| Cross-revision | EVIDENCE-LOCAL to the two-page pair | The pair's two revisions are fixed by the two pages; a third revision creates a new pair, not a changed claim. | Both page_uids + base identifier + both revisions + producer version. | Fingerprint; `comparison_json`/evidence. |
| Duplicate submission | SET-DEPENDENT | Pair selection among submissions can change when another submission is added. | Both page_uids + source content hashes + Jaccard/proof + producer version. | Fingerprint partial; `comparison_json` duplicate-submission proof; evidence pages. |
| V2 materialization | Same as the canonical V1 claim | It is a provenance variant folded into V1. | Same as the underlying native candidate; do not carry the V2 variant separately from the canonical V1 row. | `duplicate_of_finding_id`/comparison provenance. |
| Project property conflict | SET-DEPENDENT | Project scope, majority and series membership can change. | Both page_uids + project/series scope + dominant counts + values + producer version. | `comparison_json` dominant/series fields; fingerprints. |
| Project identity majority | SET-DEPENDENT | The majority is a set-level fact. | Page_uid + page project + dominant project + dominant/series counts + producer version. | `comparison_json`; fingerprint. |
| Grid subject | SET-DEPENDENT | The claim requires a confirmed CORE-Q12 cross-page grid system, which is set/relationship evidence. | Both page_uids + axis pair + confirmed correspondence proof + scale + producer version. | `comparison_json.grid_correspondence`; fingerprint. |

### 3.3 Must rule versions match?

**Recommendation: yes, for any carry-eligible (pre-filled or auto-applied) decision.**

Required equality:

1. `rule_id` and the persisted `rule_version` of the previous and current finding.
2. `rule_set_version` of the two completed detection passes.
3. `INDEX_RULE_VERSION` equality (`index_run_meta.rule_version`, `storage.py:244-253`).
4. `engine_version` equality (`runs.engine_version` / detection run metadata).
5. For visual findings, every behavioural producer version persisted in `comparison_json`
   (for example `native_dimension_comparison_version`, CORE/CR adapter versions, pipeline
   version). A summary equality of the producer version is acceptable if all sub-versions are
   included.

Why: the fingerprint deliberately excludes `rule_version`; a rule can change semantics under
the same fingerprint. An index-rule change can change page geometry, views, scales or chains. An
engine change can change visual producers. Any difference means "not provably the same
situation". Such a prior decision may still be shown as **previous decision — needs
confirmation**, but must never be auto-applied.

---

## Q4 — Carry mechanics without a schema change

### 4.1 Can a carried decision be written through `apply_review` with faithful provenance?

**No.**

`apply_review` accepts only `new_status`, `note`, `reviewed_by`, `expected_revision`
(`review_mutation.py:305-356`; bridge call at `bim_bridge.py:1454-1465`). The single writer
then:

- writes `reviewed_by` as supplied and `reviewed_at` as **now**
  (`review_mutation.py:257-266`);
- writes `origin = human_reviewer_local` unconditionally (`review_mutation.py:282`);
- writes no source run id, source finding id, source event id, original reviewer/time or carry
  basis (`review_events` columns, `storage.py:991-1008`).

Therefore a carry written through `apply_review` would falsely claim a human decision in the
new run, at the current time, by the current local reviewer, with no retrievable provenance.
Putting a sentence into `review_note` or the event `note` does not fix that: `note` is an
untrusted free-text field, is capped at 4000 characters (`constants.py:524`), can be overwritten
by the next review, and does not carry the original status/event identity.

Inserting a `review_events` row directly (the way `visual_store.py:998-1014` writes the machine
invalidation event) would create a second review-write path and still has no structured source
columns. That is rejected by the single-writer rule.

**Conclusion: faithful automatic carry requires an additive schema/API change.**

### 4.2 How should "needs confirmation" be stored/retrievable without inventing a status?

Options:

| Option | Mechanism | Trade-offs |
|---|---|---|
| **A. Derive on read (recommended for 3A/3B)** | `review_contract` calls a new read-only `review_carry.plan()` that loads the previous run and returns a `previous_decision` object per current finding. No write. | No schema; truthful; idempotent; old run is the source. Cost is one extra read/join per contract build; can be cached per run. If the old run is permanently deleted, the prior decision is unavailable. |
| B. Additive `review_carry_candidates` table | Persist candidate + confirmation state. | Durable and queryable; survives old-run deletion; requires migration and a writer. Best if 3D auto-carry is approved. |
| C. Put JSON into `review_note`/event `note` | Text convention. | Rejected: untrusted, capped, not queryable, can be overwritten, and conflates user note with provenance. |
| D. Use `review_status = open`/`deferred` as "needs confirmation" | Reuse a status. | Rejected: invents semantics, changes review counts and report buckets, and hides the fact that this is a previous decision. |

For option A, the contract object should be explicit and additive, for example:

```json
"previous_decision": {
  "available": true,
  "classification": "carry_candidate" | "previous_decision_situation_changed" | "previous_decision_not_human" | "unavailable",
  "source_run_id": "…",
  "source_finding_kind": "phase3_finding",
  "source_finding_id": 123,
  "source_event_id": 45,
  "status": "rejected",
  "note": "…",
  "reviewed_by": "…",
  "reviewed_at": "…",
  "same_fingerprint": true,
  "same_evidence_page_uids": true,
  "same_context": false,
  "version_match": true,
  "needs_confirmation": true,
  "applied_status": null,
  "reason_code": "context_changed"
}
```

`applied_status` is always `null` in 3A/3B. The new run's `review_status` stays `unreviewed`.
This is not a new status; it is a read-only projection.

### 4.3 Smallest additive migration if automatic carry is later authorized (not implemented)

Minimum:

```sql
ALTER TABLE review_events ADD COLUMN provenance_json TEXT;
```

plus:

- a new origin value `carried_previous_run`;
- a new validated service (for example `record_carried_review`) that writes the status and one
  event with `origin=carried_previous_run` and a provenance JSON containing:
  `source_run_id`, `source_finding_kind`, `source_finding_id`, `source_event_id`,
  `source_reviewed_by`, `source_reviewed_at`, `source_note`, `policy_version`,
  `fingerprint`, `evidence_page_uids`, `context_digest`, `version_match`, `confirmed=false`;
- a confirmation path that writes a normal human event (the existing `apply_review` cannot
  confirm the same status with an unchanged note because it raises "engin breyting",
  `review_mutation.py:237-255`). A dedicated `confirm_carried_review` service, or a contract
  state that treats the carried status as still pending, is required.

Phase 2A's verified pre-migration backup is the safety net for this additive migration. It must
not be implemented in this phase.

---

## Q5 — Old-run discovery

### 5.1 Verified code path

`prepare_fresh_review_run` (`commands.rs:2847-2942`):

- probes `run-source-status` (`commands.rs:2857-2867`);
- on `"changed"` (`commands.rs:2875`) builds the notes string **before** creating the new run:

```rust
let notes = format!(
    "Fresh review after verified source change; previous_run={}",
    project.run_id
); // commands.rs:2877-2880
```

- calls the bridge `scan` with `--notes` (`commands.rs:2881-2893`);
- takes the returned `run_id` (`commands.rs:2894-2905`);
- writes the new run id and source hash into the project (`commands.rs:2906-2919`);
- persists it with `state.registry.upsert(updated.clone())` (`commands.rs:2920`).

The bridge `scan` creates a new run and passes notes to `controller.create_run`
(`cli.py:171`; `controller.py:163-175`). `create_run` generates a new run id and stores notes in
`runs.notes` through `Database.create_run` (`storage.py`; `run` insert includes `notes`). The
registry is overwritten with the new run id, so in-memory app state is not a source of the
previous run; `runs.notes` of the new run is the durable pointer.

`start_analysis` calls `prepare_fresh_review_run` only when `!req.resume`
(`commands.rs:3167-3168`) and then starts the job with the updated project
(`commands.rs:3171-3178`). A genuine resume keeps the existing run id and gets no
`previous_run=` pointer.

### 5.2 Edge cases

1. **Chain A -> B -> C.** Each changed scan writes `previous_run=<immediate predecessor>`:
   B notes A, C notes B. The registry points at C. A read-only projection should default to B.
   B's own status may be a carried prior decision rather than a human decision; only a human
   event (`origin=human_reviewer_local`) on B is a B decision. For a chain where B has no human
   decision, a bounded read-only ancestry walk (for example up to 3 links) may find A's human
   decision, but it must be labelled with A as the source and must still pass every current-run
   equality test. Auto-apply, if ever authorized, should use the immediate predecessor only.
2. **Previous run missing.** `db.get_run(previous_run_id)` is null (deleted run, replaced
   database, copied project). No carry; report `unavailable` truthfully. Do not scan for a
   "similar" run.
3. **Changed run failed halfway.** The new run may have partial pages/findings. Require the
   latest detection pass for the relevant rule to be completed
   (`detection_runs.status`/`completed_at`), and require the current finding's detection id to
   belong to that pass. Otherwise no carry and no "same finding" claim.
4. **Resume of an interrupted new run.** The run id and `previous_run` notes do not change.
   Read-only projection is recomputed after completion and is idempotent. For 3D auto-apply,
   skip if a carry event/marker already exists for `(run_id, previous_run_id, policy_version)`.
5. **Two runs created from the same sources.** Each gets its own run id and its own
   `previous_run` pointer to the same ancestor. There is no ambiguity; each new run must pass
   the equality tests independently.
6. **Notes tampering or free text.** `runs.notes` is free text. Parse strictly (for example a
   bounded token `previous_run=<run_id>`), require the referenced run to exist, belong to the
   same source root/project context, and have overlapping evidence page_uids. If any check
   fails, no carry.
7. **Old run schema/version.** If the previous run was produced under a different schema or
   index rule version, the versions-unequal path applies: show as previous decision only,
   never auto-apply.
8. **A genuine resume.** `req.resume=true` never enters the changed branch and never creates a
   new run. It must not create a carry pointer; carry must not run for it unless a prior carry
   was interrupted (3D only, with the marker check).

---

## Q6 — Hook point

### 6.1 Recommended flow

1. **Capture the previous run id only in the changed branch.**
   `prepare_fresh_review_run` currently returns `AppResult<Project>`
   (`commands.rs:2847-2850`). It should return the updated project **and** `Some(previous_run)`
   only on the `"changed"` branch. On `"current"` it returns `None`. On every error path it
   returns no project, so no carry can be scheduled.
2. **Propagate it through `start_analysis`.**
   `start_analysis` (`commands.rs:3096-3178`) creates `JobOptions` at `commands.rs:3096`. Add a
   `previous_run_id: Option<String>` field (default `None`) and set it from step 1. A genuine
   resume leaves it `None`.
3. **Run one best-effort post-pipeline call.**
   `JobManager::start` spawns `run_steps` (`jobs.rs:344-347`) and then performs recovery before
   publishing the terminal state (`jobs.rs:355-468`). Insert the carry call **after**
   `run_steps` returns `Ok(JobOutcome::Completed)` and after the existing visual/run recovery
   calls, **before** the final `handle.state.lock()` block that sets `Lokið`. At that point
   detection has completed. For `heild` the visual step has run, but it may have been blocked
   or partial; `review-carry` must consult the persisted detection/visual status itself and
   carry visual findings only when the visual status is complete. Phase3 findings are carried
   when their detection pass is complete. If `run_steps` returned `Cancelled`, `Paused` or
   `Err`, do not carry.
4. **Gate on the changed branch.** If `previous_run_id` is `None`, do nothing. This is the exact
   "only on changed" gate; no UI or in-memory heuristic is involved.
5. **Idempotence.** In 3A/3B the carry is a read-only projection; recomputation is inherently
   idempotent. If 3D auto-apply is later authorized, skip when the run already has a carry
   event/marker for the same `(run_id, previous_run_id, policy_version)` (for example a
   `run_events` row `review_carry_applied` or the review event `origin=carried_previous_run`).
6. **Never fail the analysis.** Ignore/log the bridge result. Do not set `failed_step`, do not
   change `JobOutcome`, and do not turn a successful analysis into an error. Optionally record
   `review_carry_failed` in the existing `run_events` log as a non-fatal diagnostic.
7. **Skip on an already-carried resume.** For 3D, check the marker before calling. For 3A/3B,
   a resume without a new changed run id has `previous_run_id=None`, so no call is made.

### 6.2 Bridge command shape

Mirror the existing validated command pattern (`bim_bridge.py:1439-1483`,
`bim_bridge.py:4123-4166`):

```
python bim_bridge.py review-carry \
  --data-dir <dir> \
  --run-id <new run> \
  --previous-run-id <old run> \
  [--policy-version phase3.1]
```

The command is read-only in 3A/3B and returns a bounded JSON report (classification counts and
per-finding `previous_decision`). It must not call `apply_review`, must not migrate, and must
not open a provider. The contract can call the same engine function directly; the bridge
command exists so the Rust shell can run it once and surface failures without coupling the
contract read to the job.

### 6.3 Why not inside `detect`?

The detect step is a separate bridge process (`pipeline_args`, `jobs.rs:589-717`; step loop,
`jobs.rs:720-925`). A carry there would run before the visual step, so visual findings would not
exist yet. A single post-pipeline call after `run_steps` is strictly after detection and covers
both namespaces. If a later design insists on a detect-only carry, it must add a second call
after visual for visual findings; the post-pipeline call is simpler and less stateful.

---

## Q7 — Review-state semantics after a carry

### 7.1 `review_revision` and expected revision

- `apply_review` compares `expected_revision` with the current `review_revision` and refuses a
  stale write (`review_mutation.py:230-234`).
- `review_revision` increments only when a durable change is written
  (`review_mutation.py:257-266`).
- In the recommended 3A/3B no-write design, the new finding stays `review_revision=0`. A
  reviewer confirmation through `apply_review` goes `0 -> 1` normally. There is no same-status
  conflict.
- If 3D auto-applies a carried status, it must increment the revision and write provenance; a
  later "confirm" of the same status with an unchanged note is a no-op/conflict under
  `review_mutation.py:237-255`. A dedicated confirmation service is required. This is another
  reason not to auto-apply in 3A/3B.

### 7.2 Consumers that would show a carried decision

| Consumer | Current behaviour / evidence | Impact if a carried status is written | Needed change if auto-apply is later chosen |
|---|---|---|---|
| Review list default mode | `defaultReviewListMode` starts on `unreviewed` when any undecided exists (`findings.ts:120-122`); `isUndecided` is only `unreviewed` (`findings.ts:26-28`). | A carried accepted/rejected/deferred is not undecided, so it leaves the default queue. | Treat carried status as undecided/pending until confirmed, or keep status unwritten (3A/3B). |
| Active list | `reviewListIncludes` excludes only `rejected` (`findings.ts:31-39`). | A carried rejection disappears from the default actionable list. This is the silent-hiding risk. | Never auto-apply rejection; or include carried rejection in a "needs confirmation" group. |
| Next-undecided navigation | `nextUndecidedFinding` filters `isUndecided` (`findings.ts:95-111`). | Carried decisions are skipped. | Same as above. |
| Bulk review counts | `isBulkEligible`/`splitBulkEligibility` use only `review_status`/`review_note` (`review_multiselect.ts:165-201`). | Carried status is treated as an existing decision; no provenance in the count. | Add a carried/ineligible reason and show it in the confirmation counts. |
| Contract counts | `by_review_status` and `current_by_review_status` group only by status (`review_contract.py:5345,5363`). | Carried rows are counted as reviewed/accepted/rejected. | Add `by_review_origin`/`carried_count` and keep them separate. |
| PDF buckets | `_bucket` maps accepted→confirmed, rejected/resolved→rejected, everything else→unreviewed (`report_pdf.py:351-358`); scope presets exclude unreviewed by default (`report_pdf.py:254-270`); summary counts at `report_pdf.py:4992-5010`. | A carried rejection becomes "rejected" and can be excluded from the default confirmed-only report, hiding it. | Distinguish carried; never put an unconfirmed carried rejection in the confirmed/decided bucket. |
| Assistant | `_review_counts` and status answers use `review_status` counts (`review_assistant.py:1647-1665, 2188-2210, 2524-2536`). | A carried status is reported as a human decision. | Add a carried caveat and counts; do not claim human confirmation. |
| Missing-drawings card | Uses finding `review_status` (Results card) | A carried status could change its displayed state. | Show "previous decision — needs confirmation". |
| Review history | Renders previous/new status, time, reviewer, note (`teikningayfirferd.ts:1213-1242`); `origin` exists in the type (`types.ts:1199-1215`) but is not rendered. | A carried event's origin is invisible. | Render a carried badge and the source run. |
| Results filters | `filters.reviewStatus` matches the literal status (`findings.ts:235-247`). | Carried status mixes into status filters. | Add a separate previous-decision filter/state. |

### 7.3 Recommendation

Yes: every consumer that shows or aggregates a decision must distinguish a carried/previous
decision from a human decision made in this run.

- For `accepted`, reviewers must be able to see that it came from an earlier run and has not been
  confirmed in this run.
- For `rejected`/`resolved`, the prior decision must be visible as a warning but must never be
  silently treated as the current decision. The finding must stay visible in the pending queue.
- The safest way to achieve both without rewriting every consumer is the 3A/3B no-write
  projection: current status stays `unreviewed`, so all existing counts/lists remain correct,
  and the new `previous_decision` banner supplies provenance. If 3D auto-applies accepted/
  deferred later, the consumers above must be updated in the same slice.

---

## Q8 — Synthetic feasibility experiment

### 8.1 Method

- Isolated SQLite databases under `%TEMP%` (`phase3_0_exp/...`), created with
  `Database.init_schema`.
- Pages built with `tests/_seed.py` (`title_block_spans`, `callout_spans`,
  `seed_run`) and explicit stable source SHAs, so identical sources keep the same
  content-addressed `page_uid` across runs.
- Production `IndexingController.index_run` and `DetectionController.detect`.
- Five findings reviewed in run A with `apply_review`: 2 accepted, 2 rejected, 1 deferred.
- Run B variants: identical sources; one extra unrelated sheet; one changed sheet (same
  `rel_path`, new SHA).
- Carry test: same fingerprint **and** same evidence page_uid set **and** same comparison
  context **and** same rule_version. This is a conservative proxy for the policy in (A).

No real drawings, no production database, no client data. Evidence:
`snapshots/phase3_0/phase3_0_synthetic_counts.json`.

### 8.2 Aggregate result (11 phase3 findings in run A)

| Variant | Findings in B | Same fingerprint | Same evidence page set | Same context | Pass carry test |
|---|---:|---:|---:|---:|---:|
| Identical sources | 11 | 11 | 11 | 11 | **11/11** |
| One extra unrelated sheet | 11 | 11 | 11 | 11 | **11/11** |
| One changed sheet | 11 | 11 | 9 | 10 | **9/11** |

Per rule (aggregate):

| Rule | A | Identical carry | Extra carry | Changed same fp | Changed carry |
|---|---:|---:|---:|---:|---:|
| R-H1 | 1 | 1/1 | 1/1 | 1/1 | 1/1 |
| R-D1 | 1 | 1/1 | 1/1 | 1/1 | **0/1** |
| R-E1 | 5 | 5/5 | 5/5 | 5/5 | **4/5** |
| R-E2 | 4 | 4/4 | 4/4 | 4/4 | 4/4 |

### 8.3 Isolated per-rule scenarios

These used separate databases and rule-specific page sets.

| Rule | A findings | Identical (carry) | Extra (carry) | Changed (same fp / carry) |
|---|---:|---:|---:|---:|
| R-A1 | 1 | 1/1 | 1/1 | 0/1 / 0/1 |
| R-B1 | 1 | 1/1 | 1/1 | 0/1 / 0/1 |
| R-F1 | 1 | 1/1 | 1/1 | 0/1 / 0/1 |
| R-H1 | 1 | 1/1 | 1/1 | 0/1 / 0/1 |
| R-D1 | 1 | 1/1 | 1/1 | **1/1 / 0/1** |
| R-E1 | 1 | 1/1 | 1/1 | **1/1 / 0/1** |
| R-E2 | 1 | 1/1 | 1/1 | 0/1 / 0/1 |

Supplementary set-change cases:

| Scenario | A findings | B findings | Same fingerprint | Same evidence page set |
|---|---:|---:|---:|---:|
| R-E1 extra third duplicate | 1 | 1 | 1 | **0** |
| R-D1 target added | 1 | **0** | 0 | 0 |
| R-E2 extra third exact target | 1 | 1 | **0** | 0 |
| R-H1 extra sheet, same convention | 1 | 1 | 1 | 1 |

### 8.4 Interpretation

- Identical and unrelated-extra-sheet runs pass the conservative carry test for every exercised
  rule. This proves the mechanism is feasible.
- The changed-sheet case is the important negative: R-D1 and R-E1 kept the **same fingerprint**
  even though a cited page changed, because their fingerprints contain no page_uid. The evidence
  page-set test rejected them. This is direct proof that a fingerprint match alone is unsafe.
- Adding a duplicate or adding a referenced target changed the set-dependent meaning and was
  caught by fingerprint or evidence-set changes. It proves the need for the context checks in
  Q3.
- Rules not exercised in this fixture: R-C1, R-G1 (stubs), R-I1, R-J1, R-J2, R-J3, R-J4, R-J6,
  R-D2, and every visual producer. Their fingerprint composition is code-reviewed in Q2/Q3;
  they produced no synthetic candidate here. This is a feasibility result, not a claim about
  real detection accuracy.

---

## (A) Recommended carry policy — precise and testable

### A.1 Definitions

- **Previous decision**: the latest `review_events` row for the previous finding whose
  `origin == human_reviewer_local`. A `machine_claim_changed` event, or a prior carried event,
  is not a human decision. The previous finding's `review_revision` must equal the
  `resulting_revision` of that event.
- **Same finding**: same `finding_kind` and same fingerprint in the previous and current runs.
- **Same situation**: all of:
  1. previous run exists, is in the same database, has the same source root/project context,
     and its detection pass is completed;
  2. current run's latest detection pass is completed and the current finding belongs to it;
  3. `rule_version`, `rule_set_version`, `INDEX_RULE_VERSION` and `engine_version` are equal
     (plus all behavioural visual producer versions);
  4. the union of evidence page_uids (`finding_evidence.page_uid` and
     `finding_drawings.page_uid`; for visual: `source_page_uid` and
     `target_page_uids_json` and evidence rows) is exactly equal;
  5. the rule-specific context fingerprint from Q3 is equal;
  6. the current finding is not `machine_stale`;
  7. there is exactly one previous finding with this fingerprint (guaranteed by
     `UNIQUE(run_id, finding_fingerprint)`, `storage.py:524`).
- **Carry candidate**: same finding + same situation + previous decision is human. In 3A/3B
  this is displayed but **not applied**; the current status stays `unreviewed`.
- **Previous decision — needs confirmation**: same finding but one or more "same situation"
  conditions fail, or the previous decision is `rejected`/`resolved`. Always displayed,
  never applied automatically.
- **Dropped**: no same finding, no human previous decision, previous run missing/incomplete,
  malformed pointer, cross-project pointer, or current finding machine-stale. Nothing is shown
  as a prior decision.

### A.2 Testable rules

1. **R1 — Fingerprint equality is necessary, not sufficient.** Require all conditions in A.1
   "same situation", not just the fingerprint.
2. **R2 — Page evidence equality is mandatory.** Reject a candidate whose evidence page_uid set
   differs, even if the fingerprint is identical (R-D1/R-E1 case).
3. **R3 — Rule-specific context is mandatory.** Use the Q3 context rows. If the stored context
   is missing or cannot be proved, fail closed.
4. **R4 — Version equality is mandatory for carry-eligible classification.** A version mismatch
   downgrades to "previous decision — needs confirmation"; it never auto-applies.
5. **R5 — Only human events count.** A machine invalidation event or a prior carried event is
   not a human decision. A prior carried event may be followed back to its source human event
   for read-only display, with the original source labelled.
6. **R6 — Rejections and resolutions are never auto-applied.** They are always shown as
   previous decisions needing confirmation. They must not disappear from the pending/active
   list or move into a confirmed/rejected report bucket as if confirmed.
7. **R7 — Accepted/deferred may be auto-applied only after the additive provenance migration is
   authorized (3D).** Until then they are carry candidates only.
8. **R8 — Immediate predecessor by default; bounded ancestry only for read-only display.**
   Read-only may walk `previous_run` links up to 3 valid links to find the nearest human
   decision; auto-apply uses the immediate predecessor only. Every link must be valid and the
   final test must be against the current run.
9. **R9 — Confirmation is a real human write.** The confirmation action calls the existing
   `apply_review` with the current local reviewer, the prefilled status and an optional note.
   It creates a normal human event; no fabricated provenance.
10. **R10 — Counts do not lie.** In 3A/3B, previous-decision candidates remain `unreviewed` and
    are not counted as reviewed. A separate informational count may report them. In 3D,
    auto-applied accepted/deferred are counted with an explicit carried origin, and
    rejected/resolved remain unconfirmed.
11. **R11 — Never infer identity from equal values, a shared mark, a shared label or a filename
    alone.** The existing comparator/admission rules remain authoritative; carry only compares
    the already-persisted finding identity.
12. **R12 — Fail closed on missing history.** Missing previous run, missing detection
    completion, missing evidence rows, malformed notes, or an unavailable old database means no
    carry, not a guess.

### A.3 UI semantics

- Carry candidate: "Fyrri ákvörðun úr keyrslu {run} — staðfesting vantar" with the prior
  status/reviewer/time/note and a confirm action.
- Situation changed: "Fyrri ákvörðun úr keyrslu {run}, en aðstæður breyttust — staðfesting
  vantar" with the reason (evidence changed / version changed / context changed / no longer
  detected).
- Rejected/resolved prior: same banner, explicitly "ekki sjálfkrafa yfirfært".
- No candidate: no banner.
- In 3A/3B the current status badge stays "Óyfirfarið"; the banner is adjacent, not a status.

---

## (B) Work split 3A / 3B / 3C

Each slice is bounded to at most 3 production files and 1 test file. The recommended design
does **not** write review status in 3A/3B; 3D is optional and requires a new authorization.

### 3A — Engine classification and contract projection (2 production + 1 test)

- New `bim_review_engine/review_carry.py`:
  - `plan_previous_decisions(db, run_id, previous_run_id)` — read-only;
  - strict `previous_run=` parsing and run/source validation;
  - fingerprint/evidence/context/version checks from (A);
  - no writes, no schema, no provider.
- `bim_review_engine/review_contract.py`:
  - add `previous_decision` to each finding and a bounded aggregate count;
  - add `review_carry` metadata (`policy_version`, `available`, `reason_counts`);
  - bump `CONTRACT_VERSION` (currently `1.60.0`, `review_contract.py:165`).
- `bim_review_engine/tests/test_review_carry.py`:
  - identical, extra-sheet, changed-sheet, R-D1/R-E1 same-fingerprint-different-evidence,
    missing previous run, version mismatch, machine-only decision, rejection classification,
    stale current finding, malformed notes.

### 3B — Desktop transport and post-pipeline hook (3 production + 1 test)

- `desktop/bridge/bim_bridge.py`:
  - `cmd_review_carry` and parser registration in the existing command pattern
    (`bim_bridge.py:1439-1483`, `:4123-4166`);
  - read-only in this slice; no `apply_review`.
- `desktop/src-tauri/src/commands.rs`:
  - `prepare_fresh_review_run` returns the previous run id only on the changed branch
    (`commands.rs:2875-2921`);
  - `start_analysis` sets `JobOptions.previous_run_id`
    (`commands.rs:3096-3178`).
- `desktop/src-tauri/src/jobs.rs`:
  - add `previous_run_id` to `JobOptions` (`jobs.rs:74-134`);
  - after `run_steps` returns `Completed`, after the existing recovery calls and before the
    terminal state lock (`jobs.rs:344-468`), call `review-carry` best-effort;
  - skip on `Cancelled`/`Paused`/`Err`; skip on resume when already carried (3D marker check);
  - never alter the job outcome.
- Test: `desktop/src-tauri/tests/review_carry.rs` (Rust integration) or one bounded bridge test;
  no UI test in this slice.

### 3C — Visibility, confirmation and truthful text (split into two bounded commits)

**3C-1 — Frontend wiring (3 production + 1 test):**

- `desktop/src/api.ts` — `reviewCarry` call.
- `desktop/src/state.ts` — load/store the previous-decision projection.
- `desktop/src/views/teikningayfirferd.ts` — previous-decision banner, reason text, prefilled
  confirm action using the existing `saveReview`/`apply_review` path; render the carried origin
  in history (`teikningayfirferd.ts:1213-1242`).
- Test: `desktop/scripts/review_carry_ui_test.mjs`.

**3C-2 — Truth wording and docs (1 production + 1 test):**

- `desktop/src/i18n.ts` — replace the three Phase 1D strings and comments
  (`i18n.ts:395-421`) with wording that describes the actual behaviour (previous decision is
  shown and needs confirmation; it is not silently applied).
- `desktop/scripts/localization_contract_test.mjs` — update the Phase 1D assertions
  (`:173-194`) to assert the new truthful wording; remove only the obsolete "does not carry"
  expectation.
- Docs: `PHASE1D_ACCEPTANCE.md` successor note (preserve history), `CHANGELOG.md`,
  `TESTING.md`, `README.md`/`ARCHITECTURE.md` if they state current behaviour, and
  `AGENTS.md` release-state paragraph. Do not rewrite historical evidence; add a successor
  note.

### 3D — Optional automatic carry (NOT part of this authorization)

- Additive migration (`review_events.provenance_json` and/or a carry table), new validated
  service, confirmation path, consumer updates (lists, counts, PDF, assistant), and a full
  acceptance. Requires a separate owner decision and the Phase 2A backup. Never auto-apply
  rejected/resolved.

---

## (C) Existing text that claims decisions carry over or do not

### C.1 UI strings (must change in 3C)

`desktop/src/i18n.ts`:

| Line | Key | Current claim |
|---|---|---|
| 395-397 | `results.missing.howTo` | "…fyrri greining og ákvarðanir hennar geymast í sögunni en flytjast ekki sjálfkrafa yfir í nýja greiningu." |
| 406-408 | `results.missing.reanalyzeConfirm` | "…Fyrri greining og ákvarðanir hennar geymast í sögunni en flytjast ekki sjálfkrafa yfir í nýju greininguna." |
| 419-421 | `results.missing.addedReanalyze` | "…Fyrri greining og ákvarðanir hennar geymast í sögunni en flytjast ekki sjálfkrafa yfir." |

Each has the comment `// Phase 3 (decision carry-over) will make this true; revert wording then.`
Those comments are explicit placeholders for this phase.

`desktop/scripts/localization_contract_test.mjs:173-194` enforces the Phase 1D claim:
it requires all three strings to contain `flytjast ekki sjálfkrafa yfir` and forbids the old
carry-over phrases. This test must be updated with the new truthful wording.

### C.2 Historical documents (preserve; add a successor note in 3C)

- `PHASE1D_ACCEPTANCE.md:14-24` — states that a re-analysis creates a new immutable run and
  earlier decisions are **not** applied to the new run.
- `PHASE1D_ACCEPTANCE.md:49-55` — records the three string changes and the Phase 3 revert
  comment.
- `PHASE1D_ACCEPTANCE.md:99-103` — quotes the Icelandic "flytjast ekki" wording.
- `PHASE1D_ACCEPTANCE.md:139-140` — draft is per project+run+finding; a re-analysis does not
  restore the old run's draft.
- `PHASE1D_ACCEPTANCE.md:171` — repeats that the three strings no longer claim carry-over.
- `CHANGELOG.md:13` — records the Phase 1D statement that decisions are not carried into the
  new run.
- `AGENTS.md` release-state paragraph describes the current Phase 1D truthful wording; it
  should gain a successor note when 3C changes it.

These are historical evidence. Do not rewrite them; add a successor note that points to the
Phase 3 design/implementation and explains the new behaviour.

### C.3 Statements that remain true and need no change

- `README.md`/`ARCHITECTURE.md` statements that a full re-analysis creates a new immutable run
  and keeps the old run/findings/evidence/human review as history remain true. The new design
  does not mutate the old run.
- No other UI string claims automatic carry-over. The review history strings describe the
  append-only history, not cross-run carry.

---

## (D) Risk list

1. **Silent hiding of a real issue by a wrongly carried rejection.** The highest risk. A carried
   `rejected` removes the finding from the default active list (`findings.ts:31-39`), from the
   undecided queue (`findings.ts:26-28`), and can move it into the PDF's rejected bucket
   (`report_pdf.py:351-358`). Mitigation: never auto-apply rejected/resolved; require explicit
   confirmation; keep the finding unreviewed until then.
2. **Reviewer confusion about provenance.** A carried status can look like a decision made in
   this run. Mitigation: no-write projection in 3A/3B; banner with source run, reviewer, time and
   note; carried origin in review history; do not show a false `reviewed_by`/`reviewed_at`.
3. **Double-counting or under-counting in reports.** A carried status would enter
   `by_review_status`/`current_by_review_status` (`review_contract.py:5345,5363`) and the PDF
   buckets. Mitigation: keep status unreviewed in 3A/3B; if 3D, add explicit carried counts and
   exclude unconfirmed carried rejection from confirmed totals.
4. **Performance on 3000+ findings.** A naive per-finding query across the old run could be
   expensive. Mitigation: one run-level index (previous run id, kind, fingerprint → finding id,
   review event), one evidence-page query per finding or a batched join, cache the plan per
   `(run_id, previous_run_id, policy_version)`, and bound the context recomputation to relevant
   pages/identities. Target: contract addition should not dominate the existing contract build;
   measure before enabling by default.
5. **Engine/rule/index version difference.** The fingerprint excludes `rule_version`; a rule or
   index change can alter meaning while the fingerprint survives. Mitigation: require all
   version equalities for carry-eligible classification; otherwise show a version warning and
   require confirmation. Never auto-apply across versions.
6. **`page_uid` is not a document identity.** A file rename keeps page_uid; two identical files
   share page_uids; a page insert/delete shifts indices within that file. Mitigation: compare
   the evidence page set and the rule-specific identifiers; never use page_uid alone; include
   drawing identifiers where the rule does.
7. **Set-dependent meaning can change without changing cited pages.** R-D1, R-E1, R-H1, R-J2,
   R-J3, R-J6, project property/identity and grid/cross-drawing producers. Mitigation: Q3
   context fingerprints; fail closed when the context is not stored or not provable.
8. **Old run deleted or database replaced.** The durable pointer exists but the target does not.
   Mitigation: explicit `unavailable`, no guessing, no scanning for similar runs.
9. **Malformed/tampered `runs.notes`.** Free text can point to an arbitrary run. Mitigation:
   strict parse; run must exist in the same database; source root/project context must match;
   evidence page overlap must be proven.
10. **Carry chain ambiguity A→B→C.** Mitigation: immediate predecessor by default for
    auto-apply; bounded, labelled ancestry only for read-only display; never treat a carried
    event as a new human decision.
11. **Visual finding claim invalidation.** `upsert_visual_finding` resets a review when the
    machine claim digest changes (`visual_store.py:987-1018`). A carry must use the current
    persisted claim and the current producer version; a changed claim is not the same situation.
12. **V2 duplicate provenance.** V2 materialization can carry the same fingerprint as a
    canonical V1 claim. Carry only the canonical V1 row; do not create a second carried decision
    for the V2 provenance variant.
13. **Same-status confirmation conflict.** If a carried status is written, confirming the same
    status with an unchanged note is `engin breyting` (`review_mutation.py:237-255`). Mitigation:
    do not auto-apply in 3A/3B; if 3D, add a dedicated confirmation path.
14. **UI/cache staleness.** A contract built before carry completes could show the wrong
    projection. Mitigation: carry runs after the pipeline and before the terminal job state;
    the contract is reloaded from the authoritative run; no optimistic UI.
15. **Installed-data risk.** No carry experiment may touch `%LOCALAPPDATA%\Teikningayfirferd`.
    Mitigation: all 3A/3B/3C tests use disposable copies/synthetic roots; the production path
    reads only.

---

## (E) What could not be determined — questions for the owner

1. **Auto-apply vs confirmation-first (the one product decision).** The design recommends
   confirmation-first for 3A/3B because faithful provenance is impossible without a schema
   change and because a carried rejection can hide a real issue. Does the owner want a later 3D
   that auto-applies `accepted`/`deferred` after an additive migration, or should every carried
   decision require explicit confirmation? **Question: which behaviour is required?**
2. **Is an additive migration acceptable for 3D?** Specifically
   `review_events.provenance_json` (plus a new origin and a validated carry/confirmation
   service), with the Phase 2A backup. **Question: approve or reject.**
3. **Should `rejected`/`resolved` ever be auto-applied?** The recommendation is never; they
   should require confirmation. **Question: confirm.**
4. **Ancestry depth.** Immediate predecessor only, or a bounded read-only walk (up to 3) through
   `previous_run` links when intermediate runs have no human decision? **Question: choose.**
5. **Report/progress accounting.** Should a previous-decision candidate be counted as
   "unreviewed" (recommended) or as a separate "needs confirmation" count? **Question: choose
   the visible label/count.**
6. **Visual findings.** Should carry apply to `visual_findings` directly, or only to the
   canonical V1 claim after V2 dedupe? The recommendation is the canonical V1 claim plus the
   visual row when it is the same finding. **Question: confirm.**
7. **Old-run deletion.** Is permanently deleting a project/run allowed in the product? If yes,
   option B (persisted carry candidates) may be required; if not, derive-on-read is sufficient.
   **Question: confirm retention policy.**
8. **Performance budget.** What is the acceptable added latency for a 3000+ finding contract
   build? The design assumes the plan is cached and bounded; **question: set a budget** (for
   example < 300 ms added on the reference hardware).
9. **Version policy.** Confirm that any `rule_version`/`RULE_SET_VERSION`/`INDEX_RULE_VERSION`/
   `engine_version` difference must block automatic carry and only allow a labelled previous
   decision. **Question: confirm.**
10. **UI wording.** The owner should approve the Icelandic labels for "previous decision",
    "needs confirmation", "situation changed" and "not automatically carried" before 3C.

---

## Completion report

### 1. Phase + goal
Phase 3.0 — decision carry-over read-only audit and design. Goal: determine whether, where and
how a previous human decision can be carried into a new immutable run after a source change,
with correctness above coverage and no source change.

### 2. Files changed (only new documentation/evidence)
- `PHASE3_0_DESIGN.md` (this file).
- `snapshots/phase3_0/phase3_0_synthetic_counts.json` (counts only).
No source, test, i18n, schema, installer or existing doc file was edited.

### 3. Behaviour (none)
No runtime behaviour changed. No database, schema, review row, contract, PDF, assistant, UI,
bridge, Rust command, installer or installed data was touched.

### 4. Verified
- Q1 writers/columns and the `upsert_finding` no-review-write guarantee.
- Q2 every rule fingerprint in `ALL_RULES` and every listed visual producer, with code lines.
- Q3 evidence-local vs set-dependent classification and stored context availability.
- Q4 absence of a faithful provenance write path in the current schema/API.
- Q5 `previous_run=` creation, scan persistence, registry overwrite and edge cases.
- Q6 exact post-pipeline hook location and changed-branch gate.
- Q7 consumer impact, especially the default review list and PDF buckets.
- Q8 synthetic feasibility counts, including the crucial R-D1/R-E1 same-fingerprint,
  different-evidence negative.

### 5. Not verified
- No real drawings, real 44/116-sheet runs, installed GUI, installer or production database.
- The visual producers were not exercised end-to-end in the synthetic fixture; their
  fingerprints and context fields are read from code only.
- No automatic carry was implemented, so no carry write/confirmation path was exercised.
- The proposed 3A/3B/3C code does not exist; this is a design, not an implementation.
- Long-run performance (3000+ findings) is estimated, not measured.
- The actual Tauri/WebView2 UI, native Save As, PDF rendering and assistant were not exercised
  for this design (read-only audit only).

### 6. Engineering-claim audit
**None: read-only design.** No engineering conclusion, comparison, finding, coverage or
detection behaviour was changed or claimed. The synthetic experiment is feasibility evidence,
not detection accuracy.

### 7. Docs updated
None of the existing documents were edited. This file is the only new document. Phase 3C must
update `i18n.ts`, `localization_contract_test.mjs`, `PHASE1D_ACCEPTANCE.md` (successor note),
`CHANGELOG.md`, `TESTING.md`, `README.md`/`ARCHITECTURE.md` if needed, and `AGENTS.md` release
state.

### 8. Version / schema changes
None. `SCHEMA_VERSION` remains 18, `INDEX_RULE_VERSION` 2.9.19, `RULE_SET_VERSION` 3.14.0,
`CONTRACT_VERSION` 1.60.0, `REPORT_VERSION` 1.5.35. No migration was added or run.

### 9. Risks and open questions
See (D) and (E). The dominant risk is a wrongly carried rejection hiding a real issue; the
dominant open decision is confirmation-first vs auto-apply. The recommendation is
confirmation-first for 3A/3B and a separate owner authorization for any 3D auto-apply.

### 10. Confirmation of no production data, installer, commit, push
No production data, `%LOCALAPPDATA%\Teikningayfirferd`, MAIN/PILOT/USB artifact, installer,
schema migration or source file was opened for write or modified. No commit, push or tag was
made. The synthetic experiment used isolated `%TEMP%` databases with synthetic page descriptions
only.

**Final verdict: DESIGN COMPLETE — subject to the owner decision in (E) item 1 before 3C.**
