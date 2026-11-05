/**
 * Post-restart persistence check for the BULK-REVIEW native acceptance.
 *
 * It attaches to the same isolated app after a full process restart, reads the
 * persisted statuses from the UI, verifies multi-select is off by default, and
 * exercises the unchanged single-finding decision + save path once.
 */

import { createRequire } from "node:module";
import { writeFileSync, existsSync, mkdirSync } from "node:fs";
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
const outPath = argValue("--out", join(here, "..", "native-restart.json"));
const shotDir = argValue("--screenshots", join(here, "..", "screenshots"));
const endpoint = argValue("--endpoint", "http://127.0.0.1:9335");
mkdirSync(shotDir, { recursive: true });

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
  task: "BULK-REVIEW restart persistence",
  environment: "actual Tauri/WebView2 source development app after full restart",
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

  const rows = () =>
    page.evaluate(() =>
      [...document.querySelectorAll(".list-item[data-finding-key]")].map((row) => ({
        key: row.dataset.findingKey,
        status: row.querySelector(".li-meta .badge")?.textContent?.trim() ?? "",
        active: row.classList.contains("active"),
      })),
    );
  const byKey = async () =>
    Object.fromEntries((await rows()).map((row) => [row.key, row]));

  try {
    await navTo("Niðurstöður");
    await page.waitForTimeout(800);
    await navTo("Teikningayfirferð");
    await page.waitForSelector(".list-item[data-finding-key]", { timeout: 60000 });
    // The restart restores the normal "Virkar" filter, so rejected rows are
    // intentionally absent until the reviewer chooses "Allar".
    await page.selectOption("#review-list-mode", "all");
    await page.waitForFunction(
      () => document.querySelectorAll(".list-item[data-finding-key]").length === 38,
      undefined,
      { timeout: 60000 },
    );
    await page.waitForTimeout(600);
    const map = await byKey();
    const expected = {
      "visual_finding:1": "Leyst",
      "visual_finding:2": "Leyst",
      "visual_finding:3": "Leyst",
      "visual_finding:5": "Hafnað",
      "visual_finding:10": "Hafnað",
      "visual_finding:13": "Hafnað",
      "visual_finding:14": "Hafnað",
      "visual_finding:4": "Óyfirfarið",
    };
    const mismatches = Object.entries(expected).filter(
      ([key, status]) => map[key]?.status !== status,
    );
    const toolbarHidden = await page.evaluate(() => {
      const toolbar = document.querySelector(".review-bulk-toolbar");
      return !toolbar || toolbar.hidden;
    });
    const checkboxes = await page.evaluate(
      () => document.querySelectorAll(".list-item .multi-check").length,
    );
    pass("restart_status_persistence", {
      statuses: Object.fromEntries(Object.keys(expected).map((key) => [key, map[key]?.status])),
      mismatches,
      multi_mode_off: toolbarHidden && checkboxes === 0,
      rows: Object.keys(map).length,
    });
    if (mismatches.length) throw new Error(`status mismatches: ${JSON.stringify(mismatches)}`);
    if (!toolbarHidden || checkboxes !== 0) {
      throw new Error("multi-select did not reset on restart");
    }
    await page.screenshot({ path: join(shotDir, "05-restart-persisted.png") });
  } catch (error) {
    fail("restart_status_persistence", error);
  }

  // The unchanged single-finding decision + explicit save path.
  try {
    const target = "visual_finding:16";
    await page.locator(`.list-item[data-finding-key="${target}"]`).click();
    await page.waitForSelector(".review-panel [data-review-status]", { timeout: 20000 });
    const before = (await byKey())[target]?.status;
    await page.click('.review-panel [data-review-status="deferred"]');
    await page.waitForTimeout(150);
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".review-panel button")].find(
        (candidate) => (candidate.textContent || "").trim() === "Vista yfirferð",
      );
      if (!button) throw new Error("single-finding save button not found");
      button.click();
    });
    await page.waitForFunction(
      () => {
        const row = document.querySelector(
          '.list-item[data-finding-key="visual_finding:16"]',
        );
        return Boolean(row && (row.textContent || "").includes("Frestað"));
      },
      undefined,
      { timeout: 30000 },
    );
    await page.waitForTimeout(700);
    const after = (await byKey())[target]?.status;
    pass("single_finding_save", {
      finding: target,
      before,
      after,
      panel_visible: await page.isVisible(".review-panel"),
      pdf_panes: await page.evaluate(
        () => document.querySelectorAll(".drawing-pane .pdf-viewer").length,
      ),
    });
    if (after !== "Frestað") throw new Error(`single save status=${after}`);
  } catch (error) {
    fail("single_finding_save", error);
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
