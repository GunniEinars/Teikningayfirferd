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
    const els = [...c.querySelectorAll("button, select, input, textarea, a, .list-item, tr")].filter(
      (e) => e.offsetParent !== null,
    );
    let vFail = 0;
    for (const b of els) {
      b.scrollIntoView({ block: "center" });
      const r = b.getBoundingClientRect();
      if (!(r.top >= 0 && r.bottom <= window.innerHeight)) vFail++;
    }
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
      interactive: els.length,
      vFail,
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

  const scope = card.querySelector("select");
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
    search.value = "x";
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
    window.confirm = () => true;
    const other = items.find((i) => !i.classList.contains("active")) ?? items[1];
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
      await page.goto(`http://127.0.0.1:${port}/`, { waitUntil: "load" });
      await page.waitForSelector(".view-host > .content", { timeout: 15000 });
      // Wait until the demo data has actually rendered queryable content.
      await page.waitForFunction(
        () => document.querySelectorAll(".view-host .list-item, .view-host tr").length > 0,
        { timeout: 15000 },
      );
      const audit = await page.evaluate(PAGE_AUDIT);
      const label = `${w}x${h}`;
      let bad = 0;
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
