# Teikningayfirferð PILOT — leiðarvísir fyrir tekniteiknara

Þetta er **aðskilin þátttökuútgáfa** (PILOT), ekki venjulega
Teikningayfirferðin (MAIN) og ekki almenn útgáfa. Hún er óundirrituð og ætluð
fyrir stýrða þátttöku á einni Windows-vél, án stjórnandaréttinda.

## 1. Áður en þú byrjar

Þú þarft:

- Windows 11 vinnustöð.
- Uppsetningarforritið `Teikningayfirferd-Pilot-Setup-…x64.exe` frá verkefnastjóra.
- **Leyfilega, staðfesta teikningasafnið** sem verkefnastjóri útvegar. Það fylgir
  ekki uppsetningarforritinu og það má ekki dreifa því án leyfis.
- Engan Python, Git, IDE, lykil eða nettengingu þarf.

Ekki setja þetta upp ef þú hefur ekki fengið leyfi fyrir teikningunum eða ef þú
ert ekki viss um að um PILOT-útgáfuna sé að ræða.

## 2. Uppsetning

1. Keyrðu uppsetningarforritið með venjulegum notandaréttindum (ekki „Run as
   administrator“).
2. Uppsetningin fer í `%LOCALAPPDATA%\Teikningayfirferð PILOT` og býr til
   Start-valmyndarhnappinn **Teikningayfirferð PILOT**.
3. Þú þarft ekki að slökkva á eða fjarlægja MAIN. PILOT er aðskilin uppsetning.

## 3. Hvernig þú staðfestir að þetta sé PILOT en ekki MAIN

- Gluggatitillinn er **Teikningayfirferð PILOT — Þátttökumat**.
- Í Þátttökumati sjást merkin **PILOT-útgáfa** og `installed-pilot`.
- Uppsetningin og Start-valmyndin heita **Teikningayfirferð PILOT**.
- Gögnin liggja í `%LOCALAPPDATA%\Teikningayfirferd-PILOT`, ekki í
  `%LOCALAPPDATA%\Teikningayfirferd` (MAIN).
- Ef glugginn heitir bara „Teikningayfirferð“ eða Start-valmyndin er án „PILOT“,
  ertu líklega í MAIN: lokaðu og opnaðu PILOT úr Start-valmyndinni.

## 4. Teikningasafnið sem þarf

Þátttökumatið notar sex hlutlaus verkefni úr fyrirliggjandi þátttökupakka. Pakkinn
krefst þess að sama leyfilega teikningasafn og verkefnastjóri útvegar sé skráð í
greiningu. Uppsetningin inniheldur **ekki** PDF-teikningarnar.

1. Fáðu frá verkefnastjóra möppuna með leyfilegu PDF-teikningunum (sama safn og
   þátttökupakkið á við).
2. Í PILOT: opnaðu **Verkefni** og búðu til verkefni úr möppunni.
3. Keyrðu **Hefja heildaryfirferð teikninga** og bíddu þar til lestur og
   staðbundin greining er að minnsta kosti að hluta lokið.
4. Ef þú þarft að hætta geturðu valið **Stöðva greiningu**. Ný heildaryfirferð
   sem var stöðvuð getur haldið áfram með **Halda greiningu áfram** eftir
   endurræsingu, þegar greiningin er enn gild og óbreytt. Forritið endurtekur ekki
   þegar unnin verk. Ef **Halda greiningu áfram** er ekki í boði skaltu byrja nýja
   heildaryfirferð; ekki breyta gögnum eða skrám.
5. Opnaðu **Þátttökumat**. Ef safnið passar ekki við pakkann birtir forritið
   skýra villu og leyfir enga vistun. Þá á að fá rétta möppu frá
   verkefnastjóra; ekki má breyta skrám til að komast fram hjá athuguninni.

Ef þú hefur ekki leyfi fyrir teikningunum skaltu ekki hlaða þeim inn og ekki
senda þær áfram.

## 5. Sex verkefnin

Í **Þátttökumat** eru sex hlutlaus verkfræðileg verkefni (G5-Q1–Q6). Fyrir hvert:

1. Lestu spurninguna.
2. Opnaðu **Opna gögn** og skoðaðu upprunateikninguna og markteikninguna í
   tveimur PDF-gluggum. Sum verkefni sýna staðsetningarmörk á báðum teikningum;
   sum sýna mörk aðeins á upprunateikningunni og markteikninguna alla. Það er
   hluti af sönnunargögnunum, ekki vöntun. **Q4** sýnir box utan um prentaða
   kallið á upprunateikningunni og markteikninguna alla; **Q6** er sama gerð.
   Ekki á að búa til mark eða gera ráð fyrir staðfestri millisýnar-tengingu.
3. Svaraðu spurningunni **áður en** þú opnar túlkun kerfisins.
4. Ef þú vilt sjá túlkun kerfisins skaltu smella á **Sýna túlkun kerfisins**.
   Forritið varar við að þetta sé tillaga, ekki rétt svar.
5. Skráðu niðurstöðu þína, raunverulega túlkun, röksemd og hvaða gögn vantaði.
6. Veldu gagnsemi aðstoðar og vissuþrep ef við á.
7. Veldu **Vista drög** ef þú vilt halda áfram síðar, eða **Vista ákvörðun** þegar
   þú hefur lokið verkefninu.

Þú getur leiðrétt fyrri ákvörðun með **Leiðrétta fyrri ákvörðun**. Leiðrétting er
ný færsla; fyrri ákvörðun helst í sögunni. Ef þú veist ekki svarið skaltu velja
**Ófullnægjandi gögn** frekar en að giska.

## 6. Handvirkar og aðstoðaðar mælingar

Neðst í Þátttökumati eru sex mælingar (G5-T1–T6), handvirkar og aðstoðaðar.

1. Lestu viðvörunina og merktu við að mælingin byggi ekki á minni úr fyrri keyrslu.
2. Veldu **Byrja mælingu** rétt áður en þú byrjar.
3. Leystu verkefnið. Veldu **Stöðva mælingu** þegar þú ert búin/n.
4. Skráðu niðurstöðu, mat á réttmæti, hvort verkefnið var stutt, hvaða fullyrðingar
   þú sást, villandi fullyrðingar, gagnlegar áherslur og handvirkar leiðréttingar.
5. Vistaðu mælinguna. Ef þú vilt gera hana síðar skaltu vista drög.

Forritið mælir sjálft heildartímann; sjálfskráður tími er aðeins fyrir það sem þú
mældir ekki með hnappnum. Ekki endurnýta svar úr fyrri keyrslu.

## 7. Vistun og eftir endurræsingu

- Drög, ákvarðanir og mælingar vistast í viðbótarskrá undir
  `%LOCALAPPDATA%\Teikningayfirferd-PILOT\qualification`.
- Þau eru aðskilin frá greiningargagnagrunninum og frá MAIN.
- Þú getur lokað forritinu og haldið áfram síðar; drög og ákvarðanir eiga að
  birtast aftur.
- Ef þú vilt hreinsa þátttökugögn skaltu biðja verkefnastjóra um leiðbeiningar
  áður en þú eyðir nokkru.

## 8. Útflutningur á endurgjöf

1. Í Þátttökumati, veldu **Flytja út samantekt**.
2. Forritið býr til sanitized JSON-samantekt. Hún inniheldur talningar,
   lotuauðkenni, útgáfur og hak, en **ekki** frjálsan texta, skráarslóðir eða
   teikningaupplýsingar.
3. Samantektin er vistuð í `…\Teikningayfirferd-PILOT\qualification\` og slóðin
   birtist í glugganum.
4. Sendu samantektina til verkefnastjóra með þeim hætti sem hann tilgreinir.
   Frjálsi textinn þinn helst á þessari tölvu; hann er ekki í samantektinni.

Samantektin greinir sjálfskráða þátttöku frá sjálfvirkum prófunargögnum. Ef
`status` er `pending_human_reviewer` og `completed_human_decisions` er 0, hefur
engin mannleg þátttaka verið skráð ennþá.

## 9. Hvað má ekki túlka úr niðurstöðunum

- **Jöfn gildi á gerðarstigi** staðfesta aðeins að skráð mæligildi sem voru borin
  saman séu jöfn. Þau staðfesta ekki að um sömu líkamlegu einingu sé að ræða og
  ekki að hönnunin sé rétt.
- **Teikningatilvísanir** (prentuð köll, skýringar) eru leiðsögn/navigation, ekki
  staðfesting á að sama eining eða eiginleiki sé í báðum teikningum. Í þessu
  safni eru 744 skráðar tilvísanir: 289 studd tengsl, 408 óleyst, 45 hafnað og 2
  sjálftilvísanir. 191 atriði þurfa yfirferð; það er þrengra safn, ekki önnur
  heildartala.
- **Staða D** (rúmfræðileg bil) er ekki staðfesting á efnislegri einingu.
- **Staða E** (efnis-/prófílmörk) er tillaga á gerðarstigi, ekki staðfesting á
  tilteknu líkamlegu stykki.
- **Staða F** (svæði-/samsetningartenging) er ekki sama eining og eiginleiki.
- **OCR** er leiðbeinandi nema staðbundin rúmfræði og kvarði staðfesti það; OCR
  eitt og sér er ekki samanburðarhæft.
- **Óleystar útgáfumismunir** eru ekki gallar; þeir eru leiðsögn.
- **Engar athugasemdir** þýða ekki að yfirferðin sé hrein; þekja getur verið að
  hluta og takmarkanir skráðar.
- Þetta forrit er ekki formleg verkfræðileg samþykkt, vottun eða hönnunaryfirlýsing.

## 10. Vandamál og skýrslur

Ef eitthvað virkar ekki:

1. Skráðu nákvæma skref, hvað þú sást og hvenær.
2. Ef hægt er, vistaðu skjámynd af villunni (ekki af trúnaðar-teikningum nema
   leyfi sé fyrir hendi).
3. Í **Niðurstöður** geturðu búið til yfirferðarskýrslu; ekki senda hana út fyrir
   þann hóp sem hefur leyfi.
4. Sendu upplýsingarnar til verkefnastjóra. Forritið gerir engar utanaðkomandi
   beiðnir; ekki reyna að setja upp API-lykil eða tengja þjónustu.

## 11. Að fjarlægja PILOT án þess að snerta MAIN

1. Opnaðu **Settings → Apps → Installed apps** (eða Start-valmyndina) og veldu
   **Teikningayfirferð PILOT**.
2. Veldu **Uninstall**. Þú þarft ekki stjórnandaréttindi.
3. Uppsetningin fjarlægir PILOT-forritið og skráningu þess. Þátttökugögnin undir
   `%LOCALAPPDATA%\Teikningayfirferd-PILOT` geta verið varðveitt; það er aðskilið
   frá MAIN.
4. **Ekki** fjarlægja **Teikningayfirferð** (MAIN) og ekki eyða
   `%LOCALAPPDATA%\Teikningayfirferd`.
5. Ef þú vilt setja PILOT upp aftur skaltu nota sama uppsetningarforrit og sama
   auðkenni; það á ekki að snerta MAIN.

## 12. Það sem þessi útgáfa er ekki

- Hún er ekki undirrituð almenn útgáfa.
- Hún er ekki sjálfvirk mannleg rýni; ákvarðanir eru sjálfskráðar af þér.
- Hún er ekki staðfesting á að MAIN-útgáfan virki á þessari vél; MAIN er
  aðskilin og óbreytt.
- Hún á ekki að senda teikningar eða niðurstöður út fyrir leyfilegan hóp.
