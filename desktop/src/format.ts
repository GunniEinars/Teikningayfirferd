/**
 * Icelandic-aware formatting helpers.
 *
 * Icelandic uses '.' as the thousands separator and ',' as the decimal
 * separator, and dates are commonly written "9. október 2026" or numerically
 * "09.10.2026".
 */

const MONTHS = [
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

const MONTHS_ABBR = [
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

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "–";
  const fixed = Math.round(value);
  const negative = fixed < 0;
  const digits = Math.abs(fixed).toString();
  const grouped = digits.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return negative ? `-${grouped}` : grouped;
}

export function formatDecimal(value: number, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "–";
  return value.toFixed(digits).replace(".", ",");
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

export function formatDate(iso: string | null | undefined): string {
  const d = parseParts(iso);
  if (!d) return "–";
  return `${d.getDate()}. ${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
}

export function formatDateShort(iso: string | null | undefined): string {
  const d = parseParts(iso);
  if (!d) return "–";
  return `${d.getDate()}. ${MONTHS_ABBR[d.getMonth()]} ${d.getFullYear()}`;
}

export function formatDateTime(iso: string | null | undefined): string {
  const d = parseParts(iso);
  if (!d) return "–";
  const hh = String(d.getHours()).padStart(2, "0");
  const mm = String(d.getMinutes()).padStart(2, "0");
  return `${d.getDate()}. ${MONTHS_ABBR[d.getMonth()]} ${d.getFullYear()} kl. ${hh}:${mm}`;
}

export function formatPercent(part: number, total: number): string {
  if (!total) return "–";
  return `${formatDecimal((part / total) * 100, 0)}%`;
}

/** Shorten a long path for display, keeping the trailing segment. */
export function shortenPath(path: string, max = 64): string {
  if (!path || path.length <= max) return path || "–";
  const parts = path.split(/[\\/]/);
  const tail = parts[parts.length - 1] ?? "";
  if (tail.length >= max - 4) return `…${tail.slice(-(max - 1))}`;
  const head = path.slice(0, max - tail.length - 4);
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
