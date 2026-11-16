/**
 * EV-15B-6: display labels for the analysis job's phase and fixed start message.
 *
 * The Rust job manager emits a closed set of Icelandic phase strings that are also compared
 * as logic keys (`job.phase === "Lokið"`), so the engine value is never changed; only the
 * text shown to the user is mapped here to the interface language. An unknown phase or a
 * dynamic message is shown exactly as received.
 */
import { t } from "./i18n.ts";

const PHASE_KEYS: Record<string, string> = {
  "Undirbúningur": "job.phase.preparing",
  "Lestur og greining": "job.phase.reading",
  "Greining teikninga og vensla": "job.phase.relations",
  "Ákvörðunarbundin greining": "job.phase.decision",
  "Myndgreining og samanburður teikninga": "job.phase.visualCompare",
  "Myndgreining": "job.phase.visual",
  "Stöðvað": "job.phase.stopped",
  "Í bið": "job.phase.paused",
  "Villa": "job.phase.error",
  "Lokið": "job.phase.done",
  "Lokið með takmörkunum": "job.phase.doneLimited",
};

export function jobPhaseLabel(phase: string | null | undefined): string {
  const text = phase ?? "";
  const key = PHASE_KEYS[text];
  return key ? t(key) : text;
}

/** The one fixed start message; every other job message is dynamic and shown as received. */
export function jobMessageLabel(message: string | null | undefined): string {
  const text = message ?? "";
  return text === "Greining hefst…" ? t("job.phase.starting") : text;
}
