/**
 * Project/run generation guard for asynchronously loaded PDF evidence.
 *
 * A PDF pane can receive two `updatePanes` calls for different projects. Both
 * calls await a render; whichever finishes last must not be allowed to replace
 * the pane with the other project's drawing. The guard is deliberately a small
 * pure sequence helper so the isolation rule is unit-testable without a browser.
 */

export interface PaneEvidenceContext {
  projectId: string;
  runId: string | null;
}

export function paneEvidenceContextKey(context: PaneEvidenceContext): string {
  return `${context.projectId}\u0000${context.runId ?? ""}`;
}

export interface PaneEvidenceBegin {
  seq: number;
  changed: boolean;
}

export class PaneEvidenceGuard {
  private seq = 0;
  private currentKey: string | null = null;

  /** Start one evidence update and report whether its run/project changed. */
  begin(context: PaneEvidenceContext): PaneEvidenceBegin {
    const key = paneEvidenceContextKey(context);
    const changed = key !== this.currentKey;
    this.currentKey = key;
    this.seq += 1;
    return { seq: this.seq, changed };
  }

  /**
   * True only for the newest update for the still-current project/run.
   * A later update or a context change makes every earlier await a no-op.
   */
  isCurrent(seq: number, context: PaneEvidenceContext): boolean {
    return seq === this.seq && paneEvidenceContextKey(context) === this.currentKey;
  }

  /** Explicitly invalidate every in-flight update (for teardown). */
  invalidate(): void {
    this.seq += 1;
    this.currentKey = null;
  }
}
