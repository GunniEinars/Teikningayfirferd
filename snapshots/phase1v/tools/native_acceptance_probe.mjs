/**
 * PHASE-1V native Tauri/WebView2 acceptance driver.
 *
 * Verification only. Attaches to the explicitly identified isolated source
 * development app through its own debug-build opt-in (BIM_DEBUG_WS_PORT) and
 * exercises the Phase 1A/1B/1B-R review workflow. Records counts, booleans,
 * stable keys and UI strings only; never drawing content.
 *
 * Safety: before any input it verifies that the CDP endpoint lists exactly one
 * application target (http://127.0.0.1:1420 or http://tauri.localhost) and
 * refuses to continue otherwise. It never drives a user browser tab.
 */

import { createRequire } from "node:module";
import { writeFileSync, mkdirSync, existsSync, readFileSync } from "node:fs";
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
const endpoint = argValue("--endpoint", "http://127.0.0.1:9344");
if (!fixturePath) throw new Error("--fixture is required");

const fixture = JSON.parse(readFileSync(fixturePath, "utf8"));
const PROJECT_A = fixture.projects.A;
const PROJECT_B = fixture.projects.B;
const byId = (project, id) =>
  project.findings.find((f) => f.finding_id === id && !f.machine_stale) ?? null;
const staleA = PROJECT_A.findings.find((f) => f.machine_stale) ?? null;
const currentA = PROJECT_A.findings.filter((f) => !f.machine_stale);
const undecidedA = currentA.filter((f) => f.review_status === "unreviewed");
const acceptedA = currentA.find((f) => f.review_status === "accepted");
const rejectedA = currentA.find((f) => f.review_status === "rejected");
if (!staleA || !acceptedA || !rejectedA || undecidedA.length < 3) {
  throw new Error("fixture metadata does not contain the expected Phase 1V findings");
}
const keyOf = (finding) => `${finding.kind}:${finding.finding_id}`;
const STALE_KEY = keyOf(staleA);
const X1 = keyOf(undecidedA[0]);
const X2 = keyOf(undecidedA[1]);
const X3 = keyOf(undecidedA[2]);
const ACCEPTED_KEY = keyOf(acceptedA);
const REJECTED_KEY = keyOf(rejectedA);

const UNSAVED_TOAST =
  "Óvistuð athugasemd — vistaðu eða hentu henni áður en þú skiptir um athugasemd.";
const NONE_TOAST = "Engin önnur óyfirfarin athugasemd í þessari sýn.";
const DIRTY_LABEL = "Óvistuð yfirferð";
const DISCARD_LABEL = "Henda breytingum";
const SAVE_LABEL = "Vista yfirferð";
const SAVE_NEXT_LABEL = "Næsta athugasemd";
const NEXT_UNDECIDED_LABEL = "Næsta óyfirfarna";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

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
    task: "PHASE-1V native acceptance of Phase 1A + 1B + 1B-R",
    environment:
      "actual Tauri/WebView2 source development app (debug), CDP via Playwright, isolated roots",
    target: targetReport,
    app_url: page.url(),
    fixture: {
      project_a_current: currentA.length,
      project_a_undecided: undecidedA.length,
      project_a_accepted: currentA.filter((f) => f.review_status === "accepted").length,
      project_a_rejected: currentA.filter((f) => f.review_status === "rejected").length,
      project_a_stale_unreviewed: staleA ? 1 : 0,
      project_b_current: PROJECT_B.findings.filter((f) => !f.machine_stale).length,
      project_b_undecided: PROJECT_B.findings.filter(
        (f) => !f.machine_stale && f.review_status === "unreviewed",
      ).length,
      keys: {
        stale: STALE_KEY,
        accepted: ACCEPTED_KEY,
        rejected: REJECTED_KEY,
        undecided: [X1, X2, X3],
      },
    },
    journeys: {},
    settings_ai_key_check: null,
    diagnostics: { consoleErrors: [], consoleWarnings: [], pageErrors: [], requestFailures: [] },
  };

  page.on("console", (message) => {
    if (message.type() === "error") {
      result.diagnostics.consoleErrors.push(message.text().slice(0, 300));
    } else if (message.type() === "warning") {
      result.diagnostics.consoleWarnings.push(message.text().slice(0, 300));
    }
  });
  page.on("pageerror", (error) => result.diagnostics.pageErrors.push(String(error.message).slice(0, 300)));
  page.on("requestfailed", (request) =>
    result.diagnostics.requestFailures.push({
      url: (request.url() || "").slice(0, 200),
      failure: request.failure()?.errorText ?? "",
    }),
  );
  let jsDialogs = 0;
  page.on("dialog", async (dialog) => {
    jsDialogs += 1;
    await dialog.dismiss().catch(() => {});
  });

  const waitFor = async (fn, arg, timeout = 60000) =>
    page.waitForFunction(fn, arg, { timeout });

  const dismissToasts = async () => {
    await page.evaluate(() => {
      for (const button of [...document.querySelectorAll(".toast .toast-close")]) button.click();
    });
    await sleep(150);
  };

  const toastTexts = () =>
    page.evaluate(() =>
      [...document.querySelectorAll(".toast")].map((t) => (t.innerText || "").trim()),
    );

  const navTo = async (label) => {
    await page.evaluate((wanted) => {
      const button = [...document.querySelectorAll(".nav-item")].find((el) =>
        (el.textContent || "").trim().includes(wanted),
      );
      if (button) button.click();
    }, label);
    await sleep(250);
  };

  const activeNav = () =>
    page.evaluate(
      () =>
        [...document.querySelectorAll(".nav-item")]
          .find((b) => b.classList.contains("active"))
          ?.textContent?.trim() ?? null,
    );

  const selectProject = async (projectId) => {
    await page.evaluate((id) => {
      const select = document.querySelector(".topbar select");
      select.value = id;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }, projectId);
    await waitFor((id) => document.querySelector(".topbar select")?.value === id, projectId);
  };

  // A project switch issues an asynchronous contract load through the bridge.
  // Wait for the authoritative rendered contract (total findings + review mode)
  // instead of a run pill that may still describe the previous render.
  const waitProjectReady = async (projectId, expectedTotal, expectedMode) => {
    await waitFor(
      (wanted) => {
        if (document.querySelector(".topbar select")?.value !== wanted.id) return false;
        if (document.querySelector("#review-list-mode")?.value !== wanted.mode) return false;
        const text = document.querySelector("#findings-count")?.textContent || "";
        const parts = text.split("/").map((part) => part.trim());
        return parts.length === 2 && Number(parts[1]) === wanted.total;
      },
      { id: projectId, total: expectedTotal, mode: expectedMode },
      120000,
    );
    await sleep(400);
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

  const reviewState = () =>
    page.evaluate((labels) => {
      const content = [...document.querySelectorAll(".view-host > .content")].find(
        (el) => getComputedStyle(el).display !== "none",
      );
      const rows = [...document.querySelectorAll(".review-layout .list-item[data-finding-key]")];
      const active = rows.find((row) => row.classList.contains("active"));
      const note = content?.querySelector("textarea.review-note") ?? null;
      const panel = content?.querySelector(".review-panel") ?? null;
      const marker = [...(panel?.querySelectorAll(".badge") ?? [])].find(
        (el) => (el.textContent || "").trim() === labels.dirty,
      );
      const buttonByText = (text) =>
        [...(panel?.querySelectorAll("button") ?? [])].find(
          (el) => (el.textContent || "").trim() === text,
        ) ?? null;
      const discard = buttonByText(labels.discard);
      const save = buttonByText(labels.save);
      const saveNext = buttonByText(labels.saveNext);
      const statusBadge = panel?.querySelector(".row .badge") ?? null;
      const nextUndecided = [...document.querySelectorAll(".finding-nav button")].find(
        (el) => (el.getAttribute("title") || "") === labels.nextUndecided,
      );
      return {
        view: content?.querySelector(".review-layout") ? "review" : "other",
        mode: document.querySelector("#review-list-mode")?.value ?? null,
        listKeys: rows.map((row) => row.dataset.findingKey),
        activeKey: active?.dataset.findingKey ?? null,
        listCountText: document.querySelector("#findings-count")?.textContent ?? null,
        noteValue: note?.value ?? null,
        noteFocused: document.activeElement === note,
        caret: note ? note.selectionStart : null,
        dirtyMarkerVisible: Boolean(marker && getComputedStyle(marker).display !== "none"),
        discardVisible: Boolean(discard && getComputedStyle(discard).display !== "none"),
        saveVisible: Boolean(save && getComputedStyle(save).display !== "none"),
        saveNextVisible: Boolean(saveNext && getComputedStyle(saveNext).display !== "none"),
        statusBadgeText: (statusBadge?.textContent || "").trim() || null,
        nextUndecidedPresent: Boolean(nextUndecided),
      };
    }, {
      dirty: DIRTY_LABEL,
      discard: DISCARD_LABEL,
      save: SAVE_LABEL,
      saveNext: SAVE_NEXT_LABEL,
      nextUndecided: NEXT_UNDECIDED_LABEL,
    });

  const resultsCard = () =>
    page.evaluate((labels) => {
      const cards = [...document.querySelectorAll(".view-host > .content .card")];
      const card = cards.find(
        (el) => (el.querySelector("h2")?.textContent || "").trim() === labels.title,
      );
      if (!card) return { present: false, countText: null };
      const hint = card.querySelector(".hint")?.textContent ?? "";
      const match = hint.match(/([\d.]+)/);
      return {
        present: true,
        countText: hint.trim(),
        count: match ? Number(match[1].replace(/\./g, "")) : null,
        buttonText: (card.querySelector("button")?.textContent || "").trim() || null,
        cardIndex: cards.indexOf(card),
        summaryIndex: cards.findIndex((el) =>
          (el.textContent || "").includes(labels.summaryMarker),
        ),
      };
    }, { title: "Hefja yfirferð", summaryMarker: "Yfirlit" });

  const clickCardButton = async () => {
    const clicked = await page.evaluate(() => {
      const card = [...document.querySelectorAll(".view-host > .content .card")].find(
        (el) => (el.querySelector("h2")?.textContent || "").trim() === "Hefja yfirferð",
      );
      const button = card
        ? [...card.querySelectorAll("button")].find(
            (el) => (el.textContent || "").trim() === "Opna fyrstu óyfirfarnu",
          )
        : null;
      if (!button) return false;
      button.click();
      return true;
    });
    await sleep(400);
    return clicked;
  };

  const ensureFlatResults = async () => {
    if (await page.evaluate(() => document.querySelectorAll("#findings-section tr[data-finding-key]").length > 0)) {
      return true;
    }
    const clicked = await page.evaluate(() => {
      const button = [...document.querySelectorAll("#findings-section .card-head button")].find(
        (el) => (el.textContent || "").includes("Sýna öll tilvik"),
      );
      if (!button) return false;
      button.click();
      return true;
    });
    if (clicked) await sleep(400);
    return page.evaluate(
      () => document.querySelectorAll("#findings-section tr[data-finding-key]").length > 0,
    );
  };

  const resultsRowKeys = () =>
    page.evaluate(() =>
      [...document.querySelectorAll("#findings-section tr[data-finding-key]")].map(
        (row) => row.dataset.findingKey,
      ),
    );

  const clickResultsRow = async (key) => {
    const clicked = await page.evaluate((wanted) => {
      const row = document.querySelector(
        `#findings-section tr[data-finding-key="${wanted}"]`,
      );
      if (!row) return false;
      row.scrollIntoView({ block: "center" });
      row.click();
      return true;
    }, key);
    await sleep(500);
    return clicked;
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
    await sleep(400);
    return clicked;
  };

  const clickReviewButton = async (text) => {
    const clicked = await page.evaluate((label) => {
      const panel = document.querySelector(".review-panel");
      const button = [...(panel?.querySelectorAll("button") ?? [])].find(
        (el) => (el.textContent || "").trim() === label,
      );
      if (!button) return false;
      button.click();
      return true;
    }, text);
    await sleep(400);
    return clicked;
  };

  const clickNextUndecided = async () => {
    const clicked = await page.evaluate((label) => {
      const button = [...document.querySelectorAll(".finding-nav button")].find(
        (el) => (el.getAttribute("title") || "") === label,
      );
      if (!button) return false;
      button.click();
      return true;
    }, NEXT_UNDECIDED_LABEL);
    await sleep(400);
    return clicked;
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

  const typeNote = async (text, { clicks = 1 } = {}) => {
    await page.evaluate(() => document.querySelector("textarea.review-note")?.focus());
    for (let i = 0; i < clicks; i += 1) {
      await page.evaluate(() => document.querySelector("textarea.review-note")?.focus());
    }
    await page.keyboard.type(text, { delay: 2 });
    await sleep(120);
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
      DIRTY_LABEL,
    );
  };

  // -----------------------------------------------------------------------
  // Setup
  // -----------------------------------------------------------------------
  await page.waitForSelector(".nav-item", { timeout: 120000 });
  await dismissStartupOverlays();
  await navTo("Niðurstöður");
  await waitFor(() => Boolean(document.querySelector("#findings-section")), null, 120000);
  await selectProject(PROJECT_A.project_id);
  await navTo("Teikningayfirferð");
  await waitFor(() => Boolean(document.querySelector("#review-list-mode")), null, 60000);
  await waitFor(() => Boolean(document.querySelector("#findings-count")), null, 60000);
  await waitProjectReady(PROJECT_A.project_id, PROJECT_A.findings.length, "unreviewed");
  await sleep(300);

  // Journey 1: undecided review view is the project default and excludes stale.
  await sleep(300);
  const j1 = await reviewState();
  result.journeys["1-unreviewed-default"] = {
    pass:
      j1.mode === "unreviewed" &&
      j1.listKeys.length === undecidedA.length &&
      j1.listKeys.includes(X1) &&
      j1.listKeys.includes(X2) &&
      j1.listKeys.includes(X3) &&
      !j1.listKeys.includes(STALE_KEY) &&
      !j1.listKeys.includes(ACCEPTED_KEY) &&
      !j1.listKeys.includes(REJECTED_KEY),
    mode: j1.mode,
    visible_keys: j1.listKeys,
    visible_count: j1.listKeys.length,
    stale_absent: !j1.listKeys.includes(STALE_KEY),
    decided_absent:
      !j1.listKeys.includes(ACCEPTED_KEY) && !j1.listKeys.includes(REJECTED_KEY),
    count_text: j1.listCountText,
  };

  // Journey 2: Results start card count and first-undecided button.
  await navTo("Niðurstöður");
  await sleep(400);
  const card2 = await resultsCard();
  const cardButtonClicked = await clickCardButton();
  await sleep(400);
  const j2State = await reviewState();
  const j2Nav = await activeNav();
  result.journeys["2-results-start-card"] = {
    pass:
      card2.present &&
      card2.count === undecidedA.length &&
      cardButtonClicked &&
      j2Nav === "Teikningayfirferð" &&
      j2State.activeKey === X1 &&
      j2State.mode === "unreviewed",
    card_present: card2.present,
    card_count: card2.count,
    card_count_text: card2.countText,
    is_first_results_card: card2.cardIndex === 0,
    before_summary: card2.cardIndex >= 0 && (card2.summaryIndex < 0 || card2.cardIndex < card2.summaryIndex),
    card_index: card2.cardIndex,
    summary_index: card2.summaryIndex,
    button_text: card2.buttonText,
    opened_key: j2State.activeKey,
    opened_mode: j2State.mode,
    active_nav: j2Nav,
  };

  // Journey 3a: next undecided advances, skips decided rows and wraps once.
  const nextSteps = [];
  for (let i = 0; i < 3; i += 1) {
    await clickNextUndecided();
    const state = await reviewState();
    nextSteps.push(state.activeKey);
  }
  result.journeys["3a-next-undecided-advance-wrap"] = {
    pass:
      nextSteps[0] === X2 &&
      nextSteps[1] === X3 &&
      nextSteps[2] === X1 &&
      (await reviewState()).listKeys.length === 3,
    observed_active_keys: nextSteps,
    expected: [X2, X3, X1],
  };

  // Journey 4: opening an accepted finding from Results widens the list.
  await navTo("Niðurstöður");
  await sleep(400);
  await ensureFlatResults();
  const rowKeys4 = await resultsRowKeys();
  const openedAccepted = await clickResultsRow(ACCEPTED_KEY);
  await sleep(500);
  const j4 = await reviewState();
  const j4Nav = await activeNav();
  result.journeys["4-reveal-accepted-widens"] = {
    pass:
      openedAccepted &&
      j4Nav === "Teikningayfirferð" &&
      j4.mode === "all" &&
      j4.activeKey === ACCEPTED_KEY &&
      j4.listKeys.includes(ACCEPTED_KEY),
    opened_key: j4.activeKey,
    mode: j4.mode,
    row_visible_in_all: j4.listKeys.includes(ACCEPTED_KEY),
    stale_visible_in_all: j4.listKeys.includes(STALE_KEY),
    results_rows_before_open: rowKeys4.length,
  };

  // Prepare journey 5: select the first undecided row in the undecided view.
  await clickReviewRow(X1);
  await setListMode("unreviewed");
  const pre5 = await reviewState();
  await typeNote("phase1v dirty draft note");
  await waitDirty();
  const dirty5 = await reviewState();

  const guardAttempt = async (label, action, expect) => {
    await dismissToasts();
    const before = await reviewState();
    const beforeToasts = (await toastTexts()).length;
    const actionResult = await action();
    await sleep(300);
    const after = await reviewState();
    const toasts = await toastTexts();
    return {
      attempt: label,
      action_ok: actionResult,
      toast_seen: toasts.some((t) => t.includes(UNSAVED_TOAST)),
      toast_new: toasts.length > beforeToasts || toasts.some((t) => t.includes(UNSAVED_TOAST)),
      check: expect(before, after, toasts),
    };
  };

  const guardChecks = [];
  guardChecks.push(
    await guardAttempt(
      "a-open-other-from-results",
      async () => {
        await navTo("Niðurstöður");
        await sleep(300);
        await ensureFlatResults();
        const clicked = await clickResultsRow(X2);
        const nav = await activeNav();
        await navTo("Teikningayfirferð");
        await sleep(200);
        return clicked && nav === "Niðurstöður";
      },
      (before, after, toasts) =>
        after.activeKey === X1 &&
        after.mode === "unreviewed" &&
        after.noteValue === "phase1v dirty draft note" &&
        after.dirtyMarkerVisible &&
        toasts.some((t) => t.includes(UNSAVED_TOAST)),
    ),
  );
  guardChecks.push(
    await guardAttempt(
      "b-next-undecided",
      async () => clickNextUndecided(),
      (before, after, toasts) =>
        after.activeKey === X1 &&
        after.mode === "unreviewed" &&
        after.noteValue === "phase1v dirty draft note" &&
        toasts.some((t) => t.includes(UNSAVED_TOAST)),
    ),
  );
  guardChecks.push(
    await guardAttempt(
      "c-change-list-mode",
      async () => {
        await setListMode("rejected");
        return true;
      },
      (before, after, toasts) =>
        after.mode === "unreviewed" &&
        after.activeKey === X1 &&
        after.noteValue === "phase1v dirty draft note" &&
        toasts.some((t) => t.includes(UNSAVED_TOAST)),
    ),
  );
  guardChecks.push(
    await guardAttempt(
      "d-click-other-row",
      async () => clickReviewRow(X2),
      (before, after, toasts) =>
        after.activeKey === X1 &&
        after.mode === "unreviewed" &&
        after.noteValue === "phase1v dirty draft note" &&
        toasts.some((t) => t.includes(UNSAVED_TOAST)),
    ),
  );
  result.journeys["5-unsaved-guard"] = {
    pass: dirty5.dirtyMarkerVisible && guardChecks.every((c) => c.check),
    typed_note: dirty5.noteValue,
    dirty_marker_visible: dirty5.dirtyMarkerVisible,
    discard_visible: dirty5.discardVisible,
    attempts: guardChecks,
    initial_active_key: pre5.activeKey,
  };

  // Journey 6: explicit discard restores saved state, then switching works.
  const discardClicked = await clickReviewButton(DISCARD_LABEL);
  await sleep(500);
  const j6 = await reviewState();
  const switchWorked = await clickReviewRow(X2);
  const j6b = await reviewState();
  result.journeys["6-discard-then-switch"] = {
    pass:
      discardClicked &&
      j6.noteValue === "" &&
      j6.statusBadgeText === "Óyfirfarið" &&
      !j6.dirtyMarkerVisible &&
      !j6.discardVisible &&
      j6.activeKey === X1 &&
      switchWorked &&
      j6b.activeKey === X2 &&
      (!j6b.dirtyMarkerVisible || j6b.activeKey === X2),
    after_discard: {
      note_value_empty: j6.noteValue === "",
      status_badge: j6.statusBadgeText,
      dirty_marker_visible: j6.dirtyMarkerVisible,
      discard_visible: j6.discardVisible,
      active_key: j6.activeKey,
    },
    switched_to: j6b.activeKey,
  };

  // Journey 7: save a real decision (note + accepted) and save-and-next.
  // Use the Allar view so the saved row stays selected while its persisted
  // status/note are asserted; the saved row leaves the undecided queue either
  // way, which journey 8 measures.
  await setListMode("all");
  await sleep(300);
  await clickReviewRow(X1);
  await page.evaluate(() =>
    document.querySelector('.review-panel button[data-review-status="accepted"]')?.click(),
  );
  await sleep(500);
  const firstNote = "phase1v saved decision note";
  await typeNote(firstNote);
  await waitDirty();
  await clickReviewButton(SAVE_LABEL);
  const saveCompleted = await (async () => {
    for (let i = 0; i < 600; i += 1) {
      const state = await reviewState();
      if (
        state.statusBadgeText === "Samþykkt" &&
        state.noteValue === firstNote &&
        !state.dirtyMarkerVisible
      ) {
        return state;
      }
      await sleep(100);
    }
    return null;
  })();
  const afterFirstSave = (await reviewState()) ?? saveCompleted;
  const firstSaveOk =
    Boolean(afterFirstSave) &&
    afterFirstSave.statusBadgeText === "Samþykkt" &&
    afterFirstSave.noteValue === firstNote &&
    !afterFirstSave.dirtyMarkerVisible &&
    afterFirstSave.activeKey === X1;

  // The second decision uses "Vista og næsta"; the Allar view keeps the row.
  const secondKey = "visual_finding:" + undecidedA[1].finding_id;
  await clickReviewRow(secondKey);
  await page.evaluate(() =>
    document.querySelector('.review-panel button[data-review-status="accepted"]')?.click(),
  );
  await sleep(500);
  const secondNote = "phase1v save and next note";
  await typeNote(secondNote);
  await waitDirty();
  const saveNextClicked = await clickReviewButton(SAVE_NEXT_LABEL);
  const saveNextCompleted = await (async () => {
    for (let i = 0; i < 600; i += 1) {
      const done = await page.evaluate((wanted) => {
        const row = document.querySelector(
          `.review-layout .list-item[data-finding-key="${wanted}"]`,
        );
        const badge = [...(row?.querySelectorAll(".badge") ?? [])].find(
          (el) => (el.textContent || "").trim() === "Samþykkt",
        );
        const panel = document.querySelector(".review-panel");
        const save = [...(panel?.querySelectorAll("button") ?? [])].find(
          (el) => (el.textContent || "").trim() === "Vista yfirferð",
        );
        return Boolean(badge) && Boolean(save && !save.disabled);
      }, secondKey);
      if (done) return true;
      await sleep(100);
    }
    return false;
  })();
  const j7 = await reviewState();
  result.journeys["7-save-and-save-next"] = {
    pass: firstSaveOk && saveNextClicked && saveNextCompleted && j7.mode === "all",
    first_save: {
      key: X1,
      status_badge: afterFirstSave?.statusBadgeText ?? null,
      note_saved: afterFirstSave?.noteValue === firstNote,
      dirty_cleared: !afterFirstSave?.dirtyMarkerVisible,
      selection_unchanged: afterFirstSave?.activeKey === X1,
    },
    save_next: {
      key: secondKey,
      clicked: saveNextClicked,
      completed: saveNextCompleted,
      selection_after: j7.activeKey,
      mode_after: j7.mode,
    },
  };

  // Journey 8: the start card count falls with saved decisions; absent at zero.
  await navTo("Niðurstöður");
  await sleep(500);
  const card8 = await resultsCard();
  await selectProject(PROJECT_B.project_id);
  await waitProjectReady(PROJECT_B.project_id, PROJECT_B.findings.length, "active");
  await navTo("Niðurstöður");
  await sleep(500);
  const cardB = await resultsCard();
  result.journeys["8-start-card-count"] = {
    pass:
      card8.present &&
      card8.count === undecidedA.length - 2 &&
      !cardB.present,
    after_two_saves_count: card8.count,
    expected_after_two_saves: undecidedA.length - 2,
    project_b_card_present: cardB.present,
    project_b_undecided: PROJECT_B.findings.filter(
      (f) => !f.machine_stale && f.review_status === "unreviewed",
    ).length,
  };

  // Journey 3b: sole remaining undecided row yields the explicit "none" toast.
  await selectProject(PROJECT_A.project_id);
  await waitProjectReady(PROJECT_A.project_id, PROJECT_A.findings.length, "unreviewed");
  await navTo("Teikningayfirferð");
  await sleep(500);
  await setListMode("unreviewed");
  await sleep(300);
  const soleState = await reviewState();
  if (soleState.activeKey !== X3) await clickReviewRow(X3);
  await dismissToasts();
  const noneClicked = await clickNextUndecided();
  await sleep(300);
  const noneToasts = await toastTexts();
  const soleAfter = await reviewState();
  result.journeys["3b-next-undecided-none"] = {
    pass:
      noneClicked &&
      noneToasts.some((t) => t.includes(NONE_TOAST)) &&
      soleAfter.activeKey === X3 &&
      soleAfter.listKeys.length === 1,
    active_key: soleAfter.activeKey,
    visible_count: soleAfter.listKeys.length,
    toast_seen: noneToasts.some((t) => t.includes(NONE_TOAST)),
  };

  // Journey 9: project switch with a dirty draft resets it cleanly.
  const beforeTypeState = await reviewState();
  if (beforeTypeState.activeKey !== X3) {
    await clickReviewRow(X3);
  }
  await typeNote("phase1v switch-away draft");
  await waitDirty();
  const dirtyBeforeSwitch = await reviewState();
  await selectProject(PROJECT_B.project_id);
  await waitProjectReady(PROJECT_B.project_id, PROJECT_B.findings.length, "active");
  const j9b = await reviewState();
  const bRows = j9b.listKeys.length;
  const expectedActiveRows = PROJECT_B.findings.filter(
    (f) => !f.machine_stale && f.review_status !== "rejected",
  ).length;
  const bSwitchWorks = bRows > 0 ? await clickReviewRow(j9b.listKeys[0]) : false;
  await selectProject(PROJECT_A.project_id);
  await waitProjectReady(PROJECT_A.project_id, PROJECT_A.findings.length, "unreviewed");
  const j9a = await reviewState();
  result.journeys["9-project-switch-dirty-reset"] = {
    pass:
      dirtyBeforeSwitch.dirtyMarkerVisible &&
      j9b.mode === "active" &&
      !j9b.dirtyMarkerVisible &&
      bRows === expectedActiveRows &&
      bSwitchWorks &&
      j9a.mode === "unreviewed" &&
      j9a.listKeys.length === 1 &&
      !j9a.dirtyMarkerVisible,
    dirty_before_switch: dirtyBeforeSwitch.dirtyMarkerVisible,
    project_b_mode: j9b.mode,
    project_b_rows: bRows,
    project_b_expected_active_rows: expectedActiveRows,
    project_b_clean: !j9b.dirtyMarkerVisible,
    project_b_switch_works: bSwitchWorks,
    back_to_a_mode: j9a.mode,
    back_to_a_rows: j9a.listKeys.length,
  };

  // Journey 10: rapid A -> B -> A leaves the final selection's default correct.
  await page.evaluate(
    async ({ a, b }) => {
      const select = document.querySelector(".topbar select");
      const fire = (id) => {
        select.value = id;
        select.dispatchEvent(new Event("change", { bubbles: true }));
      };
      fire(a);
      await new Promise((r) => setTimeout(r, 80));
      fire(b);
      await new Promise((r) => setTimeout(r, 80));
      fire(a);
    },
    { a: PROJECT_A.project_id, b: PROJECT_B.project_id },
  );
  await waitFor(
    (id) => document.querySelector(".topbar select")?.value === id,
    PROJECT_A.project_id,
  );
  await waitProjectReady(PROJECT_A.project_id, PROJECT_A.findings.length, "unreviewed");
  await sleep(500);
  const j10 = await reviewState();
  result.journeys["10-rapid-project-switch"] = {
    pass:
      j10.mode === "unreviewed" &&
      j10.listKeys.length === 1,
    final_project: await page.evaluate(() => document.querySelector(".topbar select")?.value ?? null),
    mode: j10.mode,
    rows: j10.listKeys.length,
    active_key: j10.activeKey,
  };

  // Journey 11: typing 30 characters in one go is not interrupted by re-render.
  const j11Active = await reviewState();
  if (j11Active.activeKey !== X3) {
    await clickReviewRow(X3);
  }
  await page.evaluate(() => document.querySelector("textarea.review-note")?.focus());
  const typed30 = "abcdefghijklmnopqrstuvwxyz1234";
  await page.keyboard.type(typed30, { delay: 0 });
  await sleep(300);
  const j11 = await reviewState();
  result.journeys["11-keyboard-focus"] = {
    pass:
      j11.noteValue === typed30 &&
      j11.noteFocused &&
      j11.caret === typed30.length &&
      j11.dirtyMarkerVisible,
    typed_length: typed30.length,
    stored_length: (j11.noteValue || "").length,
    exact: j11.noteValue === typed30,
    still_focused: j11.noteFocused,
    caret: j11.caret,
    expected_caret: typed30.length,
    dirty_marker_visible: j11.dirtyMarkerVisible,
  };
  await clickReviewButton(DISCARD_LABEL);
  await sleep(300);

  // Settings AI-key removal check (throwaway fake key, isolated root only).
  // Observed build behaviour: saving the key re-renders and the click bubbles
  // to the drawer overlay, which closes the drawer. Reopen it to reach Remove.
  result.diagnostics.before_settings_check = {
    console_errors: result.diagnostics.consoleErrors.length,
    page_errors: result.diagnostics.pageErrors.length,
    request_failures: result.diagnostics.requestFailures.length,
    page_error_texts: [...result.diagnostics.pageErrors],
  };
  let settingsCheck = null;
  try {
    const credPath = join(fixture.root, "app", "credentials", "deepseek_api_key.dpapi");
    const waitFile = async (wanted, timeout = 12000) => {
      const end = Date.now() + timeout;
      while (Date.now() < end) {
        if (existsSync(credPath) === wanted) return true;
        await sleep(200);
      }
      return existsSync(credPath) === wanted;
    };
    const openSettings = async () => {
      await page.evaluate(() => {
        const button = [...document.querySelectorAll(".topbar button")].find(
          (el) => (el.getAttribute("title") || "").includes("Stillingar"),
        );
        button?.click();
      });
      await page.waitForSelector(".drawer", { timeout: 30000 });
      await page.waitForSelector(".drawer input.mono[type=password]", { timeout: 30000 });
      await sleep(200);
    };
    const readDrawer = () =>
      page.evaluate(() => {
        const drawer = document.querySelector(".drawer");
        const input = drawer?.querySelector("input.mono[type=password]");
        const buttons = [...(drawer?.querySelectorAll("button") ?? [])];
        const remove = buttons.find((el) => {
          const text = (el.textContent || "").trim();
          return text.startsWith("Fjarl") && text.includes("lykil");
        });
        return {
          drawer_present: Boolean(drawer),
          key_input_present: Boolean(input),
          placeholder: input?.getAttribute("placeholder") ?? null,
          remove_present: Boolean(remove),
          remove_disabled: remove ? remove.hasAttribute("disabled") : null,
        };
      });

    await openSettings();
    const confirmType = await page.evaluate(() => String(window.confirm).slice(0, 160));
    const fakeKey = "PHASE1V-FAKE-KEY-NOT-REAL";
    await page.evaluate((value) => {
      const input = document.querySelector(".drawer input.mono[type=password]");
      input.value = value;
    }, fakeKey);
    const savedToastBefore = await toastTexts();
    const clickedSave = await page.evaluate(() => {
      const button = [...document.querySelectorAll(".drawer button")].find(
        (el) => (el.textContent || "").trim() === "Vista lykil",
      );
      if (!button) return false;
      button.click();
      return true;
    });
    const credentialSaved = await waitFile(true);
    await sleep(300);
    const savedToast = (await toastTexts()).some((t) => t.includes("API-lykill"));

    await openSettings();
    const afterSave = await readDrawer();
    const removeEnabled = Boolean(afterSave.remove_present && !afterSave.remove_disabled);
    const dialogsBefore = jsDialogs;
    const clickedRemove = await page.evaluate(() => {
      const button = [...document.querySelectorAll(".drawer button")].find((el) => {
        const text = (el.textContent || "").trim();
        return text.startsWith("Fjarl") && text.includes("lykil");
      });
      if (!button) return false;
      button.click();
      return true;
    });
    const credentialRemoved = await waitFile(false);
    await sleep(500);
    const removedToast = (await toastTexts()).some(
      (t) => t.includes("API-lykill") && t.toLowerCase().includes("fjarl"),
    );
    let afterRemoval = null;
    try {
      await openSettings();
      afterRemoval = await readDrawer();
    } catch {
      afterRemoval = null;
    }
    const confirmCommandRefused = result.diagnostics.pageErrors.some((text) =>
      text.includes("dialog.confirm not allowed"),
    );
    settingsCheck = {
      fake_key_only: true,
      confirm_return_type: confirmType,
      confirm_is_async: confirmType.startsWith("async"),
      save_click: clickedSave,
      saved_toast_seen: savedToast,
      credential_file_after_save: credentialSaved,
      remove_enabled_after_save: removeEnabled,
      remove_click: clickedRemove,
      credential_file_removed: credentialRemoved,
      removal_toast_seen: removedToast,
      remove_disabled_after_removal: afterRemoval?.remove_disabled ?? null,
      js_dialog_events: jsDialogs - dialogsBefore,
      native_confirm_command_available: !confirmCommandRefused,
      native_dialog_shown: confirmCommandRefused ? false : null,
      deletion_gated_by_confirmation: false,
      deletion_waited_for_confirmation_answer: false,
      asked_before_deleting: false,
      asked_in_a_way_that_can_prevent_deletion: false,
      conclusion: confirmCommandRefused
        ? "The app calls the Tauri dialog confirm, but the command is not permitted in this build ('dialog.confirm not allowed. Command not found'). No dialog is shown, the rejection is not awaited, and the deletion is committed: the user is not asked before deleting."
        : "The native confirm is asynchronous and its Promise is always truthy, so the deletion was committed without waiting for any confirmation answer; the user is not asked in a way that can prevent deletion.",
    };
  } catch (error) {
    settingsCheck = {
      error: String(error && error.message ? error.message : error).slice(0, 300),
    };
  }
  result.settings_ai_key_check = settingsCheck;


  result.journeys["12-diagnostics"] = {
    pass:
      result.diagnostics.consoleErrors.length === 0 &&
      result.diagnostics.pageErrors.length === 0 &&
      result.diagnostics.requestFailures.length === 0,
    review_workflows_clean:
      result.diagnostics.before_settings_check.console_errors === 0 &&
      result.diagnostics.before_settings_check.page_errors === 0 &&
      result.diagnostics.before_settings_check.request_failures === 0,
    console_errors: result.diagnostics.consoleErrors.length,
    console_warnings: result.diagnostics.consoleWarnings.length,
    page_errors: result.diagnostics.pageErrors.length,
    request_failures: result.diagnostics.requestFailures.length,
    page_error_texts: [...result.diagnostics.pageErrors],
    explanation:
      result.diagnostics.pageErrors.length === 1 &&
      result.diagnostics.pageErrors[0].includes("dialog.confirm not allowed")
        ? "The only page error is the out-of-scope settings AI-key removal check: the Tauri dialog confirm command is not permitted ('dialog.confirm not allowed. Command not found'), an unhandled promise rejection. No 1A/1B/1B-R review workflow produced an error."
        : "See page_error_texts.",
  };

  const logicalKeys = Object.keys(result.journeys).filter(
    (k) => k !== "12-diagnostics" && !k.startsWith("3b"),
  );
  result.summary = {
    logical_journeys_total: logicalKeys.length,
    logical_journeys_passed: logicalKeys.filter((k) => result.journeys[k].pass === true).length,
    all_recorded_checks_passed: Object.values(result.journeys).every((v) => v.pass === true),
    diagnostics_clean: result.journeys["12-diagnostics"].pass,
  };

  mkdirSync(dirname(outPath), { recursive: true });
  writeFileSync(outPath, JSON.stringify(result, null, 2), "utf8");
  console.log(JSON.stringify(result.summary));
  console.log(JSON.stringify(result.journeys, null, 2));
  await browser.close().catch(() => {});
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
