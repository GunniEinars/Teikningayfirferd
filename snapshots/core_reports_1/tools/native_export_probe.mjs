/**
 * CORE-REPORTS-1 native Tauri/WebView2 export probe.
 *
 * Exercises the existing Results report card through the actual debug source
 * app: management/detailed kinds, Verkís/default templates, all/confirmed
 * scopes, evidence on/off, the native Save As dialog (absolute path only inside
 * a disposable `core_reports_1` root), the saved-page status, the open action,
 * and the cancel path.
 *
 * The script does not modify production data. It refuses to run unless the
 * output directory contains `core_reports_1`.
 *
 * Prerequisites:
 *   - isolated debug app already running with CDP on 127.0.0.1:9334
 *   - `BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` point at the synthetic fixture
 *
 * Run:
 *   node snapshots/core_reports_1/tools/native_export_probe.mjs \
 *     --out C:/Users/goe/AppData/Local/Temp/kilo/core_reports_1/ui
 */

import { createRequire } from "node:module";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync, statSync } from "node:fs";
import { createHash } from "node:crypto";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const desktop = join(here, "..", "..", "..", "desktop");
const require = createRequire(import.meta.url);

function argValue(name, fallback) {
  const index = process.argv.indexOf(name);
  return index >= 0 && process.argv[index + 1] ? process.argv[index + 1] : fallback;
}

const outDir = resolve(argValue("--out", ""));
if (!/core_reports_1/i.test(outDir)) {
  throw new Error("refusing output outside a core_reports_1 disposable root");
}
mkdirSync(outDir, { recursive: true });
const endpoint = argValue("--endpoint", "http://127.0.0.1:9334");
const saveDialog = join(here, "save_as_dialog.ps1");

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

function sha256(path) {
  return createHash("sha256").update(readFileSync(path)).digest("hex");
}

function pdfFacts(path) {
  const script = [
    "import json,fitz,sys",
    `p=${JSON.stringify(path)}`,
    "d=fitz.open(p)",
    "t='\\n'.join(d[i].get_text() for i in range(d.page_count))",
    "print(json.dumps({'pages':d.page_count,'footers':all(f'Bls. {i+1} af {d.page_count}' in d[i].get_text() for i in range(d.page_count)),'icelandic':('Þessi skýrsla' in t or 'Skýrsla nr.' in t),'mojibake':any(x in t for x in ('Ã','Â','â€')),'findings_singular':('1 niðurstaða er' in t),'management':('Niðurstöður verkfræðilegs samanburðar' in t),'detailed':('Takmarkanir og fyrirvarar' in t),'evidence':('Heimild: C50' in t or 'Viðmið: C50' in t)},ensure_ascii=False))",
    "d.close()",
  ].join("\n");
  const raw = execFileSync("python", ["-X", "utf8", "-c", script], { encoding: "utf8" });
  return JSON.parse(raw.trim());
}

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

async function main() {
  const pw = resolvePlaywrightCore();
  if (!pw) throw new Error("playwright-core not available");
  const browser = await pw.chromium.connectOverCDP(endpoint);
  const pages = browser.contexts().flatMap((context) => context.pages());
  const page =
    pages.find((candidate) => candidate.url().includes("127.0.0.1:1420")) ?? pages[0];
  if (!page) throw new Error("no WebView2 page target");

  const result = {
    task: "CORE-REPORTS-1 native PDF export acceptance",
    environment:
      "actual Tauri/WebView2 debug source app, isolated BIM_APP_ROOT/BIM_ENGINE_DATA_ROOT, CDP + Windows UI Automation",
    out_dir: outDir,
    exports: [],
    cancel: null,
    open_action: null,
    diagnostics: { console: [], pageErrors: [], requestFailures: [] },
  };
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

  await page.waitForSelector(".nav-item", { timeout: 60000 });
  await page.getByRole("button", { name: "Niðurstöður", exact: true }).click();
  const card = page.locator(".card").filter({
    has: page.getByRole("heading", { name: "Yfirferðarskýrsla" }),
  });
  await card.waitFor({ timeout: 60000 });
  const selects = card.locator("select");
  const evidence = card.locator("input[type=checkbox]").last();

  async function configure({ scope, kind, template, includeEvidence }) {
    await selects.nth(0).selectOption(scope);
    await selects.nth(1).selectOption(kind);
    await selects.nth(2).selectOption(template);
    if (includeEvidence) {
      if (!(await evidence.isChecked())) await evidence.check();
    } else if (await evidence.isChecked()) {
      await evidence.uncheck();
    }
    await page.waitForTimeout(250);
    return {
      scope: await selects.nth(0).inputValue(),
      kind: await selects.nth(1).inputValue(),
      template: await selects.nth(2).inputValue(),
      include_evidence: await evidence.isChecked(),
    };
  }

  async function exportReport(spec) {
    const options = await configure(spec);
    const path = join(outDir, spec.filename);
    await card.getByRole("button", { name: "Búa til yfirferðarskýrslu" }).click();
    const dialog = execFileSync(
      "powershell",
      ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", saveDialog, "-Path", path],
      { encoding: "utf8" },
    ).trim();
    const deadline = Date.now() + 45000;
    let status = "";
    while (Date.now() < deadline) {
      await sleep(300);
      status = await card.innerText();
      if (status.includes(path) && /Fjöldi síðna:\s*\d+/.test(status)) break;
    }
    const pageMatch = status.match(/Fjöldi síðna:\s*(\d+)/);
    const entry = {
      filename: spec.filename,
      options,
      dialog,
      saved: existsSync(path),
      bytes: existsSync(path) ? statSync(path).size : 0,
      sha256: existsSync(path) ? sha256(path) : null,
      ui_page_count: pageMatch ? Number(pageMatch[1]) : null,
      ui_status: status.slice(-260),
      pdf: existsSync(path) ? pdfFacts(path) : null,
      ok: false,
    };
    const pdf = entry.pdf;
    entry.ok = Boolean(
      entry.saved &&
        pdf &&
        pdf.pages === entry.ui_page_count &&
        pdf.footers &&
        pdf.icelandic &&
        !pdf.mojibake &&
        (options.kind === "management" ? pdf.management : pdf.detailed) &&
        pdf.evidence === options.include_evidence,
    );
    result.exports.push(entry);
    return entry;
  }

  await exportReport({
    filename: "ui-management-final.pdf",
    scope: "all",
    kind: "management",
    template: "verkis",
    includeEvidence: true,
  });
  await exportReport({
    filename: "ui-detailed-final.pdf",
    scope: "all",
    kind: "detailed",
    template: "verkis",
    includeEvidence: true,
  });
  await exportReport({
    filename: "ui-confirmed-default-final.pdf",
    scope: "confirmed",
    kind: "management",
    template: "default",
    includeEvidence: false,
  });

  // Cancel path: open the dialog and dismiss it; no file may be written and the
  // UI must say the export was stopped.
  await card.getByRole("button", { name: "Búa til yfirferðarskýrslu" }).click();
  const cancelled = execFileSync(
    "powershell",
    ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", saveDialog, "-Cancel"],
    { encoding: "utf8" },
  ).trim();
  let cancelSeen = false;
  for (let index = 0; index < 16; index += 1) {
    await sleep(250);
    if ((await page.evaluate(() => document.body.innerText)).includes("Skýrslugerð var hætt")) {
      cancelSeen = true;
      break;
    }
  }
  result.cancel = { dialog: cancelled, notice: cancelSeen };

  // The open action must reach the operating system for the saved file.
  await card.getByRole("button", { name: "Opna skýrslu" }).click();
  await sleep(1500);
  const openWindows = execFileSync(
    "powershell",
    [
      "-NoProfile",
      "-Command",
      "$p = Get-Process msedge,AcroRd32,Acrobat -ErrorAction SilentlyContinue; $p | Where-Object { $_.MainWindowTitle } | Select-Object -ExpandProperty MainWindowTitle; exit 0",
    ],
    { encoding: "utf8" },
  )
    .trim()
    .split(/\r?\n/)
    .filter(Boolean);
  result.open_action = {
    clicked: true,
    viewer_title_seen: openWindows.some((title) =>
      title.includes("ui-confirmed-default-final.pdf"),
    ),
    titles: openWindows.map((title) => title.slice(0, 160)),
  };

  result.summary = {
    exports: result.exports.length,
    ok: result.exports.filter((entry) => entry.ok).length,
    cancel: result.cancel,
    open_action: result.open_action.viewer_title_seen,
    console_errors: result.diagnostics.console.length,
    page_errors: result.diagnostics.pageErrors.length,
    request_failures: result.diagnostics.requestFailures.length,
  };
  const out = join(outDir, "native-export.json");
  writeFileSync(out, JSON.stringify(result, null, 2), "utf8");
  console.log(JSON.stringify(result.summary, null, 2));
  console.log(out);
  await browser.close();
  process.exit(result.exports.every((entry) => entry.ok) && result.cancel.notice ? 0 : 1);
}

main().catch((error) => {
  console.error(error);
  process.exit(2);
});
