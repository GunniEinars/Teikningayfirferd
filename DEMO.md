# DEMO — Five-minute management demonstration (MAIN 0.7.2)

> **Status note (2026-11-17): this runbook is OUT OF DATE.** It was written for MAIN 0.7.2. The installed release is now
> **0.10.1** (`README.md` "Current state"). Navigation is Verkefni / Niðurstöður / Teikningayfirferð only in a release build,
> the interface can be switched to English, the local review needs no AI key, and the sidebar footer shows the local services
> (including OCR). Steps that mention the 0.7.2 version, the DeepSeek adapter or the 0.6.16 rollback must be re-verified
> against 0.10.1 before this runbook is used for a demonstration; it has not been re-run on 0.10.1.


A short, factual walkthrough of the **installed MAIN release** using the fresh
116-drawing project prepared for the demonstration. It shows what the product
establishes and what it deliberately does **not** claim.

- **Scope:** fresh local analysis; **no DeepSeek call** was made or is made in
  this walkthrough. A configured API key alone is not a transmission consent.
- **Read-only:** no finding is confirmed, no run is started/resumed/reset, and no
  historical project is changed. The only output is a PDF the operator exports.
- **Project:** `SLN21 — Heildaryfirferð 116 burðarvirkisteikninga`
  (`prj-d69dfa2c00464a72`, run `run-20261019-095222-4aa71031`).
- **Source:** the authoritative 116-PDF structural collection with content
  fingerprint `647d4c80aa868e7e6e5b1e5af6bcecaf51b5b9e237eada1b6e764949339f8bbc`.

Authoritative companions: [`README.md`](README.md), [`TESTING.md`](TESTING.md),
[`RELEASING.md`](RELEASING.md), and the Phase 23 handover.

---

## 1. Before the meeting

1. Confirm the installed release is **0.7.2** (Settings → About/Um).
2. Confirm the demonstration project is the first visible project and its status
   is **Lokið**. All 116 source PDFs must remain at
   `C:\Users\goe\TeikningayfirferdAcceptance\SLN21-Full-116-20261017\pdfs`.
3. Confirm no provider key is required and no live analysis is queued.
4. Historical projects remain in the registry; they are not deleted, renamed or
   reinterpreted. The demonstration profile shows the new project first.

## 2. Script (about five minutes)

### Step 1 — Project and source set

Open **Verkefni** and select **SLN21 — Heildaryfirferð 116
burðarvirkisteikninga**.

Say: *„Þetta er ný, heildstæð staðbundin greining á 116 burðarvirkisteikningum.
Verknúmer 21031. Engin teikning var send úr tölvunni.“*

Point at: **116 PDF · 116 blaðsíður**, project number **21031**, discipline
**Burðarvirki**, status **Lokið**.

### Step 2 — What the local engine established

Open **Niðurstöður**.

- **330 vistaðir samanburðir** on **14 distinct engineering subjects**.
- All **330 are closed, equal comparisons** in this run: 324 native
  dimension/measurement records plus 6 level/S2 records. Equality means the two
  recorded readings agree; it is **not** a statement that the design is free of
  errors.
- **38 inquiry findings** (20 conflicting marker targets, 18 missing/unresolved
  targets), all **unreviewed**. No engineer has approved them.
- **Truthful coverage:** computational run **completed**, engineering coverage
  **partial** — 151 open questions (reference resolution and dimensions that
  could not be individually resolved). Do not present this as 100% engineering
  coverage.

Say: *„Kerfið fullyrðir ekki að allt sé rétt. Það sýnir hvað var borið saman,
hvað er óleyst og hvað þarf að skoða.“*

### Step 3 — Drawing-set reference review

Scroll to **Teikningapakkinn**.

- **970** evaluated reference records, **79 review groups**, **354** referring
  locations.
- **14 target identifiers** are not present in the supplied package; they carry
  **69 referring locations** across **31 source drawings**.
- Other groups: identifier variants (7 targets), incomplete identifiers (4),
  target view not located (40 groups / 200 occurrences), source view not
  grounded (21 groups / 73 occurrences).

Say explicitly: *„Þetta er pakkaathugun. Það er ekki staðfesting á því að
teikningu vanti, og ekki staðfesting á hönnunarvillu. Teikningalisti eða
skilaskrá þarf til að túlka þetta.“*

Open one group: source drawing, PDF/file, page and printed reference are shown.
A target drawing opens **only** when it is actually present in the package; a
missing or ambiguous target shows source evidence only.

### Step 4 — Source evidence

Open a comparison and a reference group. Show the source/target panes and the
recorded page/bbox. Confirm the page numbers and drawing identifiers match the
PDFs.

### Step 4b — Review round trip

Scroll far down to **Athugasemdir**, open a finding, inspect it in
**Teikningayfirferð**, then click **Til baka í niðurstöður**. The Results page
must return to the same scroll position with the same finding highlighted, filter
and search text intact. Opening the next finding can continue immediately. This
is a local UI check; it does not write a review decision and does not contact a
provider.

### Step 5 — The two reports

In **Niðurstöður → Skýrsla**:

1. **Tegund skýrslu: Stjórnendayfirlit — Yfirlit greiningar**. Scope **Allar
   skráðar niðurstöður** (the default for a fresh run), template **Verkís**.
   Export and open: management overview, grouped subjects, inquiry categories,
   package summary, four source crops, limitations. About **6 pages**.
2. **Tegund skýrslu: Verkfræðileg greinargerð — Ítarleg**. Export and open:
   full inventory, reference-review groups with occurrences, detailed
   comparisons with raw/normalised values, units, basis/datum and source
   locations, AI/provenance section and open questions. About **260 pages** in
   this run; all 38 findings are included.

Both reports use the Verkís header (logo left, title centred, date right), the
Verkís footer, and **Bls. X af Y** on every page. No API key is required.

**Do not** describe the reports as engineer approval, safety assurance or
regulatory compliance. The disclaimer is on the first page and in the limitations
section.

### Step 6 — Persistence and no-key operation

Close the application and relaunch it from the normal Start-menu shortcut. The
project, results, review states and exported reports must still be available.
Confirm the DeepSeek panel is **configured but inactive**; the local workflow does
not depend on a key.

## 3. What to say about AI

- The full DeepSeek adapter and consent gate are installed.
- For this new project, **no live provider consent exists** and **no call was
  dispatched**. Live-provider status is **NOT VERIFIED**; do not claim otherwise.
- A future authorized test must be small, content-bound to the exact 116-source
  fingerprint, and must preserve the request ledger, model identifier, tokens and
  cost. This walkthrough does not perform it.

## 4. Do / Don't

- **Do** let the audience read the partial-coverage and limitation text.
- **Do** use the report's source evidence and page numbers.
- **Don't** click **Hefja heildargreiningu** during the meeting unless a fresh run
  is intended; it is not needed to demonstrate the prepared project.
- **Don't** mark findings confirmed merely to populate the management report; the
  export scope already includes unreviewed findings.
- **Don't** delete projects, clear orphan data or reset the queue.
- **Don't** present equality as proof that no design error exists.

## 5. Recovery

- If results look empty, confirm the new project is selected and **Niðurstöður**
  is open; the prepared run is `run-20261019-095222-4aa71031`.
- If a report has no findings, set scope to **Allar skráðar niðurstöður** (not
  confirmed-only) and export again.
- If a source PDF cannot open, verify the acceptance folder exists and matches the
  recorded fingerprint; do not relink to a different collection without a new
  analysis and a new consent review.
- If the application fails to launch, restore the verified 0.6.16 rollback
  installer and production backup recorded in the Phase 23 handover; do not
  attempt in-place database repair.
