/**
 * EV-15B-5: choose the language of engine-written text for display.
 *
 * The engine writes every user-visible sentence once and keeps the Icelandic text as the
 * authority (`x_is`). From 0.10.1 it also attaches the same sentence in English as a
 * sibling (`x_en`) when a message exists for it. Rules:
 *
 * - Icelandic interface: always the `x_is` text.
 * - English interface: the `x_en` text when it is a non-empty string, otherwise the
 *   Icelandic text. Nothing is ever translated here and nothing is guessed: a finding
 *   analysed before 0.10.1 has no English and honestly stays Icelandic (the contract's
 *   `english_text` counts say how many, see `englishFallbackSummary`).
 *
 * Text that is persisted or sent back to the engine (review notes, bulk reasons, the
 * assistant's selected-record context) must use the Icelandic `x_is` value directly, never
 * these helpers: the stored database must never receive interface-language text.
 */
import { getLang } from "./lang.ts";

/**
 * The base names `B` for which `T` declares both `B_is` and `B_en`. This makes the picker
 * typed: a misspelt sibling name is a compile error instead of a silent Icelandic fallback.
 */
export type SiblingBase<T> = {
  [K in keyof T & string]: K extends `${infer B}_is`
    ? `${B}_en` extends keyof T
      ? B
      : never
    : never;
}[keyof T & string];

function nonEmpty(value: unknown): value is string {
  return typeof value === "string" && value.length > 0;
}

/** Pure form (language passed in) so it can be tested without a DOM. */
export function pickText(
  lang: string,
  isText: string | null | undefined,
  enText: string | null | undefined,
): string {
  if (lang === "en" && nonEmpty(enText)) return enText;
  return isText ?? "";
}

/** The text of `obj.base_is` / `obj.base_en` in the interface language. */
export function engineText<T extends object>(obj: T, base: SiblingBase<T>): string {
  const record = obj as Record<string, unknown>;
  const isText = record[`${base}_is`];
  const enText = record[`${base}_en`];
  return pickText(
    getLang(),
    typeof isText === "string" ? isText : null,
    typeof enText === "string" ? enText : null,
  );
}

/**
 * The first available text among several candidate fields (for example an issue group's
 * `subject`, else its `title`). In English an English value of ANY candidate wins over an
 * Icelandic value of an earlier one, so a heading is not Icelandic merely because the
 * preferred field has no English sibling; the Icelandic order applies otherwise.
 */
export function engineTextFirst<T extends object>(
  obj: T,
  bases: readonly SiblingBase<T>[],
): string {
  const record = obj as Record<string, unknown>;
  if (getLang() === "en") {
    for (const base of bases) {
      const value = record[`${base}_en`];
      if (nonEmpty(value)) return value;
    }
  }
  for (const base of bases) {
    const value = record[`${base}_is`];
    if (nonEmpty(value)) return value;
  }
  return "";
}

/**
 * The text of a field whose Icelandic value lives in the unsuffixed key (`reason`) and its
 * English sibling in `reason_en` (the engine's older location/comparison reasons).
 */
export function engineTextPlain(
  isText: string | null | undefined,
  enText: string | null | undefined,
): string {
  return pickText(getLang(), isText, enText);
}

/** A list of sentences where the English list replaces the Icelandic one only if it exists. */
export function engineList(
  isList: readonly string[] | null | undefined,
  enList: readonly string[] | null | undefined,
): string[] {
  if (getLang() === "en" && enList && enList.length > 0) return [...enList];
  return [...(isList ?? [])];
}

/** True when the English interface would show Icelandic for this pair. */
export function fallsBackToIcelandic<T extends object>(
  obj: T,
  base: SiblingBase<T>,
): boolean {
  if (getLang() !== "en") return false;
  const record = obj as Record<string, unknown>;
  return nonEmpty(record[`${base}_is`]) && !nonEmpty(record[`${base}_en`]);
}

export interface EnglishTextCounts {
  findings?: number;
  english_complete?: number;
  english_partial?: number;
  icelandic_only?: number;
}

/**
 * How many findings still show (wholly or partly) Icelandic text in the English interface,
 * from the contract's own counts. `null` when nothing falls back, when the interface is
 * Icelandic, or when the contract carries no counts (older engine).
 */
export function englishFallbackSummary(
  counts: EnglishTextCounts | null | undefined,
): { total: number; missing: number } | null {
  if (getLang() !== "en" || !counts) return null;
  const total = Number(counts.findings ?? 0);
  const missing =
    Number(counts.english_partial ?? 0) + Number(counts.icelandic_only ?? 0);
  if (!total || !missing) return null;
  return { total, missing };
}
