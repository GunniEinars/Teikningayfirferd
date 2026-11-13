# EV-2B — Targeted chain-member plants: does the signature fire when it can, and does a typo move its own geometry?

**Why (reviewer row-level check of EV-2A, identity row vs mutated row for all 8 plants).**
EV-2A reported "signature 1 of 8" and explained 2 misses as an unexplained "edit side effect". The
reviewer compared, per plant, the identity-run row and the mutated-run row (`status`,
`measurement_corroboration`, `view_scale_status`, `view_assignment`, `unit_status`,
`dimension_line`, `boundary0/1`, `span_pt`, `candidate_selection`) and the identity-run chain class:

| Fact (counts only) | Count |
|---|---:|
| Plants whose identity-run chain was `all_members_agree` (the only chains that can ever show the signature) | **4 of 8** |
| Plants whose chain already had another uncorroborated member, or an uncorroborated overall, or an unqualified member BEFORE mutation (targeting failures, not recall) | 4 of 8 |
| Of the 4 eligible plants: signature present | **1** |
| Of the 4 eligible plants: mutated row has a different extent (`boundary0/1`, `span_pt` changed) at the SAME text width | 2 |
| Of the 4 eligible plants: mutated row lost view/scale/unit qualification (`local_scale_agreement` -> `ambiguous_local`, unit `unresolved`) | 1 |
| Mutated rows whose geometry or qualification differs from the identity row, all 8 plants | 5 |

Two of the extent shifts happen with equal-length text (a digit swap and a one-digit change of a
two-digit value), so the cause is not text width. The identity control is clean at run level, so the
only difference between the identity row and the mutated row is the printed value. That means the
engine's view/scale qualification and extent selection depend on the printed value — the EV-1C
hypothesis, which EV-1C-F correctly withdrew for the 1 mm R-J1 plants because THOSE plants were
wrong, but which these larger plants support. EV-2A's phrase "edit side effect" is therefore
unsupported and is withdrawn here. EV-2A's "5 contradicted members sit in a reconstructed chain"
should read 3 (6 contradicted minus 3 outside a chain).

Also: EV-2A planted only magnitudes of about 25 % and larger. Nothing was planted between the 2 %
admission tolerance and about 25 %, which is where a middle-digit slip lives. "Large typos are not
detectable" is therefore NOT yet measured below about 25 %.

**Depends on:** EV-2A accepted. Reuse `snapshots/ev1/tools/*`.

**Allowed new/changed files only:** `snapshots/ev1/tools/ev2b_targeted_plants.py`, one unit test,
`snapshots/ev1/results_2b.json` (counts only), `docs/deepseek/reports/EV-2B.md`, and an appended
`## Correction (EV-2B)` section in `docs/deepseek/reports/EV-2A.md` (do not delete the original
text). Private artifacts only under `%TEMP%\kilo\ev2b\`. No production source, schema, flag or
engine change. Rules as EV-1B/EV-2A: counts and class names only, never print drawing text,
numbers, titles, file names or identifier text; report percentages only as buckets (`2-3 %`,
`3-10 %`, `10-100 %`, `> 100 %`), never as exact figures; read-only on every database except
disposable mutated roots; held-out excluded; no network/provider/OCR; at most 8 mutations per run
on different pages and identities, at most 2 runs.

## Steps

1. **Correction.** Append `## Correction (EV-2B)` to the EV-2A report withdrawing "edit side
   effect" for the lost-qualification cases, correcting "5" to 3, and restating the headline as
   "signature 1 of 4 eligible plants; 4 of 8 plants were targeting failures; 5 of 8 mutated rows
   changed geometry or qualification relative to their identity row".
2. **Targeting rule.** Plant only on a member of a reconstructed chain whose identity-run class is
   `all_members_agree`, whose own identity row is `supported`, `corroborated`, `geometry_stable`,
   with `plausible_geometry_count = 1`. Report, per native family, how many chains and members meet
   this rule (the population that can ever be targeted) and how many are `value_free`.
3. **Plant (reuse EV-2A/EV-1B pipeline: identity control, realised-delta guard, pixel-clean stratum).**
   Per run up to 8 plants, spread over the eligible chains; magnitudes defined against the member's
   own value, each asserted after planting: `mid` (>= 3 % and < 10 %, a middle-digit slip), `high`
   (10-100 %, a leading-digit slip or dropped digit), `swap` (adjacent transposition that changes
   the value by >= 3 %). Skip a plan whose realised change is inside 2 % (`plan_rejected`). Aim for
   4 `mid`, 2 `high`, 2 `swap` per run; say so if the eligible population does not allow it.
4. **Per plant, compare the identity row and the mutated row** (read-only, persisted fields only)
   and classify the drift: `none`, `extent_shifted` (`boundary0/1` or `span_pt` differs by more than
   0.01 pt), `qualification_lost` (`view_scale_status`, `view_assignment`, `unit_status` or
   `status` changed in a way that leaves it outside reconstruction), `both`. Record whether the text
   length is preserved. Also record the mutated row's corroboration, the signature (yes/no) and R-J1
   caught / shown anywhere. Report counts by magnitude bucket and by drift class, and the
   fraction of drifting plants whose text length was preserved.
5. **Untouched signatures (owner aid).** Write the locator (file name and bounding box) of the two
   unmutated set-b signature chains of EV-2A to a private file under `%TEMP%\kilo\ev2b\` ONLY, so
   the owner can look at them; the report says only that the file exists. Do not put locators or
   file names in the repo.
6. **Separation statement.** One paragraph: among eligible plants that did not drift, how often
   does the signature fire; how often does a typo drift out of the chain, by magnitude; does that
   mean the printed value influences chain membership upstream. Yes/no/inconclusive with the
   numbers. Do not recommend building anything.
7. **Report** in the 10 headings; heading 3 carries the per-magnitude table, the drift table and the
   population counts from step 2.
8. **Tests** on synthetic data in `tmp_path`: targeting rule accepts all_members_agree and rejects
   the other classes; drift classifier (none / extent shifted / qualification lost / both);
   realised-delta guard per magnitude bucket; privacy scan of `results_2b.json` (no exact
   percentages, no numeric-only strings).

## Done when

`results_2b.json` and the report exist with counts and buckets only, the EV-2A correction is
appended, population/targeting counts exist, per-plant drift is classified from persisted rows, the
separation statement is written, and the private locator file exists. Do not start any other entry.
