/**
 * PHASE 3C-2 native Tauri/WebView2 acceptance driver.
 *
 * Attaches only to the explicitly identified isolated source development app
 * through its own debug-build opt-in (`BIM_DEBUG_WS_PORT`). It refuses to drive
 * any other page or browser tab. Records stable keys and booleans, never drawing
 * content.
 */

import { createRequire } from "node:module";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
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

const fixturePath = argValue("--fixture", "");
const outPath = argValue("--out", join(here, "..", "native-acceptance.json"));
const endpoint = argValue("--endpoint", "http://127.0.0.1:9352");
if (!fixturePath) throw new Error("--fixture is required");

const fixture = JSON.parse(readFileSync(fixturePath, "utf8"));
const PROJECT = fixture.project_id;
const F = fixture.findings;
const byRule = (rule) => F.filter((f) => f.rule_id === rule);
const acceptedFinding = byRule("R-A1").find((f) => f.previous_decision?.status === "accepted");
const deferredFinding = byRule("R-A1").find((f) => f.previous_decision?.status === "deferred");
const rejectedFinding = byRule("R-E1")[0];
const evidenceFinding = byRule("R-D1")[0];
for (const item of [acceptedFinding, deferredFinding, rejectedFinding, evidenceFinding]) {
  if (!item) throw new Error("fixture is missing an expected finding");
}
const keyOf = (f) => `${f.kind}:${f.finding_id}`;
const KEY_ACCEPTED = keyOf(acceptedFinding);
const KEY_DEFERRED = keyOf(deferredFinding);
const KEY_REJECTED = keyOf(rejectedFinding);
const KEY_EVIDENCE = keyOf(evidenceFinding);
const PREVIOUS_KEYS = [KEY_ACCEPTED, KEY_DEFERRED, KEY_REJECTED, KEY_EVIDENCE];

const LABELS = {
  previous: "Fyrri ákvörðun",
  previousNeeds: "Fyrri ákvörðun (óstaðfest)",
  modePrevious: "Fyrri ákvörðun",
  emptyPrevious: "Engar athugasemdir með fyrri ákvörðun",
  emptyPreviousBody:
    "Engin athugasemd í þessari greiningu á fyrri ákvörðun sem bíður staðfestingar.",
  confirm: "Staðfesta fyrri ákvörðun",
  save: "Vista yfirferð",
  saved: "Yfirferð vistuð.",
  cancel: "Hætta við",
  dirty: "Óvistuð yfirferð",
  discard: "Henda breytingum",
  blocked:
    "Óvistuð athugasemd — vistaðu eða hentu henni áður en þú skiptir um athugasemd.",
  missingTitle: "Teikningar sem vantar í safnið",
  reanalyze: "Endurgreina eftir viðbót",
  reanalysisPhrases: [
    "Fyrri ákvörðun",
    "þarf að staðfesta",
    "ekkert flyst sjálfkrafa yfir",
  ],
};

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function resolvePlaywrightCore() {
  const candidates = [
    process.env.KILO_PLAYWRIGHT_CORE,
    join(desktop, "node_modules", "playwright-core"),
    process.env.LOCALAPPDATA &&
      join(process.env.LOCALAPPDATA, "Programs", "Microsoft VS Code", "resources", "app", "node_modules", "playwright-core"),
    process.env.LOCALAPPDATA &&
      join(process.env.LOCALAPPDATA, "Programs", "Antigravity", "resources", "app", "node_modules", "playwright-core"),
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

function isAppUrl(url) {
  return (
    url.startsWith("http://127.0.0.1:1420") ||
    url.startsWith("http://localhost:1420") ||
    url.startsWith("http://tauri.localhost")
  );
}

async function verifyAppTarget() {
  const response = await fetch(`${endpoint}/json/list`);
  if (!response.ok) throw new Error(`CDP /json/list HTTP ${response.status}`);
  const targets = await response.json();
  const pages = targets.filter((t) => t.type === "page" && t.url);
  const appPages = pages.filter((t) => isAppUrl(t.url));
  const report = {
    endpoint,
    page_targets: pages.map((t) => ({ url: t.url, title: t.title })),
    app_targets: appPages.length,
    verified: appPages.length === 1 && pages.length === 1,
  };
  if (!report.verified) {
    throw new Error(
      `refusing to attach: expected exactly one app page target, got ${JSON.stringify(report)}`,
    );
  }
  return report;
}

async function main() {
  const targetReport = await verifyAppTarget();
  const pw = resolvePlaywrightCore();
  if (!pw) throw new Error("playwright-core not available");
  const browser = await pw.chromium.connectOverCDP(endpoint);
  const pages = browser.contexts().flatMap((c) => c.pages());
  const page = pages.find((p) => isAppUrl(p.url()));
  if (!page) throw new Error("verified app target disappeared before attach");
  if (!isAppUrl(page.url())) {
    throw new Error(`refusing to drive non-application URL ${page.url()}`);
  }

  const result = {
    task: "PHASE 3C-2 previous-decision list badge/filter and re-analysis wording native acceptance",
    environment:
      "actual Tauri/WebView2 source development app (debug), CDP via Playwright, isolated roots",
    target: targetReport,
    app_url: page.url(),
    fixture: {
      project_id: PROJECT,
      run_b: fixture.run_b,
      findings_total: fixture.findings_total,
      keys: {
        accepted: KEY_ACCEPTED,
        deferred: KEY_DEFERRED,
        rejected: KEY_REJECTED,
        evidence_changed: KEY_EVIDENCE,
      },
    },
    journeys: {},
    diagnostics: {
      consoleErrors: [],
      consoleWarnings: [],
      pageErrors: [],
      requestFailures: [],
      dialogs: 0,
    },
  };

  page.on("console", (message) => {
    if (message.type() === "error") result.diagnostics.consoleErrors.push(message.text().slice(0, 300));
    else if (message.type() === "warning") result.diagnostics.consoleWarnings.push(message.text().slice(0, 300));
  });
  page.on("pageerror", (error) => result.diagnostics.pageErrors.push(String(error.message).slice(0, 300)));
  page.on("requestfailed", (request) =>
    result.diagnostics.requestFailures.push({
      url: (request.url() || "").slice(0, 200),
      failure: request.failure()?.errorText ?? "",
    }),
  );
  page.on("dialog", async (dialog) => {
    result.diagnostics.dialogs += 1;
    await dialog.dismiss().catch(() => {});
  });

  const waitFor = async (fn, arg, timeout = 60000) =>
    page.waitForFunction(fn, arg, { timeout });

  const navTo = async (label) => {
    await page.evaluate((wanted) => {
      const button = [...document.querySelectorAll(".nav-item")].find((el) =>
        (el.textContent || "").trim().includes(wanted),
      );
      if (button) button.click();
    }, label);
    await sleep(300);
  };

  const selectProject = async (projectId) => {
    await page.evaluate((id) => {
      const select = document.querySelector(".topbar select");
      select.value = id;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }, projectId);
    await waitFor((id) => document.querySelector(".topbar select")?.value === id, projectId);
  };

  const dismissStartupOverlays = async () => {
    await page.evaluate(() => {
      for (const overlay of [...document.querySelectorAll(".overlay")]) {
        const button = overlay.querySelector(".modal-head button");
        if (button) button.click();
        else overlay.remove();
      }
    });
  };

  const setListMode = async (value) => {
    await page.evaluate((mode) => {
      const select = document.querySelector("#review-list-mode");
      if (!select) return;
      select.value = mode;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }, value);
    await sleep(320);
  };

  const listState = () =>
    page.evaluate(
      (labels) => ({
        mode: document.querySelector("#review-list-mode")?.value ?? null,
        count: (document.querySelector("#findings-count")?.textContent || "").trim(),
        emptyTitle:
          document.querySelector(".review-layout .empty h3")?.textContent?.trim() ?? null,
        emptyBody:
          document.querySelector(".review-layout .empty p")?.textContent?.trim() ?? null,
        keys: [...document.querySelectorAll(".review-layout .list-item[data-finding-key]")].map(
          (row) => row.dataset.findingKey,
        ),
        rows: Object.fromEntries(
          [...document.querySelectorAll(".review-layout .list-item[data-finding-key]")].map(
            (row) => [
              row.dataset.findingKey,
              {
                badges: [...row.querySelectorAll(".badge")].map((el) =>
                  (el.textContent || "").trim(),
                ),
                active: row.classList.contains("active"),
              },
            ],
          ),
        ),
        activeKey:
          document.querySelector(".review-layout .list-item[data-finding-key].active")?.dataset
            .findingKey ?? null,
        dirtyVisible: (() => {
          const panel = document.querySelector(".review-panel");
          const marker = [...(panel?.querySelectorAll(".badge") ?? [])].find(
            (el) => (el.textContent || "").trim() === labels.dirty,
          );
          return Boolean(marker && getComputedStyle(marker).display !== "none");
        })(),
      }),
      LABELS,
    );

  const waitCount = async (visible, total) => {
    await waitFor(
      (expected) => {
        const text = (document.querySelector("#findings-count")?.textContent || "").trim();
        const [a, b] = text.split("/").map((part) => part.trim());
        if (Number(b) !== expected.total) return false;
        if (expected.visible === null) return true;
        return Number(a) === expected.visible;
      },
      { visible, total },
      30000,
    );
    await sleep(180);
  };

  const clickReviewRow = async (key) => {
    const clicked = await page.evaluate((wanted) => {
      const row = document.querySelector(
        `.review-layout .list-item[data-finding-key="${wanted}"]`,
      );
      if (!row) return false;
      row.scrollIntoView({ block: "center" });
      row.click();
      return true;
    }, key);
    await sleep(380);
    return clicked;
  };

  const clickButtonText = async (label, scope = "") => {
    const clicked = await page.evaluate(
      ({ wanted, scopeSelector }) => {
        const root = scopeSelector ? document.querySelector(scopeSelector) : document;
        const button = [...(root?.querySelectorAll("button") ?? [])].find(
          (el) => (el.textContent || "").trim() === wanted,
        );
        if (!button || button.disabled) return false;
        button.click();
        return true;
      },
      { wanted: label, scopeSelector: scope },
    );
    await sleep(350);
    return clicked;
  };

  const chooseStatusAndSave = async (status) => {
    const chose = await page.evaluate((value) => {
      const button = document.querySelector(
        `.review-panel button[data-review-status="${value}"]`,
      );
      if (!button) return false;
      button.click();
      return true;
    }, status);
    await sleep(250);
    const saved = await clickButtonText(LABELS.save, ".review-panel");
    return { chose, saved };
  };

  const toastTexts = () =>
    page.evaluate(() => [...document.querySelectorAll(".toast")].map((t) => (t.innerText || "").trim()));

  const dismissToasts = async () => {
    await page.evaluate(() => {
      for (const button of [...document.querySelectorAll(".toast .toast-close")]) button.click();
    });
    await sleep(120);
  };

  // -----------------------------------------------------------------------
  // Setup
  // -----------------------------------------------------------------------
  await page.waitForSelector(".nav-item", { timeout: 120000 });
  await dismissStartupOverlays();
  await navTo("Niðurstöður");
  await waitFor(() => Boolean(document.querySelector("#findings-section")), null, 120000);
  await selectProject(PROJECT);
  await navTo("Teikningayfirferð");
  await waitFor(() => Boolean(document.querySelector("#review-list-mode")), null, 60000);
  await waitCount(4, 4);
  await setListMode("all");
  await waitCount(4, 4);

  // Journey 1: badge on candidate and needs rows.
  const initial = await listState();
  const badgeAccepted = initial.rows[KEY_ACCEPTED]?.badges ?? [];
  const badgeDeferred = initial.rows[KEY_DEFERRED]?.badges ?? [];
  const badgeRejected = initial.rows[KEY_REJECTED]?.badges ?? [];
  const badgeEvidence = initial.rows[KEY_EVIDENCE]?.badges ?? [];
  const j1 = {
    pass:
      badgeAccepted.includes(LABELS.previous) &&
      badgeDeferred.includes(LABELS.previous) &&
      badgeRejected.includes(LABELS.previousNeeds) &&
      badgeEvidence.includes(LABELS.previousNeeds),
    accepted_badges: badgeAccepted,
    deferred_badges: badgeDeferred,
    rejected_badges: badgeRejected,
    evidence_badges: badgeEvidence,
    keys: initial.keys,
  };
  result.journeys["1-list-badges"] = j1;

  // Journey 2: the opt-in previous-decision list shows exactly the 4 rows, is
  // emptied by human decisions, and Allar/Oyfirfario are unaffected.
  await setListMode("previous");
  await waitCount(4, 4);
  const prevInitial = await listState();
  const prevBefore = {
    mode: prevInitial.mode,
    count: prevInitial.count,
    keys: prevInitial.keys,
    activeKey: prevInitial.activeKey,
  };
  await setListMode("all");
  await waitCount(4, 4);
  const allBefore = (await listState()).count;
  await setListMode("unreviewed");
  await waitCount(4, 4);
  const unreviewedBefore = (await listState()).count;
  await setListMode("previous");
  await waitCount(4, 4);

  // 2a: accepted candidate -> one-click confirm.
  await clickReviewRow(KEY_ACCEPTED);
  const confirmAccepted = await clickButtonText(LABELS.confirm, ".review-panel");
  await waitFor(
    (label) => [...document.querySelectorAll(".toast")].some((t) => (t.innerText || "").includes(label)),
    LABELS.saved,
    30000,
  );
  await sleep(250);
  await waitCount(3, 4);
  const afterAccepted = await listState();
  await dismissToasts();

  // 2b: deferred candidate -> one-click confirm.
  await clickReviewRow(KEY_DEFERRED);
  const confirmDeferred = await clickButtonText(LABELS.confirm, ".review-panel");
  await waitFor(
    (label) => [...document.querySelectorAll(".toast")].some((t) => (t.innerText || "").includes(label)),
    LABELS.saved,
    30000,
  );
  await sleep(250);
  await waitCount(2, 4);
  const afterDeferred = await listState();
  await dismissToasts();

  // 2c/2d: needs-confirmation rows are reviewed by a human decision, never by
  // the previous value automatically.
  await clickReviewRow(KEY_EVIDENCE);
  const evidenceNeeds = await listState();
  const evidenceBadge = evidenceNeeds.rows[KEY_EVIDENCE]?.badges ?? [];
  const evidenceSave = await chooseStatusAndSave("accepted");
  await waitFor(
    (label) => [...document.querySelectorAll(".toast")].some((t) => (t.innerText || "").includes(label)),
    LABELS.saved,
    30000,
  );
  await sleep(250);
  await waitCount(1, 4);
  await dismissToasts();

  await clickReviewRow(KEY_REJECTED);
  const rejectedNeeds = await listState();
  const rejectedBadge = rejectedNeeds.rows[KEY_REJECTED]?.badges ?? [];
  const rejectedSave = await chooseStatusAndSave("rejected");
  await waitFor(
    (label) => [...document.querySelectorAll(".toast")].some((t) => (t.innerText || "").includes(label)),
    LABELS.saved,
    30000,
  );
  await sleep(250);
  await waitCount(0, 4);
  const prevEmpty = await listState();
  await dismissToasts();

  await setListMode("all");
  await waitCount(4, 4);
  const allAfterState = await listState();
  const allAfter = allAfterState.count;
  const allAfterBadges = allAfterState.rows;
  await setListMode("unreviewed");
  await waitCount(0, 4);
  const unreviewedAfter = (await listState()).count;
  await setListMode("previous");
  await waitCount(0, 4);
  const prevFinal = await listState();

  const j2 = {
    pass:
      prevInitial.mode === "previous" &&
      prevInitial.count === "4 / 4" &&
      prevInitial.keys.length === 4 &&
      PREVIOUS_KEYS.every((key) => prevInitial.keys.includes(key)) &&
      allBefore === "4 / 4" &&
      unreviewedBefore === "4 / 4" &&
      confirmAccepted &&
      confirmDeferred &&
      evidenceSave.chose &&
      evidenceSave.saved &&
      rejectedSave.chose &&
      rejectedSave.saved &&
      afterAccepted.count === "3 / 4" &&
      afterDeferred.count === "2 / 4" &&
      allAfter === "4 / 4" &&
      !Object.values(allAfterBadges).some(
        (row) =>
          row.badges.includes(LABELS.previous) ||
          row.badges.includes(LABELS.previousNeeds),
      ) &&
      unreviewedAfter === "0 / 4" &&
      prevFinal.count === "0 / 4" &&
      prevFinal.emptyTitle === LABELS.emptyPrevious &&
      prevFinal.emptyBody === LABELS.emptyPreviousBody &&
      !(prevFinal.rows[KEY_ACCEPTED]?.badges ?? []).includes(LABELS.previous) &&
      !(prevFinal.rows[KEY_DEFERRED]?.badges ?? []).includes(LABELS.previous) &&
      !(prevFinal.rows[KEY_EVIDENCE]?.badges ?? []).includes(LABELS.previousNeeds) &&
      !(prevFinal.rows[KEY_REJECTED]?.badges ?? []).includes(LABELS.previousNeeds),
    previous_before: prevBefore,
    all_before: allBefore,
    unreviewed_before: unreviewedBefore,
    confirm_accepted: confirmAccepted,
    confirm_deferred: confirmDeferred,
    needs_badges: { evidence: evidenceBadge, rejected: rejectedBadge },
    needs_human_save: { evidence: evidenceSave, rejected: rejectedSave },
    after_accepted: afterAccepted.count,
    after_deferred: afterDeferred.count,
    all_after: allAfter,
    badges_after_all: allAfterBadges,
    unreviewed_after: unreviewedAfter,
    previous_after: { count: prevFinal.count, emptyTitle: prevFinal.emptyTitle, emptyBody: prevFinal.emptyBody },
    badges_after: prevFinal.rows,
  };
  result.journeys["2-previous-list-filter"] = j2;

  // Journey 3: open an excluded finding from Results while the previous list is
  // active -> the list widens to Allar (established 1B behaviour).
  await navTo("Niðurstöður");
  await waitFor(() => Boolean(document.querySelector("#findings-section")), null, 60000);
  const openedFromResults = await page.evaluate((wanted) => {
    const row = document.querySelector(`tr[data-finding-key="${wanted}"]`);
    if (!row) return false;
    row.scrollIntoView({ block: "center" });
    row.click();
    return true;
  }, KEY_ACCEPTED);
  await waitFor(() => Boolean(document.querySelector("#review-list-mode")), null, 30000);
  await sleep(500);
  const revealed = await listState();
  const j3 = {
    pass:
      openedFromResults &&
      revealed.mode === "all" &&
      revealed.activeKey === KEY_ACCEPTED &&
      revealed.keys.includes(KEY_ACCEPTED),
    opened_from_results: openedFromResults,
    mode_after_open: revealed.mode,
    active_key: revealed.activeKey,
  };
  result.journeys["3-reveal-widening"] = j3;

  // Journey 4: the real Results missing-drawings re-analysis confirmation shows
  // the new application-served wording.
  await navTo("Niðurstöður");
  await waitFor(() => Boolean(document.querySelector("#findings-section")), null, 60000);
  const cardPresent = await page.evaluate((title) => {
    return [...document.querySelectorAll(".card h2")].some(
      (h) => (h.textContent || "").trim() === title,
    );
  }, LABELS.missingTitle);
  let usedFallback = false;
  let openedConfirm = false;
  if (cardPresent) {
    openedConfirm = await page.evaluate((label) => {
      const button = [...document.querySelectorAll("button")].find(
        (el) => (el.textContent || "").trim() === label,
      );
      if (!button || button.disabled) return false;
      button.click();
      return true;
    }, LABELS.reanalyze);
    await sleep(500);
  } else {
    usedFallback = true;
    await page.evaluate(async (labels) => {
      const i18n = await import("/src/i18n.ts");
      const ui = await import("/src/components/ui.ts");
      void ui.confirmDialog({
        title: i18n.t("results.missing.reanalyzeTitle"),
        message: i18n.t("results.missing.reanalyzeConfirm"),
        confirmLabel: i18n.t("results.missing.reanalyze"),
      });
    }, LABELS);
    await sleep(500);
  }
  const modal = await page.evaluate(() => {
    const box = document.querySelector(".overlay .modal");
    return box
      ? {
          title: (box.querySelector(".modal-head h2")?.textContent || "").trim(),
          body: (box.querySelector(".modal-body p")?.textContent || "").trim(),
          cancelVisible: [...box.querySelectorAll("button")].some(
            (b) => (b.textContent || "").trim() === "Hætta við",
          ),
        }
      : null;
  });
  const cancelled = modal
    ? await page.evaluate(() => {
        const box = document.querySelector(".overlay .modal");
        const button = [...(box?.querySelectorAll("button") ?? [])].find(
          (b) => (b.textContent || "").trim() === "Hætta við",
        );
        if (!button) return false;
        button.click();
        return true;
      })
    : false;
  await sleep(300);
  const modalGone = await page.evaluate(() => !document.querySelector(".overlay .modal"));
  const j4 = {
    pass:
      openedConfirm &&
      Boolean(modal) &&
      modal.title === "Endurgreina verkefnið" &&
      LABELS.reanalysisPhrases.every((phrase) => (modal.body || "").includes(phrase)) &&
      modal.cancelVisible &&
      cancelled &&
      modalGone,
    missing_card_present: cardPresent,
    used_application_served_fallback: usedFallback,
    opened_real_confirm: openedConfirm,
    title: modal?.title ?? null,
    body: modal?.body ?? null,
    cancel_visible: modal?.cancelVisible ?? false,
    cancelled,
    modal_closed: modalGone,
  };
  result.journeys["4-reanalysis-confirmation-wording"] = j4;

  // Journey 5: the Phase 1B-R unsaved-draft guard still refuses a switch.
  await navTo("Teikningayfirferð");
  await waitFor(() => Boolean(document.querySelector("#review-list-mode")), null, 60000);
  await setListMode("all");
  await waitCount(4, 4);
  await clickReviewRow(KEY_DEFERRED);
  await page.evaluate(() => document.querySelector("textarea.review-note")?.focus());
  await page.keyboard.type("phase3c2 dirty draft", { delay: 2 });
  await sleep(250);
  const beforeGuard = await listState();
  const guardAttempt = await clickReviewRow(KEY_EVIDENCE);
  await sleep(350);
  const guardToasts = await toastTexts();
  const afterGuard = await listState();
  const guardPass =
    guardAttempt &&
    afterGuard.activeKey === beforeGuard.activeKey &&
    afterGuard.dirtyVisible === true &&
    guardToasts.some((t) => t.includes(LABELS.blocked));
  await dismissToasts();
  await clickButtonText(LABELS.discard, ".review-panel");
  await sleep(250);
  const afterDiscard = await listState();
  const j5 = {
    pass: guardPass && afterDiscard.dirtyVisible === false,
    active_before: beforeGuard.activeKey,
    active_after: afterGuard.activeKey,
    dirty_visible: afterGuard.dirtyVisible,
    blocked_toast: guardToasts.some((t) => t.includes(LABELS.blocked)),
    discarded: afterDiscard.dirtyVisible === false,
  };
  result.journeys["5-dirty-draft-guard"] = j5;

  result.diagnostics_summary = {
    console_errors: result.diagnostics.consoleErrors.length,
    page_errors: result.diagnostics.pageErrors.length,
    request_failures: result.diagnostics.requestFailures.length,
    dialogs: result.diagnostics.dialogs,
    console_warnings: result.diagnostics.consoleWarnings.length,
  };
  result.diagnostics_clean =
    result.diagnostics_summary.console_errors === 0 &&
    result.diagnostics_summary.page_errors === 0 &&
    result.diagnostics_summary.request_failures === 0 &&
    result.diagnostics_summary.dialogs === 0;

  const journeys = Object.values(result.journeys);
  result.summary = {
    journeys: journeys.length,
    passed: journeys.filter((j) => j.pass).length,
    failed: Object.keys(result.journeys).filter((k) => !result.journeys[k].pass),
    diagnostics_clean: result.diagnostics_clean,
    pass: journeys.every((j) => j.pass) && result.diagnostics_clean,
  };

  mkdirSync(dirname(outPath), { recursive: true });
  writeFileSync(outPath, JSON.stringify(result, null, 2), "utf8");
  console.log(JSON.stringify(result.summary, null, 2));
  if (!result.summary.pass) process.exitCode = 1;
  await browser.close().catch(() => {});
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
