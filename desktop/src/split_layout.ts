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
