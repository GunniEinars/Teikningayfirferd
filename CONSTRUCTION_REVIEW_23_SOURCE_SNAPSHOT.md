# CONSTRUCTION REVIEW-23 — source protection and release-candidate snapshot

Date: 2026-11-10.

## What was captured

Two immutable snapshots were created outside the canonical repository.

| Purpose | Path | Files | Bytes | Verification |
|---|---|---:|---:|---|
| Pre-CR23-change checkpoint | `C:\Users\goe\Build\_archive\teikningayfirferd\cr23-source-rc-20261110T0915Z` | 2,103 | 49,617,812 | 2,103 checked, 0 missing, 0 SHA-256 mismatch |
| Final CR23 source (post-correction) | `C:\Users\goe\Build\_archive\teikningayfirferd\cr23-source-final-20261110T1112Z` | 2,127 | ~50.0 MB | 2,127 checked, 0 missing, 0 SHA-256 mismatch |

Each snapshot contains:

- all root-level Markdown, PowerShell and JSON build/document files;
- `bim_review_engine/` source, tests, tools, dependency manifests and the
  approved OCR model payload;
- `desktop/` frontend and Rust source, packaging scripts and configuration;
- `snapshots/` sanitized evidence and tooling;
- `architecture_v2/`, `PILOT_DELIVERY_IS/` and Kilo configuration;
- `_checkpoint-meta.json` with HEAD, branch, working-tree entry count, tool
  versions and dependency-lock hashes;
- `_checkpoint-manifest.json` with every path, byte length and SHA-256.

Excluded (by design): `.git`, installed data, `node_modules`, Rust `target`,
`dist/`, the staged frozen engine, Python caches, PDFs, screenshots and other
binary evidence. The approved OCR model weights **are** included because they
are part of the release payload; their identities must also match the compiled
approval record at packaging time.

## Verified build metadata at the pre-change checkpoint

| Item | Value |
|---|---|
| HEAD | `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Working-tree entries | 240 |
| Python | 3.12.10 |
| rustc | 1.97.1 |
| cargo | 1.97.1 |
| Node | v24.12.0 |
| npm | 11.6.2 |
| `desktop/package-lock.json` SHA-256 | `B02FEC181D13F47DECA3377BBD102E68773BA5F083003620A1E507D2D6D92BAF` |
| `desktop/src-tauri/Cargo.lock` SHA-256 | `011BAC4ED2964BA12082DC21EF59C2DED057557C6D2AEE0CC0264AE09C8BD52F` |
| `bim_review_engine/requirements.txt` SHA-256 | `4EEA3D16F4F2299811F06060CD821F7BF214B5D2CAD6DA50BCE3E9FC875C304D` |
| `bim_review_engine/requirements-ocr.txt` SHA-256 | `D747E24CA6B04301E201AB92EEA7FDFE7D91166C53BEA628DDB23164D839E381` |
| `bim_review_engine/pyproject.toml` SHA-256 | `4500E0797ACB08C8919353DC39CB491A430795975DA0DAC04D4DDE6B1EFA1043` |

The final snapshot differs from this one only by the CR23 accounting correction,
its regression test, the documentation updates and the version bumps recorded
in `CONSTRUCTION_REVIEW_23_ACCOUNTING_TRUTH.md`.

## Prior checkpoint verification

Read-only SHA-256 verification was repeated with a BOM-aware manifest reader:

| Checkpoint | Entries | Missing | Mismatch |
|---|---:|---:|---:|
| CR19 pre-change (`cr19-source-prechange-20261109T2330Z`) | 1,871 | 0 | 0 |
| CR17 (`cr17-source-checkpoint-20261109T2005Z`) | 5,074 | 0 | 0 |

No checkpoint was rewritten.

## Why this matters for the next installer

`build_release.ps1 -Channel release` refuses a dirty source tree. The current
tree is intentionally dirty. A release-channel build therefore requires a
qualified commit first; a pilot-channel build records `source_dirty=true` and
must not be presented as release provenance. The CR23 recommendation is to
commit the accepted source and build the Engineering BETA candidate from that
exact commit, then record commit → tag → installer SHA-256.

## Non-mutation statement

No reset, stash, discard, commit, push, tag, release, install or distribution
was performed. MAIN 0.9.5, PILOT 0.5.3, the USB artifacts, installed databases,
source drawings, saved reviews and user configuration were not modified.


