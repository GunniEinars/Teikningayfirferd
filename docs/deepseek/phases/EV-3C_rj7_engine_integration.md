# EV-3C — R-J7: a dimension chain member that contradicts its own drawing and the chain total (engine, through the existing rule/finding lifecycle)

**Owner decision (2026-11-13).** Build real value; do not hold the user-visible check behind the
held-out result. The held-out run (EV-3B) informs wording and the release decision; the owner's own
evidence rule stays: the output is an ADVISORY inquiry for a human, never a confirmed defect, and it
never says which value is correct.

**What the check finds (frozen definition, EV-3A).** In a qualified R-J1 geometry chain (value-free:
line, two real terminations per member, one explicit scale, millimetres), exactly one member's
printed value contradicts that member's own drawn length (more than the production admission
tolerance), every other member and the overall agree with their geometry, and the overall equals
the geometric sum. Gate on the contradicted member: `plausible_geometry_count = 1` and
`geometry_stable = true`. Extent: the value-free extension-line pair in `termination_json.ends`
(stored frame) for every row, selected boundaries only as a fallback.

Evidence so far (replay and EV-3A shadow, reviewer-verified): planted 3-100 % typos on chain members
that can show it, 10 of 12 (set-a 5/7, set-b 5/5; the two misses lose millimetre qualification on the
edited row); untouched sheets 0 signatures with the gate (2 without it, both selection ambiguity);
the untouched figure rests on about a dozen trials and the gate was chosen after seeing two cases;
about 2 % of readings are in scope; about 20 % of members fail the gate. Today the product cannot
show this class at all: a contradicted member is demoted to `ambiguous` before it can enter a chain.

**Depends on:** EV-3B reported (the module `dimension_chain_member.py` must stay byte-identical until
EV-3B has recorded its hashes; do not start before EV-3B is `AWAITING_REVIEW` or later).

## Scope

1. **New rule `R-J7`** (verified free), category `dimension_chain_member_contradiction`, severity
   `inquiry`, run from the ordinary full-review detect step in the same place and under the same
   adaptive-plan selection as R-J1/R-J6 (read how R-J1 and R-J6 are registered and mirror them:
   rule registry, `RULE_SET_VERSION`, coverage, completeness, plan). R-J1's output and counts must
   be IDENTICAL before and after (prove on the existing disposable roots).
2. **Reuse** the accepted `dimension_chain_member` module (EV-3A) for detection; you may extend it
   to carry the extra fields below (and only then bump `DIMENSION_CHAIN_MEMBER_VERSION` to 1.1.0 and
   re-run the EV-3A parity checks P2-P5 unchanged on the same roots: planted 10/12, untouched 2/0).
3. **Evidence payload** through the existing finding evidence/anchor structure (read how R-J1 and
   R-J6 store it; add nothing parallel): a page anchor with a BOUNDING BOX for the contradicted
   member's text, a bounding box for the overall's text, the member's drawn extent (the two
   extension lines) and the other members' text boxes; the member's printed value and its geometric
   length (mm), the overall printed value and the geometric sum (mm), the stored-frame orientation,
   the scale, the anchor source (`ends` or `selected`). R-J6's lack of a marker location is the
   lesson: every reading cited must be locatable in the viewer.
4. **Wording (Icelandic), advisory only.** The message states what was observed and asks a question;
   it never says which number is right and never says "error" or "defect". Draft one sentence in
   the report for the reviewer, for example: "Hlutmálið {x} mm á þessari mállínu stemmir ekki við
   teiknaða lengd hennar ({y} mm) en mál keðjunnar og heildarmálið stemma — vinsamlegast
   staðfestið mál." The reviewer approves the final text; use the existing Icelandic message
   conventions and `i18n` helper for rule text.
5. **Coverage truth.** Extend coverage with a block that counts what the check could NOT examine:
   chains examined; members skipped by the gate; members with no usable extension-line pair; chains
   whose overall is not corroborated; members whose reading lost millimetre qualification. Zero
   findings with a non-empty skipped block must not read as "clean". Mirror how R-J1/R-J6/R-J3
   coverage blocks are exposed to the contract.
6. **Idempotence and lifecycle.** A repeat detect inserts no duplicate finding; the finding id and
   an accepted/rejected review survive a re-detect and a re-index that does not change the claim; a
   changed claim (different member value or geometry) is a new finding and the old one is stale
   history (reuse the existing value-specific claim signature mechanism; read how R-J1/R-J6/R-I1 do
   it).
7. **Versions and registry.** Bump `RULE_SET_VERSION` (next minor), `CONTRACT_VERSION` and
   `COVERAGE_VERSION` only if their shape changes (additive block); no schema/migration, no
   `INDEX_RULE_VERSION` change (read-side, no re-index), no existing rule or comparator change. If
   the Phase 5H/5I registry test fails only because a tracked file's hash changed, use the existing
   logged re-baseline mechanism and record exactly what was re-baselined.
8. **Do not touch** the desktop UI, Rust, bridge command surface, PDFs or the assistant in this
   entry (EV-3D). Exception: if the contract change makes an existing contract test fail, fix only
   that test and say so.

## Acceptance (all required; report each with exact counts)

- **A1 Production-path planted proof.** Using the EV-1A in-place edit tool and the ordinary
  production pipeline (scan, extract, index, detect with the normal full-review profile, no OCR, no
  provider) on disposable copies of set-a and set-b: plant the 12 EV-2A/2B eligible typos; R-J7 emits
  10 findings (one per planted member) and the identity control run emits 0.
- **A2 Untouched.** On the 10 unmutated families: 0 R-J7 findings (2 `gated_out` recorded as
  coverage, not findings).
- **A3 R-J1 unchanged.** Production R-J1 result digests identical before and after on all existing
  roots.
- **A4 Evidence.** Every R-J7 finding resolves to two bounding boxes that lie on the cited page and
  contain the cited text (assert with the production viewer-anchor helper or the stored text bbox).
- **A5 Lifecycle.** Repeat detect: 0 duplicates. Accept a finding in review, re-detect: still
  accepted. Re-index: unchanged claim keeps the finding current.
- **A6 Tests.** Production-path tests with materialised PDFs (positive; two contradicted members;
  overall mismatch; all agree; unstable selection gated out; rotated-sheet stored frame; no ends
  pair fallback; value-independent extent); contract/coverage tests; Phase 5H/5I registry tests;
  neighbouring suites. Report counts.
- **A7 Documentation gate.** `README.md` limitation line, `ARCHITECTURE.md`, `TESTING.md`,
  `CHANGELOG.md`, and an `AGENTS.md` paragraph (at most 12 lines) stating: implemented in source,
  unreleased, not independently reviewed, advisory, scope about 2 % of readings, gate chosen after
  seeing two cases, untouched false-signature rate not shown, not a physical-instance or defect
  claim.

## Hard rules

Counts and class names only in any published output; never print drawing text, numbers, titles,
file names, identifier text or coordinates. No provider/OCR/network. No MAIN/PILOT/USB/installed
data. The held-out family stays untouched (EV-3B owns it). Do not commit, push, tag or build an
installer. STOP and report BLOCKED with exact numbers if A1 or A2 fails; do not loosen a tolerance
or the gate to make them pass.

## Done when

A1-A7 are reported with exact counts and pass (or BLOCKED with numbers), R-J7 is registered and
exposed through the existing contract, and documentation is current. Do not start EV-3D.
