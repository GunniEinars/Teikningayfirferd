/**
 * Layout/scroll contract regression test (dependency-free).
 *
 * This guards the root cause of the Phase 6D "content clipped below the window"
 * defect: the view host between the topbar and the pages must be a *bounded*
 * flex column so each page's `.content` root (flex:1; min-height:0;
 * overflow:auto) becomes a real scroll container. If that chain breaks, pages
 * grow past the window and `.main { overflow:hidden }` clips the lower content
 * with no way to scroll to it.
 *
 * The test is intentionally a static contract check: it pins the structural and
 * CSS invariants whose removal caused the defect. Rendered geometry is verified
 * separately by `layout_browser_check.mjs` (when a Chromium is available) and by
 * the manual GUI acceptance pass documented in the Phase 6D report.
 *
 * Run: npm --prefix desktop run test:layout
 */

import { readFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const stylesDir = join(here, "..", "src", "styles");
const srcDir = join(here, "..", "src");
const analysisStatusTs = readFileSync(join(srcDir, "analysis_status.ts"), "utf8");

let failures = 0;
let checks = 0;

function ok(name, condition, detail = "") {
  checks++;
  if (condition) {
    console.log(`  PASS  ${name}`);
  } else {
    failures++;
    console.log(`  FAIL  ${name}${detail ? ` — ${detail}` : ""}`);
  }
}

/** Extract the body of a top-level CSS rule by selector (naive, adequate here). */
function rule(css, selector) {
  const idx = css.indexOf(selector + " {");
  if (idx === -1) return null;
  const start = css.indexOf("{", idx);
  const end = css.indexOf("}", start);
  return css.slice(start + 1, end);
}

/** Remove block comments so declaration parsing is not confused by prose. */
function stripComments(css) {
  return css.replace(/\/\*[\s\S]*?\*\//g, "");
}

function decls(body) {
  const out = {};
  for (const part of (body ?? "").split(";")) {
    const i = part.indexOf(":");
    if (i === -1) continue;
    out[part.slice(0, i).trim()] = part.slice(i + 1).trim();
  }
  return out;
}

function flexGrows(d) {
  if (d["flex"] && /^[1-9]/.test(d["flex"])) return true;
  return d["flex-grow"] !== undefined && parseFloat(d["flex-grow"]) > 0;
}

console.log("layout.css contract");
const layoutPath = join(stylesDir, "layout.css");
ok("layout.css exists", existsSync(layoutPath));
const layout = stripComments(readFileSync(layoutPath, "utf8"));

const viewHost = decls(rule(layout, ".view-host"));
ok(".view-host declared", rule(layout, ".view-host") !== null);
ok(".view-host is a flex container", viewHost["display"] === "flex");
ok(".view-host is a column", viewHost["flex-direction"] === "column");
ok(".view-host grows to fill .main", flexGrows(viewHost));
ok(".view-host can shrink below content (min-height:0)", viewHost["min-height"] === "0");

const main = decls(rule(layout, ".main"));
ok(".main clips overflow (overflow:hidden)", main["overflow"] === "hidden");
ok(".main is a column flex container", main["display"] === "flex" && main["flex-direction"] === "column");
ok(".main is full height (height:100%)", main["height"] === "100%");

const content = decls(rule(layout, ".content"));
ok(".content grows (flex:1)", flexGrows(content));
ok(".content can shrink (min-height:0)", content["min-height"] === "0");
ok(".content scrolls (overflow:auto)", content["overflow"] === "auto");

const review = decls(rule(layout, ".review-layout"));
ok(".review-layout fills its bounded parent (height:100%)", review["height"] === "100%");
ok(
  ".review-layout does not re-derive height from 100vh (double-count guard)",
  !(review["height"] ?? "").includes("100vh"),
  `height: ${review["height"]}`,
);

console.log("definite-height chain contract");
const theme = stripComments(readFileSync(join(stylesDir, "theme.css"), "utf8"));
ok(
  "#app has a definite viewport height",
  /height:\s*100vh/.test(rule(theme, "#app") ?? ""),
);
ok("html/body fill the viewport (height:100%)", /height:\s*100%/.test(rule(theme, "html,\nbody") ?? ""));
const shell = decls(rule(layout, ".app-shell"));
ok(".app-shell fills #app (height:100%)", shell["height"] === "100%");

console.log("main.ts contract");
const mainTs = readFileSync(join(srcDir, "main.ts"), "utf8");
ok(
  "view host is rendered with the .view-host class",
  /class:\s*"view-host"/.test(mainTs),
);
ok(
  "view host is mounted inside .main (definite-height parent)",
  /class:\s*"main"\s*\},\s*topbar,\s*host\)/.test(mainTs),
);
ok(
  "app-shell composes sidebar + main",
  /class:\s*"app-shell"\s*\},\s*sidebar,\s*main\)/.test(mainTs),
);

console.log("dialog/drawer overflow contract");
const comp = stripComments(readFileSync(join(stylesDir, "components.css"), "utf8"));
const modal = decls(rule(comp, ".modal"));
const modalMax = parseFloat((modal["max-height"] ?? "").replace("vh", ""));
ok(".modal is capped to the viewport (0 < max-height <= 100vh)", Number.isFinite(modalMax) && modalMax > 0 && modalMax <= 100, `max-height: ${modal["max-height"]}`);
const modalBody = decls(rule(comp, ".modal-body"));
ok(".modal-body scrolls (overflow:auto)", modalBody["overflow"] === "auto");
const drawerBody = decls(rule(comp, ".drawer-body"));
ok(".drawer-body scrolls (overflow:auto)", drawerBody["overflow"] === "auto");
const toasts = decls(rule(comp, ".toasts"));
ok(".toasts cannot push messages off the top (max-height caps the stack)", /vh/.test(toasts["max-height"] ?? "") && toasts["overflow-y"] === "auto");

console.log("frontend consent/completeness contract");
const verkefniTs = readFileSync(join(srcDir, "views", "verkefni.ts"), "utf8");
ok(
  "GUI consent falls back to fail-closed 'required'",
  /cloud_consent\s*\?\?\s*"required"/.test(verkefniTs),
);
ok(
  "GUI never upgrades a missing consent to 'authorized'",
  !/cloud_consent\s*\?\?\s*\(?\s*[^;]*cloud_authorized[^;]*\?\s*"authorized"/.test(verkefniTs),
);
ok(
  "done stage defers to the backend visual_incomplete verdict",
  /job\?\.visual_incomplete/.test(verkefniTs),
);
ok(
  "a genuine job failure shows the failing step and its Icelandic error",
  /job\.failed_step/.test(verkefniTs) &&
    /job\.error/.test(verkefniTs) &&
    /analysis\.failure\.step/.test(verkefniTs),
);

console.log("document inventory connection contract");
const nidurstodurTs = readFileSync(join(srcDir, "views", "nidurstodur.ts"), "utf8");

console.log("overview/detail navigation restore contract");
const navTs = readFileSync(join(srcDir, "navigation.ts"), "utf8");
const stateTsNav = readFileSync(join(srcDir, "state.ts"), "utf8");
ok(
  "route navigation no longer resets the active view to the top",
  !/if \(active && el\.scrollTop !== 0\) el\.scrollTop = 0;/.test(mainTs),
);
ok(
  "route navigation captures the previous viewport before hiding it",
  /rememberViewport\([\s\S]{0,220}appliedView/.test(mainTs),
);
ok(
  "a Results loading card cannot overwrite a good snapshot",
  /const resultsLoading =[\s\S]{0,180}state\.contractLoading/.test(mainTs),
);
ok(
  "returning to Results restores the saved viewport",
  /restoreViewport\(\s*"nidurstodur"/.test(mainTs) && /hasViewport\("nidurstodur"/.test(mainTs),
);
ok(
  "viewport snapshots are project-scoped",
  /`\$\{view\}\\u0000\$\{projectId \?\? ""\}`/.test(navTs),
);
ok(
  "viewport restoration uses frames/observers, not sleeps or timers",
  /requestAnimationFrame/.test(navTs) &&
    /ResizeObserver/.test(navTs) &&
    /MutationObserver/.test(navTs) &&
    !/setTimeout|setInterval/.test(navTs),
);
ok(
  "delayed anchor insertion keeps restoration alive only while loading",
  /targetReachable\(\)/.test(navTs) &&
    /isPending/.test(navTs) &&
    /mutations\.observe\(el, \{ childList: true, subtree: true \}\)/.test(navTs),
);
ok(
  "anchor correction is applied only when the row was visible at capture",
  /anchorVisible: !!node && isVisibleWithin\(el, node\)/.test(navTs) &&
    /snapshot\.anchorVisible && anchor/.test(navTs),
);
ok(
  "anchor correction updates the settled scroll position and runs once",
  /!anchorCorrected && snapshot\.anchorVisible/.test(navTs) &&
    /scrollIntoView\(\{ block: "nearest" \}\)[\s\S]{0,200}anchorCorrected = true;[\s\S]{0,400}lastApplied = el\.scrollTop;/.test(
      navTs,
    ),
);
ok(
  "entering Results from Drawing Review is treated as a return only when Review was opened from Results",
  /reviewEnteredFromResults = state\.view === "nidurstodur";/.test(stateTsNav) &&
    /state\.returningFromReview =[\s\S]{0,160}reviewEnteredFromResults/.test(stateTsNav),
);
ok(
  "a project switch clears the Review return context",
  /reviewEnteredFromResults = false;\s*reviewOriginProjectId = null;/.test(stateTsNav) &&
    /state\.selectedProjectId === reviewOriginProjectId/.test(stateTsNav),
);
ok(
  "Results re-render retains the reader position on the same project",
  /let retainedScrollTop = 0;/.test(nidurstodurTs) &&
    /container\.scrollTop = Math\.min\(retainedScrollTop, max\);/.test(nidurstodurTs),
);
ok(
  "Results re-render suppresses the programmatic clamp-to-zero scroll event",
  /let restoringRender = false;/.test(nidurstodurTs) &&
    /if \(restoringRender\) return;/.test(nidurstodurTs) &&
    /if \(generation === renderGeneration\) restoringRender = false;/.test(nidurstodurTs),
);
ok(
  "findings rows carry a stable identity for selection/anchoring",
  /dataset:\s*\{\s*findingKey:\s*key\s*\}/.test(nidurstodurTs),
);
ok(
  "the selected finding row is visually marked",
  /class:\s*key === state\.selection\.findingKey \? "selected" : ""/.test(nidurstodurTs),
);
ok(
  "selection changes update the highlight without rebuilding the page",
  /on\("selection", \(\) => \{[\s\S]*?syncFindingSelection\?\.\(\);/.test(nidurstodurTs),
);
const browserCheck = readFileSync(join(here, "layout_browser_check.mjs"), "utf8");
const demoTs = readFileSync(join(srcDir, "demo.ts"), "utf8");
ok(
  "rendered check exercises the Results -> Review -> Results round trip",
  /NAVIGATION_RESTORE_CHECK/.test(browserCheck) &&
    /navigation restore/.test(browserCheck) &&
    /backButton/.test(browserCheck),
);
ok(
  "rendered check uses a long finding list with distinct deep offsets",
  /longdemo=1/.test(browserCheck) &&
    /longDemoContract/.test(demoTs) &&
    /new Set\(cycles\.map/.test(browserCheck),
);
ok(
  "browser check exercises a same-project contract refresh and a real filter reduction",
  /refreshPreserved/.test(browserCheck) &&
    /filteredCount < filterPreserved\.totalRows/.test(browserCheck),
);

ok(
  "results view renders the run inventory",
  /inventorySection\(contract\)/.test(nidurstodurTs),
);
ok(
  "results view reads the contract inventory (never invents documents)",
  /const inv = contract\.inventory/.test(nidurstodurTs),
);
const typesTs = readFileSync(join(srcDir, "types.ts"), "utf8");
ok(
  "ReviewContract carries the inventory",
  /inventory\?:\s*RunInventory/.test(typesTs),
);
ok(
  "RunInventory distinguishes processed from incomplete pages",
  /processed_pages:\s*number/.test(typesTs) && /incomplete_pages:\s*number/.test(typesTs),
);
ok(
  "inventory flags a no-native-text sheet that still needs a visual read",
  /needs_alternative:\s*boolean/.test(typesTs),
);

console.log("truthful analysis-coverage contract");
ok(
  "results view renders the engine's analysis-coverage projection",
  /coverageSection\(contract\.analysis_coverage\)/.test(nidurstodurTs),
);
ok(
  "ReviewContract carries the analysis coverage projection",
  /analysis_coverage\?:\s*AnalysisCoverage/.test(typesTs),
);
ok(
  "coverage card shows OCR evidence and remaining limitations",
  /results\.coverage\.ocrAnnotations/.test(nidurstodurTs) &&
    /results\.coverage\.limitations/.test(nidurstodurTs),
);
ok(
  "coverage summary does not count alternative_required as covered",
  !/pages\.extracted\s*\+\s*Number\(pages\.alternative_required\)/.test(nidurstodurTs) &&
    readFileSync(join(srcDir, "i18n.ts"), "utf8").includes(
      '"results.coverage.status.partially_analyzed"',
    ),
);
ok(
  "assistant coverage details never report a fabricated 0 of N for a legacy run",
  /results\.coverage\.pagesNotEvaluated/.test(nidurstodurTs) &&
    /coverage_status[\s\S]{0,80}not_evaluated/.test(nidurstodurTs),
);

console.log("opt-in V2 analysis-mode connection contract");
ok(
  "results view renders the analysis-mode/partial-coverage note",
  /analysis_mode/.test(nidurstodurTs) && /results\.mode\.v2\.partial/.test(nidurstodurTs),
);
ok(
  "ReviewContract carries the analysis mode projection",
  /analysis_mode\?:\s*AnalysisModeProjection/.test(typesTs),
);
// The DEV V2 mode option must be gated on the backend's DEV availability so a
// normal/installed process never shows it (and never selects it by default).
ok(
  "the V2 engineering option is DEV-gated (never shown in a normal process)",
  /state\.v2DevAvailable\s*\?\s*modeOption\(\)/.test(verkefniTs),
);
ok(
  "the offline full-review engineering layer is on by default",
  /let selectedV2Mode = true;/.test(verkefniTs),
);
ok(
  "starting the full review forwards explicit offline-review configuration",
  /offline_full_review:\s*true/.test(verkefniTs) && /ocr:\s*true/.test(verkefniTs),
);
ok(
  "starting a V2 run forwards the explicit analysis_mode",
  /analysis_mode:\s*"v2_engineering"/.test(verkefniTs),
);
ok(
  "the DEV V2 mode is bound to the heild level (display matches the launch)",
  /selectedLevel === "heild"\s*&&\s*\n?\s*\(v2Production \|\| selectedV2Mode\)/.test(verkefniTs),
);
ok(
  "the installed release runs V2 automatically without an end-user mode switch",
  /const v2Production = state\.v2Available && !state\.v2DevAvailable;/.test(verkefniTs) &&
    /v2Production[\s\S]{0,80}\|\| selectedV2Mode/.test(verkefniTs),
);
ok(
  "the installed release presents one full-review scope",
  /v2Production\s*\?\s*null\s*:\s*levelOption\("grunn"/.test(verkefniTs),
);
ok(
  "choosing the quick level does not discard the offline full-review default",
  !/id !== "heild"\) selectedV2Mode = false/.test(verkefniTs),
);
// Live V2 (external DeepSeek) is opt-in and content-bound: the GUI must load the
// authoritative consent state from the backend, grant it through the dedicated
// command, and forward `cloud: true` only when the operator chose live.
ok(
  "live V2 is off by default and requires an explicit consent toggle",
  /let v2LiveMode = false;/.test(verkefniTs),
);
ok(
  "the GUI loads the recorded live-V2 consent state from the backend",
  /api\s*\.?\s*v2LiveAuthorization\(project\.id\)/.test(verkefniTs),
);
ok(
  "granting live-V2 consent uses the dedicated content-bound command",
  /setV2LiveAuthorization\(project\.id/.test(verkefniTs),
);
ok(
  "a live V2 run forwards cloud:true together with the analysis_mode",
  /analysis_mode:\s*"v2_engineering",[\s\S]{0,120}cloud:\s*true/.test(verkefniTs),
);
ok(
  "the standard full review stays local unless AI is explicitly selected",
  /const live = v2LiveAuthorized && v2LiveMode;/.test(verkefniTs) &&
    /analysis\.ai\.notRequestedConsent/.test(verkefniTs) &&
    /assistancePresentation\(/.test(verkefniTs) &&
    /analysis\.ai\.skipped/.test(analysisStatusTs),
);
ok(
  "optional AI status is informational and keeps offline analysis primary",
  /callout \$\{assistance\.tone\}/.test(verkefniTs) &&
    /assistance\.assistanceKey/.test(verkefniTs) &&
    /assistance\.offlineKey/.test(verkefniTs) &&
    /analysis\.offline\.available/.test(analysisStatusTs),
);
ok(
  "the installed release refuses to resume a recorded V1 run as V2",
  /const recordedV1 = isRecordedV1\(state\.contract\);/.test(verkefniTs) &&
    /const resumeBlocked = v2Production && recordedV1;/.test(verkefniTs) &&
    /if \(resume && resumeBlocked\)/.test(verkefniTs),
);
ok(
  "the status card shows loading/unavailable instead of a false 'not run'",
  /progressPlaceholder\(/.test(verkefniTs) &&
    /analysis\.progress\.loading/.test(verkefniTs) &&
    /analysis\.progress\.unavailable/.test(verkefniTs) &&
    /selectReconciliation\(/.test(verkefniTs),
);
ok(
  "the OCR card distinguishes a loading probe from an unknown state",
  /ocrPlaceholder\(state\.statusLoading, false\)/.test(verkefniTs) &&
    /analysis\.ocr\.loading/.test(verkefniTs),
);
ok(
  "a V2-on-V1 resume refusal offers a fresh full review, not engine prose",
  /v2ResumeModeRefused\(job\)/.test(verkefniTs) &&
    /analysis\.resume\.v2FreshRequired/.test(verkefniTs),
);
const i18nResumeCopy = readFileSync(join(srcDir, "i18n.ts"), "utf8");
ok(
  "a stopped/interrupted badge does not promise a resume the engine may refuse",
  !/runStatus\.(stopped|interrupted|partial)": "[^"]*hægt að halda áfram/.test(i18nResumeCopy) &&
    !/analysis\.stage\.stopped": "[^"]*hægt að halda áfram/.test(i18nResumeCopy) &&
    !/results\.reconciliation\.stopped": "[^"]*hægt að halda áfram/.test(i18nResumeCopy) &&
    /analysis\.resumeAvailable/.test(i18nResumeCopy),
);
ok(
  "a resume success toast is not shown before the engine accepts it",
  /Beiðni um að halda greiningu áfram send/.test(stateTsNav),
);
ok(
  "analysis start and resume controls remain wired to the same execution path",
  /const runAgain = \(\) => startFullReview\(false\);/.test(verkefniTs) &&
    /const resumeAnalysis = \(\) => startFullReview\(true\);/.test(verkefniTs) &&
    /on: \{ click: runAgain \}/.test(verkefniTs) &&
    /on: \{ click: resumeAnalysis \}/.test(verkefniTs),
);
ok(
  "the installed release does not offer a no-op Pause for V2",
  /v2Production && v2Mode[\s\S]{0,120}analysis\.pause\.v2Unsupported/.test(verkefniTs),
);

console.log("report scope explicitness contract");
// Unreviewed AI candidates must never silently disappear merely because the
// confirmed-only scope is the default: the results view must state, from the
// contract, how many unreviewed candidates the current scope omits.
ok(
  "report scope makes an excluded unreviewed-candidate count explicit",
  /report\.scope\.excludesUnreviewed/.test(nidurstodurTs),
);
ok(
  "the excluded count is derived from the contract findings (never invented)",
  /_contract\.findings\.filter\(/.test(nidurstodurTs),
);
ok(
  "the fresh-run report scope defaults to all recorded evidence",
  /let reportScope = "all";/.test(nidurstodurTs) &&
    /REPORT_SCOPE_PRESETS\.all/.test(nidurstodurTs),
);
// Regression: the previous reactivity fix re-rendered the whole Results page on
// every report-option toggle. That emptied `.content`, clamped scrollTop to 0
// and destroyed the focused checkbox. The notice must update in place instead.
ok(
  "report include toggles do not re-render the whole page",
  !/onChange\(\(e\.target as HTMLInputElement\)\.checked\); emit\("contract"\);/.test(nidurstodurTs),
);
ok(
  "report include toggles refresh only the dependent controls",
  /onChange\(\(e\.target as HTMLInputElement\)\.checked\); syncReportControls\?\.\(\);/.test(nidurstodurTs),
);
ok(
  "report scope change updates controls in place (no page rebuild)",
  /reportIncludes = \{ \.\.\.\(REPORT_SCOPE_PRESETS\[reportScope\] \?\? REPORT_SCOPE_PRESETS\.confirmed\) \};\s*syncReportControls\?\.\(\);/.test(nidurstodurTs),
);
ok(
  "scope-exclusion notice is toggled by display, not removed with the page",
  /scopeExclusionNotice\.style\.display = showNotice \? "" : "none";/.test(nidurstodurTs),
);
ok(
  "report generation updates the button in place (no page rebuild)",
  /syncReportControls\?\.\(\);[\s\S]*?const res = await api\.generateReviewReport/.test(nidurstodurTs),
);
ok(
  "results filters refresh only the findings section",
  /on\("filters", \(\) => refreshFindings\?\.\(\)\);/.test(nidurstodurTs),
);
ok(
  "filter refresh never clears the page or the filter controls",
  /const refresh = \(\) => \{[\s\S]*?clear\(body\);[\s\S]*?countHint\.textContent/.test(nidurstodurTs),
);
ok(
  "results renders the canonical comparison records",
  /comparisonsSection\(contract\)/.test(nidurstodurTs) &&
    /const data = contract\.comparisons;/.test(nidurstodurTs) &&
    /comparisonGroupKey\(item\.comparison_state\)/.test(nidurstodurTs),
);
ok(
  "comparison filtering/paging re-renders only the comparison body",
  /const refresh = \(\) => \{[\s\S]*?clear\(body\);[\s\S]*?comparisonRow\(item\)/.test(nidurstodurTs) &&
    !/emit\("contract"\)/.test(nidurstodurTs.slice(
      nidurstodurTs.indexOf("function comparisonsSection"),
      nidurstodurTs.indexOf("function comparisonRow"),
    )),
);
ok(
  "comparison evidence reuses the canonical EvidenceSide panes",
  /new PdfPane\(\{ title, role \}\)/.test(nidurstodurTs) &&
    /pane\.setEvidence\(\[side\], 0\)/.test(nidurstodurTs) &&
    /pane\.destroy\(\)/.test(nidurstodurTs),
);
ok(
  "comparison detail states why the element corresponds and shows the source evidence",
  /results\.comparison\.matchingBasis/.test(nidurstodurTs) &&
    /results\.comparison\.evidenceText/.test(nidurstodurTs) &&
    /anchor\?\.matching_basis/.test(nidurstodurTs) &&
    /anchor\?\.evidence_text/.test(nidurstodurTs),
);
ok(
  "comparison filters reset only when the selected project changes",
  /cmpProjectId === state\.selectedProjectId\) return;/.test(nidurstodurTs) &&
    /cmpProjectId = state\.selectedProjectId;/.test(nidurstodurTs) &&
    /syncComparisonProject\(\);/.test(nidurstodurTs),
);
const i18nTs = readFileSync(join(srcDir, "i18n.ts"), "utf8");
ok(
  "comparison authority label describes native text in Icelandic, not verified coordinates",
  i18nTs.includes(
    '"results.comparison.authorityVerified": "Staðfest staðbundin textagreining"',
  ),
);
ok(
  "comparison approximate badge describes coordinate precision, not reading trust",
  i18nTs.includes('"results.comparison.approximate": "Áætluð staðsetning"') &&
    !i18nTs.includes("Óstaðfest lesning"),
);
ok(
  "comparison precision badge is derived from evidence location, not the reading flag",
  /function comparisonLocationApproximate\(item: ComparisonRecord\)/.test(nidurstodurTs) &&
    /comparisonLocationApproximate\(item\)/.test(nidurstodurTs) &&
    !/function comparisonApproximate\(/.test(nidurstodurTs),
);
ok(
  "comparison AI warning is gated on reading/model authority rather than coordinate precision",
  /if \(comparisonReadingUncertain\(item\)\) return true;/.test(nidurstodurTs) &&
    /comparisonAiSupported\(item\)[\s\S]{0,160}aiNote/.test(nidurstodurTs),
);

console.log("view-reference inspector contract");
const apiTs = readFileSync(join(srcDir, "api.ts"), "utf8");
const commandsRs = readFileSync(join(here, "..", "src-tauri", "src", "commands.rs"), "utf8");
const bridgePy = readFileSync(join(here, "..", "bridge", "bim_bridge.py"), "utf8");
ok(
  "DEV view-reference evidence is read-only and command-wired",
  /viewReferences: \(projectId: string\)/.test(apiTs) &&
    /read_view_references/.test(apiTs) &&
    /pub fn read_view_references/.test(commandsRs) &&
    /view-references/.test(bridgePy) &&
    /--dev-inspection/.test(bridgePy),
);
ok(
  "the installed MAIN release exposes the read-only view-reference inspector",
  /pub fn read_view_references/.test(commandsRs) &&
    !/read_view_references[\s\S]{0,700}is_installed\(\)/.test(commandsRs),
);
ok(
  "view-reference UI reuses the source/target PDF panes and never writes a comparison",
  /function viewReferenceSection/.test(nidurstodurTs) &&
    /function openViewReferenceDetail/.test(nidurstodurTs) &&
    /comparisonPane\(/.test(nidurstodurTs) &&
    /view-reference-evidence/.test(nidurstodurTs) &&
    /comparison_record_written/.test(bridgePy) &&
    !/comparison_record_written: true/.test(bridgePy),
);
// CORE-AI-7: the two read-only evidence projections must be reused for one
// materialized contract. Unconditionally rebuilding them on every Results render
// spawned repeated Python bridge processes ahead of the contextual assistant.
ok(
  "read-only evidence projections are reused per materialized contract",
  /const inspectorSectionsByContract = new WeakMap</.test(nidurstodurTs) &&
    /function inspectorSectionsFor\(contract: object\)/.test(nidurstodurTs) &&
    /const inspectorSections = inspectorSectionsFor\(contract\);/.test(nidurstodurTs) &&
    /inspectorSections\.dimension = dimensionEvidenceSection\(contract\);/.test(nidurstodurTs) &&
    /inspectorSections\.references = viewReferenceSection\(contract\);/.test(nidurstodurTs) &&
    !/const dimensionEvidence = dimensionEvidenceSection\(\);/.test(nidurstodurTs) &&
    !/const viewReferences = viewReferenceSection\(\);/.test(nidurstodurTs),
);
// CORE-AI-7: the DEV-only dimension inspector can contain thousands of rows and
// its eager parse/render blocks subsequent IPC dispatch. It is explicit-load;
// the card controls are unchanged and the empty state explains the change.
const dimensionSectionSource = nidurstodurTs.slice(
  nidurstodurTs.indexOf("function dimensionEvidenceSection"),
  nidurstodurTs.indexOf("function openDimensionAnnotationDetail"),
);
ok(
  "DEV dimension evidence is explicit-load and cannot block the initial Results render",
  dimensionSectionSource.length > 0 &&
    /results\.dimension\.loadPrompt/.test(i18nTs) &&
    /status\.textContent = t\("results\.dimension\.loadPrompt"\);/.test(dimensionSectionSource) &&
    !/void load\(false\);/.test(dimensionSectionSource),
);
// CORE-AI-8: a fresh review moves the project's stored run id immediately while
// the previous Results contract is intentionally still shown. A projection
// reload must never read the new run's evidence into the old run's contract.
const referenceSectionSource = nidurstodurTs.slice(
  nidurstodurTs.indexOf("function viewReferenceSection"),
  nidurstodurTs.indexOf("function reportSection"),
);
ok(
  "evidence projections are bound to the contract run and refuse a changed run",
  /function projectionRunIsCurrent\(/.test(nidurstodurTs) &&
    /project\.run_id === contract\.run\.run_id/.test(nidurstodurTs) &&
    /if \(!projectionRunIsCurrent\(contract\)\) \{/.test(dimensionSectionSource) &&
    /if \(state\.contract !== contract \|\| !projectionRunIsCurrent\(contract\)\) \{/.test(
      dimensionSectionSource,
    ) &&
    /if \(!projectionRunIsCurrent\(contract\)\) \{/.test(referenceSectionSource) &&
    /if \(state\.contract !== contract \|\| !projectionRunIsCurrent\(contract\)\) \{/.test(
      referenceSectionSource,
    ) &&
    /results\.projection\.runChanged/.test(i18nTs),
);

console.log("project page state-preservation contract");
const verkefniViewTs = readFileSync(join(srcDir, "views", "verkefni.ts"), "utf8");
ok(
  "project panel captures scroll/focus before rebuilding",
  /const priorScroll = container\.scrollTop;/.test(verkefniViewTs) &&
    /const focusKey =\s*active instanceof HTMLInputElement/.test(verkefniViewTs),
);
ok(
  "project panel restores scroll and focus after rebuilding",
  /if \(priorScroll > 0\) container\.scrollTop = priorScroll;/.test(verkefniViewTs) &&
    /match\?\.focus\(\{ preventScroll: true \}\)/.test(verkefniViewTs),
);
ok(
  "project page derives the V2 comparison stage from the review contract",
  /function v2ComparisonCoverage\(\)/.test(verkefniViewTs) &&
    /contract\.comparisons/.test(verkefniViewTs) &&
    /pair_coverage/.test(verkefniViewTs) &&
    /const v2cmp = v2ComparisonCoverage\(\)/.test(verkefniViewTs),
);
ok(
  "V1 projects keep the legacy comparison-stage derivation",
  /mode\.mode === "v1"\) return null/.test(verkefniViewTs) &&
    /visual\?\.comparison_summary/.test(verkefniViewTs),
);
ok(
  "CORE 3A same-sheet comparison is reported instead of 'nothing to compare'",
  /function nativeCrossViewCoverage\(\)/.test(verkefniViewTs) &&
    /contract\?\.native_dimension_comparison/.test(verkefniViewTs) &&
    /cross_view_refusal_events/.test(verkefniViewTs) &&
    /analysis\.comparison\.crossViewComplete/.test(verkefniViewTs),
);
ok(
  "CORE 3A-R keeps views, view pairs and property comparisons as distinct units",
  /cross_view_distinct_views/.test(verkefniViewTs) &&
    /cross_view_view_pairs_admitted/.test(verkefniViewTs) &&
    /cross_view_property_comparisons_admitted/.test(verkefniViewTs) &&
    /cross_view_quarantined_candidates/.test(verkefniViewTs) &&
    /function crossViewStage\(\)/.test(verkefniViewTs) &&
    !/\{n\} skýr sjónarhorn/.test(i18nTs) &&
    /crossViewComplete":\s*\n?\s*"[^"]*\{v\}[^"]*\{p\}[^"]*\{n\}/.test(i18nTs),
);
ok(
  "CORE 3A-R cross-view copy is also shown for mixed completed runs",
  /case "completed_successfully":\s*\{[\s\S]*?crossViewStage\(\)/.test(
    verkefniViewTs,
  ),
);
ok(
  "CORE 3A-F keeps a failed/stopped/interrupted cross-view stage visible",
  /const gap = !!status && status !== "completed" && status !== "not_applicable"/.test(
    verkefniViewTs,
  ) &&
    /function crossViewStage\(\)/.test(verkefniViewTs) &&
    /state: "failed"/.test(verkefniViewTs) &&
    /analysis\.comparison\.crossViewFailed/.test(verkefniViewTs) &&
    /analysis\.comparison\.crossViewStopped/.test(verkefniViewTs) &&
    /analysis\.comparison\.crossViewInterrupted/.test(verkefniViewTs) &&
    /analysis\.comparison\.crossViewIncomplete/.test(verkefniViewTs) &&
    /crossViewFailed":\s*\n?\s*"[^"]*verkfræðileg þekja er ekki full/i.test(i18nTs) &&
    /crossViewStopped":\s*\n?\s*"[^"]*stöðvaðist/i.test(i18nTs) &&
    /crossViewInterrupted":\s*\n?\s*"[^"]*rofnaði/i.test(i18nTs),
);
ok(
  "CORE 3A-F never lets a cross-view failure be softened to a clean done stage",
  /const comparisonIncomplete =\s*\n?\s*comparison === "partial" \|\| comparison === "failed"/.test(
    verkefniViewTs,
  ) &&
    /worstStage\(comparison, xv\.state\)/.test(verkefniViewTs),
);
ok(
  "CORE 3B reports explicit cross-revision work instead of 'nothing to compare'",
  /function nativeCrossRevisionCoverage\(\)/.test(verkefniViewTs) &&
    /cross_revision_pairs_admitted/.test(verkefniViewTs) &&
    /cross_revision_quarantined_candidates/.test(verkefniViewTs) &&
    /function crossRevisionStage\(\)/.test(verkefniViewTs) &&
    /analysis\.comparison\.crossRevisionComplete/.test(verkefniViewTs),
);
ok(
  "CORE 3B never counts a revision change as a possible defect",
  /function isRevisionChange\(item: ComparisonRecord\)/.test(nidurstodurTs) &&
    /Math\.max\(0, groupCounts\.different - revisionChanges\)/.test(nidurstodurTs) &&
    /results\.comparison\.revisionChangeCard/.test(nidurstodurTs) &&
    /results\.comparison\.revisionChangeNote/.test(i18nTs) &&
    /item\.classification === "revision_change"/.test(nidurstodurTs),
);
ok(
  "CORE 3B keeps a failed/incomplete cross-revision stage visible",
  /cross_revision_engineering_gap/.test(typesTs) &&
    /crossRevisionFailed/.test(verkefniViewTs) &&
    /state: "failed"/.test(verkefniViewTs) &&
    /cross_revision_status/.test(verkefniViewTs),
);

console.log("project creation and progress workflow contract");
const wizardHelpersTs = readFileSync(join(srcDir, "wizard_helpers.ts"), "utf8");
ok(
  "the local metadata extraction is the default wizard choice",
  /method: "auto" as "auto" \| "manual"/.test(verkefniViewTs) &&
    /option\("auto", "wizard\.method\.auto", "wizard\.method\.autoDesc", true\)/.test(verkefniViewTs) &&
    /"wizard\.method\.auto": "Sækja verkefnisupplýsingar úr teikningum"/.test(i18nTs) &&
    /"wizard\.method\.manual": "Skrá verkefnisupplýsingar handvirkt"/.test(i18nTs) &&
    !/Stofna með AI/.test(i18nTs),
);
ok(
  "the default choice starts the existing local draft, never an AI request",
  /api\.draftProject\(wizard\.folder\)/.test(verkefniViewTs) &&
    /startLocalProjectReview/.test(verkefniViewTs) &&
    /api\.draftProjectAi/.test(verkefniViewTs) &&
    /wizard\.values = \{ name: "", number: "", description: ""/.test(verkefniViewTs) &&
    /confirmDialog\(\{\s*\n?\s*title: t\("wizard\.ai\.authorizeTitle"\)/.test(verkefniViewTs),
);
ok(
  "folder selection shows a PDF discovery preview with an expandable full list",
  /summarizeFolder\(insp\)/.test(verkefniViewTs) &&
    /folder-file-list/.test(verkefniViewTs) &&
    /wizard\.folderShowAll/.test(verkefniViewTs) &&
    /wizard\.folderDiscoveredOnly/.test(verkefniViewTs) &&
    /wizard\.folderEmptyHelp/.test(verkefniViewTs) &&
    /folderName/.test(wizardHelpersTs),
);
ok(
  "the wizard surfaces ambiguous, missing and multi-project metadata truthfully",
  /draftFieldState/.test(verkefniViewTs) &&
    /wizard\.auto\.status\.ambiguous/.test(verkefniViewTs) &&
    /wizard\.auto\.status\.missing/.test(verkefniViewTs) &&
    /projectIdentityConflict/.test(verkefniViewTs) &&
    /wizard\.auto\.conflictBody/.test(verkefniViewTs),
);
ok(
  "progress uses four user-facing groups instead of the legacy stage list",
  /analysis\.stage\.registrationAndReading/.test(verkefniViewTs) &&
    /analysis\.stage\.engineering/.test(verkefniViewTs) &&
    /analysis\.stage\.findings/.test(verkefniViewTs) &&
    /analysis\.stage\.ready/.test(verkefniViewTs) &&
    !/stages\[2\]|stages\[3\]/.test(verkefniViewTs),
);
ok(
  "a V2 engineering run is projected from its own persisted execution state",
  /function v2EngineeringStage\(active: boolean\)/.test(verkefniViewTs) &&
    /mode\.mode !== "v2_engineering"/.test(verkefniViewTs) &&
    /v2\.execution_status/.test(verkefniViewTs) &&
    /v2\.durable_status/.test(verkefniViewTs) &&
    /v2EngineeringStage\(active\)/.test(verkefniViewTs),
);
ok(
  "zero legitimate comparisons are reported as not applicable, not unstarted",
  /analysis\.comparison\.noneEligible/.test(verkefniViewTs) &&
    /not_applicable/.test(verkefniViewTs) &&
    /analysis\.stage\.state\.notApplicable/.test(i18nTs) &&
    /analysis\.stage\.state\.optional/.test(i18nTs),
);
ok(
  "comparison counts name the V1-local and V2 kinds",
  /comparisonRecordSummary\(\)/.test(verkefniViewTs) &&
    /v1_native_dimension_consistency/.test(verkefniViewTs) &&
    /v2_dimension_consistency/.test(verkefniViewTs) &&
    /analysis\.comparison\.kindLocal/.test(i18nTs) &&
    /analysis\.comparison\.kindV2/.test(i18nTs),
);
ok(
  "optional external AI is a separate expandable section",
  /class: "stack ai-optional"/.test(verkefniViewTs) &&
    /analysis\.ai\.section/.test(i18nTs) &&
    /analysis\.ai\.sectionHint/.test(i18nTs),
);

console.log("review workspace state-preservation contract");
const stateTs = readFileSync(join(srcDir, "state.ts"), "utf8");
const noteFnStart = stateTs.indexOf("export function setReviewNote");
const noteFn = stateTs.slice(noteFnStart, stateTs.indexOf("function applyReviewResult", noteFnStart));
ok(
  "review note typing updates only the dirty marker (never re-renders the panel)",
  noteFnStart !== -1 && /emit\("reviewDirty"\)/.test(noteFn) && !/emit\("reviewDraft"\)/.test(noteFn),
);
const reviewTs = readFileSync(join(srcDir, "views", "teikningayfirferd.ts"), "utf8");
ok(
  "CORE 3B current comparison totals exclude preserved history",
  /const currentItems = items\.filter\(\(item\) => !item\.machine_stale\)/.test(
    nidurstodurTs,
  ) &&
    /results\.comparison\.historyPreserved/.test(nidurstodurTs) &&
    /results\.comparison\.staleNote/.test(nidurstodurTs) &&
    /results\.comparison\.historyPreserved/.test(i18nTs),
);
ok(
  "CORE 3B review workspace never calls a revision change a possible defect",
  /review\.revisionTrustNote/.test(reviewTs) &&
    /revision_dimension_change/.test(reviewTs) &&
    /review\.revisionTrustNote/.test(i18nTs),
);
ok(
  "review panel preserves the details scroll position across a status re-render",
  /const priorScroll = sameFinding\s*\?\s*container\.querySelector<HTMLElement>\("\.details-scroll"\)\?\.scrollTop \?\? 0\s*:\s*0;/.test(reviewTs),
);
ok(
  "review panel resets to the top when the selected finding changes",
  /const sameFinding = previousKey !== null && previousKey === currentKey;/.test(reviewTs) &&
    /container\.dataset\.findingKey = currentKey;/.test(reviewTs),
);
ok(
  "review panel restores focus to the chosen status control",
  /dataset: \{ reviewStatus: choice\.status \}/.test(reviewTs) &&
    /buttons\.find\(\(b\) => b\.dataset\.reviewStatus === focusedStatus\)\?\.focus\(\{ preventScroll: true \}\)/.test(reviewTs),
);
ok(
  "default review list excludes rejected findings and the view has a compact filter",
  /reviewListFindings\(contract\.findings,\s*state\.reviewListMode\)/.test(reviewTs) &&
    /id: "review-list-mode"/.test(reviewTs) &&
    /review\.list\.active/.test(i18nTs) &&
    /review\.list\.all/.test(i18nTs) &&
    /review\.list\.rejected/.test(i18nTs),
);
ok(
  "review list rows show the saved review status separately from the finding class",
  /reviewStatusBadge\(f\.review_status\)/.test(reviewTs) &&
    /severityBadge\(f\.severity\)/.test(reviewTs) &&
    /li-sep/.test(reviewTs),
);
ok(
  "reviewer explanation is optional and never invented",
  !/review\.blocked\.reasonRequired/.test(stateTs) &&
    /draft\.note\.trim\(\) \|\| null/.test(stateTs) &&
    !/review\.blocked\.reasonRequired/.test(i18nTs),
);
ok(
  "a saved rejection leaves the active list and moves selection before re-render",
  /nextReviewListFinding\(\s*state\.contract\.findings,\s*state\.reviewListMode,\s*savedKey,?\s*\)/.test(stateTs) &&
    /emit\("reviewDraft", "contract", "selection"\)/.test(stateTs),
);
ok(
  "a contract refresh keeps the chosen review view and resolves selection inside it",
  /reviewSelectionAfterMutation\(\s*state\.contract\.findings,\s*state\.reviewListMode,\s*currentKey,\s*state\.reviewDraft\.dirty,?\s*\)/.test(stateTs),
);

console.log("deterministic terminology contract");
// EV-15B-3: the PDF's Icelandic sentences live in message catalogues next to report_pdf.py;
// the contract is checked against the report logic and the catalogue text together.
const engineDir = join(here, "..", "..", "bim_review_engine", "bim_engine");
const reportPdfSource = [
  readFileSync(join(engineDir, "report_pdf.py"), "utf8"),
  readFileSync(join(engineDir, "messages", "cat_report_limitations.py"), "utf8"),
  readFileSync(join(engineDir, "messages", "cat_report_ai.py"), "utf8"),
].join(String.fromCharCode(10));
ok(
  "the findings trust note describes deterministic geometry, not AI inference",
  /"results\.trustNote":/.test(i18nTs) &&
    /staðbundnum málsetningargögnum/.test(i18nTs) &&
    !/vélrænar ályktanir/.test(i18nTs) &&
    !/Myndrænar athugasemdir eru/.test(i18nTs),
);
ok(
  "the open-question note does not attribute the gap to AI reading",
  /"results\.mode\.v2\.nativeGap":/.test(i18nTs) &&
    /staðbundinni bindingu/.test(i18nTs) &&
    !/Gervigreindarlestur/.test(i18nTs),
);
ok(
  "the Results summary names the deterministic dimension items plainly",
  /"results\.sum\.visual": "Málsetningaratriði"/.test(i18nTs),
);
ok(
  "a provider-origin run is not labelled as local dimension evidence",
  /"results\.trustNote\.provider":/.test(i18nTs) &&
    /líkana/.test(i18nTs) &&
    /"results\.sum\.visual\.provider": "Sjónræn atriði"/.test(i18nTs) &&
    /providerVisualCount > 0/.test(nidurstodurTs),
);
ok(
  "user-facing comparison status avoids the internal V2 pipeline name",
  /"results\.mode\.v2\.partial":/.test(i18nTs) &&
    /Verkfræðileg samanburðargreining/.test(i18nTs) &&
    !/"results\.mode\.v2\.partial":\s*\n?\s*"V2 verkfræðigreining/.test(i18nTs),
);
ok(
  "coverage detail rows are secondary (inside a details disclosure)",
  /results\.coverage\.details/.test(i18nTs) &&
    /h\(\s*"details",\s*\{ class: "stack" \},\s*h\("summary", \{ text: t\("results\.coverage\.details"\) \}\)/.test(
      nidurstodurTs,
    ),
);
ok(
  "the PDF unreviewed group note is origin-neutral",
  /"unreviewed": "Niðurstöður greiningarvélarinnar sem engin mannleg/.test(
    reportPdfSource,
  ) &&
    !/"unreviewed": "Niðurstöður greiningarvélarinnar - vélrænar reglur og gervigreindar/.test(
      reportPdfSource,
    ),
);
ok(
  "the PDF limitations distinguish provider-origin findings from local evidence",
  /líkantillögum/.test(reportPdfSource) &&
    /provider_origin/.test(reportPdfSource),
);
ok(
  "the PDF origin section is neutral and still discloses external AI when present",
  /w\.heading\(_msg\(RAI\.HEADING\)\)/.test(reportPdfSource) &&
    /rai\.heading", is_="Uppruni niðurstaðna"/.test(reportPdfSource) &&
    !/w\.heading\("Gervigreind og uppruni niðurstaðna"\)/.test(reportPdfSource),
);
console.log("small-text contrast contract (EV-16B-1)");
// --text-faint is used for 11-11.5 px text on the app, surface, surface-2 and
// inset backgrounds. WCAG AA for small text is 4.5:1. The old values were
// 2.89:1 (light) and 3.85:1 (dark) on --bg-surface-2.
function hexRgb(value) {
  const m = /^#([0-9a-f]{6})$/i.exec((value ?? "").trim());
  if (!m) return null;
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function relLuminance(rgb) {
  const [r, g, b] = rgb.map((c) => {
    const v = c / 255;
    return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
function contrastRatio(a, b) {
  const la = relLuminance(a);
  const lb = relLuminance(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}
for (const [name, selector] of [
  ["light", ":root"],
  ["dark", ':root[data-theme="dark"]'],
]) {
  const tokens = decls(rule(theme, selector));
  const fg = hexRgb(tokens["--text-faint"]);
  ok(`${name} --text-faint is a parseable hex colour`, fg !== null, tokens["--text-faint"]);
  for (const bgToken of ["--bg-app", "--bg-surface", "--bg-surface-2", "--bg-elevated", "--bg-inset"]) {
    const bg = hexRgb(tokens[bgToken]);
    const ratio = fg && bg ? contrastRatio(fg, bg) : 0;
    ok(
      `${name} --text-faint on ${bgToken} reaches 4.5:1`,
      ratio >= 4.5,
      `${ratio.toFixed(2)}:1 (${tokens["--text-faint"]} on ${tokens[bgToken]})`,
    );
  }
}

console.log("wizard work-package contract (EV-16B-1)");
ok(
  "the wizard never derives a work package from the drawing type",
  /v\.workPackage = val\("work_package"\) \|\| v\.workPackage;/.test(verkefniViewTs) &&
    !/drawing_type[\s\S]{0,160}v\.workPackage/.test(verkefniViewTs),
);

console.log("project path display contract (EV-16B-1)");
ok(
  "project paths use the display helper and carry the full path in title",
  /class: "cell-sub path"[^}]*title: displayPath\(/.test(verkefniViewTs) &&
    /class: "v mono path"[^}]*title: displayPath\(/.test(verkefniViewTs),
);
ok(
  "display paths are one line with an ellipsis (never broken inside a segment)",
  /\.kv \.v\.path,\s*\.cell-sub\.path\s*\{[^}]*white-space: nowrap;[\s\S]{0,200}text-overflow: ellipsis;[\s\S]{0,200}word-break: normal;/.test(comp),
);

console.log("");
console.log(`${checks - failures}/${checks} checks passed`);
if (failures > 0) {
  console.error(`LAYOUT CONTRACT: FAILED (${failures})`);
  process.exit(1);
}
console.log("LAYOUT CONTRACT: PASSED");
