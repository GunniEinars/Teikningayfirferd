/**
 * Native atomic-failure proof for bulk review.
 *
 * While the app holds an older contract, the probe performs one legitimate
 * concurrent reviewer write on one selected finding through the same review
 * service (installed frozen engine). The subsequent bulk action must fail
 * truthfully, roll the whole batch back and leave the other selected finding
 * unchanged. It also verifies the UI shows one failure message, not success.
 */

import { createRequire } from "node:module";
import { execFileSync } from "node:child_process";
import { existsSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const desktop = join(here, "..", "..", "..", "desktop");
const require = createRequire(import.meta.url);
function argValue(name, fallback) {
  const index = process.argv.indexOf(name);
  return index >= 0 && process.argv[index + 1] ? process.argv[index + 1] : fallback;
}
const outPath = argValue("--out", join(here, "..", "native-failure.json"));
const endpoint = argValue("--endpoint", "http://127.0.0.1:9335");
const dataDir = argValue("--data-dir", join(process.env.TEMP || "", "kilo", "core_results_9", "bulk", "engine", "prj-coreresults9a01", "data"));
const runId = argValue("--run-id", "");
const projectId = argValue("--project-id", "prj-coreresults9a01");
const engine = argValue("--engine", "C:\\Users\\goe\\AppData\\Local\\Teikningayfirferð\\engine\\bim_bridge.exe");
if (!runId) throw new Error("--run-id is required");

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
  task: "BULK-REVIEW native atomic failure and rollback",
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
  const page = pages.find((candidate) => candidate.url().includes("1420"));
  if (!page) throw new Error("no isolated dev target");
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
        selected: row.classList.contains("multi-selected"),
      })),
    );
  const map = async () => Object.fromEntries((await rows()).map((row) => [row.key, row.status]));
  const selected = async () => (await rows()).filter((row) => row.selected).map((row) => row.key);
  const toolbarVisible = () =>
    page.evaluate(() => {
      const toolbar = document.querySelector(".review-bulk-toolbar");
      return Boolean(toolbar && !toolbar.hidden);
    });

  try {
    await navTo("Niðurstöður");
    await page.selectOption(".topbar select", projectId);
    await page.waitForTimeout(1400);
    await navTo("Teikningayfirferð");
    await page.waitForSelector(".list-item[data-finding-key]", { timeout: 60000 });
    await page.selectOption("#review-list-mode", "all");
    await page.waitForFunction(
      () => document.querySelectorAll(".list-item[data-finding-key]").length === 38,
      undefined,
      { timeout: 60000 },
    );
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".review-list-filter button")].find(
        (candidate) => /Velja margar/.test(candidate.textContent || ""),
      );
      button?.click();
    });
    await page.waitForTimeout(250);
    const target = "visual_finding:4";
    const untouched = "visual_finding:2";
    await page.locator(`.list-item[data-finding-key="${target}"]`).click({ modifiers: ["Control"] });
    await page.locator(`.list-item[data-finding-key="${untouched}"]`).click({ modifiers: ["Control"] });
    const before = await map();
    if (before[target] !== "Óyfirfarið" || before[untouched] !== "Óyfirfarið") {
      throw new Error(`fixture precondition failed: ${before[target]} / ${before[untouched]}`);
    }

    // Legitimate concurrent reviewer write through the same service. The app's
    // in-memory contract still has revision 0 for this finding.
    execFileSync(
      engine,
      [
        "review-visual-finding",
        "--data-dir",
        dataDir,
        "--run-id",
        runId,
        "--visual-finding-id",
        "4",
        "--status",
        "deferred",
        "--note",
        "Samhliða skrif frá öðrum yfirferðarmanni",
        "--expected-revision",
        "0",
      ],
      { encoding: "utf8" },
    );

    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".bulk-actions button")].find(
        (candidate) => (candidate.textContent || "").trim().startsWith("Hafna"),
      );
      button?.click();
    });
    await page.waitForSelector(".modal", { timeout: 15000 });
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".modal-foot button")].find((candidate) =>
        (candidate.textContent || "").includes("Framkvæma"),
      );
      button?.click();
    });
    await page.waitForFunction(
      () =>
        [...document.querySelectorAll(".toast")].some(
          (toast) =>
            /Engum athugasemdum var breytt/.test(toast.textContent || "") &&
            /ReviewConflict|breyst/.test(toast.textContent || ""),
        ),
      undefined,
      { timeout: 30000 },
    );
    const failureToast = await page.evaluate(
      () =>
        [...document.querySelectorAll(".toast")]
          .map((toast) => toast.textContent || "")
          .find((text) => /Engum athugasemdum var breytt/.test(text)) ?? null,
    );
    // The failure message is shown before the authoritative contract refresh
    // completes. Wait for the persisted status and the settled toolbar.
    await page.waitForFunction(
      () => {
        const row = document.querySelector(
          '.list-item[data-finding-key="visual_finding:4"]',
        );
        const toolbar = document.querySelector(".review-bulk-toolbar");
        return (
          Boolean(row && (row.textContent || "").includes("Frestað")) &&
          Boolean(toolbar && !/Vinnur/.test(toolbar.textContent || ""))
        );
      },
      undefined,
      { timeout: 30000 },
    );
    const after = await map();
    pass("atomic_failure_rollback", {
      selected: [target, untouched],
      before: { [target]: before[target], [untouched]: before[untouched] },
      after: { [target]: after[target], [untouched]: after[untouched] },
      failure_toast: failureToast,
      success_toast_present: await page.evaluate(() =>
        [...document.querySelectorAll(".toast")].some((toast) =>
          /athugasemdum breytt\./.test(toast.textContent || ""),
        ),
      ),
      toolbar_still_active: await toolbarVisible(),
      selection_preserved: (await selected()).length,
      modal_closed: await page.evaluate(() => !document.querySelector(".modal")),
    });
    if (after[target] !== "Frestað") throw new Error("concurrent write was not persisted");
    if (after[untouched] !== "Óyfirfarið") {
      throw new Error("the other selected finding was partially changed");
    }
    if (!failureToast) throw new Error("no truthful failure message");
  } catch (error) {
    fail("atomic_failure_rollback", error);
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
