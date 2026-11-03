/**
 * CORE-AI-7 — Results/assistant responsiveness probe (sanitized evidence).
 *
 * Exercises the REAL built frontend (`desktop/dist`) in headless Chromium with
 * a controlled fake Tauri IPC layer. It does not use the demo-mode API stubs:
 * `inTauri()` is true because `window.__TAURI_INTERNALS__` is installed before
 * the application bundle runs.
 *
 * The fake `invoke` models the verified Tauri 2 behaviour that matters here:
 * a command declared without `async` (the read-only projections and status
 * commands) executes on the main thread, so those invocations are serialized
 * behind one another. Commands declared `async` (`ask_review`,
 * `review_assistant_info`) are dispatched after the currently queued main-thread
 * work but do not extend that serial queue.
 *
 * Durations are the observed medians from
 * `snapshots/core_ai_6r/bridge-timeline.txt`. This isolates the bridge-queue
 * contribution; it intentionally does not attempt to reproduce browser/V8 paint
 * cost.
 *
 * Run:
 *   node snapshots/core_ai_7/responsiveness_probe.mjs --out snapshots/core_ai_7/probe.json
 */

import { createRequire } from "node:module";
import { createServer } from "node:http";
import {
  readFileSync,
  existsSync,
  readdirSync,
  writeFileSync,
  mkdirSync,
} from "node:fs";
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

const outPath = argValue("--out", join(here, "probe.json"));
const label = argValue("--label", "current-tree");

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

const DURATIONS = {
  read_review_contract: 450,
  run_status: 20,
  visual_status: 20,
  ocr_status: 20,
  read_dimension_annotations: 450,
  read_view_references: 1200,
  review_assistant_info: 20,
  ask_review: 450,
  analysis_job: 5,
  get_settings: 5,
  get_ai_settings: 5,
  v2_available: 5,
  v2_dev_available: 5,
  diagnostics: 5,
  list_projects: 5,
};

const initScript = ({ data, durations }) => {
  const probe = {
    counts: Object.create(null),
    calls: [],
    pendingSync: 0,
    askStart: null,
    askDispatch: null,
    askEnd: null,
    pendingAtAsk: null,
    askQuestion: null,
  };
  window.__probe = probe;
  const now = () => performance.now();
  const delay = (ms) => new Promise((r) => setTimeout(r, ms));
  let mainTail = Promise.resolve();

  const projects = data.projects.map((p, i) => ({
    ...p,
    cloud_authorized: false,
    cloud_consent: i === 0 ? "required" : "authorized",
  }));
  const runIdFor = (projectId) => {
    const p = projects.find((x) => x.id === projectId);
    return p ? p.run_id : projects[0].run_id;
  };
  const projectFor = (projectId) =>
    projects.find((x) => x.id === projectId) || projects[0];

  function resultFor(cmd, args) {
    const projectId = (args && (args.projectId || args.project_id)) || projects[0].id;
    const project = projectFor(projectId);
    const runId = runIdFor(project.id);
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
        return projects;
      case "read_review_contract": {
        const contract = JSON.parse(JSON.stringify(data.contract));
        contract.run = { ...contract.run, run_id: runId };
        return contract;
      }
      case "run_status":
        return { ...data.run_status, run_id: runId };
      case "visual_status":
        return { run_id: runId, visual_run_id: null, status: "not_started" };
      case "ocr_status":
        return {};
      case "analysis_job":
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
          examples: [
            {
              id: "overview.summary",
              question: "Hvað fannst í yfirferðinni?",
              description: "Samantekt",
            },
          ],
          grounding: "persisted review contract",
        };
      case "read_dimension_annotations":
        return { available: true, annotations: [], counts: { by_stage: {} }, reason: null };
      case "read_view_references":
        return {
          available: true,
          groups: [],
          counts: {},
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
            run_id: runId,
            contract_version: "1.32.0",
            generated_at: "probe",
          },
          context: { version: "1.0.0", status: "absent" },
          status: "answered",
          answer_is: "Þetta er staðfest svar úr vistuðu samningsgögnunum.",
          warnings_is: [],
          items: [],
          evidence_links: [],
          facts: {},
          data_layer: { technical_limitations: [] },
        };
      default:
        return {};
    }
  }

  window.__TAURI_INTERNALS__ = {
    invoke(cmd, args) {
      const enq = now();
      probe.counts[cmd] = (probe.counts[cmd] || 0) + 1;
      const rec = { cmd, enq, start: null, end: null };
      probe.calls.push(rec);
      const dur = durations[cmd] ?? 5;
      const asyncCmd = cmd === "ask_review" || cmd === "review_assistant_info";
      if (cmd === "ask_review") {
        probe.pendingAtAsk = probe.pendingSync;
        probe.askDispatch = null;
      }
      if (asyncCmd) {
        const ahead = mainTail;
        return ahead.then(async () => {
          rec.start = now();
          if (cmd === "ask_review") probe.askDispatch = rec.start;
          await delay(dur);
          rec.end = now();
          if (cmd === "ask_review") probe.askEnd = rec.end;
          return resultFor(cmd, args);
        });
      }
      probe.pendingSync += 1;
      mainTail = mainTail.then(async () => {
        rec.start = now();
        await delay(dur);
        probe.pendingSync -= 1;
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
  const data = JSON.parse(readFileSync(join(desktop, "src", "demo-data.json"), "utf8"));
  const server = await startStaticServer(dist);
  const base = `http://127.0.0.1:${server.address().port}/`;
  const browser = await pw.chromium.launch({
    executablePath: chromiumPath,
    headless: true,
    args: ["--no-sandbox", "--disable-gpu"],
  });
  const result = { label, base, steps: {}, bootstrap: null, burst: null, errors: [] };
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    page.on("pageerror", (e) => result.errors.push(`pageerror: ${e.message}`));
    page.on("console", (m) => {
      if (m.type() === "error") result.errors.push(`console: ${m.text()}`);
    });
    await page.addInitScript(initScript, { data, durations: DURATIONS });
    const t0 = Date.now();
    await page.goto(base, { waitUntil: "domcontentloaded" });
    result.steps.gotoMs = Date.now() - t0;

    // Bootstrap settles once the first contract has loaded and the serial
    // main-thread queue has drained.
    await page.waitForFunction(
      () =>
        window.__probe &&
        window.__probe.counts.read_review_contract > 0 &&
        window.__probe.pendingSync === 0,
      null,
      { timeout: 60000 },
    );
    await page.waitForTimeout(400);
    result.bootstrap = await page.evaluate(() => ({
      counts: { ...window.__probe.counts },
      calls: window.__probe.calls.map((c) => ({
        cmd: c.cmd,
        enq: Math.round(c.enq),
        start: c.start == null ? null : Math.round(c.start),
        end: c.end == null ? null : Math.round(c.end),
      })),
    }));

    const projectB = data.projects[1] || data.projects[0];
    // A fresh project open: new contract object, cold inspector projections.
    result.steps.burstStart = Date.now();
    await page.evaluate((projectId) => {
      window.__probe.counts = Object.create(null);
      window.__probe.calls = [];
      const select = document.querySelector(".topbar select");
      if (!select) throw new Error("project select not found");
      select.value = projectId;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }, projectB.id);

    // Let the burst's contract render enqueue its inspector projections, then
    // ask while that background work is still pending (the CORE-AI-6R moment).
    await page.waitForTimeout(700);
    const asked = await page.evaluate(() => {
      const cards = Array.from(document.querySelectorAll(".view-host .card"));
      const card = cards.find((c) =>
        (c.querySelector("h2")?.textContent || "").includes("Spyrja"),
      );
      if (!card) return { ok: false, reason: "assistant card not found" };
      const input = card.querySelector('input.input');
      const form = card.querySelector('form[role="search"]');
      if (!input || !form) return { ok: false, reason: "assistant form not found" };
      const question = "Hvað fannst í yfirferðinni?";
      input.value = question;
      window.__probe.askQuestion = question;
      window.__probe.askStart = performance.now();
      form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
      return { ok: true };
    });
    result.steps.ask = asked;
    if (asked.ok) {
      await page.waitForFunction(() => window.__probe.askEnd != null, null, {
        timeout: 60000,
      });
    }
    await page.waitForFunction(() => window.__probe.pendingSync === 0, null, {
      timeout: 60000,
    });
    await page.waitForTimeout(300);

    result.burst = await page.evaluate(() => {
      const p = window.__probe;
      return {
        counts: { ...p.counts },
        pendingAtAsk: p.pendingAtAsk,
        askStart: p.askStart == null ? null : Math.round(p.askStart),
        askDispatch: p.askDispatch == null ? null : Math.round(p.askDispatch),
        askEnd: p.askEnd == null ? null : Math.round(p.askEnd),
        queueWaitMs:
          p.askStart != null && p.askDispatch != null
            ? Math.round(p.askDispatch - p.askStart)
            : null,
        processingMs:
          p.askDispatch != null && p.askEnd != null
            ? Math.round(p.askEnd - p.askDispatch)
            : null,
        totalMs:
          p.askStart != null && p.askEnd != null
            ? Math.round(p.askEnd - p.askStart)
            : null,
        calls: p.calls.map((c) => ({
          cmd: c.cmd,
          enq: Math.round(c.enq),
          start: c.start == null ? null : Math.round(c.start),
          end: c.end == null ? null : Math.round(c.end),
        })),
      };
    });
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
