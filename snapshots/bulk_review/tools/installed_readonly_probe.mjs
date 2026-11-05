/**
 * Read-only installed 0.9.3 acceptance for the bulk-review UI.
 *
 * It attaches only to the installed application WebView2 page
 * (`http://tauri.localhost/`) through an explicitly isolated WebView2 profile.
 * It selects a project, opens the normal finding view, enters multi-select,
 * opens the confirmation and cancels. It performs NO review write, so MAIN
 * project data is not modified.
 */

import { createRequire } from "node:module";
import { writeFileSync, existsSync, mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const desktop = join(here, "..", "..", "..", "desktop");
const require = createRequire(import.meta.url);
function argValue(name, fallback) {
  const index = process.argv.indexOf(name);
  return index >= 0 && process.argv[index + 1] ? process.argv[index + 1] : fallback;
}
const outPath = argValue("--out", join(here, "..", "installed-ui-readonly.json"));
const shotDir = argValue("--screenshots", join(here, "..", "screenshots"));
const endpoint = argValue("--endpoint", "http://127.0.0.1:9336");
const projectId = argValue("--project-id", "");
if (!projectId) {
  throw new Error(
    "usage: installed_readonly_probe.mjs --project-id <explicit-installed-project-id>",
  );
}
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
  task: "BULK-REVIEW installed 0.9.3 read-only UI acceptance",
  environment: "installed release app, isolated WebView2 profile, remote debugging",
  target: null,
  isolation: {
    webview2_user_data: argValue(
      "--webview2-user-data",
      process.env.WEBVIEW2_USER_DATA_FOLDER ?? null,
    ),
    project_id: projectId,
    writes_performed: false,
  },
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
  const page = pages.find((candidate) => candidate.url().includes("tauri.localhost"));
  if (!page) throw new Error("no installed application target");
  result.target = { url: page.url(), title: await page.title() };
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
        selected: row.classList.contains("multi-selected"),
      })),
    );
  const selected = async () => (await rows()).filter((row) => row.selected).map((row) => row.key);
  const statusMap = async () => Object.fromEntries((await rows()).map((row) => [row.key, row.status]));
  const toolbarVisible = () =>
    page.evaluate(() => {
      const toolbar = document.querySelector(".review-bulk-toolbar");
      return Boolean(toolbar && !toolbar.hidden);
    });

  try {
    await page.selectOption(".topbar select", projectId);
    await page.waitForTimeout(1500);
    await navTo("Teikningayfirferð");
    await page.waitForSelector(".list-item[data-finding-key]", { timeout: 60000 });
    await page.waitForTimeout(500);
    const before = await rows();
    pass("installed_workspace", {
      findings_visible: before.length,
      project_selected: await page.evaluate(
        () => document.querySelector(".topbar select")?.value ?? null,
      ),
      review_view: await page.evaluate(
        () => document.querySelector("#review-list-mode")?.value ?? null,
      ),
    });
    if (before.length < 1) throw new Error("installed project has no review findings");
  } catch (error) {
    fail("installed_workspace", error);
  }

  try {
    const before = await rows();
    const target = before[Math.min(1, before.length - 1)];
    await page.locator(`.list-item[data-finding-key="${target.key}"]`).click();
    await page.waitForTimeout(1200);
    const active = await page.evaluate(
      () =>
        document.querySelector(".list-item[data-finding-key].active")?.dataset
          .findingKey ?? null,
    );
    const detail = await page.isVisible(".review-panel");
    const panes = await page.evaluate(
      () => document.querySelectorAll(".drawing-pane .pdf-viewer").length,
    );
    pass("installed_single_click", {
      clicked: target.key,
      active,
      detail_panel: detail,
      pdf_panes: panes,
      selection: (await selected()).length,
    });
    if (active !== target.key) throw new Error("single click did not activate the finding");
    if (!detail) throw new Error("single-finding detail panel is not visible");
  } catch (error) {
    fail("installed_single_click", error);
  }

  try {
    const activeBefore = await page.evaluate(
      () =>
        document.querySelector(".list-item[data-finding-key].active")?.dataset
          .findingKey ?? null,
    );
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".review-list-filter button")].find(
        (candidate) => /Velja margar/.test(candidate.textContent || ""),
      );
      if (!button) throw new Error("Velja margar is missing in the installed UI");
      button.click();
    });
    await page.waitForTimeout(300);
    const keys = (await rows()).map((row) => row.key);
    const group = keys.slice(0, Math.min(3, keys.length));
    for (const key of group) {
      await page.locator(`.list-item[data-finding-key="${key}"]`).click({ modifiers: ["Control"] });
      await page.waitForTimeout(80);
    }
    const selectedBefore = await selected();
    const statusesBefore = await statusMap();
    const checkboxes = await page.evaluate(
      () => document.querySelectorAll(".list-item .multi-check").length,
    );
    await page.screenshot({ path: join(shotDir, "06-installed-multiselect.png") });
    pass("installed_multi_select", {
      selector_label: await page.evaluate(() => {
        const button = [...document.querySelectorAll(".review-list-filter button")].find(
          (candidate) => /Velja margar|Hætta fjölvali/.test(candidate.textContent || ""),
        );
        return button?.textContent?.trim() ?? null;
      }),
      checkboxes,
      group,
      selected: selectedBefore,
      active_before: activeBefore,
      active_after: await page.evaluate(
        () =>
          document.querySelector(".list-item[data-finding-key].active")?.dataset
            .findingKey ?? null,
      ),
      toolbar_visible: await toolbarVisible(),
    });
    if (!(await toolbarVisible())) throw new Error("bulk toolbar is missing in the installed UI");
    if (selectedBefore.length !== group.length) throw new Error("installed selection count mismatch");
    if (checkboxes !== keys.length) throw new Error("installed checkbox count mismatch");

    // Open the real confirmation and cancel. This is a read-only journey.
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".bulk-actions button")].find(
        (candidate) => (candidate.textContent || "").trim().startsWith("Hafna"),
      );
      if (!button) throw new Error("bulk reject action is missing in the installed UI");
      button.click();
    });
    await page.waitForSelector(".modal", { timeout: 15000 });
    const modal = await page.evaluate(() => ({
      text: document.querySelector(".modal")?.textContent?.slice(0, 1200) ?? "",
      groups: [...document.querySelectorAll(".bulk-confirm-group")].map((group) => ({
        heading: group.querySelector("h4")?.textContent ?? "",
        rows: group.querySelectorAll(".bulk-confirm-row").length,
      })),
      confirmDisabled: [...document.querySelectorAll(".modal-foot button")].find((button) =>
        (button.textContent || "").includes("Framkvæma"),
      )?.disabled,
    }));
    await page.screenshot({ path: join(shotDir, "07-installed-confirm.png") });
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".modal-foot button")].find((candidate) =>
        (candidate.textContent || "").includes("Hætta við"),
      );
      button?.click();
    });
    await page.waitForFunction(() => !document.querySelector(".modal"), undefined, {
      timeout: 15000,
    });
    await page.waitForTimeout(400);
    const statusesAfter = await statusMap();
    const unchanged = Object.keys(statusesBefore).every(
      (key) => statusesBefore[key] === statusesAfter[key],
    );
    pass("installed_confirm_cancel", {
      modal_text_has_action: /Hafna/.test(modal.text),
      groups: modal.groups,
      confirm_disabled: modal.confirmDisabled,
      statuses_unchanged: unchanged,
      mode_still_active: await toolbarVisible(),
    });
    if (!unchanged) throw new Error("installed cancel changed a review status");
    if (modal.confirmDisabled) throw new Error("installed confirm was unexpectedly disabled");
  } catch (error) {
    fail("installed_confirm_cancel", error);
  }

  try {
    await page.evaluate(() => {
      const button = [...document.querySelectorAll(".review-list-filter button")].find(
        (candidate) => /Hætta fjölvali/.test(candidate.textContent || ""),
      );
      button?.click();
    });
    await page.waitForTimeout(300);
    pass("installed_exit", {
      toolbar_visible: await toolbarVisible(),
      selected: (await selected()).length,
    });
  } catch (error) {
    fail("installed_exit", error);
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
