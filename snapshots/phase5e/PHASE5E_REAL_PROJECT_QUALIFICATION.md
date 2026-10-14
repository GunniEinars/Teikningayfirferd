# Phase 5E — Controlled Real-Project Qualification Procedure

**Status: PROCEDURE ONLY. Not executed.** No confidential project drawing was
transmitted to DeepSeek, and no real-project accuracy is claimed in Phase 5E.

This procedure qualifies the application on a *limited* selection of genuine
engineering drawings. It is deliberately conservative and can be run in two
modes: **local-only** (no drawing leaves the machine) and **cloud-authorized**
(drawings may be sent to DeepSeek after explicit consent).

---

## 0. Non-negotiable authorization rules

1. **Local inspection ≠ cloud transmission.** Permission to open or inspect a
   drawing locally does **not** authorize uploading it to DeepSeek (or any other
   cloud provider). These are two separate decisions made by two different
   authorities.
2. **Data-owner authorization is required for cloud processing.** Before any
   drawing is transmitted, the owner of the drawings (client / data controller)
   must give explicit, documented permission for **these specific drawings** to
   be processed by DeepSeek. The application records this as the
   collection-specific cloud-authorization gate
   (`BIM_CLOUD_DRAWINGS_AUTHORIZED` / the UI consent), which is independent of
   the per-run `--authorize` opt-in.
3. **Fail closed.** If authorization is missing or unclear, run **local-only**.
4. **No silent alteration.** Findings and benchmark labels are recorded exactly
   as produced. A reviewer may add a verdict but the engine output is never
   edited to match a desired outcome.

---

## 1. Pilot scope (keep it small and bounded)

* Start with **one** drawing relationship, not the whole collection. A good
  first relationship is a **floor plan (Grunnmynd) and the wall elevations
  (Ásýnd veggja) it references by section markers** — it exercises identity,
  marker/reference detection and reciprocity.
* Suggested initial size: **6–12 sheets** (1–3 plans + the elevations/details
  they reference). Add sheets only after the first relationship is fully
  reviewed.
* Define the **known engineering relationships before running the tool**:
  which plan refers to which elevation, which section number should map to
  which view, and which repeated numbers are legitimately repeated. Record
  these in a written key that the tool never sees.

## 2. Ground-truth definition (independent, before execution)

Before analysis, an experienced engineer writes down, per sheet:

| Field | Example |
| --- | --- |
| Sheet number (title block) | `77031-TC-902-20000-1-10-A41` |
| Category / scale / revision | `Grunnmynd` · `1:50` · `T01` |
| Section markers on the sheet | `1→A43`, `2→A43`, `3→B41` |
| Known genuine discrepancy (if any) | marker `2` used twice for two views |
| Known-correct relationships (must not flag) | marker `4` repeats on two plans but points to the same elevation |

This key is the ground truth. It is stored separately from the engine database
and is **never** placed into any DeepSeek prompt.

## 3. Execution

### Mode A — Local-only (default if cloud authorization is absent)

1. Register the pilot folder as a project (no drawing is uploaded).
2. Run **Grunngreining** (deterministic `extract → index → detect`).
3. Export the findings (`review-contract` / `finding_candidates.json`).
4. **Do not** run Myndgreining / Ítarleg (the visual/DeepSeek pass).
5. Report the resulting capability limits explicitly (see §6).

### Mode B — Cloud-authorized (only with documented data-owner consent)

1. Record the collection-specific cloud authorization in the UI.
2. Set a **spending ceiling and request cap** before launching (e.g. `--max-cost
   2.0 --max-requests 16`). Never run unbounded.
3. Run the bounded visual pass, then re-export.

## 4. Independent engineering review

An experienced engineer (not the tool author and, ideally, not the person who
created the ground-truth key) reviews the exported findings **against the
drawings**, blind to the engine's severity/confidence labels where possible,
and records for every finding one of:

* **True** — a genuine discrepancy (quote the drawing evidence).
* **False positive** — not a real problem (record why).
* **Ambiguous** — needs more information (record what is missing).

The reviewer also performs a **manual sweep** of the pilot sheets to record
discrepancies the tool **missed** (false negatives) and sheets the tool did not
cover at all.

## 5. What must be recorded (per pilot)

* Actual engineering discrepancies found (true positives), with evidence.
* False-positive findings (count + each one's reason).
* Missed discrepancies discovered by the reviewer (count + each one).
* Ambiguous findings (count).
* Evidence quality: for each accepted finding, was the located evidence exact,
  approximate, sheet-only, or absent?
* Human-review workload: sheet count, finding count, time spent per finding.
* Incomplete drawing coverage: sheets/pages not processed, unreadable regions,
  failed tiles, unresolved references.

## 6. Local-only capability limits (must be reported honestly)

When cloud authorization is unavailable, the following cannot be evaluated and
**must be reported as not assessed**, never as passed:

* Visual dimension reading and dimensional-contradiction detection.
* Equivalent-unit comparison (e.g. `2000 mm` vs `2 m`).
* Datum-dependent elevation comparison.
* Section-identity comparison on a target sheet.
* Any model-assisted claim and its false-positive/false-negative behaviour.

The deterministic capabilities (drawing identity, duplicates, marker/target
conflicts, unresolved/malformed references, set-convention) **can** be evaluated
locally and are the only results reported for a local-only pilot.

## 7. Reporting rules

* Never generalise accuracy from the synthetic benchmark to real drawings.
* Never claim an improvement over manual review without a valid, same-scope
  comparison measured on the same drawings.
* Keep the ground-truth key, the exported findings, and the reviewer's verdicts
  as three separate, immutable artifacts so the audit trail cannot be rewritten.
