/**
 * SINGLE + BULK REVIEW VISIBILITY native acceptance driver.
 *
 * Attaches only to the explicitly identified isolated development app through
 * its WebView2 DevTools endpoint. It never drives the owner's browser. The
 * disposable fixture is the 38-finding synthetic production-pipeline run built
 * by `snapshots/bulk_review/tools/build_fixture.py`.
 *
 * It verifies the review workspace under Virkar/Allar/Hafnað and all four
 * reviewer decisions. It writes only to the isolated fixture database.
 *
 * Run (after launching the isolated app with WEBVIEW2 remote debugging 9335):
 *   node snapshots/review_visibility_unification/tools/native_visibility_probe.mjs \
 *     --out snapshots/review_visibility_unification/native-visibility.json
 */
import { createRequire } from "node:module";
import { existsSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const repo = join(here, "..", "..", "..");
const require = createRequire(import.meta.url);
function argValue(name, fallback) {
  const idx = process.argv.indexOf(name);
  return idx >= 0 && process.argv[idx + 1] ? process.argv[idx + 1] : fallback;
}
function resolvePlaywrightCore() {
  const candidates = [
    process.env.KILO_PLAYWRIGHT_CORE,
    join(repo, "desktop", "node_modules", "playwright-core"),
    join(repo, "desktop", "node_modules", "playwright"),
    process.env.LOCALAPPDATA && join(process.env.LOCALAPPDATA, "Programs", "Antigravity", "resources", "app", "node_modules", "playwright-core"),
    process.env.LOCALAPPDATA && join(process.env.LOCALAPPDATA, "Programs", "Microsoft VS Code", "resources", "app", "node_modules", "playwright-core"),
  ].filter(Boolean);
  for (const candidate of candidates) {
    try { if (existsSync(candidate)) return require(candidate); } catch { /* try next */ }
  }
  throw new Error("playwright-core is not available");
}
const pw = resolvePlaywrightCore();
const endpoint = argValue("--endpoint", "http://127.0.0.1:9335");
const outPath = argValue("--out", join(here, "..", "native-visibility.json"));

const browser = await pw.chromium.connectOverCDP(endpoint);
const page = browser.contexts().flatMap((c) => c.pages()).find((p) => p.url().includes("1420") || p.url().includes("tauri.localhost"));
if (!page) throw new Error("no target");
const out = {
  target: { url: page.url(), title: await page.title() },
  isolation: {
    app_root: process.env.BIM_APP_ROOT ?? "isolated temp core_results_9/bulk/app",
    engine_data_root: process.env.BIM_ENGINE_DATA_ROOT ?? "isolated temp core_results_9/bulk/engine",
    webview2: process.env.WEBVIEW2_USER_DATA_FOLDER ?? "isolated temp core_results_9/bulk/webview2",
  },
  steps: [],
};
const log = (name, data = {}) => { out.steps.push({ name, ...data }); console.error(name); };
const fail = (message) => { throw new Error(message); };

const mode = () => page.evaluate(() => document.querySelector("#review-list-mode")?.value ?? null);
const rows = () => page.evaluate(() => [...document.querySelectorAll(".list-item[data-finding-key]")].map((r) => ({
  key: r.dataset.findingKey,
  id: Number(r.querySelector(".li-id")?.textContent?.replace("#", "")),
  status: (r.querySelector(".li-meta .badge")?.textContent ?? "").trim(),
  active: r.classList.contains("active"),
})));
const row = async (id) => (await rows()).find((r) => r.id === id) ?? null;
const pane = () => page.evaluate(() => ({
  canvases: document.querySelectorAll(".drawing-pane canvas").length,
  documents: [...document.querySelectorAll(".drawing-pane .pdf-viewer")].map((p) => (p.textContent || "").slice(0, 60)),
  empty: [...document.querySelectorAll(".drawing-pane")].some((p) => (p.textContent || "").includes("Engin athugasemd valin")),
}));
const navReview = async () => {
  await page.evaluate(() => { const b = [...document.querySelectorAll(".nav-item")].find((e) => (e.textContent || "").includes("Teikningayfirfer")); if (b) b.click(); });
  await page.waitForSelector(".list-item[data-finding-key]", { timeout: 30000 });
};
const setMode = async (value) => {
  await page.evaluate((v) => {
    const s = document.querySelector("#review-list-mode");
    s.value = v;
    s.dispatchEvent(new Event("change", { bubbles: true }));
  }, value);
  await page.waitForTimeout(400);
  if ((await mode()) !== value) fail(`mode did not change to ${value}`);
};
const openRow = async (id) => {
  const r = await row(id);
  if (!r) fail(`row ${id} not visible`);
  await page.locator(`.list-item[data-finding-key="${r.key}"]`).click();
  await page.waitForTimeout(500);
  const active = (await rows()).find((x) => x.active);
  if (active?.id !== id) fail(`row ${id} did not become active`);
};
const choose = async (status) => {
  await page.evaluate((s) => { const b = document.querySelector(`button[data-review-status="${s}"]`); if (!b) throw new Error(`status ${s} missing`); b.click(); }, status);
  await page.waitForTimeout(250);
};
const waitForStatus = async (id, status, timeout = 45000) => {
  await page.waitForFunction(({ id, status }) => {
    const row = [...document.querySelectorAll(".list-item[data-finding-key]")].find((r) => (r.querySelector(".li-id")?.textContent || "") === `#${id}`);
    return Boolean(row && (row.querySelector(".li-meta .badge")?.textContent || "").trim() === status);
  }, { id, status }, { timeout });
  await page.waitForTimeout(500);
};
const waitForAbsent = async (id, timeout = 45000) => {
  await page.waitForFunction((id) => {
    return ![...document.querySelectorAll(".list-item[data-finding-key]")].some((r) => (r.querySelector(".li-id")?.textContent || "") === `#${id}`);
  }, id, { timeout });
  await page.waitForTimeout(500);
};
const save = async () => {
  await page.evaluate(() => {
    const b = [...document.querySelectorAll(".review-panel button")].find((x) => /^Vista yfirferð$/.test((x.textContent || "").trim()));
    if (!b) throw new Error("save button missing");
    b.click();
  });
};
const clickMulti = async () => {
  await page.evaluate(() => {
    const b = [...document.querySelectorAll(".review-list-filter button")].find((x) => /Velja margar|Hætta fjölvali/.test(x.textContent || ""));
    if (!b) throw new Error("multi toggle missing");
    b.click();
  });
  await page.waitForTimeout(400);
};
const toggleRow = async (id, modifiers = []) => {
  const r = await row(id);
  if (!r) fail(`row ${id} not visible for selection`);
  await page.locator(`.list-item[data-finding-key="${r.key}"]`).click({ modifiers });
  await page.waitForTimeout(200);
};
const clickBulkAction = async (label) => {
  await page.evaluate((l) => {
    const b = [...document.querySelectorAll(".review-bulk-toolbar .bulk-action")].find((x) => (x.textContent || "").includes(l));
    if (!b) throw new Error(`bulk action ${l} missing`);
    b.click();
  }, label);
  await page.waitForTimeout(500);
};
const confirmBulk = async () => {
  await page.evaluate(() => {
    const b = [...document.querySelectorAll(".modal .btn.primary")].find((x) => /Framkvæma/.test(x.textContent || ""));
    if (!b) throw new Error("bulk confirm missing");
    b.click();
  });
};
const waitForBulk = async (timeout = 60000) => {
  await page.waitForFunction(() => Boolean(document.querySelector(".review-bulk-toolbar")?.hidden), undefined, { timeout });
  await page.waitForTimeout(1200);
};
const bulkAction = async (label, ids) => {
  await clickMulti();
  for (const id of ids) await toggleRow(id);
  await clickBulkAction(label);
  await confirmBulk();
  await waitForBulk();
};

await navReview();
// Reset to the default actionable view and prove baseline.
await setMode("active");
const baselineActive = await rows();
log("baseline_active", { count: baselineActive.length, mode: await mode(), statuses: baselineActive.reduce((acc, r) => { acc[r.status] = (acc[r.status] || 0) + 1; return acc; }, {}) });
if (baselineActive.length !== 38) fail(`expected 38 actionable rows, saw ${baselineActive.length}`);

// 1. Single under Allar: rejected row remains visible and selected; evidence stays.
await setMode("all");
await openRow(2);
const panesBefore = await pane();
await choose("rejected");
await save();
await waitForStatus(2, "Hafnað");
const allAfter = await row(2);
log("single_all_reject", {
  mode: await mode(), count: (await rows()).length, row: allAfter,
  panes_before: panesBefore, panes_after: await pane(),
});
if ((await mode()) !== "all") fail("single reject under Allar changed the filter");
if (!allAfter || allAfter.status !== "Hafnað" || !allAfter.active) fail("rejected row did not remain visible/selected under Allar");

// 2. Single under Virkar: rejected row leaves; filter stays Virkar.
await setMode("active");
await openRow(4);
await choose("rejected");
await save();
await waitForAbsent(4);
log("single_active_reject", {
  mode: await mode(), count: (await rows()).length,
  active: (await rows()).find((r) => r.active)?.id ?? null,
  panes: await pane(),
});
if ((await mode()) !== "active") fail("single reject under Virkar changed the filter");
if (await row(4)) fail("rejected row remained visible under Virkar");

// 3. Single under Hafnað: accepting a rejected row leaves the view; filter stays.
await setMode("rejected");
const rejectedCount = (await rows()).length;
await openRow(2);
await choose("accepted");
await save();
await waitForAbsent(2);
log("single_rejected_view_accept", {
  mode: await mode(), before: rejectedCount, after: (await rows()).length,
  active: (await rows()).find((r) => r.active)?.id ?? null,
});
if ((await mode()) !== "rejected") fail("single accept under Hafnað changed the filter");
if (rejectedCount !== 2 || (await rows()).length !== 1) fail("Hafnað view did not lose exactly the accepted row");

// Restore finding 2 to rejected through the Allar single path.
await setMode("all");
await openRow(2);
await choose("rejected");
await save();
await waitForStatus(2, "Hafnað");

// 4. Single under Allar for the other three actions: rows stay visible.
for (const [id, status] of [[6, "Samþykkt"], [8, "Frestað"], [10, "Leyst"]]) {
  await setMode("all");
  await openRow(id);
  await choose(status === "Samþykkt" ? "accepted" : status === "Frestað" ? "deferred" : "resolved");
  await save();
  await waitForStatus(id, status);
  const r = await row(id);
  log(`single_all_${status}`, { mode: await mode(), row: r, panes: await pane() });
  if ((await mode()) !== "all" || !r || r.status !== status) fail(`single ${status} under Allar did not remain visible`);
}

// 5. Single under Virkar for accepted/deferred/resolved: row stays, filter stays.
for (const [id, status] of [[12, "Samþykkt"], [14, "Frestað"], [16, "Leyst"]]) {
  await setMode("active");
  await openRow(id);
  await choose(status === "Samþykkt" ? "accepted" : status === "Frestað" ? "deferred" : "resolved");
  await save();
  await waitForStatus(id, status);
  const r = await row(id);
  log(`single_active_${status}`, { mode: await mode(), row: r });
  if ((await mode()) !== "active" || !r || r.status !== status) fail(`single ${status} under Virkar did not remain visible`);
}

// 6. Bulk under Allar: rejected rows remain visible under Allar.
await setMode("all");
await openRow(18);
await bulkAction("Hafna", [18, 20]);
for (const id of [18, 20]) await waitForStatus(id, "Hafnað");
log("bulk_all_reject", {
  mode: await mode(), count: (await rows()).length,
  rows: (await rows()).filter((r) => [18, 20].includes(r.id)),
  multi: await page.evaluate(() => !document.querySelector(".review-bulk-toolbar")?.hidden),
});
if ((await mode()) !== "all") fail("bulk reject under Allar changed the filter");
for (const id of [18, 20]) if ((await row(id))?.status !== "Hafnað") fail(`bulk row ${id} missing under Allar`);

// 7. Bulk under Virkar with the active row inside the rejected group:
//    rejected rows leave and the filter must remain Virkar (the regression).
await setMode("active");
await openRow(22);
await bulkAction("Hafna", [22, 24]);
await waitForAbsent(22);
await waitForAbsent(24);
log("bulk_active_reject", {
  mode: await mode(), count: (await rows()).length,
  active: (await rows()).find((r) => r.active)?.id ?? null,
  rows_22_24: [(await row(22)), (await row(24))],
  panes: await pane(),
  multi: await page.evaluate(() => !document.querySelector(".review-bulk-toolbar")?.hidden),
});
if ((await mode()) !== "active") fail("bulk reject under Virkar silently changed the filter");
for (const id of [22, 24]) if (await row(id)) fail(`bulk rejected row ${id} remained visible under Virkar`);

// 8. Bulk under Hafnað: accepted rows leave the view; filter stays.
await setMode("rejected");
const rejectedBefore = await rows();
await bulkAction("Staðfesta", [22, 24]);
await waitForAbsent(22);
await waitForAbsent(24);
log("bulk_rejected_view_accept", {
  mode: await mode(), before: rejectedBefore.length, after: (await rows()).length,
  multi: await page.evaluate(() => !document.querySelector(".review-bulk-toolbar")?.hidden),
});
if ((await mode()) !== "rejected") fail("bulk accept under Hafnað changed the filter");
for (const id of [22, 24]) if (await row(id)) fail(`bulk accepted row ${id} remained visible under Hafnað`);

// 9. Bulk all four actions under Allar on distinct groups.
const bulkCases = [
  [26, 28, "Staðfesta", "Samþykkt"],
  [30, 32, "Hafna", "Hafnað"],
  [34, 36, "Frekari rannsókn", "Frestað"],
  [38, 3, "Leyst", "Leyst"],
];
for (const [a, b, label, status] of bulkCases) {
  await setMode("all");
  await bulkAction(label, [a, b]);
  for (const id of [a, b]) await waitForStatus(id, status);
  const seen = await Promise.all([row(a), row(b)]);
  log(`bulk_all_${status}`, { mode: await mode(), rows: seen });
  if ((await mode()) !== "all") fail(`bulk ${status} under Allar changed the filter`);
  if (seen.some((r) => !r || r.status !== status)) fail(`bulk ${status} did not persist visibly`);
}

out.final = { mode: await mode(), rows: await rows() };
writeFileSync(outPath, JSON.stringify(out, null, 2));
console.log(JSON.stringify(out, null, 2));
await browser.close();
