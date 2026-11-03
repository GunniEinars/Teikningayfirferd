# Teikningayfirferð — leiðbeiningar fyrir teiknara

Þetta er stutt leiðarvísir fyrir þá sem fá Teikningayfirferð til að fara yfir
teikningasöfn. Forritið er **staðbundið** á Windows: það þarf hvorki API-lykil né
nettengingu til að greina teikningar, svara spurningum eða búa til skýrslur.

> Þessi útgáfa er **tilraunaútgáfa fyrir stýrða prófun** (unsigned). Hún er ekki
> almenn, undirrituð útgáfa. Ekki setja hana yfir aðaluppsetninguna á tölvunni.

## 1. Hvað forritið gerir

- Les PDF-teikningar og skráir teikninganúmer, verkefni, titilblokk og aðrar
  upplýsingar sem prentaðar eru á teikninguna.
- Reiknar út málsetningar, rúmfræði og sambönd milli teikninga á staðbundinn og
  endurtakanlegan hátt.
- Ber saman sömu gerð/þátt á mismunandi teikningum þegar nægjanleg gögn eru til.
- Sýnir niðurstöður sem **athugasemdir** með sönnunargögnum. Þær eru tillögur sem
  þú þarft að yfirfara; forritið merkir ekkert sjálfkrafa sem staðfesta villu.
- Leyfir þér að samþykkja, hafna eða fresta athugasemd og skrifa athugasemd.
- Býr til stjórnendayfirlit og ítarlega verkfræðiskýrslu (PDF).
- Svarar spurningum um **þessa tilteknu yfirferð** út frá skráðum gögnum hennar.

Forritið notar **ekki** gervigreindarlíkan, VLM, talgreiningu eða skýjaþjónustu í
þessari útgáfu. Valfrjáls utanaðkomandi þjónusta er ekki virk nema sérstaklega sé
valin og heimilað; API-lykill einn og sér kveikir ekki á neinu.

## 2. Flytja inn og greina teikningar

1. Opnaðu forritið og veldu **Nýtt verkefni**.
2. Veldu möppu sem inniheldur PDF-teikningarnar. Forritið telur skrárnar og sýnir
   forskoðun.
3. Farðu yfir titilblokkarupplýsingar (verkefni, útgáfu, heiti). Ef eitthvað
   vantar eða er tvírætt er það sýnt; þú getur leiðrétt það.
4. Gefðu verkefninu heiti og veldu **Stofna verkefni og hefja greiningu**.
5. Fylgstu með framvindu: lestur → skráning → greining → myndræn yfirferð.
   Hægt er að stöðva greiningu og halda henni áfram síðar; það sem búið er er
   varðveitt.

Ef þú velur ranga möppu eða hættir við flytjast engar skrár og ekkert verkefni
verður til.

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

## 6. Hvað er ekki tryggt

- **Ekki er hægt að fullyrða að allt ósamræmi finnist.** Þekjan er takmörkuð við
  þau gögn sem prentuð eru á teikningarnar og þau sambönd sem forritið getur
  staðfest.
- **Skannaðar / eingöngu myndrænar teikningar** eru ekki greindar í þessari útgáfu.
  OCR er ekki innifalið í þessari útgáfu; forritið segir það skýrt.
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
  eða myndrænt (þá vantar OCR), hvort titilblokk vantar eða hvort skráin er
  skemmd. Skráðu skráarheiti, blaðsíðu og hvað vantar.
- **Forritið frýs eða lokar sig:** skráðu hvað þú varst að gera, hvaða verkefni
  var opið og hvort skýrslugluggi var opinn. Ekki endurræsa með því að eyða
  verkefninu; gögnin eru varðveitt og hægt er að opna verkefnið aftur.
- **Skýrsla opnast ekki:** opnaðu PDF-skrána beint úr möppunni sem þú valdir.
  Forritið notar sjálfgefið PDF-forrit Windows.
- **Öryggisviðvörun (Defender/SmartScreen):** þessi útgáfa er óundirrituð. Ekki
  slökkva á öryggisvörnum eða bæta við undantekningum nema stjórnandi þíns
  fyrirtækis heimili það. Tilkynntu vandann.

Þegar þú tilkynnir vandamál skaltu láta fylgja: nafn verkefnis, dagsetningu,
skráarheiti/blaðsíðu, hvað þú væntir og hvað gerðist. Ekki senda trúnaðargögn
viðskiptavina í tölvupósti eða á almennan vettvang.

## 8. Staða þessarar prófunarútgáfu

- Uppsetningarforrit: `Teikningayfirferd-Setup-0.5.3-qual-finalpilot1-x64.exe`
- SHA-256:
  `FD96C978E15669C9D7B641A0547570EB828ACE84A34F9B5745EEF249B654B702`
- Stærð: 49.568.551 bæti.
- Óundirritað; ætlað fyrir **stýrða staðbundna prófun** með leyfi.
- Ekki dreifa, setja yfir aðaluppsetningu, merkja eða birta án sérstaks leyfis.
  Ef öryggisstefna fyrirtækisins leyfir ekki óundirritað uppsetningarforrit skal
  stöðva uppsetninguna og tilkynna það.

Nánari tæknileg atriði og það sem enn er óstaðfest eru í
`FINAL_TECHNICAL_DRAFTER_PILOT_DECISION.md`; P4-samþykktin er varðveitt í
`RELEASE_P4_FINAL_INSTALLED_ACCEPTANCE.md`.
