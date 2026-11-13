# EV-3A — Production-code shadow of the chain-member contradiction check (read-side, inert, no finding)

**Why.** EV-2A..2D-F measured, on a read-only replay, a chain-localised signature: a qualified
R-J1 geometry chain in which exactly one member's printed value contradicts its own drawn span
(more than 2 %), every other member and the overall agree with their geometry and the overall equals
the geometric sum. With the value-free extension-line extent (`termination_json.ends`, stored
frame) and a stability gate on the contradicted member (`plausible_geometry_count = 1` and
`geometry_stable = true`):

| Measure (replay, reviewer-verified) | Result |
|---|---|
| Planted 3-100 % typos on chain members that could show it | 10 of 12 (set-a 5/7, set-b 5/5); the 2 misses lose millimetre qualification on the edited row |
| Untouched sheets (497 pages, 10 families) | 2 signatures without the gate, **0 with it** |
| Real denominator behind that 0 (reviewer count) | 760 contradicted readings, 481 pass the gate, only 202 of those have a usable ends extent, only **13 sit in a reconstructed chain**; so the 0 rests on about 13 trials (rule of three: the false-signature rate is not shown to be below about 20 % per such trial) |
| Gate cost (reviewer count) | 121 of 151 members of the 63 all-members-agree chains pass the gate; about 20 % of members can never be flagged. EV-2B's "110 targetable members" already had the gate applied, so "the gate costs no recall" is circular |
| Scope | the signature can only ever be seen on about 2 % of included readings |

That is enough to justify an INERT production implementation whose only purpose is to prove the
definition in production code against production data, never enough to show a user a question. The
replay is not the engine (145 reconstructed chains versus 138 production chains). The gate was
chosen after seeing the two untouched cases, so the untouched figure is tuned, not independent.

**This phase builds a shadow only.** No user-visible string, no finding, no persistence, no
pipeline wiring, no UI, contract, coverage, report or assistant change.

**Depends on:** EV-2D-F accepted (this entry). Reviewer decision 2026-11-13: build shadow-first.

**Allowed new/changed files only:**
- `bim_review_engine/bim_engine/dimension_chain_member.py` (new; pure read-side function; version
  constant `DIMENSION_CHAIN_MEMBER_VERSION = "1.0.0"` defined in this module, NOT in `constants.py`)
- `bim_review_engine/tools/chain_member_shadow.py` (new; DEV-only command-line wrapper, counts by
  default, optional `--detail-out PATH` private details; not imported by the bridge, desktop, Rust
  or any pipeline step)
- `bim_review_engine/tests/test_dimension_chain_member.py` (new)
- `snapshots/ev1/results_3a.json` (counts only) and `docs/deepseek/reports/EV-3A.md`
- documentation: a short EV-3A paragraph in `CHANGELOG.md`, `TESTING.md`, `ARCHITECTURE.md` and at
  most 10 lines in `AGENTS.md` (DOC-1 will slim AGENTS.md later)

No other source or test file may be modified (assert with `git diff --stat` in the report: only the
four documentation files are modified, everything else untracked-new). No schema, migration, index
rule, rule-set, contract, coverage, report, assistant or any existing version constant. No
provider/OCR/network. Held-out family excluded. Private artifacts under `%TEMP%\kilo\ev3a\` only.
Rules as before: counts and class names only; never print drawing text, numbers, titles, file names,
identifier text or coordinates, in probes either.

## Frozen definition (v1; do not tune after seeing results)

1. **Readings** are loaded with the same row-level conditions the production R-J1 code uses,
   EXCEPT that status is not restricted to `supported`: a row participates when it is a native
   linear dimension in millimetres with an explicit view scale, a resolved view assignment, a
   non-empty view key, a positive printed value and recorded boundaries. Read the production
   `dimension_chain` code first and REUSE its helpers (grouping, tolerances, contiguity, overall
   endpoint match, refusals) by import; copy nothing that can be imported. State in the report which
   helpers were reused and which conditions were widened.
2. **Extent.** A reading's extent is the value-free extent of its persisted
   `termination_json.ends` (exactly two `extension_line` entries, perpendicular within the
   production 0.6 pt tolerance in the stored frame: `termination_json.coordinate_orientation`
   first, the row orientation only as fallback), for EVERY row regardless of status, basis or
   value; the selected boundaries only when no usable ends pair exists. The printed value must not
   influence which extent is used.
3. **Signature.** One reconstructed chain; exactly one member whose own corroboration is
   `contradicted` (relative error above the production admission tolerance); every other member
   and the overall corroborated; the overall equals the geometric sum of the members within the
   production tolerances; the contradicted member's geometric length restores the sum.
4. **Gate** on the contradicted member: `candidate_selection.plausible_geometry_count = 1` and
   `candidate_selection.geometry_stable = true`. A signature that fails the gate is reported as
   `gated_out`, never as a candidate.
5. **Output record (pure data):** page uid, view key, orientation, scale, member annotation key,
   overall annotation key, member printed mm, member geometric mm, overall printed mm, geometric
   sum mm, the gate fields, the anchor source per member (`ends` / `selected`). No text is rendered.
6. **Known misses (document, do not fix):** members whose edited value loses millimetre or
   view/scale qualification; rows with no recorded stored frame (2,529 rows fall back to the row
   column); dimensions without two perpendicular extension lines; chains whose overall is not
   corroborated; the roughly 20 % of members that fail the gate.

## Steps

1. Read production `dimension_chain.py` (and what it imports) read-only. In the report list the
   helpers you reuse, the one place the reading condition is widened (status), and confirm the
   shadow never writes to the database or imports from the bridge/desktop/pipeline.
2. Implement the module as a pure function over an open read-only SQLite connection and a run id,
   returning the records plus a counts block (`chains_examined`, `signature`, `gated_out`,
   `contradicted_readings`, `gate_passing_contradicted`, `with_usable_ends`, `in_reconstructed_chain`,
   refusal reasons). Implement the wrapper tool.
3. **Parity gates (all must pass; if any fails, STOP and report BLOCKED with the exact numbers; do
   not adjust a tolerance, a gate or the signature):**
   - **P1 no change to existing behaviour.** `git diff --stat` shows no modified source or test file;
     run the production R-J1 detection on all existing disposable roots (the 10 unmutated families,
     the EV-2A/2B/2D plant roots) with the new module present and compare its outputs to the same
     run recorded before you started (record before, run after). Identical.
   - **P2 planted recall.** On the identity and mutated roots of the 16 plants: eligible 12, signature
     with the gate 10 (set-a 5 of 7, set-b 5 of 5); without the gate the same 10; the same 2 misses.
   - **P3 untouched noise.** On the 10 unmutated families (497 pages): signature without the gate 2,
     with the gate 0, `gated_out` 2; also report `contradicted_readings` (760), `gate_passing_contradicted`
     (481), `with_usable_ends` (202) and `in_reconstructed_chain` (13) and explain any difference
     from these reviewer counts.
   - **P4 determinism.** Two runs produce identical records and counts.
   - **P5 read-only.** The database files are byte-identical before and after (hash them).
4. Write `snapshots/ev1/results_3a.json` (counts only) and the report in the 10 headings; heading 3
   carries the P1-P5 table and the known-miss list. Heading 9 states the one-sentence question a
   reviewer would see IF this were ever exposed, and that it is NOT exposed.
5. Tests (`tmp_path`, production schema): the signature positive; negatives (two contradicted
   members, overall mismatch, all agree, one other member uncorroborated); the gate (a signature
   with two plausible lines is `gated_out`); extent from ends in the stored frame when the row
   orientation differs (rotated sheet); fallback to selected boundaries when no ends pair; independence
   from the printed value for the extent; read-only behaviour; privacy scan of `results_3a.json`.
6. Run the focused and neighbouring suites (`tests` for dimension chain, annotations, Phase 5H/5I
   registry tests) and report results. If a Phase 5H/5I registry test fails only because a new file
   exists, say so and STOP; do not rebaseline without the reviewer.

## Done when

The shadow exists and is inert, P1-P5 are reported with exact counts and all pass (or BLOCKED is
reported with numbers), tests pass, documentation paragraphs are in place, and nothing is wired.
Do not start any other entry; do not run the held-out family (a separate owner decision).
