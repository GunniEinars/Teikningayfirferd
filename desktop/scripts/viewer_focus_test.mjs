// PHASE 1C — evidence focus geometry regression tests.
//
// The production helper lives in `src/pdf/viewer.ts`, which imports pdf.js and
// Vite-only `?url` assets. This harness stubs only those imports (and the
// DOM/Tauri modules the class references) so the pure geometry helper can be
// exercised directly. No production code is duplicated here.

import assert from "node:assert/strict";
import { registerHooks } from "node:module";

const stub = (source) =>
  `data:text/javascript,${encodeURIComponent(source)}`;

const STUBS = {
  pdfjs: stub(
    "export const GlobalWorkerOptions = {}; export default { GlobalWorkerOptions: {} };",
  ),
  api: stub("export const api = {}; export const errorMessage = (e) => String(e);"),
  i18n: stub("export const t = () => '';"),
  dom: stub(
    "export const clear = () => {}; export const h = () => null; export const icon = () => null;",
  ),
};

registerHooks({
  resolve(specifier, context, nextResolve) {
    const fromViewer = (context.parentURL || "").includes("/src/pdf/viewer.ts");
    if (specifier === "pdfjs-dist" || specifier.includes("pdf.worker.min.mjs")) {
      return { url: STUBS.pdfjs, shortCircuit: true };
    }
    if (fromViewer && ["../api", "../i18n", "../dom"].includes(specifier)) {
      return { url: STUBS[specifier.slice(3)], shortCircuit: true };
    }
    return nextResolve(specifier, context);
  },
});

const { EVIDENCE_MIN_FOCUS_PT, expandFocusRect } = await import(
  "../src/pdf/viewer.ts"
);

const rect = (x0, y0, x1, y1) => ({
  x0,
  y0,
  x1,
  y1,
  width: Math.abs(x1 - x0),
  height: Math.abs(y1 - y0),
});

const near = (actual, expected, message) => {
  assert.ok(
    Math.abs(actual - expected) < 1e-9,
    `${message}: expected ${expected}, got ${actual}`,
  );
};

// One named minimum is authoritative for the viewer.
assert.equal(EVIDENCE_MIN_FOCUS_PT, 120);

// A tiny rectangle (smaller than ~40 pt in both axes) expands around its
// centre to the 120 x 120 pt minimum.
const tiny = expandFocusRect(rect(95, 96, 105, 104), EVIDENCE_MIN_FOCUS_PT);
near(tiny.width, 120, "tiny width");
near(tiny.height, 120, "tiny height");
near(tiny.x0, 40, "tiny x0");
near(tiny.y0, 40, "tiny y0");
near(tiny.x1, 160, "tiny x1");
near(tiny.y1, 160, "tiny y1");

// A point anchor (zero-size rectangle) is treated the same way.
const point = expandFocusRect(rect(300, 400, 300, 400), EVIDENCE_MIN_FOCUS_PT);
near(point.width, 120, "point width");
near(point.height, 120, "point height");
near(point.x0, 240, "point x0");
near(point.y0, 340, "point y0");

// One tiny axis is enough to become unreadable; the large axis is preserved.
const thin = expandFocusRect(rect(100, 100, 110, 600), EVIDENCE_MIN_FOCUS_PT);
near(thin.width, 120, "thin width");
near(thin.height, 500, "thin height preserved");
near(thin.x0, 45, "thin x0");
near(thin.x1, 165, "thin x1");
near(thin.y0, 100, "thin y0");
near(thin.y1, 600, "thin y1");

// A readable rectangle is returned unchanged (normalised, no expansion).
const normal = expandFocusRect(rect(100, 200, 300, 300), EVIDENCE_MIN_FOCUS_PT);
near(normal.width, 200, "normal width");
near(normal.height, 100, "normal height");
near(normal.x0, 100, "normal x0");
near(normal.y0, 200, "normal y0");

// Reversed corner order is normalised without changing the extent.
const reversed = expandFocusRect(rect(300, 300, 100, 200), EVIDENCE_MIN_FOCUS_PT);
near(reversed.width, 200, "reversed width");
near(reversed.height, 100, "reversed height");
near(reversed.x0, 100, "reversed x0");
near(reversed.y0, 200, "reversed y0");

// The threshold is derived from the same minimum: exactly 40 pt stays as-is,
// 39 pt expands.
const atThreshold = expandFocusRect(rect(0, 0, 40, 40), EVIDENCE_MIN_FOCUS_PT);
near(atThreshold.width, 40, "threshold width unchanged");
near(atThreshold.height, 40, "threshold height unchanged");
const belowThreshold = expandFocusRect(rect(0, 0, 39, 39), EVIDENCE_MIN_FOCUS_PT);
near(belowThreshold.width, 120, "below threshold width");
near(belowThreshold.height, 120, "below threshold height");

// The helper takes the minimum as an explicit argument (no hidden literals).
const custom = expandFocusRect(rect(0, 0, 5, 5), 60);
near(custom.width, 60, "custom minimum width");
near(custom.height, 60, "custom minimum height");

console.log("viewer focus geometry: 8 groups passed");
