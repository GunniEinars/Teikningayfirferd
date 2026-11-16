/** Niðurstöður — engineering analysis dashboard for the selected project. */

import { clear, h, icon } from "../dom";
import { t, vocab } from "../i18n.ts";
import { assistantChips } from "../assistant_examples";
import {
  engineList,
  engineText,
  engineTextFirst,
  englishFallbackSummary,
} from "../engine_text";
import { formatDecimal, formatNumber, formatPercent, stripPdfExtension } from "../format";
import { api, errorMessage } from "../api";
import {
  assistantFingerprint,
  isAnswerContextCurrent,
  isAnswerFresh,
  pruneDetachedRenderers,
  type AssistantMemoryEntry,
} from "../assistant_state";
import { contractExecutionStatus } from "../review_status";
import {
  assistantContextKey,
  comparisonContext,
  findingContext,
  resolveComparisonTarget,
  resolveFindingTarget,
} from "../assistant_context";
import {
  findingKey,
  on,
  openFindingInReview,
  resetFilters,
  setFilters,
  selectedProject,
  startAnalysis,
  state,
  toast,
} from "../state";
import type {
  AnalysisCoverage,
  AssistantInfo,
  AssistantItem,
  ComparisonRecord,
  DimensionAnnotationRecord,
  DimensionAnnotationResponse,
  DrawingSetReviewGroup,
  DrawingSetReviewOccurrence,
  DrawingSetReviewResponse,
  DrawingSetReviewSide,
  EvidenceSide,
  DocumentRole,
  Finding,
  FindingIssueGroup,
  ReportRequest,
  ReportResult,
  ReviewAssistantAnswer,
  ReviewAssistantContext,
  RunInventoryFile,
  ViewReferenceGroup,
  ViewReferenceLinkRecord,
  ViewReferenceResponse,
} from "../types";
import {
  applyFilters,
  findingStats,
  isUndecided,
  nextUndecidedFinding,
  sourceDrawings,
  targetReferenceLabel,
  targetUnresolved,
  uniqueDrawings,
  uniqueValues,
} from "../findings";
import { buildMissingDrawingRows } from "../missing_drawings";
import {
  comparisonAuthorityLabel,
  comparisonGroupKey,
  comparisonGroupLabel,
  comparisonNote,
  comparisonStateLabel,
  comparisonTypeLabel,
  associationStatusLabel,
  comparisonValueLabel,
  directionLabel,
  drawingSetAvailabilityLabel,
  drawingSetEvidenceStateLabel,
  drawingSetReviewStatusLabel,
  elementTypeLabel,
  identityScopeLabel,
  isMeasurementComparison,
  orientationLabel,
  propertyStatusLabel,
  scaleAuthorityLabel,
  scopeKindLabel,
  scaleStatusLabel,
  localizeDimensionReason,
  localizeReason,
  locationStatusLabel as presentationLocationLabel,
  propertyLabel,
  referenceStatusLabel,
  technicalLabel,
  type ComparisonGroup,
} from "../presentation";
import {
  categoryBadge,
  confidenceBadge,
  confirmDialog,
  emptyState,
  openModal,
  reviewStatusBadge,
  runStatusBadge,
  severityBadge,
  badge,
} from "../components/ui";
import { PdfPane } from "../pdf/viewer";

let refreshFindings: (() => void) | null = null;
let syncFindingSelection: (() => void) | null = null;
let syncAssistantContext: (() => void) | null = null;

/**
 * The record the user most recently selected in Results.
 *
 * Findings already have an authoritative selection (`state.selection.findingKey`).
 * Comparisons have no persistent global selection, so the row that opened the
 * comparison workspace is remembered here for the Results assistant. The value
 * is always bound to one project and one analysis run and is revalidated against
 * the current contract before it is sent.
 */
let resultsContext: ReviewAssistantContext | null = null;
let resultsContextDismissedKey: string | null = null;

function setResultsContext(context: ReviewAssistantContext | null): void {
  resultsContext = context;
  resultsContextDismissedKey = null;
  syncAssistantContext?.();
}

function currentResultsContext(): ReviewAssistantContext | null {
  const contract = state.contract;
  const projectId = state.selectedProjectId;
  if (!contract || !projectId) return null;
  const runId = contract.run.run_id;
  let context = resultsContext;
  if (!context || context.project_id !== projectId || context.run_id !== runId) {
    const key = state.selection.findingKey;
    if (!key) return null;
    const finding = contract.findings.find(
      (item) => findingKey(item.kind, item.finding_id) === key,
    );
    if (!finding) return null;
    context = findingContext(projectId, runId, finding);
  }
  if (context.kind === "finding") {
    const found = contract.findings.some(
      (item) =>
        item.kind === context?.finding_kind && item.finding_id === context?.finding_id,
    );
    if (!found) return null;
  } else {
    const found = contract.comparisons.items.some(
      (item) => item.comparison_id === context?.comparison_id,
    );
    if (!found) return null;
  }
  if (resultsContextDismissedKey === assistantContextKey(context)) return null;
  return context;
}

function comparisonIsSelected(item: ComparisonRecord): boolean {
  const context = resultsContext;
  const projectId = state.selectedProjectId;
  if (
    !context ||
    context.kind !== "comparison" ||
    context.project_id !== projectId ||
    context.run_id !== state.contract?.run.run_id
  ) {
    return false;
  }
  return context.comparison_id === item.comparison_id;
}

function syncComparisonSelection(): void {
  for (const row of document.querySelectorAll<HTMLElement>("[data-comparison-id]")) {
    const identifier = Number(row.dataset.comparisonId ?? 0);
    row.classList.toggle(
      "selected",
      resultsContext?.kind === "comparison" &&
        resultsContext.project_id === state.selectedProjectId &&
        resultsContext.run_id === state.contract?.run.run_id &&
        resultsContext.comparison_id === identifier,
    );
  }
}

/**
 * Last grounded answer per project/run.
 *
 * The Results page is intentionally rebuilt on every contract/run-status poll.
 * Without this small in-memory record a background refresh would erase the
 * technician's question and answer while they are reading it. Nothing is
 * persisted to disk and a new run gets a different key, so an older run's answer
 * can never be shown as the current one.
 */
const assistantMemory = new Map<string, AssistantMemoryEntry>();
const assistantRenderers = new Map<
  string,
  { host: HTMLElement; render: (answer: ReviewAssistantAnswer) => void }
>();
const assistantRequestSeq = new Map<string, number>();
const ASSISTANT_MEMORY_LIMIT = 12;
const ASSISTANT_ANSWER_CACHE_LIMIT = 24;

/**
 * Reuse the two read-only evidence projections for one materialized contract.
 *
 * `loadContract` replaces `state.contract` with a new object whenever the
 * persisted review evidence may have changed (project selection, review write,
 * analysis completion). Every other rebuild of this page — the settle emit in
 * `selectProject`, a `run-status` poll, a job tick — reuses the same contract
 * object. Keying by that object identity therefore gives exactly one bridge
 * projection load per genuinely new contract, while preserving the explicit
 * per-card reload controls.
 *
 * Without this, every full rebuild constructed new sections whose `load(false)`
 * ran again, spawning a fresh Python process for `dimension-annotations` and
 * `view-references` and then serializing them on the Tauri main thread ahead of
 * any assistant request.
 */
const inspectorSectionsByContract = new WeakMap<
  object,
  { dimension?: HTMLElement | null; references?: HTMLElement | null }
>();

function inspectorSectionsFor(contract: object): {
  dimension?: HTMLElement | null;
  references?: HTMLElement | null;
} {
  let entry = inspectorSectionsByContract.get(contract);
  if (!entry) {
    entry = {};
    inspectorSectionsByContract.set(contract, entry);
  }
  return entry;
}

/**
 * The two evidence projections are fetched by project id, while the desktop
 * backend resolves that project's *current* stored run. A fresh review moves
 * the project's run id immediately but deliberately keeps the previous Results
 * contract visible until the job settles. Reloading a projection in that window
 * would therefore read the new run's evidence into the old run's page.
 *
 * Require the contract's run and the project's current run to still agree
 * before asking the bridge, and re-check after the response. The cached
 * projection remains valid for the contract it was loaded for; it is never
 * silently swapped for another run's evidence.
 */
function projectionRunIsCurrent(
  contract: NonNullable<typeof state.contract>,
): boolean {
  const project = selectedProject();
  return Boolean(project && project.run_id === contract.run.run_id);
}
/** Exact-question reuse; the key includes the review/source fingerprint. */
const assistantAnswerCache = new Map<string, ReviewAssistantAnswer>();

/**
 * Static capability probe. Cached for the whole session so the 2-second Results
 * poll cannot spawn a Python bridge process per render. A failed probe is kept
 * as a failed promise and surfaces an explicit unavailable state.
 */
let assistantInfoPromise: Promise<AssistantInfo> | null = null;
let assistantInfoUnavailable = false;
function loadAssistantInfo(): Promise<AssistantInfo> {
  if (!assistantInfoPromise) {
    assistantInfoPromise = api.reviewAssistantInfo().catch((error) => {
      assistantInfoUnavailable = true;
      throw error;
    });
  }
  return assistantInfoPromise;
}

// EV-15A-F: suggested questions live in `assistant_examples.ts`. A chip shows
// the interface language but always sends the Icelandic question (the local
// assistant and its examples are Icelandic, EV-15B).

export function mountNidurstodur(container: HTMLElement): void {
  container.className = "content";
  const page = h("div", { class: "page" });
  container.appendChild(page);

  // Contract/run-status refreshes rebuild this page. Remember the reader's
  // position so a background poll, a review-conflict reload or an analysis
  // completion cannot clamp the visible Results page back to the top. The
  // retained value is not overwritten while a loading card replaces the page.
  let renderedProjectId: string | null = null;
  let retainedScrollTop = 0;
  let restoringRender = false;
  let renderGeneration = 0;
  container.addEventListener(
    "scroll",
    () => {
      // Clearing the page during a rebuild clamps scrollTop to zero. That is a
      // programmatic side effect, not the operator moving the viewport.
      if (restoringRender) return;
      if (state.contract && !state.contractLoading) {
        retainedScrollTop = container.scrollTop;
      }
    },
    { passive: true },
  );

  const render = () => {
    const sameProject =
      renderedProjectId !== null && renderedProjectId === state.selectedProjectId;
    if (!sameProject) retainedScrollTop = 0;
    renderedProjectId = state.selectedProjectId;
    const generation = ++renderGeneration;
    restoringRender = true;
    requestAnimationFrame(() => {
      if (generation !== renderGeneration) return;
      if (renderedProjectId !== state.selectedProjectId) return;
      const max = Math.max(0, container.scrollHeight - container.clientHeight);
      container.scrollTop = Math.min(retainedScrollTop, max);
      requestAnimationFrame(() => {
        if (generation === renderGeneration) restoringRender = false;
      });
    });
    clear(page);
    // Both refreshers below belong to the DOM that is about to be replaced.
    // Never let an event reach a stale, detached section.
    refreshFindings = null;
    syncFindingSelection = null;
    syncReportControls = null;
    const project = selectedProject();
    const contract = state.contract;
    const reviewStatus = contractExecutionStatus(contract);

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
          contract ? runStatusBadge(reviewStatus) : null,
          contract ? h("span", { class: "pill-run", text: contract.run.run_id }) : null,
        ),
      ),
    );

    if (contract?.source_freshness && contract.source_freshness.stale === true) {
      const changed = contract.source_freshness.changed_files?.length ?? 0;
      const missing = contract.source_freshness.missing_files?.length ?? 0;
      const unreadable = contract.source_freshness.unreadable_files?.length ?? 0;
      page.appendChild(
        h(
          "div",
          { class: "callout warning" },
          icon("alert", 16),
          h("span", {
            text: t("results.sourceChanged.banner", { changed, missing, unreadable }),
          }),
        ),
      );
    } else if (
      contract?.source_freshness?.verification_limited === true ||
      (contract?.source_freshness?.current === false &&
        contract?.source_freshness?.stale !== true)
    ) {
      page.appendChild(
        h(
          "div",
          { class: "callout warning" },
          icon("alert", 16),
          h("span", { text: t("results.sourceUnavailable.banner") }),
        ),
      );
    }

    if (!project) {
      page.appendChild(
        h("div", { class: "card" }, emptyState("results", t("results.noProject"), t("results.noProjectBody"))),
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

    const startReview = startReviewSection(contract);
    if (startReview) page.appendChild(startReview);
    page.appendChild(summarySection(contract));
    page.appendChild(assistantSection(contract));
    const reconciliation = reconciliationSection(contract);
    if (reconciliation) page.appendChild(reconciliation);
    const inventory = inventorySection(contract);
    if (inventory) page.appendChild(inventory);
    page.appendChild(comparisonsSection(contract));
    const missingDrawings = missingDrawingsSection(contract);
    if (missingDrawings) page.appendChild(missingDrawings);
    // The two evidence projections are keyed by the materialized contract
    // object, not by this render. A settle emit or status poll therefore
    // re-appends the existing section instead of spawning another bridge
    // process and rebuilding its evidence DOM. A new contract object (new run,
    // reopened project, completed analysis) gets a fresh section.
    const inspectorSections = inspectorSectionsFor(contract);
    if (inspectorSections.dimension === undefined) {
      inspectorSections.dimension = dimensionEvidenceSection(contract);
    }
    if (inspectorSections.dimension) page.appendChild(inspectorSections.dimension);
    if (inspectorSections.references === undefined) {
      inspectorSections.references = viewReferenceSection(contract);
    }
    if (inspectorSections.references) page.appendChild(inspectorSections.references);
    page.appendChild(reviewProgressSection(contract));
    page.appendChild(reportSection(contract));
    const findings = findingsSection(
      contract.findings,
      contract.finding_issue_groups ?? [],
    );
    page.appendChild(findings.element);
    refreshFindings = findings.refresh;
    syncFindingSelection = findings.syncSelection;
  };

  render();
  on("contract", render);
  // Filtering changes only the findings list. Updating the whole page here
  // destroyed the search input and reset `.content`'s scroll position on every
  // keystroke, so the focused control and the reader's place were both lost.
  on("filters", () => refreshFindings?.());
  // Selection changes only toggle the existing row highlight. The page is not
  // rebuilt, so returning from Drawing Review keeps the exact scroll container
  // position as well as the selected finding identity. The same selection is
  // the explicit context for a contextual assistant question.
  on("selection", () => {
    const contract = state.contract;
    const projectId = state.selectedProjectId;
    const key = state.selection.findingKey;
    if (contract && projectId && key) {
      const finding = contract.findings.find(
        (item) => findingKey(item.kind, item.finding_id) === key,
      );
      if (finding) {
        setResultsContext(findingContext(projectId, contract.run.run_id, finding));
      }
    } else if (resultsContext?.kind === "finding") {
      setResultsContext(null);
    }
    syncFindingSelection?.();
    // The previous comparison workspace may be the origin of this selection.
    // Its row highlight is context state, so it must not survive a switch to a
    // finding (or to no selection) and imply two active records at once.
    syncComparisonSelection?.();
    syncAssistantContext?.();
  });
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

function coverageStatusLabel(status: string): string {
  const key = `results.coverage.status.${status}`;
  const label = t(key);
  return label === key ? t("results.coverage.status.not_evaluated") : label;
}

/**
 * Reading coverage is only known when the run recorded pass-scoped coverage.
 * A legacy run can have processed pages without those rows, and "0 of N" would
 * wrongly suggest the drawings were never read. Say that coverage is not
 * evaluated instead of showing a fabricated zero.
 */
function coveragePagesNotEvaluated(coverage: AnalysisCoverage): boolean {
  const total = Number(coverage.pages_total ?? 0);
  const evaluated = Number(coverage.pages_evaluated ?? 0);
  const status = String(coverage.overall_status ?? coverage.status ?? "");
  return total > 0 && evaluated === 0 && status === "not_evaluated";
}

function coveragePageSummary(coverage: AnalysisCoverage): string {
  const total = Number(coverage.pages_total ?? 0);
  if (coveragePagesNotEvaluated(coverage)) {
    return t("results.coverage.summaryNotEvaluated", {
      total: formatNumber(total),
    });
  }
  return t("results.coverage.summary", {
    done: formatNumber(Number(coverage.pages_evaluated ?? 0)),
    total: formatNumber(total),
  });
}

function vlmStatusLabel(status: string): string {
  const key = `results.assistant.vlmStatus.${status}`;
  const label = t(key);
  return label === key ? t("results.assistant.vlmStatus.unknown") : label;
}

/**
 * Truthful analysis-coverage card.
 *
 * This renders the engine's `analysis_coverage` projection. It deliberately does
 * not infer "covered" from task completion, extracted pages or
 * `alternative_required`: those mean the reading stage returned, not that the
 * drawing was understood. OCR evidence and remaining limitations are shown so a
 * reviewer can see what the conclusions rest on.
 */
function coverageSection(coverage: AnalysisCoverage | undefined): HTMLElement | null {
  if (!coverage) return null;
  const status = String(coverage.overall_status ?? coverage.status ?? "not_evaluated");
  const identity = coverage.identity_coverage ?? {};
  const engineering = coverage.engineering_evidence ?? {};
  const ocrEngineering = coverage.ocr_engineering_evidence ?? {};
  const measurement = coverage.measurement_subject_coverage ?? {};
  const extraction = coverage.extraction ?? {};
  const limitations = Array.isArray(coverage.limitations) ? coverage.limitations : [];
  const coverageTotal = Number(coverage.pages_total ?? 0);
  const coverageEvaluated = Number(coverage.pages_evaluated ?? 0);
  const rows: [string, string][] = [
    [
      t("results.coverage.pages"),
      coveragePagesNotEvaluated(coverage)
        ? t("results.coverage.pagesNotEvaluated", {
            total: formatNumber(coverageTotal),
          })
        : `${formatNumber(coverageEvaluated)} / ${formatNumber(coverageTotal)}`,
    ],
    [
      t("results.coverage.alternativeRequired"),
      formatNumber(Number(extraction.alternative_required ?? 0)),
    ],
    [
      t("results.coverage.nativeText"),
      formatNumber(
        Math.max(
          0,
          Number(extraction.extracted ?? 0) - Number(extraction.alternative_required ?? 0),
        ),
      ),
    ],
    [t("results.coverage.ocrRequired"), formatNumber(Number(coverage.ocr_required_pages ?? 0))],
    [t("results.coverage.ocrCompleted"), formatNumber(Number(coverage.ocr_completed_pages ?? 0))],
    [
      t("results.coverage.ocrRegions"),
      `${formatNumber(Number(coverage.ocr_regions_completed ?? 0))} / ${formatNumber(Number(coverage.ocr_regions_total ?? 0))}`,
    ],
    [t("results.coverage.identityResolved"), formatNumber(Number(identity.resolved_pages ?? 0))],
    [t("results.coverage.identityAmbiguous"), formatNumber(Number(identity.ambiguous_pages ?? 0))],
    [t("results.coverage.identityUnresolved"), formatNumber(Number(identity.unresolved_pages ?? 0))],
    [t("results.coverage.engineering"), formatNumber(Number(engineering.annotations_total ?? 0))],
    [t("results.coverage.engineeringPages"), formatNumber(Number(engineering.pages_with_annotations ?? 0))],
    [t("results.coverage.dimSupported"), formatNumber(Number(engineering.annotations_supported ?? 0))],
    [t("results.coverage.dimAmbiguous"), formatNumber(Number(engineering.annotations_ambiguous ?? 0))],
    [t("results.coverage.dimObserved"), formatNumber(Number(engineering.annotations_observed ?? 0))],
    [t("results.coverage.dimRefused"), formatNumber(Number(engineering.annotations_refused ?? 0))],
    [t("results.coverage.dimPartial"), formatNumber(Number(engineering.annotations_partial ?? 0))],
    [t("results.coverage.geometricSpans"), formatNumber(Number(engineering.qualified_geometric_spans ?? 0))],
    [t("results.coverage.semanticSubjects"), formatNumber(Number(engineering.qualified_semantic_subjects ?? 0))],
    [t("results.coverage.pagesWithGeometric"), formatNumber(Number(engineering.pages_with_qualified_geometric_span ?? 0))],
    [t("results.coverage.ocrAnnotations"), formatNumber(Number(ocrEngineering.annotations_total ?? 0))],
  ];
  const gridSubjects = Number(measurement.subject_class_counts?.["grid_axis_span"] ?? 0);
  const featureSubjects = Number(measurement.subject_class_counts?.["feature_span"] ?? 0);
  if (gridSubjects > 0) {
    rows.push([
      t("results.coverage.gridSubjects"),
      formatNumber(gridSubjects),
    ]);
  }
  if (featureSubjects > 0) {
    rows.push([
      t("results.coverage.featureSubjects"),
      formatNumber(featureSubjects),
    ]);
  }
  if (gridSubjects > 0 || featureSubjects > 0) {
    rows.push([
      t("results.coverage.subjectIdentities"),
      formatNumber(Number(measurement.qualified_distinct_identities ?? 0)),
    ]);
  }
  if (Number(ocrEngineering.annotations_stale ?? 0) > 0) {
    rows.push([
      t("results.coverage.ocrStale"),
      formatNumber(Number(ocrEngineering.annotations_stale ?? 0)),
    ]);
  }
  if (Number(ocrEngineering.geometry_corroborated ?? 0) > 0) {
    rows.push([
      t("results.coverage.ocrCorroborated"),
      formatNumber(Number(ocrEngineering.geometry_corroborated ?? 0)),
    ]);
  }
  if (Number(ocrEngineering.comparison_admitted ?? 0) > 0) {
    rows.push([
      t("results.coverage.ocrComparisonAdmitted"),
      formatNumber(Number(ocrEngineering.comparison_admitted ?? 0)),
    ]);
  }
  const documentary = (coverage.ocr_documentary_coverage ?? {}) as Record<string, unknown>;
  if (Number(documentary.candidates_total ?? 0) > 0) {
    rows.push([
      t("results.coverage.ocrDocumentary"),
      formatNumber(Number(documentary.candidates_total ?? 0)),
    ]);
    if (Number(documentary.corroborated_total ?? 0) > 0) {
      rows.push([
        t("results.coverage.ocrDocumentaryCorroborated"),
        formatNumber(Number(documentary.corroborated_total ?? 0)),
      ]);
    }
  }
  const documentaryQualification = (coverage.ocr_documentary_qualification ??
    {}) as Record<string, unknown>;
  if (Number(documentaryQualification.qualified_total ?? 0) > 0) {
    rows.push([
      t("results.coverage.ocrDocumentaryQualified"),
      formatNumber(Number(documentaryQualification.qualified_total ?? 0)),
    ]);
  }
  const chain = coverage.dimension_chain_coverage ?? {};
  if (Number(chain.qualified_chains ?? 0) > 0) {
    rows.push([
      t("results.coverage.dimensionChains"),
      formatNumber(Number(chain.qualified_chains ?? 0)),
    ]);
    if (Number(chain.raster_qualified_chains ?? 0) > 0) {
      rows.push([
        t("results.coverage.dimensionChainsRaster"),
        formatNumber(Number(chain.raster_qualified_chains ?? 0)),
      ]);
    }
    rows.push([
      t("results.coverage.dimensionChainsExact"),
      formatNumber(Number(chain.consistent_exact ?? 0)),
    ]);
    if (Number(chain.consistent_within_rounding ?? 0) > 0) {
      rows.push([
        t("results.coverage.dimensionChainsRounding"),
        formatNumber(Number(chain.consistent_within_rounding ?? 0)),
      ]);
    }
    if (Number(chain.arithmetic_disagreements ?? 0) > 0) {
      rows.push([
        t("results.coverage.dimensionChainsDifferent"),
        formatNumber(Number(chain.arithmetic_disagreements ?? 0)),
      ]);
    }
  }
  const chainRefused = Object.values(chain.refused_candidates ?? {}).reduce(
    (sum, value) => sum + Number(value ?? 0),
    0,
  );
  if (chainRefused > 0) {
    rows.push([
      t("results.coverage.dimensionChainsRefused"),
      formatNumber(chainRefused),
    ]);
  }
  const chainMember = coverage.dimension_chain_member_coverage;
  const chainMemberSkipped =
    Number(chainMember?.members_skipped_by_gate ?? 0) +
    Number(chainMember?.members_without_usable_ends ?? 0) +
    Number(chainMember?.members_lost_millimetre_qualification ?? 0) +
    Number(chainMember?.gated_out ?? 0);
  const chainMemberApplicable =
    chainMember &&
    (Number(chainMember.qualified_chains ?? 0) > 0 ||
      chainMemberSkipped > 0 ||
      chainMember.status === "not_applicable" ||
      chainMember.status === "completed");
  // Readings withheld because the view's printed scale was not explicit. They
  // could not be checked against the drawing scale at all, so the Results copy
  // says that plainly instead of implying a clean, fully scaled review.
  const chainMemberScaleUnverified = Number(
    chainMember?.excluded_readings?.view_scale_not_explicit ?? 0,
  );
  if (chainMemberApplicable) {
    rows.push([
      t("results.coverage.chainMemberChains"),
      formatNumber(Number(chainMember.qualified_chains ?? 0)),
    ]);
    if (Number(chainMember.signature_chains ?? 0) > 0) {
      rows.push([
        t("results.coverage.chainMemberSignature"),
        formatNumber(Number(chainMember.signature_chains ?? 0)),
      ]);
    }
    if (Number(chainMember.advisory_inquiries ?? 0) > 0) {
      rows.push([
        t("results.coverage.chainMemberInquiries"),
        formatNumber(Number(chainMember.advisory_inquiries ?? 0)),
      ]);
    }
    if (Number(chainMember.gated_out ?? 0) > 0) {
      rows.push([
        t("results.coverage.chainMemberGated"),
        formatNumber(Number(chainMember.gated_out ?? 0)),
      ]);
    }
    if (Number(chainMember.members_skipped_by_gate ?? 0) > 0) {
      rows.push([
        t("results.coverage.chainMemberSkippedGate"),
        formatNumber(Number(chainMember.members_skipped_by_gate ?? 0)),
      ]);
    }
    if (Number(chainMember.members_without_usable_ends ?? 0) > 0) {
      rows.push([
        t("results.coverage.chainMemberNoEnds"),
        formatNumber(Number(chainMember.members_without_usable_ends ?? 0)),
      ]);
    }
    if (Number(chainMember.members_lost_millimetre_qualification ?? 0) > 0) {
      rows.push([
        t("results.coverage.chainMemberUnitLost"),
        formatNumber(Number(chainMember.members_lost_millimetre_qualification ?? 0)),
      ]);
    }
    if (chainMemberScaleUnverified > 0) {
      rows.push([
        t("results.coverage.chainMemberScale"),
        formatNumber(chainMemberScaleUnverified),
      ]);
    }
  }
  const foundation = coverage.foundation_pad_coverage ?? {};
  if (Number(foundation.type_definitions ?? 0) > 0) {
    rows.push([
      t("results.coverage.foundationTypes"),
      formatNumber(Number(foundation.type_definitions ?? 0)),
    ]);
  }
  if (Number(foundation.occurrences ?? 0) > 0) {
    rows.push([
      t("results.coverage.foundationOccurrences"),
      formatNumber(Number(foundation.occurrences ?? 0)),
    ]);
  }
  if (Number(foundation.completed_checks ?? 0) > 0) {
    rows.push([
      t("results.coverage.foundationChecks"),
      formatNumber(Number(foundation.completed_checks ?? 0)),
    ]);
    rows.push([
      t("results.coverage.foundationConsistent"),
      formatNumber(Number(foundation.consistent ?? 0)),
    ]);
    if (Number(foundation.inconsistent ?? 0) > 0) {
      rows.push([
        t("results.coverage.foundationDifferent"),
        formatNumber(Number(foundation.inconsistent ?? 0)),
      ]);
    }
  }
  const foundationRefused = Object.values(foundation.refused_candidates ?? {}).reduce(
    (sum, value) => sum + Number(value ?? 0),
    0,
  );
  if (foundationRefused > 0) {
    rows.push([
      t("results.coverage.foundationRefused"),
      formatNumber(foundationRefused),
    ]);
  }
  const opening = coverage.opening_schedule_coverage ?? {};
  if (Number(opening.schedule_pages ?? 0) > 0) {
    rows.push([
      t("results.coverage.openingSchedules"),
      formatNumber(Number(opening.schedule_pages ?? 0)),
    ]);
  }
  if (Number(opening.types_defined ?? 0) > 0) {
    rows.push([
      t("results.coverage.openingTypesDefined"),
      formatNumber(Number(opening.types_defined ?? 0)),
    ]);
  }
  if (Number(opening.completed_checks ?? 0) > 0) {
    rows.push([
      t("results.coverage.openingChecks"),
      formatNumber(Number(opening.completed_checks ?? 0)),
    ]);
    rows.push([
      t("results.coverage.openingConsistent"),
      formatNumber(Number(opening.consistent ?? 0)),
    ]);
    if (Number(opening.inconsistent ?? 0) > 0) {
      rows.push([
        t("results.coverage.openingDifferent"),
        formatNumber(Number(opening.inconsistent ?? 0)),
      ]);
    }
  }
  if (Number(opening.excluded_pages ?? 0) > 0) {
    rows.push([
      t("results.coverage.openingExcluded"),
      formatNumber(Number(opening.excluded_pages ?? 0)),
    ]);
  }
  const property = coverage.opening_property_coverage ?? {};
  if (Number(property.observations ?? 0) > 0) {
    rows.push([
      t("results.coverage.openingPropertyObservations"),
      formatNumber(Number(property.observations ?? 0)),
    ]);
  }
  if (Number(property.completed_checks ?? 0) > 0) {
    rows.push([
      t("results.coverage.openingPropertyChecks"),
      formatNumber(Number(property.completed_checks ?? 0)),
    ]);
    rows.push([
      t("results.coverage.openingPropertyConsistent"),
      formatNumber(Number(property.consistent ?? 0)),
    ]);
    if (Number(property.inconsistent ?? 0) > 0) {
      rows.push([
        t("results.coverage.openingPropertyDifferent"),
        formatNumber(Number(property.inconsistent ?? 0)),
      ]);
    }
  }
  if (Number(property.incompatible_basis_pairs ?? 0) > 0) {
    rows.push([
      t("results.coverage.openingPropertyBasisRefusals"),
      formatNumber(Number(property.incompatible_basis_pairs ?? 0)),
    ]);
  }

  const completeStatus = status === "fully_analyzed" || status === "analyzed_with_findings" || status === "analyzed_with_no_reportable_findings";
  const limitationList =
    limitations.length > 0
      ? h(
          "details",
          { class: "stack" },
          h("summary", { text: t("results.coverage.limitations", { n: formatNumber(limitations.length) }) }),
          ...limitations.slice(0, 20).map((text) => h("div", { class: "hint", text: String(text) })),
        )
      : null;

  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "card-head" },
      h("h2", { text: t("results.coverage.title") }),
      h("div", { class: "spacer" }),
      h("span", { class: "hint", text: t("results.coverage.version", { v: String(coverage.coverage_version ?? "—") }) }),
    ),
    h(
      "div",
      { class: "card-body stack" },
      h(
        "div",
        { class: completeStatus ? "callout info" : "callout warning" },
        icon(completeStatus ? "info" : "alert", 16),
        h("span", { text: coverageStatusLabel(status) }),
      ),
      h("div", { class: "hint", text: t("results.coverage.zeroNotClean") }),
      h(
        "details",
        { class: "stack" },
        h("summary", { text: t("results.coverage.details") }),
        ...rows.map(([label, value]) => h("div", { class: "hint", text: `${label}: ${value}` })),
      ),
      chainMemberApplicable
        ? h("div", { class: "hint", text: t("results.coverage.chainMemberScope") })
        : null,
      chainMemberApplicable && chainMemberScaleUnverified > 0
        ? h("div", {
            class: "hint",
            text: t("results.coverage.chainMemberScaleNote", {
              n: formatNumber(chainMemberScaleUnverified),
            }),
          })
        : null,
      limitationList,
    ),
  );
}

/**
 * "Spyrja um yfirferðina" — grounded, local questions over one completed review.
 *
 * The assistant never calls a model: the Tauri command reads the same persisted
 * review contract as the rest of this page. Suggested chips come from the
 * engine's explicit intent contract. A stale/ambiguous drawing reference is
 * shown as a clarification, never silently replaced by an unrelated answer.
 */
function assistantSection(
  contract: NonNullable<typeof state.contract>,
): HTMLElement {
  const projectId = state.selectedProjectId ?? "";
  const memoryKey = `${projectId}:${contract.run.run_id}`;
  pruneDetachedRenderers(assistantRenderers);
  const initialContext = currentResultsContext();
  const initialContextKey = initialContext ? assistantContextKey(initialContext) : null;
  const existing = assistantMemory.get(memoryKey);
  const existingFresh = existing
    ? isAnswerFresh(existing, contract) &&
      isAnswerContextCurrent(existing, initialContextKey)
    : false;
  const hadStaleAnswer = Boolean(existing && !existingFresh);
  if (existing && !existingFresh) assistantMemory.delete(memoryKey);

  const answerHost = h("div", {
    class: "stack",
    attrs: { "aria-live": "polite" },
  });
  const chips = h("div", { class: "row wrap" });
  const contextHost = h("div", {
    class: "row",
    style: { gap: "6px", alignItems: "center" },
  });
  const input = h("input", {
    class: "input",
    attrs: {
      type: "text",
      placeholder: t("results.assistant.placeholder"),
      "aria-label": t("results.assistant.questionLabel"),
      autocomplete: "off",
    },
  });
  const askButton = h("button", {
    class: "btn primary",
    text: t("results.assistant.ask"),
    attrs: { type: "submit" },
  });
  const form = h("form", { class: "row", attrs: { role: "search" } }, input, askButton);
  const intro = h("div", {
    class: "hint",
    text: t("results.assistant.intro"),
  });
  const offline = h("div", { class: "hint" }, icon("info", 14), h("span", {
    text: t("results.assistant.offline"),
  }));

  let capabilityReady = false;
  let renderedContextKey = initialContextKey;
  const setBusy = (busy: boolean) => {
    askButton.disabled = busy || !capabilityReady;
    input.disabled = busy || !capabilityReady;
    askButton.textContent = busy
      ? t("results.assistant.thinking")
      : t("results.assistant.ask");
  };
  const showUnavailable = () => {
    capabilityReady = false;
    askButton.disabled = true;
    input.disabled = true;
    clear(answerHost);
    answerHost.appendChild(
      h(
        "div",
        { class: "callout warning" },
        icon("alert", 16),
        h("span", { text: t("results.assistant.unavailable") }),
      ),
    );
  };

  const renderContext = () => {
    clear(contextHost);
    const context = currentResultsContext();
    const nextContextKey = context ? assistantContextKey(context) : null;
    if (nextContextKey !== renderedContextKey) {
      renderedContextKey = nextContextKey;
      assistantMemory.delete(memoryKey);
      // The unavailable notice is a capability state, not a record-specific
      // answer: dropping it would remove the explanation (and change the page
      // height) while the engine is still unavailable. A real answer must not
      // survive a selection change, because it belongs to the previous record.
      if (!assistantInfoUnavailable) clear(answerHost);
    }
    if (!context) return;
    const label =
      context.kind === "finding"
        ? t("results.assistant.contextFinding", {
            id: formatNumber(Number(context.finding_id ?? 0)),
          })
        : t("results.assistant.contextComparison", {
            id: formatNumber(Number(context.comparison_id ?? 0)),
          });
    contextHost.appendChild(
      h("span", {
        class: "hint",
        text: t("results.assistant.context", { label }),
      }),
    );
    contextHost.appendChild(
      h("button", {
        class: "btn ghost sm",
        text: t("results.assistant.clearContext"),
        on: {
          click: () => {
            resultsContextDismissedKey = assistantContextKey(context);
            renderContext();
          },
        },
      }),
    );
  };
  syncAssistantContext = renderContext;

  const openFinding = (item: AssistantItem, answer: ReviewAssistantAnswer) => {
    const record = resolveFindingTarget(
      {
        kind: "finding",
        finding_kind: item.finding_kind,
        finding_id: item.finding_id,
      },
      answer,
      state.contract,
      state.selectedProjectId,
    );
    if (!record) {
      toast(t("results.assistant.evidenceUnavailable"), "error");
      return;
    }
    openFindingInReview(record.kind, record.finding_id);
  };

  const openComparison = (item: AssistantItem, answer: ReviewAssistantAnswer) => {
    const record = resolveComparisonTarget(
      { kind: "comparison", comparison_id: item.comparison_id },
      answer,
      state.contract,
      state.selectedProjectId,
    );
    if (!record) {
      toast(t("results.assistant.evidenceUnavailable"), "error");
      return;
    }
    openComparisonDetail(record);
  };

  const itemRow = (
    item: AssistantItem,
    answer: ReviewAssistantAnswer,
  ): HTMLElement => {
    if (item.kind === "finding") {
      const stale = item.machine_stale === true;
      return h(
        "div",
        { class: "row", style: { alignItems: "flex-start" } },
        h(
          "div",
          { class: "stack", style: { flex: "1", gap: "4px" } },
          h(
            "div",
            { class: "row wrap" },
            h("strong", { text: `#${formatNumber(Number(item.finding_id ?? 0))}` }),
            // `title` is the requested-language rendering (EV-15B-4c); an engine
            // without it only has the Icelandic `title_is`.
            h("span", { text: item.title || item.title_is || "" }),
            reviewStatusBadge(item.review_status),
            stale ? badge(t("results.assistant.stale"), "plain") : null,
          ),
          h("div", {
            class: "hint",
            text: (item.drawings ?? []).join(", "),
          }),
        ),
        h("button", {
          class: "btn sm",
          text: t("results.assistant.openFinding"),
          on: { click: () => openFinding(item, answer) },
        }),
      );
    }
    if (item.kind === "comparison") {
      const unit = item.unit ? ` ${item.unit}` : "";
      const state = item.comparison_state
        ? comparisonStateLabel(item.comparison_state)
        : "";
      return h(
        "div",
        { class: "row", style: { alignItems: "flex-start" } },
        h(
          "div",
          { class: "stack", style: { flex: "1", gap: "4px" } },
          h(
            "div",
            { class: "row wrap" },
            h("strong", {
              text:
                item.element_identifier ||
                item.source_identifier ||
                t("results.assistant.itemComparison"),
            }),
            h("span", {
              text: item.property_name ? propertyLabel(item.property_name) : "",
            }),
            state ? badge(state, "plain") : null,
            item.machine_stale ? badge(t("results.assistant.stale"), "plain") : null,
          ),
          h("div", {
            class: "hint",
            text: `${item.source_value ?? "?"}${unit} → ${item.target_value ?? "?"}${unit} · ${
              item.source_drawing ?? "?"
            } / ${item.target_drawing ?? "?"}`,
          }),
        ),
        h("button", {
          class: "btn sm",
          text: t("results.assistant.openComparison"),
          on: { click: () => openComparison(item, answer) },
        }),
      );
    }
    if (item.kind === "drawing") {
      return h(
        "div",
        { class: "row wrap" },
        h("strong", { text: item.drawing_identifier || t("results.assistant.itemDrawing") }),
        h("span", {
          class: "hint",
          text: `${formatNumber(Number(item.finding_count ?? 0))} · ${formatNumber(
            Number(item.unreviewed ?? 0),
          )} ${t("results.assistant.statusUnreviewed")}`,
        }),
      );
    }
    if (item.kind === "coverage") {
      const rows: Array<[string, string]> = [];
      const push = (label: string, value: unknown) => {
        if (value === undefined || value === null) return;
        const text =
          typeof value === "string"
            ? value
            : formatNumber(Number(value));
        rows.push([label, text]);
      };
      if (item.pages_evaluated !== undefined && item.pages_total !== undefined) {
        // A legacy run whose pass-scoped coverage was never recorded must not
        // report a fabricated "0 / N" in the answer details either.
        const answerTotal = Number(item.pages_total);
        const answerEvaluated = Number(item.pages_evaluated);
        if (
          answerTotal > 0 &&
          answerEvaluated === 0 &&
          String(item.coverage_status ?? "") === "not_evaluated"
        ) {
          push(
            t("results.coverage.pages"),
            t("results.coverage.pagesNotEvaluated", {
              total: formatNumber(answerTotal),
            }),
          );
        } else {
          push(
            t("results.coverage.pages"),
            `${formatNumber(answerEvaluated)} / ${formatNumber(answerTotal)}`,
          );
        }
      }
      push(t("results.coverage.ocrAnnotations"), item.ocr_annotations);
      push(
        t("results.coverage.ocrCorroborated"),
        item.ocr_geometry_corroborated ?? item.geometry_corroborated,
      );
      push(
        t("results.assistant.ocrAdmitted"),
        item.ocr_comparison_admitted ?? item.comparison_admitted,
      );
      push(t("results.assistant.openQuestions"), item.open_questions);
      push(t("results.assistant.pairsConsidered"), item.pairs_considered);
      push(t("results.assistant.pairsAdmitted"), item.pairs_admitted);
      push(t("results.assistant.pairsRefused"), item.pairs_refused);
      push(t("results.assistant.ocrRequired"), item.required_pages);
      push(t("results.assistant.ocrCompleted"), item.completed_pages);
      push(t("results.assistant.ocrRegions"), item.regions_total);
      push(t("results.assistant.ocrAnnotationsShort"), item.annotations_total);
      push(
        t("results.assistant.ocrCorroboratedShort"),
        item.geometry_corroborated,
      );
      push(t("results.assistant.ocrAdmittedShort"), item.comparison_admitted);
      push(t("results.assistant.vlmAdmitted"), item.engineering_admitted);
      push(t("results.assistant.vlmComparisons"), item.comparisons_created);
      push(t("results.assistant.vlmFindings"), item.findings_created);
      if (item.vlm_status) {
        rows.unshift([
          t("results.assistant.vlmStatus"),
          vlmStatusLabel(String(item.vlm_status)),
        ]);
      }
      const coverageStatus = item.coverage_status ?? item.status;
      if (coverageStatus) {
        rows.unshift([
          t("results.assistant.itemCoverage"),
          coverageStatusLabel(String(coverageStatus)),
        ]);
      }
      return h(
        "div",
        { class: "stack", style: { gap: "2px" } },
        ...rows.map(([label, value]) =>
          h("div", { class: "hint", text: `${label}: ${value}` }),
        ),
      );
    }
    // Compact count summary (overview / comparison count).
    const metrics: Array<[string, unknown]> = [
      [t("results.assistant.findingsCurrent"), item.findings_current],
      [
        t("results.assistant.comparisonsCurrent"),
        item.comparisons_current ?? item.current,
      ],
      [t("results.assistant.equal"), item.equal],
      [t("results.assistant.different"), item.different],
      [t("results.assistant.notComparable"), item.not_comparable],
      [t("results.assistant.unresolved"), item.unresolved],
      [t("results.assistant.incomplete"), item.incomplete],
      [t("results.assistant.unknown"), item.unknown],
      [t("results.assistant.revisionChange"), item.revision_change],
    ];
    return h(
      "div",
      { class: "row wrap" },
      ...metrics
        .filter(([, value]) => value !== undefined && value !== null)
        .map(([label, value]) =>
          h("span", {
            class: "hint",
            text: `${label}: ${formatNumber(Number(value))}`,
          }),
        ),
    );
  };

  const renderAnswer = (answer: ReviewAssistantAnswer) => {
    clear(answerHost);
    // `warnings` / `answer` are in the language the question was asked in (EV-15B-4); the
    // `*_is` fields stay Icelandic and are the fallback for an older engine.
    for (const warning of answer.warnings ?? answer.warnings_is ?? []) {
      answerHost.appendChild(
        h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: warning })),
      );
    }
    if (answer.status === "unsupported") {
      answerHost.appendChild(
        h(
          "div",
          { class: "callout warning" },
          icon("alert", 16),
          h("span", { text: t("results.assistant.statusUnsupported") }),
        ),
      );
    } else if (answer.status === "clarification_required") {
      answerHost.appendChild(
        h(
          "div",
          { class: "callout warning" },
          icon("alert", 16),
          h("span", { text: t("results.assistant.statusClarification") }),
        ),
      );
    } else if (answer.status === "not_found") {
      answerHost.appendChild(
        h(
          "div",
          { class: "callout warning" },
          icon("alert", 16),
          h("span", { text: t("results.assistant.statusNotFound") }),
        ),
      );
    }

    answerHost.appendChild(
      h(
        "div",
        { class: "callout info" },
        icon("info", 16),
        h("div", { class: "stack", style: { gap: "4px" } },
          h("strong", { text: t("results.assistant.answerLabel") }),
          h("span", { text: answer.answer || answer.answer_is }),
        ),
      ),
    );

    const candidates = answer.clarification?.candidates ?? [];
    // The engine understands both languages; in English the box shows the English question.
    const candidateQuestions = engineList(
      answer.clarification?.questions,
      answer.clarification?.questions_en,
    );
    if (candidates.length) {
      answerHost.appendChild(
        h(
          "div",
          { class: "stack", style: { gap: "6px" } },
          h("div", { class: "hint", text: t("results.assistant.candidates") }),
          h(
            "div",
            { class: "row wrap" },
            ...candidates.map((candidate, index) =>
              h("button", {
                class: "btn sm",
                text: candidate,
                on: {
                  click: () => {
                    const question =
                      candidateQuestions[index] ??
                      (answer.clarification?.kind === "drawing_identifier"
                        ? t("assistant.question.drawing", { candidate })
                        : t("assistant.question.identifier", { candidate }));
                    input.value = question;
                    void ask(question);
                  },
                },
              }),
            ),
          ),
        ),
      );
    }

    if (answer.items.length) {
      const list = h("div", { class: "stack", style: { gap: "8px" } });
      answer.items.slice(0, 50).forEach((item) => list.appendChild(itemRow(item, answer)));
      answerHost.appendChild(list);
      if (answer.items.length > 50) {
        answerHost.appendChild(
          h("div", {
            class: "hint",
            text: t("results.assistant.truncated", { n: formatNumber(50) }),
          }),
        );
      }
    }

    const technical = Array.isArray(answer.data_layer?.technical_limitations)
      ? (answer.data_layer.technical_limitations as unknown[]).map(String).filter(Boolean)
      : [];
    if (technical.length) {
      answerHost.appendChild(
        h(
          "details",
          { class: "stack" },
          h("summary", {
            text: t("results.assistant.technical", { n: formatNumber(technical.length) }),
          }),
          ...technical.slice(0, 20).map((text) => h("div", { class: "hint", text })),
        ),
      );
    }
  };

  // A contract/poll rebuild may replace this section while a request is in
  // flight. The newest section registers here, so the response is rendered into
  // the visible DOM instead of a detached one.
  assistantRenderers.set(memoryKey, { host: answerHost, render: renderAnswer });

  const ask = async (question: string) => {
    const value = question.trim();
    if (!value || !projectId) return;
    const context = currentResultsContext();
    const selectedContextKey = context ? assistantContextKey(context) : null;
    const fingerprint = assistantFingerprint(state.contract ?? contract);
    const cacheKey = `${fingerprint}\u0000${selectedContextKey ?? "no-context"}\u0000${value.toLocaleLowerCase("is")}`;
    const cached = assistantAnswerCache.get(cacheKey);
    if (cached) {
      assistantMemory.set(memoryKey, {
        question: value,
        answer: cached,
        fingerprint,
        contextKey: selectedContextKey,
      });
      const active = assistantRenderers.get(memoryKey);
      if (active?.host.isConnected) active.render(cached);
      else renderAnswer(cached);
      return;
    }
    const ticket = (assistantRequestSeq.get(memoryKey) ?? 0) + 1;
    assistantRequestSeq.set(memoryKey, ticket);
    setBusy(true);
    clear(answerHost);
    answerHost.appendChild(
      h("div", { class: "row" }, h("span", { class: "spinner" }), h("span", {
        class: "hint",
        text: t("results.assistant.thinking"),
      })),
    );
    try {
      const answer = await api.askReview(projectId, value, context ?? undefined);
      if (ticket !== (assistantRequestSeq.get(memoryKey) ?? 0)) return;
      if (state.selectedProjectId !== projectId) return;
      if (state.contract?.run.run_id !== contract.run.run_id) return;
      const activeContext = currentResultsContext();
      const activeContextKey = activeContext ? assistantContextKey(activeContext) : null;
      if (activeContextKey !== selectedContextKey) return;
      assistantMemory.set(memoryKey, {
        question: value,
        answer,
        fingerprint,
        contextKey: selectedContextKey,
      });
      assistantAnswerCache.set(cacheKey, answer);
      while (assistantAnswerCache.size > ASSISTANT_ANSWER_CACHE_LIMIT) {
        const oldest = assistantAnswerCache.keys().next().value;
        if (!oldest) break;
        assistantAnswerCache.delete(oldest);
      }
      while (assistantMemory.size > ASSISTANT_MEMORY_LIMIT) {
        const oldest = assistantMemory.keys().next().value;
        if (!oldest) break;
        assistantMemory.delete(oldest);
        assistantRenderers.delete(oldest);
      }
      const active = assistantRenderers.get(memoryKey);
      if (active?.host.isConnected) active.render(answer);
      else renderAnswer(answer);
    } catch (err) {
      if (ticket !== (assistantRequestSeq.get(memoryKey) ?? 0)) return;
      clear(answerHost);
      answerHost.appendChild(
        h(
          "div",
          { class: "callout danger" },
          icon("alert", 16),
          h("span", {
            text: t("results.assistant.failed", { msg: errorMessage(err) }),
          }),
        ),
      );
    } finally {
      if (ticket === (assistantRequestSeq.get(memoryKey) ?? 0)) setBusy(false);
    }
  };

  const renderChips = (examples: Array<{ id: string; question: string }>) => {
    clear(chips);
    const supported = new Set(examples.map((item) => item.id));
    for (const example of assistantChips(supported, examples)) {
      chips.appendChild(
        h("button", {
          class: "btn ghost sm",
          text: example.label,
          title: t("results.assistant.suggestionLabel"),
          on: {
            click: () => {
              input.value = example.question;
              void ask(example.question);
            },
          },
        }),
      );
    }
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    void ask(input.value);
  });

  // Suggested questions come from the engine's explicit contract so the UI does
  // not advertise an intent the retrieval layer does not support. The probe is
  // cached at module scope; a failed probe disables the form instead of leaving
  // a control that fails on every question.
  if (assistantInfoUnavailable) {
    showUnavailable();
  } else {
    void loadAssistantInfo()
      .then((info: AssistantInfo) => {
        if (state.selectedProjectId !== projectId) return;
        if (!chips.isConnected) return;
        capabilityReady = true;
        setBusy(false);
        renderChips(info.intents?.length ? info.intents : info.examples);
      })
      .catch(() => {
        if (!chips.isConnected) return;
        showUnavailable();
      });
  }

  if (existing && existingFresh) {
    input.value = existing.question;
    renderAnswer(existing.answer);
  } else if (hadStaleAnswer) {
    answerHost.appendChild(
      h(
        "div",
        { class: "callout warning" },
        icon("alert", 16),
        h("span", { text: t("results.assistant.staleAnswer") }),
      ),
    );
  }

  renderContext();

  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "card-head" },
      h("h2", { text: t("results.assistant.title") }),
      h("div", { class: "spacer" }),
      contextHost,
      offline,
    ),
    h(
      "div",
      { class: "card-body stack" },
      intro,
      chips,
      form,
      answerHost,
    ),
  );
}

/**
 * Direct entry into the undecided queue.
 *
 * Navigation only: it opens the first finding with no recorded human decision.
 * A stale/historical finding is no longer current reviewable work and is not
 * counted or opened here; `open` is a recorded decision and is not undecided.
 */
function startReviewSection(
  contract: NonNullable<typeof state.contract>,
): HTMLElement | null {
  const current = contract.findings.filter((f) => !f.machine_stale);
  const undecided = current.filter(isUndecided);
  if (undecided.length === 0) return null;
  const first = nextUndecidedFinding(current, null);
  if (!first) return null;
  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "card-head" },
      h("h2", { text: t("results.startReview.title") }),
      h("div", { class: "spacer" }),
      h("span", {
        class: "hint",
        text: t("results.startReview.count", { n: formatNumber(undecided.length) }),
      }),
    ),
    h(
      "div",
      { class: "card-body" },
      h("button", {
        class: "btn primary",
        text: t("results.startReview.button"),
        on: { click: () => openFindingInReview(first.kind, first.finding_id) },
      }),
    ),
  );
}

function summarySection(contract: NonNullable<typeof state.contract>): HTMLElement {
  const reviewStatus = contractExecutionStatus(contract);
  const stats = findingStats(contract.findings);
  const run = state.runStatus;
  const pages = (run?.page_states ?? {}) as Record<string, number>;
  const totalPages = Number(run?.total_pages ?? contract.run.total_pages ?? 0);
  const coverage = contract.analysis_coverage;
  // Reading coverage is authoritative from the engine's analysis_coverage
  // projection, not from "extracted + alternative_required". An
  // alternative_required page was not read and must never be counted as covered.
  const coverageText =
    coverage && Number(coverage.pages_total ?? 0) > 0
      ? coveragePageSummary(coverage)
      : run && totalPages > 0
        ? t("results.covered", { done: formatNumber(Number(pages.extracted ?? 0)), total: formatNumber(totalPages) })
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
      h("div", { style: { marginTop: "4px" } }, runStatusBadge(reviewStatus)),
      h("div", { class: "hint", style: { marginTop: "6px" }, text: coverageText }),
    ),
  );

  const providerVisualCount = Number(contract.counts.provider_visual_findings ?? 0);
  const notes = contract.findings.some((f) => f.kind === "visual_finding")
    ? h(
        "div",
        { class: "callout info" },
        icon("info", 16),
        h("span", {
          text: t(
            providerVisualCount > 0
              ? "results.trustNote.provider"
              : "results.trustNote",
          ),
        }),
      )
    : null;

  const incomplete = reviewStatus !== "completed" && reviewStatus !== "failed"
    ? h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: t("results.coverageNotComplete") }))
    : null;

  // The run's explicit analysis mode. A V2 engineering run whose coverage is
  // partial must never be presented as a completed engineering review, and a
  // failed execution must not be softened into a coverage-only warning.
  const mode = contract.analysis_mode;
  const v2 = mode?.v2 ?? null;
  const modeNoteText =
    reviewStatus === "failed"
      ? t("results.mode.v2.failed")
      : reviewStatus === "stopped"
        ? t("results.mode.v2.stopped")
        : reviewStatus === "interrupted"
          ? t("results.mode.v2.interrupted")
          : reviewStatus === "paused"
            ? t("results.mode.v2.paused")
            : reviewStatus === "running"
              ? t("results.mode.v2.running")
              : v2?.engineering_complete
                ? t("results.mode.v2.complete")
                : t("results.mode.v2.partial", {
                    n: formatNumber(v2?.unresolved_mandatory ?? 0),
                  });
  const modeNoteTone = reviewStatus === "completed" ? "info" : "warning";
  const modeNote =
    mode?.recorded && mode.mode !== "v1" && v2
      ? h(
          "div",
          { class: `callout ${modeNoteTone}` },
          icon(modeNoteTone === "info" ? "info" : "alert", 16),
          h("span", { text: modeNoteText }),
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

  // Distinguish the four engineering meanings a technician must not confuse:
  // local processing completed, optional AI not used, a genuine unsupported
  // local comparison, and an actual processing failure. This is presentation
  // only; the coverage/accounting values are unchanged.
  const reconciliation = contract.inventory?.reconciliation;
  const disposition = reconciliation?.work_disposition ?? {};
  const processingComplete = Boolean(reconciliation?.processing_complete);
  const actualFailures =
    Number(disposition.terminal_task_failures ?? 0) +
    Number(disposition.failed_input_occurrences ?? 0);
  const v2Completed =
    Boolean(v2) && String(v2?.execution_status ?? "") === "completed";
  const providerUsed =
    Boolean(v2?.provider_live) || Number(v2?.live_requests ?? 0) > 0;
  const optionalAiNotUsed =
    v2Completed && !providerUsed && !v2?.provider_fixture;
  const openOrigins = new Set(
    (v2?.open_questions ?? [])
      .map((question) => String(question.origin ?? ""))
      .filter(Boolean),
  );
  const nativeOnlyGap =
    openOrigins.size > 0 &&
    Array.from(openOrigins).every(
      (origin) => origin === "dimensions_not_comparable",
    );
  const localOnlyNote =
    optionalAiNotUsed && processingComplete && actualFailures === 0
      ? h(
          "div",
          { class: "callout info" },
          icon("info", 16),
          h("span", { text: t("results.mode.v2.localOnly") }),
        )
      : null;
  // A limitation explanation, not a second error banner. The headline above
  // already states the incomplete status; this sentence adds the cause once.
  const nativeGapNote =
    optionalAiNotUsed && nativeOnlyGap
      ? h("div", { class: "hint", style: { marginTop: "-4px" }, text: t("results.mode.v2.nativeGap") })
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
        h("span", {
          class: "hint",
          text: `${t("results.sum.phase3")}: ${formatNumber(contract.counts.phase3)} · ${t(
            providerVisualCount > 0
              ? "results.sum.visual.provider"
              : "results.sum.visual",
          )}: ${formatNumber(contract.counts.visual)}`,
        }),
      ),
      h("div", { class: "card-body" }, grid),
    ),
    notes,
    modeNote,
    fixtureNote,
    localOnlyNote,
    nativeGapNote,
    coverageSection(contract.analysis_coverage),
    incomplete,
  );
}

/**
 * Offline Core 2 input/page/engineering reconciliation.
 *
 * Processing accountability and engineering comprehension are deliberately
 * separate: an accountable but unreadable/limited page is shown as such, never
 * as a completed engineering result.
 */
function reconciliationSection(
  contract: NonNullable<typeof state.contract>,
): HTMLElement | null {
  const rec = contract.inventory?.reconciliation;
  if (!rec) return null;
  const stat = (label: string, value: string) =>
    h(
      "div",
      { class: "stat" },
      h("div", { class: "label", text: label }),
      h("div", { class: "value small", text: value }),
    );
  const statusText = (complete: boolean | undefined, pending: number | undefined) =>
    pending
      ? t("results.reconciliation.pending")
      : complete
        ? t("results.reconciliation.complete")
        : t("results.reconciliation.notStarted");
  const limitations = Array.isArray(rec.limitations) ? rec.limitations : [];
  const disposition = rec.work_disposition ?? {};
  const v2State = String(rec.v2?.status ?? "").toLowerCase();
  const v2Text = (() => {
    if (v2State === "failed" || v2State === "error") {
      return t("results.reconciliation.failed");
    }
    if (v2State === "stopped" || v2State === "cancelled") {
      return t("results.reconciliation.stopped");
    }
    if (v2State === "paused" || v2State === "pausing") {
      return t("results.reconciliation.pending");
    }
    if (v2State === "running") {
      return t("results.reconciliation.running");
    }
    if (v2State === "insufficient") {
      return t("results.reconciliation.insufficient");
    }
    if (v2State === "completed" && !rec.v2_complete) {
      return t("results.reconciliation.partial");
    }
    return statusText(rec.v2_complete, rec.v2?.pending_tasks);
  })();
  const v1Detail = rec.v1 as Record<string, unknown> | undefined;
  const v1Started =
    String(v1Detail?.detection_status ?? "") === "completed" ||
    Number((rec.page_states as Record<string, unknown> | undefined)?.extracted ?? 0) > 0;
  const v1Text = rec.v1_complete
    ? t("results.reconciliation.complete")
    : rec.pending_inputs
      ? t("results.reconciliation.pending")
      : v1Started
        ? t("results.reconciliation.partial")
        : t("results.reconciliation.notStarted");
  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "card-head" },
      h("h2", { text: t("results.reconciliation.title") }),
      h("span", { class: "hint", text: String(rec.version ?? "") }),
    ),
    h(
      "div",
      { class: "card-body stack" },
      h("div", {
        class: "hint",
        text: t("results.reconciliation.summary", {
          selected: formatNumber(rec.selected_occurrences ?? 0),
          pages: formatNumber(rec.registered_pages ?? 0),
          outstanding: formatNumber(rec.outstanding_work ?? 0),
        }),
      }),
      !rec.authoritative
        ? h(
            "div",
            { class: "callout info" },
            icon("info", 16),
            h("span", { text: t("results.reconciliation.legacy") }),
          )
        : null,
      h(
        "div",
        { class: "grid cols-2" },
        stat(t("results.reconciliation.selected"), formatNumber(rec.selected_occurrences ?? 0)),
        stat(t("results.reconciliation.pdfs"), formatNumber(rec.pdf_occurrences ?? 0)),
        stat(t("results.reconciliation.unsupported"), formatNumber(rec.unsupported_inputs ?? 0)),
        stat(t("results.reconciliation.corrupt"), formatNumber(rec.corrupted_unreadable_inputs ?? 0)),
        stat(t("results.reconciliation.duplicates"), formatNumber(rec.duplicate_content_inputs ?? 0)),
        stat(t("results.reconciliation.discoveredPages"), formatNumber(rec.discovered_pdf_pages ?? 0)),
        stat(t("results.reconciliation.registeredPages"), formatNumber(rec.registered_pages ?? 0)),
        stat(t("results.reconciliation.uniquePages"), formatNumber(rec.unique_evidence_pages ?? 0)),
        stat(t("results.reconciliation.nativePages"), formatNumber(rec.pages_analyzed_natively ?? 0)),
        stat(t("results.reconciliation.ocrRequired"), formatNumber(rec.pages_requiring_ocr ?? 0)),
        stat(t("results.reconciliation.ocrCompleted"), formatNumber(rec.pages_ocr_completed ?? 0)),
        stat(t("results.reconciliation.limited"), formatNumber(rec.pages_limited_or_unreadable ?? 0)),
        stat(
          t("results.reconciliation.limitationEvents"),
          formatNumber(rec.individual_limitation_events ?? 0),
        ),
        stat(t("results.reconciliation.outstanding"), formatNumber(rec.outstanding_work ?? 0)),
        stat(
          t("results.reconciliation.processing"),
          statusText(rec.processing_complete, rec.pending_inputs),
        ),
        stat(t("results.reconciliation.v1"), v1Text),
        stat(
          t("results.reconciliation.v2"),
          contract.analysis_mode?.mode === "v2_engineering"
            ? v2Text
            : t("results.reconciliation.v2NotRun"),
        ),
      ),
      h(
        "div",
        { class: "grid cols-2" },
        stat(
          t("results.reconciliation.runnablePending"),
          formatNumber(disposition.runnable_pending_tasks ?? 0),
        ),
        stat(
          t("results.reconciliation.activeTasks"),
          formatNumber(disposition.active_tasks ?? 0),
        ),
        stat(
          t("results.reconciliation.terminalFailures"),
          formatNumber(disposition.terminal_task_failures ?? 0),
        ),
        stat(
          t("results.reconciliation.failedInputs"),
          formatNumber(disposition.failed_input_occurrences ?? 0),
        ),
        stat(
          t("results.reconciliation.mandatoryQuestions"),
          formatNumber(disposition.mandatory_open_questions ?? 0),
        ),
        stat(
          t("results.reconciliation.advisoryQuestions"),
          formatNumber(disposition.advisory_open_questions ?? 0),
        ),
        stat(
          t("results.reconciliation.uncertainExternal"),
          formatNumber(disposition.uncertain_external_requests ?? 0),
        ),
      ),
      limitations.length
        ? h(
            "details",
            {},
            h("summary", {
              text: t("results.reconciliation.limitations", { n: formatNumber(limitations.length) }),
            }),
            ...limitations.map((item) => h("div", { class: "hint", text: String(item) })),
          )
        : null,
    ),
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

  const roleByPath = new Map(
    (inv.document_roles ?? []).map((role) => [role.rel_path, role]),
  );
  const roleSummary = inv.document_role_summary ?? {};
  const compiledRoleCount = Number(roleSummary.compiled_or_repeated_candidate ?? 0);
  const list = h("div", { class: "inventory-list" });
  for (const file of files) list.appendChild(inventoryRow(file, roleByPath));

  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "card-head" },
      h("h2", { text: t("results.inventory.title") }),
        compiledRoleCount > 0
          ? h("p", {
              class: "hint",
              text: t("results.inventory.documentRoles", {
                individual: formatNumber(Number(roleSummary.individual_drawing ?? 0)),
                compiled: formatNumber(compiledRoleCount),
              }),
            })
          : null,
      h("div", { class: "spacer" }),
      h("span", { class: "hint", text: summary }),
    ),
    h("div", { class: "card-body stack" }, incomplete, list),
  );
}

function inventoryStatusLabel(status: string | null | undefined): string {
  if (!status) return t("common.unknown");
  const key = `results.inventory.status.${status}`;
  const label = t(key);
  return label === key ? t("common.unknown") : label;
}

function inventoryRow(
  file: RunInventoryFile,
  roles: Map<string, DocumentRole> = new Map(),
): HTMLElement {
  const role = roles.get(file.rel_path);
  const label = file.drawing_identifier || stripPdfExtension(file.rel_path);
  // A file whose page(s) carry no native text is extracted but still needs an
  // alternative (visual) read; it must never be shown as fully processed.
  const successful =
    (file.disposition ?? file.status) === "processed" && !file.needs_alternative;
  const statusClass = successful ? "inventory-status ok" : "inventory-status warn";
  const statusText = file.kind === "unsupported"
    ? t("results.inventory.kindUnsupported")
    : file.content_duplicate_of_input_id
      ? t("results.inventory.duplicate")
      : file.needs_alternative
        ? t("results.inventory.needsAlternative")
        : inventoryStatusLabel(file.disposition ?? file.status);
  const error =
    file.reason && !successful
      ? h("span", { class: "hint", text: t("results.inventory.error", { error: file.reason }) })
      : null;
  return h(
    "div",
    { class: "inventory-row" },
    h(
      "div",
      { class: "inventory-main" },
      h("span", { class: "inventory-name", text: label }),
      role && role.role !== "individual_drawing"
        ? h("span", {
            class: "badge sev-inquiry",
            title: t("results.inventory.roleHelp"),
            text: t(`results.inventory.role.${role.role}`),
          })
        : null,
      h("span", { class: "hint", text: file.rel_path }),
    ),
    h("span", {
      class: statusClass,
      text: statusText,
    }),
    h("span", {
      class: "hint",
      text: file.kind === "unsupported"
        ? t("results.inventory.pagesSuffix", { n: 0 })
        : t("results.inventory.pagesSuffix", {
            n: formatNumber(file.pages_registered ?? file.page_count),
          }),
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

function findingsSection(
  all: Finding[],
  groups: FindingIssueGroup[] = [],
): {
  element: HTMLElement;
  refresh: () => void;
  syncSelection: () => void;
} {
  const initial = state.filters;
  let groupedView = groups.length > 0 && groups.length < all.length;
  const toggle = h("button", {
    class: "btn ghost sm",
    attrs: { type: "button" },
    on: {
      click: () => {
        groupedView = !groupedView;
        refresh();
      },
    },
  });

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

  // Update the highlight only. No row, filter control or page node is replaced,
  // so the container's scroll position is untouched.
  const syncSelection = () => {
    const currentKey = state.selection.findingKey;
    for (const row of body.querySelectorAll<HTMLElement>("tr[data-finding-key]")) {
      row.classList.toggle("selected", row.dataset.findingKey === currentKey);
    }
  };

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
    const grouped = groups
      .map((group) => ({
        group,
        members: all.filter((item) => item.issue_key === group.issue_key),
      }))
      .map((entry) => ({
        group: entry.group,
        members: applyFilters(entry.members, current),
      }))
      .filter((entry) => entry.members.length > 0);
    clear(body);
    toggle.textContent = groupedView
      ? t("results.issues.showOccurrences", { n: formatNumber(filtered.length) })
      : t("results.issues.showIssues", { n: formatNumber(groups.length) });
    if (all.length === 0) {
      body.appendChild(emptyState("results", t("results.empty.title"), t("results.empty.body")));
    } else if (filtered.length === 0) {
      body.appendChild(emptyState("search", t("results.emptyFiltered.title"), t("results.emptyFiltered.body")));
    } else if (groupedView && grouped.length > 0) {
      body.appendChild(issueGroupsPanel(grouped));
    } else {
      body.appendChild(findingsTable(filtered));
    }
    syncSelection();
    if (groupedView && grouped.length > 0) {
      const pending = filtered.filter(
        (finding) =>
          finding.review_status === "unreviewed" ||
          finding.review_status === "deferred",
      ).length;
      countHint.textContent =
        t("results.issues.summary", {
          groups: formatNumber(grouped.length),
          occurrences: formatNumber(filtered.length),
        }) +
        (pending > 0
          ? ` · ${t("results.issues.pending", { n: formatNumber(pending) })}`
          : "");
    } else {
      countHint.textContent = t("results.findingsFiltered", {
        shown: formatNumber(filtered.length),
        total: formatNumber(all.length),
      });
    }
  };
  refresh();

  // EV-15B-5: in English, say once how many findings still show Icelandic text because
  // no English text was stored when they were analysed (the contract's own counts).
  const fallback = englishFallbackSummary(state.contract?.english_text);
  const fallbackNotice = fallback
    ? h(
        "div",
        { class: "callout info", style: { margin: "8px 12px" } },
        icon("info", 16),
        h("span", {
          text:
            fallback.missing >= fallback.total
              ? t("results.englishFallbackAll")
              : t("results.englishFallback", {
                  missing: formatNumber(fallback.missing),
                  total: formatNumber(fallback.total),
                }),
        }),
      )
    : null;

  return {
    element: h(
      "div",
      { class: "card", id: "findings-section" },
      h(
        "div",
        { class: "card-head" },
        h("h2", { text: t("results.findings") }),
        h("div", { class: "spacer" }),
        countHint,
        groups.length > 0 ? toggle : null,
      ),
      fallbackNotice,
      filterBar,
      body,
    ),
    refresh,
    syncSelection,
  };
}

function severityBadgeClass(severity: string): string {
  return severity === "critical"
    ? "sev-critical"
    : severity === "warning"
      ? "sev-warning"
      : "sev-inquiry";
}

function reviewStateLabel(value: string): string {
  if (!value || value === "mixed") return t("results.issues.mixed");
  return vocab("reviewStatus", value);
}

function issueClassLabel(value: string): string {
  return t(`results.issues.class.${value || "documentary"}`);
}

function issueGroupsPanel(
  entries: Array<{ group: FindingIssueGroup; members: Finding[] }>,
): HTMLElement {
  const wrapper = h("div", { class: "issue-groups" });
  for (const { group, members } of entries) {
    const statusCounts: Record<string, number> = {};
    for (const member of members) {
      const status = member.review_status || "unreviewed";
      statusCounts[status] = (statusCounts[status] ?? 0) + 1;
    }
    const liveReviewState =
      Object.keys(statusCounts).length === 1
        ? Object.keys(statusCounts)[0]
        : "mixed";
    const staleCount = members.filter((member) => member.machine_stale).length;
    const body = h("div", { class: "issue-group-body" });
    let rendered = 0;
    let opened = false;
    const renderMore = () => {
      const slice = members.slice(rendered, rendered + 25);
      if (slice.length === 0) return;
      const table = h(
        "table",
        { class: "table compact issue-members" },
        h(
          "thead",
          {},
          h(
            "tr",
            {},
            h("th", { text: t("results.table.id") }),
            h("th", { text: t("results.table.source") }),
            h("th", { text: t("results.table.target") }),
            h("th", { text: t("results.table.status") }),
          ),
        ),
        h(
          "tbody",
          {},
          ...slice.map((finding) => {
            const source =
              sourceDrawings(finding).join("; ") ||
              finding.evidence.source?.pdf?.rel_path ||
              "–";
            const target =
              targetReferenceLabel(finding) ||
              finding.evidence.target?.drawing_identifier ||
              "–";
            return h(
              "tr",
              {
                dataset: { findingKey: findingKey(finding.kind, finding.finding_id) },
                on: {
                  click: () => openFindingInReview(finding.kind, finding.finding_id),
                },
                title: t("results.openInReview"),
              },
              h(
                "td",
                {},
                h("span", { class: "cell-id", text: `#${finding.finding_id}` }),
                finding.rule_id
                  ? h("div", { class: "cell-sub", text: finding.rule_id })
                  : null,
              ),
              h("td", {}, h("div", { class: "cell-title", text: stripPdfExtension(source) })),
              h("td", {}, h("div", { class: "cell-sub", text: stripPdfExtension(target) })),
              h(
                "td",
                {},
                h("span", { class: "cell-sub", text: reviewStateLabel(finding.review_status) }),
                finding.machine_stale
                  ? h("span", {
                      class: "badge sev-warning",
                      title: t("results.review.staleHelp"),
                      text: t("results.review.stale"),
                    })
                  : null,
              ),
            );
          }),
        ),
      );
      body.insertBefore(table, moreButton);
      rendered += slice.length;
      if (rendered >= members.length) moreButton.remove();
      else moreButton.textContent = t("results.issues.showMore", {
        n: formatNumber(members.length - rendered),
      });
    };
    const moreButton = h("button", {
      class: "btn ghost sm",
      attrs: { type: "button" },
      text: t("results.issues.showMore", { n: formatNumber(members.length) }),
      on: { click: () => renderMore() },
    });
    body.appendChild(moreButton);
    const details = h(
      "details",
      {
        class: "issue-group",
        on: {
          toggle: () => {
            if ((details as HTMLDetailsElement).open && !opened) {
              opened = true;
              renderMore();
            }
          },
        },
      },
      h(
        "summary",
        {},
        h("span", {
          class: `badge ${severityBadgeClass(group.severity)}`,
          text: vocab("severity", group.severity),
        }),
        h("span", { class: "issue-title", text: engineTextFirst(group, ["subject", "title"]) }),
        h("span", {
          class: "issue-meta",
          text: t("results.issues.counts", {
            occurrences: formatNumber(members.length),
            drawings: formatNumber(group.affected_drawing_count),
          }),
        }),
        staleCount > 0
          ? h("span", {
              class: "badge sev-warning",
              title: t("results.review.staleHelp"),
              text: t("results.issues.stale", { n: formatNumber(staleCount) }),
            })
          : null,
        h("span", { class: "issue-state", text: reviewStateLabel(liveReviewState) }),
      ),
      h(
        "div",
        { class: "issue-meta-line" },
        h("span", {
          class: "hint",
          text: `${issueClassLabel(group.issue_class)} · ${vocab("category", group.category)}`,
        }),
        group.package_context === "repeated_or_compiled_source_representation"
          ? h("span", { class: "hint", text: t("results.issues.compiledSource") })
          : null,
        group.related_issues?.length
          ? h("span", {
              class: "hint",
              text: t("results.issues.related", { n: formatNumber(group.related_issues.length) }),
            })
          : null,
      ),
      body,
    );
    wrapper.appendChild(details);
  }
  return wrapper;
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
    const source = sourceDrawings(f).join("; ") || f.evidence.source?.pdf.rel_path || "–";
    const target = targetReferenceLabel(f) || f.evidence.target?.drawing_identifier || "–";
    const key = findingKey(f.kind, f.finding_id);
    const row = h(
      "tr",
      {
        class: key === state.selection.findingKey ? "selected" : "",
        dataset: { findingKey: key },
        on: { click: () => openFindingInReview(f.kind, f.finding_id) },
        title: t("results.openInReview"),
      },
      h("td", {}, h("span", { class: "cell-id", text: `#${f.finding_id}` }), f.rule_id ? h("div", { class: "cell-sub", text: f.rule_id }) : null),
      h("td", {}, h("div", { class: "cell-title", text: stripPdfExtension(source) })),
      h(
        "td",
        {},
        h("div", { class: "cell-sub", text: stripPdfExtension(target) }),
        targetUnresolved(f)
          ? h("span", { class: "badge sev-warning", text: t("results.table.targetMissing") })
          : null,
      ),
      h(
        "td",
        { style: { maxWidth: "420px" } },
        h("div", { class: "cell-title", text: engineText(f, "title") }),
        h("div", { class: "cell-sub", text: engineText(f, "summary") }),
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
// Cross-drawing comparisons (canonical `contract.comparisons`)
//
// Comparisons are not findings. Equality is a completed comparison, a difference
// is an advisory candidate, and a refusal is neither agreement nor disagreement.
// The section keeps those meanings separate, filters/paginates independently of
// the findings table, and opens the existing evidence-aware PDF panes on demand.
// ---------------------------------------------------------------------------

let cmpQuery = "";
let cmpState = "";
let cmpAuthority = "";
let cmpPage = 0;
let cmpProjectId: string | null = null;
const CMP_PAGE_SIZE = 40;

/**
 * Comparison filters belong to one project. They survive ordinary navigation
 * and contract refreshes inside that project, but a project switch starts from
 * a clean view so a filter from another project can never hide its comparisons.
 */
function syncComparisonProject(): void {
  if (cmpProjectId === state.selectedProjectId) return;
  cmpProjectId = state.selectedProjectId;
  cmpQuery = "";
  cmpState = "";
  cmpAuthority = "";
  cmpPage = 0;
}

function comparisonGroup(item: ComparisonRecord): ComparisonGroup {
  return comparisonGroupKey(item.comparison_state);
}

/**
 * CORE 3B: a supported measurement change between two explicitly identified
 * revisions is an engineering change, not an inconsistency. It keeps the same
 * durable comparison record and state, but Results must not label it with the
 * "possible difference" defect wording.
 */
function isRevisionChange(item: ComparisonRecord): boolean {
  return item.classification === "revision_change";
}

function isDuplicateSubmission(item: ComparisonRecord): boolean {
  return (
    item.scope === "duplicate_submission_type_level" ||
    Boolean(item.duplicate_submission)
  );
}

function duplicateSubmissionSubject(item: ComparisonRecord): string {
  const direction =
    item.direction && item.direction !== "not_applicable"
      ? ` · ${directionLabel(item.direction)}`
      : "";
  return `${t("results.comparison.duplicateSubmissionSubject")}${direction}`;
}

function comparisonReasonLabel(item: ComparisonRecord): string {
  return localizeReason(item.reason);
}

function propertyForSubject(value: string | null | undefined): string {
  if (!value) return "";
  return propertyLabel(value);
}

function comparisonSubject(item: ComparisonRecord): string {
  if (isDuplicateSubmission(item)) {
    return duplicateSubmissionSubject(item);
  }
  const anchors = [item.source_evidence, item.target_evidence];
  return (
    [item.element_identifier, propertyForSubject(item.property_name)].filter(Boolean).join(" / ") ||
    anchors
      .map((anchor) =>
        [anchor?.element_identifier, propertyForSubject(anchor?.property_name)].filter(Boolean).join(" / "),
      )
      .find((value) => value.length > 0) ||
    comparisonTypeLabel(item.comparison_type) ||
    "–"
  );
}

function normalizedValue(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "–";
  return Number.isInteger(value) ? String(value) : String(Number(value.toFixed(3)));
}

function comparisonReading(item: ComparisonRecord, side: "source" | "target"): string {
  const anchor = side === "source" ? item.source_evidence : item.target_evidence;
  const raw =
    (side === "source" ? item.source_value_raw : item.target_value_raw) ??
    (side === "source" ? item.source_value : item.target_value);
  const normalized =
    side === "source" ? item.source_value_normalized : item.target_value_normalized;
  const unit = anchor?.unit ?? item.unit ?? "";
  const rawText = raw ?? "–";
  const normText = normalizedValue(normalized ?? null);
  return unit
    ? `${rawText} (${normText} ${unit})`
    : `${rawText} (${normText})`;
}

function comparisonIdentity(item: ComparisonRecord, side: "source" | "target"): string {
  const duplicateSide = item.duplicate_submission?.[side] ?? null;
  if (duplicateSide) {
    const relPath = duplicateSide.rel_path ?? null;
    const date = duplicateSide.submission_date ?? null;
    const page =
      typeof duplicateSide.page_index === "number"
        ? `${t("results.comparison.page")} ${duplicateSide.page_index + 1}`
        : null;
    return (
      [relPath, page, date ? `${t("results.comparison.submissionDate")} ${date}` : null]
        .filter(Boolean)
        .join(" · ") || "–"
    );
  }
  const ident = side === "source" ? item.source_identifier : item.target_identifier;
  const relPath =
    side === "source" ? item.source_pdf_rel_path : item.target_pdf_rel_path;
  const revision = item.revision_pair?.[side]?.revision;
  const base = ident || relPath || "–";
  return revision ? `${base} · ${t("results.comparison.revision")} ${revision}` : base;
}

function comparisonCoordinates(item: ComparisonRecord, side: "source" | "target"): string {
  const sideObj = side === "source" ? item.source_side : item.target_side;
  const pageIndex =
    side === "source" ? item.source_page_index : item.target_page_index;
  const point = sideObj?.location?.point ?? null;
  const x = point?.x;
  const y = point?.y;
  const page =
    pageIndex === null || pageIndex === undefined
      ? t("results.comparison.page") + " –"
      : `${t("results.comparison.page")} ${pageIndex + 1}`;
  if (typeof x !== "number" || typeof y !== "number") {
    return `${page} · ${t("results.comparison.noCoordinates")}`;
  }
  return `${page} · ${x.toFixed(1)}, ${y.toFixed(1)} pt`;
}

function comparisonBasis(item: ComparisonRecord, side: "source" | "target"): string {
  const anchor = side === "source" ? item.source_evidence : item.target_evidence;
  const basis = item.basis?.[side] ?? anchor?.basis;
  const unitBasis = item.unit_basis?.[side] ?? anchor?.unit_basis;
  const datum = item.datum?.[side] ?? anchor?.datum;
  return [
    comparisonValueLabel(basis),
    unitBasis ? t("results.comparison.unitBasisPrefix", { value: comparisonValueLabel(unitBasis) }) : null,
    datum ? t("results.comparison.datumBasis", { value: comparisonValueLabel(datum) }) : null,
  ]
    .filter(Boolean)
    .join(" · ");
}

function comparisonReadingUncertain(item: ComparisonRecord): boolean {
  return Boolean(
    item.approximate?.source ||
      item.approximate?.target ||
      item.source_evidence?.approximate ||
      item.target_evidence?.approximate,
  );
}

/**
 * Coordinate precision only. The contract's `approximate` reading flag is a
 * trust/corroboration signal and must never be rendered as a location label.
 */
function comparisonLocationApproximate(item: ComparisonRecord): boolean {
  return [item.source_side, item.target_side].some(
    (side) =>
      side?.location?.status === "approximate" &&
      Boolean(side.location.rect),
  );
}

function comparisonPointOnly(item: ComparisonRecord): boolean {
  return [item.source_side, item.target_side].some(
    (side) =>
      side?.location?.status === "approximate" &&
      !side.location.rect &&
      Boolean(side.location.point),
  );
}

/**
 * True when the reading itself is model-supported or not natively
 * corroborated. This covers V1 model-localized rows (`approximate` reading
 * flag) and V2 `ai_supported_candidate`/model-basis rows, and is separate from
 * coordinate precision.
 */
function comparisonAiSupported(item: ComparisonRecord): boolean {
  if (comparisonReadingUncertain(item)) return true;
  if (item.evidence_authority === "ai_supported_candidate") return true;
  const bases = [
    item.basis?.source,
    item.basis?.target,
    item.source_evidence?.basis,
    item.target_evidence?.basis,
  ];
  return bases.some(
    (basis) => typeof basis === "string" && basis.startsWith("model_"),
  );
}

function comparisonText(item: ComparisonRecord): string {
  return [
    comparisonIdentity(item, "source"),
    comparisonIdentity(item, "target"),
    item.element_identifier,
    item.property_name,
    item.direction,
    item.reason,
    item.comparison_state,
    item.outcome,
    item.evidence_authority,
    item.unit,
    item.source_value_raw,
    item.target_value_raw,
    item.source_pdf_rel_path,
    item.target_pdf_rel_path,
  ]
    .filter((v) => v !== null && v !== undefined)
    .join(" ")
    .toLowerCase();
}

function comparisonBadge(group: ComparisonGroup): HTMLElement {
  const cls =
    group === "equal"
      ? "status-accepted"
      : group === "different"
        ? "sev-warning"
        : group === "notComparable"
          ? "status-unreviewed"
          : group === "incomplete"
            ? "sev-inquiry"
            : "status-open";
  return h("span", { class: `badge ${cls}`, text: comparisonGroupLabel(group) });
}

/**
 * CR32 user-centred missing-drawing workflow.
 *
 * A reference to a drawing outside the supplied collection is documentary
 * completeness evidence, never an engineering defect and never proof that the
 * reference is wrong. The engine already persists the exact per-occurrence
 * evidence (source page, target identifier, bbox, resolution class), so this
 * card surfaces it and offers a practical, honest next step: open the source
 * drawing folder, add the drawing there, and re-run the normal full review.
 *
 * It deliberately adds no file-copy manager and no automatic retrieval: the
 * user keeps control of which drawings enter the collection, and the existing
 * review history is preserved by the normal re-analysis path.
 */
function missingDrawingsSection(
  contract: NonNullable<typeof state.contract>,
): HTMLElement | null {
  const ordered = buildMissingDrawingRows(contract.findings);
  if (ordered.length === 0) return null;
  const occurrenceTotal = ordered.reduce((sum, row) => sum + row.occurrences, 0);
  const project = selectedProject();
  const reviewLabel = (states: string[]): string => {
    if (states.length === 0) return vocab("reviewStatus", "unreviewed");
    if (states.length > 1) return t("results.issues.mixed");
    return vocab("reviewStatus", states[0]);
  };

  // One explicit local re-analysis path, shared by the ordinary reanalyse
  // action and the add-drawing completion flow. It never silently opts into a
  // cloud provider from a completeness action.
  const runReanalysis = async (): Promise<void> => {
    if (state.v2Available) {
      await startAnalysis("heild", {
        analysis_mode: "v2_engineering",
        offline_full_review: true,
        ocr: true,
      });
    } else {
      toast(t("analysis.fallbackToBasic"), "info");
      await startAnalysis("grunn");
    }
  };

  const reanalyze = project
    ? h("button", {
        class: "btn sm",
        attrs: { type: "button" },
        text: t("results.missing.reanalyze"),
        on: {
          click: () => {
            void (async () => {
              const ok = await confirmDialog({
                title: t("results.missing.reanalyzeTitle"),
                message: t("results.missing.reanalyzeConfirm"),
                confirmLabel: t("results.missing.reanalyze"),
              });
              if (!ok) return;
              await runReanalysis();
            })();
          },
        },
      })
    : null;
  // The concrete way to supply the missing sheet from inside the application.
  // It copies the user's chosen PDFs into the project's registered source
  // collection (never modifying the originals), then offers the ordinary full
  // re-analysis. The add itself is the missing link CR32 only described.
  const addDrawings = project
    ? h("button", {
        class: "btn sm",
        attrs: { type: "button" },
        text: t("results.missing.add"),
        on: {
          click: () => {
            void (async () => {
              let files: string[] = [];
              try {
                files = await api.choosePdfFiles();
              } catch (err) {
                toast(errorMessage(err), "error");
                return;
              }
              if (files.length === 0) return;
              const ok = await confirmDialog({
                title: t("results.missing.addTitle"),
                message: t("results.missing.addConfirm", {
                  count: formatNumber(files.length),
                }),
                confirmLabel: t("results.missing.add"),
              });
              if (!ok) return;
              let result;
              try {
                result = await api.addSourceDrawings(project.id, files);
              } catch (err) {
                toast(errorMessage(err), "error");
                return;
              }
              if (result.refused.length > 0) {
                toast(
                  t("results.missing.addRefused", {
                    count: formatNumber(result.refused.length),
                    reason: result.refused[0].reason_is,
                  }),
                  "info",
                );
              }
              if (result.added.length === 0) {
                toast(
                  t("results.missing.addNothing", {
                    skipped: formatNumber(result.skipped_existing.length),
                    refused: formatNumber(result.refused.length),
                  }),
                  "info",
                );
                return;
              }
              toast(
                t("results.missing.added", {
                  count: formatNumber(result.added.length),
                  total: formatNumber(result.pdf_count),
                }),
                "success",
              );
              const rerun = await confirmDialog({
                title: t("results.missing.reanalyzeTitle"),
                message: t("results.missing.addedReanalyze"),
                confirmLabel: t("results.missing.reanalyze"),
              });
              if (rerun) await runReanalysis();
            })();
          },
        },
      })
    : null;
  const openFolder = project
    ? h("button", {
        class: "btn ghost sm",
        attrs: { type: "button" },
        text: t("results.missing.openFolder"),
        on: {
          click: () => {
            void api
              .revealFolder(project.folder)
              .catch((err) => toast(errorMessage(err), "error"));
          },
        },
      })
    : null;

  const table = h(
    "table",
    { class: "table compact missing-drawings" },
    h(
      "thead",
      {},
      h(
        "tr",
        {},
        h("th", { text: t("results.missing.target") }),
        h("th", { text: t("results.missing.source") }),
        h("th", { text: t("results.missing.occurrences") }),
        h("th", { text: t("results.table.status") }),
      ),
    ),
    h(
      "tbody",
      {},
      ...ordered.map((row) => {
        const sources = row.sourceDrawings;
        return h(
          "tr",
          {
            title: t("results.openInReview"),
            dataset: {
              findingKey: findingKey(
                row.representativeKind,
                row.representativeFindingId,
              ),
            },
            on: {
              click: () =>
                openFindingInReview(
                  row.representativeKind,
                  row.representativeFindingId,
                ),
            },
          },
          h(
            "td",
            {},
            h("div", { class: "cell-title", text: row.identifier }),
            row.resolutionStatus
              ? h("div", {
                  class: "cell-sub",
                  text: referenceStatusLabel(row.resolutionStatus),
                })
              : null,
          ),
          h(
            "td",
            {},
            ...(sources.length > 0
              ? sources.slice(0, 4).map((source) =>
                  h("div", { class: "cell-sub", text: stripPdfExtension(source) }),
                )
              : [h("div", { class: "cell-sub", text: "–" })]),
          ),
          h("td", {}, h("span", { class: "cell-sub", text: String(row.occurrences) })),
          h(
            "td",
            {},
            h("span", {
              class: "cell-sub",
              text: reviewLabel(row.reviewStates),
            }),
          ),
        );
      }),
    ),
  );

  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "card-head" },
      h("h2", { text: t("results.missing.title") }),
      h("div", { class: "spacer" }),
      h("span", {
        class: "hint",
        text: t("results.missing.count", {
          targets: formatNumber(ordered.length),
          occurrences: formatNumber(occurrenceTotal),
        }),
      }),
    ),
    h(
      "div",
      { class: "card-body stack" },
      h(
        "div",
        { class: "callout info" },
        icon("info", 16),
        h("span", { text: t("results.missing.intro") }),
      ),
      h("div", { class: "hint", text: t("results.missing.impact") }),
      h("div", { class: "hint", text: t("results.missing.howTo") }),
      table,
      h(
        "div",
        { class: "row", style: { gap: "8px", flexWrap: "wrap" } },
        addDrawings,
        openFolder,
        reanalyze,
      ),
    ),
  );
}

function comparisonsSection(contract: NonNullable<typeof state.contract>): HTMLElement {
  // Reset only when the selected project actually changed. The filter controls
  // are rebuilt with this section, so ordinary same-project renders keep the
  // current filter and paging state.
  syncComparisonProject();
  const data = contract.comparisons;
  if (!data) {
    // A legacy or partial projection may omit the comparison block entirely;
    // render an honest empty state instead of throwing on a missing field.
    return h(
      "div",
      { class: "card" },
      h(
        "div",
        { class: "card-head" },
        h("h2", { text: t("results.comparison.title") }),
      ),
      h(
        "div",
        { class: "card-body" },
        h("div", { class: "hint", text: t("results.comparison.unavailable") }),
      ),
    );
  }
  const items = data?.items ?? [];
  const pc = data?.pair_coverage;
  const groupCounts: Record<ComparisonGroup, number> = {
    equal: 0,
    different: 0,
    notComparable: 0,
    unresolved: 0,
    incomplete: 0,
    unknown: 0,
  };
  const currentItems = items.filter((item) => !item.machine_stale);
  const staleCount = items.length - currentItems.length;
  for (const item of currentItems) groupCounts[comparisonGroup(item)] += 1;
  const equal = groupCounts.equal;
  const revisionChanges = currentItems.filter(isRevisionChange).length;
  // A revision change shares the comparator's "different" state but is not an
  // engineering-defect candidate. Never inflate the defect card with it.
  const different = Math.max(0, groupCounts.different - revisionChanges);
  const notComparable = groupCounts.notComparable;
  const unresolved = groupCounts.unresolved;
  const incomplete = groupCounts.incomplete;
  const unknown = groupCounts.unknown;
  const observations = contract.observations;

  const searchInput = h("input", {
    class: "input",
    attrs: {
      placeholder: t("common.searchPlaceholder"),
      value: cmpQuery,
      "aria-label": t("common.search"),
    },
    on: {
      input: (e) => {
        cmpQuery = (e.target as HTMLInputElement).value;
        cmpPage = 0;
        refresh();
      },
    },
  }) as HTMLInputElement;

  const stateSelect = h("select", {
    class: "select",
    on: {
      change: (e) => {
        cmpState = (e.target as HTMLSelectElement).value;
        cmpPage = 0;
        refresh();
      },
    },
  }) as HTMLSelectElement;
  for (const [value, label] of [
    ["", t("results.comparison.filterAll")],
    ["equal", t("results.comparison.outcome.equal")],
    ["different", t("results.comparison.outcome.different")],
    ["revisionChange", t("results.comparison.revisionChange")],
    ["notComparable", t("results.comparison.outcome.notComparable")],
    ["unresolved", t("results.comparison.outcome.unresolved")],
    ["incomplete", t("results.comparison.outcome.incomplete")],
    ["unknown", t("results.comparison.outcome.unknown")],
  ]) {
    stateSelect.appendChild(
      h("option", {
        attrs: { value, ...(cmpState === value ? { selected: "selected" } : {}) },
        text: label,
      }),
    );
  }

  const authorities = Array.from(
    new Set(items.map((i) => i.evidence_authority).filter((v): v is string => !!v)),
  ).sort();
  const authoritySelect = h("select", {
    class: "select",
    on: {
      change: (e) => {
        cmpAuthority = (e.target as HTMLSelectElement).value;
        cmpPage = 0;
        refresh();
      },
    },
  }) as HTMLSelectElement;
  authoritySelect.appendChild(
    h("option", {
      attrs: { value: "", ...(cmpAuthority === "" ? { selected: "selected" } : {}) },
      text: t("results.comparison.filterAll"),
    }),
  );
  for (const value of authorities) {
    authoritySelect.appendChild(
      h("option", {
        attrs: { value, ...(cmpAuthority === value ? { selected: "selected" } : {}) },
        text: comparisonAuthorityLabel(value),
      }),
    );
  }

  const countHint = h("span", { class: "hint" });
  const body = h("div", { class: "card-body stack", id: "comparison-body" });
  const pageInfo = h("span", { class: "hint" });
  const prevBtn = h(
    "button",
    { class: "btn ghost sm", on: { click: () => { cmpPage = Math.max(0, cmpPage - 1); refresh(); } } },
    icon("chevronLeft", 14),
    t("results.comparison.prev"),
  ) as HTMLButtonElement;
  const nextBtn = h(
    "button",
    { class: "btn ghost sm", on: { click: () => { cmpPage += 1; refresh(); } } },
    t("results.comparison.next"),
    icon("chevronRight", 14),
  ) as HTMLButtonElement;

  const filtered = () => {
    const q = cmpQuery.trim().toLowerCase();
    return items.filter((item) => {
      if (cmpState === "revisionChange") {
        if (!isRevisionChange(item)) return false;
      } else if (cmpState === "different") {
        // A revision change is not a "possible difference" defect candidate.
        // Keep the two experiences distinct even though both share the same
        // persisted comparison state.
        if (isRevisionChange(item) || comparisonGroup(item) !== cmpState) return false;
      } else if (cmpState && comparisonGroup(item) !== cmpState) {
        return false;
      }
      if (cmpAuthority && (item.evidence_authority ?? "") !== cmpAuthority) return false;
      return !q || comparisonText(item).includes(q);
    }).sort(
      (a, b) =>
        Number(!!a.machine_stale) - Number(!!b.machine_stale) ||
        a.comparison_id - b.comparison_id,
    );
  };

  const refresh = () => {
    if (searchInput.value !== cmpQuery) searchInput.value = cmpQuery;
    stateSelect.value = cmpState;
    authoritySelect.value = cmpAuthority;
    const rows = filtered();
    const pages = Math.max(1, Math.ceil(rows.length / CMP_PAGE_SIZE));
    if (cmpPage >= pages) cmpPage = pages - 1;
    const start = cmpPage * CMP_PAGE_SIZE;
    const visible = rows.slice(start, start + CMP_PAGE_SIZE);
    clear(body);
    countHint.textContent = t("results.findingsFiltered", {
      shown: formatNumber(rows.length),
      total: formatNumber(items.length),
    });

    if (items.length === 0) {
      body.appendChild(
        emptyState(
          "results",
          t("results.comparison.title"),
          t("results.comparison.noComparisons"),
        ),
      );
    } else if (visible.length === 0) {
      body.appendChild(
        emptyState(
          "search",
          t("results.emptyFiltered.title"),
          t("results.comparison.noItems"),
        ),
      );
    } else {
      const list = h("div", { class: "comparison-list" });
      for (const item of visible) list.appendChild(comparisonRow(item));
      body.appendChild(list);
    }
    pageInfo.textContent = t("results.comparison.pageInfo", {
      from: rows.length === 0 ? "0" : formatNumber(start + 1),
      to: formatNumber(Math.min(start + CMP_PAGE_SIZE, rows.length)),
      total: formatNumber(rows.length),
    });
    prevBtn.disabled = cmpPage <= 0;
    nextBtn.disabled = cmpPage >= pages - 1;
  };

  const revisionChangeNote =
    revisionChanges > 0
      ? h("div", {
          class: "hint",
          text: t("results.comparison.revisionChangeNote"),
        })
      : null;
  const staleNote =
    staleCount > 0
      ? h("div", {
          class: "hint",
          text: t("results.comparison.historyPreserved", {
            count: formatNumber(staleCount),
          }),
        })
      : null;
  const historyNeedsFreshReview =
    currentItems.length === 0 && staleCount > 0
      ? h(
          "div",
          { class: "callout warning" },
          icon("alert", 16),
          h("span", {
            text: t("results.comparison.historyNeedsFreshReview"),
          }),
        )
      : null;
  const stats = h(
    "div",
    { class: "grid cols-4" },
    statCard(t("results.comparison.total"), formatNumber(currentItems.length)),
    staleCount > 0
      ? statCard(t("results.comparison.history"), formatNumber(staleCount))
      : null,
    statCard(t("results.comparison.equal"), formatNumber(equal)),
    statCard(t("results.comparison.different"), formatNumber(different)),
    statCard(
      t("results.comparison.revisionChangeCard"),
      formatNumber(revisionChanges),
    ),
    statCard(t("results.comparison.notComparable"), formatNumber(notComparable)),
    statCard(t("results.comparison.outcome.unresolved"), formatNumber(unresolved)),
    statCard(t("results.comparison.outcome.incomplete"), formatNumber(incomplete)),
  );

  const coverageLine = pc
    ? h("div", {
        class: "hint",
        text: t("results.comparison.coverageValue", {
          candidates: formatNumber(pc.candidate_pairs_total),
          planned: formatNumber(pc.planned_pairs),
          compared: formatNumber(pc.pairs_compared),
          refused: formatNumber(pc.pairs_refused),
          unexamined: formatNumber(pc.pairs_unexamined),
          notEligible: formatNumber(pc.pairs_not_eligible),
        }),
      })
    : null;

  const distinctClaims = data.distinct_current_claims;
  const claimLine =
    distinctClaims !== undefined && currentItems.length > 0
      ? h("div", {
          class: "hint",
          text: t("results.comparison.distinctClaims", {
            records: formatNumber(currentItems.length),
            claims: formatNumber(distinctClaims),
          }),
        })
      : null;

  const scopeEntries = Object.entries(data.by_current_scope ?? {}).sort(
    (a, b) => b[1] - a[1],
  );
  const authorityEntries = Object.entries(data.by_current_authority ?? {}).sort(
    (a, b) => b[1] - a[1],
  );
  const authorityLine =
    scopeEntries.length > 0 || authorityEntries.length > 0
      ? h(
          "div",
          { class: "row wrap", style: { gap: "6px", marginTop: "6px" } },
          ...scopeEntries.map(([scope, count]) =>
            h("span", {
              class: "badge plain",
              text: `${scope}: ${formatNumber(count)}`,
            }),
          ),
          ...authorityEntries.map(([authority, count]) =>
            h("span", {
              class: "badge plain",
              text: `${authority}: ${formatNumber(count)}`,
            }),
          ),
        )
      : null;

  const nativeCmp = contract.native_dimension_comparison ?? null;
  const whyRows: [string, string][] = [];
  if (nativeCmp) {
    whyRows.push(
      [t("results.comparison.why.pairsConsidered"), formatNumber(Number(nativeCmp.pairs_considered ?? 0))],
      [t("results.comparison.why.pairsAdmitted"), formatNumber(Number(nativeCmp.pairs_admitted ?? 0))],
      [t("results.comparison.why.pairsRefused"), formatNumber(Number(nativeCmp.pairs_refused ?? 0))],
      [
        t("results.comparison.why.suppressed"),
        formatNumber(Number(nativeCmp.pairs_suppressed_by_subject_anchor ?? 0)),
      ],
      [
        t("results.comparison.why.advisoryCandidates"),
        formatNumber(Number(nativeCmp.advisory_candidates ?? 0)),
      ],
    );
    for (const [reason, count] of Object.entries(nativeCmp.refusal_counts ?? {}).sort(
      (a, b) => b[1] - a[1],
    )) {
      whyRows.push([
        `${t("results.comparison.why.pairsRefused")} — ${localizeReason(reason)}`,
        formatNumber(count),
      ]);
    }
    if (nativeCmp.cross_view_reason && nativeCmp.cross_view_reason !== "not_applicable") {
      whyRows.push([
        t("results.comparison.why.crossViewReason"),
        localizeReason(nativeCmp.cross_view_reason),
      ]);
    }
    if (nativeCmp.cross_revision_reason && nativeCmp.cross_revision_reason !== "not_applicable") {
      whyRows.push([
        t("results.comparison.why.crossRevisionReason"),
        localizeReason(nativeCmp.cross_revision_reason),
      ]);
    }
    if (nativeCmp.view_reference_reason && nativeCmp.view_reference_reason !== "not_applicable") {
      whyRows.push([
        t("results.comparison.why.viewReferenceReason"),
        localizeReason(nativeCmp.view_reference_reason),
      ]);
    }
    if (
      Number(nativeCmp.grid_correspondence_systems_confirmed ?? 0) > 0 ||
      Number(nativeCmp.grid_correspondence_pairs_admitted ?? 0) > 0 ||
      Number(nativeCmp.grid_correspondence_pairs_refused ?? 0) > 0
    ) {
      whyRows.push(
        [
          t("results.comparison.why.gridSystems"),
          formatNumber(Number(nativeCmp.grid_correspondence_systems_confirmed ?? 0)),
        ],
        [
          t("results.comparison.why.gridValueIndependentSystems"),
          formatNumber(
            Number(nativeCmp.grid_correspondence_value_independent_systems_confirmed ?? 0),
          ),
        ],
        [
          t("results.comparison.why.gridPairs"),
          formatNumber(Number(nativeCmp.grid_correspondence_pairs_admitted ?? 0)),
        ],
        [
          t("results.comparison.why.gridValueIndependentPairs"),
          formatNumber(
            Number(nativeCmp.grid_correspondence_value_independent_pairs_admitted ?? 0),
          ),
        ],
        [
          t("results.comparison.why.gridEqual"),
          formatNumber(Number(nativeCmp.grid_correspondence_equal_comparisons ?? 0)),
        ],
      );
      if (Number(nativeCmp.grid_correspondence_different_comparisons ?? 0) > 0) {
        whyRows.push([
          t("results.comparison.why.gridDifferent"),
          formatNumber(Number(nativeCmp.grid_correspondence_different_comparisons ?? 0)),
        ]);
      }
      if (Number(nativeCmp.grid_correspondence_pairs_refused ?? 0) > 0) {
        whyRows.push([
          t("results.comparison.why.gridRefused"),
          formatNumber(Number(nativeCmp.grid_correspondence_pairs_refused ?? 0)),
        ]);
      }
      if (
        nativeCmp.grid_correspondence_reason &&
        nativeCmp.grid_correspondence_reason !== "not_applicable"
      ) {
        whyRows.push([
          t("results.comparison.why.gridReason"),
          localizeReason(nativeCmp.grid_correspondence_reason),
        ]);
      }
    }
    if (
      Number(nativeCmp.project_property_pairs_admitted ?? 0) > 0 ||
      Number(nativeCmp.project_property_identity_conflicts ?? 0) > 0 ||
      Number(nativeCmp.project_property_readings ?? 0) > 0
    ) {
      whyRows.push(
        [
          t("results.comparison.why.projectPropertyScopes"),
          formatNumber(Number(nativeCmp.project_property_scopes ?? 0)),
        ],
        [
          t("results.comparison.why.projectPropertyReadings"),
          formatNumber(Number(nativeCmp.project_property_readings ?? 0)),
        ],
        [
          t("results.comparison.why.projectPropertySubjects"),
          formatNumber(Number(nativeCmp.project_property_subjects ?? 0)),
        ],
        [
          t("results.comparison.why.projectPropertyPairs"),
          formatNumber(Number(nativeCmp.project_property_pairs_admitted ?? 0)),
        ],
        [
          t("results.comparison.why.projectPropertyEqual"),
          formatNumber(Number(nativeCmp.project_property_equal_comparisons ?? 0)),
        ],
      );
      if (Number(nativeCmp.project_property_different_comparisons ?? 0) > 0) {
        whyRows.push([
          t("results.comparison.why.projectPropertyDifferent"),
          formatNumber(
            Number(nativeCmp.project_property_different_comparisons ?? 0),
          ),
        ]);
      }
      if (Number(nativeCmp.project_property_identity_conflicts ?? 0) > 0) {
        whyRows.push([
          t("results.comparison.why.projectPropertyIdentityConflicts"),
          formatNumber(Number(nativeCmp.project_property_identity_conflicts ?? 0)),
        ]);
      }
      if (
        nativeCmp.project_property_reason &&
        nativeCmp.project_property_reason !== "not_applicable"
      ) {
        whyRows.push([
          t("results.comparison.why.projectPropertyReason"),
          localizeReason(nativeCmp.project_property_reason),
        ]);
      }
    }
  }
  const whyNotCompared =
    whyRows.length > 0
      ? h(
          "details",
          { class: "stack" },
          h("summary", { text: t("results.comparison.why.title") }),
          ...whyRows.map(([label, value]) => h("div", { class: "hint", text: `${label}: ${value}` })),
          h("div", { class: "hint", text: t("results.comparison.why.note") }),
        )
      : null;
  const typeLevelOnly =
    currentItems.length > 0 &&
    (data.by_current_scope?.type_level ?? 0) === currentItems.length;
  const typeLevelNote = typeLevelOnly
    ? h("div", { class: "hint", text: t("results.comparison.typeLevelNote") })
    : null;

  const observationRows: HTMLElement[] = [];
  if (observations && observations.count > 0) {
    observationRows.push(
      h("div", {
        class: "hint",
        text: t("results.comparison.observationsCount", {
          n: formatNumber(observations.count),
          flagged: formatNumber(observations.requires_further_inspection),
        }),
      }),
      h("div", {
        class: "row wrap",
        style: { gap: "6px", marginTop: "6px" },
        ...Object.entries(observations.by_type ?? {})
          .sort((a, b) => b[1] - a[1])
          .map(([kind, count]) => h("span", { class: "badge plain", text: `${kind}: ${formatNumber(count)}` })),
      }),
      h("div", { class: "hint", text: t("results.comparison.observationsNote") }),
    );
  }

  const unresolvedNote =
    unresolved > 0
      ? h("div", {
          class: "callout info",
          text: t("results.comparison.state.unresolved") + `: ${formatNumber(unresolved)}`,
        })
      : null;

  const incompleteNote =
    incomplete > 0
      ? h("div", {
          class: "callout warning",
          text: t("results.comparison.state.incomplete") + `: ${formatNumber(incomplete)}`,
        })
      : null;

  const unknownNote =
    unknown > 0
      ? h("div", {
          class: "callout warning",
          text: t("results.comparison.outcome.unknown") + `: ${formatNumber(unknown)}`,
        })
      : null;

  refresh();

  return h(
    "div",
    { class: "card", id: "comparison-section" },
    h(
      "div",
      { class: "card-head" },
      h("h2", { text: t("results.comparison.title") }),
      h("div", { class: "spacer" }),
      countHint,
    ),
    h(
      "div",
      { class: "card-body stack" },
      h("div", { class: "hint", text: t("results.comparison.subtitle") }),
      stats,
      revisionChangeNote,
      staleNote,
      historyNeedsFreshReview,
      coverageLine,
      typeLevelNote,
      claimLine,
      authorityLine,
      whyNotCompared,
      h(
        "div",
        { class: "filter-bar" },
        h("div", { class: "search" }, icon("search", 16), searchInput),
        stateSelect,
        authoritySelect,
        h(
          "button",
          {
            class: "btn ghost sm",
            on: {
              click: () => {
                cmpQuery = "";
                cmpState = "";
                cmpAuthority = "";
                cmpPage = 0;
                refresh();
              },
            },
          },
          icon("filter", 14),
          t("common.resetFilters"),
        ),
      ),
      observations && observations.count > 0
        ? h(
            "div",
            { class: "stack" },
            h("div", { class: "hint", text: t("results.comparison.observations") }),
            ...observationRows,
          )
        : null,
      unresolvedNote,
      incompleteNote,
      unknownNote,
      body,
      items.length > 0
        ? h("div", { class: "row", style: { justifyContent: "space-between", alignItems: "center" } }, pageInfo, h("div", { class: "row" }, prevBtn, nextBtn))
        : null,
      h(
        "div",
        { class: "row", style: { justifyContent: "space-between" } },
        h("div", { class: "hint", text: t("results.comparison.findingsNote") }),
        h(
          "button",
          {
            class: "btn ghost sm",
            on: {
              click: () => {
                const target = document.getElementById("findings-section");
                target?.scrollIntoView({ behavior: "smooth", block: "start" });
              },
            },
          },
          icon("chevronDown", 14),
          t("results.comparison.goFindings"),
        ),
      ),
    ),
    null,
  );
}

function comparisonRow(item: ComparisonRecord): HTMLElement {
  const element = comparisonSubject(item);
  const open = () => openComparisonDetail(item);
  return h(
    "div",
    {
      class: `comparison-row${comparisonIsSelected(item) ? " selected" : ""}`,
      attrs: { role: "button", tabindex: "0" },
      dataset: { comparisonId: String(item.comparison_id) },
      title: t("results.comparison.open"),
      on: {
        click: open,
        keydown: (e) => {
          const key = (e as KeyboardEvent).key;
          if (key === "Enter" || key === " ") {
            e.preventDefault();
            open();
          }
        },
      },
    },
    h(
      "div",
      { class: "comparison-main" },
      h(
        "div",
        { class: "comparison-title" },
        h("span", { class: "comparison-drawing", text: comparisonIdentity(item, "source") }),
        h("span", { class: "comparison-arrow", text: "→" }),
        h("span", { class: "comparison-drawing", text: comparisonIdentity(item, "target") }),
        h("span", { class: "comparison-element", text: element }),
      ),
      h("div", {
        class: "comparison-values",
        text: `${comparisonReading(item, "source")}  →  ${comparisonReading(item, "target")}`,
      }),
      h("div", {
        class: "hint",
        text: `${comparisonCoordinates(item, "source")}  ·  ${comparisonCoordinates(item, "target")}`,
      }),
    ),
    h(
      "div",
      { class: "comparison-side" },
      isRevisionChange(item)
        ? h("span", {
            class: "badge sev-inquiry",
            text: t("results.comparison.revisionChange"),
          })
        : comparisonBadge(comparisonGroup(item)),
      item.machine_stale
        ? h("span", {
            class: "badge plain",
            text: t("results.comparison.history"),
          })
        : null,
      h("span", { class: "badge plain", text: comparisonAuthorityLabel(item.evidence_authority) }),
      comparisonPointOnly(item)
        ? h("span", { class: "badge plain", text: t("results.comparison.pointOnly") })
        : comparisonLocationApproximate(item)
          ? h("span", { class: "badge plain", text: t("results.comparison.approximate") })
          : null,
      h("span", { class: "hint", text: t("results.comparison.open") }),
    ),
  );
}

function comparisonDetailValue(
  item: ComparisonRecord,
  side: "source" | "target",
): HTMLElement {
  const anchor = side === "source" ? item.source_evidence : item.target_evidence;
  const raw =
    (side === "source" ? item.source_value_raw : item.target_value_raw) ??
    (side === "source" ? item.source_value : item.target_value);
  const normalized =
    side === "source" ? item.source_value_normalized : item.target_value_normalized;
  const unit = anchor?.unit ?? item.unit ?? "–";
  return h(
    "div",
    { class: "comparison-detail-side" },
    h("div", { class: "kv" }, h("span", { text: t("results.comparison.raw") }), h("b", { text: raw ?? "–" })),
    h("div", { class: "kv" }, h("span", { text: t("results.comparison.normalized") }), h("b", { text: normalizedValue(normalized ?? null) })),
    h("div", { class: "kv" }, h("span", { text: t("results.comparison.unit") }), h("b", { text: unit || "–" })),
    h("div", { class: "kv" }, h("span", { text: t("results.comparison.unitBasis") }), h("b", { text: comparisonValueLabel(item.unit_basis?.[side] ?? anchor?.unit_basis ?? null) })),
    h("div", { class: "kv" }, h("span", { text: t("results.comparison.datum") }), h("b", { text: comparisonValueLabel(item.datum?.[side] ?? anchor?.datum ?? null) })),
    h("div", { class: "kv" }, h("span", { text: t("results.comparison.basis") }), h("b", { text: comparisonBasis(item, side) })),
    h("div", { class: "kv" }, h("span", { text: t("results.comparison.matchingBasis") }), h("b", { text: anchor?.matching_basis ?? item.matching_basis ?? "–" })),
    h("div", { class: "kv" }, h("span", { text: t("results.comparison.evidenceText") }), h("b", { text: anchor?.evidence_text ?? "–" })),
    h("div", { class: "kv" }, h("span", { text: t("results.comparison.coordinates") }), h("b", { text: comparisonCoordinates(item, side) })),
    h("div", { class: "kv" }, h("span", { text: t("results.comparison.exactness") }), h("b", { text: presentationLocationLabel(side === "source" ? item.source_side?.location?.status : item.target_side?.location?.status) })),
    h("div", { class: "kv" }, h("span", { text: t("results.comparison.authority") }), h("b", { text: comparisonAuthorityLabel(item.evidence_authority) })),
  );
}

function comparisonPane(
  projectId: string,
  side: EvidenceSide | null,
  title: string,
  role: "source" | "target",
  focusEvidence = false,
): { host: HTMLElement; pane: PdfPane } {
  const pane = new PdfPane({ title, role });
  const host = h("div", { class: "comparison-pane" }, pane.el);
  if (!side) {
    pane.showEmpty(t("results.comparison.noCoordinates"), "");
    return { host, pane };
  }
  pane.setEvidence([side], 0);
  if (side.pdf.rel_path) {
    void pane
      .load(projectId, side.pdf.rel_path)
      .then(() => (focusEvidence ? pane.focusEvidence() : pane.focusActive()));
  } else {
    pane.showEmpty(t("review.pdf.notFound"), "");
  }
  return { host, pane };
}

function openComparisonDetail(item: ComparisonRecord): void {
  const project = selectedProject();
  if (!project) return;
  const runId = state.contract?.run.run_id;
  if (runId) {
    resultsContext = comparisonContext(project.id, runId, item);
    resultsContextDismissedKey = null;
    syncComparisonSelection();
    syncAssistantContext?.();
  }
  const sourcePane = comparisonPane(
    project.id,
    item.source_side,
    `${t("results.comparison.source")}: ${comparisonIdentity(item, "source")}`,
    "source",
  );
  const targetPane = comparisonPane(
    project.id,
    item.target_side,
    `${t("results.comparison.target")}: ${comparisonIdentity(item, "target")}`,
    "target",
  );
  const measurement = isMeasurementComparison(item.comparison_type, item.property_name);
  const revisionChange = isRevisionChange(item);
  const duplicateSubmission = isDuplicateSubmission(item);
  const duplicateSubmissionEvidence = item.duplicate_submission ?? null;
  const duplicateSubmissionIdentity = duplicateSubmissionEvidence?.identity ?? null;
  const duplicateSubmissionJaccard =
    duplicateSubmissionIdentity?.page_structure_jaccard ?? null;
  const duplicateSubmissionPrinted =
    duplicateSubmissionEvidence?.authoritative_drawing_number &&
    duplicateSubmissionEvidence?.printed_sheet_identifier
      ? duplicateSubmissionEvidence.printed_sheet_identifier
      : null;
  const duplicateSubmissionChange =
    duplicateSubmission &&
    (item.comparison_state === "comparable_different" ||
      item.outcome === "different_comparable");
  const note = duplicateSubmission
    ? duplicateSubmissionChange
      ? t("results.comparison.duplicateSubmissionChangeNote")
      : t("results.comparison.duplicateSubmissionEqualNote")
    : revisionChange
      ? t("results.comparison.revisionChangeNote")
      : comparisonNote(item.comparison_state, measurement);
  const pairSource = item.revision_pair?.source ?? null;
  const pairTarget = item.revision_pair?.target ?? null;
  const pairRevisions =
    pairSource?.revision && pairTarget?.revision
      ? `${pairSource.revision} → ${pairTarget.revision}`
      : null;
  const revisionRefusalReason =
    typeof item.revision_pair_refusal?.reason === "string"
      ? item.revision_pair_refusal.reason
      : null;
  const rawElement =
    [item.element_identifier, item.property_name ? propertyLabel(item.property_name) : ""]
      .filter(Boolean)
      .join(" / ") ||
    [
      item.source_evidence?.element_identifier,
      item.source_evidence?.property_name
        ? propertyLabel(item.source_evidence.property_name)
        : "",
    ]
      .filter(Boolean)
      .join(" / ") ||
    item.comparison_type ||
    "–";
  const body = h(
    "div",
    { class: "stack comparison-detail" },
    h(
      "div",
      { class: "row wrap", style: { gap: "6px" } },
      duplicateSubmission
        ? h("span", {
            class: "badge plain",
            text: t("results.comparison.duplicateSubmission"),
          })
        : revisionChange
          ? h("span", {
              class: "badge sev-inquiry",
              text: t("results.comparison.revisionChange"),
            })
          : comparisonBadge(comparisonGroup(item)),
      h("span", { class: "badge plain", text: comparisonAuthorityLabel(item.evidence_authority) }),
      comparisonPointOnly(item)
        ? h("span", { class: "badge plain", text: t("results.comparison.pointOnly") })
        : comparisonLocationApproximate(item)
          ? h("span", { class: "badge plain", text: t("results.comparison.approximate") })
          : null,
      item.skill_id
        ? h("span", {
            class: "badge plain",
            text: `${t("results.comparison.technicalSkill")}: ${item.skill_id}${item.skill_version ? " " + item.skill_version : ""}`,
          })
        : null,
    ),
    h("div", { class: "callout info" }, icon("info", 16), h("span", { text: note })),
    duplicateSubmission
      ? h(
          "div",
          { class: "callout info" },
          icon("info", 16),
          h("span", {
            text: t(
              duplicateSubmissionEvidence?.authoritative_drawing_number &&
                duplicateSubmissionEvidence?.printed_sheet_identifier
                ? "results.comparison.duplicateSubmissionEvidencePrinted"
                : "results.comparison.duplicateSubmissionEvidence",
            ),
          }),
        )
      : null,
    item.duplicate_comparisons?.length
      ? h("div", {
          class: "hint",
          text: t("results.comparison.duplicateComparisons"),
        })
      : null,
    item.machine_stale
      ? h(
          "div",
          { class: "callout info" },
          icon("info", 16),
          h("span", { text: t("results.comparison.staleNote") }),
        )
      : null,
    revisionRefusalReason === "cross_drawing_subject_local_reference_unproven"
      ? h(
          "div",
          { class: "callout warning" },
          icon("alert", 16),
          h("span", { text: t("results.comparison.subjectLocalRefusalNote") }),
        )
      : null,
    comparisonAiSupported(item)
      ? h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: t("results.comparison.aiNote") }))
      : null,
    h(
      "div",
      { class: "comparison-detail-grid" },
      h(
        "div",
        { class: "comparison-detail-column" },
        h("h3", { text: t("results.comparison.source") }),
        comparisonDetailValue(item, "source"),
      ),
      h(
        "div",
        { class: "comparison-detail-column" },
        h("h3", { text: t("results.comparison.target") }),
        comparisonDetailValue(item, "target"),
      ),
    ),
    h(
      "div",
      { class: "stack" },
      h("div", { class: "kv" }, h("span", { text: t("results.comparison.element") }), h("b", { text: rawElement })),
      item.scope === "type_level"
        ? h(
            "div",
            { class: "kv" },
            h("span", { text: t("results.comparison.identityScope") }),
            h("b", { text: t("results.comparison.typeLevelScopeValue") }),
          )
        : null,
      h("div", { class: "kv" }, h("span", { text: t("results.comparison.elementTypeTechnical") }), h("b", { text: item.element_type ?? item.source_evidence?.element_type ?? "–" })),
      h("div", { class: "kv" }, h("span", { text: t("results.comparison.property") }), h("b", { text: item.property_name ? propertyLabel(item.property_name) : "–" })),
      item.direction && item.direction !== "not_applicable"
        ? h("div", { class: "kv" }, h("span", { text: t("results.comparison.direction") }), h("b", { text: directionLabel(item.direction) }))
        : null,
      h("div", { class: "kv" }, h("span", { text: t("results.comparison.outcome") }), h("b", { text: revisionChange ? t("results.comparison.revisionChange") : comparisonStateLabel(item.comparison_state) })),
      pairRevisions
        ? h("div", { class: "kv" }, h("span", { text: t("results.comparison.revision") }), h("b", { text: pairRevisions }))
        : null,
      item.revision_pair
        ? h("div", { class: "kv" }, h("span", { text: t("results.comparison.revisionOrder") }), h("b", { text: item.revision_pair.revision_order_known ? t("results.comparison.revisionOrderKnown") : t("results.comparison.revisionOrderUnknown") }))
        : null,
      duplicateSubmission
        ? h("div", { class: "kv" }, h("span", { text: t("results.comparison.submissionDates") }), h("b", { text: `${duplicateSubmissionEvidence?.source?.submission_date ?? "–"}  →  ${duplicateSubmissionEvidence?.target?.submission_date ?? "–"}` }))
        : null,
      duplicateSubmission && typeof duplicateSubmissionJaccard === "number"
        ? h("div", { class: "kv" }, h("span", { text: t("results.comparison.structureSimilarity") }), h("b", { text: `${duplicateSubmissionJaccard.toFixed(4)} (${t("results.comparison.structureFloor")} ${(duplicateSubmissionIdentity?.structural_floor ?? 0).toFixed(2)})` }))
        : null,
      duplicateSubmission
        ? h("div", { class: "kv" }, h("span", { text: t("results.comparison.drawingIdentity") }), h("b", { text: duplicateSubmissionPrinted ?? t("results.comparison.drawingIdentityNotAuthoritative") }))
        : null,
      h("div", { class: "kv" }, h("span", { text: t("results.comparison.raw") }), h("b", { text: `${comparisonReading(item, "source")}  →  ${comparisonReading(item, "target")}` })),
      h("div", { class: "kv" }, h("span", { text: t("results.comparison.technicalExplanation") }), h("b", { text: comparisonReasonLabel(item) })),
      h("div", { class: "kv" }, h("span", { text: t("results.comparison.uncertainty") }), h("b", { text: note })),
      h(
        "details",
        { class: "technical-record" },
        h("summary", { text: technicalLabel() }),
        h(
          "div",
          { class: "stack" },
          h("div", { class: "kv" }, h("span", { text: "comparison_state" }), h("b", { text: item.comparison_state || "–" })),
          h("div", { class: "kv" }, h("span", { text: "outcome" }), h("b", { text: item.outcome || "–" })),
          h("div", { class: "kv" }, h("span", { text: "evidence_authority" }), h("b", { text: item.evidence_authority || "–" })),
          h("div", { class: "kv" }, h("span", { text: "property_name" }), h("b", { text: item.property_name || "–" })),
          h("div", { class: "kv" }, h("span", { text: "skill_id" }), h("b", { text: item.skill_id || "–" })),
          h("div", { class: "kv" }, h("span", { text: "skill_version" }), h("b", { text: item.skill_version || "–" })),
          h("div", { class: "kv" }, h("span", { text: "reason" }), h("b", { text: item.reason || "–" })),
          revisionRefusalReason
            ? h("div", { class: "kv" }, h("span", { text: "revision_pair_refusal" }), h("b", { text: revisionRefusalReason }))
            : null,
        ),
      ),
    ),
    h("div", { class: "comparison-panes" }, sourcePane.host, targetPane.host),
  );
  openModal({
    title: t("results.comparison.detailTitle", { id: item.comparison_id }),
    body,
    wide: true,
    onClose: () => {
      sourcePane.pane.destroy();
      targetPane.pane.destroy();
    },
  });
}


// ---------------------------------------------------------------------------
// DEV-only general dimension-annotation evidence (Phase 18)
//
// This is deliberately additive: it does not change the Findings or Comparisons
// views, and it never presents an annotation as an admitted comparison. The
// backend refuses the command in the production installed distribution.
// ---------------------------------------------------------------------------

function dimensionInspectionAvailable(): boolean {
  const diagnostics = state.diagnostics;
  return Boolean(
    diagnostics &&
      (diagnostics.installed_dev === true ||
        diagnostics.distribution === "portable" ||
        state.v2DevAvailable),
  );
}

function dimensionStageLabel(stage: string): string {
  switch (stage) {
    case "dimension_annotation":
      return t("results.dimension.stage.annotation");
    case "geometric_association":
      return t("results.dimension.stage.association");
    case "note_bound_local_detail":
      return t("results.dimension.stage.noteBound");
    default:
      return t("common.unknown");
  }
}

function dimensionStatusLabel(status: string): string {
  switch (status) {
    case "supported":
      return t("results.dimension.status.supported");
    case "partial":
      return t("results.dimension.status.partial");
    case "ambiguous":
      return t("results.dimension.status.ambiguous");
    case "refused":
      return t("results.dimension.status.refused");
    case "observed":
      return t("results.dimension.status.observed");
    default:
      return t("common.unknown");
  }
}

function dimensionViewAssignmentLabel(assignment: string): string {
  switch (assignment) {
    case "page_scope":
      return t("results.dimension.assignment.page");
    case "frame_containment":
      return t("results.dimension.assignment.frame");
    case "local_declaration":
    case "local_clear_margin":
    case "local_scale_agreement":
      return t("results.dimension.assignment.local");
    case "ambiguous_local":
    case "ambiguous_frame":
      return t("results.dimension.assignment.ambiguous");
    default:
      return t("results.dimension.assignment.unknown");
  }
}

function dimensionUnitStatusLabel(status: string): string {
  switch (status) {
    case "explicit_drawing_declaration":
    case "explicit_note_notation":
      return t("results.dimension.unitExplicit");
    case "inferred_construction_mm_convention":
      return t("results.dimension.unitInferred");
    default:
      return t("results.dimension.unitUnresolved");
  }
}

function dimensionKindLabel(kind: string): string {
  switch (kind) {
    case "linear_dimension":
      return t("results.dimension.kind.linear");
    case "unclassified_numeric_annotation":
    case "unclassified_annotation":
      return t("results.dimension.kind.unclassified");
    default:
      return t("common.unknown");
  }
}

function dimensionCrossViewStatus(item: DimensionAnnotationRecord): string | null {
  const evidence = item.evidence;
  const payload =
    evidence && typeof evidence["geometric_subject"] === "object"
      ? (evidence["geometric_subject"] as Record<string, unknown>)
      : null;
  const cross =
    payload && typeof payload["cross_view_correspondence"] === "object"
      ? (payload["cross_view_correspondence"] as Record<string, unknown>)
      : null;
  if (!cross) return null;
  if (cross["correspondence_admitted"] === true) {
    return t("results.dimension.crossViewAdmitted");
  }
  if (cross["region_correspondence_admitted"] === true) {
    return t("results.dimension.crossViewRegion");
  }
  return t("results.dimension.crossViewWithheld");
}

function dimensionGroupKey(item: DimensionAnnotationRecord): string {
  const note = item.note_binding?.note_text;
  if (typeof note === "string" && note.trim()) return `note:${note}`;
  return `${dimensionStageLabel(item.stage)} \u00b7 ${dimensionStatusLabel(item.status)}`;
}

function dimensionSubjectEvidence(item: DimensionAnnotationRecord): {
  stage: string | null;
  semantic: Record<string, unknown> | null;
  status: string;
  label: string | null;
} {
  const evidence = item.evidence;
  const payload =
    evidence && typeof evidence["geometric_subject"] === "object"
      ? (evidence["geometric_subject"] as Record<string, unknown>)
      : null;
  const semantic =
    payload && typeof payload["semantic_subject"] === "object"
      ? (payload["semantic_subject"] as Record<string, unknown>)
      : null;
  const stage =
    payload && typeof payload["stage"] === "string"
      ? (payload["stage"] as string)
      : null;
  const category =
    semantic && typeof semantic["category"] === "string"
      ? (semantic["category"] as string)
      : null;
  const identifier =
    semantic && typeof semantic["identifier"] === "string"
      ? (semantic["identifier"] as string)
      : null;
  return {
    stage,
    semantic,
    status: semantic
      ? t("results.dimension.semanticQualified")
      : t("results.dimension.semanticWithheld"),
    label: identifier ? `${identifier}${category ? ` (${category})` : ""}` : null,
  };
}

function dimensionEvidenceSection(
  contract: NonNullable<typeof state.contract>,
): HTMLElement | null {
  if (!dimensionInspectionAvailable()) return null;
  const project = selectedProject();
  if (!project) return null;
  const body = h("div", { class: "card-body stack" });
  const status = h("div", { class: "hint" });
  let loaded = false;
  let loading = false;

  const load = async (force = false) => {
    if (loading || (loaded && !force)) return;
    if (!projectionRunIsCurrent(contract)) {
      status.textContent = t("results.projection.runChanged");
      return;
    }
    loading = true;
    status.textContent = t("results.dimension.loading");
    try {
      const response = await api.dimensionAnnotations(project.id);
      if (state.contract !== contract || !projectionRunIsCurrent(contract)) {
        status.textContent = t("results.projection.runChanged");
        return;
      }
      loaded = true;
      render(response);
    } catch (e) {
      status.textContent = `${t("results.dimension.unavailable")}: ${errorMessage(e)}`;
    } finally {
      loading = false;
    }
  };

  const render = (response: DimensionAnnotationResponse) => {
    clear(body);
    if (!response.available) {
      body.appendChild(
        h("div", { class: "callout info" }, icon("info", 16), h("span", {
          text: response.reason || t("results.dimension.unavailable"),
        })),
      );
      return;
    }
    const items = response.annotations ?? [];
    const counts = response.counts?.by_stage ?? {};
    const summary = h("div", { class: "row wrap", style: { gap: "8px" } });
    summary.appendChild(
      h("span", { class: "badge plain", text: `${t("results.dimension.totalEvidence")}: ${formatNumber(items.length)}` }),
    );
    for (const status of ["supported", "observed", "ambiguous", "refused", "partial"]) {
      const count = items.filter((item) => item.status === status).length;
      if (count > 0) {
        summary.appendChild(
          h("span", { class: "badge plain", text: `${dimensionStatusLabel(status)}: ${formatNumber(count)}` }),
        );
      }
    }
    for (const [stage, stages] of Object.entries(counts)) {
      const total = Object.values(stages).reduce((sum, n) => sum + Number(n), 0);
      summary.appendChild(
        h("span", { class: "badge plain", text: `${dimensionStageLabel(stage)}: ${formatNumber(total)}` }),
      );
    }
    if (response.counts?.views_total != null) {
      summary.appendChild(
        h("span", {
          class: "badge plain",
          text: `${t("results.dimension.viewCount")}: ${formatNumber(response.counts.views_total)}`,
        }),
      );
    }
    const ambiguousViewScale = items.filter(
      (item) => item.view_scale_status === "ambiguous",
    ).length;
    if (ambiguousViewScale > 0) {
      summary.appendChild(
        h("span", {
          class: "badge plain",
          text: `${t("results.dimension.scaleAmbiguous")}: ${formatNumber(ambiguousViewScale)}`,
        }),
      );
    }
    const unresolvedUnit = items.filter(
      (item) => item.unit_status === "unresolved",
    ).length;
    if (unresolvedUnit > 0) {
      summary.appendChild(
        h("span", {
          class: "badge plain",
          text: `${t("results.dimension.unitUnresolved")}: ${formatNumber(unresolvedUnit)}`,
        }),
      );
    }
    body.appendChild(summary);
    if (items.length === 0) {
      body.appendChild(h("div", { class: "hint", text: t("results.dimension.empty") }));
      return;
    }
    const groups = new Map<string, DimensionAnnotationRecord[]>();
    for (const item of items) {
      const key = dimensionGroupKey(item);
      const group = groups.get(key) ?? [];
      group.push(item);
      groups.set(key, group);
    }
    const ordered = Array.from(groups.entries()).sort(([a], [b]) => a.localeCompare(b));
    let shown = 0;
    for (const [key, group] of ordered) {
      const groupHead = h(
        "div",
        { class: "row wrap", style: { gap: "6px", marginTop: "8px" } },
        h("b", { text: key }),
        h("span", { class: "badge plain", text: `${group.length}` }),
      );
      body.appendChild(groupHead);
      const table = h("table", { class: "data" });
      const head = h("thead");
      const headRow = h("tr");
      for (const label of [
        t("results.dimension.printed"),
        t("results.dimension.stage"),
        t("results.dimension.status"),
        t("results.dimension.orientation"),
        t("results.dimension.line"),
        t("results.dimension.view"),
        t("results.dimension.scale"),
        t("results.dimension.unit"),
        t("results.dimension.association"),
        t("results.dimension.reason"),
      ]) {
        headRow.appendChild(h("th", { text: label }));
      }
      head.appendChild(headRow);
      table.appendChild(head);
      const tbody = h("tbody");
      for (const item of group) {
        if (shown >= 80) break;
        shown += 1;
        const row = h("tr", {
          class: "clickable",
          attrs: { tabindex: "0", role: "button" },
          on: {
            click: () => openDimensionAnnotationDetail(project.id, item),
            keydown: (e) => {
              const keyName = (e as KeyboardEvent).key;
              if (keyName === "Enter" || keyName === " ") {
                e.preventDefault();
                openDimensionAnnotationDetail(project.id, item);
              }
            },
          },
        });
        const association = item.note_binding
          ? t("results.dimension.note")
          : item.association
            ? associationStatusLabel(item.association.status as string | null | undefined)
            : "\u2013";
        row.appendChild(h("td", {}, h("b", { text: `${item.printed_text} ${orientationLabel(item.orientation as string | null | undefined)}` })));
        row.appendChild(h("td", { text: dimensionStageLabel(item.stage) }));
        row.appendChild(h("td", { text: dimensionStatusLabel(item.status) }));
        row.appendChild(h("td", { text: orientationLabel(item.orientation as string | null | undefined) }));
        row.appendChild(h("td", {
          text: item.dimension_line == null
            ? "\u2013"
            : `${formatDecimal(item.dimension_line, 1)} / ${formatDecimal(item.boundary0 ?? 0, 1)}\u2013${formatDecimal(item.boundary1 ?? 0, 1)}`,
        }));
        row.appendChild(h("td", {
          text: item.view?.heading
            || (item.view_key ? dimensionViewAssignmentLabel(item.view_assignment) : t("results.dimension.unknownView")),
        }));
        row.appendChild(h("td", {
          text: item.declared_scale_denominator
            ? `1:${item.declared_scale_denominator} (${item.scale_agreement ? t("results.dimension.scaleAgrees") : t("results.dimension.scaleUncertain")})`
            : item.view_scale_status === "ambiguous"
              ? t("results.dimension.scaleAmbiguous")
              : "\u2013",
        }));
        row.appendChild(h("td", {
          text: item.printed_unit
            ? `${item.printed_unit} \u00b7 ${dimensionUnitStatusLabel(item.unit_status)}`
            : dimensionUnitStatusLabel(item.unit_status),
        }));
        row.appendChild(h("td", { text: association }));
        row.appendChild(
          h("td", {
            class: "hint",
            text: localizeDimensionReason(item.reason) ?? t("results.dimension.reasonFallback"),
          }),
        );
        tbody.appendChild(row);
      }
      table.appendChild(tbody);
      body.appendChild(h("div", { class: "table-wrap" }, table));
      if (shown >= 80) {
        body.appendChild(h("div", { class: "hint", text: t("results.dimension.limit") }));
        break;
      }
    }
  };

  const reload = h(
    "button",
    { class: "btn ghost sm", on: { click: () => void load(true) } },
    icon("refresh", 14),
    t("results.dimension.reload"),
  );
  const loadButton = h(
    "button",
    { class: "btn sm", on: { click: () => void load(true) } },
    icon("search", 14),
    t("results.dimension.load"),
  );
  const card = h(
    "div",
    { class: "card", id: "dimension-evidence" },
    h(
      "div",
      { class: "card-head" },
      h(
        "div",
        {},
        h("h2", { text: t("results.dimension.title") }),
        h("div", { class: "sub", text: t("results.dimension.subtitle") }),
      ),
      h("div", { class: "row", style: { gap: "6px" } }, loadButton, reload),
    ),
    body,
    h("div", { class: "card-body" }, status),
  );
  card.appendChild(
    h("div", { class: "card-body hint", text: t("results.dimension.disclaimer") }),
  );
  // This DEV-only inspector can contain thousands of annotation rows. Loading
  // it eagerly on the Results render blocks the main thread while its JSON is
  // parsed and its tables are built, which delays every later IPC request
  // (including the contextual assistant). It is therefore explicit-load: the
  // existing button and reload control are unchanged, and the empty state says
  // so plainly.
  status.textContent = t("results.dimension.loadPrompt");
  return card;
}

function openDimensionAnnotationDetail(
  projectId: string,
  item: DimensionAnnotationRecord,
): void {
  const pane = new PdfPane({
    title: `${t("results.dimension.detailTitle")}: ${item.printed_text}`,
    role: "source",
  });
  const host = h("div", { class: "comparison-pane" }, pane.el);
  const region = item.region ?? item.text_bbox ?? [0, 0, 0, 0];
  const width = Math.max(1, region[2] - region[0]);
  const height = Math.max(1, region[3] - region[1]);
  const side: EvidenceSide = {
    role: "source",
    evidence_role: "dimension_annotation",
    observed_evidence: true,
    evidence_id: null,
    drawing_identifier: null,
    page_uid: item.page_uid,
    page_index: item.page_index,
    pdf: {
      rel_path: item.pdf_rel_path,
      content_sha256: null,
      size_bytes: null,
      available: Boolean(item.pdf_rel_path),
    },
    frame: item.frame ?? {},
    location: {
      status: "exact",
      reason: item.reason,
      rect: {
        x0: region[0],
        y0: region[1],
        x1: region[2],
        y1: region[3],
        width,
        height,
      },
      point: null,
      source_text: item.printed_text,
      native_span_anchor: null,
      confidence: null,
      provenance: { source: "dimension_annotation", annotation_key: item.annotation_key },
    },
  };
  if (item.pdf_rel_path) {
    pane.setEvidence([side], 0);
    void pane.load(projectId, item.pdf_rel_path).then(() => pane.focusActive());
  } else {
    pane.showEmpty(t("results.dimension.noPdf"), "");
  }

  const kv = (label: string, value: string | null | undefined) =>
    h("div", { class: "kv" }, h("span", { text: label }), h("b", { text: value ?? "\u2013" }));
  const jsonBlock = (label: string, value: unknown) =>
    value == null
      ? null
      : h(
          "div",
          { class: "stack" },
          h("div", { class: "kv" }, h("span", { text: label }), h("b", { text: "" })),
          h("pre", { class: "hint", text: JSON.stringify(value, null, 2) }),
        );
  const subjectEvidence = dimensionSubjectEvidence(item);
  const body = h(
    "div",
    { class: "stack comparison-detail" },
    h(
      "div",
      { class: "row wrap", style: { gap: "6px" } },
      h("span", { class: "badge plain", text: dimensionStageLabel(item.stage) }),
      h("span", { class: "badge plain", text: dimensionStatusLabel(item.status) }),
      h("span", { class: "badge plain", text: item.orientation }),
      item.comparison_eligible
        ? h("span", { class: "badge plain", text: t("results.dimension.comparable") })
        : h("span", { class: "badge plain", text: t("results.dimension.notComparable") }),
    ),
    h("div", { class: "callout info" }, icon("info", 16), h("span", { text: t("results.dimension.disclaimer") })),
    h(
      "div",
      { class: "stack" },
      kv(t("results.dimension.printed"), `${item.printed_text} (${item.printed_value})`),
      kv(t("results.dimension.page"), `${item.pdf_rel_path ?? "\u2013"} \u00b7 ${item.page_index ?? "\u2013"}`),
      kv(t("results.dimension.line"), item.dimension_line == null ? null : formatDecimal(item.dimension_line, 2)),
      kv(
        t("results.dimension.boundaries"),
        item.boundary0 == null || item.boundary1 == null
          ? null
          : `${formatDecimal(item.boundary0, 2)} \u2013 ${formatDecimal(item.boundary1, 2)}`,
      ),
      kv(t("results.dimension.span"), item.span_pt == null ? null : `${formatDecimal(item.span_pt, 3)} pt`),
      kv(
        t("results.dimension.scale"),
        item.declared_scale_denominator ? `1:${item.declared_scale_denominator}` : null,
      ),
      kv(t("results.dimension.viewHeading"), item.view?.heading),
      kv(
        t("results.dimension.viewAssignment"),
        dimensionViewAssignmentLabel(item.view_assignment),
      ),
      kv(
        t("results.dimension.applicableScales"),
        item.applicable_scales?.length
          ? item.applicable_scales.map((scale) => `1:${scale}`).join(", ")
          : null,
      ),
      kv(t("results.dimension.viewScaleStatus"), scaleStatusLabel(item.view_scale_status)),
      kv(t("results.dimension.scaleAuthority"), scaleAuthorityLabel(item.scale_authority)),
      kv(
        t("results.dimension.unit"),
        item.printed_unit
          ? `${item.printed_unit} \u00b7 ${dimensionUnitStatusLabel(item.unit_status)}`
          : dimensionUnitStatusLabel(item.unit_status),
      ),
      kv(t("results.dimension.kind"), dimensionKindLabel(item.annotation_kind)),
      kv(t("results.dimension.propertyStatus"), propertyStatusLabel(item.property_status)),
      kv(
        t("results.dimension.scaleError"),
        item.scale_error == null ? null : `${formatDecimal(item.scale_error * 100, 3)} %`,
      ),
      kv(t("results.dimension.property"), propertyLabel(item.property_name)),
      kv(t("results.dimension.elementType"), item.element_type ? elementTypeLabel(item.element_type) : null),
      kv(t("results.dimension.identityScope"), item.identity_scope ? identityScopeLabel(item.identity_scope) : null),
      kv(t("results.dimension.evidenceStage"), subjectEvidence.stage),
      kv(t("results.dimension.semanticSubject"), subjectEvidence.label),
      kv(t("results.dimension.semanticStatus"), subjectEvidence.status),
      kv(t("results.dimension.crossViewStatus"), dimensionCrossViewStatus(item)),
      kv(
        t("results.dimension.reason"),
        localizeDimensionReason(item.reason) ?? t("results.dimension.reasonFallback"),
      ),
    ),
    jsonBlock(technicalLabel(), { reason: item.reason, property_name: item.property_name }),
    jsonBlock(t("results.dimension.terminations"), item.termination),
    jsonBlock(t("results.dimension.association"), item.association),
    jsonBlock(t("results.dimension.semanticEvidence"), subjectEvidence.semantic),
    jsonBlock(t("results.dimension.note"), item.note_binding),
    jsonBlock(t("results.dimension.alternatives"), item.alternatives),
    h("div", { class: "comparison-panes" }, host),
  );
  openModal({
    title: `${t("results.dimension.detailTitle")} \u00b7 ${item.printed_text} ${orientationLabel(item.orientation as string | null | undefined)}`,
    body,
    wide: true,
    onClose: () => pane.destroy(),
  });
}


// ---------------------------------------------------------------------------
// Phase 20/23 — printed view-to-view reference evidence (read-only, MAIN).
//
// This is intentionally separate from Findings and Comparisons. An admitted
// link is a navigation/context relationship: printed callout -> unique printed
// target view. A target type-level subject may be shown; no property comparison
// is written here.
// ---------------------------------------------------------------------------

function viewReferencePropertyName(name: string): string {
  return propertyLabel(name);
}

function drawingSetSideToEvidence(
  side: DrawingSetReviewSide,
  role: "source" | "target",
  occurrence: DrawingSetReviewOccurrence,
): EvidenceSide {
  const box =
    role === "source"
      ? unionBox(side.evidence_bbox, side.marker_bbox)
      : unionBox(side.heading_bbox, side.evidence_bbox);
  const width = box ? Math.max(1, box[2] - box[0]) : 0;
  const height = box ? Math.max(1, box[3] - box[1]) : 0;
  return {
    role,
    evidence_role: "drawing_set_reference",
    observed_evidence: Boolean(box),
    evidence_id: occurrence.reference_id,
    drawing_identifier: side.drawing_identifier,
    reference_identifier: role === "target" ? occurrence.printed_reference : null,
    marker_label: side.marker_label,
    page_uid: side.page_uid,
    page_index: side.page_index,
    pdf: {
      rel_path: side.rel_path,
      content_sha256: side.sha256,
      size_bytes: side.size_bytes,
      available: Boolean(side.rel_path),
    },
    frame: side.frame ?? {},
    location: box
      ? {
          status: "exact",
          reason:
            role === "source"
              ? t("results.reference.sourceEvidence")
              : t("results.reference.targetEvidence"),
          rect: { x0: box[0], y0: box[1], x1: box[2], y1: box[3], width, height },
          point: null,
          source_text: side.source_text ?? occurrence.printed_reference,
          native_span_anchor: null,
          confidence: null,
          provenance: { source: "drawing_set_review", reference_id: String(occurrence.reference_id) },
        }
      : {
          status: "sheet_only",
          reason:
            role === "source"
              ? t("results.reference.noTargetBox")
              : t("results.drawingSet.targetViewMissing"),
          rect: null,
          point: null,
          source_text: side.source_text ?? occurrence.printed_reference,
          native_span_anchor: null,
          confidence: null,
          provenance: { source: "drawing_set_review", reference_id: String(occurrence.reference_id) },
        },
  };
}

function openDrawingSetOccurrence(
  projectId: string,
  group: DrawingSetReviewGroup,
  occurrence: DrawingSetReviewOccurrence,
): void {
  const sourceSide = drawingSetSideToEvidence(occurrence.source, "source", occurrence);
  const sourcePane = comparisonPane(
    projectId,
    sourceSide,
    `${t("results.drawingSet.source")}: ${occurrence.source.drawing_identifier ?? "–"}`,
    "source",
    true,
  );
  const targetNavigable =
    occurrence.target !== null &&
    occurrence.target.pdf_available &&
    Boolean(occurrence.target.rel_path) &&
    occurrence.target.page_index != null &&
    occurrence.target_availability === "supplied_exact";
  let targetPane: { host: HTMLElement; pane: PdfPane } | null = null;
  if (targetNavigable && occurrence.target) {
    targetPane = comparisonPane(
      projectId,
      drawingSetSideToEvidence(occurrence.target, "target", occurrence),
      `${t("results.drawingSet.target")}: ${occurrence.target.drawing_identifier ?? "–"}`,
      "target",
      true,
    );
  }
  const kv = (label: string, value: string | number | null | undefined) =>
    h("div", { class: "kv" }, h("span", { text: label }), h("b", { text: value == null ? "–" : String(value) }));
  let targetNote = t("results.drawingSet.targetUnresolvedNote");
  if (occurrence.target_availability === "supplied_variant_only") {
    targetNote = t("results.drawingSet.targetVariant");
  } else if (occurrence.target_availability === "ambiguous_multiple_supplied") {
    targetNote = t("results.drawingSet.targetAmbiguousNote");
  } else if (occurrence.target_availability === "not_supplied") {
    targetNote = t("results.drawingSet.targetNotSupplied");
  } else if (occurrence.target_availability === "supplied_exact") {
    if (
      occurrence.target_view_status === "not_applicable" ||
      occurrence.target_view_status === "ambiguous"
    ) {
      targetNote = t("results.drawingSet.targetViewAmbiguousNote");
    } else if (
      occurrence.target_view_status === "resolved_unique" &&
      occurrence.target?.heading_bbox
    ) {
      targetNote = t("results.drawingSet.targetViewPresent");
    } else {
      targetNote = t("results.drawingSet.targetViewMissing");
    }
  }
  const body = h(
    "div",
    { class: "stack comparison-detail" },
    h(
      "div",
      { class: "row wrap", style: { gap: "6px" } },
      h("span", { class: "badge plain", text: engineText(group, "category_title") }),
      h("span", { class: "badge plain", text: drawingSetEvidenceStateLabel(group.evidence_state) }),
      h("span", { class: "badge plain", text: drawingSetAvailabilityLabel(occurrence.target_availability) }),
    ),
    h("div", { class: "callout info" }, icon("info", 16), h("span", { text: targetNote })),
    h(
      "div",
      { class: "stack" },
      kv(t("results.drawingSet.occurrence"), `#${occurrence.reference_id}`),
      kv(t("results.reference.printedReference"), occurrence.printed_reference),
      kv(t("results.drawingSet.source"), `${occurrence.source.drawing_identifier ?? "–"} · ${occurrence.source.page_index != null ? occurrence.source.page_index + 1 : "–"}`),
      kv(t("results.drawingSet.target"), `${occurrence.target?.drawing_identifier ?? occurrence.printed_reference} (${drawingSetAvailabilityLabel(occurrence.target_availability)})`),
      kv(t("results.reference.targetView"), occurrence.target?.heading ?? "–"),
      kv(t("results.drawingSet.checked"), engineText(group, "checked")),
      kv(t("results.drawingSet.why"), engineText(group, "why")),
      kv(t("results.drawingSet.resolveWith"), engineText(group, "resolve_with")),
      kv(t("results.reference.calloutBox"), occurrence.marker_bbox?.map((value) => value.toFixed(1)).join(", ") ?? null),
      kv(t("results.reference.referenceTextBox"), occurrence.source.evidence_bbox?.map((value) => value.toFixed(1)).join(", ") ?? null),
      kv(t("results.drawingSet.technicalReason"), group.technical_reason),
    ),
    h(
      "div",
      { class: "comparison-panes" },
      sourcePane.host,
      targetPane ? targetPane.host : null,
    ),
  );
  openModal({
    title: `${t("results.drawingSet.occurrence")} · ${occurrence.printed_reference}`,
    body,
    wide: true,
    onClose: () => {
      sourcePane.pane.destroy();
      targetPane?.pane.destroy();
    },
  });
}

function openDrawingSetGroup(projectId: string, group: DrawingSetReviewGroup): void {
  const table = h("table", { class: "data" });
  const head = h("thead");
  const headRow = h("tr");
  for (const label of [
    t("results.drawingSet.occurrence"),
    t("results.drawingSet.source"),
    t("results.drawingSet.target"),
    t("results.reference.targetView"),
  ]) {
    headRow.appendChild(h("th", { text: label }));
  }
  head.appendChild(headRow);
  table.appendChild(head);
  const tbody = h("tbody");
  for (const occurrence of group.occurrences) {
    const row = h("tr", {
      class: "clickable",
      attrs: { tabindex: "0", role: "button" },
      on: {
        click: () => openDrawingSetOccurrence(projectId, group, occurrence),
        keydown: (e) => {
          const keyName = (e as KeyboardEvent).key;
          if (keyName === "Enter" || keyName === " ") {
            e.preventDefault();
            openDrawingSetOccurrence(projectId, group, occurrence);
          }
        },
      },
    });
    row.appendChild(
      h("td", {}, h("b", { text: `#${occurrence.reference_id}` }), h("div", { class: "hint", text: occurrence.printed_marker_label ? `${t("results.reference.printedReference")}: ${occurrence.printed_marker_label}` : occurrence.printed_reference })),
    );
    row.appendChild(
      h("td", { text: `${occurrence.source.drawing_identifier ?? "–"} · ${occurrence.source.page_index != null ? occurrence.source.page_index + 1 : "–"}` }),
    );
    row.appendChild(
      h("td", { text: `${occurrence.target?.drawing_identifier ?? occurrence.printed_reference} · ${drawingSetAvailabilityLabel(occurrence.target_availability)}` }),
    );
    row.appendChild(h("td", { text: occurrence.target?.heading ?? "–" }));
    tbody.appendChild(row);
  }
  table.appendChild(tbody);
  const kv = (label: string, value: string | number | null | undefined) =>
    h("div", { class: "kv" }, h("span", { text: label }), h("b", { text: value == null ? "–" : String(value) }));
  const body = h(
    "div",
    { class: "stack comparison-detail" },
    h(
      "div",
      { class: "row wrap", style: { gap: "6px" } },
      h("span", { class: "badge plain", text: engineText(group, "category_title") }),
      h("span", { class: "badge plain", text: drawingSetEvidenceStateLabel(group.evidence_state) }),
      h("span", { class: "badge plain", text: drawingSetAvailabilityLabel(group.target_availability) }),
      h("span", {
        class: "badge plain",
        text: drawingSetReviewStatusLabel(group.review_status),
      }),
    ),
    h("div", { class: "callout info" }, icon("info", 16), h("span", { text: engineText(group, "summary") })),
    h(
      "div",
      { class: "stack" },
      kv(t("results.drawingSet.checked"), engineText(group, "checked")),
      kv(t("results.drawingSet.why"), engineText(group, "why")),
      kv(t("results.drawingSet.resolveWith"), engineText(group, "resolve_with")),
      kv(t("results.drawingSet.technicalReason"), group.technical_reason),
      kv(
        t("results.drawingSet.group.targetLabel"),
        group.target_drawing_identifiers.length
          ? group.target_drawing_identifiers.join(", ")
          : group.normalized_target_identifier ?? group.target_drawing_identifier,
      ),
      kv(t("results.drawingSet.group.sourceCountLabel"), group.source_drawing_count),
      kv(t("results.drawingSet.group.occurrenceCountLabel"), group.occurrence_count),
    ),
    h("h3", { text: t("results.drawingSet.occurrences") }),
    h("div", { class: "table-wrap" }, table),
  );
  openModal({
    title: `${t("results.drawingSet.groupTitle")} · ${engineText(group, "title")}`,
    body,
    wide: true,
  });
}

function drawingSetReviewBlock(projectId: string, review: DrawingSetReviewResponse): HTMLElement {
  const counts = review.counts ?? {};
  const summary = h("div", { class: "row wrap", style: { gap: "8px" } });
  for (const [key, label] of [
    ["supplied_drawings", "results.drawingSet.counts.supplied"],
    ["distinct_printed_target_identifiers", "results.drawingSet.counts.referenced"],
    ["distinct_targets_supplied_exact", "results.drawingSet.counts.suppliedExact"],
    ["distinct_targets_not_supplied", "results.drawingSet.counts.notSupplied"],
    ["not_supplied_source_drawing_count", "results.drawingSet.counts.notSuppliedSources"],
    ["not_supplied_location_count", "results.drawingSet.counts.notSuppliedLocations"],
    ["distinct_targets_ambiguous_identifier", "results.drawingSet.counts.ambiguous"],
    ["ambiguous_reference_records", "results.drawingSet.counts.ambiguousRecords"],
    ["callout_reference_records", "results.drawingSet.counts.callouts"],
    ["references_resolved_total", "results.drawingSet.counts.resolved"],
    ["view_links_admitted", "results.drawingSet.counts.viewResolved"],
    ["document_references_resolved", "results.drawingSet.counts.documentResolved"],
    ["references_needing_review", "results.drawingSet.counts.needsReview"],
    ["review_groups", "results.drawingSet.counts.groups"],
  ] as const) {
    if (counts[key] != null) {
      summary.appendChild(
        h("span", { class: "badge plain", text: `${t(label)}: ${formatNumber(counts[key])}` }),
      );
    }
  }
  const block = h(
    "div",
    { class: "stack", style: { marginBottom: "12px" } },
    h("div", { class: "row wrap", style: { gap: "6px", alignItems: "center" } }, h("h3", { text: t("results.drawingSet.summary") })),
    summary,
    counts.accounted_reference_records != null && counts.evaluated_reference_records != null
      ? h("div", {
          class: "hint",
          text: t("results.drawingSet.reconciliation", {
            accounted: formatNumber(counts.accounted_reference_records),
            evaluated: formatNumber(counts.evaluated_reference_records),
          }),
        })
      : null,
    h("div", { class: "callout info" }, icon("info", 16), h("span", { text: engineList(review.limitations, review.limitations_en)[0] ?? "" })),
  );
  const activeCategories = review.categories.filter((category) => category.group_count > 0);
  if (!activeCategories.length) {
    block.appendChild(h("div", { class: "hint", text: t("results.drawingSet.noGroups") }));
  }
  for (const category of activeCategories) {
    const groups = review.groups.filter((group) => group.category === category.category);
    const details = h(
      "details",
      category.priority <= 3 ? { attrs: { open: "open" }, style: { marginTop: "6px" } } : { style: { marginTop: "6px" } },
    );
    details.appendChild(
      h(
        "summary",
        { text: `${engineText(category, "title")} · ${t("results.drawingSet.groupCount", { n: formatNumber(category.group_count) })} · ${t("results.drawingSet.occurrenceCount", { n: formatNumber(category.occurrence_count) })}` },
      ),
    );
    details.appendChild(
      h("div", { class: "hint", text: engineText(category, "description") }),
    );
    const table = h("table", { class: "data" });
    const head = h("thead");
    const headRow = h("tr");
    for (const label of [
      t("results.drawingSet.header.group"),
      t("results.drawingSet.header.availability"),
      t("results.drawingSet.header.occurrences"),
      t("results.drawingSet.header.sources"),
    ]) {
      headRow.appendChild(h("th", { text: label }));
    }
    head.appendChild(headRow);
    table.appendChild(head);
    const tbody = h("tbody");
    for (const group of groups) {
      const row = h("tr", {
        class: "clickable",
        attrs: { tabindex: "0", role: "button" },
        on: {
          click: () => openDrawingSetGroup(projectId, group),
          keydown: (e) => {
            const keyName = (e as KeyboardEvent).key;
            if (keyName === "Enter" || keyName === " ") {
              e.preventDefault();
              openDrawingSetGroup(projectId, group);
            }
          },
        },
      });
      row.appendChild(h("td", {}, h("b", { text: engineText(group, "title") }), h("div", { class: "hint", text: engineText(group, "summary") })));
      row.appendChild(h("td", { text: drawingSetAvailabilityLabel(group.target_availability) }));
      row.appendChild(h("td", { text: formatNumber(group.occurrence_count) }));
      row.appendChild(h("td", { text: formatNumber(group.source_drawing_count) }));
      tbody.appendChild(row);
    }
    table.appendChild(tbody);
    details.appendChild(h("div", { class: "table-wrap" }, table));
    block.appendChild(details);
  }
  const limitations = h(
    "details",
    { style: { marginTop: "8px" } },
    h("summary", { text: `${t("results.drawingSet.limitations")} (${review.limitations.length})` }),
  );
  const list = h("ul", { class: "stack" });
  for (const limitation of engineList(review.limitations, review.limitations_en)) {
    list.appendChild(h("li", { text: limitation }));
  }
  limitations.appendChild(list);
  block.appendChild(limitations);
  return block;
}

function viewReferenceSubjectLabel(group: ViewReferenceGroup): string {
  if (!group.element_type && !group.note_text) {
    return t("results.reference.groupNoSubject");
  }
  const type = group.element_type ? elementTypeLabel(group.element_type) : "\u2013";
  return group.note_text ? `${type} \u00b7 ${group.note_text}` : type;
}

function viewReferencePropertiesLabel(properties: ViewReferenceGroup["properties"]): string {
  if (!properties.length) return "\u2013";
  return properties
    .map((property) => `${viewReferencePropertyName(property.name)}: ${property.value}${property.unit ? ` ${property.unit}` : ""}`)
    .join(" \u00b7 ");
}

function unionBox(
  a: [number, number, number, number] | null | undefined,
  b: [number, number, number, number] | null | undefined,
): [number, number, number, number] | null {
  if (!a) return b ?? null;
  if (!b) return a;
  return [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])];
}

function targetHeadingKindLabel(kind: string | null | undefined): string {
  switch (kind) {
    case "section_marker_bubble":
      return t("results.reference.headingKind.markerBubble");
    case "printed_detail_label":
      return t("results.reference.headingKind.detailLabel");
    case "printed_view_label":
      return t("results.reference.headingKind.viewLabel");
    case "bare_marker_bubble":
      return t("results.reference.headingKind.bareMarker");
    case "unresolved":
      return t("results.reference.headingKind.unresolved");
    default:
      return t("results.reference.headingKind.unknown");
  }
}

function viewReferenceSide(link: ViewReferenceLinkRecord, role: "source" | "target"): EvidenceSide {
  const side = role === "source" ? link.source : link.target;
  const subject = role === "target" ? link.target_subjects[0] : link.source_subjects[0];
  const headingBox = link.target.heading_bbox;
  const noteBox = subject?.bbox ?? null;
  const noteIsLocal =
    headingBox &&
    noteBox &&
    Math.abs(noteBox[0] - headingBox[2]) <= 260 &&
    Math.abs((noteBox[1] + noteBox[3]) / 2 - (headingBox[1] + headingBox[3]) / 2) <= 24;
  const box =
    role === "source"
      ? unionBox(link.marker_bbox, link.evidence_bbox) ?? subject?.bbox ?? side.heading_bbox ?? null
      : noteIsLocal
        ? unionBox(headingBox, noteBox)
        : headingBox ?? noteBox ?? side.heading_bbox ?? null;
  const width = box ? Math.max(1, box[2] - box[0]) : 0;
  const height = box ? Math.max(1, box[3] - box[1]) : 0;
  return {
    role,
    evidence_role: "view_reference",
    observed_evidence: Boolean(box),
    evidence_id: null,
    drawing_identifier: side.drawing_identifier,
    marker_label: role === "source" ? link.printed_marker_label : null,
    page_uid: side.page_uid,
    page_index: side.page_index,
    pdf: {
      rel_path: side.rel_path,
      content_sha256: side.sha256,
      size_bytes: side.size_bytes,
      available: Boolean(side.rel_path),
    },
    frame: side.frame ?? {},
    location: box
      ? {
          status: "exact",
          reason: role === "source"
            ? t("results.reference.sourceEvidence")
            : t("results.reference.targetEvidence"),
          rect: { x0: box[0], y0: box[1], x1: box[2], y1: box[3], width, height },
          point: null,
          source_text: link.printed_marker_label,
          native_span_anchor: null,
          confidence: null,
          provenance: { source: "view_reference", link_key: link.link_key },
        }
      : {
          status: "sheet_only",
          reason: t("results.reference.noTargetBox"),
          rect: null,
          point: null,
          source_text: link.printed_marker_label,
          native_span_anchor: null,
          confidence: null,
          provenance: { source: "view_reference", link_key: link.link_key },
        },
  };
}

function stageFStatusLabel(link: ViewReferenceLinkRecord): string | null {
  const stageF = link.stage_f;
  if (!stageF) return null;
  if (stageF.correspondence_admitted) return t("results.reference.stageF.status.subject");
  switch (stageF.status) {
    case "view_and_component_correspondence_admitted_property_pair_withheld":
      return t("results.reference.stageF.status.component");
    case "region_or_assembly_correspondence_admitted":
    case "withheld_source_and_target_components_differ":
      return t("results.reference.stageF.status.region");
    default:
      return t("results.reference.stageF.status.withheld");
  }
}

function sourcePointerStatusLabel(link: ViewReferenceLinkRecord): string | null {
  const pointer = link.stage_f?.source_pointer;
  if (!pointer) return null;
  switch (pointer.status) {
    case "localized_component":
      return t("results.reference.sourcePointer.component");
    case "localized_region":
      return t("results.reference.sourcePointer.region");
    case "ambiguous_source_components":
      return t("results.reference.sourcePointer.ambiguous");
    case "pointer_not_on_native_geometry":
      return t("results.reference.sourcePointer.unlocalized");
    case "pointer_missing":
      return t("results.reference.sourcePointer.none");
    default:
      return null;
  }
}

function sourcePointerDetail(link: ViewReferenceLinkRecord): string {
  const pointer = link.stage_f?.source_pointer;
  if (!pointer) return "";
  const parts: string[] = [];
  if (typeof pointer.component_count === "number") {
    parts.push(`${t("results.reference.sourcePointer.componentCount")}: ${pointer.component_count}`);
  }
  if (pointer.region_bbox) {
    parts.push(
      pointer.region_bbox.map((value) => value.toFixed(1)).join(", "),
    );
  }
  return parts.length ? ` · ${parts.join(" · ")}` : "";
}

function openViewReferenceDetail(projectId: string, link: ViewReferenceLinkRecord): void {
  const sourcePane = comparisonPane(
    projectId,
    viewReferenceSide(link, "source"),
    `${t("results.reference.source")}: ${link.source.drawing_identifier ?? "\u2013"} \u00b7 ${link.source.heading ?? "\u2013"}`,
    "source",
    true,
  );
  const targetPane = comparisonPane(
    projectId,
    viewReferenceSide(link, "target"),
    `${t("results.reference.target")}: ${link.target.drawing_identifier ?? "\u2013"} \u00b7 ${link.target.heading ?? "\u2013"}`,
    "target",
    true,
  );
  const subject = link.target_subjects[0] ?? null;
  const kv = (label: string, value: string | null | undefined) =>
    h("div", { class: "kv" }, h("span", { text: label }), h("b", { text: value ?? "\u2013" }));
  const body = h(
    "div",
    { class: "stack comparison-detail" },
    h(
      "div",
      { class: "row wrap", style: { gap: "6px" } },
      h("span", {
        class: "badge plain",
        text: `${t("results.reference.technicalBasis")}: ${link.relationship_basis}`,
      }),
      h("span", {
        class: "badge plain",
        text: `${t("results.reference.technicalScope")}: ${link.identity_scope}`,
      }),
      h("span", {
        class: "badge plain",
        text: referenceStatusLabel(
          link.comparison_status ||
            (link.comparison_eligible ? "admissible_type_level" : "refused"),
        ),
      }),
    ),
    h(
      "div",
      { class: "callout info" },
      icon("info", 16),
      h("span", { text: t("results.reference.disclaimer") }),
    ),
    h(
      "div",
      { class: "stack" },
      kv(t("results.reference.printedReference"), `${link.printed_marker_label ?? "\u2013"} \u00b7 ${link.raw_identifier}`),
      kv(t("results.reference.source"), `${link.source.drawing_identifier ?? "\u2013"} \u00b7 ${link.source.heading ?? "\u2013"}`),
      kv(t("results.reference.target"), `${link.target.drawing_identifier ?? "\u2013"} \u00b7 ${link.target.revision ?? "\u2013"}`),
      kv(t("results.reference.targetView"), `${link.target.heading ?? "\u2013"} (${scopeKindLabel(link.target.scope_kind)})`),
      kv(t("results.reference.targetHeadingKind"), targetHeadingKindLabel(link.target_heading_kind)),
      link.revision_difference_accepted
        ? kv(
            t("results.reference.revisionDifference"),
            `${link.source.revision ?? "\u2013"} \u2192 ${link.target.revision ?? "\u2013"}`,
          )
        : null,
      kv(
        t("results.reference.calloutBox"),
        link.marker_bbox
          ? `${link.marker_bbox.map((value) => value.toFixed(1)).join(", ")}${link.marker_method ? ` \u00b7 ${link.marker_method}` : ""}`
          : null,
      ),
      kv(
        t("results.reference.referenceTextBox"),
        link.evidence_bbox
          ? link.evidence_bbox.map((value) => value.toFixed(1)).join(", ")
          : null,
      ),
      kv(
        t("results.reference.targetHeadingBox"),
        link.target.heading_bbox
          ? link.target.heading_bbox.map((value) => value.toFixed(1)).join(", ")
          : null,
      ),
      kv(
        t("results.reference.targetNoteBox"),
        subject?.bbox ? subject.bbox.map((value) => value.toFixed(1)).join(", ") : null,
      ),
      kv(
        t("results.reference.scale"),
        link.target.applicable_scales.length
          ? link.target.applicable_scales.map((scale) => `1:${scale}`).join(", ")
          : null,
      ),
      kv(t("results.reference.matchingBasis"), link.relationship_basis),
      kv(
        t("results.reference.reciprocal"),
        link.reciprocal_view_link
          ? t("results.reference.reciprocalView")
          : link.reciprocal_page_reference
            ? t("results.reference.reciprocalPage")
            : t("results.reference.reciprocalNone"),
      ),
      kv(t("results.reference.subject"), subject ? `${elementTypeLabel(subject.element_type)} \u00b7 ${subject.note_text}` : null),
      kv(t("results.reference.properties"), viewReferencePropertiesLabel(subject?.properties ?? [])),
      kv(t("results.reference.scope"), identityScopeLabel(subject?.identity_scope ?? link.identity_scope)),
      kv(t("results.reference.uncertainty"), subject?.uncertainty?.join("; ") || null),
      kv(
        t("results.reference.missing"),
        link.missing_evidence.map((item) => localizeReason(item)).join("; ") || null,
      ),
      kv(
        t("results.reference.comparison"),
        `${referenceStatusLabel(link.comparison_status)}${
          link.comparison_refusal_reason
            ? ` \u00b7 ${localizeReason(link.comparison_refusal_reason)}`
            : ""
        }`,
      ),
      // GENERALIZATION-4F: keep the view relationship, the source-pointer
      // localization and the subject correspondence visibly separate. A region
      // or assembly relationship is never shown as same-instance identity.
      kv(t("results.reference.stageF"), stageFStatusLabel(link)),
      kv(
        t("results.reference.sourcePointer"),
        sourcePointerStatusLabel(link)
          ? `${sourcePointerStatusLabel(link)}${sourcePointerDetail(link)}`
          : null,
      ),
    ),
    h("div", { class: "comparison-panes" }, sourcePane.host, targetPane.host),
  );
  openModal({
    title: `${t("results.reference.detailTitle")} \u00b7 ${link.printed_marker_label ?? link.reference_id}`,
    body,
    wide: true,
    onClose: () => {
      sourcePane.pane.destroy();
      targetPane.pane.destroy();
    },
  });
}

function appendViewReferenceIssues(body: HTMLElement, response: ViewReferenceResponse): void {
  const ambiguous = response.ambiguous_references ?? [];
  const refused = response.refused_references ?? [];
  const addDetails = (
    title: string,
    rows: Array<{ id: number; label: string; source: string; target: string; reason: string }>,
    total?: number,
  ) => {
    if (!rows.length) return;
    const table = h("table", { class: "data" });
    const head = h("thead");
    const headRow = h("tr");
    for (const label of [
      t("results.reference.printedReference"),
      t("results.reference.source"),
      t("results.reference.target"),
      t("results.reference.reason"),
    ]) {
      headRow.appendChild(h("th", { text: label }));
    }
    head.appendChild(headRow);
    table.appendChild(head);
    const tbody = h("tbody");
    for (const row of rows) {
      const tr = h("tr");
      tr.appendChild(h("td", {}, h("b", { text: row.label }), h("div", { class: "hint", text: `#${row.id}` })));
      tr.appendChild(h("td", { text: row.source }));
      tr.appendChild(h("td", { text: row.target }));
      tr.appendChild(h("td", { text: localizeReason(row.reason) }));
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
    body.appendChild(
      h(
        "details",
        { style: { marginTop: "8px" } },
        h("summary", {
          text:
            total && total > rows.length
              ? `${title} (${rows.length} / ${total})`
              : `${title} (${rows.length})`,
        }),
        h("div", { class: "table-wrap" }, table),
      ),
    );
  };

  addDetails(
    t("results.reference.ambiguousTitle"),
    ambiguous.slice(0, 12).map((item) => ({
      id: item.reference_id,
      label: item.printed_marker_label ?? "\u2013",
      source: item.source_drawing_identifier ?? "\u2013",
      target:
        item.target_view_candidates
          .map((candidate) => String((candidate as { printed_label?: string }).printed_label ?? ""))
          .filter(Boolean)
          .join(", ") ||
        item.target_drawing_candidates
          .map((candidate) =>
            String(
              (candidate as { target_drawing_identifier?: string }).target_drawing_identifier ??
                (candidate as { identifier?: string }).identifier ??
                "",
            ),
          )
          .filter(Boolean)
          .join(", ") ||
        "\u2013",
      reason: item.reason,
    })),
  );
  addDetails(
    t("results.reference.refusedTitle"),
    refused.slice(0, 20).map((item) => ({
      id: item.reference_id,
      label: item.printed_marker_label ?? "\u2013",
      source: item.source_drawing_identifier ?? "\u2013",
      target: item.target_drawing_identifier ?? "\u2013",
      reason: item.reason,
    })),
    response.refused_references_total,
  );
}

function referenceInspectionAvailable(): boolean {
  // Phase 23: the read-only drawing-set/view reference review is part of the
  // installed MAIN product, not a DEV-only diagnostic. The Rust command and the
  // engine projection both remain read-only.
  const diagnostics = state.diagnostics;
  return Boolean(
    diagnostics &&
      (diagnostics.installed === true ||
        diagnostics.installed_dev === true ||
        diagnostics.distribution === "portable" ||
        state.v2DevAvailable),
  );
}

function viewReferenceSection(
  contract: NonNullable<typeof state.contract>,
): HTMLElement | null {
  if (!referenceInspectionAvailable()) return null;
  const project = selectedProject();
  if (!project) return null;
  const body = h("div", { class: "card-body stack" });
  const status = h("div", { class: "hint" });
  let loaded = false;
  let loading = false;

  const load = async (force = false) => {
    if (loading || (loaded && !force)) return;
    if (!projectionRunIsCurrent(contract)) {
      status.textContent = t("results.projection.runChanged");
      return;
    }
    loading = true;
    status.textContent = t("results.reference.loading");
    try {
      const response = await api.viewReferences(project.id);
      if (state.contract !== contract || !projectionRunIsCurrent(contract)) {
        status.textContent = t("results.projection.runChanged");
        return;
      }
      loaded = true;
      render(response);
    } catch (e) {
      status.textContent = `${t("results.reference.unavailable")}: ${errorMessage(e)}`;
    } finally {
      loading = false;
    }
  };

  const render = (response: ViewReferenceResponse) => {
    clear(body);
    if (!response.available) {
      body.appendChild(
        h("div", { class: "callout info" }, icon("info", 16), h("span", {
          text: response.reason || t("results.reference.unavailable"),
        })),
      );
      return;
    }
    if (response.drawing_set_review) {
      body.appendChild(drawingSetReviewBlock(project.id, response.drawing_set_review));
    }
    body.appendChild(
      h("div", { class: "row wrap", style: { gap: "6px", marginTop: "12px" } },
        h("h3", { text: t("results.reference.title") }),
        h("span", { class: "hint", text: t("results.reference.subtitle") }),
      ),
    );
    const counts = response.counts ?? {};
    const summary = h("div", { class: "row wrap", style: { gap: "8px" } });
    for (const [key, label] of [
      ["view_links_admitted", "results.reference.counts.admitted"],
      ["view_links_ambiguous", "results.reference.counts.ambiguous"],
      ["view_links_refused", "results.reference.counts.refused"],
      ["view_links_unresolved", "results.reference.counts.unresolved"],
      ["distinct_view_pairs", "results.reference.counts.viewPairs"],
      ["distinct_target_drawings", "results.reference.counts.targetDrawings"],
      ["distinct_target_views", "results.reference.counts.targetViews"],
      ["distinct_target_engineering_subjects", "results.reference.counts.subjects"],
      ["property_comparisons_admissible", "results.reference.counts.comparisons"],
    ] as const) {
      if (counts[key] != null) {
        summary.appendChild(
          h("span", { class: "badge plain", text: `${t(label)}: ${formatNumber(counts[key])}` }),
        );
      }
    }
    body.appendChild(summary);
    body.appendChild(
      h("div", { class: "hint", text: t("results.reference.navigationNote") }),
    );
    const groups = [...(response.groups ?? [])].sort((a, b) => {
      const aSubject = a.properties.length || a.note_text ? 0 : 1;
      const bSubject = b.properties.length || b.note_text ? 0 : 1;
      return aSubject - bSubject || b.links.length - a.links.length;
    });
    if (!groups.length) {
      body.appendChild(h("div", { class: "hint", text: t("results.reference.empty") }));
    }
    let shown = 0;
    for (const group of groups) {
      body.appendChild(
        h(
          "div",
          { class: "row wrap", style: { gap: "6px", marginTop: "8px" } },
          h("b", { text: viewReferenceSubjectLabel(group) }),
          h("span", { class: "badge plain", text: `${group.links.length}` }),
          group.identity_scope
            ? h("span", {
                class: "badge plain",
                text: `${t("results.reference.technicalScope")}: ${group.identity_scope}`,
              })
            : null,
        ),
      );
      if (group.properties.length) {
        body.appendChild(
          h("div", { class: "hint", text: viewReferencePropertiesLabel(group.properties) }),
        );
      }
      const table = h("table", { class: "data" });
      const head = h("thead");
      const headRow = h("tr");
      for (const label of [
        t("results.reference.printedReference"),
        t("results.reference.source"),
        t("results.reference.target"),
        t("results.reference.targetView"),
        t("results.reference.subject"),
        t("results.reference.comparison"),
      ]) {
        headRow.appendChild(h("th", { text: label }));
      }
      head.appendChild(headRow);
      table.appendChild(head);
      const tbody = h("tbody");
      for (const link of group.links) {
        if (shown >= 80) break;
        shown += 1;
        const row = h("tr", {
          class: "clickable",
          attrs: { tabindex: "0", role: "button" },
          on: {
            click: () => openViewReferenceDetail(project.id, link),
            keydown: (e) => {
              const keyName = (e as KeyboardEvent).key;
              if (keyName === "Enter" || keyName === " ") {
                e.preventDefault();
                openViewReferenceDetail(project.id, link);
              }
            },
          },
        });
        const subjectLabel = link.target_subjects[0]
          ? `${elementTypeLabel(link.target_subjects[0].element_type)} \u00b7 ${link.target_subjects[0].note_text}`
          : "\u2013";
        const stageFLabel = stageFStatusLabel(link);
        row.appendChild(
          h(
            "td",
            {},
            h("b", { text: link.printed_marker_label ?? "\u2013" }),
            h("div", { class: "hint", text: link.raw_identifier }),
            stageFLabel ? h("div", { class: "hint", text: stageFLabel }) : null,
          ),
        );
        row.appendChild(h("td", { text: `${link.source.drawing_identifier ?? "\u2013"} \u00b7 ${link.source.heading ?? "\u2013"}` }));
        row.appendChild(h("td", { text: link.target.drawing_identifier ?? "\u2013" }));
        row.appendChild(h("td", { text: link.target.heading ?? "\u2013" }));
        row.appendChild(h("td", { text: subjectLabel }));
        row.appendChild(h("td", { text: referenceStatusLabel(link.comparison_status) }));
        tbody.appendChild(row);
      }
      table.appendChild(tbody);
      body.appendChild(h("div", { class: "table-wrap" }, table));
      if (shown >= 80) {
        body.appendChild(h("div", { class: "hint", text: t("results.reference.limit") }));
        break;
      }
    }
    appendViewReferenceIssues(body, response);
  };

  const reload = h(
    "button",
    { class: "btn ghost sm", on: { click: () => void load(true) } },
    icon("refresh", 14),
    t("results.reference.reload"),
  );
  const loadButton = h(
    "button",
    { class: "btn sm", on: { click: () => void load(true) } },
    icon("search", 14),
    t("results.reference.load"),
  );
  const card = h(
    "div",
    { class: "card", id: "view-reference-evidence" },
    h(
      "div",
      { class: "card-head" },
      h(
        "div",
        {},
        h("h2", { text: t("results.drawingSet.title") }),
        h("div", { class: "sub", text: t("results.drawingSet.subtitle") }),
      ),
      h("div", { class: "row", style: { gap: "6px" } }, loadButton, reload),
    ),
    body,
    h("div", { class: "card-body" }, status),
  );
  card.appendChild(
    h("div", { class: "card-body hint", text: t("results.reference.disclaimer") }),
  );
  void load(false);
  return card;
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

// A fresh, unreviewed run must still produce a useful demonstration report.
// Default to the all-evidence scope and the executive (management) experience;
// the detailed technical report is one selection away. Nothing is marked
// reviewed or confirmed by this choice.
let reportScope = "all";
let reportIncludes: ReportIncludeState = { ...REPORT_SCOPE_PRESETS.all };
let reportIncludeHistory = false;
let reportIncludeEvidence = true;
let reportTemplate = "verkis";
let reportKind = "management";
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

  const kindSelect = h("select", {
    class: "select",
    on: { change: (e) => { reportKind = (e.target as HTMLSelectElement).value; syncReportControls?.(); } },
  }) as HTMLSelectElement;
  const kindOptions: [string, string][] = [
    ["management", t("report.kind.management")],
    ["detailed", t("report.kind.detailed")],
  ];
  for (const [value, label] of kindOptions) {
    kindSelect.appendChild(
      h("option", { attrs: { value, ...(reportKind === value ? { selected: "selected" } : {}) }, text: label }),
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
        h("label", { text: t("report.kind") }),
        kindSelect,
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
      // Only printed on the PDF (never stored), so it follows the interface language.
      generated_by: t("report.generatedBy"),
      template: reportTemplate,
      report_kind: reportKind,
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
