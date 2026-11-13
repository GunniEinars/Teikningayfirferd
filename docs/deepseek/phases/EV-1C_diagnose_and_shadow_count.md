# EV-1C — Diagnose EV-1B's misses, engine-confirmed labels, contradiction shadow count

**Why.** EV-1B measured 0/10 cross-sheet recall. Three things are still unknown and they decide
what we build next:
1. For levels, properties and chain members the miss reason is a classifier FALLBACK label, not an
   engine diagnosis. We do not know why R-J6 / R-J1 did not fire.
2. `detectable_in_principle` was a census label. It ignores the engine's own gates (native project
   authority for R-J6, chain qualification for R-J1, scale agreement). The 10 clean-detectable plans
   may be optimistic.
3. The 17 admission misses are values that contradict their own drawn span/scale. A single-run
   "this printed value disagrees with the geometry" advisory question would only be useful if that
   signature is rare on unmutated sheets. Nobody has counted it.

**Depends on:** EV-1B accepted. Reuse `snapshots/ev1/tools/*` (import, do not copy-paste).

**Allowed new files only:** `snapshots/ev1/tools/ev1c_diagnose.py`, `ev1c_shadow_count.py`, one unit
test each, `snapshots/ev1/results_1c.json` (counts only), `docs/deepseek/reports/EV-1C.md`.
No production source change, no schema, no engine flag.

**Rules that matter most:** same as EV-1B. Counts and class names only; never print drawing text,
numbers, titles, file names or identifier text. Read-only on every database except the disposable
mutated roots. Held-out excluded. No network/provider/OCR. At most 8 mutations per run, different
pages and identities.

## Steps

1. **Engine-confirmed labelling.** For each of the 11 phase-strict detectable plans and the 39
   others, on the UNMUTATED disposable run record whether the engine actually completed a check
   that involves that identity: a persisted current comparison record, an R-J6 level check, an R-J1
   chain, or an R-I1 duplicate-extent check. Output per class: planned / census-detectable /
   engine-confirmed-detectable. If a plan is census-detectable but the engine never completed any
   check for it, label it `census_only` and exclude it from the recall denominator (report both
   numbers). This is the honest recall denominator.
2. **Specific diagnosis of misses.** For every phase-strict-detectable miss from EV-1B (and any new
   miss below), replace the fallback label with the engine's own persisted reason:
   - named level: re-run `detect_level_consistency` on the mutated database and record, per
     mutation, whether the page set was formed, whether rank alignment survived the change (a +100 mm
     change can reorder ranks), whether native project authority was present, and the check's own
     refusal/withheld reason as a bounded category;
   - chain member: which chain/rule (S-mark tagged chain vs R-J1 dimension chain), whether the chain
     still qualified after the change, and the annotation status/reason.
   Report a histogram of bounded categories. If a fallback label remains, say so and count it.
3. **Two new mutation classes, only where step 1 shows the engine completed a check unmutated:**
   - R-J1 segment: change one printed segment of a persisted R-J1 chain by an amount OUTSIDE the
     integer-mm rounding allowance and at least 3 % of the segment, and by a smaller amount inside
     the allowance (expected equal);
   - R-J6 level: change one GK level by 20 mm and by 100 mm (rank-preserving where possible; record
     if the order changed).
   Use the EV-1B pipeline unchanged (identity control, pixel-clean stratum, font-source, two
   magnitudes). Report recall with the engine-confirmed denominator. Expect small numbers; say so.
4. **Contradiction shadow count (read-only, no engine change).** On the UNMUTATED disposable runs,
   count dimension annotations that carry the "contradiction signature": a unique plausible
   dimension line with two real terminations, one explicit declared scale, mm unit established, and
   a printed value that differs from span x scale by more than the 2 % admission tolerance, while
   status is `ambiguous`/`observed`. Use only the engine's own persisted `evidence_json`/`reason`
   fields; do not re-derive geometry. Report per family: annotations total, ambiguous total,
   signature count, signature per 100 sheets, and — on the EV-1B mutated databases — how many of the
   18 outside-tolerance mutated annotations carry the signature (recall of the signature) and how
   many unmutated annotations carry it (its noise). State plainly whether the signature separates
   a typo from natural ambiguity, or not.
5. **Report** (10 headings; put the three questions above with their numeric answers under heading 3
   "Behaviour"; a short recommendation for EV-G1 under heading 9 marked evidence-backed / bet).
6. **Unit tests** on synthetic data in `tmp_path`: engine-confirmed labelling, a signature positive
   and a signature negative (value matches span), the privacy scan of both JSON outputs.

## Done when

`results_1c.json` and the report exist with counts only, every fallback miss label is either replaced
by an engine reason or explicitly counted as unexplained, and the shadow count answers whether the
signature is separable from natural ambiguity. Do not start EV-G1 or any other entry.
