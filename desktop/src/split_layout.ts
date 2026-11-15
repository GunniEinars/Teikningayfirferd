/**
 * Which drawing panes the review workspace shows for a maximise choice.
 *
 * Every branch is explicit: switching away from a maximised pane must restore
 * the pane the previous branch hid. The old renderer only hid panes, so
 * "maximise right" after "maximise left" left both panes hidden (EV-16A2).
 */
export type SplitMaximize = "none" | "left" | "right";

export interface SplitVisibility {
  source: boolean;
  target: boolean;
  splitter: boolean;
}

export function splitVisibility(max: SplitMaximize): SplitVisibility {
  if (max === "left") return { source: true, target: false, splitter: false };
  if (max === "right") return { source: false, target: true, splitter: false };
  return { source: true, target: true, splitter: true };
}

/**
 * Below this centre-column width two drawings leave each viewer under ~300 px
 * (EV-16A2 measured 136-229 px at 1180-1366), too small to read or to fit the
 * viewer toolbar. Until the user chooses a layout, the workspace then shows ONE
 * drawing and the segmented control offers the other one and side-by-side.
 */
export const NARROW_CENTER_PX = 640;

/**
 * The layout the workspace actually applies. An explicit user choice (or a
 * maximise carried in the session state) always wins; only the untouched
 * default adapts to the available width.
 */
export function effectiveMaximize(
  chosen: boolean,
  maximize: SplitMaximize,
  centerWidth: number,
): SplitMaximize {
  if (chosen || maximize !== "none") return maximize;
  if (centerWidth > 0 && centerWidth < NARROW_CENTER_PX) return "left";
  return "none";
}
