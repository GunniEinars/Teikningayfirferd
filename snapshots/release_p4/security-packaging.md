# RELEASE-P4 packaging and endpoint-security status

## Artifact

- Qualification NSIS installer:
  `dist/qualification/releasep5/Teikningayfirferd-Setup-0.5.3-qual-releasep5-x64.exe`
- SHA-256:
  `32B956BC62B63A708B7FEF38CC96EF42D030CE040F73D1BF8C662CE6FED9F021`
- Size: 49,619,207 bytes
- Application: `Teikningayfirferð DEV`, version 0.5.3
- Identifier: `is.bimreview.teikningar.dev`
- Channel/mode: qualification / installed
- Signed: **no** (`Get-AuthenticodeSignature` → `NotSigned`)
- Code-signing certificate in the user/machine stores: none found with the Code
  Signing EKU at the time of the WP9-R investigation; P4 did not add one.

## Endpoint security observed in P4

- Microsoft Defender real-time scanning was left enabled. No exclusion,
  allowlist, bypass or policy change was made.
- No new Defender detection was recorded for the releasep5 installer or engine
  during build, install, execution or uninstall on this host.
- Historical WP9 quarantined a **different** engine hash
  (`87ACC4D…`) as `Trojan:Win32/Bearfoos.A!ml`. That history is preserved and is
  not evidence that this build is clean. A clean scan of one hash is not a
  vendor certification and does not clear another hash or another host.
- The unsigned build is suitable only for a **controlled, policy-permitted
  local pilot**. It must not be presented as an unrestricted, signed public
  release. SmartScreen/Defender/enterprise policy may still block or warn.

## Installer behaviour verified

- Silent install (`/S`) completed with exit code 0 and installed bytes matched
  the build manifest (`main_exe_sha256`, `engine_sha256`, engine file count 78).
- Installing releasep4 and releasep5 over the existing DEV identity replaced the
  application bytes and preserved the isolated project/run/finding/review data.
- The installer does not touch the MAIN production application or the user's
  production data root.
- Uninstall (`uninstall.exe /S`) removed the DEV install and its uninstall
  registry entry, left the DEV user-data root and the isolated test project
  intact, and left MAIN byte-identical (131 files; exe SHA-256
  `B8CCCA9D…`).

## Source and distribution boundary

- The qualification build used `source_dirty=true` because the working tree
  contains the P4 corrections and the intentionally untracked CORE-AI-2/AI-3
  evaluation evidence.
- The untracked evidence is not a PyInstaller/Tauri build input. It affects the
  clean-source policy, not the packaged bytes.
- No release-channel (clean, immutable-version) build was made. No push, tag,
  publication or distribution was performed.
- The exact source-file hashes and installer hashes are recorded in
  `installer-identity.json` and `source-provenance.md`.
