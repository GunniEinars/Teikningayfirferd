# Teikningayfirferð 0.9.4 — leiðbeiningar fyrir teiknara

Þessi mappa inniheldur eitt uppsetningarforrit fyrir stýrða, staðbundna prófun:

| Skrá | SHA-256 | Stærð |
|---|---|---|
| `Teikningayfirferd-Setup-0.9.4-x64.exe` | `CE2C17CE360391922C2903EEA3D97E355D00300CD642DE7034DBD5A8CF349B08` | 342.716.014 bæti |

Forritið er **óundirritað** (NotSigned). Þetta er innri tilraunaútgáfa fyrir
tiltekinn teiknara, ekki almenn dreifing. **0.9.4 er ætluð útgáfan**; eldri
0.9.3-mappan hefur verið fjarlægð af USB-inu eftir að nýja afritið var staðfest.

Þessi útgáfa gerir textamælingu skýrslna hraðari. Ítarlega skýrslan fyrir sama
82-síðna sýnissafnið mældist að meðaltali 5,64 sekúndur í uppsettu 0.9.4-vélinni
á móti 20,12 sekúndum í uppsettu 0.9.3-vélinni (um 3,6× hraðari). Síðufjöldi,
texti, staðsetning texta, myndir, teikningar og birtar síður reyndust óbreytt.
Allt eldra vinnuflæði — staðbundin OCR, natívar samanburður, fjölval og
lotuyfirferð, einstök yfirferð, skýrslur og staðbundinn spurningaaðstoð — er
áfram í forritinu.

## Áður en uppsetning hefst

1. Lokaðu Teikningayfirferð ef hún er opin.
2. Taktu afrit af `%LOCALAPPDATA%\Teikningayfirferd` (verkefni, stillingar,
   gagnagrunnar) á aðra staðsetningu. Ekki eyða því.
3. Gakktu úr skugga um að nægt pláss sé á disknum (u.þ.b. 1 GB).

## Uppsetning

1. Keyrðu `Teikningayfirferd-Setup-0.9.4-x64.exe` venjulega (tvífaldur smellur).
2. Uppsetningin er fyrir núverandi notanda og krefst ekki stjórnandaréttinda.
3. Ekki velja neinn „eyða notendagögnum“ valkost. Uppfærslan á að varðveita
   `%LOCALAPPDATA%\Teikningayfirferd` og alla verkefnagagnagrunna.
4. Ef Windows eða öryggisforrit varar við óundirrituðu forriti: stöðvaðu
   uppsetninguna og hafðu samband við eiganda. Slökktu ekki á öryggisvörnum og
   bættu ekki við undantekningum.

## Eftir uppsetningu

1. Opnaðu Teikningayfirferð.
2. Athugaðu að uppsett útgáfa sé **0.9.4** (í eiginleikum forritsins eða
   `%LOCALAPPDATA%\Teikningayfirferð\Teikningayfirferd.exe`).
3. Athugaðu að fyrri verkefni sjáist áfram og að fyrri yfirferðarákvarðanir
   séu til staðar.
4. Staðbundin OCR á að vera tiltæk án API-lykils. Engin teikningagögn eru send
   út.

## Skýrslur

- **Stjórnendaskýrsla** er stutt yfirlit.
- **Ítarlega skýrslan** er verkfræðilega ítarleg og getur orðið stór (mörg
  tugi síðna). Í 0.9.4 er hún verulega hraðari að búa til en í 0.9.3, en
  rauntími fer eftir vélinni og gögnunum.
- Bæði skýrslugerðin notar native Windows „Save As“ glugga. Ef vistun mistekst
  eða glugginn opnast á óviðkomandi stað: hættu við, opnaðu aftur og láttu
  eiganda vita. Ekki vista skýrslu í óæskilega möppu.

## Fjölval og lotuyfirferð

1. Opnaðu verkefni og farðu í **Teikningayfirferð**.
2. Veldu **Velja margar** við hliðina á síunni (Virkar / Allar / Hafnað).
3. Veldu athugasemdir:
   - venjulegur smellur velur eða afvelur eina athugasemd;
   - **Ctrl+smellur** bætir við eða fjarlægir eina án þess að hreinsa annað val;
   - **Shift+smellur** velur samhangandi bil frá síðasta vali;
   - **Ctrl+Shift+smellur** bætir bilinu við fyrra val;
   - **Ctrl+A** velur allar sýnilegar athugasemdir þegar listinn hefur
     lyklaborðsfókus;
   - **Space** velur/afvelur fókusröðina; örvar færa fókus án þess að breyta
     valinu;
   - **Escape** hreinsar val; annað Escape lokar fjölvali.
4. Veldu eina af fjórum aðgerðum: **Staðfesta**, **Hafna**,
   **Frekari rannsókn** eða **Leyst**.
5. Í staðfestingarglugganum sérðu nákvæmlega hve margar athugasemdir breytast og
   hve margar eru þegar í þeirri stöðu. Hægt er að skrifa eina sameiginlega
   skýringu yfirferðarmanns. Ef hún er auð heldur hver athugasemd sínu fyrra
   minnisblaði.
6. Veldu **Framkvæma á N**. Aðgerðin er annaðhvort öll eða engin: ef ein
   athugasemd hefur breyst í millitíðinni breytist ekkert og þú færð skýra
   villu. Endurhlaða skal þá og reyna aftur.
7. Athugasemdirnar sem breyttust sjást strax með nýrri stöðu; aðrar eru
   óbreyttar. Ákvörðunin varðveitist eftir endurræsingu.

**Mikilvægt:** Fjölvalið er aðeins verkfæri til að velja margar athugasemdir.
Það breytir ekki vélrænum sönnunargögnum, samanburðarreglum eða því hvað
forritið telur mögulegt „ósamræmi“. Yfirferðarákvörðun er alltaf mannleg.

## Staða greiningar og endurupptaka

- Við opnun verkefnis getur stutta stund birst **„Sæki stöðu greiningar…“**.
  Það er hleðsla, ekki niðurstaða.
- Ef greining var stöðvuð snemma og keyrslan var ekki stofnuð sem V2-keyrsla
  segir framvindukortið að **hefja eigi nýja heildaryfirferð**. Það er rétt
  öryggishegðun; gögn tapast ekki og nýja keyrslan endurnýtir lesturinn.
- Ef keyrsla er V2-keyrsla og hægt er að halda áfram birtist
  **Halda greiningu áfram** sem virkur valkostur.

## Staðfesting á tætiskrá

Opnaðu PowerShell í þessari möppu og keyrðu:

```powershell
Get-FileHash .\Teikningayfirferd-Setup-0.9.4-x64.exe -Algorithm SHA256
```

Niðurstaðan á að vera:

```text
CE2C17CE360391922C2903EEA3D97E355D00300CD642DE7034DBD5A8CF349B08
```

## Ef uppsetning mistekst

- Lokaðu forritinu og keyrðu uppsetningarforritið aftur.
- Ef uppfærsla mistekst: notaðu afritið af
  `%LOCALAPPDATA%\Teikningayfirferd` og hafðu samband við eiganda áður en
  frekari aðgerðir eru gerðar.
- Upphaflega 0.8.3 uppsetningarforritið fylgir ekki þessari möppu; eigandinn
  hefur það og getur látið það fylgja ef þörf krefur.

## Stýrð prófun

Þessi útgáfa er ætluð til að prófa staðbundna greiningu, OCR, samanburð,
fjölval og lotuyfirferð, skýrslur og spurningaaðstoð. Skráðu hvað bar saman og
hvað bar ekki saman og sendu eiganda. Sjá `THAKMARKANIR_IS.md`.
