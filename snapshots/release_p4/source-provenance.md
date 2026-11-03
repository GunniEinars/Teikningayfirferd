# RELEASE-P4 source and installer provenance

## Repository state

| Item | Value |
|---|---|
| Authoritative root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD | `93f0ca3293784e633d3913ae21febb1a56beab95` (`93f0ca3`) |
| Working tree at build | dirty |
| Source override | not used (`source_canonical=true`) |
| Commit created by P4 | **no** (the task did not authorize a commit) |

The qualification installer was built from HEAD plus the working-tree changes
listed below. The build manifest therefore records `source_commit=93f0ca3` and
`source_dirty=true`. The exact bytes of every changed source file at build time
are recorded in `installer-identity.json`.

## Build-input source files

| File | SHA-256 |
|---|---|
| `desktop/src/i18n.ts` | `5CBDD0CFDED4D44371AC76F756CFF89758109819D0345DDC27E71D5D3E49A4AE` |
| `desktop/src/views/nidurstodur.ts` | `F88CFEDA696E934A0B9AE5EA0D2A63780945FA681810DC422217D45157DB15B9` |
| `bim_review_engine/bim_engine/report_pdf.py` | `5B5195539EC8E80F8321D0E6CD72749C36BA58A584BBC8AC2631DE9524707254` |
| `bim_review_engine/tests/test_report_export_honesty.py` | `761AD79CD41F32C47D87CEC7A9464391C184869B3095D82860395F238FE2FA14` |
| `bim_review_engine/tests/test_report_terminology.py` | `017368708DF53B8000C5D9AE2BE8BDF7CB39CDD4B4870CCD795F05A25A691017` |
| `desktop/scripts/layout_contract_test.mjs` | `D064D17CECE6FBBE31619536E1558A815078CF675193D296C73AC5ACF61AC2D5` |

## Documentation and evidence updated after the build

Documentation is not a PyInstaller/Tauri build input. Final content hashes:

| File | SHA-256 |
|---|---|
| `AGENTS.md` | `68AB76D4D58EC56E88A60A21DFF84FC5A6DB6AE36891643D4468DA3D1704F1E2` |
| `TESTING.md` | `5090657A75414E008C3877ED23E7435822D29F4BF15F04B4A2FC9DB8BAF7F7AF` |
| `README.md` | `9EA9C0C7EFC43043A466FC65293E721619BF8FB209CD138EE2C9CE699C408BF7` |
| `CHANGELOG.md` | `E706B0D1ABCE4FBF49FA0D390C389C5089B1B1BA4E7B3873A3A9F2C94EAFE5D6` |
| `RELEASE_P4_FINAL_INSTALLED_ACCEPTANCE.md` | `343A830548787188C636D7A3573772D832454498964964A467541C1F6568DE58` |
| `TECHNICAL_DRAFTER_HANDOFF_IS.md` | `A1DD0D5055AA6CCE461A88D375B30BF0EFB865B0EA8EBFF06ECFD7AD57E103D3` |
| `snapshots/release_p4/README.md` | `A663CD72D109553E64000CF4D3164257743B86E90B67E8FCD810CCD64BF20192` |
| `snapshots/release_p4/acceptance-results.json` | `5695C05AAA2515D156D17DB406F244674D69CC4CC0C9D85F1097513E10CC1FB9` |
| `snapshots/release_p4/security-packaging.md` | `9451A5CD03CC4B69B4C81B23FAA1BCB4919B9C82CD6B6CE42CC05A312FFB8BEF` |

## Untracked evidence is not a build input

`CORE_AI_2_*`, `CORE_AI_3_*`, `snapshots/core_ai_2/**` and
`snapshots/core_ai_3/**` remain intentionally untracked. The PyInstaller spec
packages only `bim_review_engine` and the desktop shell; these snapshot files are
not referenced by the build. They affect the clean-source policy (the tree is
reported dirty) but not the packaged bytes.

## Installer identity

- Installer:
  `dist/qualification/releasep5/Teikningayfirferd-Setup-0.5.3-qual-releasep5-x64.exe`
- SHA-256:
  `32B956BC62B63A708B7FEF38CC96EF42D030CE040F73D1BF8C662CE6FED9F021`
- Bytes: `49,619,207`
- Engine `bim_bridge.exe`:
  `EA3588087B1995BD9FDC4FCC24D882358E1E4CAE595EBEE3C9984F88C453A944`
- Engine tree:
  `2360e25775a8e400970313cdf1a8c2ac0d67f0354b89667e4791ff51ad74e6c6`
- Main executable:
  `9E7DA733B02191E9D0F2B285204B9B868A1EFF98C829A68240401F2F6CB8AC72`

## Reproducibility boundary

The qualification channel accepts a dirty tree; the release channel requires a
clean source state and immutable version. No release-channel build was attempted
in P4. A reproducible release from the tracked source is possible only after the
working-tree changes are committed and the untracked evaluation evidence is
either excluded from the worktree/export or the release gate is given an
explicit clean export; that policy decision is not made here.

This candidate is therefore a **controlled qualification pilot artifact**, not a
signed or general-distribution release.
