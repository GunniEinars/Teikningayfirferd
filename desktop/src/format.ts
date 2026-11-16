/**
 * Locale-aware formatting helpers.
 *
 * Icelandic uses '.' as the thousands separator and ',' as the decimal
 * separator, and dates are commonly written "9. október 2026" or numerically
 * "09.10.2026". English (EV-15A) uses ',' and '.', with English month names and
 * day-first numeric dates (en-GB); the Icelandic output is byte-identical to
 * the pre-EV-15A behaviour.
 */

import { getLang } from "./lang.ts";

const MONTHS_IS = [
  "janúar",
  "febrúar",
  "mars",
  "apríl",
  "maí",
  "júní",
  "júlí",
  "ágúst",
  "september",
  "október",
  "nóvember",
  "desember",
];

const MONTHS_ABBR_IS = [
  "jan.",
  "feb.",
  "mar.",
  "apr.",
  "maí",
  "jún.",
  "júl.",
  "ágú.",
  "sep.",
  "okt.",
  "nóv.",
  "des.",
];

const MONTHS_EN = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

const MONTHS_ABBR_EN = [
  "Jan.",
  "Feb.",
  "Mar.",
  "Apr.",
  "May",
  "Jun.",
  "Jul.",
  "Aug.",
  "Sep.",
  "Oct.",
  "Nov.",
  "Dec.",
];

/** Month names follow the active interface language (resolved per call). */
function months(abbreviated = false): string[] {
  if (getLang() === "en") return abbreviated ? MONTHS_ABBR_EN : MONTHS_EN;
  return abbreviated ? MONTHS_ABBR_IS : MONTHS_IS;
}

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "–";
  const fixed = Math.round(value);
  const negative = fixed < 0;
  const digits = Math.abs(fixed).toString();
  const separator = getLang() === "en" ? "," : ".";
  const grouped = digits.replace(/\B(?=(\d{3})+(?!\d))/g, separator);
  return negative ? `-${grouped}` : grouped;
}

export function formatDecimal(value: number, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "–";
  const fixed = value.toFixed(digits);
  return getLang() === "en" ? fixed : fixed.replace(".", ",");
}

/**
 * EV-14G: the unknown-value marker for a millimetre reading.
 *
 * The engine reports a non-finite persisted value as `null` (EV-14F), so the
 * review surface must show "—" instead of a number and must never throw.
 */
export const MM_UNKNOWN = "—";

/** Whole-millimetre presentation text, matching the R-J7 rule message. */
export function formatMm(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return MM_UNKNOWN;
  }
  const nearest = Math.floor(value + 0.5);
  return Math.abs(value - nearest) <= 0.5
    ? formatNumber(nearest)
    : value.toFixed(1);
}

/** A millimetre reading with its unit, or only the unknown marker for null. */
export function formatMmWithUnit(value: number | null | undefined): string {
  const text = formatMm(value);
  return text === MM_UNKNOWN ? text : `${text} mm`;
}

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || Number.isNaN(bytes)) return "–";
  const units = ["B", "kB", "MB", "GB", "TB"];
  let v = bytes;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i += 1;
  }
  const digits = i === 0 ? 0 : v >= 100 ? 0 : v >= 10 ? 1 : 1;
  return `${formatDecimal(v, digits)} ${units[i]}`;
}

function parseParts(iso: string | null | undefined): Date | null {
  if (!iso) return null;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : d;
}

/** Icelandic writes an ordinal dot after the day ("15. nóvember 2026"); English does not. */
function dayLabel(d: Date): string {
  return getLang() === "en" ? String(d.getDate()) : `${d.getDate()}.`;
}

export function formatDate(iso: string | null | undefined): string {
  const d = parseParts(iso);
  if (!d) return "–";
  return `${dayLabel(d)} ${months()[d.getMonth()]} ${d.getFullYear()}`;
}

/**
 * Icelandic month-name date, independent of the interface language.
 *
 * Used for text that is persisted (a saved review note must never contain an
 * English month even when the interface is English).
 */
export function formatDateIcelandic(iso: string | null | undefined): string {
  const d = parseParts(iso);
  if (!d) return "–";
  return `${d.getDate()}. ${MONTHS_IS[d.getMonth()]} ${d.getFullYear()}`;
}

export function formatDateShort(iso: string | null | undefined): string {
  const d = parseParts(iso);
  if (!d) return "–";
  return `${dayLabel(d)} ${months(true)[d.getMonth()]} ${d.getFullYear()}`;
}

export function formatDateTime(iso: string | null | undefined): string {
  const d = parseParts(iso);
  if (!d) return "–";
  const hh = String(d.getHours()).padStart(2, "0");
  const mm = String(d.getMinutes()).padStart(2, "0");
  const at = getLang() === "en" ? "at" : "kl.";
  return `${dayLabel(d)} ${months(true)[d.getMonth()]} ${d.getFullYear()} ${at} ${hh}:${mm}`;
}

export function formatPercent(part: number, total: number): string {
  if (!total) return "–";
  return `${formatDecimal((part / total) * 100, 0)}%`;
}

/**
 * Strip the Windows extended-length prefix for DISPLAY only. The stored and
 * transmitted path is never changed; only what the user reads is cleaned.
 * `\\?\UNC\server\share` -> `\\server\share`, `\\?\C:\dir` -> `C:\dir`.
 */
export function displayPath(path: string): string {
  if (!path) return path;
  if (path.startsWith("\\\\?\\UNC\\")) return `\\\\${path.slice(8)}`;
  if (path.startsWith("\\\\?\\")) return path.slice(4);
  return path;
}

/** Shorten a long path for display, keeping the trailing segment. */
export function shortenPath(path: string, max = 64): string {
  const shown = displayPath(path);
  if (!shown) return "–";
  if (shown.length <= max) return shown;
  const parts = shown.split(/[\\/]/);
  const tail = parts[parts.length - 1] ?? "";
  if (tail.length >= max - 4) return `…${tail.slice(-(max - 1))}`;
  const head = shown.slice(0, max - tail.length - 4);
  return `${head}…/${tail}`;
}

export function fileNameOf(path: string): string {
  if (!path) return "–";
  const parts = path.split(/[\\/]/);
  return parts[parts.length - 1] || path;
}

export function stripPdfExtension(name: string): string {
  return name.replace(/\.pdf$/i, "");
}
