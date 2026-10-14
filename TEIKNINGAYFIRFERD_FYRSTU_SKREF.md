# TEIKNINGAYFIRFERÐ — FYRSTU SKREF OG NOTKUN

Handbók fyrir verkfræðing. Byggð á uppsettu forritinu á þessari tölvu (útgáfa **0.5.12**)
og prófuðu ferli. Öll heiti hnappa og valmynda eru þau sömu og í viðmótinu.

---

## 1. Uppsett útgáfa

- **Uppsett útgáfa:** 0.5.12 (Windows-uppsetning, `Teikningayfirferd.exe`).
- **Uppsetningarpakki:** `Teikningayfirferd-Setup-0.5.12-x64.exe`
  (SHA-256 `FBC4E74E37CA5995A41CF9E310667873627AA9A095BF6AB0802051E0088AFA79`).
  Uppsett var á venjulegan hátt, án stjórnandaréttinda (notandauppsetning):
  ARP-færslan „Teikningayfirferð“ sýnir **0.5.12**.
- **Opna forritið:** Start-valmynd → **Teikningayfirferð**.
  Forritið er einnig á staðnum `C:\Users\<notandi>\AppData\Local\Teikningayfirferð`.
  Start-valmyndarflýtileiðin opnar nákvæmlega þessa uppsettu skrá.
- **Staðfesta útgáfu:** opna **Stillingar** → **Kerfisupplýsingar** → reiturinn
  **Útgáfa forrits** sýnir `0.5.12`. Sama síða sýnir **PyMuPDF** og **Vél innlesanleg**
  (grænt „Í lagi“) sem staðfestir að greiningarvélin fylgir.
- **Nýjar útgáfur:** afhentar sem nýr `.exe` uppsetningarpakki frá þróunaraðila.
  Keyrðu hann venjulega (engin stjórnandaréttindi þarf); hann uppfærir forritið og
  varðveitir verkefni, stillingar, yfirferðarsögu og lykil.

---

## 2. DeepSeek-þjónusta

- Forritið notar **DeepSeek** til myndgreiningar. Greiningarvélin vinnur staðbundið;
  DeepSeek fær aðeins sendar teikningarmyndir þegar heimild hefur verið veitt.
- **Athuga tengingu:** **Stillingar** → **AI-þjónusta** → **Prófa tengingu**.
  - **Uppruni lykils** sýnir hvaðan lykillinn kemur:
    - *Vistaður (örugg geymsla)* — lykill vistaður í forritinu (DPAPI, aðeins þessi
      Windows-notandi getur lesið hann).
    - *Umhverfisbreyta (þróun)* — lykill fenginn úr `DEEPSEEK_API_KEY` á tölvunni.
  - **Tengingarstaða** verður „Tenging virk“ ef lykillinn virkar.
- **Á þessari tölvu:** lykill er þegar til staðar sem notandabreyta (`DEEPSEEK_API_KEY`),
  svo forritið virkar án þess að slá þurfi hann inn aftur. Ef þú vilt geyma hann inni í
  forritinu skaltu líma hann í **DeepSeek API-lykill** og ýta á **Vista lykil**.
- **Endurskrá lykil:** aðeins ef **Tengingarstaða** segir „Enginn API-lykill er stilltur“
  eða „API-lykillinn er ekki gildur“. Þá: límdu nýjan lykil → **Vista lykil** → **Prófa tengingu**.
- **Heimild til að senda teikningar (aðskilin frá lyklinum):** API-lykill einn og sér
  heimilar EKKI sendingu teikninga. Í greiningarspjaldinu þarf að veita
  **Heimild fyrir utanaðkomandi vinnslu** → **Veita heimild fyrir þessu verkefni**.
  Heimildin er **munað** og gildir áfram fyrir óbreyttar teikningar — ekki þarf að
  endurtaka hana fyrir hverja greiningu. Ef skráðum teikningum er breytt (nýjar eða
  breyttar skrár) þarf að staðfesta hana að nýju; viðmótið segir þá til.

---

## 3. Fyrsta verkefnið

1. **Verkefni** → **Nýtt verkefni**.
2. **Veldu teikningamöppu** með því að velja möppu í Windows-glugganum
   (sjálfgefið val: **Stofna með AI** les titilblokkir; **Stofna handvirkt** leyfir
   handvirka skráningu).
3. **Yfirfarðu og staðfestu:** staðfestu eða leiðréttu **Heiti verkefnis**,
   **Verknúmer**, **Fagsvið / AD** og aðra reiti. Ýttu á **Stofna verkefni**.
4. Opnaðu verkefnið (**Opna verkefni**) og í greiningarspjaldinu:
   - veldu **Heildargreining** (öll þrep: lestur, venslagreining, ákvörðunarbundin
     greining og myndgreining með DeepSeek),
   - veittu heimild ef hennar þarf (sjá kafla 2),
   - ýttu á **Hefja heildargreiningu**.
5. **Framvinda greiningar** sýnir skrefin (Lestur og greining, Venslagreining,
   Ákvörðunarbundin greining, Myndgreining) og talningu síðna/athugasemda.
6. **Túlkun á lokastöðu:**
   - **Greiningu lokið** — öllum síðum var fylgt eftir án óleystra atriða.
   - **Greiningu lokið að hluta** — greining kláraðist en sumar síður/verk báru ekki
     fulla yfirferð (t.d. villa í svari frá DeepSeek eða ófullnægjandi gögn). Óleyst
     atriði eru áfram sýnileg til skoðunar; ekkert er þykjast fullklárað.
   - **Stöðvað** — hægt að halda áfram (sjá kafla 6).
   - **Villa** — greiningin stöðvaðist; sjá skilaboð og reyndu aftur.

---

## 4. Vinna með athugasemdir

- **Niðurstöður** sýnir allar athugasemdir valinnar greiningar með síum
  (teikning, tegund, staða yfirferðar, gæði gagna, alvarleiki, framboð uppruna/marks).
- **Vélrænar athuganir:** athugasemdir sem vélin/DeepSeek stingur upp á eru aðeins
  **möguleg misræmi** — ekki staðfest villa. Taflan sýnir **Gæði gagna** og
  **Staða yfirferðar**.
- **Sönnunargögn:** opnaðu athugasemd í **Teikningayfirferð**; vinstri hlið er
  **Upprunateikning**, hægri **Tengd teikning**, með **Staðsetning** (nákvæm/áætluð),
  **Rammi/Punktur/Texti** og **Uppruna gagna**.
- **Ákvörðun yfirferðarmanns:** veldu **Staðfesta**, **Hafna**, **Frekari rannsókn**,
  **Leyst** eða **Óyfirfarið**, skrifaðu **Skýringu yfirferðarmanns** og ýttu á
  **Vista yfirferð**.
- **Yfirferðarsaga** varðveitist sjálfkrafa fyrir hverja athugasemd (hver skráð
  ákvörðun, hver og hvenær). Staða yfirferðar er **ákvörðun manns**; óyfirfarin
  athugasemd er aðeins mögulegt misræmi.

---

## 5. Skýrslugerð (PDF)

1. Í verkefninu: **Yfirferðarskýrsla**.
2. Veldu **Umfang skýrslu**:
   - **Yfirferðarskýrsla — staðfestar niðurstöður**,
   - **Yfirfarnar niðurstöður (staðfestar, hafnaðar, leystar)**,
   - **Allar niðurstöður (þ.m.t. óyfirfarnar tillögur)**.
3. Hakaðu við það sem á að fylgja: **Niðurstöður sem þarfnast frekari rannsóknar**,
   **Óyfirfarnar tillögur gervigreindar**, **Hafnaðar eða leystar niðurstöður**,
   **Streltar niðurstöður**, **Söguskrá yfirferðar**, **Myndrén sönnunargögn (árklippur)**.
4. Ýttu á **Búa til yfirferðarskýrslu**. Windows-glugginn biður um stað og nafn —
   vistaðu. Skýrslan er byggð úr skráðum gögnum verkefnisins; ekkert er sent
   utanaðkomandi og frumteikningum er ekki breytt.
5. **Opna skýrslu** opnar nýju PDF-skýrsluna (eða opnaðu hana úr möppunni).
   Skýrslan endurspeglar raunverulegar athugasemdir vélarinnar, ákvarðanir
   yfirferðarmanns, óvissu og sönnunargögn.

---

## 6. Stöðva og halda áfram

- **Stöðva greiningu** stöðvar keyrsluna. Verk sem voru í vinnslu eru merkt
  endurheimtanlega (aldrei sem lokin) og engin tvíverknaður verður.
- **Halda greiningu áfram** heldur áfram þar sem frá var horfið; þegar verk eru
  þegar kláruð er þeim **ekki** endursend til DeepSeek.
- Lokaðu og opnaðu forritið aftur — verkefni og staða endurhlóðust. Skráðu
  **skýrslu** ef þú vilt festa stöðuna.

---

## 7. Vandamál og úrræði

| Vandamál | Úrræði |
|---|---|
| „Enginn API-lykill er stilltur“ / „API-lykillinn er ekki gildur“ | Stillingar → AI-þjónusta: límdu lykil → **Vista lykil** → **Prófa tengingu**. |
| „Heimild vantar“ eða greining krefst heimildar | Í greiningarspjaldinu: **Veita heimild fyrir þessu verkefni**. |
| Teikning opnast ekki | Athugaðu að skráð skrá sé enn á staðnum; notaðu **Endurtengja möppu** ef mappan hefur færst. |
| DeepSeek beiðni mistekst | Athugaðu **Kerfisupplýsingar** og **Tengingarstöðu**; reyndu **Hefja greiningu** aftur (eða **Halda greiningu áfram**). |
| Greining klárast að hluta | Eðlilegt ef svar frá DeepSeek reyndist ófullnægjandi; skoðaðu óleyst atriði í **Niðurstöður**. |
| Skýrsluvistun mistekst | Reyndu annan stað í Windows-glugganum; athugaðu að skrifheimild sé til staðar. |

---

## 8. Hreint vinnusvæði, afrit og gömlu prófunarverkefnin

- **Afrit var tekið fyrir uppfærslu** í möppuna
  `C:\Users\<user>\bim-backup-20261012-122636\` (verkefnaskrár, stillingar, DPAPI-lykill,
  greiningargagnagrunnur). Frumgögn voru **ekki** færð; afritið er aðeins til öryggis.
- **Uppfærslan varðveitti allt óbreytt (staðfest með SHA-256 fyrir og eftir):**
  verkefnalista, stillingar, DPAPI-lykil og greiningargagnagrunna. Engu var eytt.
- **Gömlu verkefnin** í verkefnalistanum eru öll sýnilega merkt prófun (t.d.
  „(synthetic)“, „Flutt inn …“) og vísa í tímabundnar möppur. Þau eru **disposable**
  en þarf ekki að fjarlægja. Viljir þú hreinsa listann er öruggt að fjarlægja þau
  hvert um sig: **Verkefni** → veldu verkefni → **Eyða verkefni** → staðfestu
  („…Skrárnar á disknum eru ekki fjarlægðar“). Þetta fjarlægir **aðeins skráninguna**;
  það eyðir **hvorki** frumteikningum **né** greiningargagnagrunni.
- **Ekki eyða** möppunni `Drawings (images and pdf)` (teikningasafnið)
  né neinum greiningargagnagrunni. Raunverulega safnið var aðeins skráð yfir
  (skráarnöfn/talning) í þessari undirbúningsvinnu — það var **hvorki opnað né breytt**.
- **Mælt er með einu nýju verkefni** fyrir 116 teikningarnar (kafli 3). Það er stofnað
  í viðmótinu og snertir ekki gömul verkefni.

## 9. Handvirk staðfesting í viðmótinu (fyrir eigandann)

Eftirfarandi er **handvirk** staðfesting. Sjálfvirk músarakstur var ekki mögulegur í
útgáfu-smíðinu (WebView2-fjarlstýring er óvirk í útgáfu), þannig að þessi skref þarf
að fara í gegnum í viðmótinu:

1. **Uppsetning:** Start-valmynd → **Teikningayfirferð** opnar
   „Teikningayfirferð — Yfirferð teikninga“.
2. **Útgáfa:** **Stillingar** → **Kerfisupplýsingar** → **Útgáfa forrits** = `0.5.12`,
   **Vél innlesanleg** = „Í lagi“.
3. **Lykill:** **Stillingar** → **AI-þjónusta** → **Prófa tengingu**; búist við
   **Uppruni lykils** = „Umhverfisbreyta (þróun)“ og **Tengingarstaða** = „Tenging virk“.
4. **Nýtt verkefni:** **Verkefni** → **Nýtt verkefni** → **Veldu teikningamöppu**
   (veldu `Drawings (images and pdf)`) → staðfestu skráninguna → **Stofna verkefni**.
5. **Heimild:** í greiningarspjaldinu → **Heimild fyrir utanaðkomandi vinnslu** →
   **Veita heimild fyrir þessu verkefni** (aðeins eftir að þú hefur staðfest að þú
   megir senda þetta safn til utanaðkomandi vinnslu).
6. **Greining:** veldu **Heildargreining** → **Hefja heildargreiningu**; fylgstu með
   **Framvinda greiningar**.
7. **Stöðva/halda áfram:** **Stöðva greiningu**, svo **Halda greiningu áfram**.
8. **Niðurstöður:** **Niðurstöður** → opna athugasemd í **Teikningayfirferð** →
   **Staðfesta** / **Hafna** / **Frekari rannsókn** / **Leyst** → **Vista yfirferð**.
9. **PDF:** **Yfirferðarskýrsla** → veldu umfang → **Búa til yfirferðarskýrslu** →
   vistaðu (Windows-gluggi) → **Opna skýrslu**.

Vænt stöðumerki: **Greiningu lokið** eða **Greiningu lokið að hluta**; annars
**Stöðvað** eða **Villa**.

## 10. Svör við lykilspurningum

1. **Er nýjasta leiðrétta útgáfan uppsett?** **Já** — 0.5.12 er uppsett; uppsett
   `.exe` (SHA `C13EBDCF…8DFFE`) og innfelld greiningarvél (`bim_bridge.exe`,
   SHA `238EFDE4…7012C`) stemma við byggingarskrána.
2. **Virkar DeepSeek án þess að slá inn lykil aftur?** **Já** — notandabreyta
   `DEEPSEEK_API_KEY` er fyrir hendi og forritið les hana (forgangur:
   vistað > umhverfi). Engrar endurskráningar er þörf.
3. **Má byrja með nýju verkefni án þess að eyða sögulegum gögnum?** **Já** —
   stofnaðu nýtt verkefni (kafli 3/9). Gömul verkefni, gagnagrunnar og teikningar
   haldast óbreytt; uppfærslan var staðfest með óbreyttum SHA-256 fyrir og eftir.
4. **Hvaða hlutar stórvirkni eru óstaðfestir?** Handvirkur músarakstur í útgáfunni
   (mappaval, stöðva/halda áfram, PDF-vistun) — sjá kafla 9. Einnig er raunverulega
   116-teikningasafnið ekki keyrt hér (það er þín fyrsta prófun) og USER-útgáfan er
   aðeins að hluta (ekki smíðuð).
5. **Hvernig er haldið á ófullkominni greiningu?** Hún er sögð heiðarlega
   **„Greiningu lokið að hluta“**; óleyst verk/síður sjást í **Niðurstöður** og
   **Framvinda**. Malformed svar frá DeepSeek er reynt takmarkað (2 tilraunir á verk)
   og ef það tekst ekki er verkið merkt mistókst — það er **aldrei** þykjast fullklárað.
6. **Er forritið tilbúið fyrir fyrstu 116-teikninga prófun þína?**
   **Já, að undanskildum handvirku skrefunum í kafla 9** — sjá lokun kafla 11.

## 11. Lokaniðurstaða

```
TILBÚIÐ AÐ HLUTA — HANDVIRK STAÐFESTING EFTIR (EKKI KRÍTÍSK GALLI)
```

Vélbúnaðar-/bakendaferlið er staðfest (staðbundin greining, heimildarskilyrði,
stöðvun/halda áfram, varðveisla gagna, uppfærsla). Eftir stendur handvirk
samþykkt í viðmótinu (kafli 9) og sú ákvörðun þín að heimila sendingu
teikningasafnsins til DeepSeek.

---

*Þessi handbók lýsir eingöngu því sem prófað var í uppsettu forritinu; engir hnappar
eða valmyndir eru skáldaðar. Músarakstur í útgáfu var ekki staðfestur og er sérstaklega
merktur sem handvirk skref.*
