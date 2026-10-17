# DEMO — Management demonstration runbook

A short, repeatable demonstration of the **currently installed** product for a
non-technical engineering manager. It shows what the tool does and, just as
importantly, what it deliberately does **not** claim.

- **No live DeepSeek call is made.** The demonstration replays an already
  completed analysis on the built-in synthetic project.
- **No finding is changed.** Nothing is marked engineer-confirmed; no run is
  started, resumed or reset.
- **Read-only for data.** The only output written is a PDF you choose to export.

Authoritative companions: [`README.md`](README.md),
[`PHASE9_FINAL_ACCEPTANCE_REPORT.md`](PHASE9_FINAL_ACCEPTANCE_REPORT.md) §K
(what was verified on the installed build), [`TESTING.md`](TESTING.md) §7.

---

## 1. Prerequisites

- Installed DEV **0.6.12** (Start-menu shortcut
  `…\Start Menu\Programs\Teikningayfirferð\Teikningayfirferð.lnk`).
- The synthetic project **`SYNTH-ACCEPT-061 (synthetic)`** present in the
  project list (it carries the completed run `run-20261012-233622-492c8157`).
- A screen large enough to show the app window; no network needed.

## 2. Division of responsibility (say this up front)

| Actor | Responsibility | What it is **not** |
|---|---|---|
| **DeepSeek** (vision model) | Reads *visual* drawing information — describes what is drawn, extracts candidate visual observations. | Not the authority on whether a discrepancy is real. |
| **The application** | Indexes the drawings, extracts native PDF text/geometry, and maps their relationships into a cross-drawing graph. | Not a CAD/geometry solver for arbitrary drawings. |
| **Engineering Skills** | Select specialized checks (e.g. dimension consistency, evidence validation) and route them to the relevant pages/pairs. | Not a catalogue of autonomous agents. |
| **Deterministic Python logic** | Validates and compares measurements (unit normalisation, same-element/same-direction matching, numeric delta). | Not a model; it does not "interpret" — it computes. |
| **Engineers** | Review the candidate findings and decide. | — |

> **Headline for management:** the app produces *evidence-backed candidate
> findings for human review*. It does **not** autonomously certify engineering
> correctness. Every machine finding is labelled *unreviewed* until a person
> reviews it.

## 3. Demonstration script (about 10 minutes)

### Step 1 — Open the installed application
1. Open **Start → Teikningayfirferð** (or the shortcut above). Point out that
   this is the installed product, not a developer build.
2. The app opens on **Verkefni (Projects)** with the last project selected.

### Step 2 — The drawing collection
3. In the project list, click **`SYNTH-ACCEPT-061 (synthetic)`**.
4. Show the collection summary: **6 PDF drawings**, folder, size, last analysis
   `Lokið (Completed)` — the cross-drawing relationship map is already built.

### Step 3 — The completed analysis
5. Click **Niðurstöður (Results)** in the left navigation.
6. Show the overview: **6 drawings · 30 findings** — **1 deterministic
   (rule-based)** and **29 visual** — **30 need review / 0 reviewed**. Say:
   *"Nothing is confirmed yet; these are candidates."*

### Step 4 — The identified discrepancy (7200 mm vs 7500 mm)
7. In the findings table, find row **`#8`** (it is sorted near the bottom; scroll
   down). It is tagged **`conflicting_dimension`**.
8. Point out the two drawing columns: **source `90001-ST-101-00001…`** and
   **related `90001-ST-101-00003…`**, and the text:
   *"GRID A-B is 7200 on …00001 but 7500 on …00003."*

### Step 5 — Evidence and drawing references
9. Click the row to open **Teikningayfirferð (Drawing review)**.
10. Show the side-by-side view: **left = source drawing**, **right = related
    drawing**, both rendered, with zoom controls.
11. Read the explanation: *the span "GRID A-B" measures 7200 on the plan and
    7500 on the section; difference 300 mm*; and the provenance line stating it
    comes from **deterministic comparison of the drawings' native text** (no
    interpretation is needed to read the numbers).
12. Point at the **"ÓVISSA / VANTAR GÖGN" (Uncertainty / missing data)** box:
    the comparison is mechanical, a difference is *not* proof of an error, and it
    does not say which value is correct. **This is the honesty guarantee.**

### Step 6 — Engineer-review safeguards
13. Return to **Niðurstöður** and point at the banner:
    *"Visual findings are mechanical inferences, not an expert's confirmation.
    Nothing is marked as a confirmed defect."*
14. Show the review-status column: every finding is **Óyfirfarið (Unreviewed)**.
    A finding only becomes *Confirmed* when a person accepts it.

### Step 7 — The PDF report
15. Stay in **Niðurstöður**, scroll to **Yfirferðarskýrsla (Review report)**.
16. Because nothing is human-confirmed yet, the **default scope is "confirmed
    findings"** and would produce an empty report. In the checkboxes, tick
    **"Óyfirfarnar niðurstöður (gervigreind eða vélræn)" (Unreviewed findings —
    AI-supported or deterministic)** so the candidates are included.
17. Click **Búa til yfirferðarskýrslu (Create review report)**; in the Windows
    **Save As** dialog choose a location and filename and save.
18. Open the saved PDF. It contains the finding `#8` (`conflicting_dimension`)
    with the 7200/7500 text, the **300 mm** delta, the source and target drawing
    numbers, the deterministic-source note, the uncertainty statement and
    embedded evidence images. It also states plainly that the report is a working
    document, **not** a formal engineering approval, certification or design
    statement.

## 4. What to say about scope and limits

- Detection is a **candidate generation** step; the demonstration does not claim
  it finds *all* discrepancies.
- The 7200/7500 case is a **synthetic** fixture; it demonstrates the *mechanism*,
  not production accuracy on real projects.
- One known provider limitation should be stated if asked: during the live
  qualification one deep-visual call on the section sheet was **truncated by the
  provider's output-token limit**, so that page's visual coverage is recorded
  `partial`. It was handled honestly (nothing was invented) and does not affect
  the 7200/7500 finding, which comes from native PDF text. See
  [`PHASE9_FINAL_ACCEPTANCE_REPORT.md`](PHASE9_FINAL_ACCEPTANCE_REPORT.md) §I.

## 5. Do / Don't

- **Do** let the audience read the uncertainty and disclaimer text.
- **Do** keep it read-only: navigate and (optionally) export a PDF.
- **Don't** click **Hefja heildargreiningu (Start full analysis)** — that would
  make a new (billable, provider) analysis run.
- **Don't** click **Fjarlægja úr forriti** or **Eyða verkefni og
  greiningargögnum**, and don't run **Hreinsa gömul verkefnagögn** — those change
  project registrations or delete analysis data. The demonstration is read-only.
- **Don't** mark any finding as confirmed; the demonstration shows the
  *unreviewed* state.
- **Don't** present the tool as approving drawings for construction.

## 6. Recovery

- If the results table looks empty, confirm the project selector (top bar) shows
  **`SYNTH-ACCEPT-061 (synthetic)`** and that **Niðurstöður** is selected.
- If the exported PDF has no findings, the report scope is still
  *confirmed-only*; tick **Óyfirfarnar niðurstöður (gervigreind eða vélræn)**
  (step 16) and regenerate.
- The 0.6.12 installed build has been verified to launch from the Start menu and
  to run the full walkthrough above; see [`PHASE10_REPORT.md`](PHASE10_REPORT.md)
  and [`PHASE9_FINAL_ACCEPTANCE_REPORT.md`](PHASE9_FINAL_ACCEPTANCE_REPORT.md) §K.
