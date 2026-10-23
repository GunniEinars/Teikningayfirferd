/**
 * Product-neutral analysis assistance status.
 *
 * The local engineering engine is always the primary analysis. External AI is
 * optional assistance. This pure function maps the authoritative consent/key
 * state to neutral Icelandic copy keys used by the analysis card. It performs no
 * I/O and never grants, revokes or upgrades consent.
 */

export type AssistanceState =
  | "authorized"
  | "consent_stale"
  | "consent_missing_key_configured"
  | "consent_missing_no_key"
  | "consent_missing_unknown_key";

export interface AssistanceInput {
  /** The content-bound authorization relevant to the selected analysis mode. */
  authorized: boolean;
  /** "authorized" | "stale" | "required" (backend-authoritative). */
  consentState: string;
  /** Whether a provider API key is configured; null while loading. */
  aiKeyConfigured: boolean | null;
}

export interface AssistancePresentation {
  state: AssistanceState;
  titleKey: string;
  offlineKey: string;
  assistanceKey: string;
  keyKey: string | null;
  tone: "info";
}

const TITLE_KEY = "analysis.offline.title";
const OFFLINE_KEY = "analysis.offline.available";
const MISSING_KEY = "analysis.ai.skipped";
const READY_KEY = "analysis.ai.ready";

export function assistancePresentation(
  input: AssistanceInput,
): AssistancePresentation {
  if (input.authorized) {
    return {
      state: "authorized",
      titleKey: TITLE_KEY,
      offlineKey: OFFLINE_KEY,
      assistanceKey: READY_KEY,
      keyKey: null,
      tone: "info",
    };
  }

  const keyKey =
    input.aiKeyConfigured === true
      ? "analysis.ai.keyConfiguredNoConsent"
      : input.aiKeyConfigured === false
        ? "analysis.ai.keyMissing"
        : null;

  let state: AssistanceState;
  if (input.consentState === "stale") {
    state = "consent_stale";
  } else if (input.aiKeyConfigured === true) {
    state = "consent_missing_key_configured";
  } else if (input.aiKeyConfigured === false) {
    state = "consent_missing_no_key";
  } else {
    state = "consent_missing_unknown_key";
  }

  return {
    state,
    titleKey: TITLE_KEY,
    offlineKey: OFFLINE_KEY,
    assistanceKey: MISSING_KEY,
    keyKey,
    // Missing optional AI consent is normal information, never an error/warning.
    tone: "info",
  };
}
