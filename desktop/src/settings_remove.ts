/**
 * PHASE 1S: pure arming state machine for AI-key removal.
 *
 * `window.confirm` is not usable in this Tauri build: it is an async
 * plugin-dialog function whose backing command is not permitted, so it returns
 * a truthy Promise, shows no dialog, and deletes immediately. Removal therefore
 * uses a two-step inline confirmation. This helper keeps the decision logic
 * pure and testable; the component only renders and calls the API when
 * `shouldDelete` is true.
 *
 * Events:
 * - `click-remove`: arm the in-place confirm button (never deletes).
 * - `click-confirm`: delete only when already armed; always disarms.
 * - `cancel`, `timeout`, `rerender`: disarm without deleting.
 */

export type RemoveEvent = "click-remove" | "click-confirm" | "cancel" | "timeout" | "rerender";

export interface RemoveState {
  readonly armed: boolean;
  readonly shouldDelete: boolean;
}

export const initialRemoveState: RemoveState = Object.freeze({
  armed: false,
  shouldDelete: false,
});

const disarmed: RemoveState = Object.freeze({ armed: false, shouldDelete: false });

export function nextRemoveState(state: RemoveState, event: RemoveEvent): RemoveState {
  switch (event) {
    case "click-remove":
      return { armed: true, shouldDelete: false };
    case "click-confirm":
      return state.armed
        ? { armed: false, shouldDelete: true }
        : disarmed;
    case "cancel":
    case "timeout":
    case "rerender":
      return disarmed;
    default:
      return disarmed;
  }
}
