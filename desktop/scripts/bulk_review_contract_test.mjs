// Static wiring contract for the bulk review workflow.
//
// The pure selection math, the engine batch service and the bridge command are
// exercised by their own tests. This check verifies the production wiring that
// connects them, in particular that ordinary single-finding clicks are not
// replaced and that multi-select keyboard shortcuts are list-scoped.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const read = (rel) => readFileSync(join(root, rel), "utf8");

const view = read("src/views/teikningayfirferd.ts");
const state = read("src/state.ts");
const selection = read("src/review_multiselect.ts");
const api = read("src/api.ts");
const commands = read("src-tauri/src/commands.rs");
const lib = read("src-tauri/src/lib.rs");
const bridge = read("bridge/bim_bridge.py");
const i18n = read("src/i18n.ts");

// Entry/exit and the full action set are explicit and discoverable.
assert.ok(i18n.includes('"review.multi.enter": "Velja margar"'), "enter control copy");
assert.ok(view.includes('t("review.multi.enter")'), "enter control is rendered");
assert.ok(view.includes("setReviewMultiMode(!state.reviewMulti.active)"), "toggle enters/exits");
assert.ok(view.includes("selectAllReviewMultiVisible()"), "select all visible wired");
assert.ok(view.includes("clearReviewMultiSelection(false)"), "clear selection wired");
assert.ok(
  view.includes('REVIEW_CHOICES.filter((c) => c.status !== "unreviewed")'),
  "exactly the four review decisions are offered in bulk (reset is excluded)",
);

// Single-click behavior is unchanged outside multi-select mode.
assert.ok(
  view.includes("if (!state.reviewMulti.active) {") &&
    view.includes("openFindingInReview(finding.kind, finding.finding_id);"),
  "ordinary click still selects/opens the finding",
);

// Mouse modifiers use stable identities and the displayed list order.
assert.ok(view.includes("event.shiftKey"), "shift-click detected");
assert.ok(view.includes("event.ctrlKey || event.metaKey"), "Ctrl+Shift detected");
assert.ok(
  state.includes("rangeReviewMulti(state.reviewMulti, visible, key, additive)"),
  "range uses displayed list",
);
assert.ok(
  state.includes("toggleReviewMulti(state.reviewMulti, visible, key)"),
  "ordinary/Ctrl click toggles",
);
assert.ok(selection.includes("visibleKeys.filter"), "selection is pruned to visible keys");

// Keyboard ownership: the handler is on the list body, never on document/window.
assert.ok(view.includes('listBody.addEventListener("keydown"'), "list-scoped keydown");
assert.ok(
  !view.includes('document.addEventListener("keydown"') &&
    !view.includes('window.addEventListener("keydown"'),
  "no global key capture in the review workspace",
);
assert.ok(
  view.includes('(event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "a"'),
  "Ctrl+A",
);
assert.ok(view.includes('event.key === "Escape"'), "Escape");
assert.ok(view.includes('event.key === " "'), "Space");
assert.ok(view.includes("moveReviewMultiFocus"), "arrow movement");

// Active evidence and bulk selection stay independent.
assert.ok(view.includes('class: "btn ghost icon-only sm list-open"'), "inspect/open control");
assert.ok(view.includes("event.stopPropagation();"), "inspect does not toggle selection");
assert.ok(view.includes("focusCurrentListRow"), "focused row is distinct from the anchor");

// Selection is invalidated on run/project/filter changes.
assert.ok(state.includes("reviewMultiRunId"), "selection is bound to a run");
assert.ok(state.includes("reviewMultiRunId !== contract.run.run_id"), "new run is detected");
assert.ok(state.includes("state.reviewMulti = emptyReviewMulti()"), "run/project reset");
assert.ok(state.includes("pruneReviewMulti("), "missing identities are pruned");
assert.ok(
  state.includes("state.reviewMulti.active && state.reviewMulti.selected.length > 0") &&
    state.includes("clearReviewMultiSelection(true)"),
  "filter change clears selection with feedback",
);

// Confirmation and authoritative persistence.
assert.ok(view.includes("splitBulkEligibility("), "eligible/ineligible split");
assert.ok(view.includes("reviewStatusBadge(finding.review_status)"), "eligible list shows status");
assert.ok(view.includes("noteInput.value.trim() || null"), "optional shared explanation");
assert.ok(
  view.includes("applyBulkReview(status, confirmed.note, confirmed.items)"),
  "bulk apply wired",
);
assert.ok(state.includes("export async function applyBulkReview("), "state has the bulk action");
assert.ok(state.includes("await loadContract(project.id);"), "authoritative refresh after write");

// Native boundary: Rust validates, registers, and delegates to the one service.
assert.ok(commands.includes("pub fn review_findings_bulk("), "Rust command");
assert.ok(commands.includes("validate_bulk_review_request"), "Rust validation");
assert.ok(commands.includes("MAX_BULK_REVIEW_ITEMS"), "bounded batch");
assert.ok(commands.includes('"review-findings-bulk"'), "Rust invokes bridge command");
assert.ok(lib.includes("commands::review_findings_bulk"), "command registered");
assert.ok(api.includes('call<BulkReviewResult>("review_findings_bulk"'), "typed API wrapper");
assert.ok(bridge.includes('"review-findings-bulk"'), "bridge parser");
assert.ok(bridge.includes("apply_review_batch("), "bridge delegates to the single service");
assert.ok(bridge.includes("--request-file"), "bounded request file transport");

// The engine batch is one transaction and preserves independent notes.
const mutation = read("../bim_review_engine/bim_engine/review_mutation.py");
assert.ok(mutation.includes("def apply_review_batch("), "engine batch service");
assert.ok(mutation.includes("with db.transaction() as cur:"), "single transaction");
assert.ok(mutation.includes("preserve_note_if_none=True"), "bulk note preservation");
assert.ok(mutation.includes("_apply_review_in_transaction("), "reuses the single review path");

console.log(
  "Bulk review contract OK: explicit mode, scoped keys, stable ids, atomic native batch and authoritative refresh.",
);
