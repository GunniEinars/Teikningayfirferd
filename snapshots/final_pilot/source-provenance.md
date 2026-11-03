# FINAL PILOT source provenance

- Source commit: `91dabe1eea562c6c68a54c7bd1a13b6baf81b265`
- Source tree: `504c0b1704fcbc4902eed05eceb795e8efa51be7`
- Version: `0.5.3`
- Build id: `qual-finalpilot1`
- Build mode: `installed`, channel `qualification`
- Build manifest: `dist/qualification/finalpilot1/build-manifest-qual-finalpilot1.json`
  (SHA-256 `99F925DFF973AEF7F9C54791E06CEFBC11F9D1BD3B420776E2D70313D7219C08`)
- Source dirty at build: `false`; source override: `false`; canonical source: `true`
- Built at: `2026-11-03T13:37:35.9252239Z`

## Installer

| Field | Value |
|---|---|
| File | `Teikningayfirferd-Setup-0.5.3-qual-finalpilot1-x64.exe` |
| Size | `49,568,551` bytes |
| SHA-256 | `FD96C978E15669C9D7B641A0547570EB828ACE84A34F9B5745EEF249B654B702` |
| Main executable SHA-256 | `86EDD17CBC7518B14BEE58AA4FE9101DF1296454DD73FF32E2271DE9BB254D56` |
| Engine executable SHA-256 | `B9C4A913ACAB5AED9DD7EBA6362096AD865E397DF3A24D7F33F2E4E3224370EC` |
| Engine tree SHA-256 | `6f9355b795ed61d9aea77ffb0dcb02d41b3044aa9fc3fdb8887881ee0a021bb8` |
| Engine files | `78` (native-only; no OCR runtime/model payload) |

The installed main executable and engine executable hashes were recomputed from the isolated installation and match the
manifest. The installer is traceable to the commit above; the P4 evidence hashes in `snapshots/release_p4/` describe the
earlier `releasep5` artifact and remain historical.

## Key accepted source files (SHA-256)

```
E957AE2E5BB7C78AAE34DA0B4148EE75283BF4E5CD2274C262D98319D0E76662  bim_review_engine/bim_engine/review_assistant.py
10690B8EDFFFF0AC5187EC5C09E498323C213C701AE298AB07EC7DF26A509338  bim_review_engine/bim_engine/report_pdf.py
49123C1CA3A1D5AC01464AAC381CB7D09C3B78D3A4C371C099E06BFD6BA515E9  bim_review_engine/bim_engine/review_contract.py
C940C20095741D8FDC998F888FB5DA9BE5E0C896B83472303154B4E2ABE11D7E  desktop/src/i18n.ts
508FFAA1009C0E38F436679336F58D904DA0C0C1466533A0ADEC709B6A0BEB8C  desktop/src/views/nidurstodur.ts
11326F5067D471D1090BCC2EF9203AC75E0C74D90277B0CF9D9B95860A84660B  desktop/src/types.ts
```

## Version markers in the accepted source

- `ASSISTANT_VERSION = "1.3.0"` (English question variants and short selected-record follow-ups)
- `REPORT_VERSION = "1.5.9"` (origin-neutral unreviewed note; provider-aware limitations)
- `CONTRACT_VERSION = "1.32.1"`
- `INDEX_RULE_VERSION = "2.7.4"`
- Schema v18

## Excluded local evidence

`CORE_AI_2_*`, `CORE_AI_3_*`, `snapshots/core_ai_2/` and `snapshots/core_ai_3/` are preserved locally and are
intentionally excluded from source control and from this checkpoint because their evidence has not been sanitized.
They are not build inputs. They are listed in `.gitignore` so the build's clean-tree check remains meaningful.
