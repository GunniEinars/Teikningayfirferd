# Teikningayfirferð 0.9.4 — leiðbeiningar fyrir teiknara

Þetta er leiðarvísir fyrir þá sem fá Teikningayfirferð til að fara yfir
teikningasöfn. Forritið er **staðbundið** á Windows: það þarf hvorki API-lykil né
nettengingu til að greina teikningar, svara spurningum eða búa til skýrslur.

> Þessi útgáfa er **óundirrituð tilraunaútgáfa fyrir stýrða prófun**. Hún er ekki
> almenn, undirrituð útgáfa og á ekki að dreifa henni út fyrir umsamið prófunar-
> umhverfi. Uppsetningin er fyrir núverandi notanda og krefst ekki
> stjórnandaréttinda.

## 1. Hvað forritið gerir

- Les PDF-teikningar og skráir teikninganúmer, verkefni, titilblokk og aðrar
  upplýsingar sem prentaðar eru á teikninguna.
- Reiknar út málsetningar, rúmfræði og sambönd milli teikninga á staðbundinn og
  endurtakanlegan hátt.
- Ber saman sama gerð/þátt á mismunandi teikningum þegar nægjanleg gögn eru til.
- Notar staðbundið OCR fyrir skannaðar síður þegar það er tiltækt; OCR-texti einn
  sér er ekki nægileg sönnun fyrir verkfræðilegum samanburði.
- Sýnir niðurstöður sem **athugasemdir** með sönnunargögnum. Þær eru tillögur sem
  þú þarft að yfirfara; forritið merkir ekkert sjálfkrafa sem staðfesta villu.
- Leyfir þér að samþykkja, hafna, fresta eða merkja athugasemd sem leysta og
  skrifa athugasemd.
- Leyfir þér að velja margar athugasemdir og beita einni yfirferðarákvörðun á
  allar í einni aðgerð, með staðfestingu og nákvæmri talningu.
- Býr til stjórnendayfirlit og ítarlega verkfræðiskýrslu (PDF).
- Svarar spurningum um **þessa tilteknu yfirferð** út frá skráðum gögnum hennar.

Forritið notar **ekki** gervigreindarlíkan, VLM, talgreiningu eða skýjaþjónustu í
þessari útgáfu. Valfrjáls utanaðkomandi þjónusta er ekki virk nema sérstaklega sé
valin og heimiluð; API-lykill einn og sér kveikir ekki á neinu.

## 2. Flytja inn og greina teikningar

1. Opnaðu forritið og veldu **Nýtt verkefni**.
2. Veldu möppu sem inniheldur PDF-teikningarnar. Forritið telur skrárnar og sýnir
   forskoðun.
3. Farðu yfir titilblokkarupplýsingar (verkefni, útgáfu, heiti). Ef eitthvað
   vantar eða er tvírætt er það sýnt; þú getur leiðrétt það.
4. Gefðu verkefninu heiti og veldu **Stofna verkefni og hefja greiningu**.
5. Fylgstu með framvindu: lestur → skráning → greining → myndræn yfirferð.

### Stöðva og halda áfram

- Ef greining er stöðvuð í **V2-verkfræðikeyrslu** er hægt að velja
  **Halda greiningu áfram**; það sem búið er varðveitist.
- Ef keyrsla var stofnuð án V2-verkfræði (t.d. stöðvuð mjög snemma í fyrsta
  lestrarþrepi) getur forritið ekki haldið henni áfram sem V2. Þá segir
  framvindukortið skýrt að **hefja eigi nýja heildaryfirferð**. Það er rétt
  hegðun, ekki villa; upprunalegu gögnin tapast ekki og nýja keyrslan endurnýtir
  þann lestur sem þegar er til.
- Á meðan verið er að sækja stöðu greiningarinnar birtist stutta stund
  **„Sæki stöðu greiningar…“**. Það er hleðsla, ekki niðurstaða. Kortið á ekki að
  sýna „Greining hefur ekki verið keyrð“ eða „staða ekki þekkt“ þegar vistaðar
  niðurstöður eru til.

## 3. Skoða athugasemdir og sönnunargögn

- **Niðurstöður** sýnir yfirlit: fjölda teikninga, athugasemda, þeirra sem þarfnast
  yfirferðar og þeirra sem eru yfirfarnar.
- Smelltu á athugasemd til að opna **Teikningayfirferð**. Þar sérðu upprunateikningu
  og tengda teikningu hlið við hlið, með merkingum á þeim stað sem sönnunargögnin
  vísa til.
- Athugasemdin segir hvaða gerð/þáttur á í hlut, hvaða gildi fundust og hvers
  vegna þau eru borin saman. Hún er **vísbending**, ekki staðfesting.
- Veldu **Staðfesta sem raunverulega athugasemd**, **Hafna — á ekki við** eða
  **Þarfnast frekari rannsóknar**, skrifaðu athugasemd ef þú vilt og vistaðu.
  Ákvörðunin varðveitist þótt forritinu sé lokað og opnað aftur.

### 3.1 Velja margar og lotuyfirferð

1. Veldu **Velja margar** við hliðina á síunni. Gátreitur birtist við hverja
   athugasemd og tækjastika ofan við listann.
2. Veldu athugasemdir:
   - venjulegur smellur velur/afvelur eina;
   - **Ctrl+smellur** bætir við eða fjarlægir eina;
   - **Shift+smellur** velur samhangandi bil frá síðasta vali;
   - **Ctrl+Shift+smellur** bætir bilinu við fyrra val;
   - **Ctrl+A** velur allar sýnilegar athugasemdir þegar listinn hefur fókus;
   - **Space** velur/afvelur fókusröðina; örvar færa fókus án vals;
   - **Escape** hreinsar val; annað Escape lokar fjölvali.
3. Veldu **Staðfesta**, **Hafna**, **Frekari rannsókn** eða **Leyst** á
   tækjastikunni.
4. Í staðfestingarglugganum sérðu nákvæman fjölda þeirra sem breytast og þeirra
   sem eru þegar í þeirri stöðu. Þú getur skrifað eina sameiginlega skýringu;
   hún er skráð á hverja athugasemd fyrir sig. Ef hún er auð helst fyrra
   minnisblað hverrar athugasemdar.
5. Veldu **Framkvæma á N**. Aðgerðin er öll eða engin. Ef ein athugasemd hefur
   breyst í millitíðinni breytist ekkert og þú færð skýra villu; endurhlaða skal
   og reyna aftur.

Fjölval breytir ekki vélrænum sönnunargögnum, samanburðarreglum eða flokkun.
Yfirferðarákvörðun er alltaf mannleg. `Leyst` er yfirferðarstaða, ekki vélræn
staðfesting á ósamræmi.

## 4. Spyrja spurninga um yfirferðina

Í **Niðurstöðum** er reiturinn **Spyrja um yfirferðina**. Þar geturðu spurt á
íslensku eða ensku, t.d.:

- „Hvað fannst í yfirferðinni?“
- „Hversu margar athugasemdir fundust?“
- „Hvað er eftir að yfirfara?“
- „Hvaða teikningar eru með óleyst atriði?“
- „Var OCR notað?“
- „Hvað er þessi athugasemd?“ (þegar athugasemd er valin)
- enskar útgáfur, t.d. „What did the review find?“, „How many findings were
  found?“ og „Was OCR used?“ — svörin eru áfram á íslensku.

Ef athugasemd eða samanburður er valinn geturðu spurt stuttar
framhaldsspurningar eins og „Af hverju?“, „Hvaða gögn?“ eða „Opnaðu“; þær eru
svaraðar úr þeirri færslu. **Veldu færsluna fyrst** — forritið giskar ekki á
hvaða færslu þú áttir við og svarar ekki öllu verkefninu í staðinn.

Svörin eru reiknuð úr skráðum gögnum þessarar yfirferðar. Ef þú velur aðra
athugasemd hreinsast fyrra svar og samhengið fylgir nýju vali. Forritið svarar
ekki út frá öðru verkefni eða annarri keyrslu.

## 5. Búa til skýrslur

1. Farðu í **Niðurstöður** og finndu skýrslukortið.
2. Veldu umfang (t.d. allar niðurstöður eða aðeins yfirfarnar), tegund
   (stjórnendayfirlit eða ítarleg verkfræðiskýrsla) og snið.
3. Veldu **Búa til yfirferðarskýrslu**, veldu stað og heiti í Windows-glugganum og
   vistaðu.
4. Ef samnefnd skrá er til biður Windows um staðfestingu áður en henni er skrifað
   yfir. Það er eðlileg hegðun.
5. Skýrslan er vistuð á þann stað sem þú valdir. Hún er byggð úr skráðum gögnum
   verkefnisins á þessari tölvu; engu er sent utanaðkomandi og upprunateikningum
   er ekki breytt.
6. Bæði stjórnendayfirlitið og ítarlega verkfræðiskýrslan nota sama native
   Windows-vistunarglugga. Ítarlega skýrslan hefur verið staðfest í uppsettu
   0.9.0/0.9.2 forritinu; í 0.9.3 var hún byggð með uppsettu vélinni (82 síður).
   Í 0.9.4 var hún byggð með uppsettu vélinni á sama 82-síðna sýnissafni og
   mældist að meðaltali **5,64 s** á móti **20,12 s** í 0.9.3 (um 3,6× hraðari),
   með sama innihaldi og sömu birtum síðum. Native „Save As“ í uppsettu 0.9.4
   var ekki sjálfvirkur í þessari keyrslu; hann var staðfestur í 0.9.3 og
   skýrsluvélin er óbreytt.

## 6. Hvað er ekki tryggt

- **Ekki er hægt að fullyrða að allt ósamræmi finnist.** Þekjan er takmörkuð við
  þau gögn sem prentuð eru á teikningarnar og þau sambönd sem forritið getur
  staðfest.
- **OCR er innifalið en er ekki fullkomin skönnunargreining.** OCR getur lesið
  texta; skönnuð blöð án staðfestrar rúmfræði, mælikvarða og viðfangstengingar
  gefa ekki endilega verkfræðilegan samanburð. Síða sem er merkt „takmörkuð“ eða
  „ófullnægjandi“ er ekki fullgreind.
- **Verkfræðileg samanburðargreining getur verið ófullbúin.** Ef forritið segir
  „ÓLOKIÐ“ eða „Hlutaþekja“ þýðir það að ekki tókst að binda öll atriði. Það er
  takmörkun, ekki vinnsluvilla, og krefst yfirferðar eða betri gagna.
- **Staðsetning sönnunargagna** er nákvæm þegar hún kemur úr textalagi PDF;
  annars er hún merkt „áætluð“ og er ekki nákvæm.
- **Niðurstöður eru tillögur.** Þú þarft að staðfesta þær með faglegri yfirferð.
  Forritið er ekki staðgengill fyrir verkfræðilegt mat.
- **Aðstoðin hefur ekki sjálfvirkt samtalminni.** Hún svarar stuttri
  framhaldsspurningu aðeins úr færslu sem þú valdir; hún getur ekki vísað í
  fyrri umræðu án vals og klofnar ekki samsettar spurningar í marga hluta.
- Forritið á ekki að vera notað sem eina heimild um öryggi, styrk eða samræmi
  mannvirkis.

## 7. Ef eitthvað fer úrskeiðis

- **Röng athugasemd:** hafnaðu henni með skýringu í yfirferðinni. Skráðu hvaða
  teikning og hvaða gildi eiga í hlut.
- **Vantar útdrátt / teikning kemur ekki fram:** athugaðu hvort PDF-ið er skannað
  eða myndrænt (þá þarf OCR), hvort titilblokk vantar eða hvort skráin er
  skemmd. Skráðu skráarheiti, blaðsíðu og hvað vantar.
- **Forritið frýs eða lokar sig:** skráðu hvað þú varst að gera, hvaða verkefni
  var opið og hvort skýrslugluggi var opinn. Ekki endurræsa með því að eyða
  verkefninu; gögnin eru varðveitt og hægt er að opna verkefnið aftur.
- **Skýrsla opnast ekki:** opnaðu PDF-skrána beint úr möppunni sem þú valdir.
  Forritið notar sjálfgefið PDF-forrit Windows.
- **Öryggisviðvörun (Defender/SmartScreen):** þessi útgáfa er óundirrituð. Ekki
  slökkva á öryggisvörnum eða bæta við undantekningum nema stjórnandi þíns
  fyrirtækis heimili það. Tilkynntu vandann.
- **Staða greiningar sýnir hleðslu:** bíddu í nokkrar sekúndur. Ef hún helst á
  „Sæki stöðu greiningar…“ skaltu loka og opna verkefnið aftur; vistaðar
  niðurstöður eru ekki hreinsaðar.

Þegar þú tilkynnir vandamál skaltu láta fylgja: nafn verkefnis, dagsetningu,
skráarheiti/blaðsíðu, hvað þú væntir og hvað gerðist. Ekki senda trúnaðargögn
viðskiptavina í tölvupósti eða á almennan vettvang.

## 8. Staða þessarar prófunarútgáfu

- Útgáfa: **0.9.4**
- Uppsetningarforrit: `Teikningayfirferd-Setup-0.9.4-x64.exe`
- SHA-256:
  `CE2C17CE360391922C2903EEA3D97E355D00300CD642DE7034DBD5A8CF349B08`
- Stærð: 342.716.014 bæti.
- Óundirritað; ætlað fyrir **stýrða staðbundna prófun** með leyfi.
- Nýtt í 0.9.4: hraðari textamæling skýrslna (ítarlega skýrslan 3,6× hraðari á
  sama sýnissafni; innihald óbreytt). Fjölval og lotuyfirferð frá 0.9.3 og allt
  eldra vinnuflæði er óbreytt.
- Ekki dreifa, setja yfir aðaluppsetningu á annarri vél, merkja eða birta án
  sérstaks leyfis. Ef öryggisstefna fyrirtækisins leyfir ekki óundirritað
  uppsetningarforrit skal stöðva uppsetninguna og tilkynna það.

Nánari tæknileg atriði og það sem enn er óstaðfest eru í
`REPORT_PERF_RELEASE_ACCEPTANCE.md`, `BULK_REVIEW_RELEASE_ACCEPTANCE.md`,
`FINAL_UI_TRUTH_AND_PILOT_POLISH_2026-11-03.md` og
`FINAL_090_OWNER_INSTALL_AND_USB_HANDOFF.md`.
