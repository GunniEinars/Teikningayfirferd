// WP6B grounded review assistant — wiring and safety contract.
//
// Static checks prevent the desktop surface from drifting away from the engine
// contract (for example advertising a question type the engine does not support)
// and prevent a future change from routing a database question through a model or
// provider. Behavioural truthfulness is covered by
// bim_review_engine/tests/test_wp6_review_assistant.py and the real desktop run.

import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..");
const srcDir = join(root, "src");
const i18n = readFileSync(join(srcDir, "i18n.ts"), "utf8");
const api = readFileSync(join(srcDir, "api.ts"), "utf8");
const view = readFileSync(join(srcDir, "views", "nidurstodur.ts"), "utf8");
const types = readFileSync(join(srcDir, "types.ts"), "utf8");
const commands = readFileSync(
  join(root, "src-tauri", "src", "commands.rs"),
  "utf8",
);
const lib = readFileSync(join(root, "src-tauri", "src", "lib.rs"), "utf8");
const bridge = readFileSync(
  join(root, "bridge", "bim_bridge.py"),
  "utf8",
);
const engine = readFileSync(
  join(root, "..", "bim_review_engine", "bim_engine", "review_assistant.py"),
  "utf8",
);

function value(key) {
  const idx = i18n.indexOf(`"${key}":`);
  assert.ok(idx >= 0, `missing i18n key ${key}`);
  const rest = i18n.slice(idx + key.length + 3);
  const match = rest.match(/^\s*"((?:[^"\\]|\\.)*)"/s);
  assert.ok(match, `could not parse i18n value ${key}`);
  return match[1];
}

// The section title is the product wording requested for WP6B.
assert.equal(value("results.assistant.title"), "Spyrja um yfirferðina");
assert.ok(
  value("results.assistant.intro").includes("engin nettenging"),
  "the assistant must state that no network is used",
);
assert.ok(
  value("results.assistant.offline").includes("Staðbundið"),
  "the offline badge wording",
);

// Engine contract: every required WP6B question family is present.
const intentIds = [...engine.matchAll(/"id": "([^"]+)"/g)].map((match) => match[1]);
assert.equal(intentIds.length, 18, "supported intent count");
for (const id of [
  "overview.summary",
  "findings.count",
  "comparisons.count",
  "findings.pending",
  "findings.rejected",
  "findings.accepted",
  "findings.for_drawing",
  "drawings.unresolved",
  "comparisons.list",
  "comparisons.different",
  "comparisons.equal",
  "coverage.limitations",
  "coverage.why_not_compared",
  "coverage.ocr",
  "coverage.vlm",
  "findings.by_id",
  "findings.list",
  "findings.chain_member",
]) {
  assert.ok(intentIds.includes(id), `missing intent ${id}`);
}
assert.ok(engine.includes("capabilities"), "engine capability contract");
assert.ok(engine.includes('"review_assistant": True'), "review-assistant capability");
assert.ok(engine.includes("ASSISTANT_VERSION = \"1.3.21\""), "assistant version");
assert.ok(
  engine.includes('"english_question_variants": True'),
  "English question variants capability",
);
assert.ok(
  engine.includes('"short_selected_record_followups": True'),
  "short selected-record follow-up capability",
);
assert.ok(engine.includes('"selected_record_context": True'), "selected-record context capability");
assert.ok(engine.includes("ASSISTANT_CONTEXT_VERSION = \"1.0.0\""), "context contract version");
assert.ok(engine.includes("def validate_context("), "engine context validator");
assert.ok(engine.includes("context.record"), "record-relative intent");
assert.ok(engine.includes("answer_question"), "engine entry point");
assert.ok(engine.includes("assistant_info"), "engine question contract");
assert.ok(
  !engine.includes("build_review_contract("),
  "engine must not rebuild the contract or re-query the database",
);
assert.ok(engine.includes("retrieve_facts"), "Layer 1 retrieval");
assert.ok(engine.includes("data_layer"), "machine-readable data layer for a future local model");

// No model, provider or network dependency in the factual layer.
for (const forbidden of [
  "import requests",
  "import httpx",
  "from .local_vlm",
  "from .deepseek",
  "openai",
  "urllib.request",
]) {
  assert.ok(!engine.includes(forbidden), `assistant must not contain ${forbidden}`);
}

// Desktop transport: scoped to the selected project; no caller-supplied run id.
assert.ok(api.includes('call<ReviewAssistantAnswer>("ask_review"'), "ask_review wrapper");
assert.ok(api.includes("context?: ReviewAssistantContext"), "ask_review accepts optional context");
assert.ok(types.includes("interface ReviewAssistantContext"), "typed context contract");
assert.ok(types.includes('status?: "absent" | "resolved" | "rejected"'), "answer context state");
assert.ok(api.includes('"review_assistant_info"'), "assistant info wrapper");
assert.ok(commands.includes("pub async fn ask_review("), "Tauri ask_review command");
assert.ok(commands.includes("question: String"), "ask_review accepts a question");
assert.ok(commands.includes("context: Option<Value>"), "Tauri accepts optional context");
assert.ok(
  commands.includes("samhengið tilheyrir ekki opnu verkefni"),
  "Tauri rejects a foreign project context",
);
assert.ok(
  commands.includes("samhengið tilheyrir ekki gildandi greiningarkeyrslu"),
  "Tauri rejects a stale run context",
);
assert.ok(
  !/pub (?:async )?fn ask_review\([^)]*run_id/s.test(commands),
  "ask_review must not accept a caller-supplied run id",
);
assert.ok(commands.includes("pub async fn review_assistant_info("), "Tauri info command");
assert.ok(
  lib.includes("commands::ask_review") &&
    lib.includes("commands::review_assistant_info"),
  "assistant commands must be registered",
);
assert.ok(view.includes("assistantSection"), "Results assistant section");
assert.ok(view.includes("api.askReview("), "Results calls the grounded endpoint");
assert.ok(view.includes("currentResultsContext"), "Results sends the selected record");
assert.ok(view.includes("resultsContextDismissedKey"), "selected context can be cleared");
assert.ok(view.includes("data-comparison-id"), "comparison row exposes its identity");
assert.ok(view.includes("openFindingInReview("), "finding evidence navigation reused");
assert.ok(view.includes("openComparisonDetail("), "comparison evidence navigation reused");
assert.ok(view.includes("resolveFindingTarget("), "finding navigation is validated");
assert.ok(view.includes("resolveComparisonTarget("), "comparison navigation is validated");
assert.ok(
  readFileSync(join(srcDir, "assistant_context.ts"), "utf8").includes("answerIsCurrent"),
  "navigation validates project/run scope",
);
assert.ok(view.includes("assistantMemory"), "answer survives Results refresh");
assert.ok(view.includes("assistantFingerprint"), "review/source freshness fingerprint");
assert.ok(view.includes("loadAssistantInfo"), "cached capability probe");
assert.ok(view.includes("pruneDetachedRenderers"), "detached renderer pruning");
assert.ok(view.includes("ocr_geometry_corroborated"), "geometry-corroborated metric");
assert.ok(view.includes("ocr_comparison_admitted"), "comparison-admitted metric");
assert.ok(view.includes("vlmStatusLabel"), "VLM status is separate from coverage status");
assert.ok(view.includes("comparisons_current"), "comparison total from the contract");
assert.ok(types.includes("interface ReviewAssistantAnswer"), "typed answer contract");

// Bridge: read-only assistant command and an info command.
assert.ok(bridge.includes('"review-assistant"'), "bridge review-assistant command");
assert.ok(bridge.includes('"review-assistant-info"'), "bridge info command");
assert.ok(bridge.includes("--context-json"), "bridge accepts optional context");
assert.ok(bridge.includes("def cmd_review_assistant("), "bridge handler");
assert.ok(
  bridge.includes("from bim_engine.review_assistant import answer_question"),
  "bridge uses the engine assistant",
);
assert.ok(
  bridge.includes("_open_ro(data_dir)"),
  "assistant reads the database read-only",
);

// Capability handshake: the source bridge must expose the assistant contract and
// the exact intent count. A frozen engine must pass the same probe before release.
const repoRoot = join(root, "..");
const python = process.env.BIM_PYTHON || "python";
const info = JSON.parse(
  execFileSync(
    python,
    [join(root, "bridge", "bim_bridge.py"), "review-assistant-info"],
    { cwd: repoRoot, encoding: "utf8" },
  ),
);
assert.equal(info.ok, true, "bridge info envelope");
assert.equal(info.data?.capabilities?.review_assistant, true, "bridge capability");
assert.equal(info.data?.intents?.length, intentIds.length, "bridge intent count");

console.log(
  `Review assistant contract OK: ${intentIds.length} question families, read-only scoped transport, evidence navigation reused.`,
);

