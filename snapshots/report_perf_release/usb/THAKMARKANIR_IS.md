# Teikningayfirferð 0.9.4 — þekktar takmarkanir og öryggisstaða

Þetta skjal fylgir stýrðri prófunarútgáfu 0.9.4. Það á að koma í veg fyrir
ofmat á því sem hefur verið staðfest.

## Öryggi og dreifing

- Uppsetningarforritið er **óundirritað** (`NotSigned`). Það er ekki
  öryggisstaðfesting og ekki hægt að dreifa því sem almennri útgáfu.
- Microsoft Defender var látinn skanna uppsetningarforrit 0.9.4 á eigendavélinni
  án þess að finna ógn og engri undantekningu var bætt við. Þetta er staðbundin
  athugun, ekki útgefandavottun.
- Eldri 0.8.3-tætiskrá var áður flokkuð ranglega sem
  `Trojan:Win32/Bearfoos.A!ml` á einni vél. Núverandi 0.9.4-tætiskrá hefur ekki
  verið staðfest af Microsoft sem örugg.
- Ef öryggisforrit varar við skránni: stöðvaðu og hafðu samband við eiganda.
  Slökktu ekki á vörnum og bættu ekki við undantekningum.
- Engin sjálfvirk uppfærsla, engin gagnasöfnun og engin skýjabeiðni er í
  þessari útgáfu.

## Skýrslur og afköst

- Ítarlega skýrslan fyrir sama 82-síðna tilbúna sýnissafnið mældist að meðaltali
  **5,64 sekúndur** í uppsettu 0.9.4-vélinni (þrjár keyrslur: 5,57–5,72 s) á
  móti **20,12 sekúndum** í uppsettu 0.9.3-vélinni (18,58–22,50 s). Það er um
  3,6× hraðari textamæling; rauntími fer eftir vélinni, gögnunum og disknum.
- Stjórnendaskýrslan fyrir sama safn mældist 1,62 sekúndur í 0.9.4.
- Skýrslurnar sem 0.9.4-vélin bjó til reyndust innihaldslega óbreyttar miðað við
  0.9.3-vélina: 82 síður, 76 sönnunargögn, sama textauppsetning, sömu myndir,
  sömu teikningar og sama birt mynd. Eini munur á skráarbytum er slembið PDF
  `/ID` auðkenni sem PyMuPDF skrifar í hvert skjal.
- Hraðabati er mældur á tilbúnu sýnissafni, ekki á raunverkefni þessa notanda.
- Bæði stjórnendayfirlitið og ítarlega verkfræðiskýrslan nota native Windows
  „Save As“ glugga. Í 0.9.3-uppsetningunni var vistun staðfest. Í þessari
  0.9.4-staðfestingu voru báðar skýrslur byggðar með uppsettu vélinni, en
  native „Save As“ glugginn var ekki sjálfvirkur í þessari keyrslu; það er
  staðfestingartakmörkun, ekki breyting á skýrsluvélinni. Ef vistun mistekst á
  að láta eiganda vita.

## Fjölval og lotuyfirferð

- Lotuaðgerð er **öll eða engin**. Ef ein valin athugasemd hefur breyst eða
  tilheyrir annarri keyrslu breytist ekkert; þú færð eina skýra villu og þarft
  að endurhlaða og reyna aftur. Það er viljandi öryggishegðun.
- Fjölval er bundið við þá síu sem er virk í Teikningayfirferð. Ef síunni er
  breytt hreinsast valið með tilkynningu. Ef verkefni eða greiningarkeyrslu er
  skipt verður valið ógilt.
- Aðeins er hægt að skrifa eina sameiginlega skýringu fyrir allar valdar
  athugasemdir í einni aðgerð. Ef hún er auð helst fyrra minnisblað hverrar
  athugasemdar. Einstakar skýringar eru áfram breytanlegar í einstakri yfirferð.
- „Leyst“ er yfirferðarstaða, ekki vélræn staðfesting á því að ósamræmi sé
  raunverulegt. Vélræn sönnunargögn og flokkun breytast ekki við lotuaðgerð.
- Uppsetta 0.9.4-forritið var ekki látið skrifa í MAIN-gagnagrunna í þessari
  staðfestingu. Lotuskrifin hafa verið staðfest á aðskildu, tilbúnu afriti í
  fyrri 0.9.3-staðfestingu og skrifhlutinn er óbreyttur í 0.9.4.

## Staðbundin greining

- Greiningin er staðbundin og ákvarðanabundin. Hún notar ekki API-lykil,
  skýjaþjónustu eða ytri líkön í þessari prófun.
- 44 teikninga sýnissafnið (staðbundið afrit) gaf 44/44 auðkenni, 2.983
  natívar málsetningar, 4/4 OCR-síður, 13 jafna samanburði og 1
  ákvarðanabundna athugasemd í fyrri staðfestingu.
- 116-teikninga safnið og önnur stór söfn voru ekki keyrð að nýju í þessari
  staðfestingu. Eldri niðurstöður þeirra eru varðveittar en geta verið merktar
  sem saga/úreltar ef uppruni eða útgáfa hefur breyst.
- Í þessari staðfestingu var 38-athugasemda tilbúna sýnissafnið notað: 4
  teikningar, 38 athugasemdir, 19 yfirfarðar, 18 þarfnast yfirferðar og 2
  staðbundnir samanburðir. Það sýnir varðveislu verkefna og ákvarðana, ekki
  nýja greiningu á raunverkefni.

## OCR og skannaðar síður

- OCR er staðbundið og bundið við samþykkt líkön. Það getur lesið texta en
  skönnuð blöð án staðfestrar rúmfræði, mælikvarða og viðfangstengingar gefa
  ekki endilega verkfræðilegan samanburð.
- Í 0.9.4 var staða OCR staðfest: þrjú samþykkt líkön, `QUALIFICATION_AUTHORIZED`
  merki, `models_verified=true`, `backend_available=true` og
  `state=available` fyrir `offline_full_review`. Engin OCR-ályktun var keyrð í
  þessari staðfestingu og engin skýjabeiðni var gerð.
- Í uppsettu 0.9.3 vélinni var áður keyrð staðbundin OCR á tilbúna skannaða
  sýnissíðu: 1 OCR-svæði var lesið, 1 OCR-málsetning var skráð, hún fékk óháða
  natíva rúmfræði- og mælikvarðastaðfestingu og fór í fyrirliggjandi
  ákvarðanabundinn V1-gerðarsamanburð. Sú hegðun er óbreytt í 0.9.4.
- Ef síða er merkt „takmörkuð“ eða „ófullnægjandi“ þýðir það að ekki var hægt
  að lesa hana að fullu; það er ekki staðfesting á því að hún sé gallalaus.

## Viðmót og vinnuflæði

- Við opnun verkefnis getur stutta stund birst **„Sæki stöðu greiningar…“**.
  Það er hleðsla, ekki niðurstaða. Kortið á ekki að sýna rangt „Greining hefur
  ekki verið keyrð“ eða „staða ekki þekkt“ þegar vistaðar niðurstöður eru til.
- Ef greiningu er stöðvað mjög snemma (í fyrsta lestrarþrepi) og keyrslan var
  ekki stofnuð sem V2-keyrsla getur kerfið ekki haldið henni áfram sem V2.
  Framvindukortið segir þá að hefja eigi nýja heildaryfirferð; það er rétt
  öryggishegðun og gögn tapast ekki.
- Uppsetta 0.9.4-forritið var keyrt á aðskildu, tilbúnu rótarsvæði
  (`BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/`WEBVIEW2_USER_DATA_FOLDER`), ekki á
  MAIN-gögnum.

## Staðfesting á þessari vél

- Uppfærsla 0.9.3 → 0.9.4 tókst með venjulegum notendarétti (engin
  stjórnandaréttindi).
- Fyrir uppfærslu var afrit af `%LOCALAPPDATA%\Teikningayfirferd` búið til:
  2.855 skrár, 664.622.826 bæti, 18 SQLite-gagnagrunnar, öll integrity-próf
  „ok“.
- Uppsett vél og OCR-pakki samsvöruðu útgáfuskrá 0.9.4: aðalforrit
  `C41C3742…`, vél `C729364C…`, 128 skrár, þrjú OCR-líkön og
  `QUALIFICATION_AUTHORIZED` staðfest. Uppsetningarforrit:
  `CE2C17CE…`.
- Eftir uppfærslu voru allir 18 aðal-SQLite-gagnagrunnar byt-identískir við
  afritið; heildarfjöldi var óbreyttur (161 finding, 542 visual finding,
  8 yfirferðarviðburðir). Aðeins SQLite `-wal`/`-shm` hjálparskrár breyttust.
- Staðbundin samningslestur á tilbúnu verkefni sýndi 2 athugasemdir, 1
  samþykkta, 12 samanburði og fulla verkfræðilega þekju; staðbundinn
  spurningaaðstoð svaraði „1 athugasemd hefur verið samþykkt“ í samræmi við
  vistaða stöðu.
- Báðar skýrslur voru byggðar með uppsettu vélinni (6 og 82 síður) og
  afkastamælingin er skráð hér að ofan.
- Ekkert ytra beiðni var sent í staðbundnu keyrslunum.

## Álagsprófun sem ekki var gerð

- Ekki var keyrð 116-teikninga heildaryfirferð í þessari 0.9.4-staðfestingu.
- Ekki var prófað að stöðva og halda áfram í miðri V2-myndgreiningu á stóru
  safni.
- Ekki var keyrð raunveruleg endurgreining í miðri lotu í uppsetta forritinu.
- Ekki var prófuð uppsetning á tölvu án fyrri útgáfu í þessari keyrslu.
- Native „Save As“ glugginn í uppsetta 0.9.4-forritinu var ekki sjálfvirkur í
  þessari keyrslu; skýrsluvélin sjálf var mæld og borin saman við 0.9.3.

Ef eitthvað af þessu skiptir máli fyrir prófunina skal láta eiganda vita áður
en ályktað er um árangur.
