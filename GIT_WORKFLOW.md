# GIT_WORKFLOW

Source control, GitHub integration and release provenance for Teikningayfirferð.
This is the authoritative guide for how code is committed, pushed and traced to
installers. Update it in the same change whenever the workflow changes, and note
the change in `CHANGELOG.md`.

`AGENTS.md`, `DEVELOPMENT.md`, `BUILD.md` and `RELEASING.md` all defer to this
document for version-control mechanics.

---

## 1. The authoritative local repository root

The development repository lives at:

```
C:\Users\<user>\Build\Formatting\Yfirferð teikninga númera sniða
```

> **Unicode-name hazard (read this).** The parent folder `C:\Users\<user>\Build\Formatting`
> contains several *stale siblings* whose names differ from the repository by a
> single accented letter: `Yfirferð teikninga númera **sníða**` (note `í`, code
> point U+00ED) instead of `… **sniða**` (`i`, U+0069), plus
> `… **sína**` and `… **síða**`. None has a `.git` and none is the repository.
> Never operate on them, and never treat them as interchangeable with the
> repository. `build_release.ps1` now refuses to run from any of them (see §12
> and `BUILD.md` → "Canonical workspace layout"). It **also** refuses to run from
> any source tree that is not the authoritative root — including a legitimate
> clone — so a normal build cannot silently run from the wrong tree. An
> authorized alternate build (CI, relocation) requires the deliberate
> `-AllowNonCanonicalSource` switch, and a permanently relocated tree can be
> declared with `$env:BIM_AUTHORITATIVE_SOURCE` (no workstation path is
> hard-coded). Both are reported with a warning and recorded as
> `source_override=true`.

Always confirm the root with Git itself before any file operation, commit, test
run or release build:

```powershell
git rev-parse --show-toplevel      # must print the …númera sniða path
git rev-parse --git-dir            # must print .git
```

Pin the absolute path in scripts by resolving it once and reusing the variable —
never retype the Icelandic path by hand:

```powershell
$repo = (git rev-parse --show-toplevel)
# Optional ASCII junction for tools that choke on non-ASCII paths. It does NOT
# exist by default and is NOT part of the canonical layout: the build uses
# %USERPROFILE%\Build\bim-pkg and bim-target instead (BUILD.md). Create a
# junction only deliberately, and never as a second source copy.
$repoAscii = "$env:USERPROFILE\Build\bim-repo"
```

---

## 2. GitHub remote

| Item | Value |
|---|---|
| Repository | `https://github.com/GunniEinars/Teikningayfirfer-.git` |
| Remote name | `origin` |
| Visibility | **Private** (must remain private; never flip to public without an explicit decision) |
| Integration branch | `master` (existing local branch). If the GitHub default is `main`, either rename once with `git branch -m master main` before the first push or set the branch as default in GitHub settings. |
| Authentication | Git Credential Manager (`credential.helper=manager`). No token/secret is stored in the remote URL or in any tracked file. |

Configure once:

```powershell
git remote add origin https://github.com/GunniEinars/Teikningayfirfer-.git
git remote -v
```

> **Confidentiality gate (non-negotiable).** A private repository is **not**
> authorization to upload employer/client-owned material. Real client drawings,
> project metadata, review ledgers and production analysis results must never be
> committed or pushed. See §5.

---

## 3. Branch strategy (single developer, qualified main line)

- **`master`** is the integration branch and must always be in a *qualified*
  state (tests green, docs current, V2 still off by default).
- **Feature branches** for substantial, risky or experimental work:
  `feature/<short-topic>`, `fix/<short-topic>`, `chore/<short-topic>`.
- Merge back to `master` only after the pre-release gates in `RELEASING.md`
  pass and, for substantial changes, after an independent adversarial review.
- Never rewrite published history on `master`. Never force-push.

Typical flow:

```powershell
git switch -c feature/v2-phase7-something
# implement, test, review
git switch master
git merge --no-ff feature/v2-phase7-something
```

---

## 4. Routine commit and push procedure

**Implementation → tests → adversarial review → corrections → qualified commit →
push.** Do not wait for an installer build before committing.

```powershell
# 0. Correct root and clean intent
git rev-parse --show-toplevel
git status

# 1. Review exactly what changed, read the diff
git diff
git diff --staged

# 2. Stage only intended files (never `git add -A` blindly)
git add <paths>

# 3. Verify the staged set excludes secrets/data (see §5)
git diff --cached --name-only

# 4. Commit with a descriptive message
git commit -m "feat(v2): <what and why>"

# 5. Push
git push -u origin master
```

Commit messages (Conventional Commits, matching existing history):

```
<type>(<scope>): <imperative summary>

<optional body: evidence, tests run, review outcome>
```

Common types: `feat`, `fix`, `chore`, `docs`, `test`, `refactor`, `perf`,
`build`. Example baseline commit:

```
chore(repo): establish qualified Teikningayfirferd V2 Phase 6 baseline
```

Keep the main integration branch qualified; make focused commits for meaningful,
tested changes; do not silently commit unrelated working-tree changes; do not
mislabel experiments or WIP as accepted milestones.

---

## 5. Security and confidentiality exclusions

**Never commit or push:**

- Real client / company engineering drawings or rendered page images.
- Client-identifying project metadata (client name, kennitala, project/drawing
  numbers, reviewer annotations) and production analysis results.
- Installed application data (`%LOCALAPPDATA%\Teikningayfirferd`), SQLite `.db`
  / `.sqlite3` / `-wal` / `-shm` files, runtime project-state directories.
- Credentials: `.env`/`*.env`, API keys (DeepSeek), tokens, `.key`/`.pem`.
- Generated installers and archives (`dist/**`, `*.zip`), build caches
  (`target/`, `node_modules/`, `__pycache__/`), frozen engine staging.
- Agent/session artifacts and logs: `.kilo/evidence/`, `.kilo/phase*-*/`,
  `.kilo/plans/`, `.kilo/worktrees/` (nested worktrees), `.kilo/*.log`.

**Allowed (intentional, versioned):**

- Source (Python, Rust, TypeScript), Engineering Skills and validators.
- Automated tests and explicitly **synthetic** PDF/PNG fixtures
  (`tests/_pdf_fixture.py`, `snapshots/**/synthetic-*`, `vq*` fixtures).
- Reproducible, non-sensitive benchmark tools and qualification JSON.
- Build definitions, configurations, migrations (definitions only).
- Documentation and phase reports.
- `.kilo/kilo.jsonc` and `.kilo/agent/**` (agent configuration only).

**Owner decision (2026-11-13), supersedes the two client-related bullets above for this private repository.** The owner states that the development and test use of the client drawings, project/drawing numbers, family names, screenshots and derived analysis results is permitted. These may be committed and pushed to the private origin. Still excluded, as they are not covered by that decision: raw client PDF/drawing files, SQLite databases, credentials, installers/archives and installed application data. The origin must stay private (unauthenticated access returns 404; verify before each push).

Before the first push of any history, **also inspect the existing commits**
(`git log --stat`, `git grep <pattern> <commit>`): `gitignore` does not remove
content that is already in history. If sensitive content is present, stop and
follow §10 (Remediation).

---

## 6. `.gitignore` conventions

The root `.gitignore` is authoritative. Principles:

- **Blanket-ignore generated output** (`dist/`, `**/target/`,
  `**/node_modules/`, `__pycache__/`, `*.log`, `*.zip`, `*.sqlite3*`).
- **Ignore local databases and data roots**, never the migration definitions.
- **Ignore agent/session artifacts**, but keep agent *configuration*.
- **Do not indiscriminately ignore all `*.pdf`/`*.png`**: synthetic fixtures
  needed to reproduce tests are re-included with a negation
  (e.g. `!snapshots/**/synthetic-*.pdf`).
- Keep build outputs out of source history; distribute installers via GitHub
  Releases (§9), never by committing them.

Check whether something is ignored before assuming it is excluded:

```powershell
git check-ignore -v <path>
git status --ignored
```

---

## 7. Onboarding another development machine

```powershell
git clone https://github.com/GunniEinars/Teikningayfirfer-.git "<repo>"
cd "<repo>"
git rev-parse --show-toplevel          # confirm root
git log --oneline -5

# Toolchain per BUILD.md:
#   Python 3.12 + PyMuPDF + PyInstaller, Node 20+, Rust (GNU target) + MinGW-w64,
#   Tauri CLI, NSIS (installer only)
pip install -r bim_review_engine\requirements.txt
cd desktop; npm install
```

Do **not** clone into a path that collides with the stale sibling name.

The default authoritative root on a development machine is
`%USERPROFILE%\Build\Formatting\Yfirferð teikninga númera sniða`, so clone there
for an ordinary DEV/release build. A checkout anywhere else (CI, a second disk)
must either declare itself with `$env:BIM_AUTHORITATIVE_SOURCE = <path>` or pass
the deliberate `-AllowNonCanonicalSource` override to `build_release.ps1`; the
guard otherwise refuses the build (see `BUILD.md` → "Canonical workspace layout").
Both are reported and recorded as `source_override=true` in the manifest.

---

## 8. Verify the source state before a build or release

```powershell
git rev-parse --show-toplevel
git status --porcelain          # must be empty for a release
git rev-parse HEAD              # record the exact source commit SHA
git log -1 --format="%H %ci %s"
```

A release must be built from a **clean, committed, pushed** revision. Never
build an installer from a dirty tree and never label it with a different commit
than the one it was built from.

---

## 9. Source-to-installer traceability (permanent release requirement)

Every qualified installer must map to one exact Git commit. Procedure
(mechanics in `RELEASING.md`):

1. Implement → run tests → adversarial review → fix findings.
2. Update version metadata and docs.
3. Commit the validated source; `git push`.
4. Record the **source commit SHA**: `git rev-parse HEAD`.
5. Build the installer **from that commit** (`build_release.ps1 -Mode installed`).
6. Verify the installer and compute its **SHA-256**.
7. Record: source SHA, app version, installer filename, installer SHA-256, test
   results (the `build-manifest-<ver>.json` already carries the hashes).
8. Create an **annotated tag** on the exact accepted commit:
   `git tag -a v<ver> -m "Teikningayfirferd <ver> — <summary>"` and
   `git push origin v<ver>`.

9. Verify the tag resolves to the commit actually built:
   `git rev-list -n1 v<ver>` must equal the recorded SHA.

**Release tags (state 2026-11-17).** Annotated tags `v0.10.0` (commit `e695727`) and `v0.10.1` (commit
`cf350ae03e94ade83cca18d2ce42264e660de8f8`, installer SHA-256 `A6D8D8B1…03B044` in the tag message) exist on the
branch `review/stage3-source-freeze-2026-10-23`, which is pushed to the private origin. The 0.10.1 tag was created
after the build, on the exact commit recorded in `build-manifest-0.10.1.json` (`source_dirty=false`). The tag message says "NOT installed" because it was
written before the install on the same day; the installed state is recorded in `OWNER_INSTALL_0101_ACCEPTANCE.md`. Commits after
`cf350ae` are documentation, release records and queue state only.

A tag must never identify a different revision than the installer was built
from. If a change is needed after the build, create a **new commit** and rebuild
with a **new version** — never re-use an immutable version or tag.

**Qualification artifacts are not releases.** Development installers produced
with `-Channel qualification` live under `dist/qualification/<qualification-id>/`
(git-ignored). They are never tagged and never published as GitHub Release
assets; only the release channel produces a tagged, published artifact.

### Installer storage

- Do **not** commit NSIS installers or large binaries to source history.
- Store approved installers, checksums and release notes as **GitHub Release**
  assets for the corresponding tag.
- Publication respects repository privacy and requires explicit release
  authorization; never publish automatically.

### Preserved build architecture

Tauri 2 / Rust, frozen Python `bim_bridge.exe`, Windows GNU toolchain and
`x86_64-pc-windows-gnu` **only** (never MSVC), existing NSIS packaging, existing
non-admin Installed DEV model, and the SOURCE DEV / INSTALLED DEV / USER
boundaries from `BUILD.md`. No packaging changes are part of the Git setup.

---

## 10. Diagnosing a dirty tree and recovering safely

Diagnose before acting:

```powershell
git status
git status --ignored
git diff --stat
git ls-files --others --exclude-standard | Measure-Object   # untracked backlog
git log --oneline -10
```

**Safe, non-destructive recovery:**

| Situation | Safe response |
|---|---|
| Need to see all local changes | `git status`, `git diff`, `git stash list` (inspect, don't drop) |
| Want to park work temporarily | `git stash push -m "wip"` (keep the stash; recover with `git stash pop`) |
| Committed too early, not pushed | `git reset --soft HEAD~1` (keeps changes staged) |
| Wrong branch | `git switch <correct>` (uncommitted changes travel or can be stashed) |
| Need an old version | `git show <sha>:<path>`, `git worktree add <dir> <sha>` (never overwrite in place) |
| Accidental add of a secret (not committed) | `git restore --staged <path>` and add to `.gitignore` |
| Secret already **pushed** | Treat as compromised: rotate the credential, and get an explicit decision before any history rewrite |
| Sensitive content already **committed** (local, unpushed) | Stop; see §5/§10 remediation; do not push |

**Never** use `git reset --hard`, `git clean -fd`, force-push, or destructive
history rewriting to "make it look clean". Those discard work. Do not stash or
discard the working tree merely to tidy it.

### Remediation (when sensitive content is already in history)

Because `gitignore` does not remove committed content, removing real client data
from history requires a deliberate, approved operation (e.g. `git filter-repo`
or a fresh sanitized root commit). Because these rewrite history or discard the
existing baseline commit, they are **never** run automatically — stop, present
the options, and obtain an explicit decision first.

**Completed (2026-10-14).** Following an explicit operator decision, the local
history was sanitized to a **single new root commit** containing only the
sanitized tree. A fresh root was chosen over per-commit rewriting because only
two commits existed and neither was a released milestone (so no historical
commit provenance is invented). The original baseline commit
`5c863c7b4fa2b1b8caa975941cf1b90f5b29d4da` and its full history are preserved in
a **local-only backup** (a `git bundle` of all refs plus a mirror clone), which
must never be published. The sanitized root commit is the first commit of the
published history.

---

## 11. How acceptance reports relate to commits

- A completed, accepted phase should be an identifiable commit (or series),
  clearly distinguishable from incomplete work.
- Record the accepted commit SHA inside the phase report / `CHANGELOG.md` entry
  so the report and the code can be tied together permanently.
- Historical reports (`PHASE*.md`, `snapshots/**`) are evidence: preserve them.
  Do not invent separate historical commits for phases that were never
  individually committed.

---

## 12. Lightweight integrity checks

Optional, non-blocking helpers for local and CI use:

```powershell
# Confirm the repository root before any scripted operation
git rev-parse --show-toplevel

# Refuse to build a release from a dirty tree
if (git status --porcelain) { throw "Working tree is dirty — commit first." }

# Show the exact source revision that will be tagged/pushed
git rev-parse HEAD

# List tracked files that look like secrets (review by hand)
git ls-files | Select-String -Pattern '\.(env|key|pem|pfx|p12)$|credential'
```

Keep automation simple: no unattended commits/pushes, no automatic publication
of builds, and nothing that interferes with the application runtime.
