# FINAL PILOT security and packaging status

## Signature

- Authenticode: **NotSigned** (`Get-AuthenticodeSignature`).
- No code-signing certificate is configured. Signing was not attempted.
- The installer is a qualification candidate, not a general signed distribution.

## Microsoft Defender

Scanned with the installed Defender Antivirus (signatures `1.463.107.0`, updated `2026-11-03 06:37`):

| Target | Result |
|---|---|
| Installer `FD96C978…` | no threats |
| Installed `TeikningayfirferdDEV.exe` `86EDD17…` | no threats |
| Installed `engine/bim_bridge.exe` `B9C4A913…` | no threats |

The historical WP9-R detection (`Trojan:Win32/Bearfoos.A!ml`, threat `2147731250`) applies to the different engine hash
`87ACC4D…` recorded in `snapshots/wp9r/`. It is not a detection of this candidate. No Defender exclusion, allowlist,
repack, rename or endpoint-security bypass was used.

## Distribution policy

The intended handoff is one technical drafter via a removable USB drive, explicitly authorized by the current task.
Technical endpoint controls were not bypassed. Organizational approval for the unsigned qualification build remains the
operator's responsibility; if local policy forbids unsigned installers, the handoff must stop at that policy gate.

## Packaging boundary

- Native-only engine: 78 files; no OCR runtime or model payload; no qualification marker.
- The frozen engine refused OCR in normal analysis and reported an explicit limitation.
- Zero provider/model responses were recorded in both accepted runs.
- No network canary connection was accepted during the acceptance; no external provider was used.

## USB transfer

The USB copy is recorded separately in `usb-handoff.json` after the final approved artifact is copied and re-hashed
from the removable drive. No installer is copied before all release conditions pass.
