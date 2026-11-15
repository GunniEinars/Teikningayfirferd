/**
 * Rendered geometry check for the layout/scroll fix (Phase 6D).
 *
 * Serves the built frontend (`desktop/dist`) to a headless Chromium and asserts,
 * on the real rendered DOM, that:
 *   - no page-level vertical/horizontal scrolling (the shell never scrolls),
 *   - every page's scroll container can actually reach its bottom,
 *   - every interactive control is reachable (scroll-into-view lands in-view),
 *   - the review workspace fits the bounded content box exactly.
 *
 * The frontend runs in demo mode outside Tauri, so this exercises the real
 * layout engine with representative data without touching any project data.
 *
 * Dependency-light: playwright-core is loaded from an explicit path
 * (`KILO_PLAYWRIGHT_CORE`), the local node_modules, or a Chromium shipped with a
 * common editor install. The Chromium binary is taken from `CHROMIUM_PATH` or the
 * Playwright browser cache. When neither is available the script prints SKIP and
 * exits 0, so it is safe to run in any environment.
 *
 * Run: npm --prefix desktop run build ; npm --prefix desktop run test:layout:browser
 */

import { createRequire } from "node:module";
import { createServer } from "node:http";
import { readFileSync, existsSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join, extname, normalize, sep } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const desktop = join(here, "..");
const dist = join(desktop, "dist");
const require = createRequire(import.meta.url);

function resolvePlaywrightCore() {
  const candidates = [
    process.env.KILO_PLAYWRIGHT_CORE,
    join(desktop, "node_modules", "playwright-core"),
    join(desktop, "node_modules", "playwright"),
  ].filter(Boolean);
  const vscodeRoots = [
    process.env.LOCALAPPDATA && join(process.env.LOCALAPPDATA, "Programs", "Microsoft VS Code", "resources", "app", "node_modules", "playwright-core"),
    process.env.LOCALAPPDATA && join(process.env.LOCALAPPDATA, "Programs", "Antigravity", "resources", "app", "node_modules", "playwright-core"),
  ].filter(Boolean);
  for (const c of [...candidates, ...vscodeRoots]) {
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
  // Prefer the lightweight headless shell, then a full chromium install.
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

const PAGE_AUDIT = () => {
  const nav = (name) => {
    const b = [...document.querySelectorAll(".nav-item")].find((x) => (x.textContent || "").includes(name));
    b.click();
  };
  const active = () =>
    [...document.querySelectorAll(".view-host > .content")].find((c) => getComputedStyle(c).display !== "none");

  const audit = (label) => {
    const c = active();
    const host = document.querySelector(".view-host");
    // Positive control: a genuinely visible control placed outside the
    // viewport must still be counted as unreachable. This proves the
    // visibility filter keeps real controls and the reachability probe can
    // fail; it is never a real product control.
    const probe = document.createElement("button");
    probe.type = "button";
    probe.textContent = "__ev16b1_visibility_probe__";
    probe.style.cssText =
      "position:fixed;left:0;width:60px;height:20px;padding:0;border:0;" +
      "visibility:visible;opacity:1;display:block;";
    probe.style.top = `${window.innerHeight + 240}px`;
    c.appendChild(probe);
    // `offsetParent !== null` is not a visibility test for descendants of a
    // closed <details> in current Chromium/WebView2: they keep a layout rect
    // but are not painted or focusable (EV-16A). checkVisibility is the
    // correct test.
    const visible = (e) =>
      typeof e.checkVisibility === "function"
        ? e.checkVisibility({
            contentVisibilityAuto: true,
            visibilityProperty: true,
            opacityProperty: true,
          })
        : e.offsetParent !== null;
    const els = [...c.querySelectorAll("button, select, input, textarea, a, .list-item, tr")].filter(
      visible,
    );
    let vFail = 0;
    let probeCaught = false;
    for (const b of els) {
      b.scrollIntoView({ block: "center" });
      const r = b.getBoundingClientRect();
      const reachable = r.top >= 0 && r.bottom <= window.innerHeight;
      if (b === probe) probeCaught = !reachable;
      else if (!reachable) vFail++;
    }
    probe.remove();
    // Reachability of the very bottom of the scroll container. Only meaningful
    // when the container is genuinely user-scrollable (not overflow:hidden).
    c.scrollTop = c.scrollHeight;
    const reachedBottom = Math.abs(c.scrollTop - (c.scrollHeight - c.clientHeight)) < 2;
    c.scrollTop = 0;
    const contentOverflows = c.scrollHeight > c.clientHeight + 1;
    const contentOverflowY = getComputedStyle(c).overflowY;
    // The bounded view host must never itself overflow (it is overflow:hidden);
    // if it did, that content would be clipped with no scroll affordance.
    const hostOverflows = host.scrollHeight > host.clientHeight + 1;
    // Inner scrollers used by the review workspace.
    let innerScroller = null;
    const details = c.querySelector(".details-scroll");
    if (details) {
      details.scrollTop = details.scrollHeight;
      innerScroller = {
        reachedBottom: Math.abs(details.scrollTop - (details.scrollHeight - details.clientHeight)) < 2,
        overflowY: getComputedStyle(details).overflowY,
      };
      details.scrollTop = 0;
    }
    let review = null;
    const layout = c.querySelector(".review-layout");
    if (layout) {
      const r = layout.getBoundingClientRect();
      review = {
        top: Math.round(r.top),
        bottom: Math.round(r.bottom),
        fitsContent:
          r.height <= c.clientHeight + 1 && r.top >= c.getBoundingClientRect().top - 1 &&
          r.bottom <= c.getBoundingClientRect().bottom + 1,
        cols: [...layout.children].map((x) => Math.round(x.getBoundingClientRect().width)),
      };
    }
    return {
      label,
      win: { w: window.innerWidth, h: window.innerHeight },
      host: { clientH: host.clientHeight, scrollH: host.scrollHeight, overflows: hostOverflows },
      content: { clientH: c.clientHeight, scrollH: c.scrollHeight, reachedBottom, overflows: contentOverflows, overflowY: contentOverflowY },
      pageScroll: {
        v: document.documentElement.scrollHeight > window.innerHeight + 1,
        h: document.documentElement.scrollWidth > window.innerWidth + 1,
      },
      interactive: els.length - (els.includes(probe) ? 1 : 0),
      vFail,
      probeCaught,
      innerScroller,
      review,
    };
  };

  const out = [];
  nav("Verkefni");
  out.push(audit("verkefni"));
  nav("Niðurstöður");
  out.push(audit("nidurstodur"));
  nav("Teikningayfirferð");
  {
    const ri = [...active().querySelectorAll(".list-item")];
    if (ri[0]) ri[0].click();
  }
  out.push(audit("teikningayfirferd"));
  nav("Verkefni");
  return out;
};

// Regression check for the Results-page scroll/focus defect: toggling a report
// option must not rebuild the page, move `.content`, or drop keyboard focus.
// The dependent exclusion notice must still update, and the scope preset must
// still drive all four include checkboxes.
const REPORT_INTERACTION_CHECK = () => {
  const nav = (name) => {
    const b = [...document.querySelectorAll(".nav-item")].find((x) => (x.textContent || "").includes(name));
    b.click();
  };
  const active = () =>
    [...document.querySelectorAll(".view-host > .content")].find((c) => getComputedStyle(c).display !== "none");

  nav("Niðurstöður");
  const content = active();
  const card = [...content.querySelectorAll(".card")].find(
    (c) => (c.querySelector("h2")?.textContent || "").includes("Yfirferðarskýrsla"),
  );
  if (!card) return { ok: false, reason: "report card not found" };
  const labels = [...card.querySelectorAll("label")];
  const unreviewedLabel = labels.find((l) => (l.textContent || "").includes("Óyfirfarnar"));
  const unreviewed = unreviewedLabel?.querySelector("input[type=checkbox]");
  if (!unreviewed) return { ok: false, reason: "unreviewed toggle not found" };
  const notice = [...card.querySelectorAll(".callout.warning")].find((n) =>
    (n.textContent || "").includes("óyfirfar"),
  );

  // Start from the confirmed-only preset so the unreviewed candidates are
  // excluded and the dependent exclusion notice is genuinely visible. The
  // default `all` scope already includes them, which would make this check
  // vacuous (and previously assumed a stale default).
  const scope = card.querySelector("select");
  scope.value = "confirmed";
  scope.dispatchEvent(new Event("change", { bubbles: true }));

  unreviewed.scrollIntoView({ block: "center" });
  const before = content.scrollTop;
  const noticeBefore = notice ? getComputedStyle(notice).display !== "none" : false;
  unreviewed.focus();
  unreviewed.click();
  const after = content.scrollTop;
  const checked = unreviewed.checked;
  const focused = document.activeElement === unreviewed;
  const connected = unreviewed.isConnected;
  const noticeAfter = notice ? getComputedStyle(notice).display !== "none" : false;

  // Toggle back and verify the node still survives (no re-render).
  unreviewed.click();
  const restored = unreviewed.checked === !checked && unreviewed.isConnected;

  scope.value = "all";
  scope.dispatchEvent(new Event("change", { bubbles: true }));
  const scopeInputs = [...card.querySelectorAll("label input[type=checkbox]")].slice(0, 4);
  const allChecked = scopeInputs.every((i) => i.checked);
  const scopeStable = Math.abs(content.scrollTop - after) <= 1;

  // Findings filtering must not replace the focused search field.
  const findingsCard = [...content.querySelectorAll(".card")].find(
    (c) => (c.querySelector("h2")?.textContent || "") === "Athugasemdir",
  );
  let filterFocus = null;
  let filterStable = null;
  const search = findingsCard?.querySelector("input.input");
  if (search) {
    search.scrollIntoView({ block: "center" });
    const fbefore = content.scrollTop;
    search.focus();
    // Keep the page height stable (the point is focus/scroll preservation, not
    // the clamped height of a deliberately empty result list).
    search.value = "R-B1";
    search.dispatchEvent(new Event("input", { bubbles: true }));
    filterFocus = document.activeElement === search && search.isConnected;
    filterStable = Math.abs(content.scrollTop - fbefore) <= 1;
    // Clear the shared filter so later checks see the full finding list.
    search.value = "";
    search.dispatchEvent(new Event("input", { bubbles: true }));
  }

  return {
    ok:
      Math.abs(after - before) <= 1 &&
      focused &&
      connected &&
      checked === true &&
      noticeBefore === true &&
      noticeAfter === false &&
      restored &&
      allChecked &&
      scopeStable &&
      filterFocus !== false &&
      filterStable !== false,
    before,
    after,
    focused,
    connected,
    noticeBefore,
    noticeAfter,
    restored,
    allChecked,
    scopeStable,
    filterFocus,
    filterStable,
  };
};

// Regression check for the reported Results -> Drawing Review -> Results defect.
// The visible `.content` container (not the window) must return to its exact
// position, keep the selected finding highlighted and visible, and preserve the
// active filter. It also proves that a direct detail entry and a project switch
// cannot inherit another project's saved position.
const NAVIGATION_RESTORE_CHECK = async () => {
  const nav = (name) => {
    const b = [...document.querySelectorAll(".nav-item")].find((x) => (x.textContent || "").includes(name));
    b.click();
  };
  const active = () =>
    [...document.querySelectorAll(".view-host > .content")].find((c) => getComputedStyle(c).display !== "none");
  const frames = (n) =>
    new Promise((resolve) => {
      let left = Math.max(1, n);
      const tick = () => (--left <= 0 ? resolve() : requestAnimationFrame(tick));
      requestAnimationFrame(tick);
    });
  const backButton = (root) =>
    [...root.querySelectorAll("button")].find((b) => (b.textContent || "").includes("Til baka"));
  const rowByKey = (root, key) =>
    [...root.querySelectorAll("tr[data-finding-key]")].find((r) => r.dataset.findingKey === key) ?? null;
  const visible = (container, row) => {
    const a = container.getBoundingClientRect();
    const b = row.getBoundingClientRect();
    return b.top >= a.top - 1 && b.bottom <= a.bottom + 1;
  };

  // 1. Seed a Results snapshot, then reach Drawing Review through Verkefni. A
  // direct Review entry must not claim that saved Results snapshot; back opens
  // Results at the top.
  nav("Niðurstöður");
  await frames(2);
  const seedResults = active();
  seedResults.scrollTop = Math.max(0, seedResults.scrollHeight - seedResults.clientHeight);
  await frames(1);
  nav("Verkefni");
  nav("Teikningayfirferð");
  await frames(2);
  let review = active();
  const firstItem = review.querySelector(".list-item");
  if (firstItem) firstItem.click();
  await frames(2);
  const directBack = !!backButton(review);
  backButton(review)?.click();
  await frames(3);
  const directTop = active().scrollTop;

  // 2. Repeated deep-scroll -> finding -> review -> back cycles at deliberately
  // different offsets. Alternating back control / sidebar proves both return
  // paths.
  nav("Niðurstöður");
  await frames(2);
  const results = active();
  const cycles = [];
  for (let i = 0; i < 3; i += 1) {
    const rows = [...results.querySelectorAll("#findings-section tbody tr[data-finding-key]")];
    if (!rows.length) return { ok: false, reason: "no finding rows" };
    const max = Math.max(0, results.scrollHeight - results.clientHeight);
    const order = [
      [Math.round(max * 0.55), Math.round(max * 0.7), Math.round(max * 0.85), max],
      [Math.round(max * 0.7), Math.round(max * 0.82), Math.round(max * 0.92), max],
      [Math.round(max * 0.82), Math.round(max * 0.9), Math.round(max * 0.97), max],
    ][i];
    const attempts = [];
    let target = null;
    for (const candidate of order) {
      results.scrollTop = Math.max(0, Math.min(max, candidate));
      await frames(1);
      const visibleRows = rows.filter((row) => visible(results, row));
      attempts.push({ at: results.scrollTop, visible: visibleRows.length });
      if (visibleRows.length) {
        target = visibleRows[visibleRows.length - 1];
        break;
      }
    }
    if (!target) return { ok: false, reason: "no finding row visible near the bottom", attempts };
    const before = results.scrollTop;
    const wasVisible = visible(results, target);
    const key = target.dataset.findingKey;
    target.click();
    await frames(2);
    review = active();
    const inReview = !!review.querySelector(".review-layout");
    // Alternate the return path: the explicit back control and the sidebar
    // Results entry must both restore the same viewport.
    const viaSidebar = i === 2;
    const backClicked = viaSidebar ? true : !!backButton(review);
    if (viaSidebar) nav("Niðurstöður");
    else backButton(review)?.click();
    await frames(3);
    const restored = active();
    const row = rowByKey(restored, key);
    cycles.push({
      before,
      after: restored.scrollTop,
      key,
      attempts,
      inViewport: wasVisible,
      inReview,
      backClicked,
      viaSidebar,
      selected: !!row?.classList.contains("selected"),
      visible: row ? visible(restored, row) : false,
    });
  }

  // 3. The saved offset is authoritative: if the selected finding was already
  // scrolled out of view when the operator left via the sidebar, returning must
  // not pull that row back into view.
  results.scrollTop = Math.min(100, Math.max(0, results.scrollHeight - results.clientHeight));
  await frames(1);
  const anchorBefore = results.scrollTop;
  nav("Teikningayfirferð");
  await frames(2);
  review = active();
  const anchorBack = !!backButton(review);
  backButton(review)?.click();
  await frames(3);
  const anchorRestored = active();
  const anchorAfter = anchorRestored.scrollTop;
  const anchorPulled = Math.abs(anchorAfter - anchorBefore) > 1;

  // 4. A same-project contract refresh must not reset the visible position.
  // Dispatching `change` with the current value makes the shell reload the same
  // project's contract, which is the same full-page render path used by
  // run-status polling and review-conflict reloads.
  const refreshContent = active();
  const refreshMax = Math.max(0, refreshContent.scrollHeight - refreshContent.clientHeight);
  refreshContent.scrollTop = Math.round(refreshMax * 0.62);
  await frames(1);
  const refreshBefore = refreshContent.scrollTop;
  const refreshRowsBefore = refreshContent.querySelectorAll(
    "#findings-section tbody tr[data-finding-key]",
  ).length;
  const projectSelectForRefresh = document.querySelector(".topbar select");
  projectSelectForRefresh.dispatchEvent(new Event("change", { bubbles: true }));
  await frames(10);
  const refreshAfter = active().scrollTop;
  const refreshRowsAfter = active().querySelectorAll(
    "#findings-section tbody tr[data-finding-key]",
  ).length;
  const refreshPreserved = {
    before: refreshBefore,
    after: refreshAfter,
    rowsBefore: refreshRowsBefore,
    rowsAfter: refreshRowsAfter,
  };

  // 4. An active findings filter must survive the round trip, must actually
  // reduce the list, and must still restore the selected row.
  let filterPreserved = null;
  const search = results.querySelector("#findings-section input.input");
  const rowsForFilter = [...results.querySelectorAll("#findings-section tbody tr[data-finding-key]")];
  if (!search || !rowsForFilter.length) {
    filterPreserved = { error: "missing search control or finding rows" };
  } else {
    // Use a cloned long-list id (unique) so the filter must reduce the list.
    const uniqueRow =
      rowsForFilter.find((r) => (r.dataset.findingKey ?? "").split(":").pop().length > 3) ??
      rowsForFilter[rowsForFilter.length - 1];
    const sampleKey = uniqueRow.dataset.findingKey ?? "";
    const term = sampleKey.includes(":") ? sampleKey.split(":").pop() : sampleKey.slice(0, 8);
    search.value = term;
    search.dispatchEvent(new Event("input", { bubbles: true }));
    await frames(2);
    const filteredRows = [...results.querySelectorAll("#findings-section tbody tr[data-finding-key]")];
    if (!filteredRows.length) {
      filterPreserved = { error: `filter '${term}' returned no rows`, term };
    } else {
      const target = filteredRows[0];
      target.scrollIntoView({ block: "center" });
      await frames(1);
      const before = results.scrollTop;
      const key = target.dataset.findingKey;
      target.click();
      await frames(2);
      review = active();
      const okBack = !!backButton(review);
      backButton(review)?.click();
      await frames(3);
      const restored = active();
      const row = rowByKey(restored, key);
      const restoredSearch = restored.querySelector("#findings-section input.input");
      filterPreserved = {
        term,
        filteredCount: filteredRows.length,
        totalRows: rowsForFilter.length,
        value: restoredSearch?.value ?? "",
        before,
        after: restored.scrollTop,
        okBack,
        selected: !!row?.classList.contains("selected"),
        visible: row ? visible(restored, row) : false,
      };
      restoredSearch.value = "";
      restoredSearch.dispatchEvent(new Event("input", { bubbles: true }));
      await frames(2);
    }
  }

  // 5. Switching project while in Drawing Review must not restore a saved
  // Results position for the project the Review was opened from, even if the
  // newly selected project has its own old Results snapshot.
  nav("Niðurstöður");
  await frames(2);
  let projectSwitch = { skipped: true };
  let projectSelect = document.querySelector(".topbar select");
  if (projectSelect && projectSelect.options.length > 1) {
    const projectA = projectSelect.value;
    const optionB = [...projectSelect.options].find((o) => o.value && o.value !== projectA);
    if (optionB) {
      // Create a non-top Results snapshot for project B.
      projectSelect.value = optionB.value;
      projectSelect.dispatchEvent(new Event("change", { bubbles: true }));
      await frames(8);
      const resultsB = active();
      const maxB = Math.max(0, resultsB.scrollHeight - resultsB.clientHeight);
      resultsB.scrollTop = Math.min(400, maxB);
      await frames(1);
      const seededB = resultsB.scrollTop;
      nav("Verkefni");
      await frames(1);

      // Return to A and open a finding from A's Results.
      projectSelect = document.querySelector(".topbar select");
      projectSelect.value = projectA;
      projectSelect.dispatchEvent(new Event("change", { bubbles: true }));
      await frames(8);
      nav("Niðurstöður");
      await frames(2);
      const resultsA = active();
      const rowsA = [...resultsA.querySelectorAll("#findings-section tbody tr[data-finding-key]")];
      if (rowsA.length) rowsA[0].click();
      await frames(2);
      review = active();

      // Switch to B while the Review is open, then return.
      projectSelect = document.querySelector(".topbar select");
      projectSelect.value = optionB.value;
      projectSelect.dispatchEvent(new Event("change", { bubbles: true }));
      await frames(8);
      review = active();
      const okBack = !!backButton(review);
      backButton(review)?.click();
      await frames(4);
      const restored = active();
      projectSwitch = {
        skipped: false,
        seededB,
        okBack,
        after: restored.scrollTop,
        top: restored.scrollTop <= 1,
        selectedRows: restored.querySelectorAll("tr.selected").length,
      };
    }
  }

  const cyclesOk =
    new Set(cycles.map((c) => c.before)).size === cycles.length &&
    cycles.every(
      (c) =>
        c.inViewport &&
        c.inReview &&
        c.backClicked &&
        Math.abs(c.after - c.before) <= 1 &&
        c.selected &&
        c.visible,
    );
  const filterOk = !!(
    filterPreserved &&
    !filterPreserved.error &&
    filterPreserved.filteredCount < filterPreserved.totalRows &&
    filterPreserved.value === filterPreserved.term &&
    filterPreserved.okBack &&
    Math.abs(filterPreserved.after - filterPreserved.before) <= 1 &&
    filterPreserved.selected &&
    filterPreserved.visible
  );
  const refreshOk =
    Math.abs(refreshPreserved.after - refreshPreserved.before) <= 1 &&
    refreshPreserved.rowsBefore === refreshPreserved.rowsAfter;
  const projectOk =
    !projectSwitch.skipped &&
    projectSwitch.okBack &&
    projectSwitch.seededB > 1 &&
    projectSwitch.top &&
    projectSwitch.selectedRows === 0;
  return {
    ok:
      directBack &&
      directTop <= 1 &&
      anchorBack &&
      !anchorPulled &&
      cyclesOk &&
      refreshOk &&
      filterOk &&
      projectOk,
    directTop,
    anchorPreserved: { before: anchorBefore, after: anchorAfter, pulled: anchorPulled, back: anchorBack },
    cycles,
    refreshPreserved,
    filterPreserved,
    projectSwitch,
  };
};

// Project-page equivalent: selecting an analysis level rebuilds the project
// panel, but must keep `.content`'s scroll and the chosen radio focused.
const PROJECT_INTERACTION_CHECK = () => {
  const nav = (name) => {
    const b = [...document.querySelectorAll(".nav-item")].find((x) => (x.textContent || "").includes(name));
    b.click();
  };
  const active = () =>
    [...document.querySelectorAll(".view-host > .content")].find((c) => getComputedStyle(c).display !== "none");
  nav("Verkefni");
  const content = active();
  const target = [...content.querySelectorAll('input[name="level"]')].find((r) => !r.checked && !r.disabled);
  if (!target) return { ok: true, skipped: true };
  target.scrollIntoView({ block: "center" });
  const before = content.scrollTop;
  target.focus();
  target.click();
  const after = content.scrollTop;
  const replacement = [...content.querySelectorAll('input[name="level"]')].find(
    (r) => r.value === target.value,
  );
  const focused = document.activeElement === replacement;
  return { ok: Math.abs(after - before) <= 1 && focused, before, after, focused };
};

// Review-workspace equivalent: choosing a review status re-renders the details
// panel, but must keep the inner `.details-scroll` position and focus.
const REVIEW_INTERACTION_CHECK = () => {
  const nav = (name) => {
    const b = [...document.querySelectorAll(".nav-item")].find((x) => (x.textContent || "").includes(name));
    b.click();
  };
  const active = () =>
    [...document.querySelectorAll(".view-host > .content")].find((c) => getComputedStyle(c).display !== "none");
  nav("Teikningayfirferð");
  const content = active();
  if (!content.querySelector(".details-scroll")) content.querySelector(".list-item")?.click();
  const scroll = content.querySelector(".details-scroll");
  if (!scroll) return { ok: false, reason: "no details panel" };
  scroll.scrollTop = Math.min(120, Math.max(0, scroll.scrollHeight - scroll.clientHeight));
  const btn = scroll.querySelector('button[data-review-status="accepted"]');
  if (!btn) return { ok: false, reason: "no review status control" };
  // Focus first: the browser may reveal the focused control, and the *settled*
  // position is the one the UI must preserve across the status re-render.
  btn.focus();
  const before = scroll.scrollTop;
  btn.click();
  const next = content.querySelector(".details-scroll");
  const after = next ? next.scrollTop : -1;
  const focused = document.activeElement?.dataset?.reviewStatus === "accepted";

  // Typing an explanation must not replace the textarea or drop focus.
  let noteFocus = null;
  let noteConnected = null;
  const note = content.querySelector(".review-note");
  if (note) {
    note.focus();
    note.value = "x";
    note.dispatchEvent(new Event("input", { bubbles: true }));
    noteFocus = document.activeElement === note;
    noteConnected = note.isConnected;
  }

  // Switching to a different finding must open at its beginning, not inherit
  // the previous finding's scroll offset.
  let navTop = null;
  const items = [...content.querySelectorAll(".list-item")];
  if (items.length > 1) {
    const other = items.find((i) => !i.classList.contains("active")) ?? items[1];
    // A dirty draft is never discarded silently: selecting another finding is
    // refused until the reviewer discards the draft explicitly (state.ts
    // `selectFinding`; there is no confirm dialog). Check the refusal first,
    // then discard through the visible control and switch.
    const keyBefore = content.dataset.findingKey;
    other.click();
    const refused = content.dataset.findingKey === keyBefore;
    const discard = [...content.querySelectorAll("button")].find(
      (b) => b.textContent.trim() === "Henda breytingum" && b.style.display !== "none",
    );
    if (!refused || !discard) return { ok: false, reason: "dirty switch was not refused or no discard control", refused, discard: !!discard };
    discard.click();
    other.click();
    const navScroll = content.querySelector(".details-scroll");
    navTop = navScroll ? navScroll.scrollTop : -1;
  }
  return {
    ok:
      after === before &&
      focused &&
      (navTop === null || navTop === 0) &&
      noteFocus !== false &&
      noteConnected !== false,
    before,
    after,
    focused,
    navTop,
    noteFocus,
    noteConnected,
  };
};

// EV-16B-1: selected-finding Drawing Review state at the supported sizes.
// Asserts the mechanical layout invariants fixed in this phase: the finding
// counter stays on one line, pane titles fit or show an ellipsis with a
// tooltip, the maximise controls never leave both viewers hidden, and the page
// has no horizontal overflow.
const REVIEW_LAYOUT_CHECK = async () => {
  const nav = (name) => {
    const b = [...document.querySelectorAll(".nav-item")].find((x) => (x.textContent || "").includes(name));
    b.click();
  };
  const active = () =>
    [...document.querySelectorAll(".view-host > .content")].find((c) => getComputedStyle(c).display !== "none");
  nav("Teikningayfirferð");
  const content = active();
  if (!content.querySelector(".details-scroll")) content.querySelector(".list-item")?.click();
  // The width-adaptive default is applied by a ResizeObserver, so let two
  // frames pass before reading the untouched layout.
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  const panes = () =>
    [...document.querySelectorAll(".drawing-pane")].filter(
      (p) => getComputedStyle(p).display !== "none" && p.getBoundingClientRect().width > 0,
    ).length;
  const maximize = (index) => {
    // renderFindingNav rebuilds the segmented control on every selection
    // change, so re-query it after each click.
    const seg = content.querySelector(".finding-nav .segmented");
    const buttons = seg ? [...seg.querySelectorAll("button")] : [];
    buttons[index]?.click();
  };
  // EV-16B-2: BEFORE any click the workspace must show one drawing when the
  // centre column is narrower than 640 px and two otherwise, and the viewer
  // toolbar must not need more than three rows in a visible pane.
  const centerWidth = Math.round(content.querySelector(".review-col:nth-child(2)")?.getBoundingClientRect().width ?? 0);
  const defaultPanes = panes();
  const toolbarRows = [...document.querySelectorAll(".drawing-pane")]
    .filter((p) => getComputedStyle(p).display !== "none" && p.getBoundingClientRect().width > 0)
    .map((p) => {
      const bar = p.querySelector(".pdf-toolbar");
      if (!bar) return 0;
      // Cluster the visible children by vertical centre (tolerance 8 px): items
      // of one row share a centre even when their heights differ.
      const centres = [...bar.children]
        .filter((c) => getComputedStyle(c).display !== "none" && c.getBoundingClientRect().height > 0)
        .map((c) => {
          const r = c.getBoundingClientRect();
          return r.top + r.height / 2;
        })
        .sort((a, b) => a - b);
      let rows = 0;
      let last = -1e9;
      for (const c of centres) {
        if (c - last > 8) rows++;
        last = c;
      }
      return rows;
    });
  const expectedDefault = centerWidth < 640 ? 1 : 2;
  maximize(0);
  const initialPanes = panes();
  maximize(1);
  const afterLeft = panes();
  maximize(2);
  const afterRight = panes();
  maximize(0);
  const afterRestore = panes();

  const counter = content.querySelector(".finding-nav .progress-text");
  const counterRect = counter?.getBoundingClientRect() ?? null;
  const counterStyle = counter ? getComputedStyle(counter) : null;
  const counterLineHeight = counterStyle ? parseFloat(counterStyle.lineHeight) || 0 : 0;
  const counterLines = counter ? counter.getClientRects().length : 0;

  const titles = [...document.querySelectorAll(".pdf-toolbar .pane-title")].map((title) => {
    const span = title.querySelector(".pane-title-text");
    const style = span ? getComputedStyle(span) : null;
    const fits = !!span && span.scrollWidth <= span.clientWidth + 1;
    const ellipsis =
      !!style &&
      style.textOverflow === "ellipsis" &&
      style.whiteSpace === "nowrap" &&
      style.overflow === "hidden";
    return { fits, ellipsis, hasTitle: !!title.getAttribute("title") };
  });
  const pageOverflow = document.documentElement.scrollWidth > window.innerWidth + 1;
  return {
    ok:
      defaultPanes === expectedDefault &&
      toolbarRows.every((r) => r > 0 && r <= (centerWidth < 640 ? 3 : 4)) &&
      initialPanes === 2 &&
      afterLeft === 1 &&
      afterRight === 1 &&
      afterRestore === 2 &&
      counterLines === 1 &&
      counterRect !== null &&
      counterRect.height <= counterLineHeight * 1.5 + 1 &&
      titles.length > 0 &&
      titles.every((t) => t.hasTitle && (t.fits || t.ellipsis)) &&
      !pageOverflow,
    panes: { initialPanes, afterLeft, afterRight, afterRestore },
    centerWidth,
    defaultPanes,
    toolbarRows,
    counter: {
      text: counter?.textContent ?? null,
      lines: counterLines,
      height: counterRect ? Math.round(counterRect.height) : null,
      lineHeight: counterLineHeight,
    },
    titles,
    pageOverflow,
  };
};

// Per-page minimum rendered control counts: guards against auditing an empty or
// still-loading page and reporting a false pass.
const MIN_CONTROLS = { verkefni: 8, nidurstodur: 10, teikningayfirferd: 20 };

async function main() {
  const strict = process.argv.includes("--require");
  if (!existsSync(join(dist, "index.html"))) {
    console.log("SKIP: desktop/dist not built (run: npm --prefix desktop run build)");
    process.exit(strict ? 1 : 0);
  }
  const pw = resolvePlaywrightCore();
  const chromium = resolveChromium();
  if (!pw || !chromium) {
    console.log(
      `SKIP: playwright-core=${pw ? "found" : "missing"}, chromium=${chromium ?? "missing"}. ` +
        "Set KILO_PLAYWRIGHT_CORE and CHROMIUM_PATH to enable the rendered check.",
    );
    process.exit(strict ? 1 : 0);
  }

  const server = await startStaticServer(dist);
  const port = server.address().port;
  const browser = await pw.chromium.launch({
    executablePath: chromium,
    args: ["--no-sandbox", "--disable-gpu"],
  });

  let failures = 0;
  const sizes = [
    [1920, 1080],
    [1600, 900],
    [1366, 768],
    [1180, 720],
  ];

  try {
    for (const [w, h] of sizes) {
      const page = await browser.newPage({ viewport: { width: w, height: h } });
      const errors = [];
      page.on("pageerror", (e) => errors.push(String(e)));
      await page.goto(`http://127.0.0.1:${port}/?longdemo=1`, { waitUntil: "load" });
      await page.waitForSelector(".view-host > .content", { timeout: 15000 });
      // Wait until the demo data has actually rendered queryable content.
      await page.waitForFunction(
        () => document.querySelectorAll(".view-host .list-item, .view-host tr").length > 0,
        { timeout: 15000 },
      );
      // Run the navigation restore check on the fresh page first, before any
      // other audit navigation has created a saved Results viewport.
      const navigation = await page.evaluate(NAVIGATION_RESTORE_CHECK);
      const audit = await page.evaluate(PAGE_AUDIT);
      const label = `${w}x${h}`;
      let bad = 0;
      if (!navigation.ok) {
        failures++;
        bad++;
        console.log(`  FAIL  ${label} navigation restore: ${JSON.stringify(navigation)}`);
      } else {
        const cycleText = navigation.cycles
          .map(
            (c) =>
              `${c.before}->${c.after}${c.viaSidebar ? " sidebar" : ""}${c.visible ? "" : " (hidden)"}`,
          )
          .join(", ");
        console.log(
          `  PASS  ${label} navigation restore (directTop=${navigation.directTop}, ` +
            `cycles ${cycleText}, anchor=${navigation.anchorPreserved.before}->${navigation.anchorPreserved.after}, ` +
            `refresh=${navigation.refreshPreserved.before}->${navigation.refreshPreserved.after}, ` +
            `filter=${navigation.filterPreserved?.filteredCount ?? "?"}/${navigation.filterPreserved?.totalRows ?? "?"}, ` +
            `projectSwitch=${navigation.projectSwitch.skipped ? "n/a" : `top=${navigation.projectSwitch.after}`})`,
        );
      }
      for (const a of audit) {
        const problems = [];
        if (a.pageScroll.v) problems.push("page vertical scroll");
        if (a.pageScroll.h) problems.push("page horizontal scroll");
        if (a.host.overflows) problems.push("view host clips content (overflow without scroll)");
        if (a.content.overflows && !["auto", "scroll"].includes(a.content.overflowY)) {
          problems.push(`overflowing content is not scrollable (overflow-y:${a.content.overflowY})`);
        }
        if (a.content.overflows && !a.content.reachedBottom) problems.push("content cannot reach bottom");
        if (a.vFail > 0) problems.push(`${a.vFail} vertically-unreachable controls`);
        if (!a.probeCaught) problems.push("visibility probe: off-screen synthetic control was not reported (check cannot fail)");
        if (a.interactive < (MIN_CONTROLS[a.label] ?? 0)) {
          problems.push(`only ${a.interactive} controls rendered (expected >= ${MIN_CONTROLS[a.label]})`);
        }
        if (a.innerScroller && !a.innerScroller.reachedBottom) problems.push("review details cannot reach bottom");
        if (a.review && !a.review.fitsContent) problems.push("review layout exceeds its content box");
        if (problems.length) {
          bad++;
          failures++;
          console.log(`  FAIL  ${label} ${a.label}: ${problems.join(", ")}`);
        } else {
          console.log(
            `  PASS  ${label} ${a.label} (content ${a.content.clientH}/${a.content.scrollH} y:${a.content.overflowY}, ` +
              `${a.interactive} controls${a.review ? `, review cols ${a.review.cols.join("/")}` : ""})`,
          );
        }
      }
      if (errors.length) {
        failures++;
        bad++;
        console.log(`  FAIL  ${label}: page errors: ${errors.join(" | ")}`);
      }
      const interaction = await page.evaluate(REPORT_INTERACTION_CHECK);
      if (!interaction.ok) {
        failures++;
        bad++;
        console.log(
          `  FAIL  ${label} results interaction: ${JSON.stringify(interaction)}`,
        );
      } else {
        console.log(
          `  PASS  ${label} results interaction (scroll ${interaction.before}->${interaction.after}, ` +
            `focus=${interaction.focused}, notice=${interaction.noticeBefore}->${interaction.noticeAfter}, ` +
            `filterFocus=${interaction.filterFocus})`,
        );
      }
      const projectInteraction = await page.evaluate(PROJECT_INTERACTION_CHECK);
      if (!projectInteraction.ok) {
        failures++;
        bad++;
        console.log(`  FAIL  ${label} project interaction: ${JSON.stringify(projectInteraction)}`);
      } else {
        console.log(
          `  PASS  ${label} project interaction (scroll ${projectInteraction.before}->${projectInteraction.after}, ` +
            `focus=${projectInteraction.focused ?? "skipped"})`,
        );
      }
      const reviewInteraction = await page.evaluate(REVIEW_INTERACTION_CHECK);
      if (!reviewInteraction.ok) {
        failures++;
        bad++;
        console.log(`  FAIL  ${label} review interaction: ${JSON.stringify(reviewInteraction)}`);
      } else {
        console.log(
          `  PASS  ${label} review interaction (details scroll ${reviewInteraction.before}->${reviewInteraction.after}, ` +
            `focus=${reviewInteraction.focused}, newFindingTop=${reviewInteraction.navTop}, ` +
            `noteFocus=${reviewInteraction.noteFocus})`,
        );
      }
      await page.close();
    }

    // CR32: rendered proof of the user-centred missing-drawing card. The demo
    // scenario is synthetic; this asserts the real Results view renders it and
    // exposes the documented next step without inventing a file manager.
    const missingPage = await browser.newPage({ viewport: { width: 1366, height: 768 } });
    const missingErrors = [];
    missingPage.on("pageerror", (e) => missingErrors.push(String(e)));
    await missingPage.goto(`http://127.0.0.1:${port}/?missingdemo=1`, { waitUntil: "load" });
    await missingPage.waitForSelector(".missing-drawings", { timeout: 15000, state: "attached" });
    const missing = await missingPage.evaluate(() => {
      const table = document.querySelector(".missing-drawings");
      const card = table?.closest(".card");
      const rows = table?.querySelectorAll("tbody tr") ?? [];
      const text = card?.textContent ?? "";
      const buttons = Array.from(card?.querySelectorAll("button") ?? []).map((b) =>
        (b.textContent ?? "").trim(),
      );
      return {
        heading: card?.querySelector("h2")?.textContent?.trim() ?? "",
        rows: rows.length,
        firstRow: rows[0]?.textContent?.trim() ?? "",
        buttons,
        explainsNotDefect: /ekki verkfræðileg villa/.test(text),
        explainsAddStep: /Bæta við teikningum/.test(text),
        explainsImpact: /ekki hægt að staðfesta samsvarandi skilgreiningu/.test(text),
      };
    });
    const missingProblems = [];
    if (missing.heading !== "Teikningar sem vantar í safnið") missingProblems.push("heading");
    if (missing.rows !== 1) missingProblems.push(`rows=${missing.rows}`);
    if (!missing.firstRow.includes("SYNISHORN-20100-3-00-001")) missingProblems.push("target row");
    if (!missing.buttons.some((b) => b.includes("Bæta við teikningum"))) missingProblems.push("add drawings button");
    if (!missing.buttons.some((b) => b.includes("Opna teikningamöppu"))) missingProblems.push("open folder button");
    if (!missing.buttons.some((b) => b.includes("Endurgreina eftir viðbót"))) missingProblems.push("reanalyze button");
    if (!missing.explainsNotDefect) missingProblems.push("not-a-defect copy");
    if (!missing.explainsAddStep) missingProblems.push("add-drawing copy");
    if (!missing.explainsImpact) missingProblems.push("analysis-impact copy");
    if (missingErrors.length) missingProblems.push(`page errors: ${missingErrors.join(" | ")}`);
    if (missingProblems.length) {
      failures++;
      console.log(`  FAIL  missing-drawing card: ${missingProblems.join(", ")}`);
    } else {
      console.log(
        "  PASS  missing-drawing card (heading, 1 target, add/open/reanalyse actions, honesty copy)",
      );
    }
    await missingPage.close();

    // EV-16B-1: the selected-finding review workspace at the four supported
    // sizes the report measured. This is a separate page per size so the
    // maximise sequence starts from a known side-by-side state.
    const reviewSizes = [
      [1920, 1080],
      [1536, 864],
      [1366, 768],
      [1180, 720],
    ];
    for (const [w, h] of reviewSizes) {
      const page = await browser.newPage({ viewport: { width: w, height: h } });
      const reviewErrors = [];
      page.on("pageerror", (e) => reviewErrors.push(String(e)));
      await page.goto(`http://127.0.0.1:${port}/?longdemo=1`, { waitUntil: "load" });
      await page.waitForSelector(".view-host > .content", { timeout: 15000 });
      await page.waitForFunction(
        () => document.querySelectorAll(".view-host .list-item").length > 0,
        { timeout: 15000 },
      );
      const reviewState = await page.evaluate(REVIEW_LAYOUT_CHECK);
      if (!reviewState.ok || reviewErrors.length) {
        failures++;
        console.log(
          `  FAIL  ${w}x${h} review layout: ${JSON.stringify(reviewState)}` +
            (reviewErrors.length ? ` errors=${reviewErrors.join(" | ")}` : ""),
        );
      } else {
        console.log(
          `  PASS  ${w}x${h} review layout (centre ${reviewState.centerWidth}px default panes ${reviewState.defaultPanes} toolbar rows ${reviewState.toolbarRows.join("/")}; panes ${reviewState.panes.initialPanes}/` +
            `${reviewState.panes.afterLeft}/${reviewState.panes.afterRight}/${reviewState.panes.afterRestore}, ` +
            `counter ${reviewState.counter.text} lines=${reviewState.counter.lines} height=${reviewState.counter.height}, ` +
            `titles ${reviewState.titles.map((t) => (t.fits ? "fit" : t.ellipsis ? "ellipsis" : "clipped")).join("/")})`,
        );
      }
      await page.close();
    }
  } finally {
    await browser.close();
    await new Promise((r) => server.close(r));
  }

  if (failures > 0) {
    console.error(`RENDERED LAYOUT CHECK: FAILED (${failures})`);
    process.exit(1);
  }
  console.log("RENDERED LAYOUT CHECK: PASSED");
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
