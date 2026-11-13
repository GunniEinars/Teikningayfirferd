# EV-2C — Can a typo'd chain member be placed back in its chain from persisted evidence? (read-only)

**Why (reviewer's independent recomputation of EV-2B, identical to DeepSeek's states).**
EV-2B: among targeted plants the signature fires 4 of 4 when the member does not drift and 0 of 4
when it drifts out of its chain. The drift is not spread evenly. Combining EV-2A and EV-2B
(counts only):

| Family | Plants | Member kept its extent and qualification | Moved extent or lost qualification |
|---|---:|---:|---:|
| set-a | 9 | 7 | 2 |
| set-b | 7 | 0 | 7 |

In set-b the mutated member's boundaries moved OUTWARD on both sides by a similar small amount
(about 3-4 pt each side, i.e. the span grew by about 7 pt) in every extent-shift plant that was
re-read by the reviewer, at unchanged text length, with `plausible_geometry_count = 1` before and
after. That looks like the engine choosing between two ANCHOR conventions for the same dimension
(for example extension-line positions versus terminator tips) and letting the printed value decide
which one: the convention that reproduces the printed value within 2 % wins; when a typo matches
neither, a default is taken, the member's boundaries no longer touch its neighbours' boundaries,
and the chain breaks. This is a hypothesis; EV-2C tests it with persisted data only.

If the alternative extent IS persisted (CR18 added `candidate_selection` with plausible extents and
the value-preferred/selected boundaries), a read-only reconstruction could place the typo'd member
by contiguity with its neighbours instead of by its printed value. That would remove the main limit
found in EV-2A/2B. If it is NOT persisted, that is a valid result (BLOCKED-with-evidence: the
production extractor would have to persist it first).

**Depends on:** EV-2B reviewed (this entry). Reuse `snapshots/ev1/tools/*` and the existing private
roots under `%TEMP%\kilo\ev2a\` and `%TEMP%\kilo\ev2b\` (mutated and identity databases): no
re-planting is needed. If a root is missing, re-create only that batch with the EV-2B planner.

**Allowed new/changed files only:** `snapshots/ev1/tools/ev2c_recover_drift.py`, one unit test,
`snapshots/ev1/results_2c.json` (counts and buckets only), `docs/deepseek/reports/EV-2C.md`.
Private artifacts only under `%TEMP%\kilo\ev2c\`. No production source, schema, flag or engine
change. Rules as EV-2A/2B: counts and class names only, never print drawing text, numbers, titles,
file names or identifier text; geometry shifts only as buckets (`< 1 pt`, `1-5 pt`, `> 5 pt`);
percentages only as buckets; read-only on every database; held-out excluded; no
network/provider/OCR.

## Steps

1. **Is an alternative extent persisted?** Read, in your own words, which fields the production
   annotation code writes under `evidence_json.candidate_selection` (and any other persisted place
   that holds more than one plausible extent/anchor set per dimension: `termination_json`,
   `candidate_selection.plausible_*`, `boundaries`, anchors). State, for the 16 EV-2A/EV-2B plants
   plus all unmutated rows of set-a and set-b, how many rows persist MORE THAN ONE plausible extent
   or anchor set (counts). If no row does, say so and stop with BLOCKED-with-evidence.
2. **Test the hypothesis on the drifted plants.** For each plant whose mutated row moved its extent
   (EV-2A and EV-2B, identity-run class `all_members_agree`), report: does the identity row's
   selected extent appear among the mutated row's persisted alternatives (yes/no), is the shift the
   same on both sides (bucket), and is it the same direction on both sides (outward/inward).
   Report separately the plants that lost qualification (they are not extent shifts).
3. **Contiguity-based placement (read-only reconstruction).** Extend the EV-2A reconstruction so
   that a contradicted member with persisted alternatives is placed by choosing the alternative
   extent that makes it contiguous with its chain neighbours (within the tolerances the production
   chain code already uses) and that puts the chain's first and last boundaries on the overall's
   endpoints. Accept only when EXACTLY ONE alternative qualifies; otherwise leave the member out
   and count `ambiguous_alternative`. The printed value must not be used to choose the alternative.
4. **Re-measure.**
   a. Planted recall on the 16 plants: the signature count with and without contiguity placement,
      restricted to plants whose identity-run class was `all_members_agree` (state the
      denominator), per family.
   b. Noise on the 10 unmutated native families (497 pages): signature count and per 100 sheets
      with and without contiguity placement, and with the extra gate
      `plausible_geometry_count = 1` and `geometry_stable = true` on the contradicted member. Say
      how many of the two unmutated set-b signatures survive each gate (counts only).
   c. How many unmutated contradicted rows are newly placed into a chain by contiguity, and what
      their chain class becomes (counts by class). This is the false-positive pressure of step 3.
5. **Separation statement.** One paragraph: with the numbers from step 4, per family and combined,
   is the signature separable from untouched sheets yes/no/inconclusive, and what is the largest
   defensible claim in one sentence a reviewer could print. Include the targetable fraction: how
   many of the included readings per family belong to chains that can show the signature (from
   EV-2B's population). Do not recommend building anything.
6. **Report** in the 10 headings; heading 3 carries the step-1 persistence counts, the step-2
   hypothesis result, the step-4 tables and the separation paragraph.
7. **Tests** on synthetic data in `tmp_path`: placement chooses the unique contiguous alternative;
   refuses with two qualifying alternatives and with none; never reads the printed value for the
   choice (assert by changing the value and getting the same placement); gate behaviour;
   privacy scan of `results_2c.json`.

## Done when

`results_2c.json` and the report exist with counts and buckets only; the persisted-alternative
answer, the hypothesis result, both recall and noise figures (with and without placement and gate)
and the separation paragraph are present. Do not start any other entry.
