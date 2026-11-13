# Teikningayfirferð — Vöruþróunaráætlun (arkitektamat og vegvísir)

**Dagsetning:** 2026-11-12 · **Grunnur:** HEAD `4a8ac70` (0.9.7), vinnutré með 7 breyttum Markdown-skrám og 2 ómerktum (untracked) skrám sem varðveitt voru óbreytt.
**Staða skjalsins:** Áætlun og ráðgjöf. Ekkert var innleitt: enginn kóði, enginn gagnagrunnur og ekkert uppsett forrit var snert.
**Framkvæmdaraðili:** DeepSeek V4.1 Flash 1017 (enskar skipanir í 6. hluta). **Arkitekt:** þetta skjal.

## Aðferð og hvernig á að lesa merkingar

Fjórar afmarkaðar, skrifvarðar rannsóknir (Sonnet-undirmenn A–D) voru keyrðar: arkitektúr, verkfræðigreining, notendaflæði/PILOT og prófanir/afhending. Ég yfirfór sjálfur og staðfesti lykilfullyrðingar í frumkóða. Engar teikningar (PDF) eða verkefnagagnagrunnar voru opnaðir. Engin trúnaðargögn voru send út.

Merkingar í töflum:

- **[V]** = ég staðfesti í frumkóða í þessari lotu.
- **[S]** = tilkynnt af undirmanni með tilvísun í kóða, ég hef ekki sjálfur skoðað.
- **[D]** = fullyrðing í skjali/skýrslu (oftast skrifuð af fyrri framkvæmdaraðila, aldrei óháð yfirfarin).
- **[Á]** = ályktað, ekki sannað (t.d. „OCR er í raun virkt í 0.9.7“ og „0.9.7 inniheldur R-J6“ — byggt á byggingarskrá og kóða en ekki á keyrslu uppsetta forritsins).

Línunúmer úr undirmannaskýrslum eru ekki endurtekin hér nema ég hafi lesið línuna; skrárnar eru of stórar til að línunúmer haldist rétt. Í skipunum eru notuð **heiti falla/tákna** og DeepSeek er skipað að nota `Grep` til að finna þau.

---

# HLUTI 1 — Samantekt og hreinskilið mat

## Hversu gott er forritið í dag?

**Sem öruggt, rekjanlegt greiningartæki er Teikningayfirferð óvenju vel smíðuð. Sem tæki sem sparar tæknimanni tíma og finnur raunverulegar villur er hún enn lítið sönnuð.** Sterku hliðarnar eru raunverulegar:

- Vélin neitar frekar en að giska. Auðkennisstigi (`correspondence_contract.py` `LEVELS`) og fail-closed hlið (`contract_is_comparison_eligible`) koma í veg fyrir falskar „sama stak“-fullyrðingar. `PHYSICAL_INSTANCE_SUPPORTED` er harðkóðað `False`. [S]
- Frumgögn eru rakin (`evidence_envelope.py`, `finding_provenance.py`); gervigreind getur aldrei sett `EVID_VERIFIED_FACT`. [S]
- Ákvarðanir yfirfarenda eru viðbótarskrár (`review_events`) og uppsetning 0.9.7 skemmdi engan af 18 gagnagrunnum. [D]
- Vantar-teikningar flæðið er eina getan með raunverulegan „oracle“: 115→116 blaða tilraunin á SET-A sýndi að vélin finnur það sem var fjarlægt. [D, sterkasta sönnun í repóinu]

## Hvað kemur í veg fyrir mun meira verkfræðilegt gildi?

Þrír **sannaðir** veikleikar (hver staðfestur í kóða eða í mörgum óháðum skýrslum):

1. **Auðkenni viðfangsefnis (subject identity) er bindandi þröskuldurinn, ekki textaútdráttur.** Á SET-A eru 958 hæf merkingarleg viðfangsefni en 0 samanburðarhæf; 301 af 304 tengdum blaðsíðupörum vantar hæft viðfangsefni; 289 leiðsöguatriði gáfu 0 „sama viðfangsefni“-pör (GENERALIZATION_5, CR19, CR32). [D, samræmt í mörgum skjölum] Forritið hefur **enga leið fyrir yfirfaranda til að staðfesta samsvörun** — hann getur aðeins samþykkt/hafnað niðurstöðu. [S]
2. **Vinna yfirfarandans tapast þegar uppruni breytist.** Þegar teikningu er bætt við eða skipt út býr `prepare_fresh_review_run` (`commands.rs`, grein `"changed"`) til *nýja* keyrslu; ákvarðanir eru bundnar `run_id` og flytjast ekki. [V] Viðmótstextinn „Fyrri yfirferð, ákvarðanir og saga varðveitast“ er sannur um gömlu keyrsluna en villandi um þá nýju. [S] Þetta kemur beint við vantar-teikningar flæðið sem er sterkasti hluti forritsins.
3. **Engin óháð sönnun á getu til að finna galla.** Raunverulegu keyrslurnar skila nær alltaf „0 mismunandi“. Fáar „mismunandi“-niðurstöður eru skráðar á raungögnum og engin þeirra er staðfest af manni sem raunveruleg villa: R-J6 −20 mm (GK +40,27 á móti +40,25) á `case-USK23070155`; R-I1 „80 mm vs 140 mm“ á C50.344 (CR20; þar var athugasemdin samþykkt í UI-prófi til að prófa vistun, ekki sem verkfræðidómur) og ráðgefandi 13-09 vs 13-07 (20 mm) á SET-C [D]. Mismunaleiðir R-J1, R-J2, R-I1, CORE 3B og rastar-R-J1 eru aðeins sannaðar á tilbúnum gögnum. Engin handmerkt sannleiksgögn eru til; „ground truth“-skrár eru höfundarmerktar og segja sjálfar „not_a_complete_answer_key“. [S/D] **„Núll mismunandi“ á raunverulegum gögnum sannar ekki hátt næmi (recall).**

Þrír veikleikar sem eru **ekki sannaðir sem tjón** (grunur um áhrif, en staðreyndir kóðans eru staðfestar): (a) að aðkoma yfirfarenda sé óþarflega hæg — **staðfest í kóða [V]:** `nidurstodur.ts` bætir ákvörðunarlistanum við *síðast* (á eftir ~9 spjöldum), `ReviewListMode` í `findings.ts` er aðeins `active | all | rejected` (þar sem `active` = allt nema hafnað) og `goToNextFinding` fer hring um síaðan lista; hvort þetta kostar raunverulegan tíma er ómælt; (b) að allar verkfræðireglur beri sama `CONF_STRONG` svo ekki sé hægt að raða eftir styrk sönnunar [S]; (c) að tímalengd á stórum rastarsöfnum (451 s fyrir 4 síðna rastaáætlun, 518 s fyrir 20 síðna OCR-vísitölu) geri SET-C-gerð safn óhentug [D].

## Eitt mikilvægt atriði sem breytir forgangsröðun

Fyrri verkefnaskjöl (GENERALIZATION_5) merkja „same-instance subject identity“ sem **blokkerað** þar til raunverulegt tilfelli með óháðum sannleik finnst. Það er rétt og þessi áætlun brýtur það ekki: hún bætir **ekki** við sjálfvirkum fullyrðingum um sama stak. Hún bætir við **yfirfarenda-staðfestri samsvörun** sem sérstökum, merktum uppruna (`reviewer_asserted`), takmarkaðri við *eina* sneið með raunverulegu akkeri, og háðri talningu á raunverulegum umsækjendum áður en kóði er skrifaður.

---

# HLUTI 2 — Getukort (staðreyndakort)

| Geta | Staða | Heimild | Athugasemd |
|---|---|---|---|
| Teikninganúmer/titilreitir/flokkun | Innleitt; raunkeyrt, merkingar höfundar, ekki blindar | `drawing_identity.py` `build_identity`, `titleblock.py` [S] | Tvær Verkís OCR-auðkennisprófanir eru þekktar bilanir (TESTING.md) [S] |
| Reglur R-A1, B1, D1, D2, E1, E2, F1, H1 | Innleitt (skjalalegar/tilvísanareglur) | `rules.py` `ALL_RULES` [S] | Aðeins tilvísanir/auðkenni, ekki verkfræðilegt innihald |
| R-C1, R-G1 | **Skráðar en óinnleiddar** (`EVAL_DEFERRED_VISUAL`) | `rules.py` [S] | Engin R-J5 |
| R-I1 tvítekin mál | Innleitt; ADAPTIVE_ENGINE_1 mat: 0 átök á tveimur söfnum; CR20 skráir þó R-I1 athugasemd „80 mm vs 140 mm“ á C50.344 (uppruni þeirrar keyrslu ekki staðfestur af mér) | `duplicate_dimension.py` [S/D] | Enginn af þessum mismunum staðfestur af manni |
| R-J1 málakeðjur | Innleitt; raun: 114 hæfar (113 nákvæmar), 0 ósamræmi, 389 hafnað „enginn samhliða heildarmál“ | `dimension_chain.py` [S/D] | **389 hafnanir = stærsta ónýtta afkastaauðlindin** |
| R-J2 undirstöður | Innleitt; raun 34/34 samræmi | `foundation_pads.py` [S/D] | |
| R-J3 gat-skrá | Innleitt; ber ekki saman mál af ásettu ráði | `opening_schedule.py` [S/D] | |
| R-J4 gataeiginleikar | Innleitt; raun 2 sambærilegar athuganir (ekki 10) | `opening_property_consistency.py` [S/D] | `incompatible_measurement_basis` hafnað rétt |
| R-J6 hæðir (GK) | Innleitt; raunkeyrð „mismunandi“ niðurstaða (−20 mm) sem enginn maður hefur staðfest | `level_consistency.py` [S/D] | Samsvörun = röð (rank), `correspondence_proven=false`; viðmið = verkefnisnúmer. Inferred í 0.9.7 [Á] |
| Tegundarstigs samanburður (V1) | Raunkeyrt: aðeins „jafnt“; 13 færslur = 5 sérstakar fullyrðingar (44 blöð) | `native_dimension_comparison.py` [S/D] | Hrá færslufjöldi ≠ aðgreindar fullyrðingar |
| Eðlisfræðileg staksamsvörun | **Óstutt með hönnun** | `PHYSICAL_INSTANCE_SUPPORTED=False` [S] | |
| Þverfagleg samhæfing | **Óstutt, blokkerað af gögnum** | CR13/CR14 [D] | Ekkert innlent safn með arkitekt+burðarþol+lagnir sem allt er native |
| Rastar/OCR verkfræðiathuganir | Aðeins ráðgefandi; engin raunveruleg rastarathugun til | `ocr_engineering_evidence.py`, `raster_dimensions.py` [S/D] | OCR „í raun virkt í 0.9.7“ [Á] |
| Vantar-teikningar flæði | Innleitt; **mutation-sannað á raungögnum** | R-D1 + `bulk_review.py`, `missing_drawings.ts`, `add_source_drawings` [S/D] | |
| Teikningaskrá (drawing register) athugun | **Vantar.** Vélin þekkir fyrirsagnirnar aðeins sem „ekki teikningablöð“ | `drawing_identity.py` `_NON_DRAWING_HEADINGS`; `drawing_set_review.py` inngangur segir „no drawing list … authority“ [V] | |
| Ákvarðanir yfirfarenda | Innleitt innan keyrslu (`apply_review`, `review_events`, bulk) | `review_mutation.py` [S] | Flytjast **ekki** milli keyrslna [V] |
| Staðfest samsvörun/gefið viðmið frá yfirfaranda | **Vantar** | Engin geymsla [S] | Lykilbil |
| PDF skýrsla | Innleitt (stjórnenda- og ítarskýrsla), hefur takmarkanir og „Það sem greiningin gat ekki staðfest“ | `report_pdf.py` `render_report` [S] | Vantar „N af M yfirfarið“ og athugasemd um fyrri keyrslu |
| Aðstoðarmaður | Innleitt, ákveðið (án líkans), svarar úr samningi | `review_assistant.py` [S/D] | Strengjasamningspróf gera orðalagsbreytingar stífar |
| Skema/flutningur | Skema v18, aukandi DDL, hafnar nýrri gagnagrunni; **ekkert sjálfvirkt öryggisafrit fyrir flutning** | `storage.py` `_migrate`, `constants.py` `SCHEMA_VERSION` [V fyrir `_migrate`; S fyrir skort á afriti] | 18 lifandi gagnagrunnar |
| „Þátttökumat“ | Rannsóknar/hæfnismatstæki, ekki yfirferðareiginleiki; **óvirkt gegn núverandi útgáfum** | `drafter_pilot.py` `evaluate_run`; eignin pinnar contract 1.37.0/coverage 1.8.0/report 1.5.11/assistant 1.3.0 en kóði er 1.60.0/1.25.0/1.5.35/1.3.18 [V] | Sjá HLUTA 3, atriði um PILOT |
| „Þekjumat“ | **Er ekki til** í kóða, viðmóti eða skjölum | Leit skilaði 0 [S, staðfest af tveimur undirmönnum] | Raunverulegi eiginleikinn heitir „Þekja greiningar“ |

---

# HLUTI 3 — Helstu umbótatækifæri (í forgangsröð)

Reglan: **verkfræðilegt gildi á hverja þróunareiningu**, ekki fræðilegt gildi. Hver liður sýnir tilgang, núverandi takmörkun, kostnað, áhættu og mælikvarða.

### 1. Yfirferðarvinnuborð: „byrjaðu hér“, óyfirfarin biðröð, aðdráttur að sönnunarsvæði (Lítið–Miðlungs, engin skemabreyting)
- **Vandi:** Ákvörðunarlistinn er *síðasta* spjaldið á langri síðu [V: `nidurstodur.ts`, röð `page.appendChild(...)`: samantekt, aðstoðarmaður, samræming, birgðir, samanburður, vantar-teikningar, mál, tilvísanir, framvinda, skýrsla, **athugasemdatafla síðast**]; „Næsta athugasemd“ gengur um alla virka (þ.m.t. ákveðna) og fer hring [V: `goToNextFinding` notar `filteredFindings()` og `% length`; `ReviewListMode` = `active|all|rejected`]; aðalyfirferðarglugginn sýnir blaðsíðu en ekki aðdrátt að sönnunarsvæði (`focusEvidence()` í `viewer.ts` er til og er notað í `nidurstodur.ts` (skilyrt) og `pilot.ts`) [V fyrir tilvist og notkun, S fyrir að aðalglugginn kalli aðeins `focusActive`]; athugasemdadrög eru aðeins í minni [S].
- **Gildi:** Beinn tímasparnaður á hverri lotu; minnkar óskýrleika; engin vélarhætta.
- **Áhætta:** Lág (aðeins TS). **Mælikvarði:** fjöldi smella frá opnun niðurstaðna að fyrstu ákvörðun; tími milli ákvarðana (úr `review_events`).

### 2. Varðveisla ákvarðana milli keyrslna (Miðlungs, líklega engin skemabreyting)
- **Vandi og sönnun:** sjá HLUTA 1 (staðfest í `commands.rs`). `page_uid` er `page_uid(sha256, index)` — innihaldsbundið og óháð keyrslu [V í `controller.py`], svo fingrafar sem byggjast á `page_uid` (t.d. `dimension_chain`, `duplicate_dimension`, R-B1) haldast stöðug fyrir óbreytt blöð. En sum fingrafar nota rökræna lykla án `page_uid` (R-E1/E2 `norm`, R-J2/J3/J4/J6 merki/verkefni/röð) [V] og þurfa viðbótarsannprófun á sönnunargögnum (innihaldshaus blaðanna sem koma við sögu).
- **Reglan:** færa ákvörðun aðeins þegar fingrafar *og* uppruna-SHA allra sönnunarblaða passa; annars sýna „fyrri ákvörðun, þarf staðfestingu“ án skrifs. Aldrei skrifa í gömlu keyrsluna.
- **Gildi:** Mikið. Gerir „bæta við vantandi teikningu og halda áfram“ raunhæft fyrir 100+ blaða safn.
- **Áhætta:** Miðlungs (röng flutt ákvörðun væri verri en tap). **Háð:** Áfangi 2A ef skemabreyting reynist þörf.

### 3. Teikningaskrá ↔ titilreitir (nýr athugunarflokkur) (Miðlungs, **með stop/go**)
- **Vandi:** Misræmi milli teikningaskrár (register) og útgáfu-/endurskoðunarstafa á blöðum er hefðbundin handvirk skoðun sem vélin gerir ekki; hún hefur auðkenni og endurskoðun nú þegar útdregin [S]. `drawing_set_review.py` segir berum orðum að ekkert teikningaskrárvald sé til og því megi ekki fullyrða „vantar“ [V] — því verður yfirfarandi að **staðfesta hvaða blað er skráin**.
- **Hvað athugunin gæti sagt:** (a) endurskoðun skrá ≠ endurskoðun titilreits (sterkasta); (b) blað í skrá sem vantar í safnið (ráðgefandi, safn gæti verið hlutmengi); (c) blað í safni sem ekki er í skrá; (d) titilmisræmi (ráðgefandi).
- **Stop/go:** óþekkt hvort SET-A/B/C innihalda skrárblað. Fyrsta skref er skrifvarin talning. Ef ekkert safn hefur skrá → fresta og biðja eiganda um eitt raunverulegt safn með skrá.
- **Áhætta:** Miðlungs (töfluþáttun úr native texta; rangt snið gefur falsk neikvæð frekar en jákvæð ef hafna ber óljósum línum).

### 4. Yfirfarenda-staðfest samsvörun — sneið 1: R-J6 hæðarstaðfesting (Miðlungs–Stórt, **með stop/go**)
- **Vandi:** R-J6 notar röðun (rank) sem samsvörun og verkefnisnúmer sem viðmið; flaggar sjálft `correspondence_proven=false`. Yfirfarandi getur þekkt „hæð N á blaði A = hæð M á blaði B“ á sekúndum, en forritið hefur engan stað til að geyma það. [S]
- **Hönnun:** ný *yfirfarenda-fullyrðing* (`reviewer_assertion`) geymd á verkefnisstigi (ekki keyrslustigi), bundin rökrænum lyklum og uppruna-SHA; ný frumgagnatýpa `reviewer_asserted`. Aldrei „lyft“ sönnunarstigi (`evidence_envelope.py` bannar það); niðurstöður merktar „háð staðfestingu yfirfarenda“.
- **Stop/go:** skrifvarin talning raunverulegra R-J6 umsækjenda á SET-C (`case-USK23070155`) og öðrum söfnum. Ef færri en ~5 hæðarstaðfestingar myndu breyta niðurstöðu → ekki smíða.
- **Hvers vegna sneið 1 en ekki almenn „staðfesta samsvörun“:** fyrri skjöl banna almenna lausn án raunveruleg tilfelli. R-J6 hefur raunkeyrða „mismunandi“ niðurstöðu (SET-C) og því akkeri; hún er enn ekki staðfest af manni.

### 5. Samræmd sönnunargrunnsmerking til flokkunar (Miðlungs)
- **Vandi:** Allar verkfræðireglur hafa fast `CONF_STRONG`+`SEV_INQUIRY` [S]; yfirfarandi getur ekki raðað eftir styrk.
- **Hönnun:** *afleiddur* `evidence_basis` (native/OCR, tengslastig, mælikvarðasamræmi, hvort samsvörun var sönnuð eða yfirfarandi-staðfest) birtur sem merki/röðun. **Breytir ekki** `CONF_*`, fingraförum eða reglum — aðeins birting í `review_contract.py`.
- **Áhætta:** `CONTRACT_VERSION` hækkar → útgáfubundin próf (56 í 27 skrám [S]).

### 6. Skýrsla: heilleiki yfirferðar og uppruni ákvarðana (Lítið)
- „N af M athugasemdum yfirfarnar; K fluttar úr fyrri keyrslu“; nafn yfirfarenda (nú harðkóðað „Yfirferðarmaður“ [S]). Háð liði 2.

### 7. Skilyrt: R-J1 staðfesting heildarmáls (Miðlungs, **aðeins ef talning réttlætir**)
- 389 keðjum hafnað vegna „enginn samhliða heildarmál“ á SET-A. Yfirfarandi gæti bent á heildarmál annars staðar. **Óþekkt hversu margar eiga slíkt mál.** Tala fyrst, smíða svo. Notar sömu geymslu og liður 4, því **á eftir** honum.

### 8. Öryggisnet og mælingar (Lítið, þverlægt)
- Sjálfvirkt öryggisafrit fyrir skemaflutning (18 lifandi gagnagrunnar, ekkert afrit í kóða, niðurfærsla hafnað [S]) og skrifvarið mælikvarðatól (hlutfall samþykkt/hafnað eftir reglu, tími milli ákvarðana).

## PILOT-síðan „Þátttökumat“ — niðurstaða

- **Hvað það er:** G5A hæfnismatstæki fyrir tæknimann: 6 verkefni (G5-Q1..Q6) og 6 tímasett samanburðarpróf (G5-T1..T6) bundin við *eitt* sérstakt 44-PDF safn með samanlagðri SHA-256; svör í viðbótarskrá (`qualification/<project>.jsonl`), ekki í yfirferðargagnagrunni. [S/V]
- **Er það virkt?** Nei gegn núverandi kóða: `evaluate_run` hafnar hverju verkefni ef útgáfur vélarinnar passa ekki við eignina (fjórar útgáfur ósamstæðar, staðfest). Prófið byggir eigin pakka úr `current_engine_versions()` og grípur því ekki rek. [V/S]
- **Hliðun:** fyrir uppsetta *útgáfu* er síðan falin með `!paths::is_installed()`, ekki með PILOT-fána; hún er því líka sýnileg í DEV/færanlegu. [S]
- **Skörun við „Þekja greiningar“:** engin. „Þekjumat“ er ekki til. [S]
- **Notuleg geta sem vantar í 0.9.7:** (a) *blindur svar-fyrst* (kerfistúlkun falin þar til tæknimaður svarar) og (b) *aðdráttur að sönnunarsvæði í báðum PDF-gluggum* (`focusEvidence`). Hitt er rannsóknartól.
- **Ákvörðun:** **RETIRE sem vörueiginleika** (ekki flytja í framleiðslu, ekki endurlífga). **MERGE** aðeins (b) í Áfanga 1. (a) er aðeins ætlað ef eigandi vill keyra blinda hæfnisrannsókn síðar; ekki í þessari áætlun. Skráðu það sem hætt í ARCHITECTURE.md (Áfangi 9).

---

# HLUTI 4 — Markarkitektúr (aðeins það sem valdir liðir þurfa)

Ekkert endurskrifað. Engin ný rammaverk. Fimm lítil, afmörkuð viðbót við núverandi einingar:

1. **Öryggisafrit fyrir flutning** í `Storage._migrate` (`storage.py`): áður en DDL er keyrt, afrit með SQLite backup API í sömu möppu (`<db>.pre-v<from>-<UTC>.bak`), geymdu síðustu 3, bilun í afritun stöðvar flutning (fail-closed). Aldrei snerta framleiðslugagnamöppu í prófum (aðeins `tmp_path`).
2. **Ákvarðanaflutningur** sem nýtt bridge-skipun (`bim_bridge.py`, á sama hátt og `cmd_review_finding`) sem lesir gömlu keyrsluna *skrifvarið*, skrifar í nýju gegnum `review_mutation.apply_review` með atburðartegund/athugasemd sem merkir „flutt úr keyrslu X“. Ef `review_events` getur ekki geymt uppruna án skemabreytingar → háð Áfanga 2A.
3. **Ný regluröð `drawing_register.py`** eftir fyrirmynd `opening_schedule.py` (reglueining + `FindingCandidate`), skráð í `ALL_RULES`/`CHECK_REGISTRY`; engin ný Findings-tegund. Notar *þegar útdregin* auðkenni/endurskoðun úr `drawing_identities`.
4. **`reviewer_assertions` geymsla** á verkefnisstigi (ekki keyrslustigi): tafla sem er búin til við fyrstu notkun (lazy), í stíl `v2_durable.py` (`CREATE TABLE IF NOT EXISTS`) *eða* skema v19 með flutningi — ákvörðun tekin í Áfanga 5.0 eftir að Áfangi 2A er kominn. Dálkar: `assertion_id`, `kind` (t.d. `level_storey_correspondence`), rökrænir lyklar beggja hliða, uppruna-SHA allra sönnunarblaða, `asserted_by`, `asserted_at`, `status` (active/rejected/stale), athugasemd. Aldrei breyta sönnunarstigi; búa til nýtt `provenance` gildi `reviewer_asserted`.
5. **Afleitt `evidence_basis`** í `review_contract.py` `build_review_contract` + viðmótsmerki. Les aðeins það sem þegar er geymt.

Ekki breyta: samræmissamningi (`correspondence_contract.py`), `PHYSICAL_INSTANCE_SUPPORTED`, tolerönsum (0,5 mm lengdir / 1,0 mm hæðir í `visual_comparison.py`; 5 mm í `level_consistency.py`), `CONF_*` gildum, eða fingrafaraformúlu (`FindingCandidate.fingerprint`).

---

# HLUTI 5 — Ítarlegur áfangavegvísir

## Yfirlit og ósjálfstæði

| Áfangi | Heiti | Stærð | Skema | Háð | Má keyra samhliða |
|---|---|---|---|---|---|
| 1 | Yfirferðarvinnuborð (TS) | S–M | nei | — | já við 2A/2B (skrár ekki skarast) |
| 2A | Öryggisafrit fyrir flutning | S | nei | — | já við 1 |
| 2B | Mælikvarðatól (skrifvarið) | S | nei | — | já |
| 2C | Mutation-oracle uppskriftir (sannleiksgrunnur) | M | nei | 2B (mælitól) | já við 1; **eigandi ákveður safn** |
| 3 | Flutningur ákvarðana milli keyrslna | M | kannski | 2A | nei við 1 (sömu skrár) |
| 4 | Teikningaskrá ↔ titilreitir | M | nei | 4.0 gate | já við 5.0 |
| 5 | Staðfest samsvörun: R-J6 | M–L | já, eða tafla búin til við fyrstu notkun (lazy) | 2A, 5.0 gate | nei við 4.1 ef báðar breyta `rules.py` |
| 6 | Sönnunargrunnsmerki | M | nei | 1 | nei við 1/7 (UI-skrár) |
| 7 | Skýrsluheilleiki | S | nei | 3 | nei við 6 |
| 8 | Skilyrt: R-J1 heildarmál | M | notar 5 | 5 + talning | — |
| 9 | Hreinsun og afskráning | S | nei | — | síðast |

Almennar reglur um röðun: **einn skrifandi á hverja skrá í einu**; hver áfangi skilar í sér skýrslu og eigandi samþykkir áður en næsti byrjar.

---

### ÁFANGI 1 — Yfirferðarvinnuborð (TypeScript eingöngu)

- **A. Markmið:** Tæknimaður á að komast frá opnun niðurstaðna að fyrstu ákvörðun á ≤2 smellum og vinna sig gegnum *óyfirfarið* án þess að fara í hringi.
- **B. Gildi:** Spara tíma á hverri lotu; minnka glatað verk (drög) og óvissu um hvar eigi að byrja.
- **C. Grunnlína:** Úrslitasíðan setur ákvörðunarlistann síðast (`nidurstodur.ts`, röð spjalda við byggingu síðunnar); listaháttir í `findings.ts` eru Virkar/Allar/Hafnað; `goToNextFinding` í `teikningayfirferd.ts` gengur um virkar og vefst; `focusEvidence` í `desktop/src/pdf/viewer.ts` er notað í `nidurstodur.ts` (þegar `focusEvidence` fáni) og `pilot.ts` en aðalyfirferðargluggi notar `focusActive`; athugasemdadrög í `state.reviewDraft` aðeins í minni; endurgreiningarglugga texti í `i18n.ts` („Fyrri yfirferð, ákvarðanir og saga varðveitast“).
- **D. Tæknileg hönnun:**
  1. Nýr háttur „Óyfirfarið“ í `findings.ts` (síar `review_status == unreviewed`), sjálfgefinn þegar til eru óyfirfarnar; „Næsta óyfirfarna“ sleppir ákveðnum.
  2. Á úrslitasíðu efst: spjald „Hefja yfirferð — N óyfirfarnar athugasemdir“ sem opnar fyrsta óyfirfarna í Teikningayfirferð (nota `openFindingInReview`). Engin ný gögn: telja úr núverandi samningi.
  3. Í aðalyfirferð: kalla `focusEvidence()` þar sem staðsetning er `exact` eða `approximate`, `focusActive()` fyrir `sheet_only` (halda núverandi merki; ekki gefa í skyn nákvæmni sem sönnunargögn hafa ekki).
  4. Dálkur „Síða“ í niðurstöðutöflu.
  5. Varðveita athugasemdadrög í `localStorage` (lykill = project id + finding id + `expectedRevision`), hreinsast við vistun; sýna merki „óvistað drög“.
  6. Leiðrétta orðalag endurgreiningarglugga: skýrt að ákvarðanir fyrri keyrslu *flytjast ekki sjálfkrafa í nýja* (verður uppfært í Áfanga 3).
- **E. Skref:** (1) lesa `findings.ts`, `state.ts`, `teikningayfirferd.ts`, `viewer.ts`; (2) bæta við hamnum + prófum í `desktop/scripts/review_list_test.mjs`; (3) CTA-spjald; (4) aðdráttur að svæði; (5) dálkur; (6) drög; (7) i18n; (8) skjöl.
- **F. Verkfræðilegar skorður:** Engin ný fullyrðing um staðsetningarnákvæmni; `approximate` verður að birtast áfram sem „nálguð“. Engin breyting á `expectedRevision` rökfræði. Engin ný síun sem fela *hafnað/ákveðið* án vitundar notanda.
- **G. Próf:** `npm run typecheck`; `npm run test:review-list`, `test:layout`, `test:analysis`, `test:assistant-context`; nýtt próf fyrir hamsíun og „næsta óyfirfarna“ (engin endurtekning, engin ákveðið); handvirkt í DEV-vél á tilbúnu 38-niðurstöðu gagnasetti: telja smelli.
- **H. Lokið þegar:** Allar ofangreindar prófanir grænar; í DEV: opna niðurstöður → 1 smellur á CTA → fyrsta óyfirfarna opið með svæði í sjónmáli; drög lifa lokun og endurræsingu DEV; skjöl uppfærð.
- **I. Stærð/áhætta:** S–M; lág.
- **J. Stop/go:** Ef `focusEvidence` veldur röngu zoom á stórum blöðum (nákvæmni) → halda `focusActive` og skila skýrslu; ekki laga með getgátum.

### ÁFANGI 2A — Sjálfvirkt öryggisafrit fyrir skemaflutning

- **A. Markmið:** Enginn flutningur á lifandi gagnagrunni án afrits.
- **B. Gildi:** Traust og endurheimt; 18 lifandi gagnagrunnar, niðurfærsla hafnað. Forsenda allra skemaáfanga.
- **C. Grunnlína:** `Storage._migrate(from_version)` (`storage.py`) keyrir aukandi DDL í `BEGIN IMMEDIATE`, hafnar nýrri gagnagrunni; ekkert afrit [S: tvær leitir undirmanna].
- **D. Hönnun:** sjá HLUTA 4 lið 1. Afrit aðeins þegar `from_version < SCHEMA_VERSION` og gagnagrunnur er á diski (ekki `:memory:`). Bæta reit (t.d. `backup_path`) við niðurstöðu flutnings sem bridge skilar, svo viðmót geti seinna sagt „öryggisafrit búið til“ (engin ný tafla; engin UI-vinna í þessum áfanga).
- **E. Skref:** (1) staðfesta með `Grep` hvar `_migrate` er kallað og hvort tenging er í WAL; (2) skrifa próf fyrst; (3) útfæra afrit + sannprófun + fail-closed; (4) snúningur 3 afrita; (5) skjöl.
- **F. Skorður:** Fail-closed; aldrei eyða elstu afritum nema >3; aldrei snerta framleiðslumöppu í prófum.
- **G. Próf:** ný próf í `tests/test_migration.py`-stíl: gamall gagnagrunnur í `tmp_path` → afrit til, innihald jafnt fyrir flutning, bilun í afritun (skrifvarin mappa) stöðvar flutning og skilur upprunalega eftir óbreyttan; afritin snúast eftir 3.
- **H. Lokið:** próf græn; `TESTING.md` og `ARCHITECTURE.md` með nýrri hegðun; engin skemaútgáfubreyting.
- **I.** S; lág. **J.** Ef backup API virkar ekki með WAL á Windows → nota `VACUUM INTO` eftir `wal_checkpoint`, skila skýrslu.

### ÁFANGI 2B — Skrifvarið mælikvarðatól

- **A.** Gefa eiganda tölur í stað tilfinningar. **B.** Grunnur fyrir HLUTA 7.
- **C.** Engin tölfræði um gæði yfirferðar er til; `review_events` hefur tímastimpla [S, staðfesta].
- **D.** `bim_review_engine/tools/review_metrics.py` (nýtt, les afrit af gagnagrunni með `mode=ro`): á hverja reglu: fjöldi athugasemda, hlutfall samþykkt/hafnað/ákveðið/óyfirfarið, miðgildi sekúndna milli ákvarðana sömu lotu (með 10 mín. lotumörk), fjöldi samanburða eftir ástandi, „hrá færsla vs aðgreind fullyrðing“ ef gögn leyfa. Úttak Markdown+JSON.
- **F.** Hlutfall samþykkt er *nálgun á nákvæmni*, ekki sannleikur; tólið prentar þessa fyrirvara. Aldrei keyra á framleiðslumöppu — aðeins á afriti.
- **E. Skref:** (1) staðfesta skema með `Grep`; (2) skrifa tólið með `mode=ro`; (3) próf; (4) skjöl.
- **G.** Próf með tilbúnum gagnagrunni úr `tests/_seed.py`. **H.** Tólið keyrir á afriti og skilar réttum tölum á seed-gögnum; skjalfest í `TESTING.md`. **I.** S; lág. **J.** Ef `review_events` vantar nothæfa tímastimpla → skrá og sleppa tímamælingu.

### ÁFANGI 2C — Mutation-oracle uppskriftir (óháður sannleiksgrunnur)

- **A. Markmið:** Búa til endurtakanlegar uppskriftir sem breyta *einu þekktu atriði* í einnota afriti af raunverulegu safni og mæla hvort greiningin finnur það. **B. Gildi:** Eina leiðin til að mæla næmi (recall) á raunverulegu samhengi áður en mannmerkt viðmiðunarsafn er til; forsenda fyrir fullyrðingum í HLUTA 7.
- **C. Grunnlína:** Aðeins ein mutation-sönnun er skráð (115→116 blöð á SET-A, blað fjarlægt) [D]. Engin uppskrift er geymd sem tól.
- **D. Hönnun:** `bim_review_engine/tools/mutation_oracle.py` (nýtt): uppskriftir sem JSON (safn, aðgerð, væntanleg niðurstaða). Tegundir í röð eftir hagkvæmni: (1) **fjarlægja blað** (ókeypis; hrein skráaaðgerð á afriti, væntanlegt: R-D1 „target absent“ hópur birtist); (2) **breyta endurskoðunarstaf í titilreit** og (3) **breyta einu prentuðu máli/hæðargildi** með PyMuPDF á afritinu. Tegundir 2–3 krefjast **hagkvæmniprófs fyrst**: eftir breytingu verður að keyra núverandi útdrátt og staðfesta að breytti textinn endurheimtist sem *sami texti á sama stað* (breyttir textabútar geta dregist öðruvísi út); aðeins uppskriftir sem standast prófið fara í safnið. Hver keyrsla skilar töflu: breyting, fannst/fannst ekki, hvaða regla, hvaða viðbótar-athugasemdir birtust (falsk jákvæð).
- **E. Skref:** (1) fjarlægja-blað uppskrift + próf á tilbúnu safni; (2) hagkvæmnipróf á tilbúnum PDF; (3) tegund 2–3 aðeins ef (2) stóðst; (4) keyra á afritum SET-A/B/C (sjá „Aðgengi gagnasetta“ í HLUTA 7); (5) skýrsla.
- **F. Skorður:** Aldrei breyta upprunaskrám, framleiðslugögnum eða skyndimyndum; ekkert af efni teikninga fer í skýrslu né út; aðeins breytingar sem ætlast er til að greiningin finni (utan gildissviðs breytingar eru sérstakt flokkur þar sem rétt niðurstaða er *engin* athugasemd).
- **G. Próf:** tilbúið PDF: breyting finnst; breyting utan gildissviðs veldur engri athugasemd; óbreytt afrit gefur 0 nýjar athugasemdir.
- **H. Lokið:** ≥10 uppskriftir keyrðar á ≥2 söfnum með skráðum niðurstöðum (fannst/ekki, falsk jákvæð); skjölun í `TESTING.md`; `PHASE2C_ACCEPTANCE.md`.
- **I.** M; lág fyrir vöruna (aðeins tól). **J.** Ef breyttur texti endurheimtist ekki áreiðanlega → halda aðeins tegund 1 og skila skýrslu.

### ÁFANGI 3 — Flutningur ákvarðana milli keyrslna

- **A.** Þegar uppruni breytist og ný keyrsla verður til, halda gildum ákvörðunum fyrir óbreytt sönnunargögn. **B.** Fjarlægir stærsta tap vinnu; gerir „bæta við teikningu og halda áfram“ raunhæft.
- **C.** `prepare_fresh_review_run` (grein `"changed"`) býr til nýja keyrslu og sleppir ákvörðunum [V]. `findings` hefur `UNIQUE(run_id, finding_fingerprint)`, `finding_fingerprint` = `stable_hash("finding", rule_id, *fingerprint_seed)`; rule_version ekki með [V]. `page_uid` er `page_uid(sha256, index)` — stöðugt [V]; en seed R-E1/E2/J2/J3/J4/J6 eru rökrænir lyklar [V].
- **D.** *Uppruni `--from-run`:* skráningarkerfið (registry) skrifar yfir `run_id` við skönnun og því má ekki treysta minni forritsins. Nýja keyrslan geymir `previous_run=<id>` í `runs.notes` (`prepare_fresh_review_run` setur textann „Fresh review after verified source change; previous_run=…“) [V]; lesa það úr geymdri keyrsluskrá nýju keyrslunnar, og ef það vantar (eldri keyrslur) flytja ekkert. Nýtt bridge-skipun `carry-review-decisions --from-run --to-run`, kallað eftir að detect lýkur í nýrri keyrslu (frá Rust, í `jobs.rs` / eftir greiningu) eða við fyrstu opnun. Fyrir hverja nýja athugasemd: finna gamla með sama fingrafari; **flytja aðeins ef** (i) status ∈ {accepted, rejected, deferred, resolved}, (ii) uppruna-SHA *allra* sönnunarblaða (`finding_evidence` → `pages` → `source_files.sha256`) eru eins í báðum keyrslum. Annars skrá „fyrri ákvörðun — þarf staðfestingu“ (geymt í `comparison_json`/lesið við samningsbyggingu) án þess að breyta stöðu. Skrifa gegnum `apply_review` með athugasemd „Flutt úr fyrri greiningu <dags>“; `reviewed_by` varðveitt.
- **E.** (1) skrifa próf fyrst (tilbúin tvö-keyrslu gagnagrunnur með óbreyttri/breyttri blaðsíðu); (2) skipun; (3) kalla í flæði; (4) viðmót: merki „Flutt“ og listi „Þarf staðfestingu“ (í Teikningayfirferð); (5) uppfæra i18n orðalag úr Áfanga 1; (6) skjöl.
- **F. Aldrei:** skrifa í gömlu keyrsluna; flytja ákvörðun þegar eitthvert sönnunarblað breyttist; flytja `resolved` án sömu SHA; fela að ákvörðun var flutt; flytja milli ólíkra verkefna/reglusetninga ef `rule_id` er ekki eins.
- **G. Próf:** (1) óbreytt blað → ákvörðun flutt, merkt; (2) breytt blað → ekki flutt, „þarf staðfestingu“; (3) ný vantar-teikning bætt við → óskyldar ákvarðanir flytjast, tengdar R-D1 hópur sem leystist hverfur; (4) gamla keyrslan bitalega óbreytt; (5) tvöföld keyrsla skipunar er idempotent. Raun: á *afriti* af SET-A 115→116 gagnagrunni (ef aðgengilegt, sjá `snapshots/`), teljið flutt/ekki flutt.
- **H. Lokið:** próf græn, atburðaskrá sýnir flutning, UI sýnir merki, skýrsla segir hversu margt var flutt.
- **I.** M; miðlungs (röng flutning). **J.** Ef `review_events` getur ekki geymt uppruna án skemabreytingar og Áfangi 2A er ekki samþykktur → stoppa og skila skýrslu.

### ÁFANGI 4 — Teikningaskrá ↔ titilreitir

**4.0 (gate, skrifvarið):** Með `bim_review_engine/tools` skriftu á *afritum* sem þegar eru til af SET-A/B/C vísitölu (eða `.venv`-ferð á afriti): telja blöð þar sem fyrirsögn passar `_NON_DRAWING_HEADINGS` (teikningaskrá, drawing list/register, skjalaskrá, breytingaskrá) og hvort native textalínur gefi dálka {númer, titill, endurskoðun}. Skila skýrslu (CSV/Markdown). **STOP ef ekkert safn inniheldur skrá** — biðja eiganda um eitt raunverulegt safn með skrá; engin smíði.

**4.1 (aðeins eftir samþykki 4.0):**
- **A.** Finna misræmi milli skráðrar og prentaðrar endurskoðunar/titils og skráðra en ósendra blaða. **B.** Raunveruleg handvirk skoðun sem sparar tíma og grípur raunverulega villu (röng endurskoðun í skrá).
- **C.** Vélin þekkir skrárfyrirsagnir aðeins til að útiloka blöð sem teikningar (`_NON_DRAWING_HEADINGS`); `drawing_set_review.py` segir að ekkert skrárvald sé til [V]. Auðkenni/endurskoðun eru útdregin (`drawing_identities`, `profiles.py`).
- **D.** Ný eining `drawing_register.py`: (1) umsækjandi: blað flokkað sem skrá; **yfirfarandi staðfestir** (UI-aðgerð „Merkja sem teikningaskrá“, geymd sem yfirfarenda-fullyrðing, sjá töfluna í Áfanga 5 — ef Áfangi 5 er ekki kominn, finna með `Grep` hvar verkefnisstig stillinga eru geymd í dag (t.d. `registry.rs`/`state.ts`) og geyma þar JSON með blaðs-SHA; ef ekkert hentar, nota töflu sem er búin til við fyrstu notkun og skila skýrslu um valið); (2) þáttun línur úr native texta eftir dálkastöðu, aðeins þegar *allar* línur þáttast með sama dálkamynstri, annars hafna blaðinu með ástæðu; (3) athuganir: **R-K1a** endurskoðun skrá ≠ endurskoðun titilreits (tilvik, `SEV_INQUIRY`, sterkast), **R-K1b** skráð en ekki í safninu (ráðgefandi, skýrt: „safn gæti verið hlutmengi“), **R-K1c** í safni en ekki í skrá (ráðgefandi). Staðfestu að `R-K1` sé ónotað með `Grep` áður en heiti er fest; hækka `RULE_SET_VERSION`.
- **F. Aldrei:** fullyrða að blað „vantar“ sem galla; samræma titla með fuzzy-samsvörun án þess að merkja sem ráðgefandi; giska á þáttun; nota OCR-lesinn texta sem skrárvald (aðeins native).
- **G. Próf:** tilbúið PDF með skrá (bú til með PyMuPDF í próf eins og núverandi próf gera): rétt, ein röng endurskoðun, eitt skráð-ekki-til, eitt til-ekki-skráð, óþáttanleg skrá (á að hafna), tvö blöð sem koma til greina (á að krefjast staðfestingar). Mutation-próf á raunverulegu blaði úr afriti ef 4.0 fann skrá: breyta einum endurskoðunarstaf í afriti og staðfesta að athugasemdin birtist.
- **H. Lokið:** próf græn; athugasemd birtist í niðurstöðum og skýrslu með upprunalínu skráar; skjöl og `RULE_SET_VERSION` útgáfupróf uppfærð.
- **I.** M; miðlungs (töfluþáttun). **J.** Ef <2 raunveruleg söfn með skrá finnast og þáttun skilar <80% sjálfvirkri þáttun á þeim → fresta.

### ÁFANGI 5 — Yfirfarenda-staðfest samsvörun: sneið R-J6 hæðir

**5.0 (gate, skrifvarið):** Telja á afritum (sjá „Aðgengi gagnasetta“, aðeins `development`-hluta, aldrei `held_out`): (a) hæðir sem R-J6 *hafnar eða skilur ósamsvarandi*, flokkað eftir ástæðukóðum í `level_consistency.py` (leita að `REFUS`/`REASON`-föstum); (b) af þeim, hversu mörg *pör* hafa báðar hliðar sem nothæfa útdregna hæð með sama verkefnisnúmeri og gætu orðið samanburður ef yfirfarandi staðfesti þau; (c) hversu margar núverandi rank-samsvaranir (4 á SET-C) eru óljósar. **Alltaf prenta bæði heildarfjölda og „gæti breyst“.** **STOP** ef <5 hafnaðar/ósamsvarandi hæðir eru hæfar til staðfestingar (b). Fjöldi hugsanlegra para án tillits til hafnana er *ekki* gate-mælikvarði.

**5.1:**
- **A.** Leyfa yfirfaranda að staðfesta eða hafna að hæð X á blaði A samsvari hæð Y á blaði B, og keyra núverandi samanburð með þeirri staðfestingu sem merktum uppruna. **B.** Eina leiðin sem fer fram hjá bindandi þröskuldi án þess að slaka á öryggi.
- **C.** R-J6 notar röðun og verkefnisnúmer (`level_consistency.py`, `LEVEL_AGREEMENT_TOLERANCE_MM`=5; fingrafar byggt á series/project/…) og setur `correspondence_proven=false` [S]. Ekkert geymir fullyrðingar yfirfarenda [S].
- **D.** (1) Ákvörðun um geymslu (tafla búin til við fyrstu notkun, í stíl `v2_durable.py`, ráðlögð; skemabreyting aðeins ef nauðsyn og eftir 2A). (2) `reviewer_assertions` (HLUTI 4 lið 4). (3) `level_consistency.py` les virkar fullyrðingar fyrir verkefnið: þegar fullyrðing nær báðum hliðum og uppruna-SHA eru enn eins → nota hana sem samsvörun, setja `reviewer_asserted_correspondence=true`, **halda** `correspondence_proven=false`/`independent_storey_identity=false`; textinn í athugasemd: „Háð staðfestingu yfirfarenda <nafn, dags>“. Hafnað par → bæla niður þá athugun. SHA breyttist → `stale`, ekki beitt. (4) UI í Teikningayfirferð við R-J6 athugasemd: tvö blað/hæðir hlið við hlið og hnappar „Staðfesta samsvörun“ / „Hafna“. (5) Fullyrðingar flytjast milli keyrslna (verkefnisstig) með SHA-athugun.
- **F. Aldrei:** nota fullyrðingu til að hækka sönnunarstig eða setja `EVID_VERIFIED_FACT`; nota fullyrðingu á hæð með annarri uppruna-SHA; leyfa hlutlausa „staðfesta allt“ aðgerð; búa til samsvörun án þess að yfirfarandi sjái báðar hliðar.
- **G. Próf:** tilbúið: röð passar en fullyrðing um annað par → samanburður notar fullyrt par; hafnað par → engin athugun; breytt blað → stale; sama fullyrðing í nýrri keyrslu flyst; sönnunarstig óbreytt (`validate_envelope` kastar ef reynt er að lyfta). Raun: á afriti af SET-C: staðfesta þær 4 hæðir og endurskapa −20 mm niðurstöðuna með merktum uppruna.
- **H. Lokið:** próf græn; niðurstaða birtist með sýnilegum fyrirvara og er með í skýrslu; engin breyting á niðurstöðum án fullyrðinga (regression: sömu R-J6 niðurstöður og áður á seed-gögnum).
- **I.** M–L; miðlungs–há (ný frumgagnategund). **J.** Ef 5.0 gate fellur, eða ef prófun sýnir að fullyrðingar breyta niðurstöðum án sýnilegs fyrirvara → stoppa.

### ÁFANGI 6 — Afleidd sönnunargrunnsmerki

- **A.** Leyfa röðun eftir styrk sönnunar. **B.** Minnka vinnu við lágstyrk-athugasemdir. **C.** Allar verkfræðireglur hafa `CONF_STRONG`+`SEV_INQUIRY` [S]. **D.** `evidence_basis` í `review_contract.py` `build_review_contract` úr geymdum reitum (native/OCR uppruni, hvort samsvörun er `correspondence_proven`, mælikvarðasamræmi, `reviewer_asserted`), sýnt sem merki og röðunarlykill í `findings.ts`. **F.** Engin reiknuð tala sem líkist líkindum; aðeins lýsandi flokkar (A: native + sönnuð samsvörun … D: yfirfarandi-staðfest/ráðgefandi). Breyta ekki `CONF_*`. **G.** Próf á flokkun eftir regluúttaki; `CONTRACT_VERSION` pin-próf uppfærð. **E. Skref:** (1) skrá tiltæk inntök á hverja reglu; (2) skrifa flokkunarfall og próf; (3) tengja í `build_review_contract`; (4) viðmótsmerki og röðun; (5) skýrslulegend; (6) uppfæra pinnuð próf og skjöl. **H.** Merki sjáanleg og röðun virkar; skýrsla sýnir flokkinn. **I.** M; lág–miðlungs (útgáfupin). **J.** Ef flokkun þarf upplýsingar sem reglur geyma ekki → skila lista yfir vantar, ekki áætla.

### ÁFANGI 7 — Skýrsluheilleiki

- **A.** Skýrslan segi hve mikið var yfirfarið. **C.** Teljarar til (confirmed/further/unreviewed/rejected/stale) en engin setning „N af M yfirfarnar“ og enginn upplýsingar um flutning ákvarðana; `generated_by` harðkóðað „Yfirferðarmaður“ [S]. **D.** Bæta við setningu í `report_pdf.py` (`render_report`) úr sömu teljurum; fjöldi fluttra ákvarðana (Áfangi 3); nafn yfirfarenda sem stilling í Skýrsla-spjaldi (`nidurstodur.ts`) í stað fastrar; sjálfgefið sniðmát óbreytt. **F.** Engin breyting á niðurstöðutextum. **G.** Próf með seed-gögnum; `REPORT_VERSION` pin-próf. **B. Gildi:** Skýrslan verður varnarlegt yfirferðargagn: lesandi sér hve mikið var raunverulega yfirfarið og af hverjum. **E. Skref:** (1) finna teljara í `render_report`; (2) setning og próf; (3) nafn yfirfarenda (finna fyrst með `Grep` hvar stillingar forritsins eru geymdar; ef engin geymsla er til, nota `localStorage`); (4) skjöl. **H.** Báðar skýrslutegundir sýna setninguna; takmarkanakafli nefnir ef óyfirfarnar eru til; nafn kemur fram. **I.** S; lág. **J.** Ef Áfangi 3 er ekki samþykktur → sleppa „fluttar“-hluta og skila skýrslu.

### ÁFANGI 8 — Skilyrt: R-J1 staðfesting heildarmáls

- Aðeins eftir Áfanga 5 og **8.0 talningu**: af 389 hafnaðra keðja á SET-A, hversu margar eiga yfirvegað heildarmál annars staðar á sama blaði/skiptingu? **STOP** ef <15. Annars: yfirfarandi bendir á heildarmál X fyrir keðju Y (`reviewer_assertions`, `kind=chain_overall`), núverandi `dimension_chain.py` reiknar og skilar niðurstöðu með merktum uppruna. Sömu skorður og Áfangi 5. Sérstök skipun verður skrifuð þegar talning liggur fyrir.

### ÁFANGI 9 — Hreinsun og afskráning

- Skrá „Þátttökumat“ sem hætt (ARCHITECTURE.md, README.md) án þess að eyða kóða; uppfæra úrelt „DEV-only“/„no production path imports“ athugasemdir (`bim_bridge.py` `_run_v2_analysis`, `orchestrator.py`, `v2_durable.py`); laga „intentionally short“ lýsingu AGENTS.md; fjarlægja eða merkja úreltar „uncommitted, unreleased“ fullyrðingar CR27–CR33; skrá hvar útgáfuútgáfa framleiðslu birtist (stimpluð í byggingu: `tauri.conf.json` 0.5.3). Aðeins skjöl og athugasemdir; ekkert hegðunarbreytt.
- **A. Markmið:** Skjöl og athugasemdir lýsi því sem kóðinn gerir. **B. Gildi:** Næsti framkvæmdaraðili villist ekki (V2 sagt „DEV-only“ en keyrir í uppsetta forritinu; Þátttökumat sagt virkt en hafnar öllu). **C. Grunnlína:** sjá staðfest atriði í HLUTA 2/3. **D. Hönnun:** sjá skipun. **E. Skref:** (1) staðfesta hverja fullyrðingu í kóða; (2) anker-breytingar; (3) keyra skjalaprófin fjögur. **F. Skorður:** engin hegðunarbreyting, engin eyðing, engin breyting á sögulegum skýrslum. **G.** skjalapróf. **H.** sjá skipun. **I.** S; lág. **J.** Ef fullyrðing reynist ósönn við nánari athugun → skila skýrslu, ekki giska.

---

# HLUTI 6 — DeepSeek framkvæmdaskipanir (enska, tilbúnar til afritunar)

**Hvernig á að nota:** Afritaðu `PREAMBLE` (næsta kafla) *ásamt* skipun einnar áfanga. Aldrei fleiri en einn áfangi í einu. Eigandi yfirfer skýrsluna áður en næsti áfangi er gefinn.

## PREAMBLE (prepend to EVERY prompt)

```text
You are the implementation agent for the existing Windows desktop application "Teikningayfirferð" (Tauri 2 + Rust + TypeScript UI in desktop/, frozen Python engine in bim_review_engine/bim_engine/, SQLite schema v18, PyMuPDF). It reviews PDF construction drawing sets for inconsistencies. Repo root: C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða. You are implementing ONE bounded phase of docs/TEIKNINGAYFIRFERD_PRODUCT_IMPROVEMENT_ROADMAP.md. Read only that phase's section (HLUTI 5) plus this prompt first.

HARD RULES
1. Inspect before editing. Symbols below were verified by the architect at the time of writing, but files are huge and line numbers drift: use Grep to find every named function/class/table before touching it. If a named symbol does not exist, STOP and report; do not invent a replacement.
2. Do not rewrite or refactor working code. Make the smallest change that delivers the phase goal. Do not add dependencies or frameworks.
3. Engineering evidence: never infer or claim a physical correspondence, defect, level, dimension or "missing/required" drawing without stored source evidence. Never relax source-identity, revision, project, scale or unit safeguards. Never lower a refusal into a finding to "get more results". Never raise an evidence level (evidence_envelope.py forbids it). Same value, same type or same reference is never the same physical instance. OCR/raster text is never authority for a physical comparison.
4. Data safety: NEVER open, modify, migrate or back up the owner's production data root (%LOCALAPPDATA%\Teikningayfirferd) or any project in it. Tests use pytest tmp_path or synthetic PDFs generated in code. Real drawings (SET-A/B/C) may only be used read-only, on disposable copies, locally; never upload any drawing, database or path content to any external service.
5. Do NOT build installers, run build_release.ps1 (except -ValidateOnly if the phase says so), install, uninstall, push, tag or publish. Do not modify the USB installer, the installed 0.9.7 app, dist/, snapshots/ evidence, or historical *_ACCEPTANCE.md / PHASE*.md reports.
6. Tests: run the focused test files for the changed area only, each in a fresh process (e.g. `cd bim_review_engine; python -m pytest tests/test_<area>.py -q`). The full suite takes ~38 minutes and a single long process can crash with 0xc0000005; do not run it unless the phase says so. For desktop: `cd desktop; npm run typecheck` plus the matching `npm run test:*` script; `cargo test` only if Rust changed (needs MinGW on PATH). Many tests hard-pin version strings (e.g. REPORT_VERSION, CONTRACT_VERSION, RULE_SET_VERSION, INDEX_RULE_VERSION): if you bump a version, grep tests for the old string and update those assertions deliberately.
7. Documentation is a completion gate. Update README.md, ARCHITECTURE.md, TESTING.md, CHANGELOG.md and AGENTS.md (and BUILD.md/RELEASING.md only if affected) with ANCHORED EDITS: Grep a distinctive nearby phrase, then Edit with enough context. Never read or rewrite these files whole (AGENTS.md, ARCHITECTURE.md, CHANGELOG.md are 300-700 KB). Do not duplicate content; put detail in ONE new <PHASE>_ACCEPTANCE.md file at the repo root and link it. Do not rewrite history; do not mark anything INSTALLED or released. Do not use section numbers as anchors (they are duplicated).
8. Keep DEV and production identities separate. Do not require administrator rights.
9. The working tree is dirty with the owner's documentation changes (README.md, AGENTS.md, ARCHITECTURE.md, BUILD.md, CHANGELOG.md, RELEASING.md, TESTING.md modified; OWNER_INSTALL_097_ACCEPTANCE.md and snapshots/owner_install_097/ untracked). Preserve them; do not reset, checkout or stash. Do not commit unless the owner asks.
10. Do not start the next phase. Stop after the completion report.

COMPLETION REPORT (final message, exactly these headings)
1. Phase and goal (one sentence)
2. Files changed (path + one-line reason) and files deliberately left untouched
3. Behaviour implemented (what a user now sees/gets)
4. Verified (command + result for each test; real-data check with counts, if any)
5. Not verified / limitations / assumptions (be explicit; "tests pass" is not "feature works")
6. Engineering-claim audit: list every new user-visible or report statement and the stored evidence it rests on
7. Documentation updated (file + anchor phrase)
8. Version/schema changes and pinned tests updated
9. Risks and open questions for the owner
10. Confirmation: no production data touched, no installer built, nothing committed or pushed, next phase not started
```

---

## PROMPT — PHASE 1: Review workbench (TypeScript only)

```text
[PREAMBLE above applies.]

PHASE 1 — Review workbench. No engine, Rust or schema changes. Files: desktop/src/findings.ts, desktop/src/state.ts, desktop/src/views/teikningayfirferd.ts, desktop/src/views/nidurstodur.ts, desktop/src/pdf/viewer.ts, desktop/src/i18n.ts, tests in desktop/scripts/*_test.mjs.

GOAL: a technical drafter with ~100 drawings can go from the Results page to the first undecided finding in <=2 clicks and then work through undecided items without cycling through already-decided ones; evidence opens zoomed to the recorded region; unsaved notes survive app restart.

CURRENT BEHAVIOUR (verified by the architect; re-check with Grep): `ReviewListMode = "active" | "all" | "rejected"` in findings.ts with reviewListIncludes / reviewListFindings / nextReviewListFinding ("active" = everything except rejected, UI labels Virkar/Allar/Hafnað); goToNextFinding in teikningayfirferd.ts walks filteredFindings() and wraps with `% length`; in nidurstodur.ts the findings table (`findings.element`) is appended LAST after summarySection, assistantSection, reconciliation, inventory, comparisonsSection, missing drawings, dimension/reference inspectors, reviewProgressSection and reportSection; openFindingInReview exists; the review panes call PdfPane focusActive() while focusEvidence() exists in desktop/src/pdf/viewer.ts and is used only in other modals; state.reviewDraft is memory-only; i18n has the re-analysis dialog text "Fyrri yfirferð, ákvarðanir og saga varðveitast".

TASKS (in order, each small):
1. Add a new ReviewListMode value (e.g. "unreviewed", UI label "Óyfirfarið", review_status == "unreviewed") in findings.ts, extending reviewListIncludes accordingly; make it the default when at least one unreviewed finding exists; add "Næsta óyfirfarna" that skips decided items and does not wrap silently (show a clear "no more unreviewed" state). Keep existing modes and the Results filters' independence rule.
2. On the Results page add, above the summary cards, a compact card "Hefja yfirferð — N óyfirfarnar athugasemdir" (N counted from the existing contract data; no new backend call) that calls openFindingInReview for the first unreviewed finding. Hide it when N == 0.
3. In the review panes call focusEvidence() when the evidence location status is exact or approximate; keep focusActive() for sheet-only. Keep the existing exact/approximate/sheet-only badges unchanged; do not imply precision the evidence lacks.
4. Add a "Síða" column to the findings table in nidurstodur.ts using the page number already present in the contract rows (if not present, report; do not fetch new data).
5. Persist unsaved review notes in localStorage keyed by projectId + findingId + expectedRevision; clear on successful save; show an "óvistað drög" indicator; never auto-submit a draft.
6. Correct the re-analysis dialog wording so it states that earlier decisions are kept in the earlier analysis and are NOT automatically carried into a new analysis (Phase 3 will change this later). Icelandic, correct UTF-8.

TESTS: extend desktop/scripts/review_list_test.mjs (mode filtering, next-unreviewed never returns decided items, empty state) and layout tests as needed; run `cd desktop; npm run typecheck`, `npm run test:review-list`, `npm run test:layout`, `npm run test:analysis`, `npm run test:assistant-context`. If a layout contract count changes (TESTING.md mentions 147 checks) update it deliberately. Manual check only in the DEV configuration (never the installed app): record click counts before/after.

DONE WHEN: all listed tests green; DEV manual check shows Results -> first undecided finding in <=2 clicks with evidence region in view; draft survives DEV restart; docs updated (TESTING.md contract counts, README/ARCHITECTURE UI description, CHANGELOG entry, new PHASE1_WORKBENCH_ACCEPTANCE.md).

DO NOT: change any engine file, Rust, contract versions, or finding statuses semantics; hide rejected/deferred items from users who choose "Allar"; add telemetry.
```

---

## PROMPT — PHASE 2A: Automatic pre-migration backup

```text
[PREAMBLE above applies.]

PHASE 2A — Backup before schema migration. Engine only. Files: bim_review_engine/bim_engine/storage.py (class with _migrate(self, from_version)), constants.py (SCHEMA_VERSION = 18), tests modelled on bim_review_engine/tests/test_migration.py.

GOAL: before any schema migration of an existing project database, create a consistent backup next to it so a failed or unwanted migration can be undone. Currently _migrate runs additive DDL in BEGIN IMMEDIATE with rollback but makes no copy, and downgrade is refused, so rolling back to an older installer needs a manual restore.

TASKS:
1. Grep how storage opens the DB, where _migrate is called (including the pre-use migrate path in desktop/bridge/bim_bridge.py `_open`), and whether the connection is WAL.
2. Before executing migration DDL, when from_version < SCHEMA_VERSION and the DB is a real file (not :memory:): create `<dbname>.pre-v<from_version>-<UTC yyyymmddThhmmssZ>.bak` in the same directory using the sqlite3 Connection.backup API (fallback: `VACUUM INTO` after wal_checkpoint). Verify the backup with `PRAGMA integrity_check` and a table-count comparison. If backup or verification fails, abort the migration with a clear error and leave the original DB untouched (fail-closed).
3. Keep at most the 3 newest pre-migration backups per DB; never delete anything else.
4. Surface a short info field in the migration result so the bridge can tell the UI a backup was made (do not add UI work).
5. No SCHEMA_VERSION change.

TESTS (pytest, tmp_path only): old-schema DB gets a .bak whose contents equal the pre-migration DB; failing backup (read-only directory or monkeypatched error) aborts migration and original is byte-identical; no backup when already current; rotation keeps 3; newer-than-engine DB still refused without creating a backup. Run test_migration.py and the tests that import storage migration helpers (Grep "SCHEMA_VERSION" in tests).

DONE WHEN: tests green; TESTING.md, ARCHITECTURE.md (storage/migration section), BUILD.md or RELEASING.md (rollback note), CHANGELOG.md updated; PHASE2A_ACCEPTANCE.md written.

DO NOT: touch real project databases; change DDL; add a restore UI.
```

---

## PROMPT — PHASE 2B: Read-only review metrics tool

```text
[PREAMBLE above applies.]

PHASE 2B — Review metrics tool. New file bim_review_engine/tools/review_metrics.py (+ test). No app/UI change.

GOAL: give the owner measured numbers about review quality and effort from a project database COPY, without touching the original.

TASKS:
1. Grep the schema in bim_engine/storage.py for tables findings (review_status, rule_id, machine_status, reviewed_at), review_events, finding_evidence, visual_comparisons; confirm how review_events timestamps are stored. If review_events lacks usable timestamps, say so in the report and skip the time metric.
2. Implement a CLI: `python tools/review_metrics.py --db <copy.sqlite3> [--run-id X] [--out report.md] [--json out.json]`. Open the DB read-only (`file:...?mode=ro` URI). Refuse a path inside %LOCALAPPDATA%\Teikningayfirferd.
3. Output per rule_id: finding count; counts by review_status (unreviewed/accepted/rejected/deferred/resolved); acceptance share = accepted/(accepted+rejected) printed ONLY with the caveat "proxy for precision, reviewer-dependent, not ground truth"; stale count. Globally: median and 90th-percentile seconds between consecutive review events within a session (gap > 10 min starts a new session); number of findings per drawing page range if available; comparison counts by state, reporting raw comparison records separately from distinct claims where the stored data allows (otherwise state "not derivable").
4. Never print drawing names or project paths beyond rule ids and counts unless --verbose.

TESTS: synthetic DB built via tests/_seed.py or direct SQL in tmp_path; check counts, read-only enforcement (writing attempt fails), refusal of the production path.

DONE WHEN: tool runs on a synthetic DB, tests green, TESTING.md documents the command and its caveats, PHASE2B_ACCEPTANCE.md written.

DO NOT: write to any DB; run on production data; present acceptance share as accuracy.
```

---

## PROMPT — PHASE 2C: Mutation-oracle recipes

```text
[PREAMBLE above applies. Phase 2B should be accepted first.]

PHASE 2C — Mutation oracle. New files: bim_review_engine/tools/mutation_oracle.py, recipes under bim_review_engine/tools/mutation_recipes/*.json (recipes only, never PDFs), tests under bim_review_engine/tests/.

GOAL: measure recall and false positives on real drawing context by changing exactly one known thing in a disposable COPY of a drawing set and checking whether the existing analysis reports it. Today the only such proof is the one-off SET-A 115->116 sheet-removal result (documented in AGENTS.md / CONSTRUCTION_REVIEW_33 docs); no reusable tool exists.

TASKS:
1. Recipe type 1 "remove_sheet": copy a source folder to a fresh directory, delete one named PDF page/file, run the normal analysis path used by existing tools (look at snapshots/*/tools/run_real_116.py and reference_run.py for how real sets are run on disposable data dirs — read-only reference, do not edit them), and report whether R-D1 document_completeness groups for that target appear and which other groups changed. Build and test this first on a SYNTHETIC set generated in code.
2. FEASIBILITY CHECK for in-page edits (types 2-3: change one revision character in a title block; change one printed dimension or level value) using PyMuPDF on the copy: after the edit, run the existing extraction on the edited page and confirm the edited string is re-extracted as the intended text at the intended location (edited spans may extract differently). Report the pass rate on synthetic PDFs. Implement types 2-3 ONLY if the feasibility rate is >= 90%; otherwise stop at type 1 and report why.
3. Result table per recipe: change description, detected yes/no, rule id, extra findings/comparisons that appeared (false positives), and out-of-scope recipes where the correct outcome is NO finding.
4. Locations of real sets: use only paths recorded in CONSTRUCTION_REVIEW_31_CROSS_DRAWING_AND_DATASETS.md, CONSTRUCTION_REVIEW_32_ACCEPTANCE.md and REAL_WORLD_CORPUS_MANIFEST.json (development partition only; never held_out), after confirming with Glob that they exist, and the BIM_REAL_*_ROOT variables documented in TESTING.md. Copy first; never run in place; never write to the source folders, the production data root or snapshots/.
5. Do not include drawing content in any output beyond identifiers needed to read the table (drawing numbers are allowed in local reports; nothing leaves the machine).

TESTS: synthetic set: removal found; edit found; out-of-scope edit gives no finding; unmodified copy gives zero new findings; the tool refuses a source path inside %LOCALAPPDATA%\Teikningayfirferd.

DONE WHEN: tests green; at least 10 recipes run on at least 2 authorised sets with a recorded table; TESTING.md documents the commands and the interpretation limits ("n recipes, not a statistical recall estimate"); PHASE2C_ACCEPTANCE.md.

DO NOT: claim a recall percentage from fewer than ~30 recipes; modify analysis code; treat "not found" as a bug without a note on whether the case was in scope.
```

---

## PROMPT — PHASE 3: Carry review decisions across analysis runs

```text
[PREAMBLE above applies. Phase 2A must be accepted first.]

PHASE 3 — Decision carry-over. Files: bim_review_engine/bim_engine/review_mutation.py (apply_review, apply_review_batch), findings_store.py (upsert_finding; review_* columns are never touched by upsert), findings.py (FindingCandidate.fingerprint = stable_hash("finding", rule_id, *fingerprint_seed); rule_version excluded), controller.py (page_uid(sha256, index) is content-addressed and run-independent), storage.py (findings has UNIQUE(run_id, finding_fingerprint); finding_evidence; pages; source_files.sha256), desktop/bridge/bim_bridge.py (cmd_review_finding pattern), desktop/src-tauri/src/commands.rs (prepare_fresh_review_run, branch "changed" creates a NEW run; decisions are run-bound), desktop/src-tauri/src/jobs.rs (pipeline steps), desktop/src/views/teikningayfirferd.ts, nidurstodur.ts, i18n.ts.

GOAL: after a changed-source re-analysis (e.g. the user added a missing drawing), previous accepted/rejected/deferred/resolved decisions are re-applied ONLY where the same finding is supported by byte-identical evidence; everything else is shown as "previous decision, needs confirmation".

STEP 0 (report before coding): Grep every fingerprint_seed= in bim_engine and classify each rule's seed as page_uid-based (stable for unchanged files) or logical-key-based (rule ids R-E1/E2/J2/J3/J4/J6 use identifiers/marks/series, not page_uid). Also determine whether review_events can record a note/source-run reference without a schema change. If a schema change is required, STOP and report (do not bump schema).

SOURCE OF THE OLD RUN ID: the project registry's run_id is overwritten when the fresh run is scanned, so never rely on in-memory app state. prepare_fresh_review_run in commands.rs passes the notes string "Fresh review after verified source change; previous_run=<id>" to the `scan` call, which is stored in runs.notes (runs table has a notes column). Read the previous run id from the NEW run's stored runs.notes; if absent, carry nothing. Verify this with Grep before relying on it.

TASKS:
1. Add bridge command `carry-review-decisions --data-dir D --from-run A --to-run B` (read A read-only; write only to B). For every finding in B with a fingerprint equal to one in A whose status is accepted/rejected/deferred/resolved: compute the set of source_files.sha256 of ALL evidence pages of the finding in A and in B; carry the decision only if the sets are identical and non-empty. Write via apply_review with note "Flutt úr fyrri greiningu <run date>" preserving original reviewed_by; record in review_events that it was carried. For non-carried candidates store a "previous decision needs confirmation" marker retrievable by the review contract (use existing JSON columns such as comparison_json only if semantically right; otherwise stop and report).
2. Invoke it from the Rust flow after the fresh run's detection completes (jobs.rs / commands.rs), only when prepare_fresh_review_run took the "changed" branch; failures must not fail the analysis (log + visible note).
3. Idempotent: running it twice changes nothing.
4. UI: badge "Flutt úr fyrri greiningu" on carried decisions; in Teikningayfirferd a filter/section "Fyrri ákvörðun — þarf staðfestingu" listing non-carried ones with the previous status shown as information only; update the Phase 1 dialog wording to describe the new behaviour accurately.
5. Never write to run A.

TESTS: synthetic two-run DBs in tmp_path: unchanged evidence -> carried; one evidence file changed -> not carried and marked; logical-key rule with changed page -> not carried; new finding -> untouched; A byte-identical before/after (hash the DB table rows); idempotence; stale/machine_stale findings. Rust tests only if Rust changed (`cargo test`). Real-data check (optional, on a disposable COPY only): SET-A 115->116 scenario — report counts carried / needs-confirmation / dropped; do not claim correctness beyond the counts.

DONE WHEN: tests green; counts reported; UI badge verified in DEV; docs updated; PHASE3_ACCEPTANCE.md written; CONTRACT_VERSION/REPORT_VERSION bumps (if any) with pinned tests updated.

DO NOT: carry a decision when any evidence file hash differs; guess a mapping for changed findings; modify the old run; carry decisions between different projects.
```

---

## PROMPT — PHASE 4.0: Drawing register availability gate (read-only)

```text
[PREAMBLE above applies.]

PHASE 4.0 — Read-only feasibility count. No product code changes. Create only a script under bim_review_engine/tools/ (e.g. register_census.py) and a report file PHASE4_0_REGISTER_CENSUS.md.

DATA: locations are recorded in CONSTRUCTION_REVIEW_31_CROSS_DRAWING_AND_DATASETS.md, CONSTRUCTION_REVIEW_32_ACCEPTANCE.md and REAL_WORLD_CORPUS_MANIFEST.json (use only the `development` partition; never `held_out` cases). Confirm each path with Glob before use, work on read-only copies, and report any that do not exist.

QUESTION: do the available authorised real sets (SET-A ~116 structural PDFs; SET-B 44-sheet 17184; SET-C case-USK23070155 and the other generalization-1 cases) contain a drawing register / drawing list sheet with native text that could be parsed into rows {drawing number, title, revision}?

TASKS: Grep drawing_identity.py for _NON_DRAWING_HEADINGS (contains "teikningaskrá", "drawing list", "drawing register", "skjalaskrá", "breytingaskrá"). Using ONLY existing extraction code on READ-ONLY COPIES of the source folders (or existing indexed run copies under snapshots/ if available), list the pages whose heading matches, show whether the page has native text (not raster) and how many rows look tabular (aligned columns). For each: counts only; do not paste drawing content into the report beyond page counts and a yes/no for column alignment.

OUTPUT: table per set (set, pages matching, native vs raster, tabular rows detected, parseable yes/no/unknown) and a GO/STOP recommendation: STOP if no set has a native, tabular register.

DO NOT: implement the check, upload anything, modify any source folder or database.
```

---

## PROMPT — PHASE 4.1: Drawing register cross-check (only after 4.0 = GO and owner approval)

```text
[PREAMBLE above applies.]

PHASE 4.1 — Drawing register vs title blocks. New module bim_review_engine/bim_engine/drawing_register.py following the pattern of opening_schedule.py (rule class + FindingCandidate, registered in rules.py ALL_RULES and adaptive_analysis.py CHECK_REGISTRY). First Grep that "R-K1" is unused; if used choose the next free id and report it.

Verified background: drawing_identity.py only uses register-like headings to classify pages as non-drawings (_NON_DRAWING_HEADINGS); drawing_set_review.py states there is no drawing list or package-scope authority, so absence of a sheet must never be reported as a defect. drawing_identities holds extracted number, revision and title per page (profiles.py, drawing_identity.py build_identity).

GOAL: when the reviewer confirms which page is the drawing register, compare its rows to the extracted identities and report: (a) R-K1a register revision != title-block revision for the same drawing number (SEV_INQUIRY, the primary check); (b) R-K1b register lists a drawing not in the collection (advisory: "the supplied collection may be a subset"); (c) R-K1c a drawing in the collection is not in the register (advisory); title differences are advisory only after normalisation.

TASKS:
1. Reviewer confirmation: a UI action in Teikningayfirferd/Results "Merkja sem teikningaskrá" bound to the page's source SHA-256 + page index; persist as a project-level record (if the reviewer_assertions store from Phase 5 does not exist yet, first Grep where project-level settings are stored today; if nothing fits use a lazily created table following the pattern in v2_durable.py; report your choice). The record is invalid if the SHA changes.
2. Parse rows ONLY from the native text layer (never OCR) by column positions; accept the page only if every data row parses with the same column pattern; otherwise refuse with a visible reason ("skrá ekki þáttanleg"). Normalise drawing numbers with profiles.norm_identifier; compare revisions only when both are explicit and in the same revision scheme.
3. Findings use the existing Findings pipeline, evidence referencing BOTH the register page row and the title-block page; reviewer_action text in Icelandic; bump RULE_SET_VERSION (constants.py) and update pinned tests.
4. Report and Results show the check under a clear category and the per-check limitation text.

TESTS: synthetic PDFs generated with PyMuPDF in tests: all consistent; one wrong revision (finding); one listed-not-supplied (advisory); one supplied-not-listed (advisory); unparseable register (refused, no findings); two register candidates (no check until one confirmed); register SHA changed (confirmation stale); OCR-only register (refused). If Phase 4.0 found a real register: on a disposable COPY change one revision character in one title block and show the finding appears; the unmodified copy produces 0 R-K1a findings.

DONE WHEN: tests green; the mutation demonstration recorded; docs updated incl. rule table in ARCHITECTURE.md; PHASE4_ACCEPTANCE.md written.

DO NOT: fuzzy-match drawing numbers; treat missing sheets as defects; use OCR text; auto-select the register without reviewer confirmation.
```

---

## PROMPT — PHASE 5.0: R-J6 candidate census (read-only)

```text
[PREAMBLE above applies.]

PHASE 5.0 — Read-only census for reviewer-confirmed level correspondence. No product code. Create tools/ script + PHASE5_0_LEVEL_CENSUS.md.

Background (verified): bim_engine/level_consistency.py implements R-J6 (LEVEL_AGREEMENT_TOLERANCE_MM = 5); correspondence between levels of different drawings is the ascending rank of the level set and provenance records correspondence_proven=false and independent_storey_identity=false; the only known real "different" result is 4 checks / 1 different (-20 mm) on case-USK23070155.

TASK: on read-only COPIES of indexed results for SET-C and any other authorised collection, count: (a) levels extracted per drawing series; (b) level pairs R-J6 compares today (by rank); (c) levels R-J6 refuses or leaves unmatched and why (reason codes); (d) of the levels R-J6 refuses or leaves unmatched, grouped by refusal reason code (Grep the REFUS*/REASON* constants in level_consistency.py), how many have a usable extracted level value on both sides and the same project number, i.e. could become a comparison if a reviewer confirmed the pairing. Always print both the total of unmatched levels and the "could change" count; the total of theoretically possible pairs is NOT a gate metric and must not be used.

DATA: use only the `development` partition of REAL_WORLD_CORPUS_MANIFEST.json and the SET-C location recorded in CONSTRUCTION_REVIEW_31_CROSS_DRAWING_AND_DATASETS.md / CONSTRUCTION_REVIEW_32_ACCEPTANCE.md; NEVER the manifest's `held_out` cases. Work on read-only copies; confirm each location exists with Glob before use and report any that does not.

OUTPUT: counts per collection and a GO/STOP: STOP if fewer than 5 refused/unmatched levels are eligible for reviewer confirmation under (d).

DO NOT: implement; guess pairings; copy drawing content into the report.
```

---

## PROMPT — PHASE 5.1: Reviewer-asserted level correspondence (only after 5.0 = GO and owner approval)

```text
[PREAMBLE above applies. Phase 2A must be accepted first.]

PHASE 5.1 — Reviewer-confirmed correspondence, slice: R-J6 levels. Files: bim_engine/level_consistency.py, evidence_envelope.py (cannot be used to raise evidence level), finding_provenance.py (producers v1_native, v1_duplicate_submission, v1_ocr_assisted, v2_deterministic, visual_discovery), correspondence_contract.py (LEVELS; physical_instance stays unsupported), review_contract.py, bim_bridge.py, desktop UI (teikningayfirferd.ts, i18n.ts), storage.py/v2_durable.py (lazy-table pattern).

GOAL: a reviewer can say "level L1 on drawing A is the same storey level as L2 on drawing B" (or reject a pairing). R-J6 then compares the reviewer-asserted pair using its existing tolerance, labelled as depending on the reviewer's assertion.

TASKS:
1. Storage: project-level table reviewer_assertions (decide lazy CREATE TABLE IF NOT EXISTS vs schema v19 + migration; prefer lazy; if schema v19 is chosen, Phase 2A backup must be active). Columns: assertion_id, kind ('level_storey_correspondence'), side_a_key, side_b_key (logical level keys as used by level_consistency), evidence_sha256_a, evidence_sha256_b (source file hashes of the pages), asserted_by, asserted_at, status (active/rejected/stale), note.
2. Bridge commands: assert-correspondence, reject-correspondence, list-correspondences (project scope). Stale detection: an assertion whose either SHA no longer matches the current source is returned as stale and NEVER applied.
3. level_consistency.py: when an active assertion covers a pair, use it as the correspondence; set provenance reviewer_asserted_correspondence=true while keeping correspondence_proven=false and independent_storey_identity=false; finding uncertainty text (Icelandic): "Háð staðfestingu yfirferðarmanns (<name>, <date>); samsvörun hefur ekki verið sönnuð af vélinni." Rejected pair -> that pair is not compared. Without assertions behaviour must be byte-identical to today (regression).
4. fingerprint_seed must remain stable for non-asserted findings; asserted findings include the assertion id in the seed.
5. UI: in the Teikningayfirferd detail of an R-J6 finding or level group show both sides' evidence (two panes already exist) with buttons "Staðfesta samsvörun" and "Hafna". One pair per action; no bulk confirm.
6. Assertions persist across runs (project scope) subject to the SHA check; Phase 3 carry-over logic must not be bypassed.

TESTS: seed R-J6 data where rank pairing and asserted pairing differ; asserted pair compared, labelled; rejected pair suppressed; stale assertion ignored; non-asserted results identical to baseline (snapshot assertion on existing level tests); validate_envelope still rejects any attempt to promote evidence; assertion survives new run, becomes stale when file changes. Real-data check on a disposable COPY of SET-C case-USK23070155: assert the 4 level pairs and show the -20 mm result is reproduced with the reviewer-asserted label; assert one wrong pair and show it is reported as reviewer-dependent.

DONE WHEN: tests green; real-copy demonstration recorded; docs updated (ARCHITECTURE.md provenance/rule section, TESTING.md, CHANGELOG.md); RULE_SET_VERSION/CONTRACT_VERSION bumps with pinned tests updated; PHASE5_ACCEPTANCE.md.

DO NOT: promote evidence level; apply an assertion to a different file hash; add bulk confirm; generalise to other kinds (dimension, grid, openings) in this phase.
```

---

## PROMPT — PHASE 6: Derived evidence-basis labels

```text
[PREAMBLE above applies. Phase 1 must be accepted first.]

PHASE 6 — Evidence-basis labels. Files: bim_engine/review_contract.py (build_review_contract, CONTRACT_VERSION), finding_provenance.py, evidence_envelope.py, desktop/src/findings.ts, teikningayfirferd.ts, nidurstodur.ts, i18n.ts, report_pdf.py (only to show the label).

GOAL: the reviewer can see and sort by how strong the evidence of each finding is. Today every engineering rule hard-codes CONF_STRONG + SEV_INQUIRY (dimension_chain.py, duplicate_dimension.py, foundation_pads.py, opening_*.py, level_consistency.py).

TASKS:
1. First list, from stored fields only (producer, comparison_json fields, provenance flags such as correspondence_proven / reviewer_asserted_correspondence / evidence origin native vs OCR, scale agreement, relationship tier), exactly which inputs are available per rule. If a needed input is not stored, report it; do not approximate.
2. Add a derived descriptive field evidence_basis to each finding in build_review_contract with four labelled classes (A native evidence with proven correspondence; B native, type-level or rank-based correspondence; C advisory/OCR-assisted; D reviewer-asserted). No numeric score. Do not change CONF_* constants, fingerprints, rule outputs or stored columns.
3. Show a chip in lists/details and a sort key in findings.ts; the PDF reports show the class and a one-line legend.

TESTS: contract tests per rule with fixtures proving the class; contract JSON stable otherwise; update CONTRACT_VERSION and REPORT_VERSION pinned tests deliberately (grep the old strings); TS list sort test.

DONE WHEN: tests green; legend text reviewed for no over-claiming; PHASE6_ACCEPTANCE.md.

DO NOT: invent probabilities; change which findings exist; present class A as "confirmed defect".
```

---

## PROMPT — PHASE 7: Report completeness

```text
[PREAMBLE above applies. Phase 3 must be accepted first.]

PHASE 7 — Report completeness. Files: bim_engine/report_pdf.py (render_report, REPORT_VERSION 1.5.35, DISCLAIMER_IS, _limitations), desktop/src/views/nidurstodur.ts (Skýrsla card; generated_by is hard-coded "Yfirferðarmaður"), i18n.ts.

GOAL: both report kinds state how complete the human review is, how many decisions were carried from a previous analysis, and who reviewed.

TASKS: (1) add one sentence in the summary and in the limitations section: "N af M athugasemdum hafa verið yfirfarnar af yfirferðarmanni; K ákvarðanir fluttar úr fyrri greiningu; X óyfirfarnar" from the same counters used by the existing counts table; (2) add a reviewer-name field in the Skýrsla card persisted in app settings (not in analysis DB), used as generated_by, default unchanged; (3) when include_unreviewed is off, the report must say that unreviewed items are excluded.

TESTS: report tests with seed data for 0 / partial / full review and with carried decisions; text snapshot of the new sentences; REPORT_VERSION bump with pinned tests updated; render both kinds and check page count unchanged within 1 page.

DO NOT: change any finding text, evidence tables or default template.
```

---

## PROMPT — PHASE 9: Documentation hygiene and PILOT retirement

```text
[PREAMBLE above applies.]

PHASE 9 — Documentation and comment hygiene only; no behaviour change.

TASKS: (1) Record "Þátttökumat" (desktop/src/views/pilot.ts, bim_engine/drafter_pilot.py, assets/generalization_5_qualification.json) as RETIRED qualification instrument in ARCHITECTURE.md and README.md, noting the verified fact that evaluate_run refuses every task because the asset pins contract 1.37.0 / coverage 1.8.0 / report 1.5.11 / assistant 1.3.0 while source is 1.60.0 / 1.25.0 / 1.5.35 / 1.3.18, that it is hidden in release builds by !paths::is_installed(), and that "Þekjumat" does not exist (the feature is "Þekja greiningar"). Do not delete code. (2) Correct stale comments claiming V2 is DEV-only or unused in production: bim_bridge.py _run_v2_analysis, orchestrator.py header, v2_durable.py header (they ARE reached in installed builds via BIM_V2_PRODUCTION=1; V2_ORCHESTRATOR_ENABLED / V2_DURABLE_ENABLED literals are still False — explain, do not change). (3) AGENTS.md says it is "intentionally short": correct the wording. (4) Add a dated successor note to the README/AGENTS "uncommitted, unreleased" CR27-CR33 entries stating they are included in release 0.9.6/0.9.7 (verify against git log `95f96a2`); do not rewrite history. (5) Note where the shipped version is stamped (build_release.ps1; tauri.conf.json/package.json/Cargo.toml show 0.5.3, pyproject/ENGINE_VERSION 0.4.0).

TESTS: run the 4 documentation tests (tests/test_phase9_documentation.py, test_phase10_documentation.py, test_v2_phase4_documentation.py, test_v2_phase5_documentation.py).

DONE WHEN: documentation tests green; Grep shows no remaining "DEV-only"/"no production path imports" claims for the V2 modules; PHASE9_ACCEPTANCE.md lists every statement changed with the code fact that supports it.

DO NOT: change behaviour, delete code, edit historical PHASE*/CONSTRUCTION_REVIEW* reports, or touch snapshots/.
```

**Áfangi 8 (R-J1 heildarmál) hefur vísvitandi enga skipun enn.** Hún verður skrifuð eftir að Áfangi 5 er samþykktur og 8.0 talning (hversu margar af 389 hafnaðra keðja eiga heildarmál sem yfirfarandi gæti bent á) liggur fyrir. Skipun fyrir óþekkta eftirspurn væri spá, ekki áætlun.

---

# HLUTI 7 — Mælikvarðar og sönnun á árangri

## Hvað við getum sagt í dag og hvað ekki

**Má segja:** vélin finnur ekki falskar villur á þekktum raunverulegum söfnum (0 mismunandi á R-J1/J2/J3/J4/I1; 24 jöfn á SET-A); R-D1 greinir fjarlægða teikningu (115→116 mutation); R-J6 fann −20 mm á einu raunsafni.
**Má ekki segja:** að vélin finni verkfræðilegar villur með tilteknu næmi; að „0 mismunandi“ sé sönnun fyrir engum villum; að tegundarstigs samanburður sé sama-stak samanburður; að nokkur þverfagleg athugun sé staðfest; að OCR-byggðar athuganir séu áreiðanlegar. Hrá færslufjöldi (t.d. 13 eða 18) er ekki fjöldi aðgreindra fullyrðinga (5 eða 10) og má aldrei notast sem árangursmælikvarði.

## Aðgengi gagnasetta (skv. skýrslu undirmanns D, [S]; DeepSeek á að staðfesta með `Glob` áður en notað er)

| Safn | Lýsing | Staðsetning (aðeins slóðir; engar teikningar opnaðar af mér) |
|---|---|---|
| SET-A | ~116 burðarþolsblöð, verkefni 21031 (`SLN21`) | `...\Yfirferð teikninga\Drawings (images and pdf)\Greiningartest` undir OneDrive-möppu notanda; heimild: CR31 gagnasettaskjal |
| SET-B | 44 blöð „17184-Steypa og stál“ (steypa/stál; ekkert „earthworks“-merki fannst) | `...\Desktop\17184-Steypa og stál` og zip í Downloads; CR31 segir „absent“, CR32 „present“ — CR31 er úrelt |
| SET-C | `case-USK23070155`, 25 PDF / 75 síður (40 native, 35 raster), arkitekta/fjölfaglegt | `C:\Users\goe\Build\drawing-corpus\generalization-1\originals\case-USK23070155` og manifest |

Aðrar heimildir: `REAL_WORLD_CORPUS_MANIFEST.json` (19 mál, 201 skrár; `development` vs `held_out` — `held_out` má aldrei nota í talningar eða mótun reglna); `C:\Users\goe\Build\_teikningayfirferd_benchmarks\` (CR15); umhverfisbreyturnar `BIM_REAL_CR10_ROOT`, `BIM_REAL_CR11_ROOT`, `BIM_REAL_17184_ROOT`, `BIM_CR1_REAL_DB` (TESTING.md). Heimild/leyfi: skjölin kalla öll söfn „authorised for local read-only analysis“; öll vinna á afritum, aldrei send út.

## Sannleiksgrunnur (ground truth) — þrír lagskiptir uppsprettur

1. **Mutation-oracle á einnota afritum (smíðað í Áfanga 2C).** Eins og 115→116 prófið: taka afrit af raunverulegu safni og breyta *einu þekktu atriði*. **Fjarlægja blað** er ókeypis (skráaaðgerð). **Breyta texta inni í blaði** (endurskoðunarstafur, prentað mál, hæðargildi) með PyMuPDF krefst *hagkvæmniprófs fyrst*: breyttir textabútar gætu dregist öðruvísi út en frumtextinn, svo aðeins uppskriftir sem endurheimtast sem sami texti á sama stað eru notaðar. Keyra greiningu og mæla: fannst það (næmi), hvað annað kom upp (falsk jákvæð), og hvort hafnað var rétt þegar breytingin var utan gildissviðs. Geyma uppskriftir (ekki PDF) í `tools/`. Þetta mælir *næmi í raunverulegu samhengi* sem engin núverandi gögn gera.
2. **Eigandamerkt viðmiðunarsafn (aðgerð eiganda, ekki kóði).** 30–50 athugasemdir/samanburðir á SET-A/B/C sem tæknimaður (sá sem fékk USB) merkir sem *raunveruleg / ekki raunveruleg / óljós* í forritinu sjálfu — ákvarðanir í `review_events` verða merkin. Með Áfanga 2B má reikna nákvæmni (samþykkt/(samþykkt+hafnað)) og tíma á athugasemd. Þetta er **fyrsta óháða mælingin**; öll fyrri „ground truth“ eru höfundarmerkt.
3. **Hlutlægar innri mælingar** sem þurfa ekki mannlegt merki: hlutfall hafnana eftir ástæðum, fjöldi vísvitandi frestana, endurtekningarhæfni (sama safn tvisvar → sömu fingraför), flutningshlutfall ákvarðana (Áfangi 3).

## Mælikvarðar (ákveðnir á hverju safni og hverri útgáfu)

| Mælikvarði | Hvernig mældur | Heimild |
|---|---|---|
| Raunverulegar, aðgreindar, uppruna-studdar villur fundnar | Samþykktar athugasemdir í eigandamerktu safni; aðgreindar eftir fingrafari/fullyrðingu | 2B + eigandamerki |
| Hæf tilvik sem misstust (recall) | Mutation-oracle: fjöldi settra breytinga sem ekki fundust | Mutation-uppskriftir |
| Falsk jákvæð | Hafnaðar athugasemdir/skoðaðar alls, ásamt ástæðu | 2B |
| Tími yfirfarenda á athugasemd | Miðgildi og P90 bils milli ákvarðana (lotumörk 10 mín.) | 2B (ef tímastimplar nothæfir) |
| Nákvæmni sönnunarstaðsetningar | Hlutfall opnaðra athugasemda þar sem svæði er í sjónmáli án flakks (handvirk úrtök 20) | Áfangi 1 |
| Þekja gildra athugana | Hlutfall hæfra para/lína sem komust í athugun vs hafnað með ástæðu (t.d. R-J1: 114 hæfar vs 389 hafnaðar) | Núverandi mælar í `analysis_coverage.py` |
| Óljós tilvik rétt frestað | Hlutfall mutation-tilvika utan gildissviðs sem vélin hafnar/fresta frekar en flaggar | Mutation-uppskriftir |
| Árangursrík þverblaða samsvörun | Fjöldi yfirfarenda-staðfestra samsvarana sem breyttu niðurstöðu (Áfangi 5) | 5.1 |
| Þverfagleg athugun með opinbert sönnunarefni | **Ekki mælanlegt í dag** (engin safn) | CR13/14 |
| Varðveisla og stöðugleiki yfirferðar | Hlutfall ákvarðana sem flytjast rétt; DB-hash óbreytt á gamalli keyrslu | Áfangi 3 |
| Keyrslutími | Heildartími og áfangar á SET-A (116) og SET-C (75); skrá sérstaklega rastar-OCR | Bridge-skrár |

**Skilyrði:** Hver árangursfullyrðing í skýrslu eða skjölum þarf að nefna safn, útgáfu, aðferð og hvort sannleikur er óháður. Fullyrðing án óháðs sannleiks verður að heita „engin ósamræmi fannst“, ekki „engin villa til“.

---

# HLUTI 8 — Hvað á EKKI að smíða (enn)

| Hugmynd | Hvers vegna ekki |
|---|---|
| Almenn „sama stak“ rökræna (physical instance) eða slökun á hliðum til að fá fleiri niðurstöður | Rangt „sama stak“ er alvarlegri en engin niðurstaða; GENERALIZATION_5 P6/P7 blokkerað; öryggishlið eru ástæða þess að forritið er traust |
| Sjálfvirk þverfagleg samhæfing (op í burðarvegg vs lagnir o.s.frv.) | Engin native safn með fleiri en einu fagi; PDF-rúmfræði ein sannar ekki rúmsamsvörun; krefst sameiginlegs viðmiðs og samþykkis yfirfarenda sem er ekki til |
| Fleiri OCR-reiknirit/tímakostnaður | Engin mælanleg ávinningur sýndur; rastar-verkfræðiathugun er óstudd; 451–518 s tímar |
| Rastar-línugreining (raster geometry) | Frestað af CR5; engin raunveruleg tilfelli |
| Fleiri AI-veitendur, nýjar mælaborð, ný síðutré | Í bága við forgangsreglu: gildi á hverja einingu; AGENTS bannar „AI sem vörueinkenni“ |
| Endurlífga eða flytja Þátttökumat í framleiðslu | Bundið við eitt safn, óvirkt gegn núverandi útgáfum, rannsóknartæki |
| Sjálfvirk R-C1/R-G1 sjónræn athugun án mannlegs sannprófs | Skráðar sem frestaðar; krefst sjónrænnar sönnunar sem á ekki að vera yfirvald |
| Vélagerð fyrir kerfis-samkvæmni í öllum 389 hafnaðra R-J1 keðjum | Óþekkt hversu margar eiga heildarmál; talning fyrst (Áfangi 8.0) |
| Almenn „staðfesta samsvörun“ fyrir öll viðfangsefni | Fyrst ein sneið (R-J6) með raunverulegu akkeri; endurmeta eftir mælingar |
| Stórar endurskipulagningar á risastórum skrám (`native_dimension_comparison.py` 6772 línur, `nidurstodur.ts` 5674) | Hætta á regressions án gildis; brjóta aðeins upp þegar áfangi þarf það og með hlífðarprófum |
| Prófakerfi sem keyrir allar `snapshots/` skriftur sjálfkrafa | Dýrt og ótengt verkefnagildi; mutation-uppskriftir (HLUTI 7) hafa meira gildi |
| Undirritun/dreifing, uppsetning, nýr uppsetningarforrit | Utan umfangs; eigandi ákveður sérstaklega |
| Nýr „drawing register“ án raunverulegs safns með skrá | Stop/go-skilyrði í Áfanga 4.0 |

---

# HLUTI 9 — Strax næsta aðgerð

**Fyrsti áfangi: ÁFANGI 1 — Yfirferðarvinnuborð (TypeScript eingöngu).**

- **Hvers vegna fyrst:** (1) engin skemabreyting og engin vélarbreyting, svo áhættan á lifandi gögnum (18 gagnagrunnar) er nánast núll; (2) árangur sést strax í forritinu án sannleiksgagna sem eru ekki til; (3) hann leysir þrjá staðfesta núningspunkta (listinn neðst, „næsta“ gengur um ákveðnar, drög aðeins í minni) og færir `focusEvidence` úr Þátttökumati inn í framleiðslu; (4) hann er forsenda þess að Áfangar 3 og 6 geti sýnt sitt gildi; (5) sjálfstæður: engin ósjálfstæði.
- **Hvað DeepSeek breytir:** `findings.ts` (nýr háttur „Óyfirfarið“ og „Næsta óyfirfarna“), `teikningayfirferd.ts` + `viewer.ts` (aðdráttur að sönnunarsvæði í aðalyfirferð), `nidurstodur.ts` (CTA-spjald efst, dálkur „Síða“), `state.ts` (drög í `localStorage`), `i18n.ts` (nákvæmt orðalag), próf í `desktop/scripts/`.
- **Hvernig við vitum að það virkaði:** `npm run typecheck`, `test:review-list`, `test:layout`, `test:analysis`, `test:assistant-context` grænt; í DEV-útgáfu á tilbúnu gagnasetti: Niðurstöður → 1 smellur → fyrsta óyfirfarna opin með sönnunarsvæði í sjónmáli; „Næsta óyfirfarna“ sleppir ákveðnum; drög lifa endurræsingu; orðalag endurgreiningar sýnir rétt að ákvarðanir flytjast ekki sjálfkrafa.
- **Hvers eigandi á að vænta í forritinu:** nýtt spjald „Hefja yfirferð — N óyfirfarnar athugasemdir“ efst á niðurstöðusíðu; nýr listahamur „Óyfirfarið“ sem sjálfgefinn; sönnunargluggi sem birtist þegar í svæðinu sem athugasemdin vísar til; dálkur „Síða“; vísbending „óvistað drög“. **Ekkert nýtt verkfræðilegt innihald** — þetta er hraði og traust, ekki ný greining.

**Næstu skref eftir Áfanga 1** (hver eftir samþykki eiganda): 2A (öryggisafrit) → 3 (flutningur ákvarðana) → 2B (mælingar, má keyra samhliða 2A) → 2C (mutation-oracle; eina leiðin til að mæla næmi) → 4.0 og 5.0 (tvær skrifvarðar talningar, ódýrar og upplýsandi) → 4.1/5.1 eingöngu ef talningin segir GO → 6 → 7 → 9.

**Aðgerðir eiganda sem flýta mest mælingum (utan kóða):** (1) biðja tæknimanninn að merkja 30–50 athugasemdir í forritinu á SET-A/B/C (verður eina óháða sannleiksgrunnurinn); (2) tilkynna hvort eitthvert raunverulegt safn með teikningaskrá er til; (3) tilkynna hvort safn með arkitekt+burðarþolsteikningum (native) er aðgengilegt — án þess verður þverfagleg athugun áfram blokkeruð.

---

## Viðauki — Heimildir og traustsstig

- Undirmenn A–D (Sonnet, skrifvarið): arkitektúr; verkfræðigreining; notendaflæði og PILOT; prófanir og afhending. Skýrslur þeirra eru *ályktanir*; atriði merkt [V] hér eru þau sem ég staðfesti sjálfur í kóða: `drafter_pilot.py` `evaluate_run` hafnar ósamstæðum útgáfum og eignin pinnar gömlum útgáfum (`generalization_5_qualification.json`); `commands.rs` `prepare_fresh_review_run` grein `"changed"` býr til nýja keyrslu; `findings` skema og `finding_fingerprint`; `FindingCandidate.fingerprint`; `page_uid(sha256, index)` í `controller.py`; `drawing_set_review.py` inngangur um að engin teikningaskrá sé til; `_NON_DRAWING_HEADINGS`; `focusEvidence`/`goToNextFinding`/`apply_review`/`apply_review_batch`/`_migrate`/`upsert_finding` eru til á tilgreindum stöðum.
- **Ósannað/ályktað [Á]:** að OCR sé í raun virkt í 0.9.7; að 0.9.7 innihaldi R-J6; að `review_events` hafi nothæfa tímastimpla; að ekki sé sjálfvirkt öryggisafrit annars staðar en í `storage.py`/bridge/Rust (undirmaður leitaði tvisvar, ég staðfesti ekki). Áfangi 2A/2B skipanirnar krefjast þess að DeepSeek staðfesti þetta fyrst.
- Engar teikningar eða gagnagrunnar voru opnaðir; engin gögn send út; engin breyting var gerð á kóða, gagnagrunnum, uppsetningu eða USB. Þetta skjal er eina viðbótin (`docs/`).

---

# HLUTI 10 — Viðbót (2026-11-12): stærðartakmörk fyrir DeepSeek, skipting Áfanga 1 og hlutverk gervigreindarlagsins

## 10.1 Stærðarreglur fyrir hverja DeepSeek-lotu (gilda um allar skipanir hér að ofan)

Fyrri útgáfa af Áfanga 1 hafði sex verkefni. Það er of stórt fyrir eina lotu. Regla héðan í frá: **ein lota = ein hegðun sem hægt er að sannreyna**.

1. Mest 3 frumkóðaskrár og 1 prófskrá breytt; um 200 breyttar línur að hámarki. Ef þarf meira → skipta.
2. **Próf fyrst** (rautt), síðan útfærsla (grænt). Hrein rökfræði (testanleg í `node`) á undan viðmóti.
3. Engin könnun utan nefndra skráa: `Grep` á tákn, lesa mest ~150 línur í einu. Skrárnar eru of stórar til að lesa í heild.
4. Hver lota skilar: breytingaskrá, nákvæm prófaskipun og niðurstöðu, og lista yfir það sem *ekki* var staðfest. Engin sjálfvirk framhaldslota.
5. Skjöl: hver lota bætir einni færslu við `CHANGELOG.md` (ankeruð breyting), skrifar eina `PHASE<id>_ACCEPTANCE.md` og uppfærir `TESTING.md` ef próf bætast við. Víðtækari skjöl (README/ARCHITECTURE) eru uppfærð í lok áfanga, ekki í hverri lotu.

## 10.2 Áfangi 1 skiptist í fjórar lotur

| Lota | Efni | Skrár | Má keyra hvenær |
|---|---|---|---|
| **1A** | Háttur „Óyfirfarið“ + hrein fall `nextUndecidedFinding` + hnappur „Næsta óyfirfarna“ | `findings.ts`, `teikningayfirferd.ts`, `i18n.ts`, `review_list_test.mjs` | Fyrst |
| 1B | Sjálfgefinn háttur þegar til eru óyfirfarnar + CTA-spjald á niðurstöðusíðu + dálkur „Síða“ | `state.ts`, `nidurstodur.ts`, `i18n.ts`, próf | Eftir 1A |
| 1C | Aðdráttur að sönnunarsvæði (`focusEvidence`) í aðalyfirferð | `teikningayfirferd.ts`, `viewer.ts` | Eftir 1B |
| 1D | Varðveisla athugasemdadraga (`localStorage`) + leiðréttur endurgreiningartexti | `state.ts`, `teikningayfirferd.ts`, `i18n.ts` | Eftir 1C |

## 10.3 Gervigreindarlagið — hreinskilið mat og tillaga (ekki enn rannsakað til hlítar)

**Staðreyndir:** forritið virkar án gervigreindar og á að gera það; gervigreind (DeepSeek-veitandi) er valkvæð með samþykki og lykli. Skýrslur (CR22/CR23, [D] í gegnum undirmann B) segja að V2-lagið hafi á 44 blaða keyrslu bætt við 0 nýjum samanburðum og að allar 13 færslur hafi þegar verið til frá V1, ásamt 89 opnum skyldu­spurningum. **Gervigreindarlagið hefur því ekki sannað raunverulegt gildi.** Ég hef ekki rannsakað það í kóða í þessari lotu (`visual_controller.py`, `orchestrator.py`, `vision.py`, `v2_*`); þetta er ónýtt rannsókn, ekki niðurstaða.

**Stefna sem fellur að öryggishliðunum:** gervigreind er *tillögugjafi*, aldrei yfirvald. Hún má leggja til hluti sem vélin getur ekki fundið sjálf — tengingu merkis við snið (`S1-2` ↔ `1 SNIÐ`), hæð N = hæð M, hvaða mál er heildarmál keðju, hvaða blað er teikningaskrá, hvort tvö stöku séu sama stak — og hver tillaga fer sama veg og yfirfarenda-fullyrðing (Áfangi 5): sýnd með sönnunarsvæði beggja vegna, **yfirfarandi staðfestir eða hafnar**, ákveðna vélin reiknar svo (tölur, vik, rúmfræði) og niðurstaðan er merkt með uppruna. Gervigreind setur aldrei `EVID_VERIFIED_FACT` (`evidence_envelope.py`). Gildið er mælt með sömu tólum: mutation-oracle (Áfangi 2C) og eigandamerkt viðmiðunarsafn — **hlutfall tillagna sem yfirfarandi samþykkir og fjöldi staðfestra niðurstaðna sem vélin hefði ekki fundið ein**. Ef það hlutfall er lágt er lagið ekki gilt og á að vera falið.

### Leiðrétting og niðurstaða kóðayfirferðar á gervigreindarlaginu (2026-11-12, undirmaður E, [S] nema annað sé tekið fram)

**Leiðrétting á fyrri texta:** Tölurnar úr CR22/CR23 (V2 bætti við 0 nýjum samanburðum; 13 færslur tvíteknar frá V1; 89 opnar spurningar) eru **ekki** vitnisburður um gervigreind. Þær keyrslur gerðu **0 beiðnir til þjónustuaðila** — þær sýna að ákveðna V2-lagið (án líkans) bætir engu við á 44 blaða safninu. Niðurstaðan „gervigreind bætti engu við“ er því ekki sönnuð; hún er **óprófuð á raungögnum**.

**Staðreyndir:**
- Gervigreind á engan hátt inn í niðurstöður án manns: allt sem hún leggur til endar sem óyfirfarið ráðgefandi atriði; hún getur ekki sett `EVID_VERIFIED_FACT`; V2 lætur ákveðna `skill_dimension` samanburðinn ráða. Enn getur V1-leiðin (`visual_discovery.qualify_potential`) búið til „inquiry“-athugasemd sem byggir aðeins á samkvæmni eigin textabrots líkansins — sú leið er ekki aðgengileg í uppsettu viðmóti en Rust-skipunin `start_analysis` samþykkir `analysis_mode=v1` með `cloud=true`.
- **Allar** mælingar með raunverulegu líkani eru á tilbúnum gögnum: PHASE5J 13/23 réttar (56,5%), 8 falsk jákvæð, líkanið „not ready for autonomy“; PHASE8: fráviksefnið fann ákveðna kerfið, ekki líkanið. Á raunteikningum eru til keyrslur en **enginn mannlegur dómur** á niðurstöðum þeirra. Staðbundna VLM: NO-GO (CORE_AI_3), 0 findings.
- Kostnaður: 116 blaða V1 keyrsla áætlaði 2.156 verkefni → 7.340 með eftirfylgni; $9,53 eytt þegar hlé var gert, spá $26–37. V2 hefur engan 100 blaða mælikvarða. **Engin kostnaðarmörk**: `maxRequests: null` er harðkóðað í `verkefni.ts` (`grantV2Live`), enginn kostnaðaráætlunar­sýning.
- Gagnaflæði: V2 sendir síðumynd/útklipp (ekki útdreginn texta); V1 sendir líka allt að 60 textabúta og fullt teikninganúmer, en samþykkistextinn (`analysis.cloud.explain`) nefnir ekki útdreginn texta. Titilreitir (verkefnisheiti, verkkaupi, heimilisfang, hönnuðir) fara með í myndunum. Samþykki er bundið við SHA-256 allra PDF og verður „stale“ ef efni breytist; lykillinn er DPAPI-geymdur og fer aðeins um umhverfisbreytur barnaferlis.
- Spurningar V2 (`v2_questions`, „skylduspurningar“) hafa **enga leið fyrir mann til að loka/svara þeim**; `review_mutation` nær aðeins yfir athugasemdir.
- Óstaðfest hjá undirmanni: forskrift í `ai_connection.py`, verkefnagaldrarans, og hvort `VisionConfig.from_env`/`BIM_VISUAL_BASE_URL` getur beint lyklinum annað.

**Mat:** Gervigreindarlagið er öruggt að hönnun en **óstaðfest í verðmæti**. Það má ekki auglýsa sem eiginleika fyrr en það hefur verið mælt á raungögnum með mannlegum dómi.

### Gervigreindarspor (AI-1 … AI-3), sjálfstætt frá Áfanga 1–9

| Lota | Efni | Hvers vegna | Háð |
|---|---|---|---|
| **AI-1** | Heiðarleiki og gagnavernd (ENGINN kostnaðarútreikningur eða kostnaðarþak — eigandi hefur afþakkað það): (a) samþykkistexti sem lýsir því sem er raunverulega sent (titilreitir í myndum; í V1 einnig texti/teikninganúmer), (b) loka V1-skýjaleið í Rust fyrir uppsetta útgáfu eða krefjast sama samþykkis, (c) leiðrétta athugasemdir sem segja „automatic“ | Notandinn á að vita hvað fer út; engin falin leið framhjá samþykki | — |
| **AI-2** | **Gildisbúnaður (harness)** í stað mælingar á kostnaði: skilgreind, þröng AI-verkefni (task registry) þar sem vélin er blind í dag — t.d. (1) lesa skönnuð/raster blöð þar sem engin native rúmfræði er, (2) leggja til tengingu *gerðarmerki ↔ snið/mynd* þar sem 301 af 304 tengdum blaðapörum vantar viðfang, (3) útskýra og flokka athugasemd fyrir tæknimann. Hvert verkefni hefur: föst JSON-úttaksskema, vélstaðfestingu (rúmfræði/tölur) á hverri tillögu, og samþykkja/hafna af manni. Mælikvarði er **samþykkishlutfall tillagna á raunblöðum dæmt af tæknimanni** (rétt/rangt/óljóst, úttak úr 2B-tólinu). Gate: <50% samþykkt eða engin tillaga sem vélin gat ekki fundið sjálf → fela verkefnið | Eina leiðin til að svara „skilar gervigreindin raunverulegu gildi?“ | AI-1, 2B, eigandamerking |
| **AI-3** | Tillögugjafi: gervigreind leggur til samsvörun (merki ↔ snið, hæð ↔ hæð, heildarmál keðju, teikningaskrá) í **sömu** `reviewer_assertions` geymslu og Áfangi 5; vélin staðfestir rúmfræði/tölur, maður staðfestir/hafnar | Eina leið þar sem gervigreind eykur það sem forritið getur *sannað* án þess að slaka á hliðunum | Áfangi 5, AI-2 gate = GO |

Ekki enn heimilað/framkvæmt: nein raunveruleg API-köll. Þau bíða AI-1 (heiðarlegur samþykkistexti) og lykils/staðfestingar eiganda á tilteknu blaðasafni. Kostnaðaráætlun/-þak er **ekki** hluti af áætluninni (ákvörðun eiganda 2026-11-12).

### Áfangi 1B — niðurstaða arkitektayfirferðar (2026-11-12)

1B kóðinn er samþykktur (hjálparaðgerðir, `openFindingInReview`, sjálfgefin yfirferðarstaða við val á verkefni, „Hefja yfirferð“ kort; vélvarið `machine_stale` útilokað úr „Óyfirfarið“). DeepSeek stöðvaði sig vegna **fyrirliggjandi galla** sem ég staðfesti í heimildum: `tauri-plugin-dialog` 2.x skiptir `window.confirm` út fyrir `async function` (skilar Promise, alltaf truthy), svo `selectFinding` verndin fyrir óvistaðan athugasemdatexta hefur aldrei virkað í Tauri-appinu. Leiðrétting er áfangi **1B-R** (fyrir 1C).

> **Forgangsröðun uppfærð 2026-11-12:** áfangar 2B, 4.x, 5.x, 6, 7, 9 og AI-1…AI-3 eru nú háðir mælingum í `TEIKNINGAYFIRFERD_ENGINEERING_VALUE_PLAN.md` (Áfangar 0 og 1: auðkennisúttekt og skemmdarprófun). Þetta skjal heldur gildi fyrir áfanga 1–3 (lokið/í gangi); röð áfanga þar á eftir ræðst af hinu skjalinu.

**Næsta rannsóknarskref (úrelt eftir ofangreint; haldið til sögu):** afmarkað, skrifvarið mat á gervigreindarlaginu í kóða (hvað það sendir, hvað það skilar, hvernig niðurstöður tengjast Findings/samanburði). **Að keyra það með raunverulegum teikningum krefst skýrs leyfis eiganda** til að senda efni til DeepSeek-API; það hef ég ekki og geri ekkert slíkt án þess. Mælikvarði má einnig keyra á tilbúnum eða ekki-trúnaðargögnum.

## 10.4 Skipun lotu 1A

Sjá „PROMPT — PHASE 1A“ í lok þessa kafla (ensk, tilbúin til afritunar með PREAMBLE).

## PROMPT — PHASE 1A: "Óyfirfarið" list mode and next-undecided navigation

```text
[PREAMBLE above applies, with the sizing rules of section 10.1: max 3 source files + 1 test file, ~200 changed lines, tests first.]

PHASE 1A — Add an "Óyfirfarið" (undecided) list mode and a "next undecided" action to the Drawing Review list. TypeScript only. No engine, Rust, schema or contract changes.

FILES YOU MAY EDIT (and nothing else): desktop/src/findings.ts, desktop/src/views/teikningayfirferd.ts, desktop/src/i18n.ts, desktop/scripts/review_list_test.mjs. You may READ desktop/src/state.ts and desktop/src/types.ts. Your shell working directory may already be desktop/ — check with pwd before running npm.

VERIFIED CURRENT STATE (re-check with Grep before editing):
- findings.ts exports `type ReviewListMode = "active" | "all" | "rejected"`, `reviewListIncludes(f, mode)`, `reviewListFindings(findings, mode)`, `nextReviewListFinding(findings, mode, currentKey)`, `reviewSelectionAfterMutation`. "active" = every status except "rejected".
- state.ts uses ReviewListMode (field `reviewListMode`, default "active"; `setReviewListMode`). After a saved decision it calls nextReviewListFinding when the saved finding leaves the selected view. Do NOT edit state.ts in this slice; just make sure the new mode works with it.
- teikningayfirferd.ts builds the mode <select id="review-list-mode"> with options active/all/rejected (i18n keys review.list.active / .all / .rejected), has empty-state branches per mode, and `goToNextFinding()` which walks filteredFindings() and wraps with `% length`.
- scripts/review_list_test.mjs imports the helpers from ../src/findings.ts and runs with `node --experimental-strip-types`; its fixtures use statuses "unreviewed", "open", "accepted", "deferred", "resolved", "rejected".
- UI labels: Virkar / Allar / Hafnað.

STEP 0 (decide and report, before coding): Grep the codebase (desktop/src and bim_review_engine/bim_engine/review_mutation.py, review_contract.py) for how the status "open" is defined. If "open" means "not yet decided" treat BOTH "unreviewed" and "open" as undecided; if it means something else (e.g. a machine state), treat only "unreviewed" as undecided. State your finding and decision in the completion report. Put the rule in ONE exported constant or function in findings.ts (e.g. `isUndecided(f)`), used everywhere below.

STEP 1 — TESTS FIRST (red): extend scripts/review_list_test.mjs:
a) reviewListFindings(all, "unreviewed") returns exactly the undecided rows of the existing fixture, in contract order; reviewListIncludes agrees row by row; "active"/"all"/"rejected" results are unchanged.
b) New pure helper `nextUndecidedFinding(findings, currentKey)`: returns the next undecided finding strictly AFTER the current one in contract order, wrapping once to the start; never returns the current finding itself; returns null when no other undecided finding exists; works when currentKey is null (returns the first undecided) or not in the list; ignores rejected, accepted, deferred and resolved rows.
c) In mode "unreviewed", nextReviewListFinding(...) after a finding became "accepted" selects the nearest following undecided row (existing behaviour for rows leaving the view) and returns null when none remain.
Run `npm run test:review-list` and confirm the new assertions FAIL for the right reason.

STEP 2 — IMPLEMENT in findings.ts: extend ReviewListMode with "unreviewed"; extend reviewListIncludes accordingly; add isUndecided and nextUndecidedFinding. Do not change existing behaviour of "active", "all", "rejected".

STEP 3 — UI in teikningayfirferd.ts and i18n.ts:
- Add the option "Óyfirfarið" (key review.list.unreviewed) to the mode select, after "Virkar".
- Add an empty-state branch for the new mode with keys review.list.emptyUnreviewed.title/.body in correct UTF-8 Icelandic (e.g. title "Engar óyfirfarnar athugasemdir", body "Allar athugasemdir í þessu verkefni hafa fengið ákvörðun.").
- Add a button "Næsta óyfirfarna" (key review.nextUndecided) next to the existing "next finding" control, calling a new function that uses nextUndecidedFinding over the findings visible in the CURRENT mode (so it respects the selected view); when null, show a brief non-blocking hint (reuse an existing toast/hint mechanism; do not invent a new one); never silently wrap onto the same finding.
- Keep the existing goToNextFinding and its behaviour untouched.
- i18n: add every new key in the same place and style as neighbouring review.list.* keys. If the project has a key-parity or layout test that checks i18n coverage, run it.

STEP 4 — VERIFY: run, from desktop/: `npm run typecheck`, `npm run test:review-list`, `npm run test:layout`, `npm run test:analysis`, `npm run test:assistant-context`. If test:layout counts a contract total that changed, update it deliberately and say so. Do not run cargo or pytest (nothing there changed).

STEP 5 — DOCS (small): add one anchored entry to CHANGELOG.md (Grep a distinctive recent heading, Edit with context; never read the whole file); add one line to TESTING.md where the review-list test is mentioned (Grep "review_list_test" or "test:review-list"); write PHASE1A_ACCEPTANCE.md at the repo root following the completion-report format. Do not touch README.md, AGENTS.md or ARCHITECTURE.md in this slice.

ENGINEERING / SAFETY CONSTRAINTS: this slice must not change any finding status, save path, expectedRevision logic, the contract, or what "rejected" means; it adds a view and a navigation action only. "Undecided" must never include accepted, deferred, resolved or rejected findings. Do not hide anything from users who choose "Allar".

DONE WHEN: new tests pass and failed before the implementation; all five npm commands green; in the DEV configuration (never the installed app) the new option and button are visible and "Næsta óyfirfarna" skips decided findings — if you cannot run the DEV app in this session, say "UI not run" explicitly in section 5 of the report instead of claiming it works.

Then stop and send the completion report. Do not start Phase 1B.
```

### Arkitektayfirferð á lotu 1A (2026-11-12)

**Niðurstaða: samþykkt.** Diffið (4 skrár, +142/−3) fylgir skipuninni: `isUndecided` er ein skilgreining, `nextUndecidedFinding` er hrein og prófuð (7 jaðartilvik), engin breyting á `state.ts`, `goToNextFinding` eða vistunarleið. Prófanir á köldu: typecheck, review-list, layout 147/147, analysis, assistant-context, localization (skv. skýrslu DeepSeek; ég endurkeyrði þær ekki). **UI var ekki keyrt** — enn óstaðfest.
Athugasemdir sem fylgja í lotu 1B:
1. DeepSeek ákvað að `open` sé *ákvörðun* (staðfest: `REVIEW_OPEN` er sérstök mannleg staða). En `findingStats`/`review_assistant` flokka `unreviewed`+`open` sem „bíður“. Teljarar mega ekki stangast á: 1B-spjaldið notar `isUndecided` og heitir „án ákvörðunar“.
2. `openFindingInReview` (`state.ts`) víkkar aðeins út sýn fyrir *hafnað* í „Virkar“. Ef notandi er í „Óyfirfarið“ (eða „Hafnað“) og opnar ákveðna athugasemd frá niðurstöðusíðu birtist hún í smáatriðum en ekki í listanum, og fyrri/næsta fer á fyrstu röð. Lagað í 1B með hreinu falli.

## PROMPT — PHASE 1B: default undecided view, "start review" card, consistent reveal

```text
[PREAMBLE above applies, with the sizing rules of section 10.1: max 3 source files + 1 test file (additions to i18n.ts do not count), ~200 changed lines, tests first.]

PHASE 1B — Make the undecided view the starting point. TypeScript only. No engine, Rust, schema or contract changes. Phase 1A (isUndecided, nextUndecidedFinding, ReviewListMode "unreviewed", "Næsta óyfirfarna") is already implemented and accepted; do not modify those functions' behaviour.

FILES YOU MAY EDIT: desktop/src/findings.ts, desktop/src/state.ts, desktop/src/views/nidurstodur.ts, desktop/src/i18n.ts (additions only), desktop/scripts/review_list_test.mjs. Check pwd before running npm.

VERIFIED CURRENT STATE (re-check with Grep):
- state.ts: `openFindingInReview(kind, id)` computes `revealRejected = finding?.review_status === "rejected" && state.reviewListMode === "active"`; if true it temporarily sets reviewListMode = "all", calls selectFinding, setView("teikningayfirferd") and emits "reviewList". selectFinding sets the selection regardless of whether the finding belongs to the current list mode. Initial `reviewListMode: "active"` appears in the state object and is reset to "active" when a project/contract is (re)loaded (Grep `reviewListMode = "active"` — roughly the project-switch/contract-load code); `setReviewListMode(mode)` guards dirty drafts.
- nidurstodur.ts builds the Results page by appending sections in order (summarySection, assistantSection, ..., reportSection, then the findings table last). `NON_UNREVIEWED_STATUSES` there is used for the report exclusion notice; do not change it. `statCard(...)` exists for summary cards.
- The Results summary already has a "needs review" statistic computed by findingStats that groups `unreviewed` and `open` together. The new card must NOT reuse that number; it counts `isUndecided` findings only (open counts as a recorded decision, per the 1A decision).

PROBLEM 1 (reveal): if the user opens a finding from Results while reviewListMode excludes that finding (e.g. mode "unreviewed" or "rejected" and the finding is accepted), the detail pane shows it but the list does not, and previous/next jumps to row 0.
PROBLEM 2 (start): the review list always starts in "active" and Results offers no direct "start reviewing" entry; the findings table is the last card on a long page.

STEP 1 — TESTS FIRST (red), in scripts/review_list_test.mjs, for two new PURE helpers in findings.ts:
a) `modeToRevealFinding(finding, mode)`: returns `mode` unchanged when reviewListIncludes(finding, mode) is true; otherwise returns "all". Cover all four modes x statuses unreviewed/open/accepted/deferred/resolved/rejected.
b) `defaultReviewListMode(findings)`: returns "unreviewed" when at least one finding isUndecided, otherwise "active"; empty list -> "active".
Run `npm run test:review-list`; confirm the new assertions fail because the exports are missing.

STEP 2 — IMPLEMENT the two helpers in findings.ts (no change to existing exports).

STEP 3 — state.ts:
- In openFindingInReview replace the rejected-only reveal with `const revealMode = finding ? modeToRevealFinding(finding, state.reviewListMode) : state.reviewListMode;` — if it differs from the current mode, set it before selectFinding, restore it if selectFinding returns false (as the existing code does), and emit "reviewList" after setView as before. Behaviour for the old rejected-in-active case must stay identical.
- Where a project's contract is first loaded or the project changes (the place that currently sets reviewListMode = "active"), set the mode with defaultReviewListMode(contract.findings). Do NOT apply it on later refreshes of the same project/contract (a user's chosen mode must not be overridden when data reloads after saving a decision); find the exact place with Grep and explain your choice in the report. If you cannot find a clean single place, stop and report instead of guessing.

STEP 4 — nidurstodur.ts + i18n.ts: add a compact card at the TOP of the Results page (before the summary section, only when the contract has findings and at least one isUndecided finding): title "Hefja yfirferð", text "N athugasemdir án ákvörðunar" (N from isUndecided over contract.findings), and a primary button "Opna fyrstu óyfirfarnu". The button calls `openFindingInReview` for nextUndecidedFinding(contract.findings, null) after ensuring the list mode will show it (the modeToRevealFinding logic already covers this). When N == 0 do not render the card. Keep the card visually consistent with existing cards/callouts (reuse existing helpers, no new CSS unless unavoidable; if CSS is unavoidable, report it). Do not change the existing summary cards, filters or the findings table. i18n keys: results.startReview.title/.count/.button in the style of neighbouring results.* keys, correct Icelandic UTF-8 and pluralisation handled the way neighbouring count strings are handled (Grep how formatNumber/plurals are used).

STEP 5 — VERIFY from desktop/: `npm run typecheck`, `npm run test:review-list`, `npm run test:layout`, `npm run test:analysis`, `npm run test:assistant-context`, `npm run test:localization`. If a layout/contract total changes, update it deliberately and say so.

STEP 6 — DOCS (small): one anchored CHANGELOG.md entry, one TESTING.md line, PHASE1B_ACCEPTANCE.md. Do not touch README/AGENTS/ARCHITECTURE.

CONSTRAINTS: no change to finding statuses, saving, expectedRevision, the contract, or the meaning of open/rejected; nothing hidden from users of "Allar"; the card is navigation only. Do not add a page-number column or zoom behaviour (that is Phase 1C). If you cannot run the DEV app say "UI not run" explicitly.

DONE WHEN: new tests failed first then pass; all six npm commands green; the completion report lists exactly which line(s) you changed in state.ts and why that location was chosen. Then stop. Do not start Phase 1C.
```

