/**
 * GENERALIZATION-3R native Tauri/WebView2 viewer-isolation acceptance.
 *
 * Attaches only to the explicitly identified isolated application WebView2
 * target (http://127.0.0.1:1420/), never to a personal browser tab. The fixture
 * is a disposable synthetic production-pipeline run with two projects and a
 * second run inside project A.
 *
 * Run:
 *   node snapshots/generalization_3r/tools/native_viewer_isolation_probe.mjs \
 *     --fixture <gui>/fixture.json --second-run <gui>/second_run.json \
 *     --registry <gui>/app/projects.json \
 *     --out snapshots/generalization_3r/data/native-viewer-isolation.json
 */

import { createRequire } from "node:module";
import { readFileSync, writeFileSync, mkdirSync, existsSync, renameSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join, basename } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const desktop = join(here, "..", "..", "..", "desktop");
const require = createRequire(import.meta.url);

function argValue(name, fallback) {
  const idx = process.argv.indexOf(name);
  if (idx >= 0 && process.argv[idx + 1]) return process.argv[idx + 1];
  return fallback;
}

const fixturePath = argValue("--fixture", "");
const secondRunPath = argValue("--second-run", "");
const registryPath = argValue("--registry", "");
const outPath = argValue("--out", join(here, "..", "data", "native-viewer-isolation.json"));
const endpoint = argValue("--endpoint", "http://127.0.0.1:9334");
if (!fixturePath || !secondRunPath || !registryPath) {
  throw new Error("--fixture, --second-run and --registry are required");
}

const fixture = JSON.parse(readFileSync(fixturePath, "utf8"));
const secondRun = JSON.parse(readFileSync(secondRunPath, "utf8"));
const projectA = fixture.projects.A;
const projectB = fixture.projects.B;
const findingA1 = projectA.findings.find((f) => f.finding_id === projectA.reviewed_finding_id);
const findingA2 = projectA.findings.find((f) => f.finding_id !== projectA.reviewed_finding_id);
const findingB1 = projectB.findings[0];
const findingRun2 = secondRun.findings.find((f) => f.source_identifier === "C50.930");
if (!findingA1 || !findingA2 || !findingB1 || !findingRun2) {
  throw new Error("fixture metadata does not contain the expected findings");
}

const projectADir = dirname(projectA.source_rel_path ? "" : "") || "";
const registry = JSON.parse(readFileSync(registryPath, "utf8"));
const projectARegistry = registry.projects.find((p) => p.id === projectA.project_id);
if (!projectARegistry) throw new Error("project A registry entry missing");
const projectASourceDir = projectARegistry.folder;

function resolvePlaywrightCore() {
  const candidates = [
    process.env.KILO_PLAYWRIGHT_CORE,
    join(desktop, "node_modules", "playwright-core"),
    join(desktop, "node_modules", "playwright"),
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
  const page = pages.find((candidate) => candidate.url().includes("127.0.0.1:1420"));
  if (!page) throw new Error("the isolated application WebView2 target was not found");

  const result = {
    slice: "GENERALIZATION-3R",
    environment:
      "actual Tauri/WebView2 source development app (debug), isolated BIM_APP_ROOT/BIM_ENGINE_DATA_ROOT/WEBVIEW2_USER_DATA_FOLDER, CDP on 127.0.0.1:9334",
    target: {
      url: page.url(),
      isolated_synthetic_fixture: true,
      installed_data_touched: false,
    },
    fixture: {
      project_a_findings: projectA.findings.length,
      project_b_findings: projectB.findings.length,
      project_a_second_run: secondRun.run_id,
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

  const clearOverlays = () =>
    page.evaluate(() => {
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
    await page.waitForTimeout(250);
  };

  const showResults = async () => {
    // The review workspace may be the restored active view. Its explicit back
    // control is the user-visible way to return to Results.
    await page.evaluate(() => {
      const content = [...document.querySelectorAll(".view-host > .content")].find(
        (element) => getComputedStyle(element).display !== "none",
      );
      const back = [...(content?.querySelectorAll("button") ?? [])].find((button) =>
        (button.textContent || "").includes("Til baka í niðurstöður"),
      );
      if (back) back.click();
    });
    await navTo("Niðurstöður");
    await page.waitForFunction(
      () => {
        const content = [...document.querySelectorAll(".view-host > .content")].find(
          (element) => getComputedStyle(element).display !== "none",
        );
        const title = content?.querySelector(".page-head h1")?.textContent || "";
        return title.includes("Niðurstöður");
      },
      null,
      { timeout: 60000 },
    );
    await page.waitForTimeout(150);
  };

  const selectProject = async (projectId, runId, expectedFindings) => {
    await showResults();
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
    await page.waitForFunction(
      (wanted) => {
        const pill = document.querySelector(".pill-run");
        return Boolean(pill && (pill.textContent || "").includes(wanted));
      },
      runId,
      { timeout: 60000 },
    );
    await showResults();
    if (typeof expectedFindings === "number") {
      await page.waitForFunction(
        (count) => document.querySelectorAll("tr[data-finding-key]").length === count,
        expectedFindings,
        { timeout: 60000 },
      );
    }
    await page.waitForTimeout(300);
  };

  const paneState = () =>
    page.evaluate(() => {
      const content = [...document.querySelectorAll(".view-host > .content")].find(
        (element) => getComputedStyle(element).display !== "none",
      );
      const panes = [...(content?.querySelectorAll(".drawing-pane") ?? [])];
      return panes.map((pane) => {
        const viewer = pane.querySelector(".pdf-viewer");
        const canvas = viewer?.querySelector("canvas.pdf-canvas");
        const placeholder = viewer?.querySelector(".pdf-placeholder");
        return {
          relPath: (viewer?.querySelector(".pdf-toolbar .pane-sub")?.innerText || "").trim(),
          navLabels: [...pane.querySelectorAll(".evidence-nav .pane-sub")].map(
            (element) => (element.innerText || "").trim(),
          ),
          markers: viewer?.querySelectorAll(".pdf-overlay .evidence-marker").length ?? 0,
          pageInput: viewer?.querySelector(".pdf-page-input")?.value ?? null,
          canvasW: canvas?.width ?? 0,
          canvasH: canvas?.height ?? 0,
          placeholderHidden: placeholder ? placeholder.hasAttribute("hidden") : true,
          placeholderBig: (placeholder?.querySelector(".big")?.textContent || "").trim(),
          placeholderSmall: (placeholder?.querySelector(".small")?.textContent || "").trim(),
        };
      });
    });

  const waitForPanes = async (finding, { allowMissingTarget = false } = {}) => {
    let state = null;
    for (let attempt = 0; attempt < 120; attempt += 1) {
      state = await paneState();
      if (state.length === 2) {
        const sourceOk =
          state[0].relPath.includes(finding.source_rel_path) &&
          state[0].canvasW > 0 &&
          state[0].markers >= 1;
        const targetOk = allowMissingTarget
          ? !state[1].placeholderHidden
          : state[1].relPath.includes(finding.target_rel_path) &&
            state[1].canvasW > 0 &&
            state[1].markers >= 1;
        if (sourceOk && targetOk) break;
      }
      await sleep(250);
    }
    return state;
  };

  const openFindingFromResults = async (finding) => {
    const key = keyOf(finding);
    await page.evaluate((findingKey) => {
      const row = document.querySelector(`tr[data-finding-key="${findingKey}"]`);
      if (!row) throw new Error(`finding row missing: ${findingKey}`);
      row.scrollIntoView({ block: "center" });
      row.click();
    }, key);
    await page.waitForSelector(".view-host > .content:visible .review-layout", { timeout: 60000 });
    await page.waitForTimeout(200);
  };

  const activeFindingKey = () =>
    page.evaluate(() => {
      const content = [...document.querySelectorAll(".view-host > .content")].find(
        (element) => getComputedStyle(element).display !== "none",
      );
      return content?.querySelector(".list-item.active")?.getAttribute("data-finding-key") ?? null;
    });

  // -- Initialization -----------------------------------------------------
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForSelector(".nav-item", { timeout: 60000 });
  await clearOverlays();
  await navTo("Niðurstöður");
  await selectProject(projectA.project_id, projectA.run_id, projectA.findings.length);
  result.journeys["results-initialization"] = await page.evaluate((payload) => {
    const pill = (document.querySelector(".pill-run")?.textContent || "").trim();
    return {
      pass:
        document.querySelectorAll("tr[data-finding-key]").length === payload.expected &&
        pill.includes(payload.runId),
      findings: document.querySelectorAll("tr[data-finding-key]").length,
      runPillMatches: pill.includes(payload.runId),
    };
  }, { expected: projectA.findings.length, runId: projectA.run_id });

  // -- Open A1 ------------------------------------------------------------
  await openFindingFromResults(findingA1);
  const panesA1 = await waitForPanes(findingA1);
  result.journeys["open-a1-two-sided-evidence"] = {
    pass:
      panesA1.length === 2 &&
      panesA1[0].relPath.includes(findingA1.source_rel_path) &&
      panesA1[1].relPath.includes(findingA1.target_rel_path) &&
      panesA1.every((pane) => pane.canvasW > 0 && pane.canvasH > 0 && pane.markers >= 1),
    panes: panesA1.map((pane) => ({
      relPath: pane.relPath,
      markers: pane.markers,
      pageInput: pane.pageInput,
      canvasW: pane.canvasW,
      canvasH: pane.canvasH,
    })),
  };

  // -- Rapid A -> B -> A while loads are in flight ------------------------
  const rapidTargets = [
    projectB.project_id,
    projectA.project_id,
    projectB.project_id,
    projectA.project_id,
  ];
  for (const id of rapidTargets) {
    await page.evaluate((projectId) => {
      const select = document.querySelector(".topbar select");
      select.value = projectId;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }, id);
    await sleep(60);
  }
  await selectProject(projectA.project_id, projectA.run_id, projectA.findings.length);
  await openFindingFromResults(findingA1);
  const panesRapid = await waitForPanes(findingA1);
  const bPaths = projectB.findings.map((finding) => finding.source_rel_path);
  result.journeys["rapid-a-b-a-switch"] = {
    pass:
      panesRapid.length === 2 &&
      panesRapid[0].relPath.includes(findingA1.source_rel_path) &&
      panesRapid[1].relPath.includes(findingA1.target_rel_path) &&
      panesRapid.every((pane) => pane.markers >= 1) &&
      bPaths.every(
        (path) =>
          !panesRapid[0].relPath.includes(path) && !panesRapid[1].relPath.includes(path),
      ),
    panes: panesRapid.map((pane) => ({ relPath: pane.relPath, markers: pane.markers })),
  };

  // -- Same-project finding switch ---------------------------------------
  await navTo("Niðurstöður");
  await openFindingFromResults(findingA2);
  const panesA2 = await waitForPanes(findingA2);
  const a1Drawings = [findingA1.source_identifier, findingA1.target_identifier];
  const a2Text = JSON.stringify(panesA2.map((pane) => pane.navLabels));
  result.journeys["same-project-finding-switch"] = {
    pass:
      panesA2.length === 2 &&
      panesA2[0].relPath.includes(findingA2.source_rel_path) &&
      panesA2[1].relPath.includes(findingA2.target_rel_path) &&
      panesA2.every((pane) => pane.markers >= 1) &&
      a1Drawings.every((drawing) => !a2Text.includes(drawing)),
    panes: panesA2.map((pane) => ({ relPath: pane.relPath, markers: pane.markers })),
    previousFindingDrawingAbsent: a1Drawings.every((drawing) => !a2Text.includes(drawing)),
  };

  // -- Missing target evidence -------------------------------------------
  const missingPath = join(projectASourceDir, findingA2.target_rel_path);
  const parkedPath = `${missingPath}.parked-3r`;
  let missingEvidence = { attempted: false };
  try {
    if (existsSync(missingPath)) {
      renameSync(missingPath, parkedPath);
      missingEvidence.attempted = true;
    }
    // Force a re-load: switch to A1, then back to A2 while the target is gone.
    await navTo("Niðurstöður");
    await openFindingFromResults(findingA1);
    await waitForPanes(findingA1);
    await navTo("Niðurstöður");
    await openFindingFromResults(findingA2);
    const panesMissing = await waitForPanes(findingA2, { allowMissingTarget: true });
    missingEvidence.pass =
      panesMissing.length === 2 &&
      panesMissing[0].relPath.includes(findingA2.source_rel_path) &&
      panesMissing[0].canvasW > 0 &&
      panesMissing[0].markers >= 1 &&
      !panesMissing[1].placeholderHidden &&
      panesMissing[1].markers === 0;
    missingEvidence.targetPane = panesMissing[1]
      ? {
          relPath: panesMissing[1].relPath,
          placeholderHidden: panesMissing[1].placeholderHidden,
          placeholderBig: panesMissing[1].placeholderBig,
          placeholderSmall: panesMissing[1].placeholderSmall,
          markers: panesMissing[1].markers,
        }
      : null;
    missingEvidence.sourcePane = panesMissing[0]
      ? {
          relPath: panesMissing[0].relPath,
          markers: panesMissing[0].markers,
        }
      : null;
  } finally {
    if (existsSync(parkedPath)) renameSync(parkedPath, missingPath);
  }
  result.journeys["missing-target-evidence"] = missingEvidence;

  // -- Review workspace: single list navigation -------------------------
  await navTo("Niðurstöður");
  await openFindingFromResults(findingA1);
  await waitForPanes(findingA1);
  await page.evaluate((findingKey) => {
    const item = document.querySelector(`.list-item[data-finding-key="${findingKey}"]`);
    if (!item) throw new Error(`review list item missing: ${findingKey}`);
    item.click();
  }, keyOf(findingA2));
  const panesReviewA2 = await waitForPanes(findingA2);
  result.journeys["review-single-navigation"] = {
    pass:
      (await activeFindingKey()) === keyOf(findingA2) &&
      panesReviewA2[0].relPath.includes(findingA2.source_rel_path) &&
      panesReviewA2[1].relPath.includes(findingA2.target_rel_path) &&
      panesReviewA2.every((pane) => pane.markers >= 1),
    activeFinding: await activeFindingKey(),
    panes: panesReviewA2.map((pane) => ({ relPath: pane.relPath, markers: pane.markers })),
  };

  // -- Review workspace: multi-select then explicit open -----------------
  await page.evaluate(() => {
    const button = document.querySelector(".review-list-filter .review-filter-row button");
    if (button) button.click();
  });
  await page.waitForTimeout(200);
  const multiBefore = await page.evaluate(() => ({
    toolbarVisible: !document.querySelector(".review-bulk-toolbar")?.hasAttribute("hidden"),
    count: document.querySelectorAll(".list-item.multi-selected").length,
  }));
  await page.evaluate((findingKey) => {
    const item = document.querySelector(`.list-item[data-finding-key="${findingKey}"]`);
    item.scrollIntoView({ block: "center" });
    item.click();
  }, keyOf(findingA1));
  await page.waitForTimeout(150);
  const selectedCount = await page.evaluate(
    () => document.querySelectorAll(".list-item.multi-selected").length,
  );
  await page.evaluate((findingKey) => {
    const item = document.querySelector(`.list-item[data-finding-key="${findingKey}"]`);
    const openButton = item?.querySelector(".list-open");
    if (!openButton) throw new Error("multi open button missing");
    openButton.click();
  }, keyOf(findingA1));
  const panesBulk = await waitForPanes(findingA1);
  const selectionAfterOpen = await page.evaluate(
    () => document.querySelectorAll(".list-item.multi-selected").length,
  );
  result.journeys["review-bulk-navigation"] = {
    pass:
      multiBefore.toolbarVisible &&
      selectedCount >= 1 &&
      selectionAfterOpen >= 1 &&
      panesBulk[0].relPath.includes(findingA1.source_rel_path) &&
      panesBulk[1].relPath.includes(findingA1.target_rel_path) &&
      panesBulk.every((pane) => pane.markers >= 1),
    toolbarVisible: multiBefore.toolbarVisible,
    selectedCount,
    selectionAfterOpen,
    panes: panesBulk.map((pane) => ({ relPath: pane.relPath, markers: pane.markers })),
  };
  // Leave multi-select mode before the run switch.
  await page.evaluate(() => {
    const button = document.querySelector(".review-list-filter .review-filter-row button");
    if (button) button.click();
  });

  // -- Same-project run switch (registry run id) -------------------------
  const switchRun = async (runId) => {
    const registryNow = JSON.parse(readFileSync(registryPath, "utf8"));
    const entry = registryNow.projects.find((p) => p.id === projectA.project_id);
    entry.run_id = runId;
    writeFileSync(registryPath, JSON.stringify(registryNow, null, 4), "utf8");
    await page.reload({ waitUntil: "domcontentloaded" });
    await page.waitForSelector(".nav-item", { timeout: 60000 });
    await clearOverlays();
    await navTo("Niðurstöður");
  };

  await switchRun(secondRun.run_id);
  await selectProject(projectA.project_id, secondRun.run_id, secondRun.findings.length);
  await openFindingFromResults(findingRun2);
  const panesRun2 = await waitForPanes(findingRun2);
  const run2Pass =
    panesRun2.length === 2 &&
    panesRun2[0].relPath.includes(findingRun2.source_rel_path) &&
    panesRun2[1].relPath.includes(findingRun2.target_rel_path) &&
    panesRun2.every((pane) => pane.markers >= 1);

  await switchRun(projectA.run_id);
  await selectProject(projectA.project_id, projectA.run_id, projectA.findings.length);
  await openFindingFromResults(findingA1);
  const panesBack = await waitForPanes(findingA1);
  const run2Paths = [findingRun2.source_rel_path, findingRun2.target_rel_path];
  result.journeys["same-project-run-switch"] = {
    pass:
      run2Pass &&
      panesBack[0].relPath.includes(findingA1.source_rel_path) &&
      panesBack[1].relPath.includes(findingA1.target_rel_path) &&
      panesBack.every((pane) => pane.markers >= 1) &&
      run2Paths.every(
        (path) =>
          !panesBack[0].relPath.includes(path) && !panesBack[1].relPath.includes(path),
      ),
    run2: {
      runId: secondRun.run_id,
      findings: secondRun.findings.length,
      panes: panesRun2.map((pane) => ({ relPath: pane.relPath, markers: pane.markers })),
    },
    run1AfterReturn: {
      runId: projectA.run_id,
      findings: projectA.findings.length,
      panes: panesBack.map((pane) => ({ relPath: pane.relPath, markers: pane.markers })),
    },
    run2PathAbsent: run2Paths.every(
      (path) =>
        !panesBack[0].relPath.includes(path) && !panesBack[1].relPath.includes(path),
    ),
  };

  result.diagnostics.counts = {
    console: result.diagnostics.console.length,
    pageErrors: result.diagnostics.pageErrors.length,
    requestFailures: result.diagnostics.requestFailures.length,
  };
  result.summary = {
    journeys: Object.keys(result.journeys).length,
    passed: Object.values(result.journeys).filter((journey) => journey.pass === true).length,
    failed: Object.values(result.journeys).filter((journey) => journey.pass !== true).length,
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

