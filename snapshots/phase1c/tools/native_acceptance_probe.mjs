/**
 * PHASE-1C native Tauri/WebView2 evidence-focus acceptance driver.
 *
 * Verification only. Attaches to the explicitly identified isolated source
 * development app through its own debug-build opt-in (BIM_DEBUG_WS_PORT) and
 * records pane scale, page, scroll position and evidence-box containment. It
 * also exercises the same production PdfPane module directly for the rotated
 * page, different-page and both-pane geometry cases. No drawing content is
 * written into the report.
 *
 * Safety: before any input it verifies that the CDP endpoint lists exactly one
 * application target and refuses to continue otherwise.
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
const endpoint = argValue("--endpoint", "http://127.0.0.1:9345");
if (!fixturePath) throw new Error("--fixture is required");

const fixture = JSON.parse(readFileSync(fixturePath, "utf8"));
const PROJECT = fixture.projects.A;
const projectId = PROJECT.project_id;
const geometry = PROJECT.geometry;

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
    task: "PHASE-1C native acceptance of evidence zoom in the main review pane",
    environment:
      "actual Tauri/WebView2 source development app (debug), CDP via Playwright, isolated roots",
    target: targetReport,
    app_url: page.url(),
    fixture: {
      project: projectId,
      run_id: PROJECT.run_id,
      current_findings: PROJECT.current_finding_count,
      stale_finding_id: geometry.sheet_only.finding_id,
      geometry,
    },
    main_pane: {},
    direct_pane: {},
    navigation: {},
    diagnostics: {
      consoleErrors: [],
      consoleWarnings: [],
      pageErrors: [],
      requestFailures: [],
    },
  };

  page.on("console", (message) => {
    if (message.type() === "error") {
      result.diagnostics.consoleErrors.push(message.text().slice(0, 300));
    } else if (message.type() === "warning") {
      result.diagnostics.consoleWarnings.push(message.text().slice(0, 300));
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

  const waitFor = async (fn, arg, timeout = 60000) =>
    page.waitForFunction(fn, arg, { timeout });

  const dismissStartupOverlays = async () => {
    await page.evaluate(() => {
      for (const overlay of [...document.querySelectorAll(".overlay")]) {
        const button = overlay.querySelector(".modal-head button");
        if (button) button.click();
        else overlay.remove();
      }
    });
  };

  const navTo = async (label) => {
    await page.evaluate((wanted) => {
      const button = [...document.querySelectorAll(".nav-item")].find((el) =>
        (el.textContent || "").trim().includes(wanted),
      );
      if (button) button.click();
    }, label);
    await sleep(300);
  };

  const selectProject = async (id) => {
    await page.evaluate((wanted) => {
      const select = document.querySelector(".topbar select");
      select.value = wanted;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }, id);
    await waitFor(
      (wanted) => document.querySelector(".topbar select")?.value === wanted,
      id,
    );
    await sleep(400);
  };

  const setListMode = async (mode) => {
    await page.evaluate((value) => {
      const select = document.querySelector("#review-list-mode");
      if (!select) return;
      select.value = value;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }, mode);
    await waitFor(
      (value) => document.querySelector("#review-list-mode")?.value === value,
      mode,
      30000,
    );
    await sleep(500);
  };

  const waitProjectReady = async (expectedTotal) => {
    await waitFor(
      (wanted) => {
        if (document.querySelector(".topbar select")?.value !== wanted.id) return false;
        const text = document.querySelector("#findings-count")?.textContent || "";
        const parts = text.split("/").map((part) => part.trim());
        return (
          parts.length === 2 &&
          Number(parts[1].replace(/\./g, "")) === wanted.total
        );
      },
      { id: projectId, total: expectedTotal },
      120000,
    );
    await sleep(600);
  };

  const clickRow = async (key) => {
    const clicked = await page.evaluate((wanted) => {
      const row = document.querySelector(
        `.review-layout .list-item[data-finding-key="${wanted}"]`,
      );
      if (!row) return false;
      row.scrollIntoView({ block: "center" });
      row.click();
      return true;
    }, key);
    if (!clicked) throw new Error(`review row not found: ${key}`);
    await sleep(1200);
  };

  const waitActive = async (key) => {
    await waitFor(
      (wanted) =>
        document.querySelector(".review-layout .list-item.active")?.dataset
          .findingKey === wanted,
      key,
      30000,
    );
    await sleep(900);
  };

  const mainPaneState = () =>
    page.evaluate(() => {
      function read(rootSelector) {
        const root = document.querySelector(rootSelector);
        if (!root) return { present: false };
        const pane = root.querySelector(".pdf-viewer");
        const wrap = pane?.querySelector(".pdf-canvas-wrap");
        if (!wrap) return { present: true, wrap: false };
        const zoomText = pane.querySelector(".pdf-zoom-value")?.textContent || "";
        const scale = Number(zoomText.replace("%", "").trim()) / 100;
        const pageValue = Number(pane.querySelector(".pdf-page-input")?.value || 0);
        const wr = wrap.getBoundingClientRect();
        const boxes = [...pane.querySelectorAll(".evidence-box")];
        const markers = [...pane.querySelectorAll(".evidence-marker")];
        const activeBox =
          boxes.find((el) => el.classList.contains("pulse")) ??
          (boxes.length === 1 ? boxes[0] : null);
        const activeMarker = markers.length
          ? markers.find((el) => el.style.opacity === "1") ?? null
          : null;
        const box = activeBox;
        const marker = activeMarker;
        const paneSubs = [...pane.querySelectorAll(".pane-sub")].map(
          (el) => el.textContent,
        );
        const rectOf = (el) => {
          if (!el) return null;
          const r = el.getBoundingClientRect();
          return {
            left: r.left - wr.left,
            top: r.top - wr.top,
            right: r.right - wr.left,
            bottom: r.bottom - wr.top,
            width: r.width,
            height: r.height,
          };
        };
        const inside = (r) =>
          Boolean(
            r &&
              r.left >= -1 &&
              r.top >= -1 &&
              r.right <= wrap.clientWidth + 1 &&
              r.bottom <= wrap.clientHeight + 1,
          );
        const boxRect = rectOf(box);
        const markerRect = rectOf(marker);
        return {
          present: true,
          scale,
          zoom_text: zoomText,
          page: pageValue,
          pane_subs: paneSubs,
          overlay_boxes: boxes.length,
          overlay_markers: markers.length,
          active_overlay: Boolean(activeBox || activeMarker),
          scroll_left: Math.round(wrap.scrollLeft),
          scroll_top: Math.round(wrap.scrollTop),
          client_width: wrap.clientWidth,
          client_height: wrap.clientHeight,
          scroll_width: wrap.scrollWidth,
          scroll_height: wrap.scrollHeight,
          box: boxRect,
          box_inside: inside(boxRect),
          marker: markerRect,
          marker_inside: inside(markerRect),
          marker_center_offset: markerRect
            ? {
                x: Math.round(
                  markerRect.left + markerRect.width / 2 - wrap.clientWidth / 2,
                ),
                y: Math.round(
                  markerRect.top + markerRect.height / 2 - wrap.clientHeight / 2,
                ),
              }
            : null,
        };
      }
      return {
        source: read(".drawing-pane.grow-left"),
        target: read(".drawing-pane.grow-right"),
      };
    });

  const clickFit = async (side) => {
    const selector =
      side === "source"
        ? ".drawing-pane.grow-left .pdf-toolbar"
        : ".drawing-pane.grow-right .pdf-toolbar";
    const clicked = await page.evaluate((sel) => {
      const toolbar = document.querySelector(sel);
      const button = [...(toolbar?.querySelectorAll("button") ?? [])].find(
        (el) => el.getAttribute("title") === "Passa a\u00f0 s\u00ed\u00f0u",
      );
      if (!button) return false;
      button.click();
      return true;
    }, selector);
    await sleep(500);
    return clicked;
  };

  const clickNav = async (side, title) => {
    const selector =
      side === "source"
        ? ".drawing-pane.grow-left .evidence-nav"
        : ".drawing-pane.grow-right .evidence-nav";
    const clicked = await page.evaluate(
      ({ sel, wanted }) => {
        const nav = document.querySelector(sel);
        const button = [...(nav?.querySelectorAll("button") ?? [])].find(
          (el) => el.getAttribute("title") === wanted,
        );
        if (!button) return false;
        button.click();
        return true;
      },
      { sel: selector, wanted: title },
    );
    await sleep(900);
    return clicked;
  };

  const ensureAllMode = async () => {
    for (let attempt = 0; attempt < 4; attempt += 1) {
      await page.evaluate(() => {
        const select = document.querySelector("#review-list-mode");
        if (!select) return;
        select.value = "all";
        select.dispatchEvent(new Event("change", { bubbles: true }));
      });
      await sleep(800);
      const ready = await page.evaluate(
        (staleId) =>
          document.querySelector("#review-list-mode")?.value === "all" &&
          Boolean(
            document.querySelector(
              `.review-layout .list-item[data-finding-key="visual_finding:${staleId}"]`,
            ),
          ),
        geometry.sheet_only.finding_id,
      );
      if (ready) return;
    }
    throw new Error("review list did not stay in Allar with the stale row visible");
  };

  const waitPaneRel = async (sourceRel, targetRel) => {
    await waitFor(
      ({ s, t }) => {
        const source = document.querySelector(
          ".drawing-pane.grow-left .pdf-viewer .pane-sub",
        )?.textContent;
        const target = document.querySelector(
          ".drawing-pane.grow-right .pdf-viewer .pane-sub",
        )?.textContent;
        return (!s || source === s) && (!t || target === t);
      },
      { s: sourceRel, t: targetRel },
      30000,
    );
    await sleep(500);
  };

  const relsForKey = (key) => {
    const finding = PROJECT.findings.find(
      (f) => `${f.kind}:${f.finding_id}` === key,
    );
    return {
      source: finding?.source_rel_path ?? null,
      target: finding?.target_rel_path ?? null,
    };
  };

  const measureMain = async (label, key) => {
    const rels = relsForKey(key);
    await ensureAllMode();
    await clickRow(key);
    await waitActive(key);
    await waitPaneRel(rels.source, rels.target);
    const after = await mainPaneState();
    const fitSource = await clickFit("source");
    const fitTarget = await clickFit("target");
    const fit = await mainPaneState();
    await clickRow(key);
    await waitActive(key);
    await waitPaneRel(rels.source, rels.target);
    const refocus = await mainPaneState();
    return {
      label,
      key,
      fit_buttons_found: { source: fitSource, target: fitTarget },
      after_focus: after,
      fit_page: fit,
      refocus: refocus,
    };
  };

  // -----------------------------------------------------------------------
  // Main review pane journeys
  // -----------------------------------------------------------------------
  await page.waitForSelector(".nav-item", { timeout: 120000 });
  await dismissStartupOverlays();
  await navTo("Ni\u00f0urst\u00f6\u00f0ur");
  await selectProject(projectId);
  await navTo("Teikningayfirfer\u00f0");
  await waitFor(() => Boolean(document.querySelector("#review-list-mode")), null, 60000);
  await waitProjectReady(PROJECT.findings.length);
  await ensureAllMode();

  const normalKey = `visual_finding:${geometry.normal_rect.finding_id}`;
  const tinyKey = `visual_finding:${geometry.tiny_rect.finding_id}`;
  const pointKey = `visual_finding:${geometry.point_anchor.finding_id}`;
  const staleKey = `visual_finding:${geometry.sheet_only.finding_id}`;
  const sourceMultiKey = `phase3_finding:${geometry.source_multi.finding_id}`;
  const alphaKey = "visual_finding:" + PROJECT.findings.find(
    (f) => f.kind === "visual_finding" && !f.machine_stale &&
      f.source_point &&
      Math.abs(f.source_point.x - 256.6929168701172) < 0.01,
  )?.finding_id;

  result.main_pane.normal_rect = await measureMain("normal stored rectangle", normalKey);
  result.main_pane.tiny_rect = await measureMain("tiny stored rectangle", tinyKey);
  result.main_pane.point_anchor = await measureMain("native point anchor", pointKey);
  result.main_pane.sheet_only = await measureMain("sheet-only stale finding", staleKey);

  // Source-pane location navigation: two real source pages.
  const sourceMultiRels = relsForKey(sourceMultiKey);
  await ensureAllMode();
  await clickRow(sourceMultiKey);
  await waitActive(sourceMultiKey);
  await waitPaneRel(sourceMultiRels.source, sourceMultiRels.target);
  const sourceFitBefore = await clickFit("source");
  const sourceBeforeNav = await mainPaneState();
  const sourceNext = await clickNav("source", "N\u00e6sta sta\u00f0setning");
  await waitPaneRel(sourceMultiRels.source, sourceMultiRels.target);
  const sourceAfterNext = await mainPaneState();
  const sourcePrev = await clickNav("source", "Fyrri sta\u00f0setning");
  await waitPaneRel(sourceMultiRels.source, sourceMultiRels.target);
  const sourceAfterPrev = await mainPaneState();
  result.navigation.source = {
    key: sourceMultiKey,
    fit_click: sourceFitBefore,
    next_click: sourceNext,
    prev_click: sourcePrev,
    before_nav: sourceBeforeNav,
    after_next: sourceAfterNext,
    after_prev: sourceAfterPrev,
  };

  // Target-pane location navigation: anchor + reference context.
  const alphaRels = relsForKey(alphaKey);
  await ensureAllMode();
  await clickRow(alphaKey);
  await waitActive(alphaKey);
  await waitPaneRel(alphaRels.source, alphaRels.target);
  const targetFitBefore = await clickFit("target");
  const targetBeforeNav = await mainPaneState();
  const targetNext = await clickNav("target", "N\u00e6sta sta\u00f0setning");
  await waitPaneRel(alphaRels.source, alphaRels.target);
  const targetAfterNext = await mainPaneState();
  const targetPrev = await clickNav("target", "Fyrri sta\u00f0setning");
  await waitPaneRel(alphaRels.source, alphaRels.target);
  const targetAfterPrev = await mainPaneState();
  result.navigation.target = {
    key: alphaKey,
    fit_click: targetFitBefore,
    next_click: targetNext,
    prev_click: targetPrev,
    before_nav: targetBeforeNav,
    after_next: targetAfterNext,
    after_prev: targetAfterPrev,
  };

  // Rapid switching: final selection must own the final viewport.
  await page.evaluate(
    ({ normal, tiny, point }) => {
      for (const key of [normal, tiny, point]) {
        const row = document.querySelector(
          `.review-layout .list-item[data-finding-key="${key}"]`,
        );
        row?.click();
      }
    },
    { normal: normalKey, tiny: tinyKey, point: pointKey },
  );
  await waitFor(
    (pointKey) =>
      document.querySelector(".review-layout .list-item.active")?.dataset
        .findingKey === pointKey,
    pointKey,
    30000,
  );
  const pointRels = relsForKey(pointKey);
  await waitPaneRel(pointRels.source, pointRels.target);
  await sleep(600);
  result.navigation.rapid_switch = {
    sequence: [normalKey, tinyKey, pointKey],
    final_active_key: await page.evaluate(
      () =>
        document.querySelector(".review-layout .list-item.active")?.dataset
          .findingKey ?? null,
    ),
    final_panes: await mainPaneState(),
  };

  // -----------------------------------------------------------------------
  // Direct production PdfPane geometry journeys (source + target)
  result.direct_pane = await page.evaluate(
    async ({ projectId: pid, geometry: geo, relPaths, rotatedFrame, multiRelPath }) => {
      const mod = await import("/src/pdf/viewer.ts");
      const host = document.createElement("div");
      host.id = "phase1c-direct-host";
      host.style.cssText =
        "position:fixed;left:0;top:0;width:100vw;height:100vh;z-index:2147483647;background:#fff;display:flex;gap:8px;padding:8px;box-sizing:border-box;";
      document.body.appendChild(host);
      const makeCase = () => {
        const caseHost = document.createElement("div");
        caseHost.style.cssText =
          "position:absolute;inset:8px;display:flex;gap:8px;";
        host.appendChild(caseHost);
        const makeSide = (role) => {
          const holder = document.createElement("div");
          holder.style.cssText = "flex:1 1 0;min-width:0;height:100%;";
          caseHost.appendChild(holder);
          const pane = new mod.PdfPane({ title: role, role });
          pane.el.style.height = "100%";
          holder.appendChild(pane.el);
          return pane;
        };
        return {
          caseHost,
          source: makeSide("source"),
          target: makeSide("target"),
        };
      };
      const defaultFrame = {
        cropbox: [0, 0, 1191, 842],
        page_rect: [0, 0, 1191, 842],
        rotation: 0,
        coordinate_origin: "top-left",
        coordinate_unit: "pt",
      };
      const rect = (x0, y0, x1, y1) => ({
        x0,
        y0,
        x1,
        y1,
        width: Math.abs(x1 - x0),
        height: Math.abs(y1 - y0),
      });
      const location = (r, point, status = "exact") => ({
        status,
        reason: "PHASE-1C direct production pane geometry",
        rect: r,
        point,
        source_text: null,
        native_span_anchor: null,
        confidence: null,
        provenance: { origin: "phase1c_direct" },
      });
      const side = (role, relPath, frame, pageIndex, loc) => ({
        role,
        evidence_role: "phase1c_geometry",
        observed_evidence: true,
        evidence_id: null,
        drawing_identifier: null,
        page_uid: null,
        page_index: pageIndex,
        pdf: {
          rel_path: relPath,
          content_sha256: null,
          size_bytes: null,
          available: true,
        },
        frame,
        location: loc,
      });
      const read = (pane) => {
        const el = pane.el;
        const wrap = el.querySelector(".pdf-canvas-wrap");
        const zoomText = el.querySelector(".pdf-zoom-value")?.textContent || "";
        const scale = Number(zoomText.replace("%", "").trim()) / 100;
        const page = Number(el.querySelector(".pdf-page-input")?.value || 0);
        const wr = wrap.getBoundingClientRect();
        const boxes = [...el.querySelectorAll(".evidence-box")];
        const markers = [...el.querySelectorAll(".evidence-marker")];
        const activeBox =
          boxes.find((node) => node.classList.contains("pulse")) ??
          (boxes.length === 1 ? boxes[0] : null);
        const activeMarker = markers.find((node) => node.style.opacity === "1") ?? null;
        const box = activeBox;
        const marker = activeMarker;
        const relative = (node) => {
          if (!node) return null;
          const r = node.getBoundingClientRect();
          return {
            left: r.left - wr.left,
            top: r.top - wr.top,
            right: r.right - wr.left,
            bottom: r.bottom - wr.top,
            width: r.width,
            height: r.height,
          };
        };
        const inside = (r) =>
          Boolean(
            r &&
              r.left >= -1 &&
              r.top >= -1 &&
              r.right <= wrap.clientWidth + 1 &&
              r.bottom <= wrap.clientHeight + 1,
          );
        const boxRect = relative(box);
        const markerRect = relative(marker);
        return {
          scale,
          zoom_text: zoomText,
          page,
          overlay_boxes: boxes.length,
          overlay_markers: markers.length,
          active_overlay: Boolean(activeBox || activeMarker),
          scroll_left: Math.round(wrap.scrollLeft),
          scroll_top: Math.round(wrap.scrollTop),
          client_width: wrap.clientWidth,
          client_height: wrap.clientHeight,
          scroll_width: wrap.scrollWidth,
          scroll_height: wrap.scrollHeight,
          box: boxRect,
          box_inside: inside(boxRect),
          marker: markerRect,
          marker_inside: inside(markerRect),
          marker_center_offset: markerRect
            ? {
                x: Math.round(
                  markerRect.left + markerRect.width / 2 - wrap.clientWidth / 2,
                ),
                y: Math.round(
                  markerRect.top + markerRect.height / 2 - wrap.clientHeight / 2,
                ),
              }
            : null,
        };
      };
      const expandedRect = (baseRect) =>
        mod.expandFocusRect(baseRect, mod.EVIDENCE_MIN_FOCUS_PT);
      const expectedScale = (pane, baseRect, frame) => {
        const expanded = expandedRect(baseRect);
        let width = expanded.width;
        let height = expanded.height;
        const rotation = Number(frame.rotation || 0) % 360;
        if (rotation === 90 || rotation === 270) [width, height] = [height, width];
        const wrap = pane.el.querySelector(".pdf-canvas-wrap");
        const availW = Math.max(120, wrap.clientWidth - 48);
        const availH = Math.max(120, wrap.clientHeight - 48);
        return Math.max(
          0.1,
          Math.min(4, Math.min(availW / width, availH / height) * 0.82),
        );
      };

      const cases = [
        {
          name: "rect",
          rel: { source: relPaths.source, target: relPaths.target },
          frame: defaultFrame,
          pageIndex: 0,
          baseRect: rect(200, 500, 360, 560),
          point: null,
        },
        {
          name: "tiny_rect",
          rel: { source: relPaths.source, target: relPaths.target },
          frame: defaultFrame,
          pageIndex: 0,
          baseRect: rect(251, 556, 261, 564),
          point: null,
        },
        {
          name: "point",
          rel: { source: relPaths.source, target: relPaths.target },
          frame: defaultFrame,
          pageIndex: 0,
          baseRect: null,
          point: { x: 300, y: 530 },
        },
        {
          name: "rotated",
          rel: { source: relPaths.rotated, target: relPaths.rotated },
          frame: rotatedFrame,
          pageIndex: 0,
          baseRect: rect(200, 500, 360, 560),
          point: null,
        },
        {
          name: "different_page",
          rel: { source: multiRelPath, target: multiRelPath },
          frame: defaultFrame,
          pageIndex: 1,
          baseRect: rect(250, 480, 450, 560),
          point: null,
        },
        {
          name: "sheet_only",
          rel: { source: multiRelPath, target: multiRelPath },
          frame: defaultFrame,
          pageIndex: 1,
          baseRect: null,
          point: null,
        },
      ];

      const out = {};
      try {
        for (const item of cases) {
          const { caseHost, source, target } = makeCase();
          try {
            for (const pane of [source, target]) {
              const role = pane === source ? "source" : "target";
              const rel = item.rel[role];
              await pane.load(pid, rel);
              await new Promise((r) => setTimeout(r, 300));
              const before = read(pane);
              const baseRect =
                item.baseRect ??
                (item.point
                  ? rect(item.point.x, item.point.y, item.point.x, item.point.y)
                  : null);
              const hasFocusGeometry = Boolean(item.baseRect || item.point);
              const expected = hasFocusGeometry
                ? expectedScale(pane, baseRect, item.frame)
                : null;
              pane.setEvidence(
                [side(role, rel, item.frame, item.pageIndex, location(item.baseRect, item.point, item.baseRect ? "exact" : (item.point ? "approximate" : "sheet_only")))],
                0,
              );
              await pane.focusEvidence();
              await new Promise((r) => setTimeout(r, 400));
              const after = read(pane);
              out[item.name] = out[item.name] || {};
              out[item.name][role] = {
                rel_path: rel,
                page_index: item.pageIndex,
                frame_rotation: item.frame.rotation,
                expanded_focus_pt: hasFocusGeometry
                  ? {
                      width: expandedRect(baseRect).width,
                      height: expandedRect(baseRect).height,
                    }
                  : null,
                minimum_focus_pt: mod.EVIDENCE_MIN_FOCUS_PT,
                before_focus: before,
                expected_scale_from_expanded:
                  expected === null ? null : Number(expected.toFixed(4)),
                after_focus: after,
                scale_after_matches_expanded:
                  expected === null ? null : Math.abs(after.scale - expected) <= 0.011,
              };
            }
          } finally {
            source.destroy();
            target.destroy();
            caseHost.remove();
          }
        }
      } finally {
        host.remove();
      }
      return out;
    },
    {
      projectId,
      geometry,
      relPaths: {
        source: PROJECT.findings.find(
          (f) => f.kind === "visual_finding" && f.source_rect,
        )?.source_rel_path,
        target: PROJECT.findings.find(
          (f) => f.kind === "visual_finding" && f.target_rect,
        )?.target_rel_path,
        rotated: geometry.rotated_target.target_rel_path,
      },
      rotatedFrame: geometry.rotated_target.target_frame,
      multiRelPath: geometry.multi_page_rel_path,
    },
  );

  result.diagnostics.after_checks = {
    console_errors: result.diagnostics.consoleErrors.length,
    console_warnings: result.diagnostics.consoleWarnings.length,
    page_errors: result.diagnostics.pageErrors.length,
    request_failures: result.diagnostics.requestFailures.length,
  };

  mkdirSync(dirname(outPath), { recursive: true });
  writeFileSync(outPath, JSON.stringify(result, null, 2), "utf8");
  console.log(
    JSON.stringify(
      {
        main: Object.keys(result.main_pane),
        direct: Object.keys(result.direct_pane),
        navigation: Object.keys(result.navigation),
        diagnostics: result.diagnostics.after_checks,
      },
      null,
      2,
    ),
  );
  await browser.close().catch(() => {});
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});

