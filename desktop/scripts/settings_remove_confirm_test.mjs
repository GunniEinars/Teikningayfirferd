/**
 * PHASE 1S: AI-key removal must ask before deleting.
 *
 * The pure arming state machine is imported from production source; no copied
 * implementation. It is exercised directly so the two-step inline confirmation
 * is proven without a browser: the first click can never delete, and only a
 * confirm following an arm may delete, exactly once.
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import { initialRemoveState, nextRemoveState } from "../src/settings_remove.ts";

const here = dirname(fileURLToPath(import.meta.url));

// 1. Initial state is disarmed and never deletes.
assert.deepEqual(initialRemoveState, { armed: false, shouldDelete: false });

// 2. First click arms in place and must never delete.
const armed = nextRemoveState(initialRemoveState, "click-remove");
assert.deepEqual(armed, { armed: true, shouldDelete: false }, "first click never deletes");

// 3. Repeated remove clicks while armed stay armed and never delete.
const stillArmed = nextRemoveState(armed, "click-remove");
assert.deepEqual(stillArmed, { armed: true, shouldDelete: false });

// 4. Confirm after an arm deletes once and disarms.
const confirmed = nextRemoveState(armed, "click-confirm");
assert.deepEqual(confirmed, { armed: false, shouldDelete: true }, "confirm after arm deletes once");

// 5. A second confirm (double-confirm) consumes no second deletion.
const doubleConfirm = nextRemoveState(confirmed, "click-confirm");
assert.deepEqual(doubleConfirm, { armed: false, shouldDelete: false }, "double-confirm deletes once");

// 6. Confirm without an arm does not delete.
const unarmedConfirm = nextRemoveState(initialRemoveState, "click-confirm");
assert.deepEqual(unarmedConfirm, { armed: false, shouldDelete: false });

// 7. Cancel, timeout and re-render all disarm without deleting.
for (const event of ["cancel", "timeout", "rerender"]) {
  const disarmed = nextRemoveState(armed, event);
  assert.deepEqual(
    disarmed,
    { armed: false, shouldDelete: false },
    `${event} disarms without deleting`,
  );
}

// 7b. EV-14G F4: a repeated remove click (a double-click on the arming control)
// never deletes, however many times it is repeated.
{
  let lifecycle = initialRemoveState;
  const decisions = [];
  for (const event of ["click-remove", "click-remove"]) {
    lifecycle = nextRemoveState(lifecycle, event);
    decisions.push(lifecycle.shouldDelete);
  }
  assert.deepEqual(decisions, [false, false], "click-remove twice must not delete");
  assert.equal(lifecycle.armed, true, "the second remove click keeps the arming");
}

// 8. The production settings component must never call window.confirm/alert.
const settingsSource = readFileSync(
  join(here, "..", "src", "components", "settings.ts"),
  "utf8",
);
assert.ok(
  !/window\.(confirm|alert)\s*\(/.test(settingsSource),
  "settings.ts must not use window.confirm or window.alert",
);
// 9. EV-14G F4: the arming control is never the confirming control.
{
  const start = settingsSource.indexOf("const removeBtn = h(");
  const end = settingsSource.indexOf("const cancelRemoveBtn");
  assert.ok(start >= 0 && end > start, "the arming control is found");
  const arming = settingsSource.slice(start, end);
  assert.ok(
    !/removeDecision\(removeArmed, "click-confirm"\)/.test(arming),
    "the arming button never handles the confirm event",
  );
  assert.ok(
    settingsSource.includes("const confirmRemoveBtn = h("),
    "a separate confirming control exists",
  );
}

console.log("settings remove-confirm contract: PASS");
