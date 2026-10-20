/**
 * Project-scoped request generations.
 *
 * The frontend keeps one mutable `AppModel`. Several loaders await IPC and then
 * assign into that shared model. Without a generation check, a slow response for
 * project A can land after the operator has selected project B and overwrite B's
 * findings/status with A's data.
 *
 * A ticket is valid only when all three facts still hold:
 *
 * 1. the selected project is still the project the request was issued for;
 * 2. no newer project selection has happened since the request began;
 * 3. no newer request of the same kind has begun since this one.
 *
 * (3) also covers the same project being refreshed while two responses are
 * in flight, so an older response cannot replace a newer one.
 *
 * This is deliberately a tiny module with no framework dependency. It mirrors
 * the generation-guard pattern already used by `pdf/viewer.ts`, but scoped to
 * project selection rather than one PDF pane.
 */

export interface ProjectRequestTicket {
  /** The project this request was issued for. */
  readonly projectId: string;
  /** True while this response may still update the shared UI state. */
  isCurrent(): boolean;
}

export class ProjectRequestRegistry {
  private projectGeneration = 0;
  private sequence = 0;
  private readonly latestByKind = new Map<string, number>();
  private readonly selectedProjectId: () => string | null;

  constructor(selectedProjectId: () => string | null) {
    this.selectedProjectId = selectedProjectId;
  }

  /**
   * Invalidate every request issued for the previous selection.
   *
   * Called on every `selectProject`, including a re-selection of the same
   * project: a refresh starts a new generation so an older in-flight response
   * cannot win merely because the project id happens to match.
   */
  invalidateProject(): void {
    this.projectGeneration += 1;
  }

  /** Monotonic selection generation, for long-running poll ticks. */
  generation(): number {
    return this.projectGeneration;
  }

  /**
   * Invalidate the current request of one kind without issuing a response.
   *
   * Used after a successful review write: a contract/history read that began
   * before the write must not overwrite the newly applied result when it lands.
   */
  invalidateKind(kind: string): void {
    this.latestByKind.set(kind, ++this.sequence);
  }

  /**
   * Begin a request that is ordered only against other requests of `kind`, not
   * against project selection (for a global list such as `projects.json`).
   */
  beginLatest(kind: string): ProjectRequestTicket {
    const token = ++this.sequence;
    this.latestByKind.set(kind, token);
    return {
      projectId: "",
      isCurrent: () => this.latestByKind.get(kind) === token,
    };
  }

  /** Begin one project-scoped request of `kind` for `projectId`. */
  begin(kind: string, projectId: string): ProjectRequestTicket {
    const token = ++this.sequence;
    const generation = this.projectGeneration;
    this.latestByKind.set(kind, token);
    return {
      projectId,
      isCurrent: () =>
        this.selectedProjectId() === projectId &&
        this.projectGeneration === generation &&
        this.latestByKind.get(kind) === token,
    };
  }
}
