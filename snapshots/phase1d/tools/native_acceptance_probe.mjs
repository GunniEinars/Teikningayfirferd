/**
 * PHASE-1D native Tauri/WebView2 acceptance driver.
 *
 * Verification only. Attaches to the explicitly identified isolated source
 * development app through its own debug-build opt-in (BIM_DEBUG_WS_PORT) and
 * exercises unsaved review-draft persistence across real page reloads.
 *
 * Safety: before any input it verifies that the CDP endpoint lists exactly one
 * application target (http://127.0.0.1:1420 or http://tauri.localhost) and
 * refuses otherwise. It never drives a user browser tab. The only database it
 * writes to is the disposable synthetic fixture database for the explicit
 * "reviewed elsewhere" revision-bump journey.
 */

import { createRequire } from "node:module";
import { execFileSync } from "node:child_process";
import { writeFileSync, readFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const repo = join(here, "..", "..", "..");
const desktop = join(repo, "desktop");
const require = createRequire(import.meta.url);

function argValue(name, fallback) {
  const idx = process.argv.indexOf(name);
  if (idx >= 0 && process.argv[idx + 1]) return process.argv[idx + 1];
  return fallback;
}

const fixturePath = argValue("--fixture", "");
const outPath = argValue("--out", join(here, "..", "native-acceptance.json"));
const endpoint = argValue("--endpoint", "http://127.0.0.1:9346");
if (!fixturePath) throw new Error("--fixture is required");

const fixture = JSON.parse(readFileSync(fixturePath, "utf8"));
const PROJECT_A = fixture.projects.A;
const PROJECT_B = fixture.projects.B;
const PROJECT_C = fixture.projects.C;
const keyOf = (finding) => `${finding.kind}:${finding.finding_id}`;
const currentA = PROJECT_A.findings.filter((f) => !f.machine_stale);
const undecidedA = currentA.filter((f) => f.review_status === "unreviewed");
if (undecidedA.length < 3) throw new Error("fixture A needs at least three undecided findings");
const X1 = keyOf(undecidedA[0]);
const X2 = keyOf(undecidedA[1]);
const X3 = keyOf(undecidedA[2]);
const B1 = keyOf(PROJECT_B.findings.find((f) => !f.machine_stale));
const findingId = (key) => Number(key.split(":")[1]);

const DIRTY_LABEL = "Óvistuð yfirferð";
const DISCARD_LABEL = "Henda breytingum";
const SAVE_LABEL = "Vista yfirferð";
const RESTORED_TOAST = "Óvistuð athugasemd var endurheimt.";
const CONFLICT_TOAST =
  "Athugasemdin var breytt annars staðar; óvistuð drög voru felld niður.";
const UNSAVED_TOAST =
  "Óvistuð athugasemd — vistaðu eða hentu henni áður en þú skiptir um athugasemd.";
const REANALYZE_NEW =
  "Endurgreining keyrir yfir valið teikningasafn og býr til nýja greiningu ef skrár hafa breyst. Fyrri greining og ákvarðanir hennar geymast í sögunni en flytjast ekki sjálfkrafa yfir í nýju greininguna. Halda áfram?";
const ADDED_NEW =
  "Nýja teikningin er komin í safnið. Endurgreina núna svo tilvísanir og þekja uppfærist? Fyrri greining og ákvarðanir hennar geymast í sögunni en flytjast ekki sjálfkrafa yfir.";
const HOWTO_SUFFIX =
  "fyrri greining og ákvarðanir hennar geymast í sögunni en flytjast ekki sjálfkrafa yfir í nýja greiningu.";
const DRAFT_PREFIX = "bim.reviewDraft.v1:";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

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

function isAppUrl(url) {
  return (
    url.startsWith("http://127.0.0.1:1420") ||
    url.startsWith("http://localhost:1420") ||
    url.startsWith("http://tauri.localhost")
  );
}

async function verifyAppTarget() {
  const response = await fetch(`${endpoint}/json/list`);
  if (!response.ok) throw new Error(`CDP /json/list HTTP ${response.status}`);
  const targets = await response.json();
  const pages = targets.filter((t) => t.type === "page" && t.url);
  const appPages = pages.filter((t) => isAppUrl(t.url));
  const report = {
    endpoint,
    page_targets: pages.map((t) => ({ url: t.url, title: t.title })),
    app_targets: appPages.length,
    verified: appPages.length === 1 && pages.length === 1,
  };
  if (!report.verified) {
    throw new Error(
      `refusing to attach: expected exactly one app page target, got ${JSON.stringify(report)}`,
    );
  }
  return report;
}

function pythonExe() {
  const candidate = join(repo, ".venv-ocr", "Scripts", "python.exe");
  return process.env.BIM_PYTHON || (existsSync(candidate) ? candidate : "python");
}

/** Bump one finding's review revision directly in the disposable fixture DB. */
function bumpReviewRevision(root, projectId, id) {
  const script = [
    "import json, sqlite3, sys",
    "root = sys.argv[1]",
    "project_id = sys.argv[2]",
    "finding_id = int(sys.argv[3])",
    "registry = json.loads(open(root + r'\\app\\projects.json', encoding='utf-8').read())",
    "project = next(p for p in registry['projects'] if p['id'] == project_id)",
    "db = project['engine_data_dir'] + r'\\bim_review.sqlite3'",
    "conn = sqlite3.connect(db)",
    "cur = conn.execute('UPDATE visual_findings SET review_revision = review_revision + 1 WHERE visual_finding_id = ? AND run_id = ?', (finding_id, project['run_id']))",
    "conn.commit()",
    "print(cur.rowcount)",
    "conn.close()",
  ].join("\n");
  return execFileSync(pythonExe(), ["-c", script, root, projectId, String(id)], {
    encoding: "utf8",
  }).trim();
}

async function main() {
  const targetReport = await verifyAppTarget();
  const pw = resolvePlaywrightCore();
  if (!pw) throw new Error("playwright-core not available");
  const browser = await pw.chromium.connectOverCDP(endpoint);
  const pages = browser.contexts().flatMap((c) => c.pages());
  const page = pages.find((p) => isAppUrl(p.url()));
  if (!page) throw new Error("verified app target disappeared before attach");
  if (!isAppUrl(page.url())) {
    throw new Error(`refusing to drive non-application URL ${page.url()}`);
  }

  const result = {
    task: "PHASE-1D native acceptance: unsaved review drafts + re-analysis wording",
    environment:
      "actual Tauri/WebView2 source development app (debug), CDP via Playwright, isolated roots",
    target: targetReport,
    app_url: page.url(),
    fixture: {
      project_a_undecided: undecidedA.length,
      project_a_keys: [X1, X2, X3],
      project_b_key: B1,
      project_c_missing_targets: PROJECT_C.missing_targets,
    },
    journeys: {},
    reanalysis_wording: {},
    draft_storage: null,
    diagnostics: { consoleErrors: [], consoleWarnings: [], pageErrors: [], requestFailures: [] },
  };

  page.on("console", (message) => {
    if (message.type() === "error") {
      result.diagnostics.consoleErrors.push(message.text().slice(0, 300));
    } else if (message.type() === "warning") {
      result.diagnostics.consoleWarnings.push(message.text().slice(0, 300));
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

  // A deliberate page reload aborts any in-flight IPC call (source PDF,
  // history). Wait for the application's own IPC reads to settle before each
  // reload so the diagnostics measure real failures, not self-inflicted aborts.
  let ipcInflight = 0;
  const trackIpcStart = (request) => {
    if ((request.url() || "").startsWith("http://ipc.localhost/")) ipcInflight += 1;
  };
  const trackIpcDone = (request) => {
    if ((request.url() || "").startsWith("http://ipc.localhost/")) {
      ipcInflight = Math.max(0, ipcInflight - 1);
    }
  };
  page.on("request", trackIpcStart);
  page.on("requestfinished", trackIpcDone);
  page.on("requestfailed", trackIpcDone);

  const settleIpc = async (timeoutMs = 20000) => {
    // Wait for a genuinely quiet window: background evidence projections are
    // started by deferred render callbacks, so a momentary "zero in flight"
    // is not enough before a deliberate reload.
    const deadline = Date.now() + timeoutMs;
    let quietSince = ipcInflight === 0 ? Date.now() : null;
    while (Date.now() < deadline) {
      if (ipcInflight > 0) {
        quietSince = null;
      } else if (quietSince === null) {
        quietSince = Date.now();
      } else if (Date.now() - quietSince >= 1200) {
        break;
      }
      await sleep(100);
    }
    await sleep(200);
  };

  const waitFor = (fn, arg, timeout = 120000) =>
    page.waitForFunction(fn, arg, { timeout });

  const toastTexts = () =>
    page.evaluate(() =>
      [...document.querySelectorAll(".toast")].map((t) => (t.innerText || "").trim()),
    );

  const dismissToasts = async () => {
    await page.evaluate(() => {
      for (const button of [...document.querySelectorAll(".toast .toast-close")]) button.click();
    });
    await sleep(150);
  };

  const navTo = async (label) => {
    await page.evaluate((wanted) => {
      const button = [...document.querySelectorAll(".nav-item")].find((el) =>
        (el.textContent || "").trim().includes(wanted),
      );
      if (button) button.click();
    }, label);
    await sleep(250);
  };

  const selectProject = async (projectId) => {
    await page.evaluate((id) => {
      const select = document.querySelector(".topbar select");
      select.value = id;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }, projectId);
    await waitFor((id) => document.querySelector(".topbar select")?.value === id, projectId);
  };

  const waitProjectReady = async (projectId, expectedTotal, expectedMode) => {
    await waitFor(
      (wanted) => {
        if (document.querySelector(".topbar select")?.value !== wanted.id) return false;
        if (document.querySelector("#review-list-mode")?.value !== wanted.mode) return false;
        const text = document.querySelector("#findings-count")?.textContent || "";
        const parts = text.split("/").map((part) => part.trim());
        return parts.length === 2 && Number(parts[1]) === wanted.total;
      },
      { id: projectId, total: expectedTotal, mode: expectedMode },
      120000,
    );
    await sleep(350);
  };

  const setListMode = async (value) => {
    await page.evaluate((mode) => {
      const select = document.querySelector("#review-list-mode");
      if (!select) return;
      select.value = mode;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }, value);
    await sleep(300);
    await settleIpc(15000);
  };

  const reviewState = () =>
    page.evaluate((labels) => {
      const content = [...document.querySelectorAll(".view-host > .content")].find(
        (el) => getComputedStyle(el).display !== "none",
      );
      const rows = [...document.querySelectorAll(".review-layout .list-item[data-finding-key]")];
      const active = rows.find((row) => row.classList.contains("active"));
      const note = content?.querySelector("textarea.review-note") ?? null;
      const panel = content?.querySelector(".review-panel") ?? null;
      const marker = [...(panel?.querySelectorAll(".badge") ?? [])].find(
        (el) => (el.textContent || "").trim() === labels.dirty,
      );
      const discard = [...(panel?.querySelectorAll("button") ?? [])].find(
        (el) => (el.textContent || "").trim() === labels.discard,
      );
      const statusBadge = panel?.querySelector(".row .badge") ?? null;
      return {
        mode: document.querySelector("#review-list-mode")?.value ?? null,
        listKeys: rows.map((row) => row.dataset.findingKey),
        activeKey: active?.dataset.findingKey ?? null,
        noteValue: note?.value ?? null,
        noteFocused: document.activeElement === note,
        caret: note ? note.selectionStart : null,
        dirtyMarkerVisible: Boolean(marker && getComputedStyle(marker).display !== "none"),
        discardVisible: Boolean(discard && getComputedStyle(discard).display !== "none"),
        statusBadgeText: (statusBadge?.textContent || "").trim() || null,
      };
    }, { dirty: DIRTY_LABEL, discard: DISCARD_LABEL });

  const clickRow = async (key) => {
    const clicked = await page.evaluate((wanted) => {
      const row = document.querySelector(
        `.review-layout .list-item[data-finding-key="${wanted}"]`,
      );
      if (!row) return false;
      row.scrollIntoView({ block: "center" });
      row.click();
      return true;
    }, key);
    await sleep(450);
    // Let the new finding's source-PDF/history reads finish before the next
    // deliberate action, so a superseded viewer read is not recorded as a
    // request failure.
    await settleIpc(15000);
    return clicked;
  };

  const clickReviewButton = async (text) => {
    const clicked = await page.evaluate((label) => {
      const panel = document.querySelector(".review-panel");
      const button = [...(panel?.querySelectorAll("button") ?? [])].find(
        (el) => (el.textContent || "").trim() === label,
      );
      if (!button) return false;
      button.click();
      return true;
    }, text);
    await sleep(400);
    return clicked;
  };

  const typeNote = async (text) => {
    await page.evaluate(() => document.querySelector("textarea.review-note")?.focus());
    await page.keyboard.type(text, { delay: 2 });
    await sleep(150);
  };

  const openReview = async (projectId, total, mode) => {
    await selectProject(projectId);
    await navTo("Teikningayfirferð");
    await waitFor(() => Boolean(document.querySelector("#review-list-mode")), null, 60000);
    await waitProjectReady(projectId, total, mode);
    await settleIpc(15000);
  };

  const reloadAndOpenReview = async (projectId, total, mode) => {
    await settleIpc();
    await page.reload({ waitUntil: "domcontentloaded" });
    await waitFor(
      () =>
        Boolean(document.querySelector(".topbar select")?.value) &&
        Boolean(document.querySelector("#review-list-mode")),
      null,
      120000,
    );
    await openReview(projectId, total, mode);
  };

  // -----------------------------------------------------------------------
  // Journey 0: start-up sweep removes only expired prefixed draft entries.
  // -----------------------------------------------------------------------
  const expiredKey = `${DRAFT_PREFIX}prj-phase1da01:run-old:visual_finding:999`;
  const keepKey = "bim.phase1d.keep";
  await page.evaluate(
    ({ expired, keep, savedAt }) => {
      localStorage.setItem(
        expired,
        JSON.stringify({
          version: 1,
          status: "accepted",
          note: "expired fixture draft",
          baseRevision: 0,
          savedAt,
        }),
      );
      localStorage.setItem(keep, "keep-me");
    },
    { expired: expiredKey, keep: keepKey, savedAt: Date.now() - 15 * 24 * 60 * 60 * 1000 },
  );
  await reloadAndOpenReview(PROJECT_A.project_id, PROJECT_A.findings.length, "unreviewed");
  const sweep = await page.evaluate(
    ({ expired, keep }) => ({
      expired_present: localStorage.getItem(expired) !== null,
      keep_value: localStorage.getItem(keep),
    }),
    { expired: expiredKey, keep: keepKey },
  );
  result.journeys["0-startup-sweep"] = {
    pass: sweep.expired_present === false && sweep.keep_value === "keep-me",
    ...sweep,
  };
  await page.evaluate((keep) => localStorage.removeItem(keep), keepKey);

  // -----------------------------------------------------------------------
  // Journey 1: type -> reload -> same finding restores dirty draft + toast.
  // -----------------------------------------------------------------------
  await openReview(PROJECT_A.project_id, PROJECT_A.findings.length, "unreviewed");
  await clickRow(X1);
  const note1 = "phase1d draft restored after reload";
  await typeNote(note1);
  await sleep(900); // debounce is 400 ms; prove the stored copy exists
  const storedAfterType = await page.evaluate(
    (prefix) =>
      [...Array(localStorage.length).keys()]
        .map((i) => localStorage.key(i))
        .filter((key) => key && key.startsWith(prefix)).length,
    DRAFT_PREFIX,
  );
  await reloadAndOpenReview(PROJECT_A.project_id, PROJECT_A.findings.length, "unreviewed");
  await dismissToasts();
  const restoredRowClicked = await clickRow(X1);
  await sleep(300);
  const restored = await reviewState();
  const restoredToasts = await toastTexts();
  result.journeys["1-restore-after-reload"] = {
    pass:
      storedAfterType > 0 &&
      restoredRowClicked &&
      restored.activeKey === X1 &&
      restored.noteValue === note1 &&
      restored.dirtyMarkerVisible &&
      restored.discardVisible &&
      restoredToasts.some((text) => text.includes(RESTORED_TOAST)),
    stored_draft_keys_after_typing: storedAfterType,
    active_key: restored.activeKey,
    note_restored: restored.noteValue === note1,
    dirty_marker_visible: restored.dirtyMarkerVisible,
    restored_toast_seen: restoredToasts.some((text) => text.includes(RESTORED_TOAST)),
  };
  await clickReviewButton(DISCARD_LABEL);
  await dismissToasts();

  // -----------------------------------------------------------------------
  // Journey 2: save -> reload -> no draft is restored, saved note remains.
  // -----------------------------------------------------------------------
  await setListMode("all");
  await clickRow(X2);
  const note2 = "phase1d saved decision note";
  await typeNote(note2);
  await clickReviewButton("Staðfesta sem raunverulega athugasemd");
  await clickReviewButton(SAVE_LABEL);
  const saved = await (async () => {
    for (let i = 0; i < 200; i += 1) {
      const state = await reviewState();
      if (state.statusBadgeText === "Samþykkt" && !state.dirtyMarkerVisible) return state;
      await sleep(100);
    }
    return await reviewState();
  })();
  await dismissToasts();
  await reloadAndOpenReview(PROJECT_A.project_id, PROJECT_A.findings.length, "unreviewed");
  await setListMode("all");
  await dismissToasts();
  await clickRow(X2);
  const afterSaveReload = await reviewState();
  const afterSaveToasts = await toastTexts();
  result.journeys["2-save-clears-draft"] = {
    pass:
      saved.statusBadgeText === "Samþykkt" &&
      afterSaveReload.activeKey === X2 &&
      afterSaveReload.noteValue === note2 &&
      !afterSaveReload.dirtyMarkerVisible &&
      !afterSaveToasts.some((text) => text.includes(RESTORED_TOAST)),
    saved_status: saved.statusBadgeText,
    saved_note: saved.noteValue === note2,
    note_after_reload: afterSaveReload.noteValue,
    dirty_after_reload: afterSaveReload.dirtyMarkerVisible,
    restored_toast_seen: afterSaveToasts.some((text) => text.includes(RESTORED_TOAST)),
  };

  // -----------------------------------------------------------------------
  // Journey 3: "Henda breytingum" -> reload -> nothing restored.
  // -----------------------------------------------------------------------
  await setListMode("unreviewed");
  await dismissToasts();
  await clickRow(X1);
  await typeNote("phase1d discarded draft");
  await sleep(700);
  const discardClicked = await clickReviewButton(DISCARD_LABEL);
  const afterDiscard = await reviewState();
  await reloadAndOpenReview(PROJECT_A.project_id, PROJECT_A.findings.length, "unreviewed");
  await dismissToasts();
  await clickRow(X1);
  const afterDiscardReload = await reviewState();
  const discardToasts = await toastTexts();
  result.journeys["3-discard-clears-draft"] = {
    pass:
      discardClicked &&
      afterDiscard.noteValue === "" &&
      !afterDiscard.dirtyMarkerVisible &&
      afterDiscardReload.noteValue === "" &&
      !afterDiscardReload.dirtyMarkerVisible &&
      !discardToasts.some((text) => text.includes(RESTORED_TOAST)),
    discard_clicked: discardClicked,
    note_after_discard: afterDiscard.noteValue,
    dirty_after_discard: afterDiscard.dirtyMarkerVisible,
    note_after_reload: afterDiscardReload.noteValue,
    restored_toast_seen: discardToasts.some((text) => text.includes(RESTORED_TOAST)),
  };

  // -----------------------------------------------------------------------
  // Journey 4: revision changed elsewhere -> draft dropped + conflict toast.
  // -----------------------------------------------------------------------
  await clickRow(X3);
  await typeNote("phase1d stale revision draft");
  await sleep(900);
  const bump = bumpReviewRevision(
    fixture.root,
    PROJECT_A.project_id,
    findingId(X3),
  );
  await reloadAndOpenReview(PROJECT_A.project_id, PROJECT_A.findings.length, "unreviewed");
  await dismissToasts();
  await clickRow(X3);
  await sleep(350);
  const conflictState = await reviewState();
  const conflictToasts = await toastTexts();
  const draftKeyGone = await page.evaluate(
    ({ prefix, projectId, runId, key }) =>
      localStorage.getItem(`${prefix}${projectId}:${runId}:${key}`) === null,
    {
      prefix: DRAFT_PREFIX,
      projectId: PROJECT_A.project_id,
      runId: PROJECT_A.run_id,
      key: X3,
    },
  );
  result.journeys["4-revision-conflict"] = {
    pass:
      bump === "1" &&
      conflictState.activeKey === X3 &&
      conflictState.noteValue === "" &&
      !conflictState.dirtyMarkerVisible &&
      conflictToasts.some((text) => text.includes(CONFLICT_TOAST)) &&
      draftKeyGone,
    bumped_rows: bump,
    note_after_reload: conflictState.noteValue,
    dirty_after_reload: conflictState.dirtyMarkerVisible,
    conflict_toast_seen: conflictToasts.some((text) => text.includes(CONFLICT_TOAST)),
    conflicting_entry_removed: draftKeyGone,
  };

  // -----------------------------------------------------------------------
  // Journey 5: a finding's draft does not appear on another finding/project.
  // -----------------------------------------------------------------------
  const noteA = "phase1d isolation draft for A first undecided";
  await clickRow(X1);
  await typeNote(noteA);
  await sleep(900);
  await reloadAndOpenReview(PROJECT_A.project_id, PROJECT_A.findings.length, "unreviewed");
  await setListMode("all");
  await dismissToasts();
  await clickRow(X2);
  const crossFinding = await reviewState();
  const crossFindingToasts = await toastTexts();
  await openReview(PROJECT_B.project_id, PROJECT_B.findings.length, "active");
  await setListMode("all");
  await dismissToasts();
  await clickRow(B1);
  const crossProject = await reviewState();
  const crossProjectToasts = await toastTexts();
  result.journeys["5-draft-isolation"] = {
    pass:
      crossFinding.activeKey === X2 &&
      crossFinding.noteValue !== noteA &&
      !crossFinding.dirtyMarkerVisible &&
      crossProject.activeKey === B1 &&
      crossProject.noteValue !== noteA &&
      !crossProject.dirtyMarkerVisible &&
      !crossFindingToasts.some((text) => text.includes(RESTORED_TOAST)) &&
      !crossProjectToasts.some((text) => text.includes(RESTORED_TOAST)),
    other_finding_key: crossFinding.activeKey,
    other_finding_note_differs: crossFinding.noteValue !== noteA,
    other_finding_dirty: crossFinding.dirtyMarkerVisible,
    other_project_key: crossProject.activeKey,
    other_project_note_differs: crossProject.noteValue !== noteA,
    other_project_dirty: crossProject.dirtyMarkerVisible,
  };

  // -----------------------------------------------------------------------
  // Journey 6: 30 characters in one go lose none and keep caret/focus.
  // -----------------------------------------------------------------------
  await openReview(PROJECT_A.project_id, PROJECT_A.findings.length, "unreviewed");
  await setListMode("unreviewed");
  await dismissToasts();
  await clickRow(X3);
  const typed30 = "abcdefghijklmnopqrstuvwxyz1234";
  await page.evaluate(() => document.querySelector("textarea.review-note")?.focus());
  await page.keyboard.type(typed30, { delay: 0 });
  await sleep(450);
  const fastType = await reviewState();
  result.journeys["6-debounce-does-not-re-render"] = {
    pass:
      fastType.noteValue === typed30 &&
      fastType.caret === typed30.length &&
      fastType.noteFocused &&
      fastType.dirtyMarkerVisible,
    value_length: (fastType.noteValue || "").length,
    caret: fastType.caret,
    focused: fastType.noteFocused,
    dirty_marker_visible: fastType.dirtyMarkerVisible,
  };

  // -----------------------------------------------------------------------
  // Journey 7: the 1B-R guard still refuses a switch while dirty.
  // -----------------------------------------------------------------------
  const beforeGuard = await reviewState();
  const guardToastsBefore = await toastTexts();
  const switched = await clickRow(X1);
  await sleep(250);
  const afterGuard = await reviewState();
  const guardToasts = await toastTexts();
  result.journeys["7-unsaved-guard"] = {
    pass:
      switched &&
      beforeGuard.activeKey === X3 &&
      afterGuard.activeKey === X3 &&
      afterGuard.noteValue === typed30 &&
      guardToasts.some((text) => text.includes(UNSAVED_TOAST)),
    attempted_key: X1,
    active_before: beforeGuard.activeKey,
    active_after: afterGuard.activeKey,
    note_unchanged: afterGuard.noteValue === typed30,
    blocked_toast_seen: guardToasts.some((text) => text.includes(UNSAVED_TOAST)),
    toasts_before: guardToastsBefore,
  };
  await clickReviewButton(DISCARD_LABEL);
  await dismissToasts();

  // Record the actual draft entries: prefix-only keys, exact field set.
  result.draft_storage = await page.evaluate((prefix) => {
    const entries = [];
    for (let i = 0; i < localStorage.length; i += 1) {
      const key = localStorage.key(i);
      if (!key || !key.startsWith(prefix)) continue;
      const raw = localStorage.getItem(key) || "";
      let fields = null;
      try {
        fields = Object.keys(JSON.parse(raw)).sort();
      } catch {
        fields = ["INVALID"];
      }
      entries.push({ key, fields, raw_length: raw.length });
    }
    return entries;
  }, DRAFT_PREFIX);

  // -----------------------------------------------------------------------
  // Re-analysis wording: real missing-drawings card for project C.
  // -----------------------------------------------------------------------
  await selectProject(PROJECT_C.project_id);
  await navTo("Niðurstöður");
  const cardReady = await (async () => {
    for (let i = 0; i < 600; i += 1) {
      const found = await page.evaluate(() =>
        [...document.querySelectorAll(".view-host > .content .card h2")].some(
          (el) => (el.textContent || "").trim() === "Teikningar sem vantar í safnið",
        ),
      );
      if (found) return true;
      await sleep(100);
    }
    return false;
  })();
  const howTo = await page.evaluate(() => {
    const card = [...document.querySelectorAll(".view-host > .content .card")].find(
      (el) =>
        (el.querySelector("h2")?.textContent || "").trim() ===
        "Teikningar sem vantar í safnið",
    );
    const hints = [...(card?.querySelectorAll(".hint") ?? [])].map((el) =>
      (el.textContent || "").trim(),
    );
    return hints.find((text) => text.includes("Upprunateikningum")) ?? null;
  });
  const reanalyzeClicked = await page.evaluate(() => {
    const card = [...document.querySelectorAll(".view-host > .content .card")].find(
      (el) =>
        (el.querySelector("h2")?.textContent || "").trim() ===
        "Teikningar sem vantar í safnið",
    );
    const button = [...(card?.querySelectorAll("button") ?? [])].find(
      (el) => (el.textContent || "").trim() === "Endurgreina eftir viðbót",
    );
    if (!button) return false;
    button.click();
    return true;
  });
  await sleep(300);
  const reanalyzeDialog = await page.evaluate(() => {
    const overlay = document.querySelector(".overlay");
    const message = overlay?.querySelector(".modal-body p")?.textContent ?? null;
    const cancel = [...(overlay?.querySelectorAll("button") ?? [])].find(
      (el) => (el.textContent || "").trim() === "Hætta við",
    );
    if (cancel) cancel.click();
    return message;
  });
  await sleep(200);

  // The add-drawings path opens a native file picker that CDP cannot operate.
  // Render the exact in-app confirm dialog with the served i18n value instead.
  const addedDialog = await page.evaluate(async () => {
    const ui = await import("/src/components/ui.ts");
    const i18n = await import("/src/i18n.ts");
    const message = i18n.t("results.missing.addedReanalyze");
    const promise = ui.confirmDialog({
      title: "x",
      message,
      confirmLabel: "x",
    });
    const overlay = document.querySelector(".overlay");
    const rendered = overlay?.querySelector(".modal-body p")?.textContent ?? null;
    const cancel = [...(overlay?.querySelectorAll("button") ?? [])].find(
      (el) => (el.textContent || "").trim() === "Hætta við",
    );
    if (cancel) cancel.click();
    await promise;
    return { message, rendered };
  });
  result.reanalysis_wording = {
    pass:
      cardReady &&
      typeof howTo === "string" &&
      howTo.includes(HOWTO_SUFFIX) &&
      reanalyzeClicked &&
      reanalyzeDialog === REANALYZE_NEW &&
      addedDialog.rendered === ADDED_NEW &&
      addedDialog.message === ADDED_NEW,
    card_rendered: cardReady,
    howTo_has_new_sentence: typeof howTo === "string" && howTo.includes(HOWTO_SUFFIX),
    howTo_sample: howTo ? howTo.slice(-220) : null,
    reanalyze_button_clicked: reanalyzeClicked,
    reanalyze_dialog_exact: reanalyzeDialog === REANALYZE_NEW,
    reanalyze_dialog_text: reanalyzeDialog,
    added_dialog_exact: addedDialog.rendered === ADDED_NEW,
    added_dialog_note:
      "The add-drawings file picker is native and was not automated; the same in-app confirm dialog was rendered with the served i18n value.",
  };

  result.summary = {
    total_journeys: Object.keys(result.journeys).length,
    passed_journeys: Object.values(result.journeys).filter((j) => j.pass).length,
    all_journeys_pass: Object.values(result.journeys).every((j) => j.pass),
    reanalysis_wording_pass: result.reanalysis_wording.pass,
    diagnostics_clean:
      result.diagnostics.consoleErrors.length === 0 &&
      result.diagnostics.pageErrors.length === 0 &&
      result.diagnostics.requestFailures.length === 0,
  };

  writeFileSync(outPath, JSON.stringify(result, null, 2), "utf8");
  console.log(JSON.stringify(result.summary, null, 2));
  // The CDP connection must not keep the verifier process alive; it also must
  // not close the application's WebView2 (browser.close() would).
  process.exit(0);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
