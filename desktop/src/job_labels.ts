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

const MESSAGE_KEYS: Record<string, string> = {
  "Greining hefst…": "job.phase.starting",
  "Greiningu lokið.": "job.message.done",
  "Greiningu var stöðvað. Hægt er að halda áfram.": "job.message.stopped",
  "Yfirferð lokið með takmörkunum: eftir eru óleyst atriði eða skráðar takmarkanir.":
    "job.message.doneLimited",
};

/**
 * The fixed job messages and the "Skref i/n: phase" progress line are mapped to the interface
 * language; every other (dynamic) message is shown exactly as received.
 */
export function jobMessageLabel(message: string | null | undefined): string {
  const text = message ?? "";
  const key = MESSAGE_KEYS[text];
  if (key) return t(key);
  const step = /^Skref (\d+)\/(\d+): (.+)$/.exec(text);
  if (step) {
    return t("job.message.step", { i: step[1], n: step[2], phase: jobPhaseLabel(step[3]) });
  }
  return text;
}
