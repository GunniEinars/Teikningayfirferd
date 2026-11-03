/**
 * CORE-AI-8 — Results projection-cache and invalidation probe.
 *
 * Runs the REAL built frontend (`desktop/dist`) in headless Chromium with a
 * controlled fake Tauri IPC. It exercises the eight cache/invalidation cases in
 * the CORE-AI-8 mission against the production code paths:
 *
 *   1. opening a project
 *   2. changing the selected project
 *   3. receiving a new analysis contract
 *   4. completing an analysis (idle poll -> loadContract)
 *   5. changing a reviewer decision (Drawing Review -> Results)
 *   6. manually refreshing a projection
 *   7. an outdated response landing after a project switch
 *   8. navigating away from and back to Results
 *
 * The fake IPC is deliberately a *blocking* main-thread model (the current Tauri
 * non-async command behaviour) so projection request counts and ordering are
 * realistic. It stores no production data; the contract is the repository demo
 * fixture with synthetic per-project markers.
 *
 * Run (from the repository root, after `cd desktop; npm run build`):
 *   node snapshots/core_ai_8/cache_safety_probe.mjs --out snapshots/core_ai_8/cache-safety.json
 */

import { createRequire } from "node:module";
import { createServer } from "node:http";
import { readFileSync, existsSync, readdirSync, writeFileSync, mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join, extname, normalize, sep } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const repo = join(here, "..", "..");
const desktop = join(repo, "desktop");
const dist = join(desktop, "dist");
const require = createRequire(import.meta.url);

function argValue(name, fallback) {
  const idx = process.argv.indexOf(name);
  if (idx >= 0 && process.argv[idx + 1]) return process.argv[idx + 1];
  return fallback;
}

const outPath = argValue("--out", join(here, "cache-safety.json"));
const label = argValue("--label", "core-ai-8-cache");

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
  for (const c of candidates) {
    try {
      if (existsSync(c)) return require(c);
    } catch {
      /* try next */
    }
  }
  return null;
}

function resolveChromium() {
  if (process.env.CHROMIUM_PATH && existsSync(process.env.CHROMIUM_PATH)) {
    return process.env.CHROMIUM_PATH;
  }
  const cache = join(process.env.LOCALAPPDATA ?? "", "ms-playwright");
  if (!existsSync(cache)) return null;
  const dirs = readdirSync(cache).filter((d) => d.startsWith("chromium"));
  const ordered = [
    ...dirs.filter((d) => d.includes("headless_shell")).sort().reverse(),
    ...dirs.filter((d) => !d.includes("headless_shell")).sort().reverse(),
  ];
  const rels = [
    ["chrome-headless-shell-win64", "chrome-headless-shell.exe"],
    ["chrome-win64", "chrome.exe"],
    ["chrome-win", "headless_shell.exe"],
    ["chrome-win", "chrome.exe"],
  ];
  for (const d of ordered) {
    for (const [dir, exe] of rels) {
      const p = join(cache, d, dir, exe);
      if (existsSync(p)) return p;
    }
  }
  return null;
}

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".wasm": "application/wasm",
  ".png": "image/png",
  ".ico": "image/x-icon",
};

function startStaticServer(root) {
  const server = createServer((req, res) => {
    try {
      const url = new URL(req.url, "http://localhost");
      let file = normalize(join(root, decodeURIComponent(url.pathname)));
      if (file !== root && !file.startsWith(root + sep)) {
        res.writeHead(403).end();
        return;
      }
      if (!existsSync(file) || url.pathname === "/") file = join(root, "index.html");
      const body = readFileSync(file);
      res.writeHead(200, { "content-type": MIME[extname(file)] ?? "application/octet-stream" });
      res.end(body);
    } catch {
      res.writeHead(404).end();
    }
  });
  return new Promise((resolve) => server.listen(0, "127.0.0.1", () => resolve(server)));
}

const initScript = ({ contractTemplate, projects, runStatusTemplate }) => {
  const probe = {
    counts: Object.create(null),
    calls: [],
    config: {
      viewReferenceDelay: Object.create(null),
      viewReferenceVersion: Object.create(null),
      viewReferenceMarker: Object.create(null),
      contractRunOverride: Object.create(null),
      contractDelay: Object.create(null),
      projectRun: Object.create(null),
      startRun: null,
      jobActiveOnce: false,
      jobActivePolls: 0,
      jobActive: false,
      acceptedFinding: false,
    },
    errors: [],
  };
  window.__probe = probe;

  const delay = (ms) => new Promise((r) => setTimeout(r, ms));
  const now = () => performance.now();
  let mainTail = Promise.resolve();

  const projectFor = (projectId) =>
    projects.find((p) => p.id === projectId) || projects[0];
  const runFor = (projectId) => {
    const p = projectFor(projectId);
    return probe.config.contractRunOverride[projectId] || p.run_id;
  };
  const markerFor = (projectId) => {
    const override = probe.config.viewReferenceMarker[projectId];
    if (override) return override;
    const base = projectFor(projectId).marker;
    const version = probe.config.viewReferenceVersion[projectId] || 1;
    return `${base}-${version}`;
  };

  const contractFor = (projectId) => {
    const project = projectFor(projectId);
    const contract = JSON.parse(JSON.stringify(contractTemplate));
    contract.run = { ...contract.run, run_id: runFor(projectId), status: "completed" };
    contract.findings = (contract.findings || []).map((f, index) => ({
      ...f,
      title_is: `${project.titleMarker}${index === 0 ? "" : `-${index}`}`,
      review_status: index === 0 && probe.config.acceptedFinding ? "accepted" : f.review_status,
    }));
    return contract;
  };

  function resultFor(cmd, args) {
    const projectId =
      (args && (args.projectId || args.project_id)) || projects[0].id;
    const project = projectFor(projectId);
    switch (cmd) {
      case "get_settings":
        return { theme: "system", python_path: null, engine_dir: null, locale: "is" };
      case "get_ai_settings":
        return {
          provider: "deepseek",
          model: "offline",
          model_label: "Offline",
          source: "none",
          source_label: "",
          has_stored_key: false,
        };
      case "v2_available":
        return true;
      case "v2_dev_available":
        return false;
      case "v2_live_authorization":
        return { state: "not_authorized", authorization: null };
      case "diagnostics":
        return {
          app_version: "0.5.3 (probe)",
          build_target: "x86_64-pc-windows-gnu",
          build_host: "x86_64-pc-windows-gnu",
          is_windows_gnu: true,
          distribution: "installed-dev",
          installed: false,
          installed_dev: true,
          webview2_loader_filename: "WebView2Loader.dll",
          debug_build: true,
          remote_debug_enabled: false,
          app_data_dir: "<probe>",
          engine_data_root: "<probe>",
          python_path: null,
          python_ok: true,
          bridge_script: null,
          engine_dir: null,
          engine_importable: true,
          pymupdf_version: "1.27.2.3",
          spatial_engine_importable: true,
          shapely_version: "2.2.0",
          geos_version: "3.14.1",
          engine_error: null,
          default_engine_data_dir: "<probe>",
          startup_ok: true,
          startup_message_is: "Greiningarvélin er tiltæk.",
        };
      case "list_projects":
        return projects.map((p) => ({
          ...p,
          run_id: probe.config.projectRun[p.id] || p.run_id,
          cloud_authorized: false,
          cloud_consent: "authorized",
        }));
      case "read_review_contract":
        return contractFor(projectId);
      case "run_status":
        return { ...runStatusTemplate, run_id: runFor(projectId) };
      case "visual_status":
        return { run_id: runFor(projectId), visual_run_id: null, status: "not_started" };
      case "ocr_status":
        return { available: false, state: "disabled" };
      case "start_analysis":
        // A fresh review atomically moves the registry to a new run. The
        // Results contract is intentionally not reloaded until the job settles.
        {
          const request = args?.req || {};
          const startedFor = request.project_id || projectId;
          const requestedRun = probe.config.startRun;
          probe.config.startRun = null;
          const newRun = requestedRun || `${startedFor}-NEW-RUN`;
          probe.config.projectRun[startedFor] = newRun;
          if (!requestedRun) {
            probe.config.viewReferenceMarker[startedFor] =
              `${projectFor(startedFor).marker}-NEW-RUN`;
          }
          probe.config.jobActive = true;
          probe.config.jobActiveOnce = false;
          return {
            active: true,
            run_id: newRun,
            phase: "running",
            message_is: "greining",
          };
        }
      case "analysis_job":
        if (probe.config.jobActive) {
          return {
            active: true,
            run_id: probe.config.projectRun[projectId] || runFor(projectId),
            phase: "running",
            message_is: "greining",
          };
        }
        if (probe.config.jobActiveOnce) {
          probe.config.jobActiveOnce = false;
          probe.config.jobActivePolls = 0;
          return {
            active: true,
            run_id: runFor(projectId),
            phase: "running",
            message_is: "greining",
          };
        }
        if (probe.config.jobActivePolls < 1) {
          probe.config.jobActivePolls += 1;
          return {
            active: true,
            run_id: runFor(projectId),
            phase: "running",
            message_is: "greining",
          };
        }
        return null;
      case "review_assistant_info":
        return {
          contract: "review-assistant/1.2.0",
          version: "1.2.0",
          language: "is",
          capabilities: {
            review_assistant: true,
            grounded_retrieval: true,
            model_required: false,
            network_required: false,
          },
          intents: [
            {
              id: "overview.summary",
              question: "Hvað fannst í yfirferðinni?",
              description: "Samantekt",
            },
          ],
          examples: [],
          grounding: "persisted review contract",
        };
      case "read_dimension_annotations":
        return {
          available: false,
          reason: `DIM-${project.marker}`,
          annotations: [],
          counts: { by_stage: {} },
        };
      case "read_view_references":
        return {
          available: false,
          reason: markerFor(projectId),
          counts: {},
          groups: [],
          refused_references_total: 0,
          drawing_set_review: null,
        };
      case "ask_review":
        return {
          contract: "review-assistant/1.2.0",
          version: "1.2.0",
          question: String(args && args.question ? args.question : ""),
          intent: "overview.summary",
          supported: true,
          parameters: {},
          scope: {
            project_id: project.id,
            run_id: runFor(projectId),
            contract_version: "1.32.0",
            generated_at: "probe",
          },
          context: { version: "1.0.0", status: "absent" },
          status: "answered",
          answer_is: `ANSWER-${project.marker}`,
          warnings_is: [],
          items: [],
          evidence_links: [],
          facts: {},
          data_layer: { technical_limitations: [] },
        };
      case "review_finding":
        probe.config.acceptedFinding = true;
        return {
          finding_kind: args.kind,
          finding_id: args.findingId,
          run_id: runFor(projectId),
          visual_run_id: null,
          previous_status: "unreviewed",
          new_status: args.status,
          note: args.note ?? null,
          reviewed_by: "probe-reviewer",
          reviewed_at: "2026-11-02T00:00:00Z",
          review_revision: 1,
          event_id: 1,
          history: [],
          event_count: 1,
        };
      case "review_history":
        return {
          run_id: runFor(projectId),
          finding_kind: args.kind,
          finding_id: args.findingId,
          events: [],
          event_count: 0,
        };
      case "resolve_source":
        return { path: "<probe>", rel_path: args.relPath ?? "" };
      case "read_source_pdf":
        return new ArrayBuffer(0);
      default:
        return {};
    }
  }

  window.__TAURI_INTERNALS__ = {
    invoke(cmd, args) {
      const enq = now();
      probe.counts[cmd] = (probe.counts[cmd] || 0) + 1;
      const rec = { cmd, projectId: args && (args.projectId || args.project_id), enq, start: null, end: null };
      probe.calls.push(rec);
      const asyncCmd = cmd === "ask_review" || cmd === "review_assistant_info";
      const viewRefDelay =
        cmd === "read_view_references"
          ? probe.config.viewReferenceDelay[args?.projectId] ?? 0
          : 0;
      const contractDelay =
        cmd === "read_review_contract"
          ? probe.config.contractDelay[args?.projectId] ?? 0
          : 0;
      const dur = asyncCmd ? (cmd === "ask_review" ? 40 : 5) : (cmd === "read_view_references" ? viewRefDelay : contractDelay || 30);
      if (asyncCmd) {
        const ahead = mainTail;
        return ahead.then(async () => {
          rec.start = now();
          await delay(dur);
          rec.end = now();
          return resultFor(cmd, args);
        });
      }
      mainTail = mainTail.then(async () => {
        rec.start = now();
        await delay(dur);
        rec.end = now();
      });
      return mainTail.then(() => resultFor(cmd, args));
    },
    transformCallback: () => 1,
    unregisterCallback: () => {},
    convertFileSrc: (p) => p,
  };
};

async function main() {
  const pw = resolvePlaywrightCore();
  const chromiumPath = resolveChromium();
  if (!pw || !chromiumPath) {
    console.error("SKIP: playwright-core or Chromium not available");
    process.exit(0);
  }
  const demo = JSON.parse(readFileSync(join(desktop, "src", "demo-data.json"), "utf8"));
  const contractTemplate = demo.contract;
  const runStatusTemplate = demo.run_status;
  const projects = [
    {
      ...demo.projects[0],
      id: "proj-A",
      run_id: "run-A1",
      name: "Project A",
      marker: "REF-A",
      titleMarker: "TITLE-A",
    },
    {
      ...demo.projects[1],
      id: "proj-B",
      run_id: "run-B1",
      name: "Project B",
      marker: "REF-B",
      titleMarker: "TITLE-B",
    },
  ];

  const server = await startStaticServer(dist);
  const base = `http://127.0.0.1:${server.address().port}/`;
  const browser = await pw.chromium.launch({
    executablePath: chromiumPath,
    headless: true,
    args: ["--no-sandbox", "--disable-gpu"],
  });
  const result = {
    label,
    base,
    cases: {},
    consoleErrors: [],
    pageErrors: [],
    failedRequests: [],
  };

  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    page.on("pageerror", (e) => result.pageErrors.push(`pageerror: ${e.message}`));
    page.on("console", (m) => {
      if (m.type() === "error") result.consoleErrors.push(m.text());
    });
    page.on("requestfailed", (r) => result.failedRequests.push(r.url()));
    await page.addInitScript(initScript, {
      contractTemplate,
      projects,
      runStatusTemplate,
    });
    await page.goto(base, { waitUntil: "domcontentloaded" });

    const resultsText = () =>
      page.evaluate(() => {
        const host = document.querySelector(".view-host");
        const results = host?.children?.[1];
        return results?.textContent ?? "";
      });
    const waitForText = (text, timeout = 20000) =>
      page.waitForFunction(
        (t) => {
          const host = document.querySelector(".view-host");
          const results = host?.children?.[1];
          return (results?.textContent ?? "").includes(t);
        },
        text,
        { timeout },
      );
    const waitIdle = () =>
      page.waitForFunction(
        () => window.__probe && window.__probe.calls.every((c) => c.end != null),
        null,
        { timeout: 30000 },
      );
    const resetCounts = () =>
      page.evaluate(() => {
        window.__probe.counts = Object.create(null);
        window.__probe.calls = [];
      });
    const counts = () => page.evaluate(() => ({ ...window.__probe.counts }));
    const selectProject = async (id) => {
      await page.evaluate((projectId) => {
        const select = document.querySelector(".topbar select");
        select.value = projectId;
        select.dispatchEvent(new Event("change", { bubbles: true }));
      }, id);
    };
    const navTo = async (label) => {
      await page.evaluate((name) => {
        const buttons = Array.from(document.querySelectorAll("button"));
        const nav = buttons.find((b) => (b.textContent || "").trim() === name);
        if (nav) nav.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      }, label);
      await page.waitForTimeout(350);
    };
    const startAnalysisViaUi = async () => {
      await navTo("Verkefni");
      await page.waitForTimeout(300);
      const clicked = await page.evaluate(() => {
        const buttons = Array.from(document.querySelectorAll("button"));
        const start = buttons.find(
          (b) =>
            b.classList.contains("primary") &&
            (b.textContent || "").includes("Hefja heildaryfirferð"),
        );
        if (!start) return false;
        start.dispatchEvent(new MouseEvent("click", { bubbles: true }));
        return true;
      });
      await page.waitForTimeout(1200);
      await navTo("Niðurstöður");
      await page.waitForTimeout(300);
      return clicked;
    };

    // 1. Opening a project: exactly one projection load per new contract.
    await waitForText("REF-A-1");
    await waitIdle();
    result.cases.openProject = {
      counts: await counts(),
      visibleMarker: (await resultsText()).includes("REF-A-1"),
      dimensionsAutoLoaded: ((await counts()).read_dimension_annotations ?? 0) > 0,
    };

    // 2. Changing selected projects: new contract -> one fresh projection for B,
    //    and no A marker may remain in the visible Results page.
    await resetCounts();
    await selectProject("proj-B");
    await waitForText("REF-B-1");
    await waitIdle();
    const bText = await resultsText();
    result.cases.switchProject = {
      counts: await counts(),
      visibleB: bText.includes("REF-B-1"),
      visibleA: bText.includes("REF-A-1"),
      contractRunB: bText.includes("run-B1"),
    };

    // 3. Receiving a new analysis contract. Starting a fresh review moves the
    //    project's registry run id immediately; re-selecting the project then
    //    materializes the new contract and its evidence once.
    await page.evaluate(() => {
      window.__probe.config.startRun = "run-B2";
      window.__probe.config.contractRunOverride["proj-B"] = "run-B2";
      window.__probe.config.viewReferenceVersion["proj-B"] = 2;
      window.__probe.config.viewReferenceMarker["proj-B"] = null;
    });
    const startedB2 = await startAnalysisViaUi();
    await resetCounts();
    await selectProject("proj-B");
    await waitForText("REF-B-2", 25000);
    await waitIdle();
    result.cases.newAnalysisContract = {
      startedB2,
      counts: await counts(),
      visibleNewMarker: (await resultsText()).includes("REF-B-2"),
      visibleOldMarker: (await resultsText()).includes("REF-B-1"),
      runB2: (await resultsText()).includes("run-B2"),
    };

    // Let the job poll started by the previous selection settle before arming
    // the next completion scenario.
    await page.evaluate(() => {
      window.__probe.config.jobActive = false;
    });
    await page.waitForTimeout(3500);
    // Refresh the UI's job state so the Verkefni start control is available
    // again before the next synthetic fresh review.
    await selectProject("proj-B");
    await page.waitForTimeout(300);

    // 4. Completing an analysis: the 2 s poll observes idle, stops, reloads the
    //    contract and creates a new section for the same (new) run.
    await page.evaluate(() => {
      window.__probe.config.startRun = "run-B3";
      window.__probe.config.contractRunOverride["proj-B"] = "run-B3";
      window.__probe.config.viewReferenceVersion["proj-B"] = 3;
      window.__probe.config.viewReferenceMarker["proj-B"] = null;
    });
    const startedB3 = await startAnalysisViaUi();
    await resetCounts();
    // The start leaves the fake job active. Select the project (polling starts),
    // let the projection load, then make the job idle so the production 2 s poll
    // observes completion and performs its own loadContract + loadProjects.
    await selectProject("proj-B");
    await waitForText("REF-B-3", 30000);
    await page.evaluate(() => {
      window.__probe.config.jobActive = false;
    });
    await page.waitForFunction(
      () => (window.__probe.counts.read_review_contract || 0) >= 2,
      null,
      { timeout: 30000 },
    );
    await waitIdle();
    const completionCounts = await counts();
    result.cases.analysisCompletion = {
      startedB3,
      counts: completionCounts,
      completionReloaded: (completionCounts.read_review_contract || 0) >= 2,
      visibleMarker: (await resultsText()).includes("REF-B-3"),
      runB3: (await resultsText()).includes("run-B3"),
    };

    // 5. Reviewer decision: open the finding in Drawing Review, accept + save,
    //    return to Results. The evidence projection must be reused, not reloaded.
    await resetCounts();
    const rowClicked = await page.evaluate(() => {
      const row = document.querySelector("[data-finding-key]");
      if (!row) return false;
      row.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      return true;
    });
    await page.waitForTimeout(400);
    const accepted = await page.evaluate(() => {
      const accept = document.querySelector('button[data-review-status="accepted"]');
      if (!accept) return { ok: false, reason: "accept control not found" };
      accept.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      return { ok: true };
    });
    await page.waitForTimeout(100);
    const saved = await page.evaluate(() => {
      const buttons = Array.from(document.querySelectorAll("button"));
      const save = buttons.find((b) => (b.textContent || "").trim().includes("Vista yfirferð"));
      if (!save) return { ok: false, reason: "save control not found" };
      save.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      return { ok: true };
    });
    await page.waitForTimeout(400);
    const backToResults = await page.evaluate(() => {
      const buttons = Array.from(document.querySelectorAll("button"));
      const nav = buttons.find((b) => (b.textContent || "").trim() === "Niðurstöður");
      if (!nav) return false;
      nav.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      return true;
    });
    await page.waitForTimeout(400);
    result.cases.reviewerDecision = {
      rowClicked,
      accepted,
      saved,
      backToResults,
      counts: await counts(),
      projectionReloaded:
        ((await counts()).read_view_references ?? 0) > 0 ||
        ((await counts()).read_dimension_annotations ?? 0) > 0,
      acceptedVisible: (await resultsText()).includes("Samþykkt"),
    };

    // 6. Manual refresh: the per-card reload control forces a new read and the
    //    visible content updates in place.
    await page.evaluate(() => {
      window.__probe.config.viewReferenceVersion["proj-B"] = 4;
    });
    await resetCounts();
    const reloaded = await page.evaluate(() => {
      const card = document.querySelector("#view-reference-evidence");
      const buttons = Array.from(card?.querySelectorAll("button") ?? []);
      const reload = buttons.find((b) => (b.textContent || "").trim() === "Endurhlaða");
      if (!reload) return false;
      reload.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      return true;
    });
    await waitForText("REF-B-4", 20000);
    await waitIdle();
    result.cases.manualRefresh = {
      reloaded,
      counts: await counts(),
      visibleMarker: (await resultsText()).includes("REF-B-4"),
    };

    // 7. Outdated response after a project switch: A's projection is slow; B is
    //    fast. A's late response must never become visible under B.
    await page.evaluate(() => {
      window.__probe.config.contractRunOverride["proj-A"] = "run-A2";
      window.__probe.config.projectRun["proj-A"] = "run-A2";
      window.__probe.config.viewReferenceVersion["proj-A"] = 9;
      window.__probe.config.viewReferenceDelay["proj-A"] = 900;
      window.__probe.config.viewReferenceDelay["proj-B"] = 40;
      window.__probe.config.viewReferenceVersion["proj-B"] = 5;
    });
    await resetCounts();
    await selectProject("proj-A");
    await page.waitForTimeout(250);
    await selectProject("proj-B");
    await waitForText("REF-B-5", 20000);
    await page.waitForTimeout(1200);
    await waitIdle();
    const orderingText = await resultsText();
    result.cases.outdatedResponse = {
      visibleB: orderingText.includes("REF-B-5"),
      visibleLateA: orderingText.includes("REF-A-9"),
      runB: orderingText.includes("run-B3"),
      runLateA: orderingText.includes("run-A2"),
    };

    // 8. Navigating away and back: the mounted Results page and the per-contract
    //    section must be reused; no bridge projection is spawned by navigation.
    await resetCounts();
    const navigatedAway = await page.evaluate(() => {
      const buttons = Array.from(document.querySelectorAll("button"));
      const nav = buttons.find((b) => (b.textContent || "").trim() === "Teikningayfirferð");
      if (!nav) return false;
      nav.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      return true;
    });
    await page.waitForTimeout(300);
    const navigatedBack = await page.evaluate(() => {
      const buttons = Array.from(document.querySelectorAll("button"));
      const nav = buttons.find((b) => (b.textContent || "").trim() === "Niðurstöður");
      if (!nav) return false;
      nav.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      return true;
    });
    await page.waitForTimeout(300);
    result.cases.navigateAwayBack = {
      navigatedAway,
      navigatedBack,
      counts: await counts(),
      projectionReloaded:
        ((await counts()).read_view_references ?? 0) > 0 ||
        ((await counts()).read_dimension_annotations ?? 0) > 0,
      markerStillVisible: (await resultsText()).includes("REF-B-5"),
    };

    // 9. Analysis-run identity change while the previous run is still shown.
    //    A fresh review moves the registry run id immediately but deliberately
    //    keeps the previous Results contract until the job settles. A manual
    //    projection reload in that window reads by project id, so it must not
    //    display the new run's evidence under the old run's contract.
    await page.evaluate(() => {
      window.__probe.config.contractRunOverride["proj-A"] = null;
      window.__probe.config.viewReferenceVersion["proj-A"] = 20;
      window.__probe.config.viewReferenceMarker["proj-A"] = null;
      window.__probe.config.viewReferenceDelay["proj-A"] = 0;
      window.__probe.config.projectRun["proj-A"] = "run-A1";
      window.__probe.config.jobActive = false;
      window.__probe.config.jobActiveOnce = false;
    });
    await selectProject("proj-A");
    await waitForText("REF-A-20", 20000);
    await waitIdle();
    const beforeRunChange = await resultsText();
    await page.evaluate(() => {
      const buttons = Array.from(document.querySelectorAll("button"));
      const nav = buttons.find((b) => (b.textContent || "").trim() === "Verkefni");
      if (nav) nav.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    await page.waitForTimeout(500);
    const startClicked = await page.evaluate(() => {
      const buttons = Array.from(document.querySelectorAll("button"));
      const start = buttons.find(
        (b) =>
          b.classList.contains("primary") &&
          (b.textContent || "").includes("Hefja heildaryfirferð"),
      );
      if (!start) return false;
      start.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      return true;
    });
    await page.waitForTimeout(1200);
    await page.evaluate(() => {
      const buttons = Array.from(document.querySelectorAll("button"));
      const nav = buttons.find((b) => (b.textContent || "").trim() === "Niðurstöður");
      if (nav) nav.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    await page.waitForTimeout(400);
    const afterStartText = await resultsText();
    const reloadAfterRunChange = await page.evaluate(() => {
      const card = document.querySelector("#view-reference-evidence");
      const buttons = Array.from(card?.querySelectorAll("button") ?? []);
      const reload = buttons.find((b) => (b.textContent || "").trim() === "Endurhlaða");
      if (!reload) return false;
      reload.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      return true;
    });
    await page.waitForTimeout(1200);
    const afterRunChangeReload = await resultsText();
    result.cases.analysisRunIdentityChange = {
      startClicked,
      reloadAfterRunChange,
      oldRunStillShown: afterStartText.includes("run-A1"),
      oldMarkerBeforeReload: beforeRunChange.includes("REF-A-20"),
      newRunMarkerAfterReload: afterRunChangeReload.includes("REF-A-NEW-RUN"),
      newRunIdShown: afterRunChangeReload.includes("proj-A-NEW-RUN"),
      runChangedNotice: afterRunChangeReload.includes("Ný greining er í gangi"),
      mixedRunDisplayed:
        afterStartText.includes("run-A1") &&
        afterRunChangeReload.includes("REF-A-NEW-RUN"),
    };

    result.summary = {
      consoleErrors: result.consoleErrors.length,
      pageErrors: result.pageErrors.length,
      failedRequests: result.failedRequests.length,
    };
  } finally {
    await browser.close();
    server.close();
  }

  mkdirSync(dirname(outPath), { recursive: true });
  writeFileSync(outPath, JSON.stringify(result, null, 2), "utf8");
  console.log(JSON.stringify(result, null, 2));
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
