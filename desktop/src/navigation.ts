/**
 * Route-scoped viewport memory for overview -> detail -> overview workflows.
 *
 * The application does not use a router: every view root is mounted once and
 * shown/hidden. The real scroll container is the view's `.content` element, not
 * the browser window. This module remembers the last viewport of a view for one
 * project and restores it when the operator returns, without relying on timers.
 *
 * Two rules are deliberate:
 *
 * 1. A snapshot is keyed by both the view and the project id, so a position can
 *    never be restored into a different project.
 * 2. The saved scroll offset is authoritative. The item anchor is only used to
 *    keep a row visible when it was visible when the snapshot was taken and the
 *    layout changed; a row the operator had already scrolled away from is never
 *    pulled back into view.
 */

import type { View } from "./state";

export interface ViewportSnapshot {
  projectId: string | null;
  scrollTop: number;
  /** Stable identity of the selected overview item, when applicable. */
  anchor: string | null;
  /** Whether that item was visible in the saved viewport. */
  anchorVisible: boolean;
}

const snapshots = new Map<string, ViewportSnapshot>();

function snapshotKey(view: View, projectId: string | null): string {
  return `${view}\u0000${projectId ?? ""}`;
}

function anchorElement(
  el: HTMLElement,
  selector: string | undefined,
  anchor: string | null,
): HTMLElement | null {
  if (!selector || !anchor) return null;
  for (const node of el.querySelectorAll<HTMLElement>(selector)) {
    if (node.dataset.findingKey === anchor) return node;
  }
  return null;
}

function isVisibleWithin(el: HTMLElement, node: HTMLElement): boolean {
  const host = el.getBoundingClientRect();
  const rect = node.getBoundingClientRect();
  return rect.top >= host.top - 1 && rect.bottom <= host.bottom + 1;
}

/** Remember the current viewport. Scroll values are clamped to valid positions. */
export function rememberViewport(
  view: View,
  projectId: string | null,
  el: HTMLElement,
  anchor: string | null = null,
): void {
  const node = anchorElement(el, "[data-finding-key]", anchor);
  snapshots.set(snapshotKey(view, projectId), {
    projectId,
    scrollTop: Math.max(0, el.scrollTop),
    anchor: anchor || null,
    anchorVisible: !!node && isVisibleWithin(el, node),
  });
}

export function hasViewport(view: View, projectId: string | null): boolean {
  return snapshots.has(snapshotKey(view, projectId));
}

/** Discard snapshots. With a project id, only that project's snapshots go. */
export function forgetViewports(projectId?: string | null): void {
  if (projectId === undefined) {
    snapshots.clear();
    return;
  }
  for (const [key, snapshot] of snapshots) {
    if (snapshot.projectId === projectId) snapshots.delete(key);
  }
}

type RestoreHandle = () => void;

/**
 * Restore a saved viewport after the view has been made visible.
 *
 * The first application happens on the next animation frame (the browser must
 * lay out the newly shown view first). A ResizeObserver keeps the target valid
 * while a delayed render changes the page height, and a MutationObserver keeps
 * it valid while the selected row itself is inserted later. Both disconnect as
 * soon as the target is reachable and settled, or as soon as the operator
 * scrolls. There is no timer and no fixed sleep.
 */
export function restoreViewport(
  view: View,
  projectId: string | null,
  el: HTMLElement,
  opts: { anchorSelector?: string; isPending?: () => boolean } = {},
): RestoreHandle {
  const snapshot = snapshots.get(snapshotKey(view, projectId));
  if (!snapshot) return () => {};

  let cancelled = false;
  let lastApplied = -1;
  let anchorCorrected = false;
  let observer: ResizeObserver | null = null;
  let mutations: MutationObserver | null = null;

  const maxScroll = () => Math.max(0, el.scrollHeight - el.clientHeight);
  const targetTop = () => Math.min(snapshot.scrollTop, maxScroll());
  const targetReachable = () => snapshot.scrollTop <= maxScroll() + 1;
  const anchorNode = () => anchorElement(el, opts.anchorSelector, snapshot.anchor);

  const apply = () => {
    if (cancelled || !el.isConnected) return;
    if (!anchorCorrected) {
      const target = targetTop();
      if (Math.abs(el.scrollTop - target) > 1) el.scrollTop = target;
    }
    const anchor = anchorNode();
    if (!anchorCorrected && snapshot.anchorVisible && anchor && !isVisibleWithin(el, anchor)) {
      // The row was visible when the operator left, but the list reflowed and
      // would now be off-screen. Correct once, then keep that corrected place.
      anchor.scrollIntoView({ block: "nearest" });
      anchorCorrected = true;
    }
    // Anchor correction changes scrollTop; record the settled position so the
    // next resize is not mistaken for a user scroll.
    lastApplied = el.scrollTop;
  };

  const settled = () => {
    if (Math.abs(el.scrollTop - targetTop()) > 1 && !anchorCorrected) return false;
    if (anchorCorrected) return true;
    if (!targetReachable()) {
      // A short loading/error page is not a final layout. Keep observing only
      // while the application says the contract is still loading.
      return opts.isPending ? !opts.isPending() && Math.abs(el.scrollTop - targetTop()) <= 1 : false;
    }
    if (!snapshot.anchorVisible || !opts.anchorSelector || !snapshot.anchor) return true;
    const anchor = anchorNode();
    // If the item was removed, the exact saved offset is still the correct
    // result; do not wait forever for a row that no longer exists.
    return !anchor || isVisibleWithin(el, anchor);
  };

  function stop(): void {
    cancelled = true;
    observer?.disconnect();
    observer = null;
    mutations?.disconnect();
    mutations = null;
    el.removeEventListener("wheel", onUserIntent);
    el.removeEventListener("touchstart", onUserIntent);
    el.removeEventListener("pointerdown", onUserIntent);
    el.removeEventListener("keydown", onKeyIntent);
  }

  function onUserIntent(): void {
    stop();
  }

  function onKeyIntent(event: KeyboardEvent): void {
    if (
      ["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End", " "].includes(
        event.key,
      )
    ) {
      stop();
    }
  }

  el.addEventListener("wheel", onUserIntent, { passive: true });
  el.addEventListener("touchstart", onUserIntent, { passive: true });
  el.addEventListener("pointerdown", onUserIntent, { passive: true });
  el.addEventListener("keydown", onKeyIntent);

  const attachObservers = () => {
    if (cancelled) return;
    if (typeof ResizeObserver !== "undefined") {
      observer = new ResizeObserver(() => {
        if (cancelled || !el.isConnected) {
          stop();
          return;
        }
        // A large divergence from the last programmatic position means the
        // operator scrolled; never fight the user's input.
        if (lastApplied >= 0 && Math.abs(el.scrollTop - lastApplied) > 4) {
          stop();
          return;
        }
        apply();
        if (settled()) stop();
      });
      observer.observe(el);
      const page = el.firstElementChild;
      if (page) observer.observe(page);
    }
    if (typeof MutationObserver !== "undefined") {
      mutations = new MutationObserver(() => {
        if (cancelled) return;
        if (lastApplied >= 0 && Math.abs(el.scrollTop - lastApplied) > 4) {
          stop();
          return;
        }
        apply();
        if (settled()) stop();
      });
      mutations.observe(el, { childList: true, subtree: true });
    }
  };

  // Two frames: the first after the view is displayed, the second after any
  // synchronous reflow (font metrics, PDF panes, conditional sections).
  requestAnimationFrame(() => {
    if (cancelled) return;
    apply();
    requestAnimationFrame(() => {
      if (cancelled) return;
      apply();
      if (settled()) {
        stop();
        return;
      }
      attachObservers();
    });
  });

  return stop;
}
