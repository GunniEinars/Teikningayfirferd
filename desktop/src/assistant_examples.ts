/**
 * EV-15A-F: suggested assistant questions on the Results page.
 *
 * A chip displays its label in the active interface language, but always sends
 * the Icelandic question: the local assistant and its example questions are
 * Icelandic (EV-15B), and the sent text must stay byte-identical to EV-15A.
 *
 * The list is built per render (through `t`/`tIs`), so a language switch is
 * reflected without reloading this module, and a chip is only offered for an
 * intent the engine's assistant contract supports.
 */

import { t, tIs } from "./i18n.ts";

export interface AssistantExampleDefinition {
  /** Engine intent id; a chip is only offered when the contract supports it. */
  id: string;
  /** i18n key: `t()` for the visible label, `tIs()` for the sent question. */
  key: string;
}

export const ASSISTANT_EXAMPLE_DEFINITIONS: AssistantExampleDefinition[] = [
  { id: "overview.summary", key: "assistant.examples.summary" },
  { id: "findings.count", key: "assistant.examples.findingsCount" },
  { id: "comparisons.count", key: "assistant.examples.comparisonsCount" },
  { id: "findings.pending", key: "assistant.examples.findingsPending" },
  { id: "drawings.unresolved", key: "assistant.examples.drawingsUnresolved" },
  { id: "coverage.limitations", key: "assistant.examples.coverageLimitations" },
  { id: "coverage.ocr", key: "assistant.examples.coverageOcr" },
  { id: "coverage.vlm", key: "assistant.examples.coverageVlm" },
];

export interface AssistantChip {
  id: string;
  /** Text shown on the chip, in the active interface language. */
  label: string;
  /** Text sent to the assistant; always Icelandic. */
  question: string;
}

/**
 * Curated chips for the intents the engine supports. When no curated intent is
 * supported, the engine's own example list is shown unchanged (its question
 * text is already Icelandic, so it is used as both label and question).
 */
export function assistantChips(
  supportedIds: ReadonlySet<string>,
  engineExamples: ReadonlyArray<{ id: string; question: string }>,
): AssistantChip[] {
  const curated = ASSISTANT_EXAMPLE_DEFINITIONS.filter((definition) =>
    supportedIds.has(definition.id),
  ).map((definition) => ({
    id: definition.id,
    label: t(definition.key),
    question: tIs(definition.key),
  }));
  if (curated.length > 0) return curated;
  return engineExamples
    .slice(0, 8)
    .map((example) => ({ id: example.id, label: example.question, question: example.question }));
}
