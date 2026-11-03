# Teikningayfirferð 0.9.2 — þekktar takmarkanir og öryggisstaða

Þetta skjal fylgir stýrðri prófunarútgáfu 0.9.2. Það á að koma í veg fyrir
ofmat á því sem hefur verið staðfest.

## Öryggi og dreifing

- Uppsetningarforritið er **óundirritað** (`NotSigned`). Það er ekki
  öryggisstaðfesting og ekki hægt að dreifa því sem almennri útgáfu.
- Microsoft Defender skannaði uppsetningarforritið og uppsettu forritin á
  eigendavélinni án þess að finna ógn, og engri undantekningu var bætt við.
  Þetta er staðbundin athugun, ekki útgefandavottun.
- Eldri 0.8.3-tætiskrá var áður flokkuð ranglega sem
  `Trojan:Win32/Bearfoos.A!ml` á einni vél. Núverandi 0.9.2-tætiskrá hefur
  hins vegar ekki verið staðfest af Microsoft sem örugg.
- Ef öryggisforrit varar við skránni: stöðvaðu og hafðu samband við eiganda.
  Slökktu ekki á vörnum og bættu ekki við undantekningum.
- Engin sjálfvirk uppfærsla, engin gagnasöfnun og engin skýjabeiðni er í
  þessari útgáfu.

## Staðbundin greining

- Greiningin er staðbundin og ákvarðanabundin. Hún notar ekki API-lykil,
  skýjaþjónustu eða ytri líkön í þessari prófun.
- 44 teikninga sýnissafnið (staðbundið afrit) gaf 44/44 auðkenni, 2.983
  natívar málsetningar, 4/4 OCR-síður, 13 jafna samanburði og 1
  ákvarðanabundna athugasemd.
- 116-teikninga safnið og önnur stór söfn voru ekki keyrð að nýju í þessari
  staðfestingu. Eldri niðurstöður þeirra eru varðveittar en geta verið
  merktar sem saga/úreltar ef uppruni eða útgáfa hefur breyst.

## OCR og skannaðar síður

- OCR er staðbundið og bundið við samþykkt líkön. Það getur lesið texta en
  skönnuð blöð án staðfestrar rúmfræði, mælikvarða og viðfangstengingar gefa
  ekki endilega verkfræðilegan samanburð.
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
- Bæði stjórnendayfirlitið og ítarlega verkfræðiskýrslan nota native Windows
  „Save As“ glugga. Ítarlega skýrslan hefur verið staðfest í uppsettu 0.9.2
  forritinu (47 síður, gild PDF). Ef vistun mistekst á að reyna aftur og láta
  eiganda vita.

## Staðfesting á þessari vél

- Uppfærsla 0.8.3 → 0.9.0 → 0.9.1 → 0.9.2 tókst með venjulegum notendarétti
  (engin stjórnandaréttindi).
- Uppsett vél og OCR-pakki samsvöruðu útgáfuskrá 0.9.2: aðalforrit
  `C540DA47…`, vél `788475A6…`, 128 skrár, þrjú OCR-líkön og
  `QUALIFICATION_AUTHORIZED` staðfest.
- Notendagögnin í `%LOCALAPPDATA%\Teikningayfirferd` voru varðveitt (2.851
  skrá, 18 SQLite-gagnagrunnar, öll integrity-próf „ok“) eftir uppfærslu og
  prófanir. Afrit fyrir hverja uppfærslu eru undir
  `C:\Users\goe\Teikningayfirferd-backups\`.
- Ekkert ytra beiðni var sent í staðbundnu keyrslunum.

## Álagsprófun sem ekki var gerð

- Ekki var keyrð 116-teikninga heildaryfirferð í þessari 0.9.2-staðfestingu.
- Ekki var prófað að stöðva og halda áfram í miðri V2-myndgreiningu á stóru
  safni; aðeins snemma-stopp og ný endurræsing.
- Ekki var prófuð uppsetning á tölvu án fyrri útgáfu í þessari keyrslu.

Ef eitthvað af þessu skiptir máli fyrir prófunina skal láta eiganda vita áður
en ályktað er um árangur.
