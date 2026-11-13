# Teikningayfirferð — áætlun um raunverulegt verkfræðilegt gildi (2026-11-12)

Þetta skjal kemur **á eftir** `TEIKNINGAYFIRFERD_PRODUCT_IMPROVEMENT_ROADMAP.md` og tekur við forgangsröðuninni. Það er áætlun, ekki framkvæmd. Merkingar: **[V]** staðfest í kóða/gögnum af arkitekt, **[D]** haft eftir AGENTS.md/skjölum (ekki endurkeyrt), **[Á]** ályktun.

## 1. Hreinskilin upphafsstaða

- Forritið er í dag áreiðanlegt **skjalagæðatól** (vantar teikningar, gallaðar tilvísanir, tvíteknar sendingar, verkefnisnúmer sem passa ekki) auk nokkurra reikni-/samræmisathugana innan blaðs (R-J1, R-I1, R-J2) og varfærinnar yfirferðarvinnustöðvar. [D]
- Það er **ekki enn sannað** að það finni verkfræðileg ósamræmi þvert á teikningar. Raungögn: ~3.000 prentuð mál → 18 samanburðarfærslur = 10 ólík gildi, öll jöfn (44 blöð); 3.279 athugasemdir → 24 færslur (116 blöð), 301 af 304 tengdum blaðapörum án viðfangs. Raunveruleg „ólík gildi“ eru tvö (R-J6 −20 mm, R-I1 80 vs 140 mm) og enginn maður hefur dæmt þau. [D]
- „0 ólíkt“ getur þýtt hreinar teikningar **eða** blinda vél. Enginn hefur mælt hvort. Enginn tæknimaður hefur notað forritið (G5/PILOT-6H bíða). [D]
- Sá hluti sem hefur skilað raunverulegu gildi byggir á **prentuðu auðkenni** (merki, töflur, kótar, eiginleikayfirlýsingar, tilvísanir). Sá hluti sem álykar viðfang úr rúmfræði hefur ekki skilað. [D/Á]

## 2. Hvað er „gildi“? (mælanlegt, án kostnaðar)

Allt sem er byggt héðan af er dæmt af þessum þremur tölum, ekki af fjölda reglna:

1. **Endurheimt gróðursettra villna** (recall): af einstaka-gildis-villum sem við setjum viljandi inn og *gætu í grundvallaratriðum fundist* (annað tilvik sama auðkennis er til annars staðar í pakkanum), hve mörgum skilar forritið til tæknimannsins — flokkað eftir tegund (merkt eining, kóti, eiginleiki, tafla, keðja, ómerkt).
2. **Blindni**: hlutfall gróðursettra villna sem eru *ófinnanlegar í grundvallaratriðum* (ekkert hliðstætt tilvik eða ekki dregið út). Ef blindnin er mikil er varan pakkagæðatól, ekki víddaprófari, og við segjum það.
3. **Hávaði**: ný, óútskýrð atriði á 100 blöð í óbreyttu safni (síðar: samþykkishlutfall tæknimanns).

## 3. Varan sem ég myndi byggja (stoðir)

| # | Stoð | Hvað | Staða | Flokkur |
|---|---|---|---|---|
| P1 | Pakkaheilleiki | teikningaskrá ↔ raunveruleg blöð; útgáfur/breytingatafla ↔ titilreitur; tilvísanir; tvíteknar sendingar | tilvísanir/auðkenni/tvíteknar til; **skrá-athugun vantar** [V] | byggt á prentuðu auðkenni |
| P2 | Töflur og eiginleikar | skráð merki ↔ teikning (til, R-J3/J4); eiginleikayfirlýsingar (steypuflokkur, stálgæði, EI/REI, þekja, einangrun) þvert á blöð; nefndir kótar | að hluta (CR3, R-J6) — **ekki kerfisbundið** [D] | byggt á prentuðu auðkenni — **mest sannað** |
| P3 | Innan-blaðs reikningur | keðjur, tvíteknar mál, undirstöður | til, öll samræmd [D] | viðhalda, ekki stækka |
| P4 | Breytingastýring | sama teikning, tvær útgáfur: hvað breyttist; breyting án skýs/færslu; ský án breytingar | **til sem hluti** (CORE 3B, `duplicate_submission.py`) — ekki almennt | veðmál: krefst fyrri útgáfa í vinnuflæði eiganda |
| P5 | Staðfest tengsl | tæknimaður fullyrðir einu sinni „þetta tvennt er sama atriði“; vélin ber saman gildi alls staðar eftir það; úttak er **spurning, ekki athugasemd** | ekki til (Áfangi 5 í roadmap) | veðmál |
| P6 | Gervigreind sem tillögugjafi | leggur til tengsl í P5; vélin sannreynir tölur; maður staðfestir | ósannað, tilraunir neikvæðar [D] | veðmál, síðast |
| P7 | Vinnuflæði og pakkayfirlit | forgangsröðuð biðröð, „hvað var ekki skoðað“ yfirlit á pakka, skýr aðskilnaður sannaðs og óstaðfests | vinnustöð til (Áfangar 1–3); pakkayfirlit ekki | stöðugt |

Þumalputtaregla: **stoðir með „byggt á prentuðu auðkenni“ fá forgang. Veðmál bíða mælingar.**

## 4. Reglur sem breytast ekki

- Sönnunarreglan í AGENTS.md stendur: engin samsvörun án geymdrar heimildar; aldrei að lækka höfnun í athugasemd til að fá fleiri niðurstöður; sama gildi/gerð/tilvísun er aldrei sama eining. [D]
- Veik tengsl verða **spurning til yfirferðarmanns** („sama atriði? gildi ólík“), ekki athugasemd. Spurning verður að athugasemd aðeins eftir að maður staðfestir tengslin (P5-geymslan). Áður en nýr „frambjóðendaflokkur“ er búinn til skal kanna hvort V2 *open questions* geti borið þetta (þær hafa nú enga lokaleið manns). Engin ný samhliða leiðsla (AGENTS.md).
- **Ákvörðun D1 (eigandi, síðar):** ætti veik tengsl yfirleitt að birtast sem spurningar? Hún er lögð fram með tölum úr *read-only* skuggatalningu (Áfangi 8), ekki fyrr. Ekkert í Áföngum 0–7 krefst D1.
- Haldið utan: `case-USK23080234` er yfirlýst *held-out* og er aðeins notað í lokahliðið. [D]

## 5. Áfangaröð

| Áfangi | Efni | Tegund | Stærð fyrir DeepSeek | Hlið |
|---|---|---|---|---|
| 0 | **Birgða- og auðkennisúttekt** (read-only): hvaða raunsöfn eru á diski; hvaða prentuð auðkenni koma fyrir á ≥2 blöðum, eftir flokki | mæling | 1 lota, ekkert í framleiðslukóða | G0 |
| 1 | **Skemmdarprófun (mutation oracle)** á afritum: gróðursetja einstaka-gildis villur, mæla endurheimt/blindni/hávaða eftir flokki | mæling | 1–2 lotur, tól undir `snapshots/` | **G1: velur næstu stoð** |
| 2 | Eigandi: (a) heimila commit-punkt, (b) dæma R-J6 −20 mm, R-I1 80/140 og 4 verkefnisnúmer-athugasemdir, (c) nefna *eitt* þekkt missi úr raunverkefni, (d) staðfesta að fyrri útgáfur teikninga séu til í vinnuflæðinu | eigandi | — | — |
| 3 | 3C-2 **lokið og samþykkt** (orðalag, merki, sía „Fyrri ákvörðun“; 5/5 native skref, 0 villur); **3C-3 (magnsamþykki) á bið** | frágangur | — | — |
| 4 | P2: eiginleikayfirlýsingar og töflur kerfisbundið (aðeins ef G1 sýnir að þetta er stærsta endurheimtargat) | eiginleiki | 3–4 lotur | G1 |
| 5 | P1: teikningaskrá ↔ blöð (aðeins ef Áfangi 0 finnur skrá í raunsafni) | eiginleiki | 2 lotur | G0 |
| 6 | P4: breytingastýring útgáfa á milli (aðeins ef eigandi staðfestir fyrri útgáfur) | eiginleiki | 3 lotur | Áfangi 2d |
| 7 | P5: `reviewer_assertions` geymsla (Áfangi 5 í roadmap) | eiginleiki | 3 lotur | G1 |
| 8 | **Skuggatalning** veikra tengsla (read-only) → ákvörðun D1 | mæling | 1 lota | G1 |
| 9 | Tilraun með tæknimanni á PILOT-byggingu (krefst leyfis og einangraðs Windows-umhverfis) | eigandi | — | G1 + 1 eiginleiki |
| 10 | P6 gervigreind sem tillögugjafi (AI-2/AI-3 í roadmap) | veðmál | — | aðeins ef 8 og 9 réttlæta |

Ekki eru skrifaðar skipanir fyrir Áfanga 4–10 fyrr en G0/G1 liggja fyrir; þær þyrftu að verða getgátur.

## 6. Hvað ég vil að þú gerir (eigandi)

1. Heimila commit-punkt áður en vélarvinna heldur áfram (vinnutréð er stórt; AGENTS.md segir ekki safna upp). Ég geri það ekki án þíns leyfis.
2. Dæma þrjú raunúttök sem til eru: R-J6 `13-09` vs `13-07` (GK +40,27 vs +40,25), R-I1 80 vs 140 mm við C50.344, og fjögur verkefnisnúmer (03076 vs 17184 á C50.001/.101/.102/.103). Þetta er ókeypis sannleiksgrunnur.
3. Nefna eitt raunverulegt dæmi þar sem forritið missti villu sem þú þekkir (verkefni og blöð).
4. Segja hvort fyrri útgáfur teikninga séu til í þínu vinnuflæði (ræður P4).

---

> **Athugið (2026-11-12):** keyranlegar útgáfur þessara skipana eru nú í `docs/deepseek/` (`WORKFLOW.md`, `QUEUE.md`, `phases/EV-0A…EV-1B`), skipt í fjóra áfanga (EV-0A, EV-0B, EV-1A, EV-1B) og með persónuverndarreglu (aðeins tölur til DeepSeek). **Þær skrár gilda; textinn í köflum 7 og 8 hér að neðan er aðeins söguleg frumdrög.**

## 7. SKIPUN — ÁFANGI 0: Birgða- og auðkennisúttekt (read-only)

```text
PHASE 0 — Inventory and printed-identity census (READ-ONLY, no production change)

You are the implementation agent for "Teikningayfirferð" (Tauri 2 + TS UI in desktop/, frozen
Python engine in bim_review_engine/bim_engine/, SQLite schema v18). Repo root:
C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða. Big docs (AGENTS.md,
ARCHITECTURE.md, CHANGELOG.md) are 300+ KB: Grep + targeted Read only.

HARD RULES
1. NO production source, test, i18n, schema, version or existing-doc change. You may create:
   tools under snapshots/phase0/tools/, counts-only evidence under snapshots/phase0/, and ONE
   report PHASE0_CENSUS.md at repo root.
2. Never open/modify %LOCALAPPDATA%\Teikningayfirferd or any installed DB. Work on
   disposable copies in %TEMP%\kilo\phase0\. Drawings are read-only inputs and are never
   uploaded, committed or quoted; the report contains counts, identifiers' CLASSES and
   family codes (e.g. "case-USK23070155"), never drawing content, client names or paths
   beyond the family folder name.
3. The declared held-out family case-USK23080234 is EXCLUDED: do not index, open or count it.
4. No network access, no provider, no OCR (native-only), no installer, commit or push. Do not
   start Phase 1.
5. If a path or symbol named here does not exist, STOP that item and report; do not invent.

PART A — INVENTORY. Locate every real drawing set actually present on disk. Start from the
availability table in docs/TEIKNINGAYFIRFERD_PRODUCT_IMPROVEMENT_ROADMAP.md Part 7 (SET-A,
SET-B, SET-C), the preserved corpus C:\Users\goe\Build\drawing-corpus\generalization-1
(19 families; read its manifests), and C:\Users\goe\Build\_teikningayfirferd_benchmarks\
(WCU etc.). For each set report: present yes/no (verify the files exist and count them),
number of PDFs and pages, discipline mix (from existing manifests or a cheap native text
heuristic), native vs raster pages, whether a drawing register/teikningaskrá page exists
(look for a page whose text is a table of drawing numbers + titles), and whether several
issues/revisions of the same drawing exist (use the engine's own duplicate-submission and
revision identity data once indexed). SET-B was previously reported ABSENT: confirm or
correct with evidence.

PART B — INDEX (read-only on copies). For every present, non-held-out family/set run the
PRODUCTION pipeline natively into an isolated data root under %TEMP%\kilo\phase0\<family>\
(use the same CLI/bridge entry used by tests and by snapshots/phase1v or
snapshots/generalization_* tools; find it by Grep, do not write a new indexer). Native only:
no OCR flags, no provider. Record wall time per family. If a family fails to index, record
the error class and continue.

PART C — IDENTITY CENSUS. Write snapshots/phase0/tools/identity_census.py that READS the
resulting SQLite DBs with read-only URI connections (mode=ro) and counts, per family, how
many distinct printed identities occur on >= 2 distinct sheets, per class:
  1. element marks (explicit printed marks such as U1, K1, S1; use the same tables the
     engine already uses: dimension_annotations subject fields, tagged chains, markers);
  2. schedule / table marks (door/window schedules, column/foundation type tables; use
     opening_schedule and foundation_pads outputs where present);
  3. named levels (kótar with a printed label, e.g. GK +40.27; use level_consistency inputs);
  4. printed property statements (concrete class like C30/37, steel grade, fire rating
     EI/REI, concrete cover, insulation thickness): implement a SMALL, explicit regex
     vocabulary in the tool (Icelandic + English), list the vocabulary in the report, and
     count occurrences per sheet and per property;
  5. drawing references (callouts, body mentions) and their resolution status;
  6. register entries (if a register page exists): number of listed drawings vs number of
     imported sheets.
For each class report: identities seen on 1 sheet, on >= 2 sheets, and for the >= 2 group:
how many carry a printed VALUE on both occurrences (dimension, level, property value) —
the "comparable in principle" count — how many of those the current engine already turned
into a comparison/finding (visual_comparisons / findings, current only), and the dominant
reasons the rest were not compared (use the engine's persisted refusal/withheld reasons;
group them, do not invent categories).

PART D — SYNTHESIS in PHASE0_CENSUS.md, honest and short:
 - a table family x class of counts;
 - total "comparable in principle" vs "compared today" per class (the YIELD GAP);
 - which class has the largest gap and why (identity missing, value not extracted, refused);
 - an explicit statement of whether the data suggests the product can find cross-drawing
   DIMENSION errors at all, or is realistically package QA + printed-identity checks
   (answer from the numbers; "cannot tell" is allowed and must say what is missing);
 - recommended order of Phase 4/5/6 candidates, each marked evidence-backed or bet;
 - limitations (non-blind: these sets are known; native only; vocabulary is mine).

TESTS: the census tool must have a small pytest/unit check using a synthetic DB in tmp_path
(counts, read-only enforcement: a write attempt fails). Run it in a fresh process.

REPORT: 10 headings (Phase+goal / Files changed (new only) / Behaviour (none) / Verified
(commands + per-family timings) / Not verified / Engineering-claim audit ("none: read-only
census") / Docs updated (none) / Version-schema changes (none) / Risks and open questions /
Confirmation: no production data, held-out family untouched, no network, no commit/push).
Verdict: CENSUS COMPLETE / CENSUS PARTIAL (what is missing) / BLOCKED.
```

---

## 8. SKIPUN — ÁFANGI 1: Skemmdarprófun (mutation oracle)

```text
PHASE 1 — Mutation oracle: plant single-value errors in DISPOSABLE COPIES of real sets and
measure what the engine shows to the reviewer (measurement only, no production change)

Same hard rules as Phase 0 (no production source/test/i18n/schema/version change; tools under
snapshots/phase1_oracle/, report PHASE1_ORACLE_RESULT.md; disposable copies in
%TEMP%\kilo\phase1\; never touch %LOCALAPPDATA%\Teikningayfirferd; no network/provider/OCR;
held-out family case-USK23080234 EXCLUDED; no commit/push; fresh-process focused tests; do not
start any later phase). Read PHASE0_CENSUS.md first; it names the sets, the identities that
occur on >= 2 sheets and the yield gap. If PHASE0_CENSUS.md is missing or CENSUS PARTIAL for the
sets below, STOP and report.

STEP 1 — REUSE FIRST. Grep snapshots/ and tests/ for existing value-change tooling
(CR18 A/B text mutation, CR27/CR28 image-only derivatives and changed-overall tests,
tests that materialise PDFs). Report what exists and reuse it. Do not write new infrastructure
that already exists.

STEP 2 — FEASIBILITY of an in-place printed-value edit. On disposable copies, prove you can
change one native printed number in a real PDF so that (a) it still renders legibly at the
same place, (b) it is still native text with the same bbox the engine extracts, (c) nothing
else on the page changes. Try, in order: PyMuPDF redaction + insert_text with the original
font if embeddable, then a same-size standard font fallback. Record per FAMILY the success
rate and failure reasons (subset fonts, Identity-H, rotated pages). If the edit changes the
font, say so: the mutated value is still native text, but the report must state that this is a
slight departure from a real drafting error. If feasibility is < 50 % on every family, STOP
with that finding and propose the smallest alternative.

STEP 3 — MUTATION LEDGER. For each present, non-held-out family choose up to 30 numeric
printed values stratified by class (use Phase 0 classes): element mark dimension, named level,
property statement value, schedule/table value, chain member, unlabelled dimension. A
mutation is DETECTABLE-IN-PRINCIPLE only if the census shows the same identity (or the same
chain/page structure) printed with a value elsewhere in the set; otherwise it is
UNDETECTABLE-BY-DESIGN. Mutate both kinds; do not hide the second. Mutation types: plausible
single-value drafting errors only (digit transposition, +-1 step in the last digit, 2000->2100,
3.20->3.02), never absurd values. Record a ledger row per mutation: family, class, page uid,
bbox, original, mutated, detectable_in_principle (+ the counterpart page uid/bbox from the
census), seed. Mutations in the same run must be on different pages AND different identities;
batch <= 8 per run to limit interactions.

STEP 4 — HARNESS. For each batch: apply mutations to a copy, run the PRODUCTION full-review
equivalent natively (V1 detect + the native comparison flags the offline full review uses;
find the exact CLI the desktop job uses by Grep in desktop/src-tauri/src/jobs.rs and
bim_review_engine/bim_engine/cli.py; V2 only if it is part of that default local profile),
and also run the UNMUTATED copy once as the BASELINE. Define strictly:
 - CAUGHT: a NEW current finding, or a comparison whose outcome changed to different/open,
   that cites the mutated page and whose evidence location overlaps the mutated bbox (or the
   counterpart's bbox) within 30 pt, and that is not present in the baseline.
 - SHOWN-AS-QUESTION: a new open question/inquiry/limitation that cites the mutated page but is
   not a finding (record separately; do not count as caught).
 - MISSED: neither. For every MISSED mutation record the engine's own reason from persisted
   data (not extracted / no subject / refused / not compared / no counterpart) — group them.
 - NOISE: new current findings in the mutated run that are not attributable to any
   mutation (list rule ids and counts) AND the baseline's current findings per 100 sheets.

STEP 5 — RESULTS (PHASE1_ORACLE_RESULT.md + snapshots/phase1_oracle/results.json, counts and
identifier classes only, no drawing content):
 table per class: planted, detectable-in-principle, caught, shown-as-question, missed (+reason
 histogram), undetectable-by-design; recall = caught / detectable-in-principle with a plain
 count (no percentages without the denominators); blindness = undetectable / planted;
 noise per 100 sheets. Then a GATE RECOMMENDATION section: which class has the largest
 recall gap and what the missed-reason histogram says the cause is; which later phase
 (properties/tables, register, change control, reviewer-asserted links) the numbers support;
 and an honest sentence on whether the product can currently be described as finding
 cross-drawing errors for each class. Say explicitly what is NOT established (sample size,
 non-blind sets, synthetic mutation realism).

TESTS: a unit test for the mutation tool (synthetic PDF generated in code, value changed,
bbox preserved, other text unchanged) and for the CAUGHT/MISSED classifier (synthetic
before/after DB rows). Fresh process each.

REPORT: 10 headings as in Phase 0. Verdict: ORACLE COMPLETE / ORACLE PARTIAL (what is
missing) / BLOCKED (feasibility).
```

---

## 9. Hvað gerist eftir G1

Ég les niðurstöður Áfanga 0 og 1, vel næstu stoð eftir gögnunum og skrifa þá nákvæmar skipanir fyrir hana (stærð fyrir DeepSeek, próf fyrst, native sannprófun). Ekki fyrr.
