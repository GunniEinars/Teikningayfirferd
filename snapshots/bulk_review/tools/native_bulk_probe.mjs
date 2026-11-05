/**
 * BULK-REVIEW native Tauri/WebView2 acceptance driver.
 *
 * Attaches only to the explicitly identified isolated development app through
 * its WebView2 DevTools endpoint. It never drives the owner's browser. The
 * fixture is a disposable synthetic production-pipeline run whose findings were
 * cloned to 38 rows for the list workflow.
 *
 * Run:
 *   node snapshots/bulk_review/tools/native_bulk_probe.mjs \
 *     --out snapshots/bulk_review/native-acceptance.json \
 *     --screenshots snapshots/bulk_review/screenshots
 */

import { createRequire } from "node:module";
import { writeFileSync, mkdirSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const desktop = join(here, "..", "..", "..", "desktop");
const require = createRequire(import.meta.url);

function argValue(name, fallback) {
  const idx = process.argv.indexOf(name);
  if (idx >= 0 && process.argv[idx + 1]) return process.argv[idx + 1];
  return fallback;
}

const outPath = argValue("--out", join(here, "..", "native-acceptance.json"));
const shotDir = argValue("--screenshots", join(here, "..", "screenshots"));
const endpoint = argValue("--endpoint", "http://127.0.0.1:9335");
mkdirSync(shotDir, { recursive: true });

function resolvePlaywrightCore() {
  const candidates = [
    process.env.KILO_PLAYWRIGHT_CORE,
    join(desktop, "node_modules", "playwright-core"),
    join(desktop, "node_modules", "playwright"),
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
    process.env.LOCALAPPDATA &&
      join(
        process.env.LOCALAPPDATA,
        "Programs",
        "Microsoft VS Code",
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
      /* try next */
    }
  }
  return null;
}

const result = {
  task: "BULK-REVIEW multi-selection and bulk reviewer decisions",
  environment:
    "actual Tauri/WebView2 source development app (debug), CDP via Playwright",
  target: null,
  isolation: {
    app_root: process.env.BIM_APP_ROOT ?? null,
    engine_data_root: process.env.BIM_ENGINE_DATA_ROOT ?? null,
    webview2_user_data: process.env.WEBVIEW2_USER_DATA_FOLDER ?? null,
  },
  journeys: {},
  diagnostics: { console: [], pageErrors: [], requestFailures: [] },
};

function pass(name, detail = {}) {
  result.journeys[name] = { status: "PASS", ...detail };
}
function fail(name, error) {
  result.journeys[name] = {
    status: "FAIL",
    error: String(error?.message ?? error).slice(0, 800),
  };
}

async function main() {
  const pw = resolvePlaywrightCore();
  if (!pw) throw new Error("playwright-core is not available");
  const browser = await pw.chromium.connectOverCDP(endpoint);
  const pages = browser.contexts().flatMap((context) => context.pages());
  const page = pages.find(
    (candidate) =>
      candidate.url().includes("127.0.0.1:1420") ||
      candidate.url().includes("tauri.localhost"),
  );
  if (!page) throw new Error("no isolated Tauri/WebView2 page target");
  result.target = { url: page.url(), title: await page.title() };
  page.on("console", (message) => {
    if (message.type() === "error" || message.type() === "warning") {
      result.diagnostics.console.push({
        type: message.type(),
        text: message.text().slice(0, 300),
      });
    }
  });
  page.on("pageerror", (error) =>
    result.diagnostics.pageErrors.push(String(error.message).slice(0, 300)),
  );
  page.on("requestfailed", (request) => {
    result.diagnostics.requestFailures.push({
      url: (request.url() || "").slice(0, 200),
      failure: request.failure()?.errorText ?? "",
    });
  });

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
      if (!select || !option) throw new Error(`project option not found: ${wanted}`);
      select.value = option.value;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }, name);
    await page.waitForFunction(
      (wanted) => {
        const select = document.querySelector(".topbar select");
        const option = select?.selectedOptions?.[0];
        return Boolean(option && (option.textContent || "").includes(wanted));
      },
      name,
      { timeout: 60000 },
    );
    await page.waitForTimeout(1500);
  };

  const rows = () =>
    page.evaluate(() =>
      [...document.querySelectorAll(".list-item[data-finding-key]")].map((row) => ({
        key: row.dataset.findingKey,
        title: row.querySelector(".li-title")?.textContent ?? "",
        status: row.querySelector(".li-meta .badge")?.textContent ?? "",
        active: row.classList.contains("active"),
        selected: row.classList.contains("multi-selected"),
      })),
    );
  const selectedKeys = () =>
    page.evaluate(() =>
      [...document.querySelectorAll(".list-item.multi-selected")].map(
        (row) => row.dataset.findingKey,
      ),
    );
  const activeKey = () =>
    page.evaluate(
      () =>
        document.querySelector(".list-item[data-finding-key].active")?.dataset
          .findingKey ?? null,
    );
  const toolbarVisible = () =>
    page.evaluate(() => {
      const toolbar = document.querySelector(".review-bulk-toolbar");
      return Boolean(toolbar && !toolbar.hidden);
    });
  const multiButton = () =>
    page.evaluate(() => {
      const button = [...document.querySelectorAll(".review-list-filter button")].find(
        (candidate) =>
          /Velja margar|Hætta fjölvali/.test(candidate.textContent || ""),
      );
      return button?.textContent?.trim() ?? null;
    });
  const clickMultiToggle = async () => {
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".review-list-filter button")].find(
        (candidate) =>
          /Velja margar|Hætta fjölvali/.test(candidate.textContent || ""),
      );
      if (!button) throw new Error("multi-select toggle not found");
      button.click();
    });
    await page.waitForTimeout(200);
  };
  const clickRow = async (key, modifiers = []) => {
    const locator = page.locator(
      `.list-item[data-finding-key="${key.replace(/"/g, '\\"')}"]`,
    );
    await locator.scrollIntoViewIfNeeded();
    await locator.click({ modifiers });
    await page.waitForTimeout(80);
  };
  const closeAnyModal = async () => {
    const present = await page.evaluate(() => Boolean(document.querySelector(".overlay")));
    if (!present) return;
    await page.evaluate(() => {
      const overlay = document.querySelector(".overlay");
      const close = overlay?.querySelector(".modal-head button");
      if (close) close.click();
      else overlay?.remove();
    });
    await page.waitForTimeout(200);
  };
  const overlayPresent = () =>
    page.evaluate(() => Boolean(document.querySelector(".modal")));
  const clickAction = async (label) => {
    await closeAnyModal();
    const exists = await overlayPresent();
    if (exists) throw new Error("a modal was already open before the action");
    await page.evaluate((wanted) => {
      const button = [...document.querySelectorAll(".bulk-actions button")].find(
        (candidate) => (candidate.textContent || "").trim().startsWith(wanted),
      );
      if (!button) throw new Error(`bulk action not found: ${wanted}`);
      button.click();
    }, label);
    await page.waitForSelector(".modal", { timeout: 15000 });
    await page.waitForTimeout(200);
  };
  const modalText = () => page.evaluate(() => document.querySelector(".modal")?.textContent ?? "");
  const modalCounts = () =>
    page.evaluate(() => {
      const groups = [...document.querySelectorAll(".bulk-confirm-group")];
      return groups.map((group) => ({
        heading: group.querySelector("h4")?.textContent ?? "",
        rows: group.querySelectorAll(".bulk-confirm-row").length,
      }));
    });
  const fillSharedNote = async (text) => {
    await page.fill(".modal textarea.review-note", text);
    await page.waitForTimeout(120);
  };
  const confirmModal = async () => {
    const state = await page.evaluate(() => {
      const button = [...document.querySelectorAll(".modal-foot button")].find(
        (candidate) => (candidate.textContent || "").includes("Framkvæma"),
      );
      return {
        found: Boolean(button),
        disabled: button?.disabled ?? null,
        label: button?.textContent ?? null,
      };
    });
    if (!state.found || state.disabled) {
      throw new Error(
        `confirm is not executable (found=${state.found}, disabled=${state.disabled}, label=${state.label})`,
      );
    }
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".modal-foot button")].find(
        (candidate) => (candidate.textContent || "").includes("Framkvæma"),
      );
      button.click();
    });
    await page.waitForTimeout(150);
  };
  const cancelModal = async () => {
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".modal-foot button")].find(
        (candidate) => (candidate.textContent || "").includes("Hætta við"),
      );
      if (!button) throw new Error("cancel button not found");
      button.click();
    });
    await page.waitForTimeout(200);
  };
  const clearBulkSelection = async () => {
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".bulk-selection-actions button")].find(
        (candidate) => (candidate.textContent || "").includes("Hreinsa val"),
      );
      if (button && !button.disabled) button.click();
    });
    await page.waitForTimeout(150);
  };
  const waitBulkSettled = async () => {
    const deadline = Date.now() + 20000;
    let last = null;
    while (Date.now() < deadline) {
      last = await page.evaluate(() => {
        const toolbar = document.querySelector(".review-bulk-toolbar");
        return {
          modal: document.querySelector(".modal")?.textContent?.slice(0, 400) ?? null,
          toolbarHidden: !toolbar || toolbar.hidden,
          toasts: [...document.querySelectorAll(".toast")].map((toast) =>
            (toast.textContent || "").slice(0, 300),
          ),
          busy: /Vinnur/.test(toolbar?.textContent || ""),
        };
      });
      if (!last.modal && last.toolbarHidden) {
        // The engine writes, the contract is re-read, and the list re-renders
        // after the toolbar closes. Give that authoritative refresh a settle.
        await page.waitForTimeout(900);
        return last;
      }
      if (!last.modal && !last.toolbarHidden && !last.busy && last.toasts.some((t) => /tókst ekki|Engum athugasemdum/.test(t))) {
        throw new Error(`bulk action failed: ${last.toasts.join(" | ")}`);
      }
      await page.waitForTimeout(250);
    }
    throw new Error(`bulk action did not settle: ${JSON.stringify(last)}`);
  };
  const waitToast = async (pattern) => {
    await page.waitForFunction(
      (wanted) =>
        [...document.querySelectorAll(".toast")].some((toast) =>
          new RegExp(wanted).test(toast.textContent || ""),
        ),
      pattern,
      { timeout: 30000 },
    );
    return page.evaluate(
      (wanted) =>
        [...document.querySelectorAll(".toast")]
          .map((toast) => toast.textContent || "")
          .find((text) => new RegExp(wanted).test(text)) ?? null,
      pattern,
    );
  };
  const statusMap = async () => {
    const all = await rows();
    return Object.fromEntries(all.map((row) => [row.key, row.status]));
  };

  // --- Setup: isolated project and review workspace -----------------------
  await navTo("Niðurstöður");
  await selectProject("CORE-RESULTS-9 A");
  await navTo("Teikningayfirferð");
  await page.waitForSelector(".list-item[data-finding-key]", { timeout: 60000 });
  await page.waitForFunction(
    () => document.querySelectorAll(".list-item[data-finding-key]").length === 38,
    undefined,
    { timeout: 60000 },
  );
  const before = await rows();
  pass("workspace", {
    findings_visible: before.length,
    first_title: before[0]?.title,
    review_view: await page.evaluate(
      () => document.querySelector("#review-list-mode")?.value ?? null,
    ),
  });

  // --- Ordinary single-click invariant -----------------------------------
  try {
    const target = before.find((row) => row.key === "visual_finding:2") ??
      before[1] ?? before[0];
    await clickRow(target.key);
    await page.waitForTimeout(500);
    const active = await activeKey();
    const paneCount = await page.evaluate(
      () => document.querySelectorAll(".drawing-pane .pdf-viewer").length,
    );
    const selection = await selectedKeys();
    pass("ordinary_click", {
      clicked: target.key,
      active,
      selected: selection.length,
      pdf_panes: paneCount,
      toolbar_visible: await toolbarVisible(),
    });
    if (active !== target.key) throw new Error(`ordinary click active=${active}`);
    if (selection.length !== 0) throw new Error("ordinary click created a bulk selection");
  } catch (error) {
    fail("ordinary_click", error);
  }

  // --- Enter multi-select, retain active evidence -------------------------
  try {
    const activeBefore = await activeKey();
    const panesBefore = await page.evaluate(
      () => document.querySelectorAll(".drawing-pane .pdf-viewer").length,
    );
    await clickMultiToggle();
    const button = await multiButton();
    const checkboxes = await page.evaluate(
      () => document.querySelectorAll(".list-item .multi-check").length,
    );
    const outline = await page.evaluate(
      () => document.querySelectorAll(".list-item.multi-row").length,
    );
    pass("enter_multi", {
      toggle_label: button,
      checkboxes,
      multi_rows: outline,
      active_before: activeBefore,
      active_after: await activeKey(),
      pdf_panes_before: panesBefore,
      pdf_panes_after: await page.evaluate(
        () => document.querySelectorAll(".drawing-pane .pdf-viewer").length,
      ),
      toolbar_visible: await toolbarVisible(),
    });
    if (!(await toolbarVisible())) throw new Error("bulk toolbar is not visible");
    if (checkboxes !== 38) throw new Error(`expected 38 checkboxes, got ${checkboxes}`);
    if ((await activeKey()) !== activeBefore) {
      throw new Error("entering multi-select changed the active evidence row");
    }
  } catch (error) {
    fail("enter_multi", error);
  }

  // --- Ctrl-click non-contiguous selection -------------------------------
  try {
    const keys = (await rows()).map((row) => row.key);
    const pick = [keys[1], keys[4], keys[9]];
    for (const key of pick) await clickRow(key, ["Control"]);
    const selected = await selectedKeys();
    pass("ctrl_selection", { picked: pick, selected });
    if (selected.length !== 3) throw new Error(`expected 3 selected, got ${selected.length}`);
  } catch (error) {
    fail("ctrl_selection", error);
  }

  // --- Shift range from anchor -------------------------------------------
  try {
    const keys = (await rows()).map((row) => row.key);
    // The last Ctrl-click set the anchor (keys[9]); Shift-click keys[12].
    await clickRow(keys[12], ["Shift"]);
    const selected = await selectedKeys();
    const expected = keys.slice(9, 13);
    pass("shift_range", { expected, selected });
    if (JSON.stringify(selected) !== JSON.stringify(expected)) {
      throw new Error(`shift range mismatch: ${JSON.stringify(selected)}`);
    }
  } catch (error) {
    fail("shift_range", error);
  }

  // --- Open one finding without discarding the selection ------------------
  try {
    const beforeSelection = await selectedKeys();
    const beforeActive = await activeKey();
    const openTarget = (await rows()).find(
      (row) => !beforeSelection.includes(row.key),
    );
    await page.locator(
      `.list-item[data-finding-key="${openTarget.key}"] .list-open`,
    ).click();
    await page.waitForTimeout(400);
    const afterSelection = await selectedKeys();
    pass("inspect_without_clearing", {
      target: openTarget.key,
      active_before: beforeActive,
      active_after: await activeKey(),
      selection_before: beforeSelection.length,
      selection_after: afterSelection.length,
    });
    if (afterSelection.length !== beforeSelection.length) {
      throw new Error("inspecting a finding discarded the bulk selection");
    }
  } catch (error) {
    fail("inspect_without_clearing", error);
  }

  // --- Ctrl+A is list-scoped; Escape clears, then exits -------------------
  try {
    const keys = (await rows()).map((row) => row.key);
    await clickRow(keys[0], ["Control"]);
    // Focus the list row, then let the list handler own Ctrl+A.
    await page.evaluate((key) => {
      const row = document.querySelector(`.list-item[data-finding-key="${key}"]`);
      row?.focus();
    }, keys[0]);
    await page.keyboard.press("Control+A");
    await page.waitForTimeout(200);
    const allSelected = await selectedKeys();
    await page.keyboard.press("Escape");
    await page.waitForTimeout(150);
    const cleared = await selectedKeys();
    const modeAfterFirstEscape = await toolbarVisible();
    await page.keyboard.press("Escape");
    await page.waitForTimeout(150);
    pass("keyboard_scope", {
      visible_rows: keys.length,
      ctrl_a_selected: allSelected.length,
      after_escape_selected: cleared.length,
      mode_after_first_escape: modeAfterFirstEscape,
      mode_after_second_escape: await toolbarVisible(),
    });
    if (allSelected.length !== keys.length) throw new Error("Ctrl+A did not select all visible");
    if (cleared.length !== 0) throw new Error("Escape did not clear the selection");
    if (!modeAfterFirstEscape) throw new Error("first Escape exited the mode");
  } catch (error) {
    fail("keyboard_scope", error);
  }

  // --- Filter change clears the selection with feedback -------------------
  try {
    if (!(await toolbarVisible())) await clickMultiToggle();
    const keys = (await rows()).map((row) => row.key);
    await clickRow(keys[1], ["Control"]);
    await clickRow(keys[2], ["Control"]);
    const beforeCount = (await selectedKeys()).length;
    await page.selectOption("#review-list-mode", "all");
    await page.waitForTimeout(500);
    const afterCount = (await selectedKeys()).length;
    const feedback = await page.evaluate(
      () =>
        [...document.querySelectorAll(".toast")]
          .map((toast) => toast.textContent || "")
          .find((text) => text.includes("Val á athugasemdum hreinsað")) ?? null,
    );
    pass("filter_clears_selection", {
      before: beforeCount,
      after: afterCount,
      feedback,
      mode_still_active: await toolbarVisible(),
    });
    if (beforeCount < 2) throw new Error("selection setup failed");
    if (afterCount !== 0) throw new Error("filter change kept hidden selections");
    if (!feedback) throw new Error("no filter-cleared feedback was shown");
  } catch (error) {
    fail("filter_clears_selection", error);
  }

  // --- Confirmation cancel makes no changes ------------------------------
  try {
    await closeAnyModal();
    if (await toolbarVisible()) await clearBulkSelection();
    const keys = (await rows()).map((row) => row.key);
    const group = [keys[3], keys[6], keys[11]];
    for (const key of group) await clickRow(key, ["Control"]);
    const beforeStatuses = await statusMap();
    await clickAction("Hafna");
    const text = await modalText();
    const counts = await modalCounts();
    await page.screenshot({ path: join(shotDir, "02-bulk-confirm.png") });
    await cancelModal();
    const afterStatuses = await statusMap();
    const unchanged = group.every((key) => beforeStatuses[key] === afterStatuses[key]);
    pass("cancel_no_changes", {
      group,
      modal_text_has_action: /Hafna/.test(text),
      modal_group_counts: counts,
      unchanged,
      selection_after_cancel: (await selectedKeys()).length,
    });
    if (!unchanged) throw new Error("cancel changed a finding");
  } catch (error) {
    fail("cancel_no_changes", error);
  }

  // --- Bulk reject with a shared note ------------------------------------
  try {
    await closeAnyModal();
    const keys = (await rows()).map((row) => row.key);
    const group = keys.filter((_, index) => index < 38 && [1, 4, 9, 12, 13].includes(index));
    // Rebuild the selection deterministically.
    await page.evaluate(() => {
      const btn = [...document.querySelectorAll(".review-list-filter button")].find(
        (candidate) => /Velja margar|Hætta fjölvali/.test(candidate.textContent || ""),
      );
      if (btn && /Hætta/.test(btn.textContent || "")) btn.click();
    });
    await page.waitForTimeout(150);
    if (!(await toolbarVisible())) await clickMultiToggle();
    await clearBulkSelection();
    for (const key of group) await clickRow(key, ["Control"]);
    const selectedBefore = await selectedKeys();
    const statusesBefore = await statusMap();
    await clickAction("Hafna");
    await fillSharedNote("Sameiginleg prófunarskýring fyrir lotu");
    const counts = await modalCounts();
    await page.screenshot({ path: join(shotDir, "03-bulk-notes.png") });
    await confirmModal();
    await waitBulkSettled();
    const toast = await waitToast("athugasemdum breytt");
    const modeAfter = await toolbarVisible();
    // Rejected rows leave the active view; inspect them in Hafnað.
    await page.selectOption("#review-list-mode", "rejected");
    await page.waitForTimeout(600);
    const rejectedRows = await rows();
    const rejectedByKey = Object.fromEntries(rejectedRows.map((row) => [row.key, row]));
    const allChanged = group.every(
      (key) => rejectedByKey[key] && rejectedByKey[key].status.includes("Hafnað"),
    );
    // Unselected, previously unreviewed rows must still be unreviewed.
    await page.selectOption("#review-list-mode", "all");
    await page.waitForTimeout(500);
    const afterAll = await statusMap();
    const unselectedUnchanged = Object.keys(statusesBefore)
      .filter((key) => !group.includes(key) && statusesBefore[key] === "Óyfirfarin")
      .every((key) => afterAll[key] === "Óyfirfarin");
    pass("bulk_reject", {
      group: selectedBefore,
      changed: group.length,
      toast,
      mode_exited: !modeAfter,
      all_changed: allChanged,
      unselected_unreviewed_unchanged: unselectedUnchanged,
      modal_groups: counts,
    });
    if (!allChanged) throw new Error("not every selected finding was rejected");
    if (!unselectedUnchanged) throw new Error("an unselected finding changed");
    if (modeAfter) throw new Error("multi-select mode did not exit after success");
  } catch (error) {
    fail("bulk_reject", error);
  }

  // --- Bulk defer, accept, resolve ---------------------------------------
  const applyGroup = async (name, statusLabel, targetStatusLabel) => {
    try {
      await closeAnyModal();
      if (!(await toolbarVisible())) await clickMultiToggle();
      await clearBulkSelection();
      // Pick rows that are not already in the target status. The fixture has a
      // deliberate mix of accepted/unreviewed clones, so positional indexes are
      // not a stable eligibility assumption.
      const allRows = await rows();
      const group = allRows
        .filter((row) => row.status.trim() !== targetStatusLabel)
        .slice(0, 3)
        .map((row) => row.key);
      if (group.length < 3) throw new Error(`only ${group.length} eligible rows for ${name}`);
      for (const key of group) await clickRow(key, ["Control"]);
      const before = await statusMap();
      await clickAction(statusLabel);
      const counts = await modalCounts();
      await confirmModal();
      await waitBulkSettled();
      const toast = await waitToast("athugasemdum breytt");
      const after = await statusMap();
      const changed = group.filter((key) => before[key] !== after[key]).length;
      pass(name, {
        group,
        changed,
        toast,
        modal_groups: counts,
        mode_exited: !(await toolbarVisible()),
      });
      if (changed !== group.length) throw new Error(`only ${changed}/${group.length} changed`);
    } catch (error) {
      fail(name, error);
    }
  };
  await applyGroup("bulk_defer", "Frekari rannsókn", "Frestað");
  await applyGroup("bulk_accept", "Staðfesta", "Samþykkt");
  await applyGroup("bulk_resolve", "Leyst", "Leyst");

  // --- Mixed-status eligible/ineligible confirmation ---------------------
  try {
    await closeAnyModal();
    if (!(await toolbarVisible())) await clickMultiToggle();
    await clearBulkSelection();
    const allRows = await rows();
    // Pick a deliberate mix: accepted, deferred, resolved, unreviewed.
    const mixed = allRows.slice(0, 12).map((row) => row.key);
    for (const key of mixed) await clickRow(key, ["Control"]);
    await clickAction("Staðfesta");
    const beforeNote = await modalCounts();
    const beforeText = await modalText();
    await fillSharedNote("Sameiginleg skýring í blönduðu vali");
    const afterNote = await modalCounts();
    const afterText = await modalText();
    await cancelModal();
    pass("mixed_states_confirmation", {
      selected: mixed.length,
      before_groups: beforeNote,
      before_has_ineligible: /þegar í þessari stöðu/.test(beforeText),
      after_groups: afterNote,
      after_has_ineligible: /þegar í þessari stöðu/.test(afterText),
    });
  } catch (error) {
    fail("mixed_states_confirmation", error);
  }

  // --- Large selection (38) and viewer stability -------------------------
  try {
    await closeAnyModal();
    if (!(await toolbarVisible())) await clickMultiToggle();
    await clearBulkSelection();
    await page.evaluate(() => {
      const rows = [...document.querySelectorAll(".list-item[data-finding-key]")];
      rows[0]?.focus();
    });
    await page.keyboard.press("Control+A");
    await page.waitForTimeout(250);
    const selected = await selectedKeys();
    const active = await activeKey();
    const panes = await page.evaluate(
      () => document.querySelectorAll(".drawing-pane .pdf-viewer").length,
    );
    await page.screenshot({ path: join(shotDir, "01-multi-selected-38.png") });
    await clickAction("Hafna");
    const counts = await modalCounts();
    await page.screenshot({ path: join(shotDir, "04-bulk-confirm-38.png") });
    await cancelModal();
    pass("large_selection", {
      selected: selected.length,
      active_evidence: active,
      pdf_panes: panes,
      confirm_groups: counts,
    });
    if (selected.length !== 38) throw new Error(`Ctrl+A selected ${selected.length}, not 38`);
  } catch (error) {
    fail("large_selection", error);
  }

  // --- Leave the mode so restart verification starts cleanly -------------
  try {
    if (await toolbarVisible()) await clickMultiToggle();
    await page.evaluate(() => {
      const mode = document.querySelector("#review-list-mode");
      if (mode) {
        mode.value = "all";
        mode.dispatchEvent(new Event("change", { bubbles: true }));
      }
    });
    await page.waitForTimeout(500);
    pass("final_state", {
      mode: await page.evaluate(() => document.querySelector("#review-list-mode")?.value),
      rows: (await rows()).length,
    });
  } catch (error) {
    fail("final_state", error);
  }

  const failed = Object.entries(result.journeys).filter(
    ([, journey]) => journey.status === "FAIL",
  );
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
