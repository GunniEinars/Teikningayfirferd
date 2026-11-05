/**
 * Native keyboard and invalidation checks for the bulk-review list.
 *
 * Scope-focused: Ctrl+Shift extension, list-scoped Ctrl+A, Space/Arrow focus,
 * Escape semantics and project-switch invalidation. Uses the same isolated
 * Tauri/WebView2 CDP target and disposable fixture as the main probe.
 */

import { createRequire } from "node:module";
import { writeFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const desktop = join(here, "..", "..", "..", "desktop");
const require = createRequire(import.meta.url);
function argValue(name, fallback) {
  const index = process.argv.indexOf(name);
  return index >= 0 && process.argv[index + 1] ? process.argv[index + 1] : fallback;
}
const outPath = argValue("--out", join(here, "..", "native-keyboard.json"));
const endpoint = argValue("--endpoint", "http://127.0.0.1:9335");

function resolvePlaywrightCore() {
  const candidates = [
    process.env.KILO_PLAYWRIGHT_CORE,
    join(desktop, "node_modules", "playwright-core"),
    process.env.LOCALAPPDATA &&
      join(
        process.env.LOCALAPPDATA,
        "Programs",
        "Antigravity",
        "resources",
        "app",
        "node_modules",
        "playwright-core",
      ),
  ].filter(Boolean);
  for (const candidate of candidates) {
    try {
      if (existsSync(candidate)) return require(candidate);
    } catch {
      /* next */
    }
  }
  return null;
}

const result = {
  task: "BULK-REVIEW keyboard and invalidation",
  environment: "actual Tauri/WebView2 source development app",
  journeys: {},
  diagnostics: { console: [], pageErrors: [], requestFailures: [] },
};
const pass = (name, detail) => (result.journeys[name] = { status: "PASS", ...detail });
const fail = (name, error) =>
  (result.journeys[name] = { status: "FAIL", error: String(error?.message ?? error) });

async function main() {
  const pw = resolvePlaywrightCore();
  if (!pw) throw new Error("playwright-core unavailable");
  const browser = await pw.chromium.connectOverCDP(endpoint);
  const pages = browser.contexts().flatMap((context) => context.pages());
  const page = pages.find(
    (candidate) =>
      candidate.url().includes("127.0.0.1:1420") ||
      candidate.url().includes("tauri.localhost"),
  );
  if (!page) throw new Error("no isolated Tauri/WebView2 target");
  page.on("console", (message) => {
    if (message.type() === "error" || message.type() === "warning") {
      result.diagnostics.console.push({ type: message.type(), text: message.text().slice(0, 300) });
    }
  });
  page.on("pageerror", (error) =>
    result.diagnostics.pageErrors.push(String(error.message).slice(0, 300)),
  );
  page.on("requestfailed", (request) =>
    result.diagnostics.requestFailures.push({
      url: (request.url() || "").slice(0, 200),
      failure: request.failure()?.errorText ?? "",
    }),
  );

  await page.waitForSelector(".nav-item", { timeout: 90000 });
  await page.evaluate(() => {
    for (const overlay of [...document.querySelectorAll(".overlay")]) {
      const button = overlay.querySelector(".modal-head button");
      if (button) button.click();
      else overlay.remove();
    }
  });
  const navTo = async (label) => {
    await page.evaluate((wanted) => {
      const button = [...document.querySelectorAll(".nav-item")].find((element) =>
        (element.textContent || "").trim().includes(wanted),
      );
      if (button) button.click();
    }, label);
    await page.waitForTimeout(300);
  };
  const selectProject = async (name) => {
    await page.evaluate((wanted) => {
      const select = document.querySelector(".topbar select");
      const option = [...select.options].find((candidate) =>
        (candidate.textContent || "").includes(wanted),
      );
      select.value = option.value;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }, name);
    await page.waitForTimeout(1400);
  };
  const rows = () =>
    page.evaluate(() =>
      [...document.querySelectorAll(".list-item[data-finding-key]")].map((row) => ({
        key: row.dataset.findingKey,
        focused: row === document.activeElement,
        selected: row.classList.contains("multi-selected"),
      })),
    );
  const selected = async () => (await rows()).filter((row) => row.selected).map((row) => row.key);
  const multiVisible = () =>
    page.evaluate(() => {
      const toolbar = document.querySelector(".review-bulk-toolbar");
      return Boolean(toolbar && !toolbar.hidden);
    });
  const enterMulti = async () => {
    if (await multiVisible()) return;
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".review-list-filter button")].find(
        (candidate) => /Velja margar/.test(candidate.textContent || ""),
      );
      button?.click();
    });
    await page.waitForTimeout(250);
  };
  const clearSelection = async () => {
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".bulk-selection-actions button")].find(
        (candidate) => (candidate.textContent || "").includes("Hreinsa val"),
      );
      if (button && !button.disabled) button.click();
    });
    await page.waitForTimeout(120);
  };
  const focusRow = async (key) => {
    await page.evaluate((k) => {
      document.querySelector(`.list-item[data-finding-key="${k}"]`)?.focus();
    }, key);
    await page.waitForTimeout(60);
  };
  const pressRow = async (key, modifiers) => {
    await page.locator(`.list-item[data-finding-key="${key}"]`).click({ modifiers });
    await page.waitForTimeout(80);
  };

  try {
    await navTo("Niðurstöður");
    await selectProject("CORE-RESULTS-9 A");
    await navTo("Teikningayfirferð");
    await page.waitForSelector(".list-item[data-finding-key]", { timeout: 60000 });
    await page.selectOption("#review-list-mode", "all");
    await page.waitForFunction(
      () => document.querySelectorAll(".list-item[data-finding-key]").length === 38,
      undefined,
      { timeout: 60000 },
    );
    await enterMulti();
    const keys = (await rows()).map((row) => row.key);
    await pressRow(keys[0], ["Control"]);
    await pressRow(keys[2], ["Control"]);
    await pressRow(keys[4], ["Control"]);
    // The last Ctrl-click (keys[4]) is the anchor. Ctrl+Shift extends the range
    // to keys[6] without dropping keys[0] and keys[2].
    await pressRow(keys[6], ["Control", "Shift"]);
    const extended = await selected();
    pass("ctrl_shift_extension", { expectedIncludes: [keys[0], keys[2], keys[4], keys[5], keys[6]], selected: extended });
    for (const key of [keys[0], keys[2], keys[4], keys[5], keys[6]]) {
      if (!extended.includes(key)) throw new Error(`Ctrl+Shift lost ${key}`);
    }
  } catch (error) {
    fail("ctrl_shift_extension", error);
  }

  try {
    const before = await selected();
    // Focus a non-list control. Ctrl+A must not be captured globally.
    await page.focus(".topbar select");
    await page.keyboard.press("Control+A");
    await page.waitForTimeout(200);
    const after = await selected();
    pass("ctrl_a_not_global", { before: before.length, after: after.length });
    if (after.length !== before.length) throw new Error("Ctrl+A outside the list changed the selection");
  } catch (error) {
    fail("ctrl_a_not_global", error);
  }

  try {
    await clearSelection();
    const keys = (await rows()).map((row) => row.key);
    await focusRow(keys[0]);
    await page.keyboard.press("Control+A");
    await page.waitForTimeout(150);
    const all = await selected();
    await page.keyboard.press("Escape");
    await page.waitForTimeout(100);
    const cleared = await selected();
    const stillActive = await multiVisible();
    await page.keyboard.press("Escape");
    await page.waitForTimeout(150);
    pass("ctrl_a_and_escape", {
      ctrl_a: all.length,
      after_first_escape: cleared.length,
      mode_after_first_escape: stillActive,
      mode_after_second_escape: await multiVisible(),
    });
    if (all.length !== keys.length) throw new Error("list-scoped Ctrl+A did not select all");
    if (cleared.length !== 0 || !stillActive) throw new Error("first Escape did not clear only");
    if (await multiVisible()) throw new Error("second Escape did not exit");
  } catch (error) {
    fail("ctrl_a_and_escape", error);
  }

  try {
    await enterMulti();
    await clearSelection();
    const keys = (await rows()).map((row) => row.key);
    await focusRow(keys[0]);
    await page.keyboard.press("Space");
    await page.waitForTimeout(100);
    const afterSpace = await selected();
    await page.keyboard.press("ArrowDown");
    await page.waitForTimeout(100);
    const afterArrow = await rows();
    const focused = afterArrow.find((row) => row.focused)?.key ?? null;
    const selectedAfterArrow = afterArrow.filter((row) => row.selected).map((row) => row.key);
    pass("space_and_arrow", {
      after_space: afterSpace,
      focused_after_arrow: focused,
      selection_after_arrow: selectedAfterArrow,
    });
    if (afterSpace.length !== 1) throw new Error("Space did not toggle the focused row");
    if (focused === keys[0]) throw new Error("ArrowDown did not move focus");
    if (selectedAfterArrow.length !== 1) throw new Error("Arrow key changed the selection");
  } catch (error) {
    fail("space_and_arrow", error);
  }

  try {
    const before = await selected();
    await selectProject("CORE-RESULTS-9 B");
    await page.waitForTimeout(1200);
    const afterMode = await multiVisible();
    const afterSelection = await selected();
    await selectProject("CORE-RESULTS-9 A");
    await page.waitForTimeout(1200);
    pass("project_switch_invalidates", {
      before: before.length,
      mode_after_switch: afterMode,
      selection_after_switch: afterSelection.length,
      mode_after_return: await multiVisible(),
    });
    if (afterMode) throw new Error("multi-select survived a project switch");
    if (afterSelection.length !== 0) throw new Error("selection survived a project switch");
  } catch (error) {
    fail("project_switch_invalidates", error);
  }

  const failed = Object.entries(result.journeys).filter(([, j]) => j.status === "FAIL");
  result.summary = {
    total: Object.keys(result.journeys).length,
    passed: Object.keys(result.journeys).length - failed.length,
    failed: failed.length,
  };
  writeFileSync(outPath, JSON.stringify(result, null, 2), "utf8");
  console.log(JSON.stringify(result.summary));
  await browser.close();
  if (failed.length) {
    for (const [name, journey] of failed) console.error(`${name}: ${journey.error}`);
    process.exitCode = 1;
  }
}

main().catch((error) => {
  result.fatal = String(error?.stack ?? error);
  writeFileSync(outPath, JSON.stringify(result, null, 2), "utf8");
  console.error(result.fatal);
  process.exitCode = 1;
});
