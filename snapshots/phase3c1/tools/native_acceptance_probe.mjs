/**
 * PHASE 3C-1 native Tauri/WebView2 acceptance driver.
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
const endpoint = argValue("--endpoint", "http://127.0.0.1:9351");
if (!fixturePath) throw new Error("--fixture is required");

const fixture = JSON.parse(readFileSync(fixturePath, "utf8"));
const PROJECT = fixture.project_id;
const F = fixture.findings;
const byRule = (rule) => F.filter((f) => f.rule_id === rule);
const acceptedFinding = byRule("R-A1").find(
  (f) => f.previous_decision?.status === "accepted",
);
const deferredFinding = byRule("R-A1").find(
  (f) => f.previous_decision?.status === "deferred",
);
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

const REVIEWER = fixture.reviewer;
const PREVIOUS_NOTES = fixture.reviews;
const MONTHS = [
  "janúar", "febrúar", "mars", "apríl", "maí", "júní",
  "júlí", "ágúst", "september", "október", "nóvember", "desember",
];
function uiDate(iso) {
  const d = new Date(iso);
  return `${d.getDate()}. ${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
}
function expectedHead(statusLabel, iso) {
  return `Staðfest eftir endurgreiningu. Fyrri ákvörðun: ${statusLabel} ${uiDate(iso)} af ${REVIEWER}.`;
}

const LABELS = {
  candidateTitle: "Fyrri ákvörðun úr eldri greiningu",
  needsTitle: "Fyrri ákvörðun — þarf staðfestingu",
  confirm: "Staðfesta fyrri ákvörðun",
  prefill: "Nota sem drög",
  dirty: "Óvistuð yfirferð",
  discard: "Henda breytingum",
  saved: "Yfirferð vistuð.",
  blocked:
    "Óvistuð athugasemd — vistaðu eða hentu henni áður en þú skiptir um athugasemd.",
  statusAccepted: "Samþykkt",
  statusDeferred: "Frestað",
  statusRejected: "Hafnað",
  statusUnreviewed: "Óyfirfarið",
};

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function resolvePlaywrightCore() {
  const candidates = [
    process.env.KILO_PLAYWRIGHT_CORE,
    join(desktop, "node_modules", "playwright-core"),
    process.env.LOCALAPPDATA &&
      join(process.env.LOCALAPPDATA, "Programs", "Antigravity", "resources", "app", "node_modules", "playwright-core"),
    process.env.LOCALAPPDATA &&
      join(process.env.LOCALAPPDATA, "Programs", "Antigravity IDE", "resources", "app", "node_modules", "playwright-core"),
    process.env.LOCALAPPDATA &&
      join(process.env.LOCALAPPDATA, "Programs", "Microsoft VS Code", "6a44c352bd", "resources", "app", "node_modules", "playwright-core"),
    process.env.LOCALAPPDATA &&
      join(process.env.LOCALAPPDATA, "Programs", "Microsoft VS Code", "resources", "app", "node_modules", "playwright-core"),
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
    task: "PHASE 3C-1 previous-decision banner native acceptance",
    environment: "actual Tauri/WebView2 source development app (debug), CDP via Playwright, isolated roots",
    target: targetReport,
    app_url: page.url(),
    fixture: {
      project_id: PROJECT,
      run_a: fixture.run_a,
      run_b: fixture.run_b,
      findings_total: fixture.findings_total,
      carry: fixture.carry,
      keys: {
        accepted: KEY_ACCEPTED,
        deferred: KEY_DEFERRED,
        rejected: KEY_REJECTED,
        evidence_changed: KEY_EVIDENCE,
      },
    },
    journeys: {},
    diagnostics: { consoleErrors: [], consoleWarnings: [], pageErrors: [], requestFailures: [], dialogs: 0 },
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
    await sleep(250);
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
    await sleep(300);
  };

  const clickReviewRow = async (key) => {
    const clicked = await page.evaluate((wanted) => {
      const row = document.querySelector(`.review-layout .list-item[data-finding-key="${wanted}"]`);
      if (!row) return false;
      row.scrollIntoView({ block: "center" });
      row.click();
      return true;
    }, key);
    await sleep(350);
    return clicked;
  };

  const clickPanelButton = async (text) => {
    const clicked = await page.evaluate((label) => {
      const panel = document.querySelector(".review-panel");
      const button = [...(panel?.querySelectorAll("button") ?? [])].find(
        (el) => (el.textContent || "").trim() === label,
      );
      if (!button || button.disabled) return false;
      button.click();
      return true;
    }, text);
    await sleep(350);
    return clicked;
  };

  const toastTexts = () =>
    page.evaluate(() => [...document.querySelectorAll(".toast")].map((t) => (t.innerText || "").trim()));

  const dismissToasts = async () => {
    await page.evaluate(() => {
      for (const button of [...document.querySelectorAll(".toast .toast-close")]) button.click();
    });
    await sleep(120);
  };

  const reviewState = () =>
    page.evaluate((labels) => {
      const panel = document.querySelector(".review-panel");
      const banner = panel?.querySelector(".previous-decision") ?? null;
      const paragraphs = [...(banner?.querySelectorAll("p") ?? [])].map((p) =>
        (p.textContent || "").trim(),
      );
      const buttons = [...(banner?.querySelectorAll("button") ?? [])].map((b) => ({
        text: (b.textContent || "").trim(),
        disabled: Boolean(b.disabled),
        title: b.getAttribute("title") || "",
      }));
      const marker = [...(panel?.querySelectorAll(".badge") ?? [])].find(
        (el) => (el.textContent || "").trim() === labels.dirty,
      );
      const statusButtons = [...(panel?.querySelectorAll("button[data-review-status]") ?? [])];
      const activeStatus = statusButtons.find((b) => b.classList.contains("primary"))?.dataset.reviewStatus ?? null;
      const activeRow = document.querySelector(
        ".review-layout .list-item[data-finding-key].active",
      );
      const rowBadges = [...(activeRow?.querySelectorAll(".badge") ?? [])].map((el) =>
        (el.textContent || "").trim(),
      );
      const note = panel?.querySelector("textarea.review-note") ?? null;
      const badgeTexts = [...(panel?.querySelectorAll(".row .badge, .row.wrap .badge") ?? [])].map(
        (el) => (el.textContent || "").trim(),
      );
      return {
        activeKey: activeRow?.dataset.findingKey ?? null,
        mode: document.querySelector("#review-list-mode")?.value ?? null,
        listCountText: document.querySelector("#findings-count")?.textContent ?? null,
        banner: banner
          ? {
              present: true,
              title: (banner.querySelector("strong")?.textContent || "").trim(),
              paragraphs,
              previousNote: (banner.querySelector(".history-note")?.textContent || "").trim() || null,
              buttons,
              confirm: buttons.find((b) => b.text === labels.confirm) ?? null,
              prefill: buttons.find((b) => b.text === labels.prefill) ?? null,
            }
          : { present: false },
        dirtyMarkerVisible: Boolean(marker && getComputedStyle(marker).display !== "none"),
        noteValue: note?.value ?? null,
        activeStatus,
        rowBadges,
        badgeTexts,
        statusBadgeText: badgeTexts.find((t) =>
          [labels.statusAccepted, labels.statusDeferred, labels.statusRejected, labels.statusUnreviewed].includes(t),
        ) ?? null,
      };
    }, LABELS);

  const waitBanner = async (title) => {
    await waitFor(
      (wanted) => {
        const banner = document.querySelector(".review-panel .previous-decision");
        return Boolean(banner && (banner.querySelector("strong")?.textContent || "").trim() === wanted);
      },
      title,
      30000,
    );
    await sleep(120);
  };

  const waitBannerGone = async () => {
    await waitFor(
      () => !document.querySelector(".review-panel .previous-decision"),
      null,
      30000,
    );
    await sleep(150);
  };

  const waitSaved = async () => {
    await waitFor(
      (label) => [...document.querySelectorAll(".toast")].some((t) => (t.innerText || "").includes(label)),
      LABELS.saved,
      30000,
    );
    await sleep(200);
  };

  const waitDirty = async () => {
    await waitFor(
      (label) => {
        const panel = document.querySelector(".review-panel");
        const marker = [...(panel?.querySelectorAll(".badge") ?? [])].find(
          (el) => (el.textContent || "").trim() === label,
        );
        return Boolean(marker && getComputedStyle(marker).display !== "none");
      },
      LABELS.dirty,
    );
    await sleep(100);
  };

  const typeNote = async (text) => {
    await page.evaluate(() => document.querySelector("textarea.review-note")?.focus());
    await page.keyboard.type(text, { delay: 2 });
    await sleep(150);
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
  await page.waitForFunction(
    (wanted) => {
      const text = document.querySelector("#findings-count")?.textContent || "";
      const parts = text.split("/").map((part) => part.trim());
      return parts.length === 2 && Number(parts[1]) === wanted;
    },
    fixture.findings_total,
    { timeout: 120000 },
  );
  await sleep(300);
  await setListMode("all");
  await sleep(300);

  const acceptedHead = expectedHead(LABELS.statusAccepted, acceptedFinding.previous_decision.reviewed_at);
  const deferredHead = expectedHead(LABELS.statusDeferred, deferredFinding.previous_decision.reviewed_at);

  // Journey 1: accepted candidate banner, dirty guard, one-click confirm.
  await clickReviewRow(KEY_ACCEPTED);
  await waitBanner(LABELS.candidateTitle);
  const j1 = await reviewState();
  await dismissToasts();
  await typeNote("phase3c1 dirty draft");
  await waitDirty();
  const j1Dirty = await reviewState();
  const guardBefore = await reviewState();
  await dismissToasts();
  await clickReviewRow(KEY_DEFERRED);
  const guardToasts = await toastTexts();
  const guardAfter = await reviewState();
  const guardPass =
    guardAfter.activeKey === guardBefore.activeKey &&
    guardToasts.some((t) => t.includes(LABELS.blocked));
  await dismissToasts();
  await clickPanelButton(LABELS.discard);
  await waitFor(() => {
    const panel = document.querySelector(".review-panel");
    const marker = [...(panel?.querySelectorAll(".badge") ?? [])].find(
      (el) => (el.textContent || "").trim() === "Óvistuð yfirferð",
    );
    return !marker || getComputedStyle(marker).display === "none";
  }, null, 15000);
  await sleep(150);
  const confirmClicked = await clickPanelButton(LABELS.confirm);
  await waitSaved();
  await waitBannerGone();
  const j1Saved = await reviewState();
  const savedAcceptedNote = j1Saved.noteValue;
  result.journeys["1-accepted-candidate"] = {
    pass:
      j1.banner.present &&
      j1.banner.title === LABELS.candidateTitle &&
      j1.banner.paragraphs.some((p) => p.includes(`${LABELS.statusAccepted} ${uiDate(acceptedFinding.previous_decision.reviewed_at)} af ${REVIEWER}`)) &&
      j1.banner.previousNote === PREVIOUS_NOTES.accepted &&
      Boolean(j1.banner.confirm && !j1.banner.confirm.disabled) &&
      j1Dirty.dirtyMarkerVisible === true &&
      Boolean(j1Dirty.banner.confirm && j1Dirty.banner.confirm.disabled) &&
      j1Dirty.banner.confirm.title.includes("Vistaðu eða hentu óvistuðum breytingum fyrst.") &&
      guardPass &&
      confirmClicked &&
      !j1Saved.banner.present &&
      j1Saved.activeStatus === "accepted" &&
      savedAcceptedNote === `${acceptedHead}\n${PREVIOUS_NOTES.accepted}`,
    banner_title: j1.banner.title,
    body_has_status_date_reviewer: j1.banner.paragraphs,
    previous_note_shown: j1.banner.previousNote,
    confirm_enabled_clean: Boolean(j1.banner.confirm && !j1.banner.confirm.disabled),
    dirty_confirm_disabled: Boolean(j1Dirty.banner.confirm && j1Dirty.banner.confirm.disabled),
    dirty_title: j1Dirty.banner.confirm?.title ?? null,
    dirty_switch_blocked: guardPass,
    confirm_clicked: confirmClicked,
    banner_after_save: j1Saved.banner.present,
    saved_status: j1Saved.activeStatus,
    saved_note: savedAcceptedNote,
    list_row_badges: j1Saved.rowBadges,
  };

  // The accepted row now shows Samþykkt in the list (all mode).
  const acceptedListBadge = j1Saved.rowBadges.includes(LABELS.statusAccepted);

  // Journey 2: deferred candidate confirms the same way.
  await dismissToasts();
  await clickReviewRow(KEY_DEFERRED);
  await waitBanner(LABELS.candidateTitle);
  const j2 = await reviewState();
  const deferredClicked = await clickPanelButton(LABELS.confirm);
  await waitSaved();
  await waitBannerGone();
  const j2Saved = await reviewState();
  const savedDeferredNote = j2Saved.noteValue;
  result.journeys["2-deferred-candidate"] = {
    pass:
      j2.banner.present &&
      j2.banner.title === LABELS.candidateTitle &&
      j2.banner.paragraphs.some((p) => p.includes(`${LABELS.statusDeferred} ${uiDate(deferredFinding.previous_decision.reviewed_at)} af ${REVIEWER}`)) &&
      Boolean(j2.banner.confirm && !j2.banner.confirm.disabled) &&
      deferredClicked &&
      !j2Saved.banner.present &&
      j2Saved.activeStatus === "deferred" &&
      j2Saved.rowBadges.includes(LABELS.statusDeferred) &&
      savedDeferredNote === `${deferredHead}\n${PREVIOUS_NOTES.deferred}`,
    body_has_status_date_reviewer: j2.banner.paragraphs,
    confirm_clicked: deferredClicked,
    banner_after_save: j2Saved.banner.present,
    saved_status: j2Saved.activeStatus,
    saved_note: savedDeferredNote,
    list_row_badges: j2Saved.rowBadges,
  };

  // Journey 3: rejected previous decision -> needs confirmation, no confirm,
  // prefill is a draft only.
  await dismissToasts();
  await clickReviewRow(KEY_REJECTED);
  await waitBanner(LABELS.needsTitle);
  const j3 = await reviewState();
  const prefillClicked = await clickPanelButton(LABELS.prefill);
  await waitDirty();
  const j3Draft = await reviewState();
  const savedToasts = await toastTexts();
  await clickPanelButton(LABELS.discard);
  await waitFor(() => {
    const panel = document.querySelector(".review-panel");
    const marker = [...(panel?.querySelectorAll(".badge") ?? [])].find(
      (el) => (el.textContent || "").trim() === "Óvistuð yfirferð",
    );
    return !marker || getComputedStyle(marker).display === "none";
  }, null, 15000);
  await sleep(150);
  const j3AfterDiscard = await reviewState();
  result.journeys["3-rejected-needs-prefill"] = {
    pass:
      j3.banner.present &&
      j3.banner.title === LABELS.needsTitle &&
      j3.banner.paragraphs.some((p) => p.includes(`${LABELS.statusRejected} ${uiDate(rejectedFinding.previous_decision.reviewed_at)} af ${REVIEWER}`)) &&
      j3.banner.paragraphs.some((p) => p.includes("Hafnað eða leyst áður. Slíkar ákvarðanir flytjast aldrei sjálfkrafa yfir.")) &&
      !j3.banner.confirm &&
      Boolean(j3.banner.prefill && !j3.banner.prefill.disabled) &&
      prefillClicked &&
      j3Draft.dirtyMarkerVisible === true &&
      j3Draft.activeStatus === "rejected" &&
      (j3Draft.noteValue || "").startsWith("Staðfest eftir endurgreiningu. Fyrri ákvörðun: Hafnað ") &&
      !savedToasts.some((t) => t.includes(LABELS.saved)) &&
      j3Draft.statusBadgeText === LABELS.statusUnreviewed &&
      !j3AfterDiscard.dirtyMarkerVisible,
    title: j3.banner.title,
    paragraphs: j3.banner.paragraphs,
    confirm_present: Boolean(j3.banner.confirm),
    prefill_present: Boolean(j3.banner.prefill),
    prefill_clicked: prefillClicked,
    draft_dirty: j3Draft.dirtyMarkerVisible,
    draft_status: j3Draft.activeStatus,
    draft_note: j3Draft.noteValue,
    saved_toast_seen: savedToasts.some((t) => t.includes(LABELS.saved)),
    persisted_status_while_draft: j3Draft.statusBadgeText,
    discarded: !j3AfterDiscard.dirtyMarkerVisible,
  };

  // Journey 4: changed evidence -> needs confirmation with the exact reason.
  await dismissToasts();
  await clickReviewRow(KEY_EVIDENCE);
  await waitBanner(LABELS.needsTitle);
  const j4 = await reviewState();
  result.journeys["4-evidence-changed-needs"] = {
    pass:
      j4.banner.present &&
      j4.banner.title === LABELS.needsTitle &&
      j4.banner.paragraphs.some((p) => p.includes(`${LABELS.statusAccepted} ${uiDate(evidenceFinding.previous_decision.reviewed_at)} af ${REVIEWER}`)) &&
      j4.banner.paragraphs.some((p) => p.includes("Sönnunargögn athugasemdarinnar breyttust.")) &&
      !j4.banner.confirm &&
      Boolean(j4.banner.prefill),
    title: j4.banner.title,
    paragraphs: j4.banner.paragraphs,
    confirm_present: Boolean(j4.banner.confirm),
    prefill_present: Boolean(j4.banner.prefill),
  };

  result.list_accepted_badge = acceptedListBadge;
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
    failed: journeys.filter((j) => !j.pass).map((j) => Object.keys(result.journeys).find((k) => result.journeys[k] === j)),
    accepted_list_badge: acceptedListBadge,
    diagnostics_clean: result.diagnostics_clean,
    pass: journeys.every((j) => j.pass) && acceptedListBadge && result.diagnostics_clean,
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
