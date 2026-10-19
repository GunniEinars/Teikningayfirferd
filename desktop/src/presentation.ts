/**
 * Central Icelandic presentation layer.
 *
 * The engine's persisted identifiers and evidence text are never changed. This
 * module only maps internal comparison states/reasons to user-facing Icelandic
 * wording. It reads the same contract that the PDF engine packages, so the UI
 * and both report kinds cannot drift apart.
 */

import raw from "./presentation_is.json";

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
  comparison_notes: Record<string, string>;
  comparison_authorities: Record<string, string>;
  comparison_outcomes: Record<string, string>;
  comparison_values: Record<string, string>;
  comparison_types: Record<string, string>;
  element_types: Record<string, string>;
  directions: Record<string, string>;
  marker_types: Record<string, string>;
  properties: Record<string, string>;
  locations: Record<string, string>;
  reference_statuses: Record<string, string>;
  reasons: Record<string, string>;
  reason_patterns: PatternRule[];
  dimension_clauses: Record<string, string>;
  dimension_patterns: PatternRule[];
  fallbacks: Record<string, string>;
}

const P = raw as unknown as PresentationData;

export type ComparisonGroup =
  | "equal"
  | "different"
  | "notComparable"
  | "unresolved"
  | "incomplete"
  | "unknown";

const FALLBACK_REASON = P.fallbacks.reason;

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

/** English prose is detectable; bare machine identifiers are not "English". */
export function isLikelyEnglish(text: string): boolean {
  const s = text.trim();
  if (!s || hasIcelandic(s)) return false;
  return /\s/.test(s) && /[A-Za-z]{3}/.test(s);
}

export function humanReviewHeading(): string {
  return P.human_review.heading;
}

export function humanReviewStatement(): string {
  return P.human_review.statement;
}

export function comparisonStateLabel(
  state: string | null | undefined,
  short = false,
): string {
  if (!state) return P.comparison_states.unknown;
  const map = short ? P.comparison_state_short : P.comparison_states;
  return map[state] ?? P.comparison_states.unknown;
}

export function comparisonGroupKey(state: string | null | undefined): ComparisonGroup {
  if (!state) return "unknown";
  const group = P.comparison_groups[state];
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
  return P.comparison_group_labels[group] ?? P.comparison_group_labels.unknown;
}

export function comparisonNote(state: string | null | undefined): string {
  if (state === "model_claim_unsupported") return P.comparison_notes.modelClaim;
  const group = comparisonGroupKey(state);
  if (group === "equal") return P.comparison_notes.equal;
  if (group === "different") return P.comparison_notes.different;
  if (group === "notComparable") return P.comparison_notes.notComparable;
  if (group === "unresolved") return P.comparison_notes.unresolved;
  if (group === "incomplete") return P.comparison_notes.incomplete;
  return P.comparison_notes.unknown;
}

export function comparisonAuthorityLabel(value: string | null | undefined): string {
  if (!value) return "—";
  return P.comparison_authorities[value] ?? P.fallbacks.unknown;
}

export function comparisonOutcomeLabel(value: string | null | undefined): string {
  if (!value) return "—";
  return P.comparison_outcomes[value] ?? P.fallbacks.unknown;
}

export function comparisonValueLabel(value: string | null | undefined): string {
  if (!value || value === "-") return "–";
  const project = /^project:(.+)$/.exec(value);
  if (project) return `verkefnisviðmið ${project[1]}`;
  return P.comparison_values[value] ?? P.fallbacks.unknown;
}

export function comparisonTypeLabel(value: string | null | undefined): string {
  if (!value) return "–";
  return P.comparison_types[value] ?? P.fallbacks.unknown_comparison_type;
}

export function elementTypeLabel(value: string | null | undefined): string {
  if (!value) return "–";
  return P.element_types[value] ?? P.fallbacks.unknown_element;
}

export function directionLabel(value: string | null | undefined): string {
  if (!value) return "";
  return P.directions[value] ?? P.fallbacks.unknown;
}

export function propertyLabel(value: string | null | undefined): string {
  if (!value) return "–";
  return P.properties[value] ?? P.fallbacks.unknown_property;
}

export function locationStatusLabel(value: string | null | undefined): string {
  if (!value) return "–";
  return P.locations[value] ?? P.fallbacks.unknown;
}

export function referenceStatusLabel(value: string | null | undefined): string {
  if (!value) return "–";
  return P.reference_statuses[value] ?? P.fallbacks.unknown;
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
  const exact = P.reasons[text];
  if (exact) return exact;
  const patterned = applyRules(text, P.reason_patterns);
  if (patterned) return patterned;
  if (hasIcelandic(text)) return text;
  return FALLBACK_REASON;
}

/** True when the stored string still needs a labelled technical/detail view. */
export function reasonNeedsTechnicalDetail(value: string | null | undefined): boolean {
  if (!value) return false;
  const text = value.trim();
  if (!text) return false;
  if (P.reasons[text]) return false;
  if (applyRules(text, P.reason_patterns)) return false;
  return !hasIcelandic(text);
}

export function technicalLabel(): string {
  return P.fallbacks.technical;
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
  if (hasIcelandic(text)) return text;
  const clauses = text
    .split(";")
    .map((clause) => clause.trim().replace(/\.$/, ""))
    .filter(Boolean);
  if (clauses.length === 0) return null;
  const out: string[] = [];
  for (const clause of clauses) {
    const exact = P.dimension_clauses[clause];
    if (exact) {
      out.push(exact);
      continue;
    }
    const patterned = applyRules(clause, P.dimension_patterns);
    if (patterned) {
      out.push(patterned);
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
  return text.replace(/\(gerð:\s*([A-Za-z_]+)\)/g, (_match, kind: string) => {
    const label = P.marker_types[kind];
    return `(gerð: ${label ?? P.marker_types.unknown})`;
  });
}
