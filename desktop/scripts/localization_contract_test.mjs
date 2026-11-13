/**
 * Icelandic presentation contract regression test (runs with Node, no browser).
 *
 * The UI and the PDF engine read the same JSON file. This test protects the
 * exact wording that distinguishes a completed measurement comparison from a
 * design approval, and it rejects English leakage in the controlled labels.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const contract = JSON.parse(
  readFileSync(join(here, "..", "src", "presentation_is.json"), "utf8"),
);

const failures = [];
const check = (condition, message) => {
  if (!condition) failures.push(message);
};

check(contract.language === "is", "contract language must be is");
check(contract.version === 1, "contract version must be 1");
check(
  contract.comparison_states.comparable_equal ===
    "Samanburði lokið — gildi samsvara",
  "equal state must use the approved completed-comparison wording",
);
check(
  contract.human_review.heading === "Takmarkanir og yfirferð verkfræðings",
  "human review heading is wrong",
);
check(
  contract.human_review.statement ===
    "Niðurstaðan staðfestir samræmi tilgreindra skráðra gilda milli heimilda, en ekki réttmæti hönnunarinnar í heild.",
  "human review statement is wrong",
);
check(
  contract.drawing_set_availability.not_supplied === "Ekki í pakkanum",
  "missing target status must use the established package wording",
);
check(
  contract.drawing_set_evidence_states.confirmed_package_observation ===
    "Staðfest pakkaathugun",
  "confirmed package observation wording is wrong",
);
check(
  contract.drawing_set_evidence_states.open_review_question ===
    "Opin rýnispurning",
  "open review question wording is wrong",
);
check(
  contract.drawing_set_review_statuses.unreviewed === "Órýnt",
  "drawing-set unreviewed wording is wrong",
);

for (const state of [
  "comparable_equal",
  "comparable_different",
  "not_comparable",
  "insufficient_evidence",
  "conflicting_source_observations",
  "model_verdict_conflicts_with_evidence",
  "model_claim_unsupported",
  "incomplete_or_failed",
]) {
  check(contract.comparison_states[state], `missing real comparison state: ${state}`);
}
for (const kind of ["section", "detail", "elevation", "view", "unknown"]) {
  check(contract.marker_types[kind], `missing marker kind: ${kind}`);
}
for (const value of [
  "native_text_axis_span",
  "native_tagged_dimension_chain",
  "printed_mm_declaration",
  "level_notation_metres",
]) {
  check(contract.comparison_values[value], `missing comparison value: ${value}`);
}
for (const outcome of ["consistent", "contradiction", "unable_to_evaluate", "source_conflict", "evaluation_error"]) {
  check(contract.comparison_outcomes[outcome], `missing comparison outcome: ${outcome}`);
}
for (const [section, key] of [
  ["directions", "unknown"],
  ["element_types", "unclassified"],
  ["scale_authorities", "drawing_identity"],
  ["scale_statuses", "ambiguous"],
  ["identity_scopes", "type_level_local_detail"],
  ["orientations", "H"],
  ["orientations", "V"],
  ["association_statuses", "ambiguous_geometry"],
  ["property_statuses", "geometric_extent_only"],
  ["scope_kinds", "general"],
  ["scope_kinds", "plan"],
  ["properties", "top_level"],
  ["properties", "drawing_number"],
  ["comparison_group_notes", "equal"],
]) {
  check(contract[section]?.[key], `missing ${section}.${key}`);
}

const states = Object.values(contract.comparison_states);
check(new Set(states).size === states.length, "comparison states must be distinct");
check(
  new Set(Object.values(contract.comparison_state_short)).size ===
    Object.keys(contract.comparison_state_short).length,
  "short comparison states must be distinct",
);
check(
  !contract.comparison_states.comparable_equal.includes("Lokinn jafnvirðis"),
  "old confusing equality label must be gone",
);

const english = /\b(the|and|equal|comparable|comparison|native|datum|review|source|target|model|status|value|values|property|evidence)\b/i;
const labelSections = [
  contract.comparison_states,
  contract.comparison_state_short,
  contract.comparison_group_labels,
  contract.comparison_authorities,
  contract.comparison_outcomes,
  contract.reference_statuses,
  contract.drawing_set_availability,
  contract.drawing_set_evidence_states,
  contract.drawing_set_review_statuses,
  contract.locations,
];
for (const section of labelSections) {
  for (const [key, value] of Object.entries(section)) {
    check(!english.test(value), `English leakage in ${key}: ${value}`);
  }
}

const equalReason =
  "deterministic comparison: the same element/property/direction resolves to equal values under a compatible unit basis (and datum basis where applicable)";
check(
  contract.reasons[equalReason]?.includes("Vélrænn samanburður"),
  "deterministic comparison reason must have a controlled Icelandic rendering",
);
check(
  !english.test(contract.reasons[equalReason] ?? ""),
  "deterministic comparison reason must not leak English",
);

check(
  contract.dimension_clauses[
    "the printed value is the value source"
  ] === "Prentgildið er gildisheimildin",
  "dimension clause wording is wrong",
);

const reviewViewSource = readFileSync(
  join(here, "..", "src", "views", "teikningayfirferd.ts"),
  "utf8",
);
check(
  reviewViewSource.includes('text: "\u2192"'),
  "review history must render the real arrow character",
);
check(
  !/(?:\u00e2\u2020\u2019|\u00e2\u20ac\u201c)/.test(reviewViewSource),
  "review UI literals must not contain double-decoded UTF-8 mojibake",
);
const i18nSource = readFileSync(join(here, "..", "src", "i18n.ts"), "utf8");
for (const key of [
  "results.coverage.summaryNotEvaluated",
  "results.coverage.pagesNotEvaluated",
  "results.comparison.historyNeedsFreshReview",
]) {
  check(i18nSource.includes(`"${key}"`), `missing truthful legacy-state label: ${key}`);
}

// PHASE 3C-1: the previous-decision banner must never silently apply a carried
// decision, and every closed reason value needs a controlled Icelandic text.
for (const key of [
  "review.previous.candidate.title",
  "review.previous.candidate.body",
  "review.previous.needs.title",
  "review.previous.needs.body",
  "review.previous.confirm",
  "review.previous.prefill",
  "review.previous.dirtyBlocked",
  "review.previous.confirmNote",
  "review.previous.reason.rejected_or_resolved_never_auto",
  "review.previous.reason.evidence_changed",
  "review.previous.reason.version_changed",
  "review.previous.reason.version_unproven",
  "review.previous.reason.context_changed",
  "review.previous.reason.context_unproven",
  "review.previous.reason.current_stale",
  "review.previous.reason.current_source_unverified",
  "review.previous.reason.chain_gap",
  "review.previous.reason.generic",
]) {
  check(i18nSource.includes(`"${key}"`), `missing previous-decision label: ${key}`);
}

// PHASE 3C-2: re-analysis creates a new run. A matching previous human decision
// is shown as "Fyrri ákvörðun" and must be confirmed by a human; nothing is
// applied automatically. The old claim that decisions/history carry over must
// never return.
check(
  !i18nSource.includes("ákvarðanir og saga varðveitast"),
  "re-analysis wording must not claim decisions/history carry over",
);
const reanalysisKeys = [
  "results.missing.reanalyzeConfirm",
  "results.missing.addedReanalyze",
  "results.missing.howTo",
];
const i18nValue = (key) => {
  const start = i18nSource.indexOf(`"${key}"`);
  if (start < 0) return "";
  const colon = i18nSource.indexOf(":", start);
  const firstQuote = i18nSource.indexOf('"', colon + 1);
  const endQuote = i18nSource.indexOf('"', firstQuote + 1);
  if (firstQuote < 0 || endQuote < 0) return "";
  return i18nSource.slice(firstQuote + 1, endQuote);
};
for (const key of reanalysisKeys) {
  check(i18nSource.includes(`"${key}"`), `missing re-analysis wording: ${key}`);
  const value = i18nValue(key);
  for (const phrase of [
    "Fyrri ákvörðun",
    "þarf að staðfesta",
    "ekkert flyst sjálfkrafa yfir",
  ]) {
    check(value.includes(phrase), `${key} must state: ${phrase}`);
  }
}
for (const key of [
  "review.list.previous",
  "review.list.previousBadge",
  "review.list.previousBadgeNeeds",
  "review.list.emptyPrevious.title",
  "review.list.emptyPrevious.body",
]) {
  check(i18nSource.includes(`"${key}"`), `missing previous-decision list label: ${key}`);
}
for (const key of [
  "category.dimension_chain_member_contradiction",
  "results.coverage.chainMemberChains",
  "results.coverage.chainMemberScope",
  "results.coverage.chainMemberScale",
  "results.coverage.chainMemberScaleNote",
  "review.chainMember.heading",
  "review.chainMember.memberPrinted",
  "review.chainMember.memberDrawn",
  "review.chainMember.overallPrinted",
  "review.chainMember.geometricSum",
  "review.chainMember.note",
  "review.evidence.chainMember",
  "review.evidence.chainOverall",
  "review.evidence.chainMemberExtent",
]) {
  check(i18nSource.includes(`"${key}"`), `missing R-J7 surface label: ${key}`);
}

if (failures.length > 0) {
  console.error("Localization contract failures:");
  for (const failure of failures) console.error(`- ${failure}`);
  process.exit(1);
}
console.log(
  `Localization contract OK: ${Object.keys(contract.comparison_states).length} states, ` +
    `${Object.keys(contract.reasons).length} reasons, ${Object.keys(contract.dimension_clauses).length} dimension clauses.`,
);
