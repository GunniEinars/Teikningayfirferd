# Capability matrix: what the app does on its own, and where a key matters (2026-11-16, EV-15B-7/8)

Owner decision (2026-11-16): the app must be self-sufficient with no AI key; a key must influence nothing the owner has not
decided; the AI model is **parked** until the local product is complete and honest, and is revisited only if it adds real value.
"Parked" means frozen: the AI code and its consent gates stay exactly as they are, and nothing is removed or hidden.

Source of this matrix: code reading (`desktop/src-tauri/src/jobs.rs`, `commands.rs`, `desktop/bridge/bim_bridge.py`,
`bim_engine/*`) plus the tests named below. It is not a product guarantee; "not verified" lines say what was not run.

## Analysis levels

| Level (wizard) | Steps | Uses a key? |
|---|---|---|
| Basic (`grunn`) | extract, index, detect (deterministic) | never |
| Full local review (`heild` + engineering mode + offline full review + OCR, no cloud) | the three above plus the visual-step **local** work: local OCR on pages that need it, V1 deterministic native comparison, raster dimension apparatus (advisory), coverage, review contract | never (the credential-free bridge is used; since EV-15B-8 the key is not even placed in the child environment unless the request is a cloud request: `a_saved_key_reaches_only_a_cloud_analysis`) |
| Cloud / AI refinement (`heild` + cloud, V1 or V2 live) | everything above plus provider tasks on page images: V1 visual pass with the Engineering Skills stage (dimension consistency, evidence validation as routed tasks), or V2 live visual observations | only with an explicit user action AND a recorded content-bound consent (V2: `v2_consents`; V1: `consent_state`); a key alone is never consent |

## Local product surface (no key anywhere)

Native text, geometry and dimensions; OCR for scans (identity, text, advisory dimensions); drawing identity and the whole-set
guard; references and cross-sheet rules (R-D1, R-E1, R-E2, R-H1, R-I1, R-J1..J7 and the rest); dimension chains; grid
correspondence; project/opening property consistency; duplicate submission; coverage statements; review, decisions and review
carry; Results assistant (deterministic question rules, no model); both PDF reports; services status.

## What only the AI path adds today (code-derived)

* Visual reading of rendered images by a provider: V1 visual tasks and Skills tasks; V2 live `visual_observation` evidence.
* The one concrete consequence found: comparing a **scanned** printed dimension with the **native** one for the same element needs a
  `visual_observation`; locally the app reports the pair as "linked, 0 eligible, missing evidence kind" and does not compare it.
  This is a local gap, not a provider feature, and is the subject of EV-15B-8C.

## Key leaks found and fixed in this slice

* `start_analysis` gave the credential-carrying bridge to every V1 `heild` request, cloud or not. Fixed; pinned by a Rust test.
* Proven earlier: with the key in the environment and no consent the V2 step equals the no-key step; local modules import no provider.

## Not verified

The saved-key path end to end in the GUI; V1 cloud behaviour with a real key (never run, by rule); what the AI path would add on real
scans. Independent review: queued as EV-15B-8A.
