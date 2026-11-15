// PHASE 3C-1 previous-decision banner contract.
//
// Exercises the pure production helpers in `src/previous_decision.ts` and the
// exact Icelandic i18n texts they look up. No DOM, database or project data is
// used. These rules are safety-relevant: a decision is never applied without an
// explicit human action, and a rejected/resolved decision is never confirmable.

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import {
  CONFIRMATION_NOTE_SUFFIX_MAX,
  PREVIOUS_DECISION_GENERIC_REASON_KEY,
  confirmationNote,
  hasKnownReviewStatus,
  previousDecisionView,
  reasonKey,
} from "../src/previous_decision.ts";
import { formatDate } from "../src/format.ts";
import { t } from "../src/i18n.ts";

const here = dirname(fileURLToPath(import.meta.url));
const i18nSource = readFileSync(join(here, "..", "src", "i18n.ts"), "utf8");

function pd(overrides = {}) {
  return {
    status: "accepted",
    reviewed_by: "prófari",
    reviewed_at: "2026-11-01T12:00:00",
    note: null,
    source_run_id: "run-a",
    source_run_started_at: "2026-11-01T09:00:00",
    source_finding_id: 7,
    source_kind: "phase3_finding",
    chain_depth: 1,
    classification: "candidate",
    reason: null,
    carry_policy_version: "1.0.0",
    ...overrides,
  };
}

function finding(overrides = {}) {
  return {
    finding_id: 1,
    kind: "phase3_finding",
    category: "conflicting_marker_target",
    severity: "inquiry",
    confidence: "possible_inconsistency",
    review_status: "unreviewed",
    review_note: null,
    reviewed_by: null,
    reviewed_at: null,
    review_revision: 0,
    title_is: "",
    summary_is: "",
    detail_is: "",
    uncertainty_is: null,
    fingerprint: "fp-1",
    evidence: {
      source: null,
      target: null,
      source_locations: [],
      target_locations: [],
      linked_drawings: [],
    },
    previous_decision: null,
    ...overrides,
  };
}

// --- Visibility rules -------------------------------------------------------

assert.equal(previousDecisionView(finding(), false), null, "no previous decision");
assert.equal(
  previousDecisionView(
    finding({ review_status: "accepted", previous_decision: pd() }),
    false,
  ),
  null,
  "already reviewed in this run never nags",
);
assert.equal(
  previousDecisionView(finding({ machine_stale: true, previous_decision: pd() }), false),
  null,
  "machine-stale finding hides the banner",
);

const candidate = previousDecisionView(
  finding({ previous_decision: pd() }),
  false,
);
assert.ok(candidate, "candidate banner shown");
assert.equal(candidate.kind, "candidate");
assert.equal(candidate.titleKey, "review.previous.candidate.title");
assert.equal(candidate.reasonKey, null);
assert.equal(candidate.canConfirm, true);
assert.equal(candidate.canPrefill, true);
assert.equal(candidate.bodyParams.status, "Samþykkt");
assert.equal(candidate.bodyParams.reviewer, "prófari");
assert.equal(candidate.bodyParams.date, formatDate("2026-11-01T12:00:00"));

const deferred = previousDecisionView(
  finding({ previous_decision: pd({ status: "deferred" }) }),
  false,
);
assert.equal(deferred.kind, "candidate");
assert.equal(deferred.canConfirm, true, "deferred is confirmable");
assert.equal(deferred.bodyParams.status, "Frestað");

// A dirty draft disables both actions without removing the banner.
const candidateDirty = previousDecisionView(
  finding({ previous_decision: pd() }),
  true,
);
assert.equal(candidateDirty.kind, "candidate");
assert.equal(candidateDirty.canConfirm, false, "dirty draft cannot confirm");
assert.equal(candidateDirty.canPrefill, false, "dirty draft cannot prefill");

// --- Defence in depth -------------------------------------------------------

for (const status of ["rejected", "resolved"]) {
  const degraded = previousDecisionView(
    finding({ previous_decision: pd({ status, classification: "candidate" }) }),
    false,
  );
  assert.equal(degraded.kind, "needs", `${status} candidate is degraded`);
  assert.equal(degraded.canConfirm, false, `${status} never confirms`);
  assert.equal(
    degraded.reasonKey,
    "review.previous.reason.rejected_or_resolved_never_auto",
  );
}

const needs = previousDecisionView(
  finding({
    previous_decision: pd({
      status: "accepted",
      classification: "needs_confirmation",
      reason: "evidence_changed",
    }),
  }),
  false,
);
assert.equal(needs.kind, "needs");
assert.equal(needs.canConfirm, false);
assert.equal(needs.canPrefill, true);
assert.equal(needs.titleKey, "review.previous.needs.title");

// --- EV-14G F1: a missing/invalid status never offers a prefill -------------
// The engine emits `status: null` for a chain-gap carry entry. Prefilling it
// would copy nothing while saving the confirmation note against `unreviewed`.
for (const status of [null, ""]) {
  const bare = previousDecisionView(
    finding({
      previous_decision: pd({
        status,
        reviewed_by: null,
        reviewed_at: null,
        classification: "needs_confirmation",
        reason: "chain_gap",
      }),
    }),
    false,
  );
  assert.equal(bare.kind, "needs", `status ${JSON.stringify(status)} keeps the banner`);
  assert.equal(bare.canConfirm, false);
  assert.equal(bare.canPrefill, false, "no status means nothing to prefill");
  assert.equal(
    bare.reasonKey,
    "review.previous.reason.chain_gap",
    "the reason text is still shown",
  );
}

// A known status keeps the prefill exactly as before, including rejected.
for (const status of ["accepted", "deferred", "rejected", "resolved", "unreviewed", "open"]) {
  const known = previousDecisionView(
    finding({
      previous_decision: pd({ status, classification: "needs_confirmation" }),
    }),
    false,
  );
  assert.equal(known.canPrefill, true, `status ${status} still offers a prefill`);
}

assert.equal(hasKnownReviewStatus(null), false);
assert.equal(hasKnownReviewStatus(""), false);
assert.equal(hasKnownReviewStatus("a_future_status"), false);
assert.equal(hasKnownReviewStatus("rejected"), true);
assert.equal(needs.reasonKey, "review.previous.reason.evidence_changed");

const needsDirty = previousDecisionView(
  finding({
    previous_decision: pd({
      classification: "needs_confirmation",
      reason: "evidence_changed",
    }),
  }),
  true,
);
assert.equal(needsDirty.canPrefill, false, "dirty draft cannot prefill");

// Unknown/new values never crash and never become confirmable.
const unknownReason = previousDecisionView(
  finding({
    previous_decision: pd({
      classification: "needs_confirmation",
      reason: "a_reason_from_a_future_engine",
    }),
  }),
  false,
);
assert.equal(unknownReason.kind, "needs");
assert.equal(unknownReason.canConfirm, false);
assert.equal(unknownReason.reasonKey, PREVIOUS_DECISION_GENERIC_REASON_KEY);

const unknownClassification = previousDecisionView(
  finding({
    previous_decision: pd({ classification: "something_else", reason: null }),
  }),
  false,
);
assert.equal(unknownClassification.kind, "needs");
assert.equal(unknownClassification.canConfirm, false);
assert.equal(unknownClassification.reasonKey, PREVIOUS_DECISION_GENERIC_REASON_KEY);

// --- Reason mapping and exact Icelandic texts ------------------------------

const reasons = [
  "rejected_or_resolved_never_auto",
  "evidence_changed",
  "version_changed",
  "version_unproven",
  "context_changed",
  "context_unproven",
  "current_stale",
  "current_source_unverified",
  "chain_gap",
];
for (const reason of reasons) {
  const key = reasonKey(reason);
  assert.equal(key, `review.previous.reason.${reason}`);
  assert.ok(i18nSource.includes(`"${key}"`), `missing i18n key: ${key}`);
  assert.notEqual(t(key), key, `untranslated i18n key: ${key}`);
}
assert.equal(reasonKey("unknown_reason"), PREVIOUS_DECISION_GENERIC_REASON_KEY);
assert.ok(i18nSource.includes(`"${PREVIOUS_DECISION_GENERIC_REASON_KEY}"`));

assert.equal(
  t("review.previous.reason.rejected_or_resolved_never_auto"),
  "Hafnað eða leyst áður. Slíkar ákvarðanir flytjast aldrei sjálfkrafa yfir.",
);
assert.equal(
  t("review.previous.reason.evidence_changed"),
  "Sönnunargögn athugasemdarinnar breyttust.",
);
assert.equal(
  t("review.previous.reason.version_changed"),
  "Greiningarvél eða reglur breyttust milli greininga.",
);
assert.equal(
  t("review.previous.reason.version_unproven"),
  "Ekki tókst að sýna fram á að greiningarútgáfan sé sú sama.",
);
assert.equal(
  t("review.previous.reason.context_changed"),
  "Tengd gögn sem athugasemdin byggir á breyttust.",
);
assert.equal(
  t("review.previous.reason.context_unproven"),
  "Ekki hægt að sýna fram á að tengd gögn séu óbreytt.",
);
assert.equal(
  t("review.previous.reason.current_stale"),
  "Athugasemdin fannst ekki í nýjustu greiningu.",
);
assert.equal(
  t("review.previous.reason.current_source_unverified"),
  "Ekki tókst að sannreyna upprunaskrár núverandi greiningar.",
);
assert.equal(t("review.previous.reason.chain_gap"), "Keðja fyrri greininga er rofin.");
assert.equal(
  t("review.previous.reason.generic"),
  "Fyrri ákvörðun er til en aðstæður hafa ekki verið staðfestar.",
);

// Banner titles, actions and the no-auto-apply statement.
assert.equal(t("review.previous.candidate.title"), "Fyrri ákvörðun úr eldri greiningu");
assert.equal(t("review.previous.needs.title"), "Fyrri ákvörðun — þarf staðfestingu");
assert.equal(t("review.previous.confirm"), "Staðfesta fyrri ákvörðun");
assert.equal(t("review.previous.prefill"), "Nota sem drög");
assert.equal(
  t("review.previous.dirtyBlocked"),
  "Vistaðu eða hentu óvistuðum breytingum fyrst.",
);
assert.ok(
  t("review.previous.candidate.body").includes(
    "Ákvörðunin hefur ekki verið yfirfærð sjálfkrafa",
  ),
);
assert.ok(t("review.previous.candidate.body").includes("{status}"));
assert.ok(t("review.previous.candidate.body").includes("{date}"));
assert.ok(t("review.previous.candidate.body").includes("{reviewer}"));
assert.ok(t("review.previous.needs.body").startsWith("Fyrri ákvörðun:"));
assert.ok(t("review.previous.confirmNote").includes("Staðfest eftir endurgreiningu."));

// --- Confirmation provenance note ------------------------------------------

const note = confirmationNote(pd({ note: "Skoðað og samþykkt" }));
const lines = note.split("\n");
assert.equal(lines.length, 2, "previous note is appended on a new line");
assert.ok(lines[0].includes("Staðfest eftir endurgreiningu"));
assert.ok(lines[0].includes("Samþykkt"), "status label");
assert.ok(lines[0].includes(formatDate("2026-11-01T12:00:00")), "formatted date");
assert.ok(lines[0].includes("prófari"), "reviewer");
assert.equal(lines[1], "Skoðað og samþykkt");

const noNote = confirmationNote(pd({ note: null }));
assert.equal(noNote.split("\n").length, 1, "no trailing newline without a note");

// Raw HTML and control characters never reach the saved note.
const htmlNote = confirmationNote(
  pd({ note: "<b>Halló</b> <script>alert(1)</script>\u0007" }),
);
assert.ok(!/[<>]/.test(htmlNote), "no raw HTML tags in the note");
assert.ok(htmlNote.includes("Halló"));
assert.equal(htmlNote.split("\n").length, 2);

// The previous note is capped and the whole suffix stays bounded.
const long = confirmationNote(pd({ note: "x".repeat(400) }));
const suffix = long.split("\n")[1];
assert.equal(suffix.length, CONFIRMATION_NOTE_SUFFIX_MAX);
assert.ok(suffix.endsWith("…"));

// Unknown reason still produces a truthful Icelandic generic sentence.
assert.equal(
  t(reasonKey("future_reason")),
  "Fyrri ákvörðun er til en aðstæður hafa ekki verið staðfestar.",
);

console.log("Previous-decision banner contract OK.");
