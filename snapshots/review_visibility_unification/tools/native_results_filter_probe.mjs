/**
 * RESULTS STATUS-FILTER verification for single and bulk review.
 * The explicit Óyfirfarið filter hides a rejected row; Allar and Hafnað keep it.
 * Run after the main probe on the same isolated fixture:
 *   node snapshots/review_visibility_unification/tools/native_results_filter_probe.mjs \
 *     --out snapshots/review_visibility_unification/native-results-filters.json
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
const outPath = argValue("--out", join(here, "..", "native-results-filters.json"));
const browser = await pw.chromium.connectOverCDP(endpoint);
const page = browser.contexts().flatMap((c) => c.pages()).find((p) => p.url().includes("1420") || p.url().includes("tauri.localhost"));
if (!page) throw new Error("no target");
const out = { steps: [] };
const log = (n, d) => { out.steps.push({ name: n, ...d }); console.error(n); };

const nav = async (label) => { await page.evaluate((w) => { const b = [...document.querySelectorAll(".nav-item")].find((e) => (e.textContent || "").includes(w)); if (b) b.click(); }, label); await page.waitForTimeout(500); };
const setResultStatusFilter = async (value) => {
  await page.evaluate((v) => {
    const field = [...document.querySelectorAll(".filter-bar .field")].find((f) => (f.querySelector("label")?.textContent || "") === "Staða yfirferðar");
    if (!field) throw new Error("status filter missing");
    const select = field.querySelector("select");
    select.value = v;
    select.dispatchEvent(new Event("change", { bubbles: true }));
  }, value);
  await page.waitForTimeout(500);
};
const resultsRows = () => page.evaluate(() => [...document.querySelectorAll("tr[data-finding-key]")].map((r) => ({
  key: r.dataset.findingKey,
  id: Number((r.querySelector(".cell-id")?.textContent || "").replace("#", "")),
  status: (r.querySelector("td:last-child .badge")?.textContent || "").trim(),
})));
const reviewRows = () => page.evaluate(() => [...document.querySelectorAll(".list-item[data-finding-key]")].map((r) => ({
  key: r.dataset.findingKey,
  id: Number((r.querySelector(".li-id")?.textContent || "").replace("#", "")),
  status: (r.querySelector(".li-meta .badge")?.textContent || "").trim(),
})));
const setReviewMode = async (v) => { await page.evaluate((x) => { const s = document.querySelector("#review-list-mode"); s.value = x; s.dispatchEvent(new Event("change", { bubbles: true })); }, v); await page.waitForTimeout(400); };
const openReviewRow = async (id) => { const r = (await reviewRows()).find((x) => x.id === id); if (!r) throw new Error(`review row ${id} missing`); await page.locator(`.list-item[data-finding-key="${r.key}"]`).click(); await page.waitForTimeout(500); };
const choose = async (s) => { await page.evaluate((x) => document.querySelector(`button[data-review-status="${x}"]`)?.click(), s); await page.waitForTimeout(250); };
const save = async () => { await page.evaluate(() => { const b = [...document.querySelectorAll(".review-panel button")].find((x) => /^Vista yfirferð$/.test((x.textContent || "").trim())); if (!b) throw new Error("save missing"); b.click(); }); };
const waitReviewStatus = async (id, status) => { await page.waitForFunction(({ id, status }) => { const r = [...document.querySelectorAll(".list-item[data-finding-key]")].find((x) => (x.querySelector(".li-id")?.textContent || "") === `#${id}`); return Boolean(r && (r.querySelector(".li-meta .badge")?.textContent || "").trim() === status); }, { id, status }, { timeout: 45000 }); await page.waitForTimeout(400); };
const clickMulti = async () => { await page.evaluate(() => { const b = [...document.querySelectorAll(".review-list-filter button")].find((x) => /Velja margar|Hætta fjölvali/.test(x.textContent || "")); b?.click(); }); await page.waitForTimeout(300); };
const toggle = async (id) => { const r = (await reviewRows()).find((x) => x.id === id); await page.locator(`.list-item[data-finding-key="${r.key}"]`).click({ modifiers: ["Control"] }); await page.waitForTimeout(200); };
const bulk = async (label) => { await page.evaluate((l) => { const b = [...document.querySelectorAll(".review-bulk-toolbar .bulk-action")].find((x) => (x.textContent || "").includes(l)); b?.click(); }, label); await page.waitForTimeout(400); await page.evaluate(() => { const b = [...document.querySelectorAll(".modal .btn.primary")].find((x) => /Framkvæma/.test(x.textContent || "")); b?.click(); }); await page.waitForFunction(() => Boolean(document.querySelector(".review-bulk-toolbar")?.hidden), undefined, { timeout: 60000 }); await page.waitForTimeout(800); };

await nav("Niðurstöður");
await page.waitForSelector("tr[data-finding-key]", { timeout: 30000 });

// Reset 33 and 35 to unreviewed through the ordinary single-finding path.
await nav("Teikningayfirfer");
await page.waitForSelector(".list-item[data-finding-key]", { timeout: 30000 });
await setReviewMode("all");
for (const id of [33, 35]) {
  await openReviewRow(id);
  await choose("unreviewed");
  await save();
  await waitReviewStatus(id, "Óyfirfarið");
}

// Results: the explicit "Óyfirfarið" filter shows both reset rows.
await nav("Niðurstöður");
await setResultStatusFilter("unreviewed");
const unfilteredBefore = await resultsRows();
log("results_unreviewed_before_single", { rows: unfilteredBefore });
if (!unfilteredBefore.some((r) => r.id === 33) || !unfilteredBefore.some((r) => r.id === 35)) throw new Error("reset rows missing from Óyfirfarið");

// Single reject 33 from Results; return and prove the filter hides it.
await page.locator('tr[data-finding-key="visual_finding:33"]').click();
await page.waitForTimeout(1200);
await setReviewMode("all");
await choose("rejected");
await save();
await waitReviewStatus(33, "Hafnað");
await nav("Niðurstöður");
await page.waitForTimeout(800);
const afterSingleUnreviewed = await resultsRows();
await setResultStatusFilter("");
const afterSingleAll = await resultsRows();
await setResultStatusFilter("rejected");
const afterSingleRejected = await resultsRows();
log("results_single_filters", {
  unreviewed: afterSingleUnreviewed,
  all_contains_33: afterSingleAll.find((r) => r.id === 33) ?? null,
  rejected_contains_33: afterSingleRejected.find((r) => r.id === 33) ?? null,
});
if (afterSingleUnreviewed.some((r) => r.id === 33)) throw new Error("single-rejected row still under Óyfirfarið");
if (!afterSingleAll.some((r) => r.id === 33 && r.status === "Hafnað")) throw new Error("single-rejected row missing from Allar");
if (!afterSingleRejected.some((r) => r.id === 33)) throw new Error("single-rejected row missing from Hafnað");

// Bulk reject 35 (and 37 reset first) from the Óyfirfarið filter.
await nav("Teikningayfirfer");
await page.waitForSelector(".list-item[data-finding-key]", { timeout: 30000 });
await setReviewMode("all");
await openReviewRow(37);
await choose("unreviewed");
await save();
await waitReviewStatus(37, "Óyfirfarið");
await nav("Niðurstöður");
await setResultStatusFilter("unreviewed");
const beforeBulk = await resultsRows();
await page.locator('tr[data-finding-key="visual_finding:35"]').click();
await page.waitForTimeout(1200);
await setReviewMode("all");
await clickMulti();
await toggle(35);
await toggle(37);
await bulk("Hafna");
await nav("Niðurstöður");
await page.waitForTimeout(800);
const afterBulkUnreviewed = await resultsRows();
await setResultStatusFilter("");
const afterBulkAll = await resultsRows();
await setResultStatusFilter("rejected");
const afterBulkRejected = await resultsRows();
log("results_bulk_filters", {
  before_unreviewed: beforeBulk,
  unreviewed: afterBulkUnreviewed,
  all_35: afterBulkAll.find((r) => r.id === 35) ?? null,
  all_37: afterBulkAll.find((r) => r.id === 37) ?? null,
  rejected_35: afterBulkRejected.find((r) => r.id === 35) ?? null,
  rejected_37: afterBulkRejected.find((r) => r.id === 37) ?? null,
});
for (const id of [35, 37]) {
  if (afterBulkUnreviewed.some((r) => r.id === id)) throw new Error(`bulk-rejected ${id} still under Óyfirfarið`);
  if (!afterBulkAll.some((r) => r.id === id && r.status === "Hafnað")) throw new Error(`bulk-rejected ${id} missing from Allar`);
  if (!afterBulkRejected.some((r) => r.id === id)) throw new Error(`bulk-rejected ${id} missing from Hafnað`);
}

writeFileSync(outPath, JSON.stringify(out, null, 2));
console.log(JSON.stringify(out, null, 2));
await browser.close();
