/**
 * CORE-AI-7 — native Tauri/WebView2 after-fix acceptance (sanitized evidence).
 *
 * Attaches to the already-running isolated development app through the WebView2
 * DevTools endpoint (127.0.0.1:9334), exercises the existing Results and
 * contextual-assistant journeys, and records only counts, timings, booleans and
 * answer lengths. No project id, drawing identifier, measured value or answer
 * text is written.
 *
 * Tauri makes `window.__TAURI_INTERNALS__.invoke` non-writable, so command-level
 * counts are corroborated by the companion Win32 process sampler
 * (`sample_bridge.ps1`), exactly as CORE-AI-6R did. This driver measures the
 * user-visible wall clock.
 *
 * Prerequisites (documented in the report):
 *   BIM_APP_ROOT / BIM_ENGINE_DATA_ROOT / WEBVIEW2_USER_DATA_FOLDER point to
 *   the preserved isolated fixture, and WebView2 is started with
 *   --remote-debugging-port=9334.
 *
 * Run: node snapshots/core_ai_7/native_probe.mjs --out snapshots/core_ai_7/native-after.json
 */

import { createRequire } from "node:module";
import { writeFileSync, mkdirSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const desktop = join(here, "..", "..", "desktop");
const require = createRequire(import.meta.url);

function argValue(name, fallback) {
  const idx = process.argv.indexOf(name);
  if (idx >= 0 && process.argv[idx + 1]) return process.argv[idx + 1];
  return fallback;
}
const outPath = argValue("--out", join(here, "native-after.json"));
const endpoint = argValue("--endpoint", "http://127.0.0.1:9334");
const intentArg = argValue("--intent", "status");
const QUESTIONS = {
  status: "Af hverju er \u00feetta skr\u00e1\u00f0 sem fyrirspurn?",
  drawings: "Hva\u00f0a teikningar koma vi\u00f0 s\u00f6gu?",
  overview: "Hva\u00f0 fannst \u00ed yfirfer\u00f0inni?",
  evidence: "Hva\u00f0a g\u00f6gn sty\u00f0ja \u00feessa athugasemd?",
};
const askQuestion = QUESTIONS[intentArg] || QUESTIONS.status;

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

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function main() {
  const pw = resolvePlaywrightCore();
  if (!pw) {
    console.error("SKIP: playwright-core not available");
    process.exit(0);
  }
  const browser = await pw.chromium.connectOverCDP(endpoint);
  const pages = browser.contexts().flatMap((c) => c.pages());
  const page = pages.find((p) => p.url().includes("127.0.0.1:1420")) || pages[0];
  if (!page) throw new Error("no WebView2 page target");

  const result = {
    environment: "actual Tauri/WebView2 source app (debug), CDP via Playwright",
    urlKind: "dev-server",
    journeys: {},
    diagnostics: { console: [], pageErrors: [], requestFailures: [] },
  };
  page.on("console", (m) => {
    if (m.type() === "error" || m.type() === "warning") {
      result.diagnostics.console.push({ type: m.type(), text: m.text().slice(0, 300) });
    }
  });
  page.on("pageerror", (e) => result.diagnostics.pageErrors.push(String(e.message).slice(0, 300)));
  page.on("requestfailed", (r) => {
    result.diagnostics.requestFailures.push({
      url: (r.url() || "").slice(0, 200),
      failure: r.failure()?.errorText ?? "",
    });
  });

  await page.waitForSelector(".nav-item", { timeout: 30000 });

  // Close any modal left by an earlier acceptance run (the close control is an
  // icon-only button whose accessible label is in `title`).
  await page.evaluate(() => {
    for (const overlay of [...document.querySelectorAll(".overlay")]) {
      const btn = overlay.querySelector(".modal-head button");
      if (btn) btn.click();
      else overlay.remove();
    }
  });

  const activeContent = () =>
    page.evaluate(() => {
      const c = [...document.querySelectorAll(".view-host > .content")].find(
        (x) => getComputedStyle(x).display !== "none",
      );
      return {
        pageHead: Boolean(c?.querySelector(".page-head h1")),
        reviewLayout: Boolean(c?.querySelector(".review-layout")),
      };
    });

  const navTo = async (name) => {
    await page.evaluate((label) => {
      const b = [...document.querySelectorAll(".nav-item")].find((x) =>
        (x.textContent || "").trim().includes(label),
      );
      if (b) b.click();
    }, name);
    await page.waitForTimeout(200);
  };

  const resultsLabel = "Ni\u00f0urst\u00f6\u00f0ur";
  await navTo(resultsLabel);
  await page.waitForSelector(".view-host > .content:visible .page-head h1", { timeout: 30000 });
  await page.waitForSelector("[data-finding-key]", { timeout: 30000 });
  result.journeys["results-initialization"] = await page.evaluate(() => {
    const active = [...document.querySelectorAll(".view-host > .content")].find(
      (x) => getComputedStyle(x).display !== "none",
    );
    return {
      pass: Boolean(active?.querySelector(".page-head h1")),
      findings: document.querySelectorAll("[data-finding-key]").length,
      comparisons: document.querySelectorAll("[data-comparison-id]").length,
      activeNav:
        [...document.querySelectorAll(".nav-item")].find((b) => b.classList.contains("active"))
          ?.textContent?.trim() ?? null,
    };
  });

  // --- Fresh project open: user-visible time until Results is usable again ---
  const burstT0 = Date.now();
  await page.evaluate(() => {
    const select = document.querySelector(".topbar select");
    select.dispatchEvent(new Event("change", { bubbles: true }));
  });
  const changeIssuedMs = Date.now() - burstT0;
  await page.waitForSelector(".view-host > .content:visible .page-head h1", { timeout: 30000 });
  await page.waitForSelector("[data-finding-key]", { timeout: 30000 });
  result.journeys["fresh-project-open"] = {
    pass: true,
    changeDispatchMs: changeIssuedMs,
    toUsableResultsMs: Date.now() - burstT0,
  };

  // Select the first finding.
  const findT0 = Date.now();
  await page.evaluate(() => {
    const row = document.querySelector("[data-finding-key]");
    if (!row) throw new Error("finding row disappeared");
    row.scrollIntoView({ block: "center" });
    row.click();
  });
  await page.waitForSelector(".view-host > .content:visible .review-layout", { timeout: 30000 });
  const findMs = Date.now() - findT0;
  result.journeys["finding-selection-detail"] = {
    pass: (await activeContent()).reviewLayout,
    openMs: findMs,
    canvases: await page.evaluate(() => document.querySelectorAll("canvas").length),
    backControl: await page.evaluate(() =>
      Boolean([...document.querySelectorAll("button")].find((b) => (b.textContent || "").includes("Til baka"))),
    ),
  };

  await navTo(resultsLabel);
  await page.waitForSelector(".view-host > .content:visible .page-head h1", { timeout: 30000 });

  // --- Warm contextual ask (end-to-end user-visible latency) ---
  const askT0 = Date.now();
  const submitted = await page.evaluate((question) => {
    const card = [...document.querySelectorAll(".view-host .card")].find((c) =>
      (c.querySelector("h2")?.textContent || "").includes("Spyrja"),
    );
    if (!card) return { ok: false, reason: "assistant card" };
    const input = card.querySelector("input.input");
    const form = card.querySelector('form[role="search"]');
    const answerHost = card.querySelector('div[aria-live="polite"]');
    if (!input || !form || !answerHost) return { ok: false, reason: "assistant form" };
    input.value = question;
    form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
    return { ok: true };
  }, askQuestion);
  const dispatchMs = Date.now() - askT0;
  let answerMs = null;
  if (submitted.ok) {
    for (let i = 0; i < 240; i += 1) {
      const ready = await page.evaluate(() => {
        const card = [...document.querySelectorAll(".view-host .card")].find((c) =>
          (c.querySelector("h2")?.textContent || "").includes("Spyrja"),
        );
        const host = card?.querySelector('div[aria-live="polite"]');
        if (!host) return false;
        const text = (host.innerText || "").trim();
        return !host.querySelector(".spinner") && text.length > 40;
      });
      if (ready) {
        answerMs = Date.now() - askT0;
        break;
      }
      await sleep(100);
    }
  }
  const answer = await page.evaluate(() => {
    const card = [...document.querySelectorAll(".view-host .card")].find((c) =>
      (c.querySelector("h2")?.textContent || "").includes("Spyrja"),
    );
    const host = card?.querySelector('div[aria-live="polite"]');
    const text = (host?.innerText || "").trim();
    const cardText = (card?.innerText || "").trim();
    const chipLine = cardText.split("\n").find((line) => line.includes("Samhengi")) || "";
    return {
      cardFound: Boolean(card),
      answerChars: text.length,
      openFindingLink: Boolean(
        [...(host?.querySelectorAll("button") ?? [])].find((b) =>
          (b.textContent || "").includes("Opna athugasemd"),
        ),
      ),
      chip: chipLine.trim().slice(0, 80),
    };
  });
  result.journeys["contextual-ask"] = {
    pass: Boolean(submitted.ok && answerMs != null && answer.answerChars > 80),
    questionKind: intentArg,
    contextChip: answer.chip || null,
    answer: {
      chars: answer.answerChars,
      openFindingLink: answer.openFindingLink,
    },
    timing: {
      dispatchMs,
      toAnswerMs: answerMs,
    },
  };

  // A cached explain answer supplies the existing navigation link. Its target
  // is still revalidated against the current contract before navigation.
  await page.evaluate(() => {
    const card = [...document.querySelectorAll(".view-host .card")].find((c) =>
      (c.querySelector("h2")?.textContent || "").includes("Spyrja"),
    );
    const input = card?.querySelector("input.input");
    const form = card?.querySelector('form[role="search"]');
    if (input && form) {
      input.value = "\u00datsk\u00fdr\u00f0u \u00feessa athugasemd";
      form.dispatchEvent(new Event("submit", { cancelable: true, bubbles: true }));
    }
  });
  for (let i = 0; i < 120; i += 1) {
    const ready = await page.evaluate(() => {
      const card = [...document.querySelectorAll(".view-host .card")].find((c) =>
        (c.querySelector("h2")?.textContent || "").includes("Spyrja"),
      );
      const host = card?.querySelector('div[aria-live="polite"]');
      return Boolean(host && !host.querySelector(".spinner") && (host.innerText || "").trim().length > 40);
    });
    if (ready) break;
    await sleep(100);
  }

  // Existing navigation target: open the selected finding from the answer.
  const openedFinding = await page.evaluate(() => {
    const card = [...document.querySelectorAll(".view-host .card")].find((c) =>
      (c.querySelector("h2")?.textContent || "").includes("Spyrja"),
    );
    const button = [...(card?.querySelectorAll("button") ?? [])].find((b) =>
      (b.textContent || "").includes("Opna athugasemd"),
    );
    if (!button) return false;
    button.click();
    return true;
  });
  if (openedFinding) {
    await page.waitForSelector(".view-host > .content:visible .review-layout", { timeout: 30000 });
    result.journeys["assistant-open-finding"] = {
      pass: (await activeContent()).reviewLayout,
      reviewLayout: true,
    };
    await navTo(resultsLabel);
    await page.waitForSelector(".view-host > .content:visible .page-head h1", { timeout: 30000 });
  } else {
    result.journeys["assistant-open-finding"] = { pass: false, reason: "link absent" };
  }

  // Existing comparison detail: two PDF evidence panes.
  await page.evaluate(() => {
    for (const overlay of [...document.querySelectorAll(".overlay")]) {
      const btn = overlay.querySelector(".modal-head button");
      if (btn) btn.click();
      else overlay.remove();
    }
  });
  const openedComparison = await page.evaluate(() => {
    const row = document.querySelector("[data-comparison-id]");
    if (!row) return false;
    row.click();
    return true;
  });
  if (openedComparison) {
    await page.waitForSelector(".overlay .modal", { timeout: 30000 });
    let painted = null;
    for (let i = 0; i < 60; i += 1) {
      painted = await page.evaluate(() => {
        const modal = [...document.querySelectorAll(".overlay .modal")].pop();
        const panes = modal ? [...modal.querySelectorAll(".comparison-pane")] : [];
        const canvases = modal ? [...modal.querySelectorAll("canvas")] : [];
        return {
          panes: panes.length,
          canvases: canvases.length,
          paintedCanvases: canvases.filter((c) => c.width > 0 && c.height > 0).length,
        };
      });
      if (painted.paintedCanvases >= 2) break;
      await sleep(500);
    }
    result.journeys["comparison-detail"] = {
      pass: Boolean(painted && painted.panes >= 2 && painted.paintedCanvases >= 2),
      ...painted,
    };
    await page.evaluate(() => {
      for (const overlay of [...document.querySelectorAll(".overlay")]) {
        const btn = overlay.querySelector(".modal-head button");
        if (btn) btn.click();
        else overlay.remove();
      }
    });
    await page.waitForTimeout(300);
  } else {
    result.journeys["comparison-detail"] = { pass: false, reason: "no comparison row" };
  }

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

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
