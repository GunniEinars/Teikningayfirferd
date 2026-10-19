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
 * 2. Restoration never jumps to an unrelated item. The saved scroll offset is
 *    authoritative; the item anchor is only used to keep the selected row
 *    visible after a clamped/changed layout (for example delayed data loading).
 */

import type { View } from "./state";

export interface ViewportSnapshot {
  projectId: string | null;
  scrollTop: number;
  /** Stable identity of the selected overview item, when applicable. */
  anchor: string | null;
}

const snapshots = new Map<string, ViewportSnapshot>();

function snapshotKey(view: View, projectId: string | null): string {
  return `${view}\u0000${projectId ?? ""}`;
}

/** Remember the current viewport. Scroll values are clamped to valid positions. */
export function rememberViewport(
  view: View,
  projectId: string | null,
  el: HTMLElement,
  anchor: string | null = null,
): void {
  snapshots.set(snapshotKey(view, projectId), {
    projectId,
    scrollTop: Math.max(0, el.scrollTop),
    anchor: anchor || null,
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

/**
 * Restore a saved viewport after the view has been made visible.
 *
 * The first application happens on the next animation frame (the browser must
 * lay out the newly shown view first). A ResizeObserver keeps the target valid
 * while a delayed render changes the page height, and a MutationObserver keeps
 * it valid while the selected row itself is inserted later (for example the
 * contract finishing a reload). Both disconnect as soon as the target is
 * reachable and the anchor is visible, or as soon as the operator scrolls.
 * There is no timer and no fixed sleep.
 */
export function restoreViewport(
  view: View,
  projectId: string | null,
  el: HTMLElement,
  opts: { anchorSelector?: string } = {},
): RestoreHandle {
  const snapshot = snapshots.get(snapshotKey(view, projectId));
  if (!snapshot) return () => {};

  let cancelled = false;
  let lastApplied = -1;
  let observer: ResizeObserver | null = null;
  let mutations: MutationObserver | null = null;

  const targetTop = () =>
    Math.min(snapshot.scrollTop, Math.max(0, el.scrollHeight - el.clientHeight));

  const anchorNode = () => anchorElement(el, opts.anchorSelector, snapshot.anchor);

  const apply = () => {
    if (cancelled || !el.isConnected) return;
    const target = targetTop();
    if (Math.abs(el.scrollTop - target) > 1) el.scrollTop = target;
    const anchor = anchorNode();
    if (anchor && !isVisibleWithin(el, anchor)) {
      // The saved offset was clamped or the list reflowed. Keep the originally
      // selected item visible, without selecting or jumping to a different one.
      anchor.scrollIntoView({ block: "nearest" });
    }
    // Anchor correction changes scrollTop; record the *settled* position so the
    // next resize is not mistaken for a user scroll.
    lastApplied = el.scrollTop;
  };

  const settled = () => {
    const target = targetTop();
    if (Math.abs(el.scrollTop - target) > 1) return false;
    if (!snapshot.anchor || !opts.anchorSelector) return true;
    // An expected anchor that has not been inserted yet is not a settled view.
    const anchor = anchorNode();
    return !!anchor && isVisibleWithin(el, anchor);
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
