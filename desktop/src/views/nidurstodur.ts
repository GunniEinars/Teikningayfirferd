/** Niðurstöður — engineering analysis dashboard for the selected project. */

import { clear, h, icon } from "../dom";
import { t, vocab } from "../i18n";
import { formatNumber, formatPercent, stripPdfExtension } from "../format";
import { api, errorMessage } from "../api";
import {
  on,
  openFindingInReview,
  resetFilters,
  setFilters,
  selectedProject,
  state,
  toast,
} from "../state";
import type { Finding, ReportRequest, ReportResult, RunInventoryFile } from "../types";
import {
  applyFilters,
  findingStats,
  uniqueDrawings,
  uniqueValues,
} from "../findings";
import {
  categoryBadge,
  confidenceBadge,
  emptyState,
  reviewStatusBadge,
  runStatusBadge,
  severityBadge,
} from "../components/ui";

let refreshFindings: (() => void) | null = null;

export function mountNidurstodur(container: HTMLElement): void {
  container.className = "content";
  const page = h("div", { class: "page" });
  container.appendChild(page);

  const render = () => {
    clear(page);
    // Both refreshers below belong to the DOM that is about to be replaced.
    // Never let an event reach a stale, detached section.
    refreshFindings = null;
    syncReportControls = null;
    const project = selectedProject();
    const contract = state.contract;

    page.appendChild(
      h(
        "div",
        { class: "page-head" },
        h(
          "div",
          {},
          h("h1", { text: t("results.title") }),
          h("div", {
            class: "sub",
            text: project ? `${project.name} · ${t("results.subtitle")}` : t("results.subtitle"),
          }),
        ),
        h(
          "div",
          { class: "row" },
          contract ? runStatusBadge(contract.run.status) : null,
          contract ? h("span", { class: "pill-run", text: contract.run.run_id }) : null,
        ),
      ),
    );

    if (!project) {
      page.appendChild(
        h("div", { class: "card" }, emptyState("results", t("results.noProject"), t("results.noProject"))),
      );
      return;
    }
    if (state.contractLoading) {
      page.appendChild(loadingCard());
      return;
    }
    if (state.contractError) {
      page.appendChild(
        h(
          "div",
          { class: "card" },
          h(
            "div",
            { class: "card-body" },
            h("div", { class: "callout danger" }, icon("alert", 16), h("span", { text: `${t("error.contractLoad")}: ${state.contractError}` })),
          ),
        ),
      );
      return;
    }
    if (!contract) {
      page.appendChild(
        h("div", { class: "card" }, emptyState("results", t("results.noRun"), "")),
      );
      return;
    }

    page.appendChild(summarySection(contract));
    const inventory = inventorySection(contract);
    if (inventory) page.appendChild(inventory);
    page.appendChild(reviewProgressSection(contract));
    page.appendChild(reportSection(contract));
    const findings = findingsSection(contract.findings);
    page.appendChild(findings.element);
    refreshFindings = findings.refresh;
  };

  render();
  on("contract", render);
  // Filtering changes only the findings list. Updating the whole page here
  // destroyed the search input and reset `.content`'s scroll position on every
  // keystroke, so the focused control and the reader's place were both lost.
  on("filters", () => refreshFindings?.());
  on("project", render);
  on("runStatus", render);
}

function loadingCard(): HTMLElement {
  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "card-body stack" },
      h("div", { class: "row" }, h("span", { class: "spinner" }), h("span", { text: t("results.loading") })),
      h("div", { class: "skeleton", style: { width: "40%" } }),
      h("div", { class: "skeleton", style: { width: "70%" } }),
      h("div", { class: "skeleton", style: { width: "55%" } }),
    ),
  );
}

function statCard(label: string, value: string, accent = false, sub?: string): HTMLElement {
  return h(
    "div",
    { class: `stat${accent ? " accent" : ""}` },
    h("div", { class: "label", text: label }),
    h("div", { class: "value", text: value }),
    sub ? h("div", { class: "hint", text: sub }) : null,
  );
}

function summarySection(contract: NonNullable<typeof state.contract>): HTMLElement {
  const stats = findingStats(contract.findings);
  const run = state.runStatus;
  const pages = (run?.page_states ?? {}) as Record<string, number>;
  const totalPages = Number(run?.total_pages ?? contract.run.total_pages ?? 0);
  const extracted = Number(pages.extracted ?? 0) + Number(pages.alternative_required ?? 0);
  const coverageText =
    run && totalPages > 0
      ? t("results.covered", { done: formatNumber(extracted), total: formatNumber(totalPages) })
      : t("results.coverageUnavailable");

  const grid = h(
    "div",
    { class: "grid cols-6" },
    statCard(t("results.sum.teikningar"), formatNumber(contract.run.total_files)),
    statCard(t("results.sum.athugasemdir"), formatNumber(stats.total), true),
    statCard(t("results.sum.tharfnast"), formatNumber(stats.needsReview)),
    statCard(t("results.sum.yfirfarid"), formatNumber(stats.reviewed)),
    statCard(t("results.sum.ogagn"), formatNumber(stats.insufficient)),
    h(
      "div",
      { class: "stat" },
      h("div", { class: "label", text: t("results.sum.stada") }),
      h("div", { style: { marginTop: "4px" } }, runStatusBadge(contract.run.status)),
      h("div", { class: "hint", style: { marginTop: "6px" }, text: coverageText }),
    ),
  );

  const notes = contract.findings.some((f) => f.kind === "visual_finding")
    ? h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: t("results.trustNote") }))
    : null;

  const incomplete = contract.run.status !== "completed" && contract.run.status !== "failed"
    ? h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: t("results.coverageNotComplete") }))
    : null;

  // The run's explicit analysis mode. A V2 engineering run whose coverage is
  // partial must never be presented as a completed engineering review.
  const mode = contract.analysis_mode;
  const v2 = mode?.v2 ?? null;
  const modeNote =
    mode?.recorded && mode.mode !== "v1" && v2
      ? h(
          "div",
          { class: v2.engineering_complete ? "callout info" : "callout warning" },
          icon(v2.engineering_complete ? "info" : "alert", 16),
          h("span", {
            text: v2.engineering_complete
              ? t("results.mode.v2.complete")
              : t("results.mode.v2.partial", {
                  n: formatNumber(v2.unresolved_mandatory ?? 0),
                }),
          }),
        )
      : null;

  // Honest provenance: a DEV offline provider fixture (synthetic responses, no
  // external provider) must never be presented as a real model reading.
  const fixtureNote = v2?.provider_fixture
    ? h(
        "div",
        { class: "callout warning" },
        icon("alert", 16),
        h("span", { text: t("results.mode.v2.fixture") }),
      )
    : null;

  return h(
    "div",
    { class: "stack" },
    h(
      "div",
      { class: "card" },
      h(
        "div",
        { class: "card-head" },
        h("h2", { text: t("results.summary") }),
        h("div", { class: "spacer" }),
        h("span", { class: "hint", text: `${t("results.sum.phase3")}: ${formatNumber(contract.counts.phase3)} · ${t("results.sum.visual")}: ${formatNumber(contract.counts.visual)}` }),
      ),
      h("div", { class: "card-body" }, grid),
    ),
    notes,
    modeNote,
    fixtureNote,
    incomplete,
  );
}

/**
 * The complete registered-document inventory.
 *
 * A reviewer of a large collection must be able to confirm which drawings were
 * registered and see, per document, whether it was examined. The backend supplies
 * this as a read-only projection (`contract.inventory`); this section renders it
 * and never invents a document or a status.
 */
function inventorySection(contract: NonNullable<typeof state.contract>): HTMLElement | null {
  const inv = contract.inventory;
  if (!inv) return null;
  const files = inv.files ?? [];
  const summary = t("results.inventory.summary", {
    done: formatNumber(inv.processed_pages ?? 0),
    total: formatNumber(inv.total_pages ?? 0),
  });
  const incomplete =
    (inv.incomplete_pages ?? 0) > 0
      ? h(
          "div",
          { class: "callout warning" },
          icon("alert", 16),
          h("span", {
            text: t("results.inventory.incomplete", { n: formatNumber(inv.incomplete_pages ?? 0) }),
          }),
        )
      : null;

  const list = h("div", { class: "inventory-list" });
  for (const file of files) list.appendChild(inventoryRow(file));

  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "card-head" },
      h("h2", { text: t("results.inventory.title") }),
      h("div", { class: "spacer" }),
      h("span", { class: "hint", text: summary }),
    ),
    h("div", { class: "card-body stack" }, incomplete, list),
  );
}

function inventoryRow(file: RunInventoryFile): HTMLElement {
  const label = file.drawing_identifier || stripPdfExtension(file.rel_path);
  // A file whose page(s) carry no native text is extracted but still needs an
  // alternative (visual) read; it must never be shown as fully processed.
  const statusClass =
    file.status === "extracted" && !file.needs_alternative
      ? "inventory-status ok"
      : "inventory-status warn";
  const error =
    file.error && file.status !== "extracted"
      ? h("span", { class: "hint", text: t("results.inventory.error", { error: file.error }) })
      : null;
  return h(
    "div",
    { class: "inventory-row" },
    h(
      "div",
      { class: "inventory-main" },
      h("span", { class: "inventory-name", text: label }),
      h("span", { class: "hint", text: file.rel_path }),
    ),
    h("span", {
      class: statusClass,
      text: file.needs_alternative ? t("results.inventory.needsAlternative") : file.status,
    }),
    h("span", {
      class: "hint",
      text: t("results.inventory.pagesSuffix", { n: formatNumber(file.page_count) }),
    }),
    error,
  );
}

/**
 * Human review progress, computed from the persisted findings.
 *
 * This is deliberately separate from the AI severity/confidence columns: it
 * shows the *human* review state only, so an unreviewed AI finding is never
 * presented as a confirmed construction error.
 */
const REVIEW_STATE_ORDER = [
  "unreviewed",
  "open",
  "accepted",
  "rejected",
  "deferred",
  "resolved",
] as const;

function reviewProgressSection(contract: NonNullable<typeof state.contract>): HTMLElement {
  const stats = findingStats(contract.findings);
  const total = stats.total;
  const reviewed = stats.reviewed;
  const rows = REVIEW_STATE_ORDER.filter((s) => (stats.byStatus[s] ?? 0) > 0).map((s) =>
    h(
      "div",
      { class: "review-progress-row" },
      reviewStatusBadge(s),
      h(
        "span",
        { class: "bar" },
        h("span", { class: "fill", style: { width: formatPercent(stats.byStatus[s] ?? 0, total) } }),
      ),
      h("span", { class: "hint", text: formatNumber(stats.byStatus[s] ?? 0) }),
    ),
  );
  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "card-head" },
      h("h2", { text: t("results.review.title") }),
      h("div", { class: "spacer" }),
      h("span", {
        class: "hint",
        text: t("results.review.progress", {
          reviewed: formatNumber(reviewed),
          total: formatNumber(total),
        }),
      }),
    ),
    h(
      "div",
      { class: "card-body stack" },
      h(
        "div",
        { class: "review-progress-bar", attrs: { role: "progressbar" } },
        h("span", { class: "fill", style: { width: formatPercent(reviewed, total) } }),
      ),
      rows.length ? h("div", { class: "review-progress-list" }, ...rows) : null,
      h("div", { class: "hint", text: t("results.review.note") }),
    ),
  );
}

interface SelectField {
  element: HTMLElement;
  select: HTMLSelectElement;
}

function selectField(
  label: string,
  value: string,
  options: [string, string][],
  onChange: (v: string) => void,
): SelectField {
  const select = h("select", { class: "select", on: { change: (e) => onChange((e.target as HTMLSelectElement).value) } }) as HTMLSelectElement;
  select.appendChild(h("option", { attrs: { value: "" }, text: label }));
  for (const [val, text] of options) {
    select.appendChild(h("option", { attrs: { value: val, ...(value === val ? { selected: "selected" } : {}) }, text }));
  }
  return { element: h("div", { class: "field" }, h("label", { text: label }), select), select };
}

function findingsSection(all: Finding[]): { element: HTMLElement; refresh: () => void } {
  const initial = state.filters;

  const searchInput = h("input", {
    class: "input",
    attrs: { placeholder: t("common.searchPlaceholder"), value: initial.q, "aria-label": t("common.search") },
    on: { input: (e) => setFilters({ q: (e.target as HTMLInputElement).value }) },
  }) as HTMLInputElement;

  const drawing = selectField(
    t("results.filters.drawing"),
    initial.drawing,
    uniqueDrawings(all).map((d) => [d, stripPdfExtension(d)] as [string, string]),
    (v) => setFilters({ drawing: v }),
  );
  const category = selectField(
    t("results.filters.type"),
    initial.category,
    uniqueValues(all, (f) => f.category).map((c) => [c, vocab("category", c)] as [string, string]),
    (v) => setFilters({ category: v }),
  );
  const status = selectField(
    t("results.filters.status"),
    initial.reviewStatus,
    uniqueValues(all, (f) => f.review_status).map((c) => [c, vocab("reviewStatus", c)] as [string, string]),
    (v) => setFilters({ reviewStatus: v }),
  );
  const confidence = selectField(
    t("results.filters.confidence"),
    initial.confidence,
    uniqueValues(all, (f) => f.confidence).map((c) => [c, vocab("confidence", c)] as [string, string]),
    (v) => setFilters({ confidence: v }),
  );
  const severity = selectField(
    t("results.filters.severity"),
    initial.severity,
    uniqueValues(all, (f) => f.severity).map((c) => [c, vocab("severity", c)] as [string, string]),
    (v) => setFilters({ severity: v }),
  );
  const availability = selectField(
    t("results.filters.availability"),
    initial.availability === "all" ? "" : initial.availability,
    [
      ["source", t("results.filters.availability.source")],
      ["target", t("results.filters.availability.target")],
      ["both", t("results.filters.availability.both")],
      ["missing", t("results.filters.availability.missing")],
    ],
    (v) => setFilters({ availability: (v || "all") as typeof initial.availability }),
  );

  const filterBar = h(
    "div",
    { class: "filter-bar" },
    h("div", { class: "search" }, icon("search", 16), searchInput),
    drawing.element,
    category.element,
    status.element,
    confidence.element,
    severity.element,
    availability.element,
    h(
      "button",
      { class: "btn ghost sm", on: { click: () => resetFilters() } },
      icon("filter", 14),
      t("common.resetFilters"),
    ),
  );

  const countHint = h("span", { class: "hint" });
  const body = h("div", { class: "card-body flush" });

  // Re-render only the findings body and keep the filter controls (and their
  // focus) intact. Rebuilding the whole page here reset scroll and dropped the
  // caret after every keystroke.
  const refresh = () => {
    const current = state.filters;
    if (searchInput.value !== current.q) searchInput.value = current.q;
    drawing.select.value = current.drawing;
    category.select.value = current.category;
    status.select.value = current.reviewStatus;
    confidence.select.value = current.confidence;
    severity.select.value = current.severity;
    availability.select.value = current.availability === "all" ? "" : current.availability;

    const filtered = applyFilters(all, current);
    clear(body);
    if (all.length === 0) {
      body.appendChild(emptyState("results", t("results.empty.title"), t("results.empty.body")));
    } else if (filtered.length === 0) {
      body.appendChild(emptyState("search", t("results.emptyFiltered.title"), t("results.emptyFiltered.body")));
    } else {
      body.appendChild(findingsTable(filtered));
    }
    countHint.textContent = t("results.findingsFiltered", {
      shown: formatNumber(filtered.length),
      total: formatNumber(all.length),
    });
  };
  refresh();

  return {
    element: h(
      "div",
      { class: "card" },
      h(
        "div",
        { class: "card-head" },
        h("h2", { text: t("results.findings") }),
        h("div", { class: "spacer" }),
        countHint,
      ),
      filterBar,
      body,
    ),
    refresh,
  };
}

function findingsTable(findings: Finding[]): HTMLElement {
  const thead = h(
    "thead",
    {},
    h(
      "tr",
      {},
      h("th", { text: t("results.table.id") }),
      h("th", { text: t("results.table.source") }),
      h("th", { text: t("results.table.target") }),
      h("th", { text: t("results.table.description") }),
      h("th", { text: t("results.table.category") }),
      h("th", { text: t("results.table.evidence") }),
      h("th", { text: t("results.table.severity") }),
      h("th", { text: t("results.table.status") }),
    ),
  );
  const tbody = h("tbody", {});
  for (const f of findings) {
    const source = f.evidence.source?.drawing_identifier || f.evidence.source?.pdf.rel_path || "–";
    const target = f.evidence.target?.drawing_identifier || f.evidence.target?.pdf.rel_path || "–";
    const row = h(
      "tr",
      {
        on: { click: () => openFindingInReview(f.kind, f.finding_id) },
        title: t("results.openInReview"),
      },
      h("td", {}, h("span", { class: "cell-id", text: `#${f.finding_id}` }), f.rule_id ? h("div", { class: "cell-sub", text: f.rule_id }) : null),
      h("td", {}, h("div", { class: "cell-title", text: stripPdfExtension(source) })),
      h("td", {}, h("div", { class: "cell-sub", text: stripPdfExtension(target) })),
      h(
        "td",
        { style: { maxWidth: "420px" } },
        h("div", { class: "cell-title", text: f.title_is }),
        h("div", { class: "cell-sub", text: f.summary_is }),
      ),
      h("td", {}, categoryBadge(f.category)),
      h("td", {}, confidenceBadge(f.confidence)),
      h("td", {}, severityBadge(f.severity)),
      h(
        "td",
        {},
        h(
          "span",
          { class: "row wrap", style: { gap: "4px" } },
          reviewStatusBadge(f.review_status),
          f.machine_stale
            ? h("span", { class: "badge sev-warning", title: t("results.review.staleHelp"), text: t("results.review.stale") })
            : null,
        ),
      ),
    );
    tbody.appendChild(row);
  }
  const table = h("table", { class: "data" }, thead, tbody);
  return h("div", { class: "table-wrap" }, table);
}

// ---------------------------------------------------------------------------
// Professional review report (Phase 5D)
//
// The report is generated locally by the engine and saved through the native
// save dialog. The scope select picks a preset; the checkboxes refine exactly
// which groups are included. Everything is explicit in the UI and in the PDF.
// ---------------------------------------------------------------------------

interface ReportIncludeState {
  investigation: boolean;
  unreviewed: boolean;
  rejected: boolean;
  stale: boolean;
}

const REPORT_SCOPE_PRESETS: Record<string, ReportIncludeState> = {
  confirmed: { investigation: false, unreviewed: false, rejected: false, stale: false },
  reviewed: { investigation: true, unreviewed: false, rejected: true, stale: false },
  reviewed_incl_stale: { investigation: true, unreviewed: false, rejected: true, stale: true },
  all: { investigation: true, unreviewed: true, rejected: true, stale: true },
};

// Mirrors the engine's report bucketing (`report_pdf._bucket_for`): a finding
// whose review status is one of these does not fall into the "unreviewed" bucket.
// Anything else (including the explicit `unreviewed` status) is unreviewed.
const NON_UNREVIEWED_STATUSES = new Set(["accepted", "open", "deferred", "rejected", "resolved"]);

let reportScope = "confirmed";
let reportIncludes: ReportIncludeState = { ...REPORT_SCOPE_PRESETS.confirmed };
let reportIncludeHistory = false;
let reportIncludeEvidence = true;
let reportTemplate = "default";
let reportBusy = false;
let lastReport: ReportResult | null = null;
// In-place refresher owned by the currently mounted report card. Every state
// change below updates only the affected controls, so the `.content` scroll
// container is never emptied and the reader's position/focus survive.
let syncReportControls: (() => void) | null = null;

function reportSection(_contract: NonNullable<typeof state.contract>): HTMLElement {
  const scopeSelect = h("select", {
    class: "select",
    on: {
      change: (e) => {
        reportScope = (e.target as HTMLSelectElement).value;
        reportIncludes = { ...(REPORT_SCOPE_PRESETS[reportScope] ?? REPORT_SCOPE_PRESETS.confirmed) };
        syncReportControls?.();
      },
    },
  }) as HTMLSelectElement;
  const scopeOptions: [string, string][] = [
    ["confirmed", t("report.scope.confirmed")],
    ["reviewed", t("report.scope.reviewed")],
    ["reviewed_incl_stale", t("report.scope.reviewedInclStale")],
    ["all", t("report.scope.all")],
  ];
  for (const [value, label] of scopeOptions) {
    scopeSelect.appendChild(
      h("option", { attrs: { value, ...(reportScope === value ? { selected: "selected" } : {}) }, text: label }),
    );
  }

  // Presentation template: neutral (default) or Verkís-branded. Presentation only;
  // the engineering content is identical either way.
  const templateSelect = h("select", {
    class: "select",
    on: { change: (e) => { reportTemplate = (e.target as HTMLSelectElement).value; } },
  }) as HTMLSelectElement;
  const templateOptions: [string, string][] = [
    ["default", t("report.template.default")],
    ["verkis", t("report.template.verkis")],
  ];
  for (const [value, label] of templateOptions) {
    templateSelect.appendChild(
      h("option", { attrs: { value, ...(reportTemplate === value ? { selected: "selected" } : {}) }, text: label }),
    );
  }

  const includeInputs: Record<string, HTMLInputElement> = {};
  const checkbox = (key: string, label: string, checked: boolean, onChange: (v: boolean) => void): HTMLElement => {
    const input = h("input", {
      attrs: { type: "checkbox", ...(checked ? { checked: "checked" } : {}) },
      // The native checkbox already reflects the click. Only the dependent
      // notice/busy state is refreshed, never the whole Results page.
      on: { change: (e) => { onChange((e.target as HTMLInputElement).checked); syncReportControls?.(); } },
    }) as HTMLInputElement;
    includeInputs[key] = input;
    return h("label", { class: "row", style: { gap: "6px", alignItems: "center" } }, input, h("span", { text: label }));
  };

  const includes = h(
    "div",
    { class: "stack" },
    checkbox("investigation", t("report.include.investigation"), reportIncludes.investigation, (v) => { reportIncludes.investigation = v; }),
    checkbox("unreviewed", t("report.include.unreviewed"), reportIncludes.unreviewed, (v) => { reportIncludes.unreviewed = v; }),
    checkbox("rejected", t("report.include.rejected"), reportIncludes.rejected, (v) => { reportIncludes.rejected = v; }),
    checkbox("stale", t("report.include.stale"), reportIncludes.stale, (v) => { reportIncludes.stale = v; }),
    checkbox("history", t("report.include.history"), reportIncludeHistory, (v) => { reportIncludeHistory = v; }),
    checkbox("evidence", t("report.include.evidence"), reportIncludeEvidence, (v) => { reportIncludeEvidence = v; }),
  );

  // The confirmed-only default scope deliberately excludes *unreviewed* AI
  // candidates. For a fresh run whose findings are still unreviewed, that would
  // silently produce a report with no findings. Make the exclusion explicit: say
  // how many unreviewed candidates the current scope omits and name the scope
  // that includes them. The report scope semantics are unchanged — the count is
  // taken directly from the contract, so a finding can never silently disappear
  // merely because the default scope was chosen.
  const unreviewedFindings = _contract.findings.filter(
    (f) =>
      !f.machine_stale &&
      !NON_UNREVIEWED_STATUSES.has(f.review_status || "unreviewed"),
  ).length;
  const scopeExclusionNotice = h(
    "div",
    { class: "callout warning" },
    icon("alert", 16),
    h("span", {
      text: t("report.scope.excludesUnreviewed", { n: formatNumber(unreviewedFindings) }),
    }),
  );

  const generateLabel = h("span", {
    text: t(reportBusy ? "report.generating" : "report.generate"),
  });
  const generateBtn = h(
    "button",
    { class: "btn primary", disabled: reportBusy, on: { click: () => void runReport() } },
    icon("file", 16),
    generateLabel,
  );

  const resultHost = h("div", { class: "stack" });
  const renderResult = () => {
    clear(resultHost);
    if (!lastReport?.saved) return;
    resultHost.appendChild(
      h(
        "div",
        { class: "callout" },
        icon("check", 16),
        h("span", { text: `${t("report.pages", { n: lastReport.page_count ?? 0 })} · ${lastReport.output_path ?? ""}` }),
        h("button", { class: "btn ghost sm", on: { click: () => void openReport() } }, icon("external", 14), t("report.open")),
      ),
    );
  };

  const sync = () => {
    includeInputs.investigation.checked = reportIncludes.investigation;
    includeInputs.unreviewed.checked = reportIncludes.unreviewed;
    includeInputs.rejected.checked = reportIncludes.rejected;
    includeInputs.stale.checked = reportIncludes.stale;
    includeInputs.history.checked = reportIncludeHistory;
    includeInputs.evidence.checked = reportIncludeEvidence;
    const showNotice = !reportIncludes.unreviewed && unreviewedFindings > 0;
    scopeExclusionNotice.style.display = showNotice ? "" : "none";
    generateBtn.disabled = reportBusy;
    generateLabel.textContent = t(reportBusy ? "report.generating" : "report.generate");
    renderResult();
  };
  syncReportControls = sync;
  sync();

  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "card-head" },
      h("h2", { text: t("report.title") }),
      h("div", { class: "spacer" }),
      h("span", { class: "hint", text: t("report.subtitle") }),
    ),
    h(
      "div",
      { class: "card-body stack" },
      h(
        "div",
        { class: "field" },
        h("label", { text: t("report.scope") }),
        scopeSelect,
      ),
      h(
        "div",
        { class: "field" },
        h("label", { text: t("report.template") }),
        templateSelect,
      ),
      includes,
      // The dependent notice sits below the controls it describes, so toggling
      // it never moves the checkbox the user just activated.
      scopeExclusionNotice,
      h("div", { class: "row", style: { gap: "10px", alignItems: "center" } }, generateBtn, resultHost),
      h("div", { class: "hint", text: t("report.hint") }),
    ),
  );
}

async function runReport(): Promise<void> {
  const project = selectedProject();
  if (!project || reportBusy) return;
  reportBusy = true;
  // Update the button in place. A full Results re-render here would also reset
  // the report form's scroll position while the export is running.
  syncReportControls?.();
  try {
    const req: ReportRequest = {
      scope: reportScope,
      include_confirmed: true,
      include_investigation: reportIncludes.investigation,
      include_unreviewed: reportIncludes.unreviewed,
      include_rejected: reportIncludes.rejected,
      include_stale: reportIncludes.stale,
      include_history: reportIncludeHistory,
      include_evidence: reportIncludeEvidence,
      include_approximate_evidence: true,
      generated_by: "Yfirferðarmaður",
      template: reportTemplate,
    };
    const res = await api.generateReviewReport(project.id, req);
    // The authoritative success signal is the engine's own exported file path.
    // A missing legacy `saved` field must never turn a genuine export into a
    // "no report was created" message: only an explicit cancel or the absence of
    // an output path counts as not saved.
    const outputPath = typeof res.output_path === "string" ? res.output_path : "";
    if (res.saved === false || outputPath.length === 0) {
      toast(t("report.cancelled"), "info");
    } else {
      lastReport = { ...res, saved: true, output_path: outputPath };
      toast(t("report.saved", { path: outputPath }), "success");
    }
  } catch (err) {
    toast(`${t("report.failed")} ${errorMessage(err)}`, "error");
  } finally {
    reportBusy = false;
    syncReportControls?.();
  }
}

async function openReport(): Promise<void> {
  try {
    await api.openLastReport();
    toast(t("report.opened"), "success");
  } catch (err) {
    toast(`${t("report.openFailed")} ${errorMessage(err)}`, "error");
  }
}
