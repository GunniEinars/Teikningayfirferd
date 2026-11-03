# Teikningayfirferð 0.9.2 — leiðbeiningar fyrir teiknara

Þessi mappa inniheldur eitt uppsetningarforrit fyrir stýrða, staðbundna prófun:

| Skrá | SHA-256 | Stærð |
|---|---|---|
| `Teikningayfirferd-Setup-0.9.2-x64.exe` | `7B2DC42B82724F670D9118E35E446D8CE7E450631952ABBAA834507CF12EF47B` | 342.339.279 bæti |

Forritið er **óundirritað** (NotSigned). Þetta er innri tilraunaútgáfa fyrir
tiltekinn teiknara, ekki almenn dreifing.

## Áður en uppsetning hefst

1. Lokaðu Teikningayfirferð ef hún er opin.
2. Ef eldri útgáfa er þegar uppsett: taktu afrit af
   `%LOCALAPPDATA%\Teikningayfirferd` (verkefni, stillingar, gagnagrunnar) á
   aðra staðsetningu. Ekki eyða því.
3. Gakktu úr skugga um að nægt pláss sé á disknum (u.þ.b. 1 GB).

## Uppsetning

1. Keyrðu `Teikningayfirferd-Setup-0.9.2-x64.exe` venjulega (tvöfaldur smellur).
2. Uppsetningin er fyrir núverandi notanda og krefst ekki stjórnandaréttinda.
3. Ekki velja neinn „eyða notendagögnum“ valkost. Uppfærslan á að varðveita
   `%LOCALAPPDATA%\Teikningayfirferd` og alla verkefnagagnagrunna.
4. Ef Windows eða öryggisforrit varar við óundirrituðu forriti: stöðvaðu
   uppsetninguna og hafðu samband við eiganda. Slökktu ekki á öryggisvörnum.

## Eftir uppsetningu

1. Opnaðu Teikningayfirferð.
2. Athugaðu að uppsett útgáfa sé **0.9.2** (í eiginleikum forritsins eða
   `%LOCALAPPDATA%\Teikningayfirferð\Teikningayfirferd.exe`).
3. Athugaðu að fyrri verkefni sjáist áfram og að fyrri yfirferðarákvarðanir
   séu til staðar.
4. Staðbundin OCR á að vera tiltæk án API-lykils. Engin teikningagögn eru send
   út.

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
Get-FileHash .\Teikningayfirferd-Setup-0.9.2-x64.exe -Algorithm SHA256
```

Niðurstaðan á að vera:

```text
7B2DC42B82724F670D9118E35E446D8CE7E450631952ABBAA834507CF12EF47B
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
yfirferðarákvarðanir, skýrslur og spurningaaðstoð. Skráðu hvað bar saman og
hvað bar ekki saman og sendu eiganda. Sjá `THAKMARKANIR_IS.md`.
