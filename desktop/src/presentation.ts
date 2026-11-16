/**
 * Central Icelandic presentation layer.
 *
 * The engine's persisted identifiers and evidence text are never changed. This
 * module only maps internal comparison states/reasons to user-facing Icelandic
 * wording. It reads the same contract that the PDF engine packages, so the UI
 * and both report kinds cannot drift apart.
 */

import rawEn from "./presentation_en.json";
import rawIs from "./presentation_is.json";
import { t } from "./i18n.ts";
import { getLang } from "./lang.ts";

interface PatternRule {
  pattern: string;
  text: string;
}

interface PresentationData {
  human_review: { heading: string; statement: string };
  comparison_states: Record<string, string>;
  comparison_state_short: Record<string, string>;
  comparison_groups: Record<string, string>;
  comparison_group_labels: Record<string, string>;
  comparison_group_notes: Record<string, string>;
  comparison_notes: Record<string, string>;
  comparison_authorities: Record<string, string>;
  comparison_outcomes: Record<string, string>;
  comparison_values: Record<string, string>;
  comparison_types: Record<string, string>;
  element_types: Record<string, string>;
  directions: Record<string, string>;
  marker_types: Record<string, string>;
  scale_statuses: Record<string, string>;
  scale_authorities: Record<string, string>;
  identity_scopes: Record<string, string>;
  orientations: Record<string, string>;
  association_statuses: Record<string, string>;
  property_statuses: Record<string, string>;
  scope_kinds: Record<string, string>;
  properties: Record<string, string>;
  locations: Record<string, string>;
  reference_statuses: Record<string, string>;
  drawing_set_availability: Record<string, string>;
  drawing_set_evidence_states: Record<string, string>;
  drawing_set_review_statuses: Record<string, string>;
  reasons: Record<string, string>;
  reason_patterns: PatternRule[];
  dimension_clauses: Record<string, string>;
  dimension_patterns: PatternRule[];
  fallbacks: Record<string, string> & { marker_detail_prefix: string };
}

const P_IS = rawIs as unknown as PresentationData;
const P_EN = rawEn as unknown as PresentationData;

/** The presentation map of the active interface language. */
function P(): PresentationData {
  return getLang() === "en" ? P_EN : P_IS;
}

export type ComparisonGroup =
  | "equal"
  | "different"
  | "notComparable"
  | "unresolved"
  | "incomplete"
  | "unknown";

function fallbackReason(): string {
  return P().fallbacks.reason;
}

function fill(template: string, values: string[]): string {
  return template
    .replace(/\{(\d+)\}/g, (_m, index: string) => values[Number(index)] ?? "")
    .replace(/\{scale\}/g, values[0] ?? "")
    .replace(/\{declarations\}/g, values[0] ?? "");
}

function applyRules(text: string, rules: PatternRule[]): string | null {
  for (const rule of rules) {
    let re: RegExp;
    try {
      re = new RegExp(rule.pattern);
    } catch {
      continue;
    }
    const match = re.exec(text);
    if (match) return fill(rule.text, match.slice(1));
  }
  return null;
}

/** Icelandic letters make an already-localized legacy string safe to keep. */
function hasIcelandic(text: string): boolean {
  return /[ðþæöáéíóúý]/i.test(text);
}

/**
 * Detect English engine prose even when it contains an Icelandic identifier.
 * A string with one Icelandic letter is not automatically localized.
 */
export function isLikelyEnglish(text: string): boolean {
  const s = text.trim();
  if (!s) return false;
  return /\b(the|and|or|not|this|that|with|from|is|are|was|were|has|have|to|in|on|by|as|at|it|its|for|source|target|measured|measurement|values?|comparison|property|properties|element|direction|equal|different|datum|unit|evidence|model|supported|unsupported|conflict|incomplete|unresolved|failed|missing|refused|unknown)\b/i.test(s);
}

export function humanReviewHeading(): string {
  return P().human_review.heading;
}

export function humanReviewStatement(): string {
  return P().human_review.statement;
}

const STATE_ALIASES: Record<string, string> = {
  source_conflict: "conflicting_source_observations",
  evaluation_error: "incomplete_or_failed",
};

function canonicalState(state: string | null | undefined): string | null | undefined {
  if (!state) return state;
  return STATE_ALIASES[state] ?? state;
}

export function comparisonStateLabel(
  state: string | null | undefined,
  short = false,
): string {
  if (!state) return P().comparison_states.unknown;
  const map = short ? P().comparison_state_short : P().comparison_states;
  const canonical = canonicalState(state) ?? state;
  return map[canonical] ?? t("presentation.unknownState", { state });
}

export function comparisonGroupKey(state: string | null | undefined): ComparisonGroup {
  if (!state) return "unknown";
  const group = P().comparison_groups[canonicalState(state) ?? state];
  if (
    group === "equal" ||
    group === "different" ||
    group === "notComparable" ||
    group === "unresolved" ||
    group === "incomplete"
  ) {
    return group;
  }
  return "unknown";
}

export function comparisonGroupLabel(group: ComparisonGroup): string {
  return P().comparison_group_labels[group] ?? P().comparison_group_labels.unknown;
}

export function comparisonGroupNote(group: ComparisonGroup): string {
  return P().comparison_group_notes[group] ?? P().comparison_group_notes.unknown;
}

export function isMeasurementComparison(
  comparisonType: string | null | undefined,
  propertyName: string | null | undefined,
): boolean {
  if (comparisonType === "numeric_measurement" || comparisonType === "elevation_level") {
    return true;
  }
  if (comparisonType) return false;
  if (!propertyName) return true;
  return !/identifier|target|reference/.test(propertyName);
}

export function comparisonNote(
  state: string | null | undefined,
  measurement = true,
): string {
  if (state === "model_claim_unsupported") return P().comparison_notes.modelClaim;
  if (state === "model_verdict_conflicts_with_evidence") {
    return P().comparison_notes.modelConflict;
  }
  if (state === "conflicting_source_observations" || state === "source_conflict") {
    return P().comparison_notes.conflictingSource;
  }
  if (state === "incomplete_or_failed" || state === "evaluation_error") {
    return P().comparison_notes.incompleteFailed;
  }
  const group = comparisonGroupKey(state);
  if (group === "equal") {
    return measurement ? P().comparison_notes.equal : P().comparison_notes.equalIdentifier;
  }
  if (group === "different") {
    return measurement
      ? P().comparison_notes.different
      : P().comparison_notes.differentIdentifier;
  }
  if (group === "notComparable") return P().comparison_notes.notComparable;
  if (group === "unresolved") return P().comparison_notes.unresolved;
  if (group === "incomplete") return P().comparison_notes.incomplete;
  return P().comparison_notes.unknown;
}

function mapped(map: Record<string, string>, value: string | null | undefined): string {
  if (!value) return "–";
  return map[value] ?? value;
}

export function scaleStatusLabel(value: string | null | undefined): string {
  return mapped(P().scale_statuses, value);
}

export function scaleAuthorityLabel(value: string | null | undefined): string {
  return mapped(P().scale_authorities, value);
}

export function identityScopeLabel(value: string | null | undefined): string {
  return mapped(P().identity_scopes, value);
}

export function orientationLabel(value: string | null | undefined): string {
  return mapped(P().orientations, value);
}

export function associationStatusLabel(value: string | null | undefined): string {
  return mapped(P().association_statuses, value);
}

export function propertyStatusLabel(value: string | null | undefined): string {
  return mapped(P().property_statuses, value);
}

export function scopeKindLabel(value: string | null | undefined): string {
  return mapped(P().scope_kinds, value);
}

export function comparisonAuthorityLabel(value: string | null | undefined): string {
  if (!value) return "—";
  return P().comparison_authorities[value] ?? value;
}

export function comparisonOutcomeLabel(value: string | null | undefined): string {
  if (!value) return "—";
  return P().comparison_outcomes[value] ?? value;
}

export function comparisonValueLabel(value: string | null | undefined): string {
  if (!value || value === "-") return "–";
  const project = /^project:(.+)$/.exec(value);
  if (project) return t("presentation.projectBasis", { value: project[1] });
  return P().comparison_values[value] ?? value;
}

export function comparisonTypeLabel(value: string | null | undefined): string {
  if (!value) return "–";
  return P().comparison_types[value] ?? value;
}

export function elementTypeLabel(value: string | null | undefined): string {
  if (!value) return "–";
  return P().element_types[value] ?? value;
}

export function directionLabel(value: string | null | undefined): string {
  if (!value) return "";
  return P().directions[value] ?? value;
}

export function propertyLabel(value: string | null | undefined): string {
  if (!value) return "–";
  return P().properties[value] ?? value;
}

export function locationStatusLabel(value: string | null | undefined): string {
  if (!value) return "–";
  return P().locations[value] ?? value;
}

export function referenceStatusLabel(value: string | null | undefined): string {
  if (!value) return "–";
  return P().reference_statuses[value] ?? value;
}

function mappedOrUnknown(
  map: Record<string, string>,
  value: string | null | undefined,
): string {
  if (!value) return "–";
  return map[value] ?? map.unknown;
}

export function drawingSetAvailabilityLabel(value: string | null | undefined): string {
  return mappedOrUnknown(P().drawing_set_availability, value);
}

export function drawingSetEvidenceStateLabel(value: string | null | undefined): string {
  return mappedOrUnknown(P().drawing_set_evidence_states, value);
}

export function drawingSetReviewStatusLabel(value: string | null | undefined): string {
  return mappedOrUnknown(P().drawing_set_review_statuses, value);
}

/**
 * Localize a stored comparison/reference reason without mutating it.
 * Unknown English prose is replaced by a truthful Icelandic fallback; callers
 * that keep the raw value must label it explicitly as "Tæknileg skráning".
 */
export function localizeReason(value: string | null | undefined): string {
  if (!value) return "—";
  const text = value.trim();
  if (!text) return "—";
  const exact = P().reasons[text];
  if (exact) return exact;
  const patterned = applyRules(text, P().reason_patterns);
  if (patterned) return patterned;
  if (isLikelyEnglish(text)) return fallbackReason();
  if (hasIcelandic(text)) return text;
  return fallbackReason();
}

/** True when the stored string still needs a labelled technical/detail view. */
export function reasonNeedsTechnicalDetail(value: string | null | undefined): boolean {
  if (!value) return false;
  const text = value.trim();
  if (!text) return false;
  if (P().reasons[text]) return false;
  if (applyRules(text, P().reason_patterns)) return false;
  return isLikelyEnglish(text) || !hasIcelandic(text);
}

export function technicalLabel(): string {
  return P().fallbacks.technical;
}

/**
 * Localize the structured clause list stored on a dimension annotation.
 * Returns null when any clause is unknown so the UI can show the explicit
 * technical record instead of silently dropping engineering meaning.
 */
export function localizeDimensionReason(value: string | null | undefined): string | null {
  if (!value) return null;
  const text = value.trim();
  if (!text) return null;
  if (!isLikelyEnglish(text) && hasIcelandic(text)) return text;
  const clauses = text
    .split(";")
    .map((clause) => clause.trim().replace(/\.$/, ""))
    .filter(Boolean);
  if (clauses.length === 0) return null;
  const out: string[] = [];
  for (const clause of clauses) {
    const exact = P().dimension_clauses[clause];
    if (exact) {
      out.push(exact);
      continue;
    }
    const patterned = applyRules(clause, P().dimension_patterns);
    if (patterned) {
      out.push(patterned);
      continue;
    }
    if (isLikelyEnglish(clause)) return null;
    if (hasIcelandic(clause)) {
      out.push(clause);
      continue;
    }
    return null;
  }
  const normalized = [out[0], ...out.slice(1).map((part) => part.charAt(0).toLowerCase() + part.slice(1))];
  const joined = normalized.join("; ");
  return joined.charAt(0).toUpperCase() + joined.slice(1) + ".";
}

/**
 * Localize the engine-generated marker-type token inside a stored finding
 * detail. The prose and all drawing identifiers stay exactly as persisted.
 */
export function localizeFindingDetail(text: string | null | undefined): string {
  if (!text) return "—";
  // The Icelandic engine text says "(gerð: <code>)". The English engine text (EV-15B-1b)
  // says "(kind: <code>)" with the same raw marker code, so both forms resolve the code
  // through the active presentation vocabulary and never leak the raw identifier.
  return text.replace(
    /\((gerð|kind):\s*([A-Za-z_]+)\)/g,
    (_match, word: string, kind: string) => {
      const label = P().marker_types[kind];
      const prefix = word === "kind" ? "kind" : P().fallbacks.marker_detail_prefix;
      return `(${prefix}: ${label ?? P().marker_types.unknown})`;
    },
  );
}
