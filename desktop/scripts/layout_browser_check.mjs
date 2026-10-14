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
