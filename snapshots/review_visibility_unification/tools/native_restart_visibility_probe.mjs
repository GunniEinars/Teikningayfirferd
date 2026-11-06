/**
 * RESTART + PROJECT-ISOLATION verification for the review visibility fixture.
 * Launch the isolated app again after the main probe, then run:
 *   node snapshots/review_visibility_unification/tools/native_restart_visibility_probe.mjs \
 *     --out snapshots/review_visibility_unification/native-restart.json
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
const outPath = argValue("--out", join(here, "..", "native-restart.json"));
const browser = await pw.chromium.connectOverCDP(endpoint);
const page = browser.contexts().flatMap((c) => c.pages()).find((p) => p.url().includes("1420") || p.url().includes("tauri.localhost"));
if (!page) throw new Error("no target");
const out = { target: { url: page.url(), title: await page.title() }, steps: [] };
const log = (n, d) => { out.steps.push({ name: n, ...d }); console.error(n); };
const mode = () => page.evaluate(() => document.querySelector("#review-list-mode")?.value ?? null);
const rows = () => page.evaluate(() => [...document.querySelectorAll(".list-item[data-finding-key]")].map((r) => ({
  key: r.dataset.findingKey,
  id: Number(r.querySelector(".li-id")?.textContent?.replace("#", "")),
  status: (r.querySelector(".li-meta .badge")?.textContent ?? "").trim(),
  active: r.classList.contains("active"),
})));
const nav = async (label) => { await page.evaluate((w) => { const b = [...document.querySelectorAll(".nav-item")].find((e) => (e.textContent || "").includes(w)); if (b) b.click(); }, label); await page.waitForTimeout(500); };
const selectProject = async (name) => {
  await page.evaluate((wanted) => { const s = document.querySelector(".topbar select"); const o = [...s.options].find((c) => (c.textContent || "").includes(wanted)); if (!s || !o) throw new Error("project missing"); s.value = o.value; s.dispatchEvent(new Event("change", { bubbles: true })); }, name);
  await page.waitForFunction((wanted) => { const s = document.querySelector(".topbar select"); const o = s?.selectedOptions?.[0]; return Boolean(o && (o.textContent || "").includes(wanted)); }, name, { timeout: 60000 });
  await page.waitForTimeout(2500);
};
const setMode = async (v) => { await page.evaluate((x) => { const s = document.querySelector("#review-list-mode"); s.value = x; s.dispatchEvent(new Event("change", { bubbles: true })); }, v); await page.waitForTimeout(500); };

await nav("Niðurstöður");
await selectProject("CORE-RESULTS-9 A");
await nav("Teikningayfirfer");
await page.waitForSelector(".list-item[data-finding-key]", { timeout: 30000 });
const active = await rows();
log("restart_default_active", { mode: await mode(), count: active.length, rejected_present: active.filter((r) => r.status === "Hafnað").map((r) => r.id) });
if (active.length !== 32) throw new Error(`default active expected 32, saw ${active.length}`);
if (active.some((r) => r.status === "Hafnað")) throw new Error("rejected row visible in default active view");

await setMode("all");
const all = await rows();
log("restart_all", {
  mode: await mode(), count: all.length,
  statuses: all.reduce((a, r) => { a[r.status] = (a[r.status] || 0) + 1; return a; }, {}),
  rejected: all.filter((r) => r.status === "Hafnað").map((r) => r.id).sort((a, b) => a - b),
  accepted: all.filter((r) => r.status === "Samþykkt").map((r) => r.id).sort((a, b) => a - b),
});
if (all.length !== 38) throw new Error(`Allar expected 38, saw ${all.length}`);
const expectedRejected = [2, 4, 18, 20, 30, 32];
const seenRejected = all.filter((r) => r.status === "Hafnað").map((r) => r.id).sort((a, b) => a - b);
if (JSON.stringify(seenRejected) !== JSON.stringify(expectedRejected)) throw new Error(`rejected ids mismatch: ${seenRejected}`);

await setMode("rejected");
const rejected = await rows();
log("restart_rejected", { mode: await mode(), count: rejected.length, ids: rejected.map((r) => r.id).sort((a, b) => a - b) });
if (rejected.length !== 6) throw new Error(`Hafnað expected 6, saw ${rejected.length}`);

// Project isolation: project B has one independent finding and no A statuses.
await nav("Niðurstöður");
await selectProject("CORE-RESULTS-9 B");
await nav("Teikningayfirfer");
await page.waitForSelector(".list-item[data-finding-key]", { timeout: 30000 });
await setMode("all");
const projectB = await rows();
log("project_b", { mode: await mode(), count: projectB.length, ids: projectB.map((r) => r.id), statuses: projectB.map((r) => r.status) });
if (projectB.length !== 1) throw new Error(`project B expected 1 finding, saw ${projectB.length}`);

// Return to A and prove the persisted A state is still intact.
await nav("Niðurstöður");
await selectProject("CORE-RESULTS-9 A");
await nav("Teikningayfirfer");
await page.waitForSelector(".list-item[data-finding-key]", { timeout: 30000 });
await setMode("all");
const backA = await rows();
log("project_a_return", { mode: await mode(), count: backA.length, rejected: backA.filter((r) => r.status === "Hafnað").map((r) => r.id).sort((a, b) => a - b) });
if (backA.length !== 38) throw new Error(`returned A expected 38, saw ${backA.length}`);
if (JSON.stringify(backA.filter((r) => r.status === "Hafnað").map((r) => r.id).sort((a, b) => a - b)) !== JSON.stringify(expectedRejected)) throw new Error("A rejected set changed after project switch");

writeFileSync(outPath, JSON.stringify(out, null, 2));
console.log(JSON.stringify(out, null, 2));
await browser.close();
