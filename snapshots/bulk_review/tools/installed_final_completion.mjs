/**
 * Installed 0.9.3 final restart / persistence / report / assistant completion.
 *
 * This is the verify-only continuation after the installed write journeys and
 * the UI-generated management/detailed reports. It relaunches against the same
 * isolated fixture, verifies authoritative persistence, re-verifies the two
 * reports against SQLite, and exercises the deterministic assistant through the
 * installed UI. It performs no review writes.
 */

import { createRequire } from "node:module";
import { execFileSync, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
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
const dbPath = argValue("--db", join(fixtureRoot, "engine", projectId, "data", "bim_review.sqlite3"));
const outPath = argValue("--out", join(here, "..", "installed-restart.json"));
const snapshotScript = join(here, "db_snapshot.py");
const verifyScript = join(here, "verify_reports.py");
const reportsDir = join(fixtureRoot, "reports");
const managementPath = join(reportsDir, "bulk-review-management.pdf");
const detailedPath = join(reportsDir, "bulk-review-detailed.pdf");
if (!fixtureRoot) throw new Error("--fixture-root is required");
if (!existsSync(dbPath)) throw new Error(`database missing: ${dbPath}`);

const result = {
  task: "BULK-REVIEW installed 0.9.3 restart, persistence, reports and assistant acceptance",
  environment:
    "installed 0.9.3 Tauri/WebView2 app after a full process restart, isolated roots, real UI + SQLite verification",
  fixture_root: fixtureRoot,
  project_id: projectId,
  database: dbPath,
  reports: { management: managementPath, detailed: detailedPath },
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
function sha256(path) {
  return createHash("sha256").update(readFileSync(path)).digest("hex");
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
      const button = [...card.querySelectorAll("button")].find(
        (candidate) => (candidate.textContent || "").trim() === "Spyrja",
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
    const ui = Object.fromEntries((await rows()).map((row) => [row.key, row.status]));
    const selectedCount = await page.evaluate(
      () => document.querySelectorAll(".list-item.multi-selected").length,
    );
    const toolbarHidden = await page.evaluate(() => {
      const element = document.querySelector(".review-bulk-toolbar");
      return Boolean(element && element.hidden);
    });
    pass("restart_persisted_state", {
      findings_visible: Object.keys(ui).length,
      authoritative_total: snap.total,
      authoritative_counts: snap.counts,
      authoritative_events: snap.event_count,
      ui_statuses_match_authoritative: Object.keys(expectedByKey).every(
        (key) => ui[key] === expectedByKey[key],
      ),
      multi_select_off_on_restart: toolbarHidden && selectedCount === 0,
    });
    assert(
      Object.keys(expectedByKey).every((key) => ui[key] === expectedByKey[key]),
      "restarted UI statuses do not match authoritative SQLite",
    );
    assert(toolbarHidden && selectedCount === 0, "multi-select did not reset on restart");
  } catch (error) {
    fail("restart_persisted_state", error);
  }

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

  try {
    await configureList();
    const snap = snapshot();
    const row = byId(snap)["20"];
    const events = snap.events.filter(
      (event) => event.finding_kind === "visual_finding" && String(event.finding_id) === "20",
    );
    await page.locator('.list-item[data-finding-key="visual_finding:20"]').click();
    await waitActive(20);
    await waitPdfEvidence();
    const detailText = await page.evaluate(
      () => document.querySelector(".details-panel")?.innerText?.slice(0, 3000) ?? "",
    );
    pass("single_finding_persistence", {
      review_status: row.review_status,
      revision: row.review_revision,
      note: row.review_note,
      audit_events: events.map((event) => ({
        previous_status: event.previous_status,
        new_status: event.new_status,
        note: event.note,
        resulting_revision: event.resulting_revision,
      })),
      ui_shows_accepted: detailText.includes("Samþykkt"),
      ui_shows_single_note: detailText.includes(
        "Synthetic single-finding decision after restart",
      ),
    });
    assert(row.review_status === "accepted", "single-finding accept did not persist");
    assert(row.review_revision === 1, "single-finding revision is not 1");
    assert(
      row.review_note === "Synthetic single-finding decision after restart",
      "single-finding note did not persist",
    );
    assert(events.length === 1, "single-finding audit event count is not 1");
    assert(
      events[0].previous_status === "unreviewed" &&
        events[0].new_status === "accepted" &&
        events[0].resulting_revision === 1,
      "single-finding audit event is not correct",
    );
    assert(detailText.includes("Samþykkt"), "accepted status is not shown after restart");
    assert(
      detailText.includes("Synthetic single-finding decision after restart"),
      "single-finding note is not shown after restart",
    );
  } catch (error) {
    fail("single_finding_persistence", error);
  }

  try {
    await navTo("Niðurstöður");
    await page.waitForFunction(
      () =>
        [...document.querySelectorAll(".card h2")].some((heading) =>
          (heading.textContent || "").includes("Yfirferðarskýrsla"),
        ),
      undefined,
      { timeout: 60000 },
    );
    const cardText = await page.evaluate(() => {
      const card = [...document.querySelectorAll(".card")].find((element) =>
        (element.querySelector("h2")?.textContent || "").includes(
          "Yfirferðarskýrsla",
        ),
      );
      return card?.innerText ?? null;
    });
    const reportFiles = {
      management: {
        path: managementPath,
        exists: existsSync(managementPath),
        bytes: existsSync(managementPath) ? readFileSync(managementPath).length : null,
        sha256: existsSync(managementPath) ? sha256(managementPath) : null,
      },
      detailed: {
        path: detailedPath,
        exists: existsSync(detailedPath),
        bytes: existsSync(detailedPath) ? readFileSync(detailedPath).length : null,
        sha256: existsSync(detailedPath) ? sha256(detailedPath) : null,
      },
    };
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
      { encoding: "utf8", env: { ...process.env, PYTHONIOENCODING: "utf-8" } },
    );
    if (verified.error) throw verified.error;
    const verification = JSON.parse(verified.stdout);
    pass("report_state_accuracy", {
      report_files: reportFiles,
      report_generation_note:
        "Both PDFs were generated through the installed Tauri UI and native Save As in the immediately preceding restarted session. The last-report card is in-memory UI state and is not expected to survive a further process restart; the files and their content are the authoritative evidence.",
      results_card_last_report_after_restart:
        cardText?.includes("Fjöldi síðna") && cardText?.includes(detailedPath),
      verification,
    });
    assert(reportFiles.management.exists, "management report file is missing");
    assert(reportFiles.detailed.exists, "detailed report file is missing");
    assert(verification.passed, "report text does not match authoritative state");
  } catch (error) {
    fail("report_state_accuracy", error);
  }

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
    const snap = snapshot();
    const rejectedAnswer = await askAssistant(
      "Hversu mörgum athugasemdum hefur verið hafnað?",
      "athugasemdum hefur verið hafnað",
    );
    const pendingAnswer = await askAssistant(
      "Hvað er eftir að yfirfara?",
      "bíða yfirferðar|bíður yfirferðar|Engar athugasemdir",
    );
    const pending = Number(snap.counts.unreviewed ?? 0);
    pass("assistant_review_status", {
      rejected_question: "Hversu mörgum athugasemdum hefur verið hafnað?",
      rejected_answer: rejectedAnswer,
      rejected_answer_matches_authoritative:
        rejectedAnswer?.includes("8 athugasemdum hefur verið hafnað") ?? false,
      pending_question: "Hvað er eftir að yfirfara?",
      pending_answer: pendingAnswer,
      pending_answer_mentions_authoritative_pending:
        pendingAnswer?.includes(String(pending)) ?? false,
      authoritative_pending: pending,
      authoritative_counts: snap.counts,
      authoritative_events: snap.event_count,
    });
    assert(
      rejectedAnswer?.includes("8 athugasemdum hefur verið hafnað"),
      "assistant rejected count does not match authoritative state",
    );
    assert(
      pendingAnswer?.includes(String(pending)),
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
