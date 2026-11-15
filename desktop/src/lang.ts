/**
 * Interface language (EV-15A).
 *
 * Icelandic is the default and the only language the engine writes in. A
 * missing, empty or invalid stored value is Icelandic; only the exact value
 * "en" selects English. The persisted preference is the existing `locale`
 * settings field, saved through `saveSettings` — this module holds no storage
 * of its own and never writes anything.
 */

export type Lang = "is" | "en";

type Listener = (lang: Lang) => void;

const listeners = new Set<Listener>();
let current: Lang = "is";

/** Only exactly "en" is English; everything else (null, "", "EN", "de") is Icelandic. */
export function normalizeLang(value: unknown): Lang {
  return value === "en" ? "en" : "is";
}

export function getLang(): Lang {
  return current;
}

function applyDocumentLang(lang: Lang): void {
  if (typeof document !== "undefined" && document.documentElement) {
    document.documentElement.lang = lang;
  }
}

/**
 * Set the active interface language and notify subscribers.
 *
 * Persistence is deliberately the caller's job (Settings saves `locale` and
 * then applies it), so a failed save can never leave the UI in a language the
 * next start would not restore.
 */
export function setLang(value: unknown): Lang {
  const next = normalizeLang(value);
  const changed = next !== current;
  current = next;
  applyDocumentLang(next);
  if (changed) {
    for (const fn of Array.from(listeners)) fn(next);
  }
  return next;
}

export function onLangChange(fn: Listener): () => void {
  listeners.add(fn);
  return () => {
    listeners.delete(fn);
  };
}
