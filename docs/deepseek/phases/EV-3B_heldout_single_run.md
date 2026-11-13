# EV-3B — One untuned run of the frozen chain-member definition on the held-out family

**Status rule.** This phase is explicitly authorised by the owner (OWNER-3) to use the held-out
family `case-USK23080234` ONCE. It may not be released without that authorisation. This is the
only phase in the EV track that may index, open or count the held-out family.

**Why.** The gate in the frozen definition (`plausible_geometry_count = 1`, `geometry_stable = true`)
was chosen after seeing the two untouched signatures, so the 0 untouched false signatures is a tuned
figure. EV-3A proved the production-code shadow reproduces the replay (planted 10 of 12, untouched
2 without the gate and 0 with it). The held-out run is the only untuned noise test left. It may
show few or no trials (a family with no dimension chains cannot exercise the check); the phase must
say so instead of presenting an empty result as validation.

**Depends on:** EV-3A accepted and OWNER-3 authorisation recorded in `QUEUE.md`.

**Allowed new/changed files only:** `snapshots/ev1/results_3b.json` (counts only) and
`docs/deepseek/reports/EV-3B.md`. No source, tool, test, schema, flag or documentation change. The
shadow module and wrapper are used exactly as accepted in EV-3A; **if you find a defect in them,
STOP and report it; do not edit them and do not re-run** (a re-run after a code change is no longer
untuned). Private artifacts only under `%TEMP%\kilo\ev3b\`. Counts and class names only; never print
drawing text, numbers, titles, file names, identifier text or coordinates, in probes either.
Never open or modify the source drawing folder: copy first. No network/provider/OCR. No MAIN, PILOT,
USB or installed data.

## Steps

1. **Freeze evidence.** Before touching the held-out family, record in the report the SHA-256 of
   `bim_review_engine/bim_engine/dimension_chain_member.py`,
   `bim_review_engine/tools/chain_member_shadow.py` and the production
   `bim_review_engine/bim_engine/dimension_chain.py` and `dimension_annotations.py`, and state the
   frozen definition (gate, signature clauses, ends anchor, tolerances) by reference to the EV-3A
   report. Record the same hashes again at the end; they must be identical.
2. **Index exactly as EV-0A did** (the production pipeline, native, no OCR, no provider; same CLI
   profile and flags as `snapshots/ev0` used for the other families), from a COPY of the PDFs in
   `%TEMP%\kilo\ev3b\heldout\src\` into `%TEMP%\kilo\ev3b\heldout\data\`. Record page count, native
   versus raster pages, annotation count, index wall time and run status. If indexing fails, record
   the error class and stop; report the result as `NOT EVALUABLE`, not as a pass.
3. **Run the shadow once** with the accepted wrapper (counts only; `--detail-out` under
   `%TEMP%\kilo\ev3b\` if any signature exists, never opened by you). Report the full counts block:
   readings included, chains examined, all-members-agree chains, contradicted readings,
   gate-passing contradicted readings, with usable ends, in a reconstructed chain, signature
   without the gate, `gated_out`, signature with the gate, plus excluded-reading classes.
4. **State the denominator plainly.** If the number of gate-passing contradicted readings that sit
   in a reconstructed chain is below 10, write "the held-out family exercises the check on N
   trials; this is NOT a validation of the false-signature rate" and give the rule-of-three upper
   bound (3 / N). If it is 10 or more, give the same bound. Also report, for context only, the
   number of chains the production R-J1 rule completes on this family.
5. **If a signature with the gate exists:** write only its count; the private detail file stays
   unopened. Say that a human must adjudicate it (the owner can open the file); do NOT classify it
   as a typo or a defect.
6. **Report** in the 10 headings; heading 3 carries the counts and the denominator statement;
   heading 9 states what the result tells the integration entries (EV-3C/EV-3D): how much weight
   the untuned false-signature figure deserves (denominator), and whether any gated signature needs
   human adjudication before release. The result INFORMS wording and release; it does NOT gate
   building the user-visible check (the owner decided on 2026-11-13 to build it for real value and
   to govern shipping by this result and the owner's own release decision). A `NOT EVALUABLE`
   result is reported as such and does not contradict the build. Verdict `PASS`,
   `PASS WITH DEFECTS`, `NOT EVALUABLE` or `BLOCKED`.

## Done when

`results_3b.json` and the report exist with counts only, the before/after hashes are identical,
the denominator statement is present, and nothing was edited or re-run. Do not start any other
entry. Do not delete the private root.
