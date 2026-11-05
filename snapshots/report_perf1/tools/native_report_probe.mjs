/**
 * Native Tauri/WebView2 report-generation probe (isolated disposable app).
 *
 * Attaches only to the explicitly identified development app whose URL is
 * `http://tauri.localhost/`; it never touches a human browser session. It
 * records timings, counts, booleans and the output path inside the disposable
 * root. The native Save As dialog is driven by the companion PowerShell helper
 * (`installed_save_as.ps1`) so this script stays inside the WebView2 DOM.
 *
 * Usage:
 *   node native_report_probe.mjs --mode save --kind detailed --history \
 *     --target <disposable.pdf> --json-out <evidence.json>
 */

import { createRequire } from "node:module";
import { existsSync, statSync, writeFileSync } from "node:fs";

const require = createRequire(import.meta.url);

function arg(name, fallback) {
  const i = process.argv.indexOf(name);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}

function resolvePlaywrightCore() {
  const candidates = [
    process.env.KILO_PLAYWRIGHT_CORE,
    ...(process.env.LOCALAPPDATA
      ? [
          `${process.env.LOCALAPPDATA}\\Programs\\Antigravity\\resources\\app\\node_modules\\playwright-core`,
          `${process.env.LOCALAPPDATA}\\Programs\\Microsoft VS Code\\resources\\app\\node_modules\\playwright-core`,
        ]
      : []),
  ].filter(Boolean);
  for (const candidate of candidates) {
    try {
      if (existsSync(candidate)) return require(candidate);
    } catch {
      /* try the next candidate */
    }
  }
  throw new Error("playwright-core not found; set KILO_PLAYWRIGHT_CORE");
}

const endpoint = arg("--endpoint", "http://127.0.0.1:9334");
const mode = arg("--mode", "save");
const kind = arg("--kind", "detailed");
const template = arg("--template", "default");
const scope = arg("--scope", "all");
const history = process.argv.includes("--history");
const target = arg("--target", null);
const jsonOut = arg("--json-out", null);

const pw = resolvePlaywrightCore();
const browser = await pw.chromium.connectOverCDP(endpoint);
const pages = browser.contexts().flatMap((c) => c.pages());
const page = pages.find((p) => p.url().includes("tauri.localhost"));
if (!page) throw new Error("no http://tauri.localhost/ application target");
const title = await page.title();
if (!title.includes("Teikningayfirferð")) {
  throw new Error(`unexpected target title: ${title}`);
}

const report = { endpoint, url: page.url(), title, mode, kind, template, scope, history };
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));
page.on("console", (m) => {
  if (m.type() === "error") errors.push(m.text());
});

await page.getByText("Niðurstöður", { exact: true }).first().click();
await page.waitForTimeout(2500);

const card = page.locator("div.card", { hasText: "Yfirferðarskýrsla" }).first();
await card.waitFor({ state: "visible", timeout: 30000 });
const selects = card.locator("select.select");
const values = [];
for (let i = 0; i < (await selects.count()); i += 1) {
  values.push(await selects.nth(i).inputValue());
}
report.select_values_before = values;
await selects.nth(0).selectOption(scope);
await selects.nth(1).selectOption(kind);
await selects.nth(2).selectOption(template);

const labels = card.locator("label.row");
const checkboxes = [];
for (let i = 0; i < (await labels.count()); i += 1) {
  checkboxes.push({
    text: (await labels.nth(i).innerText()).trim(),
    checked: await labels.nth(i).locator("input").isChecked(),
  });
}
report.checkboxes_before = checkboxes;
const historyLabel = card
  .locator("label.row", { hasText: "Söguskrá yfirferðar" })
  .first();
if ((await historyLabel.locator("input").isChecked()) !== history) {
  await historyLabel.click();
}
report.history_checked = await historyLabel.locator("input").isChecked();

const generate = card.getByRole("button", {
  name: /Búa til yfirferðarskýrslu|Bý til skýrslu/,
});
await page.evaluate(() => {
  window.__reportPerf = { tick: 0, maxGap: 0, start: performance.now(), last: performance.now() };
  window.__reportPerfTimer = setInterval(() => {
    const now = performance.now();
    const gap = now - window.__reportPerf.last;
    window.__reportPerf.last = now;
    window.__reportPerf.tick += 1;
    if (gap > window.__reportPerf.maxGap) window.__reportPerf.maxGap = gap;
  }, 50);
});

const t0 = Date.now();
await generate.click();
report.click_to_busy_ms = null;
report.busy_label = null;
const busyDeadline = Date.now() + 5000;
while (Date.now() < busyDeadline) {
  const label = (await generate.innerText().catch(() => "")).trim();
  if (label.includes("Bý til skýrslu")) {
    report.busy_label = label;
    report.click_to_busy_ms = Date.now() - t0;
    break;
  }
  await page.waitForTimeout(25);
}

const expected =
  mode === "cancel"
    ? "Skýrslugerð var hætt; engin skrá var búin til."
    : "Skýrsla vistuð:";
const deadline = Date.now() + 180000;
let settled = false;
while (Date.now() < deadline) {
  const text = await page.locator("body").innerText();
  const label = (await generate.innerText().catch(() => "")).trim();
  if (text.includes(expected) && !label.includes("Bý til skýrslu")) {
    settled = true;
    break;
  }
  await page.waitForTimeout(100);
}
report.click_to_settled_ms = Date.now() - t0;
report.settled_text_present = settled;
report.timer = await page.evaluate(() => {
  clearInterval(window.__reportPerfTimer);
  return {
    tick: window.__reportPerf.tick,
    max_gap_ms: window.__reportPerf.maxGap,
    elapsed_ms: performance.now() - window.__reportPerf.start,
  };
});

const body = await page.locator("body").innerText();
report.success_toast_present = body.includes("Skýrsla vistuð:");
report.cancel_toast_present = body.includes(
  "Skýrslugerð var hætt; engin skrá var búin til.",
);
const pageMatch = body.match(/Fjöldi síðna:\s*(\d+)/);
report.reported_page_count =
  mode === "save" && pageMatch ? Number(pageMatch[1]) : null;
report.generate_label_after = (await generate.innerText().catch(() => "")).trim();
report.console_errors = errors;

if (target && existsSync(target)) {
  const st = statSync(target);
  report.output = {
    bytes: st.size,
    birth_ms: st.birthtimeMs,
    modified_ms: st.mtimeMs,
    write_window_ms: Math.round(st.mtimeMs - st.birthtimeMs),
  };
} else if (target) {
  report.output = { exists: false };
}

await browser.close();
const text = JSON.stringify(report, null, 2);
console.log(text);
if (jsonOut) writeFileSync(jsonOut, text, "utf-8");
