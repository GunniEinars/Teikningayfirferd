# EV-2A — Chain-localised contradiction: is a large single-segment typo separable? (read-only shadow count)

**Why.** EV-1 measured where the engine catches planted errors:

| Error type | Result |
|---|---|
| Same-page duplicate extent (R-I1), small | caught 3/16 |
| R-J1 chain segment, error in (rounding allowance, 2 % of segment] | **4/4 caught** (114 of 138 real chains have such a window) |
| R-J1 segment error ≤ allowance | equal (by design) |
| R-J1 segment error ≥ 3 % (any realistic typo: digit swap, dropped digit) | **invisible**: the reading contradicts its own drawn span, becomes `ambiguous`, never reaches R-J1, never shown |
| R-J6 level change | 2/4 on the rank-fallback attribution; 0/4 strict (payload has no marker bbox) |
| Single-annotation "value contradicts geometry" signature | NOT separable (481 per 497 sheets; 5/18 planted) |

So the large-typo class is the product's biggest blind spot, and the single-annotation signature
failed because it is too common. This phase tests a MORE SPECIFIC, chain-localised signature
before anything is built:

> a qualified R-J1 geometry chain (value-free: line, two real terminations per member, one
> explicit scale, mm) in which **exactly one** member's printed value contradicts that member's own
> drawn span x scale (> 2 %), the other members agree with their geometry, and the **overall
> dimension agrees with the geometric sum of all members** (so the contradicted member's printed
> value is the odd one out, and its geometric length would restore the sum).

If this is rare on unmutated sheets and fires on planted large typos, a single advisory question
("this segment's printed value disagrees with the drawing and with the chain total") may be worth
building. If it is common on unmutated sheets, the product should not claim large-typo detection.

**Depends on:** EV-1C-F accepted (this entry accepted it). Reuse `snapshots/ev1/tools/*`.

**Allowed new files only:** `snapshots/ev1/tools/ev2a_chain_contradiction.py`, one unit test,
`snapshots/ev1/results_2a.json` (counts only), `docs/deepseek/reports/EV-2A.md`. No production
source, schema, flag or engine change. Rules as EV-1B/EV-1C: counts and class names only, never
print drawing text, numbers, titles, file names or identifier text; read-only on every database
except disposable mutated roots under `%TEMP%\kilo\ev2a\`; held-out excluded; no
network/provider/OCR; at most 8 mutations per run on different pages and identities.

## Steps

1. **Read the production chain code (read-only) and describe in the report, in your own words:**
   how a qualified R-J1 geometry chain is assembled (which persisted annotation fields group
   members onto one line; which statuses are eligible), and in particular **whether a chain can
   form at all when one member's status is `ambiguous`/contradicted**. This decides whether the
   signature is even expressible from the engine's own persisted rows. Use only persisted fields
   (`dimension_line`, `boundary0/1`, `span_pt`, `implied_mm_per_pt`, `declared_scale_denominator`,
   `scale_error`, `status`, `evidence_json.measurement_corroboration`, `candidate_selection`,
   `termination_json`, `view_key`, existing `dimension_chains` rows). Do not re-derive geometry
   from PDFs. If the signature is NOT expressible from persisted rows, say so and stop with
   BLOCKED-with-evidence (that is a valid, useful outcome).
2. **Unmutated shadow count (noise).** On the 10 unmutated native families, count chains (as
   defined by the engine's own grouping) that carry the full signature above, and the near-misses:
   (a) exactly one contradicted member but the overall does not match the geometric sum; (b) two or
   more contradicted members; (c) all members agree. Report per family: chains total, signature
   count, signature per 100 sheets, and the near-miss counts. State whether the signature is rare
   (say what you consider rare and why, e.g. a count a reviewer could read through).
3. **Planted large typos (recall).** Using the EV-1B/EV-1C-F pipeline unchanged (identity control,
   realised-delta guard, pixel-clean stratum, font source), plant on up to 8 R-J1 chain members
   (different pages/identities) the typo shapes a drafter really makes, each with the realised
   change asserted: `digit_swap` (transpose two adjacent digits), `dropped_digit`, `extra_zero`,
   `wrong_digit` (change one digit by +-1..3). Skip a shape when it produces a value inside 2 % of
   the original (record as `plan_rejected`). Report per shape: planted / clean / signature present
   in the mutated run / R-J1 caught (expected 0) / shown anywhere today. Expect tiny numbers; say so.
4. **Separation statement.** One plain paragraph: with the numbers from steps 2 and 3, does the
   chain-localised signature separate a planted typo from untouched sheets, yes/no/inconclusive,
   with the reason. Do not recommend building anything; the reviewer decides.
5. **Report** in the 10 headings; heading 3 carries the numeric answers; heading 9 states what a
   reviewer-facing question would look like in one sentence IF the signature separates (do not
   implement it).
6. **Tests** on synthetic data in `tmp_path`: signature positive; negatives (two contradicted,
   overall mismatch, all agree); the realised-delta guard for each typo shape; privacy scan of
   `results_2a.json`.

## Done when

`results_2a.json` and the report exist with counts only, step 1's expressibility answer is stated,
the noise count and planted recall are reported with the realised deltas asserted, and the
separation statement is written. Do not start EV-G1 follow-ups or any other entry.
