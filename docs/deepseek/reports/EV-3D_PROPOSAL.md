# EV-3D proposal — R-J7 detect-cost correction (not implemented)

EV-3D stopped at its own cost gate: R-J7 added 27–92 % to detect time on the
three measured sets, above the 10 % limit in
`phases/EV-3D_rj7_surface_and_native_acceptance.md` step 8. No optimisation was
attempted in EV-3D.

## Measurement (counts only)

Median of three fresh-copy detect runs per condition. Two independent orders
were measured so a warm OS cache cannot explain the direction.

| Set | Pages | Without R-J7 | With R-J7 | Delta | Delta % |
|---|---:|---:|---:|---:|---:|
| set-a | 116 | 2.987 s | 4.566 s | +1.579 s | +53 % |
| set-b | 44 | 1.398 s | 2.681 s | +1.283 s | +92 % |
| WCU | 49 | 0.833 s | 1.056 s | +0.223 s | +27 % |

First-order measurement (without first, then with) gave +78 %, +58 % and +56 %
respectively. `set-b`'s recorded source root was absent, so its baseline is
likely faster than a real run and its delta is a lower bound. All runs completed;
R-J7 evaluations were present only in the "with" condition
(set-a 117, set-b 45, WCU 50).

## Likely cause (not yet proven by profiling)

Both the adaptive planner (`candidate_pages`) and the rule evaluation call
`reconstruct_chain_member_chains`, so the same per-page chain reconstruction is
paid twice in an ordinary enabled pass. The rule also reconstructs all chains
before evaluating whether a page is in scope.

## Candidate fixes (for a separately authorized slice)

1. Reuse the plan-time reconstruction inside the rule evaluation (or persist a
   per-run, read-only reconstruction digest for the same detection pass) so the
   work is done once.
2. Scope reconstruction to pages selected by the plan where the evidence shape
   is possible, then re-add from evidence only when a signature is found, with
   the same fail-closed re-add rule.
3. Profile before changing anything; the gate must remain the same and no R-J7
   detection threshold may be weakened to recover time.

Do not implement these in EV-3D. Do not begin a later slice automatically.
