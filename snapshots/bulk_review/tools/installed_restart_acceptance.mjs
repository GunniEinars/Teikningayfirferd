/**
 * Installed 0.9.3 restart / persistence / report / assistant acceptance.
 *
 * Runs against the same isolated fixture after a full process restart. It
 * verifies persisted bulk decisions, two-sided evidence, the unchanged
 * single-finding workflow, the management and detailed reports through the
 * installed UI (native Save As), and the deterministic review-status assistant.
 */

import { createRequire } from "node:module";
import { execFileSync, spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, statSync, unlinkSync, writeFileSync } from "node:fs";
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
const appPid = argValue("--app-pid", "");
const dbPath = argValue("--db", join(fixtureRoot, "engine", projectId, "data", "bim_review.sqlite3"));
const outPath = argValue("--out", join(here, "..", "installed-restart.json"));
const preRestartPath = argValue("--pre-restart-snapshot", "");
const snapshotScript = join(here, "db_snapshot.py");
const verifyScript = join(here, "verify_reports.py");
const saveDialog = join(here, "installed_save_as.ps1");
const reportsDir = join(fixtureRoot, "reports");
if (!fixtureRoot) throw new Error("--fixture-root is required");
if (!runId) throw new Error("--run-id is required");
if (!appPid) throw new Error("--app-pid is required");
mkdirSync(reportsDir, { recursive: true });
if (!existsSync(dbPath)) throw new Error(`database missing: ${dbPath}`);

const result = {
  task: "BULK-REVIEW installed 0.9.3 restart, persistence, reports and assistant acceptance",
  environment:
    "installed 0.9.3 Tauri/WebView2 app after full process restart, isolated roots, real UI + SQLite verification",
  fixture_root: fixtureRoot,
  project_id: projectId,
  run_id: runId,
  database: dbPath,
  journeys: {},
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

function changedIds(before, after) {
  const a = byId(before);
  const b = byId(after);
  return Object.keys(b).filter((id) => {
    const x = a[id];
    const y = b[id];
    return (
      x.review_status !== y.review_status ||
      x.review_revision !== y.review_revision ||
      (x.review_note ?? null) !== (y.review_note ?? null)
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

const STATUS_LABELS = {
  unreviewed: "Óyfirfarið",
  accepted: "Samþykkt",
  rejected: "Hafnað",
  deferred: "Frestað",
  resolved: "Leyst",
  open: "Opin",
};

function runSaveDialog(path, cancel = false) {
  return new Promise((resolveDialog) => {
    const args = [
      "-NoProfile",
      "-ExecutionPolicy",
      "Bypass",
      "-File",
      saveDialog,
      "-ProcessId",
      appPid,
      "-GuardMarker",
      "bulk_installed",
    ];
    if (cancel) args.push("-Cancel");
    else args.push("-Path", path);
    const child = spawn("powershell", args, { windowsHide: true });
    let out = "";
    let err = "";
    child.stdout.on("data", (data) => (out += data));
    child.stderr.on("data", (data) => (err += data));
    child.on("close", (code) =>
      resolveDialog({ code, out: out.trim(), err: err.trim() }),
    );
  });
}

function sha256(path) {
  return createHash("sha256").update(readFileSync(path)).digest("hex");
}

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

  const navTo = async (label) => {
    await page.evaluate((wanted) => {
      const button = [...document.querySelectorAll(".nav-item")].find((element) =>
        (element.textContent || "").trim().includes(wanted),
      );
      if (!button) throw new Error(`navigation target missing: ${wanted}`);
      button.click();
    }, label);
    await page.waitForTimeout(500);
  };
  const rows = () =>
    page.evaluate(() =>
      [...document.querySelectorAll(".list-item[data-finding-key]")].map((row) => ({
        key: row.dataset.findingKey,
        id: Number((row.dataset.findingKey || "").split(":")[1] || 0),
        status: row.querySelector(".li-meta .badge")?.textContent?.trim() ?? "",
        active: row.classList.contains("active"),
        selected: row.classList.contains("multi-selected"),
      })),
    );
  const statusMap = async () =>
    Object.fromEntries((await rows()).map((row) => [row.key, row.status]));
  const configureList = async () => {
    await navTo("Teikningayfirferð");
    await page.waitForSelector(".list-item[data-finding-key]", { timeout: 60000 });
    await page.selectOption("#review-list-mode", "all");
    await page.waitForFunction(
      () => document.querySelectorAll(".list-item[data-finding-key]").length === 38,
      undefined,
      { timeout: 60000 },
    );
    await page.waitForTimeout(500);
  };
  const waitActive = async (id) => {
    await page.waitForFunction(
      (key) =>
        document.querySelector(".list-item[data-finding-key].active")?.dataset
          .findingKey === key,
      `visual_finding:${id}`,
      { timeout: 30000 },
    );
  };
  const waitPdfEvidence = async () => {
    await page.waitForFunction(
      () => {
        const panes = [...document.querySelectorAll(".drawing-pane")];
        return (
          panes.length >= 2 &&
          panes.every(
            (pane) =>
              pane.querySelector(".pdf-viewer canvas") &&
              pane.querySelectorAll(".evidence-marker, .evidence-box").length > 0,
          )
        );
      },
      undefined,
      { timeout: 60000 },
    );
  };
  const assistantCard = () =>
    page.evaluate(() => {
      const card = [...document.querySelectorAll(".card")].find((element) =>
        (element.querySelector("h2")?.textContent || "").includes(
          "Spyrja um yfirferðina",
        ),
      );
      return card?.innerText?.slice(0, 2500) ?? null;
    });
  const askAssistant = async (question, expectedPattern) => {
    await page.evaluate((wanted) => {
      const card = [...document.querySelectorAll(".card")].find((element) =>
        (element.querySelector("h2")?.textContent || "").includes(
          "Spyrja um yfirferðina",
        ),
      );
      const input = card?.querySelector("input.input");
      if (!input) throw new Error("assistant input missing");
      input.value = wanted;
      input.dispatchEvent(new Event("input", { bubbles: true }));
      const button = [...card.querySelectorAll("button")].find((candidate) =>
        (candidate.textContent || "").trim() === "Spyrja",
      );
      if (!button) throw new Error("assistant ask button missing");
      button.click();
    }, question);
    await page.waitForFunction(
      (pattern) => {
        const card = [...document.querySelectorAll(".card")].find((element) =>
          (element.querySelector("h2")?.textContent || "").includes(
            "Spyrja um yfirferðina",
          ),
        );
        const answer = card?.querySelector(".callout.info");
        const text = answer?.innerText || "";
        return new RegExp(pattern, "i").test(text);
      },
      expectedPattern,
      { timeout: 120000 },
    );
    return page.evaluate(() => {
      const card = [...document.querySelectorAll(".card")].find((element) =>
        (element.querySelector("h2")?.textContent || "").includes(
          "Spyrja um yfirferðina",
        ),
      );
      return card?.querySelector(".callout.info")?.innerText?.trim() ?? null;
    });
  };
  const reportCard = () =>
    page.evaluate(() => {
      const card = [...document.querySelectorAll(".card")].find((element) =>
        (element.querySelector("h2")?.textContent || "").includes(
          "Yfirferðarskýrsla",
        ),
      );
      if (!card) return null;
      return {
        text: card.innerText.slice(0, 1200),
        selects: [...card.querySelectorAll("select")].map((select) => ({
          value: select.value,
          options: [...select.options].map((option) => option.value),
        })),
        buttons: [...card.querySelectorAll("button")].map((button) =>
          (button.textContent || "").trim(),
        ),
      };
    });
  const setReport = async (kind) => {
    await page.evaluate((wantedKind) => {
      const card = [...document.querySelectorAll(".card")].find((element) =>
        (element.querySelector("h2")?.textContent || "").includes(
          "Yfirferðarskýrsla",
        ),
      );
      if (!card) throw new Error("report card missing");
      const selects = [...card.querySelectorAll("select")];
      const scope = selects.find((select) => [...select.options].some((option) => option.value === "all"));
      const kindSelect = selects.find((select) =>
        [...select.options].some((option) => option.value === "management"),
      );
      const template = selects.find((select) =>
        [...select.options].some((option) => option.value === "verkis"),
      );
      scope.value = "all";
      scope.dispatchEvent(new Event("change", { bubbles: true }));
      kindSelect.value = wantedKind;
      kindSelect.dispatchEvent(new Event("change", { bubbles: true }));
      template.value = "verkis";
      template.dispatchEvent(new Event("change", { bubbles: true }));
    }, kind);
  };
  const generateReport = async (kind, out) => {
    await navTo("Niðurstöður");
    await page.waitForFunction(
      () =>
        [...document.querySelectorAll(".card h2")].some((heading) =>
          (heading.textContent || "").includes("Yfirferðarskýrsla"),
        ),
      undefined,
      { timeout: 60000 },
    );
    await setReport(kind);
    if (existsSync(out)) unlinkSync(out);
    const dialogPromise = runSaveDialog(out);
    await page.waitForTimeout(250);
    await page.evaluate(() => {
      const card = [...document.querySelectorAll(".card")].find((element) =>
        (element.querySelector("h2")?.textContent || "").includes(
          "Yfirferðarskýrsla",
        ),
      );
      const button = [...card.querySelectorAll("button")].find((candidate) =>
        (candidate.textContent || "").includes("Búa til yfirferðarskýrslu"),
      );
      if (!button) throw new Error("report generate button missing");
      button.click();
    });
    const dialog = await dialogPromise;
    if (dialog.code !== 0 || dialog.out !== "saved") {
      throw new Error(`native Save As did not complete: ${JSON.stringify(dialog)}`);
    }
    // The detailed report can take many minutes to render. The transient toast
    // is not authoritative; wait for the file and the card's completed state.
    const deadline = Date.now() + 1800_000;
    let cardText = null;
    let ready = false;
    while (Date.now() < deadline) {
      if (existsSync(out)) {
        cardText = await page.evaluate(() => {
          const card = [...document.querySelectorAll(".card")].find((element) =>
            (element.querySelector("h2")?.textContent || "").includes(
              "Yfirferðarskýrsla",
            ),
          );
          return card?.innerText ?? null;
        });
        ready = await page.evaluate(
          (path) => {
            const card = [...document.querySelectorAll(".card")].find((element) =>
              (element.querySelector("h2")?.textContent || "").includes(
                "Yfirferðarskýrsla",
              ),
            );
            const text = card?.innerText || "";
            return (
              text.includes("Fjöldi síðna") &&
              text.includes(path) &&
              !text.includes("Bý til skýrslu…")
            );
          },
          out,
        );
        if (ready) break;
      }
      await new Promise((resolveWait) => setTimeout(resolveWait, 1000));
    }
    const toast = await page.evaluate(
      (path) =>
        [...document.querySelectorAll(".toast")]
          .map((toast) => toast.textContent || "")
          .find((text) => text.includes("Skýrsla vistuð") && text.includes(path)) ?? null,
      out,
    );
    return {
      kind,
      out,
      dialog,
      toast,
      card_text_tail: cardText ? cardText.slice(-500) : null,
      exists: existsSync(out),
      bytes: existsSync(out) ? statSync(out).size : null,
      sha256: existsSync(out) ? sha256(out) : null,
    };
  };

  try {
    await page.waitForSelector(".nav-item", { timeout: 90000 });
    await navTo("Niðurstöður");
    await page.selectOption(".topbar select", projectId);
    await page.waitForTimeout(1500);
    await configureList();
    const snap = snapshot();
    const expectedByKey = Object.fromEntries(
      snap.findings.map((row) => [
        `visual_finding:${row.id}`,
        STATUS_LABELS[row.review_status] ?? row.review_status,
      ]),
    );
    const uiStatuses = await statusMap();
    const toolbar = await page.evaluate(() => {
      const element = document.querySelector(".review-bulk-toolbar");
      return Boolean(element && element.hidden);
    });
    const selectedCount = await page.evaluate(
      () => document.querySelectorAll(".list-item.multi-selected").length,
    );
    const preRestart = preRestartPath && existsSync(preRestartPath)
      ? JSON.parse(readFileSync(preRestartPath, "utf8"))
      : null;
    pass("restart_persisted_state", {
      findings_visible: Object.keys(uiStatuses).length,
      authoritative_total: snap.total,
      authoritative_counts: snap.counts,
      authoritative_events: snap.event_count,
      ui_statuses_match_authoritative: Object.keys(expectedByKey).every(
        (key) => uiStatuses[key] === expectedByKey[key],
      ),
      multi_select_off_on_restart: toolbar && selectedCount === 0,
      pre_restart_snapshot_identical:
        !preRestart ||
        (JSON.stringify(preRestart.findings) === JSON.stringify(snap.findings) &&
          JSON.stringify(preRestart.events) === JSON.stringify(snap.events)),
    });
    assert(
      Object.keys(expectedByKey).every((key) => uiStatuses[key] === expectedByKey[key]),
      "restarted UI statuses do not match authoritative SQLite",
    );
    assert(toolbar && selectedCount === 0, "multi-select did not reset on restart");
    assert(
      !preRestart ||
        (JSON.stringify(preRestart.findings) === JSON.stringify(snap.findings) &&
          JSON.stringify(preRestart.events) === JSON.stringify(snap.events)),
      "authoritative state changed across the restart",
    );
  } catch (error) {
    fail("restart_persisted_state", error);
  }

  // Persisted rejected evidence after restart.
  try {
    await configureList();
    await page.locator('.list-item[data-finding-key="visual_finding:2"]').click();
    await waitActive(2);
    await waitPdfEvidence();
    const facts = await page.evaluate(() => {
      const panes = [...document.querySelectorAll(".drawing-pane")];
      const detail = document.querySelector(".details-panel");
      return {
        active:
          document.querySelector(".list-item[data-finding-key].active")?.dataset
            .findingKey ?? null,
        pdfPanes: panes.filter((pane) => pane.querySelector(".pdf-viewer")).length,
        markersPerPane: panes.map(
          (pane) => pane.querySelectorAll(".evidence-marker, .evidence-box").length,
        ),
        detailText: detail?.innerText?.slice(0, 3000) ?? "",
      };
    });
    pass("restart_rejected_evidence", {
      active: facts.active,
      pdfPanes: facts.pdfPanes,
      markersPerPane: facts.markersPerPane,
      detail_has_rejected_status: facts.detailText.includes("Hafnað"),
      detail_has_shared_note: facts.detailText.includes(
        "Synthetic lotuyfirferð 0.9.3 installed acceptance",
      ),
      detail_has_revision: facts.detailText.includes("1"),
    });
    assert(facts.active === "visual_finding:2", "rejected finding was not selected");
    assert(facts.pdfPanes === 2, "two PDF panes missing for rejected finding");
    assert(
      facts.markersPerPane.every((count) => count > 0),
      "two-sided marked evidence is missing for rejected finding",
    );
    assert(facts.detailText.includes("Hafnað"), "rejected status is not shown");
    assert(
      facts.detailText.includes("Synthetic lotuyfirferð 0.9.3 installed acceptance"),
      "persisted reviewer note is not shown",
    );
  } catch (error) {
    fail("restart_rejected_evidence", error);
  }

  // The ordinary single-finding workflow still works after the bulk feature.
  try {
    const before = snapshot();
    await page.locator('.list-item[data-finding-key="visual_finding:20"]').click();
    await waitActive(20);
    await page.waitForTimeout(500);
    await page.evaluate(() => {
      const button = document.querySelector(
        '.details-panel button[data-review-status="accepted"]',
      );
      if (!button) throw new Error("single-finding accept control missing");
      button.click();
    });
    await page.waitForTimeout(300);
    await page.locator(".details-panel textarea.review-note").fill(
      "Synthetic single-finding decision after restart",
    );
    await page.waitForTimeout(200);
    const saveClicked = await page.evaluate(() => {
      const button = [...document.querySelectorAll(".details-panel button")].find(
        (candidate) => (candidate.textContent || "").includes("Vista yfirferð"),
      );
      if (!button) return false;
      button.click();
      return true;
    });
    assert(saveClicked, "single-finding save button missing");
    await page.waitForFunction(
      () =>
        [...document.querySelectorAll(".toast")].some((toast) =>
          (toast.textContent || "").includes("Yfirferð vistuð"),
        ),
      undefined,
      { timeout: 60000 },
    );
    const after = snapshot();
    const row = byId(after)["20"];
    const event = after.events[after.event_count - 1];
    pass("single_finding_workflow", {
      before: {
        status: byId(before)["20"].review_status,
        revision: byId(before)["20"].review_revision,
      },
      after: {
        status: row.review_status,
        revision: row.review_revision,
        note: row.review_note,
      },
      changed_ids: changedIds(before, after),
      latest_event: event
        ? {
            finding_id: event.finding_id,
            previous_status: event.previous_status,
            new_status: event.new_status,
            note: event.note,
            resulting_revision: event.resulting_revision,
          }
        : null,
    });
    assert(row.review_status === "accepted", "single-finding accept was not persisted");
    assert(row.review_revision === 1, "single-finding revision is not 1");
    assert(
      row.review_note === "Synthetic single-finding decision after restart",
      "single-finding note was not persisted",
    );
    assert(
      JSON.stringify(changedIds(before, after)) === JSON.stringify(["20"]),
      "single-finding save changed an unrelated finding",
    );
    assert(
      event &&
        String(event.finding_id) === "20" &&
        event.new_status === "accepted" &&
        event.note === "Synthetic single-finding decision after restart",
      "single-finding audit event is not correct",
    );
  } catch (error) {
    fail("single_finding_workflow", error);
  }

  const managementPath = join(reportsDir, "bulk-review-management.pdf");
  const detailedPath = join(reportsDir, "bulk-review-detailed.pdf");
  let management = null;
  let detailed = null;
  try {
    management = await generateReport("management", managementPath);
    pass("management_report_export", management);
    assert(management.exists, "management report file was not written");
  } catch (error) {
    fail("management_report_export", error);
  }
  try {
    detailed = await generateReport("detailed", detailedPath);
    pass("detailed_report_export", detailed);
    assert(detailed.exists, "detailed report file was not written");
  } catch (error) {
    fail("detailed_report_export", error);
  }

  let reportVerification = null;
  try {
    const verified = spawnSync(
      "python",
      [
        verifyScript,
        "--db",
        dbPath,
        "--management",
        managementPath,
        "--detailed",
        detailedPath,
      ],
      {
        encoding: "utf8",
        env: { ...process.env, PYTHONIOENCODING: "utf-8" },
      },
    );
    if (verified.error) throw verified.error;
    reportVerification = JSON.parse(verified.stdout);
    pass("report_state_accuracy", reportVerification);
    assert(reportVerification.passed, "report text does not match authoritative state");
  } catch (error) {
    if (!reportVerification) {
      fail("report_state_accuracy", error);
    } else {
      result.journeys.report_state_accuracy = {
        status: "FAIL",
        ...reportVerification,
        error: String(error?.message ?? error),
      };
    }
  }

  // Deterministic assistant answers from the authoritative review contract.
  try {
    await navTo("Niðurstöður");
    await page.waitForFunction(
      () =>
        [...document.querySelectorAll(".card h2")].some((heading) =>
          (heading.textContent || "").includes("Spyrja um yfirferðina"),
        ),
      undefined,
      { timeout: 60000 },
    );
    const rejectedAnswer = await askAssistant(
      "Hversu mörgum athugasemdum hefur verið hafnað?",
      "athugasemdum hefur verið hafnað",
    );
    const pendingAnswer = await askAssistant(
      "Hvað er eftir að yfirfara?",
      "bíða yfirferðar|bíður yfirferðar|Engar athugasemdir",
    );
    const finalSnap = snapshot();
    const finalPending = Number(finalSnap.counts.unreviewed ?? 0);
    pass("assistant_review_status", {
      rejected_question: "Hversu mörgum athugasemdum hefur verið hafnað?",
      rejected_answer: rejectedAnswer,
      rejected_answer_matches_authoritative:
        rejectedAnswer?.includes("8 athugasemdum hefur verið hafnað") ?? false,
      pending_question: "Hvað er eftir að yfirfara?",
      pending_answer: pendingAnswer,
      pending_answer_mentions_authoritative_pending:
        pendingAnswer?.includes(String(finalPending)) ?? false,
      authoritative_pending: finalPending,
      authoritative_counts: finalSnap.counts,
      authoritative_events: finalSnap.event_count,
    });
    assert(
      rejectedAnswer?.includes("8 athugasemdum hefur verið hafnað"),
      "assistant rejected count does not match authoritative state",
    );
    assert(
      pendingAnswer?.includes(String(finalPending)),
      "assistant pending count does not match authoritative state",
    );
  } catch (error) {
    fail("assistant_review_status", error);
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
