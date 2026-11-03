/**
 * CORE-RESULTS-9 native Tauri/WebView2 acceptance driver.
 *
 * Attaches to the already-running isolated development app through the WebView2
 * DevTools endpoint, exercises the existing Results -> finding -> marked evidence
 * -> contextual assistant -> navigation path, and records only counts, booleans,
 * timings, CSS class names and sanitized text lengths.
 *
 * It does not modify production data. The fixture is a disposable synthetic
 * production-pipeline run created by tools/build_fixture.py.
 *
 * Run:
 *   node snapshots/core_results_9/tools/native_evidence_probe.mjs \
 *     --fixture %TEMP%/kilo/core_results_9/gui/fixture.json \
 *     --out snapshots/core_results_9/native-acceptance.json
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
const outPath = argValue(
  "--out",
  join(here, "..", "native-acceptance.json"),
);
const endpoint = argValue("--endpoint", "http://127.0.0.1:9334");
if (!fixturePath) throw new Error("--fixture is required");

const fixture = JSON.parse(readFileSync(fixturePath, "utf8"));
const projectA = fixture.projects.A;
const projectB = fixture.projects.B;
const findingA1 = projectA.findings.find(
  (f) => f.finding_id === projectA.reviewed_finding_id,
);
const findingA2 = projectA.findings.find(
  (f) => f.finding_id !== projectA.reviewed_finding_id,
);
const findingB1 = projectB.findings[0];
if (!findingA1 || !findingA2 || !findingB1) {
  throw new Error("fixture metadata does not contain the expected findings");
}

function resolvePlaywrightCore() {
  const candidates = [
    process.env.KILO_PLAYWRIGHT_CORE,
    join(desktop, "node_modules", "playwright-core"),
    join(desktop, "node_modules", "playwright"),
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
      /* try next */
    }
  }
  return null;
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const keyOf = (finding) => `${finding.kind}:${finding.finding_id}`;

async function main() {
  const pw = resolvePlaywrightCore();
  if (!pw) {
    console.error("SKIP: playwright-core not available");
    process.exit(0);
  }
  const browser = await pw.chromium.connectOverCDP(endpoint);
  const pages = browser.contexts().flatMap((context) => context.pages());
  const page =
    pages.find((candidate) => candidate.url().includes("127.0.0.1:1420")) ??
    pages[0];
  if (!page) throw new Error("no WebView2 page target");

  const result = {
    task: "CORE-RESULTS-9 finding evidence native acceptance",
    environment:
      "actual Tauri/WebView2 source development app (debug), CDP via Playwright",
    fixture: {
      project_count: 2,
      project_a_findings: projectA.findings.length,
      project_b_findings: projectB.findings.length,
      evidence_geometry: "native point anchors (no verified bounding boxes)",
    },
    journeys: {},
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
  page.on("requestfailed", (request) => {
    result.diagnostics.requestFailures.push({
      url: (request.url() || "").slice(0, 200),
      failure: request.failure()?.errorText ?? "",
    });
  });

  await page.waitForSelector(".nav-item", { timeout: 60000 });
  await page.evaluate(() => {
    for (const overlay of [...document.querySelectorAll(".overlay")]) {
      const button = overlay.querySelector(".modal-head button");
      if (button) button.click();
      else overlay.remove();
    }
  });

  const activeContent = () =>
    page.evaluate(() => {
      const content = [...document.querySelectorAll(".view-host > .content")].find(
        (element) => getComputedStyle(element).display !== "none",
      );
      return {
        pageHead: Boolean(content?.querySelector(".page-head h1")),
        reviewLayout: Boolean(content?.querySelector(".review-layout")),
        activeNav:
          [...document.querySelectorAll(".nav-item")]
            .find((button) => button.classList.contains("active"))
            ?.textContent?.trim() ?? null,
      };
    });

  const navTo = async (label) => {
    await page.evaluate((wanted) => {
      const button = [...document.querySelectorAll(".nav-item")].find((element) =>
        (element.textContent || "").trim().includes(wanted),
      );
      if (button) button.click();
    }, label);
    await page.waitForTimeout(250);
  };

  const resultsLabel = "Niðurstöður";
  const waitForResults = async (expectedFindings) => {
    await page.waitForSelector(".view-host > .content:visible .page-head h1", {
      timeout: 60000,
    });
    if (typeof expectedFindings === "number") {
      await page.waitForFunction(
        (count) =>
          document.querySelectorAll("tr[data-finding-key]").length === count,
        expectedFindings,
        { timeout: 60000 },
      );
    }
  };

  const selectProject = async (projectId, runId, expectedFindings) => {
    await page.evaluate((id) => {
      const select = document.querySelector(".topbar select");
      select.value = id;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }, projectId);
    await page.waitForFunction(
      (id) => document.querySelector(".topbar select")?.value === id,
      projectId,
      { timeout: 30000 },
    );
    // The Results header's run pill is the authoritative materialized run.
    await page.waitForFunction(
      (wanted) => {
        const pill = document.querySelector(".pill-run");
        return Boolean(pill && (pill.textContent || "").includes(wanted));
      },
      runId,
      { timeout: 60000 },
    );
    await waitForResults(expectedFindings);
    await page.waitForTimeout(300);
  };

  const waitForSelectedFinding = async (finding) => {
    const key = keyOf(finding);
    for (let attempt = 0; attempt < 120; attempt += 1) {
      const selected = await page.evaluate((findingKey) => {
        const row = document.querySelector(
          `tr[data-finding-key="${findingKey}"]`,
        );
        return Boolean(row && row.classList.contains("selected"));
      }, key);
      if (selected) return true;
      await sleep(100);
    }
    return false;
  };

  const rowSnapshot = (key) =>
    page.evaluate((findingKey) => {
      const row = document.querySelector(
        `tr[data-finding-key="${findingKey}"]`,
      );
      if (!row) return null;
      const cells = [...row.querySelectorAll("td")];
      const cellText = (index) => (cells[index]?.innerText || "").trim();
      return {
        idCell: cellText(0),
        sourceCell: cellText(1),
        targetCell: cellText(2),
        titleCell:
          cells[3]?.querySelector(".cell-title")?.innerText?.trim() ??
          cellText(3),
        summaryCell: cells[3]?.querySelector(".cell-sub")?.innerText?.trim() ?? "",
        statusCell: cellText(7),
        runPill:
          (document.querySelector(".pill-run")?.textContent || "").trim() ||
          null,
        selected: row.classList.contains("selected"),
      };
    }, keyOf(key));

  const openFinding = async (finding) => {
    const key = keyOf(finding);
    const row = await rowSnapshot(finding);
    if (!row) throw new Error(`finding row missing: ${key}`);
    await page.evaluate((findingKey) => {
      const element = document.querySelector(
        `tr[data-finding-key="${findingKey}"]`,
      );
      element.scrollIntoView({ block: "center" });
      element.click();
    }, key);
    await page.waitForSelector(
      ".view-host > .content:visible .review-layout",
      { timeout: 60000 },
    );
    return row;
  };

  // Waits until both PDF canvases are painted and the point evidence overlay
  // exists. Point anchors are the current contract's supported evidence marker
  // for a V1 native finding; no rectangle is invented by the UI.
  const waitForPanes = async (finding) => {
    let state = null;
    for (let attempt = 0; attempt < 120; attempt += 1) {
      state = await page.evaluate(() => {
        const content = [...document.querySelectorAll(".view-host > .content")].find(
          (element) => getComputedStyle(element).display !== "none",
        );
        const panes = [...(content?.querySelectorAll(".drawing-pane") ?? [])];
        return panes.map((pane) => {
          const viewer = pane.querySelector(".pdf-viewer");
          const canvas = viewer?.querySelector("canvas.pdf-canvas");
          const stage = viewer?.querySelector(".pdf-stage");
          const markers = [...(viewer?.querySelectorAll(".pdf-overlay .evidence-marker") ?? [])];
          const stageBox = stage?.getBoundingClientRect();
          return {
            canvasW: canvas?.width ?? 0,
            canvasH: canvas?.height ?? 0,
            markers: markers.length,
            markersInsideStage: markers.every((marker) => {
              if (!stageBox) return false;
              const box = marker.getBoundingClientRect();
              return (
                box.left >= stageBox.left - 4 &&
                box.right <= stageBox.right + 4 &&
                box.top >= stageBox.top - 4 &&
                box.bottom <= stageBox.bottom + 4
              );
            }),
            pageInput: viewer?.querySelector(".pdf-page-input")?.value ?? null,
            relPath:
              viewer?.querySelector(".pdf-toolbar .pane-sub")?.innerText ?? "",
            navLabels: [...pane.querySelectorAll(".evidence-nav .pane-sub")].map(
              (element) => (element.innerText || "").trim(),
            ),
            locationBadge:
              pane.querySelector(".evidence-nav .badge")?.className ?? null,
          };
        });
      });
      const ready =
        state.length === 2 &&
        state[0].relPath.includes(finding.source_rel_path || "!") &&
        state[1].relPath.includes(finding.target_rel_path || "!") &&
        state.every(
          (pane) =>
            pane.canvasW > 0 &&
            pane.canvasH > 0 &&
            pane.markers >= 1 &&
            pane.markersInsideStage &&
            pane.navLabels.length > 0,
        );
      if (ready) break;
      await sleep(500);
    }
    return state;
  };

  const reviewSnapshot = (finding) =>
    page.evaluate((pageUids) => {
      const content = [...document.querySelectorAll(".view-host > .content")].find(
        (element) => getComputedStyle(element).display !== "none",
      );
      const detail = content?.querySelector(".details-scroll");
      const detailText = (detail?.innerText || "").trim();
      const activeItem = content?.querySelector(".list-item.active");
      return {
        detailTitle: content?.querySelector(".details-title")?.innerText?.trim() ?? "",
        activeItemId: activeItem?.querySelector(".li-id")?.innerText?.trim() ?? "",
        activeItemKeyPresent: Boolean(activeItem),
        statusAccepted: Boolean(
          content?.querySelector(".review-panel > .row .badge.status-accepted"),
        ),
        statusUnreviewed: Boolean(
          content?.querySelector(".review-panel > .row .badge.status-unreviewed"),
        ),
        reviewerLine: detailText.includes("Yfirferðarmaður"),
        revisionLine: detailText.includes("Útgáfa yfirferðar"),
        noteLine: detailText.includes(
          "Synthetic CORE-RESULTS-9 acceptance review decision.",
        ),
        provenanceOrigin: detailText.includes("v1_general_annotation_anchor"),
        sourcePageUidShown: Boolean(
          pageUids.source && detailText.includes(pageUids.source.slice(0, 16)),
        ),
        detailChars: detailText.length,
      };
    }, { source: finding.source_page_uid || "", target: finding.target_page_uid || "" });

  const navLabelsMatch = (panes, finding) => {
    const expectedSource = finding.source_identifier || "";
    const expectedTarget = finding.target_identifier || "";
    return {
      sourceDrawing: Boolean(
        panes[0] &&
          panes[0].navLabels.some((label) => label.includes(expectedSource)),
      ),
      targetDrawing: Boolean(
        panes[1] &&
          panes[1].navLabels.some((label) => label.includes(expectedTarget)),
      ),
      sourceRelPath: Boolean(
        panes[0] && panes[0].relPath.includes(finding.source_rel_path),
      ),
      targetRelPath: Boolean(
        panes[1] && panes[1].relPath.includes(finding.target_rel_path),
      ),
      sourcePage: Boolean(panes[0] && panes[0].pageInput === "1"),
      targetPage: Boolean(panes[1] && panes[1].pageInput === "1"),
    };
  };

  const askAssistant = async (question) => {
    const started = Date.now();
    const submitted = await page.evaluate((text) => {
      const card = [...document.querySelectorAll(".view-host .card")].find((element) =>
        (element.querySelector("h2")?.textContent || "").includes("Spyrja"),
      );
      if (!card) return { ok: false, reason: "assistant card missing" };
      const input = card.querySelector("input.input");
      const form = card.querySelector('form[role="search"]');
      const host = card.querySelector('div[aria-live="polite"]');
      if (!input || !form || !host) {
        return { ok: false, reason: "assistant form missing" };
      }
      input.value = text;
      form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
      return { ok: true };
    }, question);
    let answerMs = null;
    if (submitted.ok) {
      for (let attempt = 0; attempt < 300; attempt += 1) {
        const ready = await page.evaluate(() => {
          const card = [...document.querySelectorAll(".view-host .card")].find((element) =>
            (element.querySelector("h2")?.textContent || "").includes("Spyrja"),
          );
          const host = card?.querySelector('div[aria-live="polite"]');
          if (!host) return false;
          const text = (host.innerText || "").trim();
          return !host.querySelector(".spinner") && text.length > 80;
        });
        if (ready) {
          answerMs = Date.now() - started;
          break;
        }
        await sleep(100);
      }
    }
    const snapshot = await page.evaluate(() => {
      const card = [...document.querySelectorAll(".view-host .card")].find((element) =>
        (element.querySelector("h2")?.textContent || "").includes("Spyrja"),
      );
      const host = card?.querySelector('div[aria-live="polite"]');
      const answer = (host?.innerText || "").trim();
      const cardText = (card?.innerText || "").trim();
      return {
        cardFound: Boolean(card),
        answerChars: answer.length,
        answer,
        chip:
          cardText.split("\n").find((line) => line.includes("Samhengi"))?.trim() ??
          null,
        openFindingLink: Boolean(
          [...(host?.querySelectorAll("button") ?? [])].find((button) =>
            (button.textContent || "").includes("Opna athugasemd"),
          ),
        ),
      };
    });
    return {
      submitted,
      answerMs,
      ...snapshot,
      answer: undefined,
      answerText: snapshot.answer,
    };
  };

  const clickAssistantFindingLink = async () => {
    const clicked = await page.evaluate(() => {
      const card = [...document.querySelectorAll(".view-host .card")].find((element) =>
        (element.querySelector("h2")?.textContent || "").includes("Spyrja"),
      );
      const button = [...(card?.querySelectorAll("button") ?? [])].find((element) =>
        (element.textContent || "").includes("Opna athugasemd"),
      );
      if (!button) return false;
      button.click();
      return true;
    });
    if (!clicked) return false;
    await page.waitForSelector(
      ".view-host > .content:visible .review-layout",
      { timeout: 60000 },
    );
    return true;
  };

  // -- Journey 1: Results initialization ---------------------------------
  await navTo(resultsLabel);
  await waitForResults(projectA.findings.length);
  result.journeys["results-initialization"] = await page.evaluate((payload) => {
    const content = [...document.querySelectorAll(".view-host > .content")].find(
      (element) => getComputedStyle(element).display !== "none",
    );
    const runPill = (document.querySelector(".pill-run")?.textContent || "").trim();
    return {
      pass:
        Boolean(content?.querySelector(".page-head h1")) &&
        document.querySelectorAll("tr[data-finding-key]").length ===
          payload.expected &&
        runPill.includes(payload.runId),
      findings: document.querySelectorAll("tr[data-finding-key]").length,
      comparisons: document.querySelectorAll("[data-comparison-id]").length,
      expectedFindings: payload.expected,
      runPillMatches: runPill.includes(payload.runId),
      activeNav:
        [...document.querySelectorAll(".nav-item")]
          .find((button) => button.classList.contains("active"))
          ?.textContent?.trim() ?? null,
    };
  }, { expected: projectA.findings.length, runId: projectA.run_id });

  // -- Journey 2: open the accepted finding and inspect marked evidence ---
  const rowA1 = await openFinding(findingA1);
  const panesA1 = await waitForPanes(findingA1);
  const reviewA1 = await reviewSnapshot(findingA1);
  const labelsA1 = navLabelsMatch(panesA1, findingA1);
  result.journeys["finding-a1-accepted-marked-evidence"] = {
    pass:
      rowA1.statusCell.includes("Samþykkt") &&
      (rowA1.runPill || "").includes(projectA.run_id) &&
      panesA1.length === 2 &&
      Object.values(labelsA1).every(Boolean) &&
      reviewA1.statusAccepted &&
      reviewA1.reviewerLine &&
      reviewA1.revisionLine &&
      reviewA1.noteLine &&
      reviewA1.provenanceOrigin &&
      reviewA1.sourcePageUidShown &&
      panesA1.every((pane) => pane.markers >= 1 && pane.markersInsideStage),
    row: {
      statusCell: rowA1.statusCell,
      sourceCell: rowA1.sourceCell,
      targetCell: rowA1.targetCell,
      runPillMatches: (rowA1.runPill || "").includes(projectA.run_id),
    },
    panes: panesA1.map((pane) => ({
      canvasW: pane.canvasW,
      canvasH: pane.canvasH,
      markers: pane.markers,
      markersInsideStage: pane.markersInsideStage,
      pageInput: pane.pageInput,
      navLabelsCount: pane.navLabels.length,
      locationBadge: pane.locationBadge,
    })),
    labels: labelsA1,
    detail: reviewA1,
  };

  // -- Journey 3: contextual evidence question over the selected finding --
  await navTo(resultsLabel);
  await waitForResults(projectA.findings.length);
  const readyA1 = await waitForSelectedFinding(findingA1);
  const selectedA1 = await rowSnapshot(findingA1);
  const evidenceAsk = await askAssistant(
    "Hvaða gögn styðja þessa athugasemd?",
  );
  const answerText = evidenceAsk.answerText || "";
  const a1OtherDrawing = findingA2.source_identifier || "";
  result.journeys["contextual-evidence-question"] = {
    pass:
      readyA1 &&
      selectedA1?.selected === true &&
      evidenceAsk.answerMs != null &&
      (evidenceAsk.chip || "").includes(`athugasemd #${findingA1.finding_id}`) &&
      evidenceAsk.openFindingLink &&
      answerText.includes(findingA1.source_identifier || "!") &&
      answerText.includes(findingA1.target_identifier || "!") &&
      answerText.includes(findingA1.source_page_uid || "!") &&
      answerText.includes(findingA1.target_page_uid || "!") &&
      /skr/.test(answerText) &&
      /staðsetning: approximate/.test(answerText) &&
      !answerText.includes(a1OtherDrawing),
    selectedRow: selectedA1?.selected ?? false,
    answerMs: evidenceAsk.answerMs,
    answerChars: evidenceAsk.answerChars,
    chip: evidenceAsk.chip,
    openFindingLink: evidenceAsk.openFindingLink,
    mentionsRecordedSource: answerText.includes(findingA1.source_identifier || "!"),
    mentionsRecordedTarget: answerText.includes(findingA1.target_identifier || "!"),
    mentionsSourcePage: answerText.includes(findingA1.source_page_uid || "!"),
    mentionsTargetPage: answerText.includes(findingA1.target_page_uid || "!"),
    mentionsRecordedEvidenceNotice:
      /skr/.test(answerText) && /staðsetning: approximate/.test(answerText),
    mentionsOtherFindingDrawing: answerText.includes(a1OtherDrawing),
  };

  // -- Journey 4: existing assistant link -> existing review workspace ----
  const clicked = await clickAssistantFindingLink();
  const reviewAfterLink = clicked ? await reviewSnapshot(findingA1) : null;
  result.journeys["assistant-open-finding"] = {
    pass:
      clicked &&
      reviewAfterLink?.activeItemId === `#${findingA1.finding_id}` &&
      reviewAfterLink?.detailTitle === rowA1.titleCell,
    clicked,
    activeItemId: reviewAfterLink?.activeItemId ?? null,
    detailTitleMatchesRow: reviewAfterLink?.detailTitle === rowA1.titleCell,
  };

  // -- Journey 5: switch to the other finding in the same project --------
  await navTo(resultsLabel);
  await waitForResults(projectA.findings.length);
  const rowA2 = await openFinding(findingA2);
  const panesA2 = await waitForPanes(findingA2);
  const reviewA2 = await reviewSnapshot(findingA2);
  const labelsA2 = navLabelsMatch(panesA2, findingA2);
  const a1Drawings = [findingA1.source_identifier, findingA1.target_identifier].filter(
    Boolean,
  );
  const a2Text = JSON.stringify(panesA2.map((pane) => pane.navLabels));
  result.journeys["switch-finding-a2"] = {
    pass:
      reviewA2.statusUnreviewed &&
      !reviewA2.reviewerLine &&
      !reviewA2.noteLine &&
      Object.values(labelsA2).every(Boolean) &&
      reviewA2.sourcePageUidShown &&
      a1Drawings.every((drawing) => !a2Text.includes(drawing)) &&
      panesA2.every((pane) => pane.markers >= 1),
    statusUnreviewed: reviewA2.statusUnreviewed,
    reviewerLine: reviewA2.reviewerLine,
    noteLine: reviewA2.noteLine,
    sourcePageUidShown: reviewA2.sourcePageUidShown,
    labels: labelsA2,
    previousFindingDrawingAbsent: a1Drawings.every(
      (drawing) => !a2Text.includes(drawing),
    ),
    panes: panesA2.map((pane) => ({
      canvasW: pane.canvasW,
      canvasH: pane.canvasH,
      markers: pane.markers,
    })),
  };

  // -- Journey 6: switch project and prove cross-run isolation -----------
  await navTo(resultsLabel);
  await selectProject(projectB.project_id, projectB.run_id, projectB.findings.length);
  const rowB1 = await openFinding(findingB1);
  const panesB1 = await waitForPanes(findingB1);
  const reviewB1 = await reviewSnapshot(findingB1);
  const labelsB1 = navLabelsMatch(panesB1, findingB1);
  const aDrawings = projectA.findings.flatMap((finding) => [
    finding.source_identifier,
    finding.target_identifier,
  ]).filter(Boolean);
  const bNavText = JSON.stringify(panesB1.map((pane) => pane.navLabels));
  result.journeys["switch-project-b-isolation"] = {
    pass:
      reviewB1.statusUnreviewed &&
      (rowB1.runPill || "").includes(projectB.run_id) &&
      Object.values(labelsB1).every(Boolean) &&
      reviewB1.sourcePageUidShown &&
      aDrawings.every((drawing) => !bNavText.includes(drawing)) &&
      panesB1.every((pane) => pane.markers >= 1),
    row: {
      statusCell: rowB1.statusCell,
      sourceCell: rowB1.sourceCell,
      runPillMatches: (rowB1.runPill || "").includes(projectB.run_id),
    },
    labels: labelsB1,
    sourcePageUidShown: reviewB1.sourcePageUidShown,
    projectADrawingAbsent: aDrawings.every(
      (drawing) => !bNavText.includes(drawing),
    ),
    panes: panesB1.map((pane) => ({
      canvasW: pane.canvasW,
      canvasH: pane.canvasH,
      markers: pane.markers,
    })),
  };

  // -- Journey 7: contextual answer on project B, no project-A leakage ---
  await navTo(resultsLabel);
  await waitForResults(projectB.findings.length);
  const readyB1 = await waitForSelectedFinding(findingB1);
  const selectedB1 = await rowSnapshot(findingB1);
  const askB = await askAssistant("Hvaða gögn styðja þessa athugasemd?");
  const answerB = askB.answerText || "";
  result.journeys["contextual-question-project-b"] = {
    pass:
      readyB1 &&
      selectedB1?.selected === true &&
      askB.answerMs != null &&
      (askB.chip || "").includes(`athugasemd #${findingB1.finding_id}`) &&
      answerB.includes(findingB1.source_identifier || "!") &&
      answerB.includes(findingB1.target_identifier || "!") &&
      answerB.includes(findingB1.source_page_uid || "!") &&
      answerB.includes(findingB1.target_page_uid || "!") &&
      aDrawings.every((drawing) => !answerB.includes(drawing)),
    selectedRow: selectedB1?.selected ?? false,
    answerMs: askB.answerMs,
    answerChars: askB.answerChars,
    chip: askB.chip,
    mentionsRecordedSource: answerB.includes(findingB1.source_identifier || "!"),
    mentionsRecordedTarget: answerB.includes(findingB1.target_identifier || "!"),
    mentionsSourcePage: answerB.includes(findingB1.source_page_uid || "!"),
    mentionsTargetPage: answerB.includes(findingB1.target_page_uid || "!"),
    projectADrawingAbsent: aDrawings.every(
      (drawing) => !answerB.includes(drawing),
    ),
  };

  // -- Journey 8: switch back to A and repeat after a contract refresh ---
  await navTo(resultsLabel);
  await selectProject(projectA.project_id, projectA.run_id, projectA.findings.length);
  // A second, permitted same-project reselect forces another contract load.
  // Observe a real Results mutation instead of assuming the cached view is new.
  await page.evaluate((id) => {
    const content = [...document.querySelectorAll(".view-host > .content")].find(
      (element) => getComputedStyle(element).display !== "none",
    );
    window.__r9Mutations = 0;
    if (content) {
      const observer = new MutationObserver(() => {
        window.__r9Mutations += 1;
      });
      observer.observe(content, { childList: true, subtree: true });
      window.__r9Observer = observer;
    }
    const select = document.querySelector(".topbar select");
    select.value = id;
    select.dispatchEvent(new Event("change", { bubbles: true }));
  }, projectA.project_id);
  await page.waitForFunction(
    () => (window.__r9Mutations || 0) > 0,
    null,
    { timeout: 60000 },
  );
  await waitForResults(projectA.findings.length);
  await page.waitForTimeout(500);
  const rowA1AfterRefresh = await openFinding(findingA1);
  const panesA1AfterRefresh = await waitForPanes(findingA1);
  const reviewA1AfterRefresh = await reviewSnapshot(findingA1);
  const labelsA1AfterRefresh = navLabelsMatch(panesA1AfterRefresh, findingA1);
  const bDrawings = projectB.findings.flatMap((finding) => [
    finding.source_identifier,
    finding.target_identifier,
  ]).filter(Boolean);
  const aAfterRefreshText = JSON.stringify(
    panesA1AfterRefresh.map((pane) => pane.navLabels),
  );
  result.journeys["contract-refresh-and-return"] = {
    pass:
      rowA1AfterRefresh.statusCell.includes("Samþykkt") &&
      (rowA1AfterRefresh.runPill || "").includes(projectA.run_id) &&
      reviewA1AfterRefresh.statusAccepted &&
      reviewA1AfterRefresh.reviewerLine &&
      reviewA1AfterRefresh.noteLine &&
      reviewA1AfterRefresh.sourcePageUidShown &&
      Object.values(labelsA1AfterRefresh).every(Boolean) &&
      bDrawings.every((drawing) => !aAfterRefreshText.includes(drawing)) &&
      panesA1AfterRefresh.every((pane) => pane.markers >= 1),
    row: {
      statusCell: rowA1AfterRefresh.statusCell,
      runPillMatches: (rowA1AfterRefresh.runPill || "").includes(projectA.run_id),
    },
    labels: labelsA1AfterRefresh,
    projectBDrawingAbsent: bDrawings.every(
      (drawing) => !aAfterRefreshText.includes(drawing),
    ),
    detail: reviewA1AfterRefresh,
  };

  result.diagnostics.counts = {
    console: result.diagnostics.console.length,
    pageErrors: result.diagnostics.pageErrors.length,
    requestFailures: result.diagnostics.requestFailures.length,
  };
  mkdirSync(dirname(outPath), { recursive: true });
  writeFileSync(outPath, JSON.stringify(result, null, 2), "utf8");
  console.log(JSON.stringify(result, null, 2));
  await browser.close().catch(() => {});
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});



