/**
 * Installed 0.9.3 bulk-review write-path acceptance.
 *
 * Drives the actual installed Tauri/WebView2 application (not the source dev
 * server) through an isolated `BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` /
 * `WEBVIEW2_USER_DATA_FOLDER` fixture. It performs real mouse/keyboard
 * interactions and verifies the authoritative SQLite review rows and audit
 * events after each action.
 *
 * The only non-UI write is the deliberate concurrent reviewer decision used to
 * provoke a genuine stale-revision conflict; it goes through the installed
 * frozen engine's public `review-visual-finding` command (the same review
 * service the UI uses), never through a direct database UPDATE.
 */

import { createRequire } from "node:module";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const desktop = join(here, "..", "..", "..", "desktop");
const require = createRequire(import.meta.url);

function argValue(name, fallback) {
  const index = process.argv.indexOf(name);
  return index >= 0 && process.argv[index + 1] ? process.argv[index + 1] : fallback;
}

const endpoint = argValue("--endpoint", "http://127.0.0.1:9337");
const fixtureRoot = resolve(argValue("--fixture-root", ""));
const projectId = argValue("--project-id", "prj-coreresults9a01");
const runId = argValue("--run-id", "");
const dbPath = argValue("--db", join(fixtureRoot, "engine", projectId, "data", "bim_review.sqlite3"));
const engine = argValue(
  "--engine",
  join(process.env.LOCALAPPDATA || "", "Teikningayfirferð", "engine", "bim_bridge.exe"),
);
const outPath = argValue("--out", join(here, "..", "installed-bulk-write.json"));
const snapshotScript = join(here, "db_snapshot.py");
if (!runId) throw new Error("--run-id is required");
if (!fixtureRoot) throw new Error("--fixture-root is required");
if (!existsSync(dbPath)) throw new Error(`database missing: ${dbPath}`);
if (!existsSync(engine)) throw new Error(`installed engine missing: ${engine}`);

const result = {
  task: "BULK-REVIEW installed 0.9.3 write-path acceptance",
  environment:
    "installed 0.9.3 Tauri/WebView2 app, isolated BIM_APP_ROOT/BIM_ENGINE_DATA_ROOT/WEBVIEW2 profile, real UI + SQLite verification",
  fixture_root: fixtureRoot,
  project_id: projectId,
  run_id: runId,
  database: dbPath,
  installed_engine: engine,
  journeys: {},
  ui_quality: {},
  diagnostics: { console: [], pageErrors: [], requestFailures: [] },
};
const pass = (name, detail) => (result.journeys[name] = { status: "PASS", ...detail });
const fail = (name, error) =>
  (result.journeys[name] = { status: "FAIL", error: String(error?.message ?? error) });
const assert = (condition, message) => {
  if (!condition) throw new Error(message);
};

function snapshot() {
  const raw = execFileSync("python", [snapshotScript, "--db", dbPath], {
    encoding: "utf8",
    env: { ...process.env, PYTHONIOENCODING: "utf-8" },
  });
  return JSON.parse(raw);
}

function byId(snap) {
  return Object.fromEntries(snap.findings.map((row) => [String(row.id), row]));
}

function eventsFor(snap, ids) {
  const wanted = new Set(ids.map(String));
  return snap.events.filter(
    (event) =>
      event.finding_kind === "visual_finding" && wanted.has(String(event.finding_id)),
  );
}

function unchangedExcept(before, after, expectedChanged) {
  const changed = new Set(expectedChanged.map(String));
  const beforeById = byId(before);
  const afterById = byId(after);
  const unexpected = [];
  for (const id of Object.keys(beforeById)) {
    if (changed.has(id)) continue;
    const a = beforeById[id];
    const b = afterById[id];
    if (
      a.review_status !== b.review_status ||
      a.review_revision !== b.review_revision ||
      (a.review_note ?? null) !== (b.review_note ?? null) ||
      (a.reviewed_by ?? null) !== (b.reviewed_by ?? null)
    ) {
      unexpected.push({ id, before: a, after: b });
    }
  }
  return unexpected;
}

function changedIds(before, after) {
  const beforeById = byId(before);
  const afterById = byId(after);
  return Object.keys(afterById).filter((id) => {
    const a = beforeById[id];
    const b = afterById[id];
    return (
      a.review_status !== b.review_status ||
      a.review_revision !== b.review_revision ||
      (a.review_note ?? null) !== (b.review_note ?? null)
    );
  });
}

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
      /* next */
    }
  }
  return null;
}

const STATUS = {
  unreviewed: "Óyfirfarið",
  accepted: "Samþykkt",
  rejected: "Hafnað",
  deferred: "Frestað",
  resolved: "Leyst",
  open: "Opin",
};

async function main() {
  const pw = resolvePlaywrightCore();
  if (!pw) throw new Error("playwright-core unavailable");
  const browser = await pw.chromium.connectOverCDP(endpoint);
  const pages = browser.contexts().flatMap((context) => context.pages());
  const page = pages.find((candidate) => candidate.url().includes("tauri.localhost"));
  if (!page) throw new Error("no installed application target (http://tauri.localhost/)");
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
  page.on("requestfailed", (request) =>
    result.diagnostics.requestFailures.push({
      url: (request.url() || "").slice(0, 200),
      failure: request.failure()?.errorText ?? "",
    }),
  );

  const closeOverlays = async () => {
    await page.evaluate(() => {
      for (const overlay of [...document.querySelectorAll(".overlay")]) {
        const button = overlay.querySelector(".modal-head button");
        if (button) button.click();
        else overlay.remove();
      }
    });
    await page.waitForTimeout(200);
  };
  const navTo = async (label) => {
    await page.evaluate((wanted) => {
      const button = [...document.querySelectorAll(".nav-item")].find((element) =>
        (element.textContent || "").trim().includes(wanted),
      );
      if (!button) throw new Error(`navigation target missing: ${wanted}`);
      button.click();
    }, label);
    await page.waitForTimeout(400);
  };
  const rows = () =>
    page.evaluate(() =>
      [...document.querySelectorAll(".list-item[data-finding-key]")].map((row) => ({
        key: row.dataset.findingKey,
        id: Number((row.dataset.findingKey || "").split(":")[1] || 0),
        status: row.querySelector(".li-meta .badge")?.textContent?.trim() ?? "",
        active: row.classList.contains("active"),
        selected: row.classList.contains("multi-selected"),
        hasCheck: Boolean(row.querySelector(".multi-check")),
      })),
    );
  const statusMap = async () =>
    Object.fromEntries((await rows()).map((row) => [row.key, row.status]));
  const selected = async () =>
    (await rows()).filter((row) => row.selected).map((row) => row.key);
  const toolbarVisible = () =>
    page.evaluate(() => {
      const toolbar = document.querySelector(".review-bulk-toolbar");
      return Boolean(toolbar && !toolbar.hidden);
    });
  const enterMulti = async () => {
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".review-list-filter button")].find(
        (candidate) => /Velja margar|Hætta fjölvali/.test(candidate.textContent || ""),
      );
      if (!button) throw new Error("multi-select toggle missing");
      if (/Velja margar/.test(button.textContent || "")) button.click();
    });
    await page.waitForTimeout(300);
  };
  const exitMulti = async () => {
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".review-list-filter button")].find(
        (candidate) => /Hætta fjölvali/.test(candidate.textContent || ""),
      );
      if (button) button.click();
    });
    await page.waitForTimeout(300);
  };
  const clickRow = async (id, modifiers = []) => {
    await page
      .locator(`.list-item[data-finding-key="visual_finding:${id}"]`)
      .click({ modifiers });
    await page.waitForTimeout(90);
  };
  const openBulkAction = async (prefix) => {
    await page.evaluate((wanted) => {
      const button = [...document.querySelectorAll(".bulk-actions button")].find(
        (candidate) => (candidate.textContent || "").trim().startsWith(wanted),
      );
      if (!button) throw new Error(`bulk action missing: ${wanted}`);
      button.click();
    }, prefix);
    await page.waitForSelector(".modal", { timeout: 15000 });
    await page.waitForTimeout(200);
  };
  const confirmFacts = () =>
    page.evaluate(() => {
      const modal = document.querySelector(".modal");
      return {
        text: modal?.textContent?.slice(0, 2500) ?? "",
        summary: modal?.querySelector(".bulk-confirm-summary")?.textContent?.trim() ?? "",
        eligibleCount:
          modal?.querySelector(".bulk-confirm-lists .bulk-confirm-group h4")?.textContent?.trim() ??
          "",
        groups: [...(modal?.querySelectorAll(".bulk-confirm-group") ?? [])].map((group) => ({
          heading: group.querySelector("h4")?.textContent?.trim() ?? "",
          rows: group.querySelectorAll(".bulk-confirm-row").length,
        })),
        applyText:
          [...(modal?.querySelectorAll(".modal-foot button") ?? [])]
            .find((button) => (button.textContent || "").includes("Framkvæma"))
            ?.textContent?.trim() ?? "",
        applyDisabled:
          [...(modal?.querySelectorAll(".modal-foot button") ?? [])].find((button) =>
            (button.textContent || "").includes("Framkvæma"),
          )?.disabled ?? null,
      };
    });
  const cancelModal = async () => {
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".modal-foot button")].find((candidate) =>
        (candidate.textContent || "").includes("Hætta við"),
      );
      button?.click();
    });
    await page.waitForFunction(() => !document.querySelector(".modal"), undefined, {
      timeout: 15000,
    });
    await page.waitForTimeout(300);
  };
  const applyModal = async (noteText = null) => {
    if (noteText !== null) {
      await page.locator(".modal textarea.review-note").fill(noteText);
      await page.waitForTimeout(150);
    }
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".modal-foot button")].find((candidate) =>
        (candidate.textContent || "").includes("Framkvæma"),
      );
      if (!button) throw new Error("Framkvæma missing");
      button.click();
    });
  };
  const waitForSuccessToast = async (count) => {
    await page.waitForFunction(
      (wanted) =>
        [...document.querySelectorAll(".toast")].some(
          (toast) =>
            (toast.textContent || "").includes("athugasemdum breytt") &&
            (toast.textContent || "").includes(String(wanted)),
        ),
      count,
      { timeout: 45000 },
    );
    return page.evaluate(
      (wanted) =>
        [...document.querySelectorAll(".toast")]
          .map((toast) => toast.textContent || "")
          .find(
            (text) =>
              text.includes("athugasemdum breytt") && text.includes(String(wanted)),
          ) ?? null,
      count,
    );
  };
  const waitStatus = async (id, label, timeout = 60000) => {
    await page.waitForFunction(
      ({ key, wanted }) => {
        const row = document.querySelector(`.list-item[data-finding-key="${key}"]`);
        return Boolean(row && (row.textContent || "").includes(wanted));
      },
      { key: `visual_finding:${id}`, wanted: label },
      { timeout },
    );
  };
  const configureList = async () => {
    await navTo("Teikningayfirferð");
    await page.waitForSelector(".list-item[data-finding-key]", { timeout: 60000 });
    await page.selectOption("#review-list-mode", "all");
    await page.waitForFunction(
      () => document.querySelectorAll(".list-item[data-finding-key]").length === 38,
      undefined,
      { timeout: 60000 },
    );
    await page.waitForTimeout(400);
  };

  try {
    await page.waitForSelector(".nav-item", { timeout: 90000 });
    await closeOverlays();
    await navTo("Niðurstöður");
    await page.selectOption(".topbar select", projectId);
    await page.waitForTimeout(1200);
    await configureList();
    const initialRows = await rows();
    const startSnap = snapshot();
    pass("installed_workspace", {
      findings_visible: initialRows.length,
      project_selected: await page.evaluate(
        () => document.querySelector(".topbar select")?.value ?? null,
      ),
      review_list_mode: await page.evaluate(
        () => document.querySelector("#review-list-mode")?.value ?? null,
      ),
      authoritative_total: startSnap.total,
      authoritative_counts: startSnap.counts,
      authoritative_events: startSnap.event_count,
    });
    assert(initialRows.length === 38, "installed project does not show 38 findings");
    assert(startSnap.total === 38, "authoritative total is not 38");
  } catch (error) {
    fail("installed_workspace", error);
    writeFileSync(outPath, JSON.stringify(result, null, 2), "utf8");
    console.error(error);
    await browser.close();
    process.exitCode = 1;
    return;
  }

  // 1. Ordinary single-finding click: two-sided marked PDF evidence.
  try {
    const before = await rows();
    const target = before.find((row) => row.id === 2) ?? before[1];
    await page.locator(`.list-item[data-finding-key="${target.key}"]`).click();
    await page.waitForTimeout(800);
    await page.waitForFunction(
      () => {
        const panes = [...document.querySelectorAll(".drawing-pane")];
        if (panes.length < 2) return false;
        return panes.every((pane) => pane.querySelector(".pdf-viewer canvas"));
      },
      undefined,
      { timeout: 60000 },
    );
    await page.waitForFunction(
      () => {
        const panes = [...document.querySelectorAll(".drawing-pane")];
        return (
          panes.length >= 2 &&
          panes.every(
            (pane) =>
              pane.querySelectorAll(".evidence-marker, .evidence-box").length > 0,
          )
        );
      },
      undefined,
      { timeout: 60000 },
    );
    const detail = await page.evaluate(() => {
      const panes = [...document.querySelectorAll(".drawing-pane")];
      return {
        active:
          document.querySelector(".list-item[data-finding-key].active")?.dataset
            .findingKey ?? null,
        detailVisible: Boolean(document.querySelector(".details-panel")),
        pdfPanes: panes.filter((pane) => pane.querySelector(".pdf-viewer")).length,
        markersPerPane: panes.map(
          (pane) => pane.querySelectorAll(".evidence-marker, .evidence-box").length,
        ),
        canvasesPerPane: panes.map(
          (pane) => pane.querySelectorAll(".pdf-viewer canvas").length,
        ),
        selection: document.querySelectorAll(".list-item.multi-selected").length,
      };
    });
    pass("installed_single_finding_evidence", {
      clicked: target.key,
      ...detail,
    });
    assert(detail.active === target.key, "single click did not activate the finding");
    assert(detail.detailVisible, "finding detail panel is not visible");
    assert(detail.pdfPanes === 2, "two PDF panes are not present");
    assert(
      detail.markersPerPane.every((count) => count > 0),
      "two-sided PDF evidence markers are missing",
    );
    assert(detail.selection === 0, "single click unexpectedly entered multi-select");
  } catch (error) {
    fail("installed_single_finding_evidence", error);
  }

  const sharedNote = "Synthetic lotuyfirferð 0.9.3 installed acceptance";

  // 2. Cancellation must write nothing.
  try {
    await enterMulti();
    assert(await toolbarVisible(), "bulk toolbar did not appear");
    // Ctrl-click two non-contiguous rows, Shift-click a range, then add the
    // first row back so both gestures are exercised in one explicit selection.
    await clickRow(21, ["Control"]);
    await clickRow(23, ["Control"]);
    await clickRow(25, ["Shift"]);
    await clickRow(21, ["Control"]);
    const selectedKeys = await selected();
    assert(
      JSON.stringify(selectedKeys) ===
        JSON.stringify([
          "visual_finding:21",
          "visual_finding:23",
          "visual_finding:24",
          "visual_finding:25",
        ]),
      `unexpected cancellation selection: ${JSON.stringify(selectedKeys)}`,
    );
    const activeBefore = await page.evaluate(
      () =>
        document.querySelector(".list-item[data-finding-key].active")?.dataset
          .findingKey ?? null,
    );
    await openBulkAction("Hafna");
    const facts = await confirmFacts();
    const snapBefore = snapshot();
    await cancelModal();
    await page.waitForTimeout(500);
    const snapAfter = snapshot();
    const statusesBefore = await statusMap();
    const statusesAfter = await statusMap();
    const changed = changedIds(snapBefore, snapAfter);
    pass("installed_bulk_cancel_zero_writes", {
      selected_keys: selectedKeys,
      active_evidence_unchanged: activeBefore,
      summary: facts.summary,
      groups: facts.groups,
      apply_text: facts.applyText,
      apply_disabled: facts.applyDisabled,
      authoritative_changed_ids: changed,
      events_before: snapBefore.event_count,
      events_after: snapAfter.event_count,
      ui_statuses_unchanged: Object.keys(statusesBefore).every(
        (key) => statusesBefore[key] === statusesAfter[key],
      ),
      mode_still_active: await toolbarVisible(),
    });
    assert(changed.length === 0, "cancel wrote reviewer data");
    assert(snapBefore.event_count === snapAfter.event_count, "cancel appended an event");
    assert(facts.summary.includes("4"), "confirmation summary does not show 4");
    assert(facts.groups.length === 1 && facts.groups[0].rows === 4, "confirm list count is not 4");
    assert(facts.applyDisabled === false, "confirm button unexpectedly disabled");
    assert(
      Object.keys(statusesBefore).every((key) => statusesBefore[key] === statusesAfter[key]),
      "UI status changed on cancel",
    );
    await exitMulti();
  } catch (error) {
    fail("installed_bulk_cancel_zero_writes", error);
    try {
      await cancelModal();
    } catch {
      /* no modal */
    }
    try {
      await exitMulti();
    } catch {
      /* already off */
    }
  }

  // 3. First bulk decision: Hafna — á ekki við, with Ctrl and Shift selection.
  try {
    await configureList();
    await enterMulti();
    await clickRow(2, ["Control"]);
    await clickRow(4, ["Control"]);
    await clickRow(10, ["Shift"]);
    await clickRow(2, ["Control"]);
    const selectedKeys = await selected();
    const expectedIds = [2, 4, 5, 6, 7, 8, 9, 10];
    assert(
      JSON.stringify(selectedKeys) ===
        JSON.stringify(expectedIds.map((id) => `visual_finding:${id}`)),
      `unexpected reject selection: ${JSON.stringify(selectedKeys)}`,
    );
    await openBulkAction("Hafna");
    const facts = await confirmFacts();
    assert(facts.summary.includes("8"), "reject confirmation summary does not show 8");
    assert(facts.groups.length === 1 && facts.groups[0].rows === 8, "reject confirm rows not 8");
    const snapBefore = snapshot();
    await page.locator(".modal textarea.review-note").fill(sharedNote);
    await page.waitForTimeout(200);
    await applyModal();
    const toast = await waitForSuccessToast(8);
    await page.waitForFunction(
      () => {
        const toolbar = document.querySelector(".review-bulk-toolbar");
        return Boolean(toolbar && toolbar.hidden);
      },
      undefined,
      { timeout: 30000 },
    );
    for (const id of expectedIds) await waitStatus(id, STATUS.rejected);
    const snapAfter = snapshot();
    const changed = changedIds(snapBefore, snapAfter);
    const unexpected = unchangedExcept(snapBefore, snapAfter, expectedIds);
    const newEvents = snapAfter.events.slice(snapBefore.event_count);
    const selectedEvents = eventsFor(snapAfter, expectedIds);
    const perFinding = expectedIds.map((id) => {
      const row = byId(snapAfter)[String(id)];
      return {
        id,
        status: row.review_status,
        revision: row.review_revision,
        note: row.review_note,
      };
    });
    pass("installed_bulk_reject", {
      selected_keys: selectedKeys,
      confirmation: {
        summary: facts.summary,
        groups: facts.groups,
        apply_text: facts.applyText,
      },
      success_toast: toast,
      changed_ids: changed.map(Number).sort((a, b) => a - b),
      unselected_unchanged: unexpected.length === 0,
      events_before: snapBefore.event_count,
      events_after: snapAfter.event_count,
      new_events: newEvents.length,
      selected_event_count: selectedEvents.length,
      per_finding: perFinding,
      all_selected_events_are_rejected: selectedEvents.every(
        (event) => event.new_status === "rejected",
      ),
      all_selected_events_carry_shared_note: selectedEvents.every(
        (event) => event.note === sharedNote,
      ),
      ui_statuses: await statusMap(),
      mode_off_after_success: !(await toolbarVisible()),
    });
    assert(
      JSON.stringify(changed.map(Number).sort((a, b) => a - b)) ===
        JSON.stringify(expectedIds),
      `reject changed the wrong ids: ${JSON.stringify(changed)}`,
    );
    assert(unexpected.length === 0, "reject changed an unselected finding");
    assert(
      perFinding.every(
        (row) =>
          row.status === "rejected" &&
          row.revision >= 1 &&
          row.note === sharedNote,
      ),
      "authoritative rejected rows are not correct",
    );
    assert(newEvents.length === 8, "reject did not append exactly 8 events");
    assert(
      selectedEvents.every(
        (event) =>
          event.new_status === "rejected" &&
          event.note === sharedNote &&
          Number(event.resulting_revision) >= 1,
      ),
      "reject events are not independent/correct",
    );
    assert(!(await toolbarVisible()), "multi-select stayed active after success");
  } catch (error) {
    fail("installed_bulk_reject", error);
  }

  // 4. Second, independent bulk decision on a different group.
  try {
    await configureList();
    await enterMulti();
    const group = [11, 13, 15];
    for (const id of group) await clickRow(id, ["Control"]);
    const selectedKeys = await selected();
    assert(
      JSON.stringify(selectedKeys) ===
        JSON.stringify(group.map((id) => `visual_finding:${id}`)),
      `unexpected defer selection: ${JSON.stringify(selectedKeys)}`,
    );
    await openBulkAction("Frekari");
    const facts = await confirmFacts();
    const snapBefore = snapshot();
    await applyModal();
    const toast = await waitForSuccessToast(3);
    for (const id of group) await waitStatus(id, STATUS.deferred);
    const snapAfter = snapshot();
    const changed = changedIds(snapBefore, snapAfter);
    const unexpected = unchangedExcept(snapBefore, snapAfter, group);
    const newEvents = snapAfter.events.slice(snapBefore.event_count);
    const beforeById = byId(snapBefore);
    const preservedNotes = Object.fromEntries(
      group.map((id) => [String(id), beforeById[String(id)].review_note ?? null]),
    );
    const perFinding = group.map((id) => {
      const row = byId(snapAfter)[String(id)];
      return {
        id,
        status: row.review_status,
        revision: row.review_revision,
        note: row.review_note,
      };
    });
    pass("installed_bulk_second_action", {
      selected_keys: selectedKeys,
      action: "deferred",
      confirmation: { summary: facts.summary, groups: facts.groups },
      success_toast: toast,
      changed_ids: changed.map(Number).sort((a, b) => a - b),
      unselected_unchanged: unexpected.length === 0,
      events_before: snapBefore.event_count,
      events_after: snapAfter.event_count,
      new_events: newEvents.length,
      preserved_notes: preservedNotes,
      per_finding: perFinding,
      events_preserve_individual_notes: newEvents.every(
        (event) => event.note === preservedNotes[String(event.finding_id)],
      ),
    });
    assert(
      JSON.stringify(changed.map(Number).sort((a, b) => a - b)) ===
        JSON.stringify(group),
      `defer changed the wrong ids: ${JSON.stringify(changed)}`,
    );
    assert(unexpected.length === 0, "defer changed an unselected finding");
    assert(newEvents.length === 3, "defer did not append exactly 3 events");
    assert(
      newEvents.every(
        (event) =>
          event.new_status === "deferred" &&
          event.note === preservedNotes[String(event.finding_id)],
      ),
      "defer events are not independent or did not preserve individual notes",
    );
    assert(
      perFinding.every(
        (row) =>
          row.status === "deferred" &&
          row.revision >= 2 &&
          (row.note ?? null) === preservedNotes[String(row.id)],
      ),
      "authoritative deferred rows are not correct",
    );
  } catch (error) {
    fail("installed_bulk_second_action", error);
  }

  // 5. Stale-revision conflict through the installed UI, with a genuine
  // concurrent write through the same review service.
  try {
    await configureList();
    await enterMulti();
    const group = [14, 16, 18];
    for (const id of group) await clickRow(id, ["Control"]);
    await openBulkAction("Hafna");
    const facts = await confirmFacts();
    const beforeExternal = snapshot();
    execFileSync(
      engine,
      [
        "review-visual-finding",
        "--data-dir",
        join(fixtureRoot, "engine", projectId, "data"),
        "--run-id",
        runId,
        "--visual-finding-id",
        "14",
        "--status",
        "deferred",
        "--note",
        "Samhliða skrif frá öðrum yfirferðarmanni",
        "--expected-revision",
        "0",
      ],
      { encoding: "utf8" },
    );
    const afterExternal = snapshot();
    await applyModal();
    await page.waitForFunction(
      () =>
        [...document.querySelectorAll(".toast")].some(
          (toast) =>
            /Engum athugasemdum var breytt/.test(toast.textContent || "") &&
            /breyst/.test(toast.textContent || ""),
        ),
      undefined,
      { timeout: 45000 },
    );
    const failureToast = await page.evaluate(
      () =>
        [...document.querySelectorAll(".toast")]
          .map((toast) => toast.textContent || "")
          .find((text) => /Engum athugasemdum var breytt/.test(text)) ?? null,
    );
    await waitStatus(14, STATUS.deferred);
    await page.waitForTimeout(600);
    const snapAfter = snapshot();
    const afterById = byId(snapAfter);
    const successToast = await page.evaluate(() =>
      [...document.querySelectorAll(".toast")].some((toast) =>
        /athugasemdum breytt\./.test(toast.textContent || ""),
      ),
    );
    pass("installed_stale_revision_rollback", {
      selected_keys: group.map((id) => `visual_finding:${id}`),
      confirmation_summary: facts.summary,
      external_write: {
        finding_id: 14,
        status_before: byId(beforeExternal)["14"].review_status,
        status_after: byId(afterExternal)["14"].review_status,
        revision_before: byId(beforeExternal)["14"].review_revision,
        revision_after: byId(afterExternal)["14"].review_revision,
      },
      failure_toast: failureToast,
      success_toast_present: successToast,
      final: {
        14: {
          status: afterById["14"].review_status,
          revision: afterById["14"].review_revision,
        },
        16: {
          status: afterById["16"].review_status,
          revision: afterById["16"].review_revision,
        },
        18: {
          status: afterById["18"].review_status,
          revision: afterById["18"].review_revision,
        },
      },
      no_partial_write: afterById["16"].review_status === "unreviewed" &&
        afterById["18"].review_status === "unreviewed" &&
        afterById["14"].review_status === "deferred",
      events_16_18: eventsFor(snapAfter, [16, 18]).length,
      modal_closed: await page.evaluate(() => !document.querySelector(".modal")),
      toolbar_still_active: await toolbarVisible(),
      selection_preserved: (await selected()).length,
    });
    assert(facts.summary.includes("3"), "stale-conflict confirmation summary is not 3");
    assert(byId(afterExternal)["14"].review_status === "deferred", "concurrent write not persisted");
    assert(afterById["14"].review_status === "deferred", "concurrent write was lost");
    assert(afterById["16"].review_status === "unreviewed", "finding 16 was partially written");
    assert(afterById["18"].review_status === "unreviewed", "finding 18 was partially written");
    assert(eventsFor(snapAfter, [16, 18]).length === 0, "rolled-back findings got events");
    assert(!successToast, "UI reported success after a rolled-back batch");
    assert(failureToast, "UI did not report the atomic failure truthfully");
    assert(
      await page.evaluate(() => !document.querySelector(".modal")),
      "modal stayed open after the failure",
    );
    await exitMulti();
  } catch (error) {
    fail("installed_stale_revision_rollback", error);
    try {
      await cancelModal();
    } catch {
      /* no modal */
    }
    try {
      await exitMulti();
    } catch {
      /* already off */
    }
  }

  // 6. Project context change must invalidate the selection, never apply it.
  try {
    await configureList();
    await enterMulti();
    await clickRow(21, ["Control"]);
    await clickRow(22, ["Control"]);
    const selectedBefore = await selected();
    const snapBefore = snapshot();
    await page.selectOption(".topbar select", "prj-coreresults9b01");
    await page.waitForTimeout(1500);
    const toolbarAfterSwitch = await toolbarVisible();
    const selectedAfterSwitch = await page.evaluate(
      () => document.querySelectorAll(".list-item.multi-selected").length,
    );
    const snapAfter = snapshot();
    await page.selectOption(".topbar select", projectId);
    await page.waitForTimeout(1500);
    await configureList();
    const toolbarAfterReturn = await toolbarVisible();
    const selectedAfterReturn = await page.evaluate(
      () => document.querySelectorAll(".list-item.multi-selected").length,
    );
    pass("project_context_invalidation", {
      selected_before: selectedBefore,
      selected_after_switch: selectedAfterSwitch,
      toolbar_after_switch: toolbarAfterSwitch,
      selected_after_return: selectedAfterReturn,
      toolbar_after_return: toolbarAfterReturn,
      authoritative_changed_ids: changedIds(snapBefore, snapAfter),
      project_b_still_isolated: await page.evaluate(
        () => document.querySelector(".topbar select")?.value ?? null,
      ) === projectId,
    });
    assert(selectedAfterSwitch === 0, "project switch kept a stale selection");
    assert(!toolbarAfterSwitch, "project switch kept the bulk toolbar");
    assert(selectedAfterReturn === 0, "project return resurrected a stale selection");
    assert(!toolbarAfterReturn, "project return resurrected multi-select mode");
    assert(changedIds(snapBefore, snapAfter).length === 0, "project switch wrote review data");
  } catch (error) {
    fail("project_context_invalidation", error);
    try {
      await page.selectOption(".topbar select", projectId);
      await page.waitForTimeout(1200);
      await configureList();
    } catch {
      /* best effort */
    }
  }

  // 7. UI quality at realistic native window sizes, plus keyboard isolation.
  try {
    await configureList();
    const resize = async (width, height) => {
      const code = [
        "Add-Type -Name W -Namespace U -MemberDefinition '[DllImport(\"user32.dll\")] public static extern bool ShowWindow(System.IntPtr h, int c); [DllImport(\"user32.dll\")] public static extern bool SetWindowPos(System.IntPtr h, System.IntPtr a, int x, int y, int cx, int cy, uint f);'",
        `$p=Get-Process -Name Teikningayfirferd | Where-Object {$_.MainWindowTitle -like '*Teikningayfirfer*'} | Select-Object -First 1; if(-not $p){exit 2}; [U.W]::ShowWindow($p.MainWindowHandle,9) | Out-Null; [U.W]::SetWindowPos($p.MainWindowHandle,[System.IntPtr]::Zero,40,40,${width},${height},0x0040) | Out-Null`,
      ].join("; ");
      execFileSync("powershell", ["-NoProfile", "-Command", code], { encoding: "utf8" });
      await page.waitForTimeout(700);
      return page.evaluate(() => ({
        innerWidth: window.innerWidth,
        innerHeight: window.innerHeight,
        scrollWidth: document.documentElement.scrollWidth,
        scrollHeight: document.documentElement.scrollHeight,
      }));
    };
    const measure = async () => {
      const toolbar = await page.evaluate(() => {
        const element = document.querySelector(".review-bulk-toolbar");
        if (!element) return null;
        const rect = element.getBoundingClientRect();
        const actions = [...element.querySelectorAll(".bulk-actions button")].map((button) => {
          const r = button.getBoundingClientRect();
          return {
            text: (button.textContent || "").trim(),
            left: r.left,
            right: r.right,
            width: r.width,
            visible: r.width > 0 && r.height > 0,
          };
        });
        const selectedRow = document.querySelector(".list-item.multi-selected");
        const activeRow = document.querySelector(".list-item.active");
        return {
          rect: { left: rect.left, right: rect.right, width: rect.width },
          actions,
          selectedCountText: element.querySelector(".bulk-head strong")?.textContent?.trim() ?? null,
          selectedRowClasses: selectedRow?.className ?? null,
          activeRowClasses: activeRow?.className ?? null,
          distinctStyles:
            Boolean(selectedRow) &&
            Boolean(activeRow) &&
            selectedRow.classList.contains("multi-selected") &&
            activeRow.classList.contains("active"),
        };
      });
      const modal = await page.evaluate(() => {
        const element = document.querySelector(".modal");
        if (!element) return null;
        const rect = element.getBoundingClientRect();
        return {
          rect: { left: rect.left, right: rect.right, top: rect.top, bottom: rect.bottom, width: rect.width, height: rect.height },
          scrollWidth: element.scrollWidth,
          clientWidth: element.clientWidth,
          footerButtons: [...element.querySelectorAll(".modal-foot button")].map((button) => {
            const r = button.getBoundingClientRect();
            return { text: (button.textContent || "").trim(), left: r.left, right: r.right, width: r.width };
          }),
        };
      });
      return { toolbar, modal };
    };

    const viewportSmall = await resize(1280, 800);
    // Keep an ordinary active finding so active-evidence and bulk-selection
    // styling can be compared while multi-select is active.
    await clickRow(2);
    await page.waitForTimeout(500);
    await enterMulti();
    for (const id of [30, 32, 34]) await clickRow(id, ["Control"]);
    await openBulkAction("Hafna");
    const measureSmall = await measure();
    // Keyboard isolation inside the dialog textarea: Ctrl+A must select the
    // input text and must not select the findings list.
    const selectedBeforeKeyboard = (await selected()).length;
    await page.locator(".modal textarea.review-note").fill("abc");
    await page.locator(".modal textarea.review-note").press("Control+A");
    const textareaSelection = await page.evaluate(() => {
      const textarea = document.querySelector(".modal textarea.review-note");
      return {
        start: textarea?.selectionStart ?? null,
        end: textarea?.selectionEnd ?? null,
        length: textarea?.value?.length ?? null,
      };
    });
    const selectedAfterKeyboard = (await selected()).length;
    await cancelModal();
    await page.waitForTimeout(300);
    // PDF.js focus: Ctrl+A must not toggle bulk selection.
    await page.locator(".drawing-pane .pdf-viewer").first().click({ position: { x: 20, y: 20 } });
    await page.keyboard.press("Control+A");
    const selectedAfterPdf = (await selected()).length;
    await page.screenshot({ path: join(here, "..", "screenshots", "08-installed-ui-1280.png") });

    const viewportLarge = await resize(1600, 900);
    await openBulkAction("Hafna");
    const measureLarge = await measure();
    await cancelModal();
    await exitMulti();
    const toastCount = await page.evaluate(() => document.querySelectorAll(".toast").length);
    const noHorizontalOverflow = (viewport, measured) =>
      viewport.scrollWidth <= viewport.innerWidth + 1 &&
      measured.toolbar !== null &&
      measured.toolbar.rect.right <= viewport.innerWidth + 1 &&
      measured.toolbar.rect.left >= -1 &&
      measured.modal !== null &&
      measured.modal.rect.right <= viewport.innerWidth + 1 &&
      measured.modal.rect.left >= -1 &&
      measured.modal.scrollWidth <= measured.modal.clientWidth + 1 &&
      measured.toolbar.actions.every(
        (action) => action.visible && action.right <= viewport.innerWidth + 1 && action.left >= -1,
      ) &&
      measured.modal.footerButtons.every(
        (button) => button.width > 0 && button.right <= viewport.innerWidth + 1 && button.left >= -1,
      );
    pass("installed_ui_quality", {
      viewport_1280: viewportSmall,
      measurement_1280: measureSmall,
      viewport_1600: viewportLarge,
      measurement_1600: measureLarge,
      textarea_keyboard: {
        selected_before: selectedBeforeKeyboard,
        selected_after: selectedAfterKeyboard,
        selection: textareaSelection,
      },
      pdf_keyboard: {
        selected_after_pdf_ctrl_a: selectedAfterPdf,
      },
      toast_count_after_quality_checks: toastCount,
      no_horizontal_overflow:
        noHorizontalOverflow(viewportSmall, measureSmall) &&
        noHorizontalOverflow(viewportLarge, measureLarge),
      selected_and_active_distinct:
        Boolean(measureSmall.toolbar?.distinctStyles) &&
        Boolean(measureLarge.toolbar?.distinctStyles),
    });
    assert(
      textareaSelection.start === 0 && textareaSelection.end === textareaSelection.length,
      "Ctrl+A in the dialog textarea did not select the text",
    );
    assert(
      selectedAfterKeyboard === selectedBeforeKeyboard &&
        selectedAfterPdf === selectedBeforeKeyboard,
      "keyboard Ctrl+A outside the list changed the bulk selection",
    );
    assert(
      noHorizontalOverflow(viewportSmall, measureSmall) &&
        noHorizontalOverflow(viewportLarge, measureLarge),
      "horizontal overflow or clipped bulk controls at a realistic window size",
    );
    assert(
      measureSmall.toolbar?.distinctStyles && measureLarge.toolbar?.distinctStyles,
      "selected and active-evidence styling are not distinct",
    );
    assert(toastCount <= 2, `unexpected toast flood: ${toastCount}`);
  } catch (error) {
    fail("installed_ui_quality", error);
    try {
      await cancelModal();
    } catch {
      /* no modal */
    }
    try {
      await exitMulti();
    } catch {
      /* already off */
    }
  }

  const failed = Object.entries(result.journeys).filter(([, journey]) => journey.status === "FAIL");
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
