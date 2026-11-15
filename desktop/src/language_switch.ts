/**
 * EV-15A-F: safety rules for the interface-language switch.
 *
 * The switch reloads the window, so two things must be decided before any
 * change is applied:
 *  - the open Settings drawer must not silently lose unsaved input;
 *  - a pending review draft must be stored before the reload.
 *
 * Both decisions are pure and storage-injectable so they are proven in Node.
 * Nothing here reads or writes storage, and the API-key text is only compared
 * (the caller passes the field's current value); it is never stored anywhere.
 */

import { normalizeLang } from "./lang.ts";

export interface SettingsDirtyInput {
  /** Current text of the Python-path field. */
  pythonPath: string;
  /** Current text of the engine-directory field. */
  engineDir: string;
  /** Current text of the API-key field; read for dirtiness only. */
  apiKey: string;
  /** Saved `python_path`, `null`/`undefined` when unset. */
  savedPythonPath: string | null | undefined;
  /** Saved `engine_dir`, `null`/`undefined` when unset. */
  savedEngineDir: string | null | undefined;
}

/** Compare a path the way the save path stores it: trimmed, empty is unset. */
function normalizedPath(value: string | null | undefined): string | null {
  const trimmed = (value ?? "").trim();
  return trimmed === "" ? null : trimmed;
}

/**
 * True when switching the interface language would discard unsaved input.
 *
 * A path field counts when it differs from the saved value after trimming (the
 * save action trims too, so surrounding whitespace is not a change). The key
 * field counts only when it holds a non-whitespace value: the save action
 * refuses an empty key, so whitespace is not a pending key.
 */
export function settingsDirty(input: SettingsDirtyInput): boolean {
  if (normalizedPath(input.pythonPath) !== normalizedPath(input.savedPythonPath)) return true;
  if (normalizedPath(input.engineDir) !== normalizedPath(input.savedEngineDir)) return true;
  return input.apiKey.trim() !== "";
}

export interface LanguageSwitchInput {
  /** The language the operator chose. */
  value: "is" | "en";
  /** Persist a pending review draft; `false` means it could not be stored. */
  flushPendingReviewDraft: () => boolean;
  /** Save the `locale` setting; a failed save is reported through the next getter, never thrown. */
  saveLocale: (value: "is" | "en") => Promise<void>;
  /** The persisted locale after the save attempt (the settings value). */
  persistedLocale: () => unknown;
  /** Apply the language to the running window. */
  applyLanguage: (value: "is" | "en") => void;
  /** Reload the window in the newly applied language. */
  reload: () => void;
}

export type LanguageSwitchOutcome = "switched" | "draft_not_saved" | "save_failed";

/**
 * EV-15A-N: keep the Settings drawer open for a language-control click.
 *
 * The Settings drawer is mounted inside an overlay whose click handler closes
 * the drawer, so a click that bubbles from a control inside it removes the
 * drawer (and with it the in-place "unsaved settings" notice). The language
 * choice and the notice's own buttons must stop that one click; nothing else
 * about the bubble is changed.
 */
export function stopBubbledDrawerClose(event: { stopPropagation(): void }): void {
  event.stopPropagation();
}

/**
 * Run the switch in the only order that cannot leave a half-applied language:
 * the draft flush happens first, so a failed flush has saved nothing; the
 * language is applied only after the persisted value proves the save happened.
 */
export async function performLanguageSwitch(
  input: LanguageSwitchInput,
): Promise<LanguageSwitchOutcome> {
  if (!input.flushPendingReviewDraft()) return "draft_not_saved";
  await input.saveLocale(input.value);
  if (normalizeLang(input.persistedLocale()) !== input.value) return "save_failed";
  input.applyLanguage(input.value);
  input.reload();
  return "switched";
}
