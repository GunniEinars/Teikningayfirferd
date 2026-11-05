/**
 * Stable-identity multi-selection for the Drawing Review findings list.
 *
 * This module is deliberately pure: it never touches the DOM, the PDF viewer,
 * the review draft or the persisted review contract. The review workspace keeps
 * the authoritative "active finding" separately; a bulk selection only names
 * stable `kind:id` identities that a reviewer action may target.
 *
 * All range math follows the *currently displayed* list order and is bounded to
 * the visible keys. A hidden finding can therefore never receive an unexpected
 * bulk action merely because it was selected before a filter changed.
 */

export interface ReviewMultiSelection {
  /** Multi-select mode is explicit; ordinary clicks stay single-finding when false. */
  active: boolean;
  /** Selected stable finding keys (`kind:id`), in display order. */
  selected: string[];
  /** The range anchor (Windows-style), independent from the focused row. */
  anchor: string | null;
  /** The row that owns keyboard focus inside the list. */
  focused: string | null;
  /** True while a bulk write is in flight. */
  busy: boolean;
}

export function emptyReviewMulti(): ReviewMultiSelection {
  return { active: false, selected: [], anchor: null, focused: null, busy: false };
}

function visibleOrder(visibleKeys: string[], values: Iterable<string>): string[] {
  const set = new Set(values);
  return visibleKeys.filter((key) => set.has(key));
}

function inVisible(visibleKeys: string[], key: string | null): boolean {
  return key !== null && visibleKeys.includes(key);
}

/** Enter multi-select mode without changing the active evidence finding. */
export function enableReviewMulti(
  state: ReviewMultiSelection,
  focusedKey: string | null,
): ReviewMultiSelection {
  return {
    ...state,
    active: true,
    selected: [],
    anchor: focusedKey,
    focused: focusedKey,
    busy: false,
  };
}

/** Leave multi-select mode and discard its selection. */
export function disableReviewMulti(state: ReviewMultiSelection): ReviewMultiSelection {
  return { ...emptyReviewMulti(), focused: state.focused };
}

/** Ordinary / Ctrl-click: toggle one row without disturbing the others. */
export function toggleReviewMulti(
  state: ReviewMultiSelection,
  visibleKeys: string[],
  key: string,
): ReviewMultiSelection {
  if (!inVisible(visibleKeys, key)) return state;
  const set = new Set(state.selected);
  if (set.has(key)) set.delete(key);
  else set.add(key);
  return {
    ...state,
    selected: visibleOrder(visibleKeys, set),
    anchor: key,
    focused: key,
  };
}

/**
 * Shift-click selects the contiguous displayed range from the anchor to the
 * clicked row. Ctrl+Shift adds that range to the existing selection. The anchor
 * remains fixed so repeated Shift-clicks extend/shrink from the same origin.
 */
export function rangeReviewMulti(
  state: ReviewMultiSelection,
  visibleKeys: string[],
  key: string,
  additive: boolean,
): ReviewMultiSelection {
  if (!inVisible(visibleKeys, key)) return state;
  const anchor =
    state.anchor && visibleKeys.includes(state.anchor) ? state.anchor : key;
  const from = visibleKeys.indexOf(anchor);
  const to = visibleKeys.indexOf(key);
  if (from < 0 || to < 0) return state;
  const start = Math.min(from, to);
  const end = Math.max(from, to);
  const range = visibleKeys.slice(start, end + 1);
  const selected = additive
    ? visibleOrder(visibleKeys, [...state.selected, ...range])
    : range;
  return { ...state, selected, anchor, focused: key };
}

/** Move the focused row without changing any engineering state or selection. */
export function focusReviewMulti(
  state: ReviewMultiSelection,
  visibleKeys: string[],
  key: string,
): ReviewMultiSelection {
  if (!inVisible(visibleKeys, key)) return state;
  return { ...state, focused: key };
}

/** Arrow-key movement inside the displayed list order (clamped, no wrap). */
export function moveReviewFocus(
  state: ReviewMultiSelection,
  visibleKeys: string[],
  delta: number,
): ReviewMultiSelection {
  if (visibleKeys.length === 0) return { ...state, focused: null };
  const current = state.focused ? visibleKeys.indexOf(state.focused) : -1;
  const base = current >= 0 ? current : delta > 0 ? -1 : visibleKeys.length;
  const next = Math.max(0, Math.min(visibleKeys.length - 1, base + delta));
  return { ...state, focused: visibleKeys[next] };
}

/** Ctrl+A / "Velja allar sýnilegar": select exactly the current filtered list. */
export function selectAllReviewMulti(
  state: ReviewMultiSelection,
  visibleKeys: string[],
): ReviewMultiSelection {
  if (visibleKeys.length === 0) {
    return { ...state, selected: [], anchor: null, focused: null };
  }
  return {
    ...state,
    selected: [...visibleKeys],
    anchor: inVisible(visibleKeys, state.anchor) ? state.anchor : visibleKeys[0],
    focused: inVisible(visibleKeys, state.focused) ? state.focused : visibleKeys[0],
  };
}

/** Clear selection but keep list focus (Escape's first step). */
export function clearReviewMulti(state: ReviewMultiSelection): ReviewMultiSelection {
  return { ...state, selected: [], anchor: null };
}

/**
 * Drop identities that are not in the current list, and keep the anchor/focus
 * meaningful. Used after a contract refresh or filter change.
 */
export function pruneReviewMulti(
  state: ReviewMultiSelection,
  visibleKeys: string[],
): ReviewMultiSelection {
  const selected = visibleOrder(visibleKeys, state.selected);
  const anchor = inVisible(visibleKeys, state.anchor) ? state.anchor : null;
  const focused = inVisible(visibleKeys, state.focused)
    ? state.focused
    : visibleKeys[0] ?? null;
  return { ...state, selected, anchor, focused };
}

/** A finding can change under a bulk action unless it is already in that state. */
export function isBulkEligible(
  finding: { review_status: string; review_note: string | null },
  status: string,
  note?: string | null,
): boolean {
  if (finding.review_status !== status) return true;
  const trimmed = (note ?? "").trim();
  if (!trimmed) return false;
  return trimmed !== (finding.review_note ?? "");
}

export interface BulkEligibility<T> {
  eligible: T[];
  ineligible: T[];
}

/**
 * Split the selected findings into exactly the rows the requested action would
 * change. This mirrors the engine's same-status/no-change rule so the
 * confirmation dialog never claims a wider scope than the write.
 */
export function splitBulkEligibility<T extends { review_status: string; review_note: string | null }>(
  findings: T[],
  selectedKeys: string[],
  keyOf: (finding: T) => string,
  status: string,
  note?: string | null,
): BulkEligibility<T> {
  const selected = new Set(selectedKeys);
  const eligible: T[] = [];
  const ineligible: T[] = [];
  for (const finding of findings) {
    if (!selected.has(keyOf(finding))) continue;
    if (isBulkEligible(finding, status, note)) eligible.push(finding);
    else ineligible.push(finding);
  }
  return { eligible, ineligible };
}
