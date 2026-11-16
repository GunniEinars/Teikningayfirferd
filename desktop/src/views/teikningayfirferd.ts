/** Teikningayfirferð — the side-by-side drawing review workspace. */

import { clear, h, icon, mount } from "../dom";
import { t, vocab } from "../i18n";
import { engineText, engineTextPlain, fallsBackToIcelandic } from "../engine_text";
import { localizeFindingDetail, referenceStatusLabel } from "../presentation";
import {
  fileNameOf,
  formatDateTime,
  formatMm,
  formatMmWithUnit,
  formatNumber,
  stripPdfExtension,
} from "../format";
import {
  applyBulkReview,
  chooseReviewStatus,
  clearReviewMultiSelection,
  currentFinding,
  discardReviewDraft,
  emit,
  findingKey,
  hasUnsavedReview,
  moveReviewMultiFocus,
  on,
  openFindingInReview,
  rangeReviewMultiFinding,
  saveReview,
  selectAllReviewMultiVisible,
  selectedProject,
  setReviewListMode,
  setReviewMultiMode,
  setReviewNote,
  setView,
  state,
  toast,
  toggleFocusedReviewMulti,
  toggleReviewMultiFinding,
} from "../state";
import type {
  BulkReviewItem,
  ChainMemberEvidence,
  EvidenceSide,
  Finding,
  ReviewEvent,
  TargetReference,
} from "../types";
import {
  nextUndecidedFinding,
  reviewListFindings,
  sourceDrawings,
  targetReferenceLabel,
  targetReferences,
  type ReviewListMode,
} from "../findings";
import { splitBulkEligibility } from "../review_multiselect";
import { effectiveMaximize, splitVisibility } from "../split_layout";
import {
  confirmationNote,
  hasKnownReviewStatus,
  previousDecisionView,
} from "../previous_decision";
import {
  PaneEvidenceGuard,
  type PaneEvidenceContext,
} from "../pdf/evidence_context";
import { PdfPane } from "../pdf/viewer";
import {
  badge,
  categoryBadge,
  confidenceBadge,
  emptyState,
  locationBadge,
  openModal,
  reviewStatusBadge,
  severityBadge,
} from "../components/ui";

  let sourcePane: PdfPane | null = null;
  let targetPane: PdfPane | null = null;
  const paneEvidenceGuard = new PaneEvidenceGuard();
  let splitRatio = 0.5;

// EV-16B-2: width-adaptive default layout (one drawing when the centre column is narrow).
let layoutChosen = false;
let autoNarrowWidth = 0;

function currentMaximize(): "none" | "left" | "right" {
  return effectiveMaximize(layoutChosen, state.selection.maximize, autoNarrowWidth);
}

// Live references used by the lightweight (focus-preserving) review listeners.
let historyHost: HTMLElement | null = null;
let dirtyMarker: HTMLElement | null = null;
let discardButton: HTMLElement | null = null;
// PHASE 3C-1: the previous-decision banner updates its buttons on the existing
// focus-preserving `reviewDirty` event, so typing never re-renders the panel.
let previousConfirmButton: HTMLButtonElement | null = null;
let previousPrefillButton: HTMLButtonElement | null = null;
let previousConfirmCapability = false;

function updateDirtyIndicator(): void {
  const dirty = hasUnsavedReview();
  if (dirtyMarker) dirtyMarker.style.display = dirty ? "" : "none";
  if (discardButton) discardButton.style.display = dirty ? "" : "none";
  if (previousConfirmButton) {
    previousConfirmButton.disabled = !previousConfirmCapability || dirty;
    previousConfirmButton.title = dirty ? t("review.previous.dirtyBlocked") : "";
  }
  if (previousPrefillButton) {
    previousPrefillButton.disabled = dirty;
    previousPrefillButton.title = dirty ? t("review.previous.dirtyBlocked") : "";
  }
}

function renderHistorySection(): void {
  if (!historyHost) return;
  renderHistory(historyHost);
}

export function mountTeikningayfirferd(container: HTMLElement): void {
  // EV-16B-2: an explicit layout choice stops the width-adaptive default.
  layoutChosen = state.selection.maximize !== "none";
  autoNarrowWidth = 0;
  container.className = "content";
  container.style.overflow = "hidden";
  container.style.paddingTop = "12px";
  container.style.paddingBottom = "12px";

  const layout = h("div", { class: "review-layout" });
  const listCol = h("div", { class: "review-col" });
  const centerCol = h("div", { class: "review-col" });
  const detailCol = h("div", { class: "review-col" });

  // Findings list column
  const listCard = h("div", { class: "card", style: { display: "flex", flexDirection: "column", height: "100%", minHeight: "0" } });
  const listHead = h(
    "div",
    { class: "card-head" },
    h("h2", { text: t("review.findingsList") }),
    h("div", { class: "spacer" }),
    h("span", { class: "hint", id: "findings-count" }),
  );
  const multiToggle = h(
    "button",
    {
      class: "btn ghost sm",
      title: t("review.multi.activeHint"),
      on: { click: () => setReviewMultiMode(!state.reviewMulti.active) },
    },
    icon("check", 14),
    t("review.multi.enter"),
  );
  const listModeSelect = h(
    "select",
    {
      class: "select",
      id: "review-list-mode",
      attrs: { "aria-label": t("review.list.filter") },
      on: {
        change: (e) =>
          setReviewListMode((e.target as HTMLSelectElement).value as ReviewListMode),
      },
    },
    h("option", { attrs: { value: "active" }, text: t("review.list.active") }),
    h("option", { attrs: { value: "unreviewed" }, text: t("review.list.unreviewed") }),
    h("option", { attrs: { value: "previous" }, text: t("review.list.previous") }),
    h("option", { attrs: { value: "all" }, text: t("review.list.all") }),
    h("option", { attrs: { value: "rejected" }, text: t("review.list.rejected") }),
  );
  const listFilter = h(
    "div",
    { class: "review-list-filter" },
    h("div", { class: "review-filter-row" }, listModeSelect, multiToggle),
  );
  const bulkToolbar = h("div", { class: "review-bulk-toolbar", attrs: { hidden: "hidden" } });
  const listBody = h("div", { class: "list", style: { flex: "1" }, attrs: { tabindex: "-1" } });
  listCard.appendChild(listHead);
  listCard.appendChild(listFilter);
  listCard.appendChild(bulkToolbar);
  listCard.appendChild(listBody);
  listCol.appendChild(listCard);

  // Center: finding nav + drawings
  const navBar = h("div", { class: "finding-nav" });
  const drawings = h("div", { class: "drawings-area" });

  const sourceWrap = h("div", { class: "drawing-pane grow-left" });
  const targetWrap = h("div", { class: "drawing-pane grow-right" });
  const splitter = h("div", { class: "splitter", title: t("review.sideBySide") });

  sourcePane = new PdfPane({ title: t("review.left"), role: "source" });
  targetPane = new PdfPane({ title: t("review.right"), role: "target" });
  const sourceNav = h("div", { class: "evidence-nav" });
  const targetNav = h("div", { class: "evidence-nav" });
  sourceWrap.appendChild(sourcePane.el);
  sourceWrap.appendChild(sourceNav);
  targetWrap.appendChild(targetPane.el);
  targetWrap.appendChild(targetNav);

  drawings.appendChild(sourceWrap);
  drawings.appendChild(splitter);
  drawings.appendChild(targetWrap);
  centerCol.appendChild(navBar);
  centerCol.appendChild(drawings);

  // Details column
  const detailCard = h("div", { class: "card", style: { height: "100%", minHeight: "0" } });
  const detailBody = h("div", { class: "details-panel" });
  detailCard.appendChild(detailBody);
  detailCol.appendChild(detailCard);

  layout.appendChild(listCol);
  layout.appendChild(centerCol);
  layout.appendChild(detailCol);
  container.appendChild(layout);

  // Splitter drag
  let dragging = false;
  splitter.addEventListener("pointerdown", (e) => {
    dragging = true;
    splitter.setPointerCapture(e.pointerId);
  });
  splitter.addEventListener("pointermove", (e) => {
    if (!dragging) return;
    const rect = drawings.getBoundingClientRect();
    const ratio = (e.clientX - rect.left) / rect.width;
    splitRatio = Math.min(0.85, Math.max(0.15, ratio));
    applySplit();
  });
  splitter.addEventListener("pointerup", (e) => {
    dragging = false;
    splitter.releasePointerCapture(e.pointerId);
  });

  function applySplit(): void {
    const max = currentMaximize();
    // Every branch sets display, flex and the splitter explicitly. A branch
    // must restore the pane the previous branch hid: hiding only one pane per
    // branch left both viewers blank after "maximise right" followed
    // "maximise left" (EV-16A2).
    const visible = splitVisibility(max);
    sourceWrap.style.display = visible.source ? "" : "none";
    targetWrap.style.display = visible.target ? "" : "none";
    splitter.style.display = visible.splitter ? "" : "none";
    if (max === "none") {
      sourceWrap.style.flex = `1 1 ${splitRatio * 100}%`;
      targetWrap.style.flex = `1 1 ${(1 - splitRatio) * 100}%`;
    } else {
      sourceWrap.style.flex = "1 1 100%";
      targetWrap.style.flex = "1 1 100%";
    }
  }

  const renderNav = () => renderFindingNav(navBar);
  if (typeof ResizeObserver !== "undefined") {
    new ResizeObserver(() => {
      const before = currentMaximize();
      autoNarrowWidth = Math.round(centerCol.clientWidth);
      if (currentMaximize() !== before) {
        applySplit();
        renderNav();
        sourcePane?.refit();
        targetPane?.refit();
      }
    }).observe(centerCol);
  }
  const renderList = () => {
    listModeSelect.value = state.reviewListMode;
    updateReviewMultiToggle(multiToggle);
    renderFindingsList(listBody, listHead);
    renderBulkToolbar(bulkToolbar);
  };
  const renderDetails = () => renderDetailsPanel(detailBody);
  const renderPanes = () => void updatePanes(sourceNav, targetNav);

  const full = () => {
    renderNav();
    renderList();
    renderDetails();
    renderPanes();
    applySplit();
  };

  // Keyboard behavior is scoped to the findings list only. Ctrl+A, Escape,
  // arrows and Space are never captured globally; the handler runs only when
  // the list or one of its rows owns focus.
  listBody.addEventListener("keydown", (event) => {
    if (!state.reviewMulti.active) return;
    const target = event.target as HTMLElement | null;
    if (target?.closest("textarea, input, select, [contenteditable='true']")) return;
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "a") {
      event.preventDefault();
      selectAllReviewMultiVisible();
      focusCurrentListRow(listBody);
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      if (state.reviewMulti.selected.length > 0) {
        clearReviewMultiSelection(false);
        focusCurrentListRow(listBody);
      } else {
        setReviewMultiMode(false);
      }
      return;
    }
    if (event.key === " " || event.key === "Spacebar") {
      event.preventDefault();
      toggleFocusedReviewMulti();
      focusCurrentListRow(listBody);
      return;
    }
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      moveReviewMultiFocus(event.key === "ArrowDown" ? 1 : -1);
      focusCurrentListRow(listBody);
    }
  });

  let multiWasActive = state.reviewMulti.active;
  const renderMultiState = () => {
    updateReviewMultiToggle(multiToggle);
    if (state.reviewMulti.active !== multiWasActive) {
      multiWasActive = state.reviewMulti.active;
      // Entering/leaving changes each row's role, checkbox and tab stop.
      renderFindingsList(listBody, listHead);
    } else {
      updateMultiSelectionUi(listBody);
    }
    renderBulkToolbar(bulkToolbar);
  };

  full();
  on("selection", full);
  on("contract", full);
  // The review panel re-renders on a decision/status change and after a save,
  // but NOT while the reviewer is typing an explanation (that only updates the
  // dirty marker), so the textarea never loses focus mid-edit.
  on("reviewDraft", full);
  on("reviewDirty", updateDirtyIndicator);
  on("reviewHistory", renderHistorySection);
  on("reviewMulti", renderMultiState);
  on("reviewList", () => {
    renderList();
    renderNav();
  });
  on("filters", () => {
    renderList();
    renderNav();
  });
  on("project", full);
  on("route", () => {
    if (state.view === "teikningayfirferd") {
      sourcePane?.refit();
      targetPane?.refit();
    }
  });
}

// ---------------------------------------------------------------------------

function filteredFindings(): Finding[] {
  const contract = state.contract;
  if (!contract) return [];
  // The review list is governed by its own Virkar/Allar/Hafnað view. Unrelated
  // Results filters must not silently shrink the list or its count.
  return reviewListFindings(contract.findings, state.reviewListMode);
}

function renderFindingNav(navBar: HTMLElement): void {
  const findings = filteredFindings();
  const current = currentFinding();
  const index = current
    ? findings.findIndex((f) => findingKey(f.kind, f.finding_id) === state.selection.findingKey)
    : -1;

  const go = (delta: number) => {
    if (findings.length === 0) return;
    const base = index >= 0 ? index : delta > 0 ? -1 : 0;
    const next = (base + delta + findings.length) % findings.length;
    openFindingInReview(findings[next].kind, findings[next].finding_id);
  };

  mount(
    navBar,
    h(
      "button",
      { class: "btn ghost sm", title: t("review.backToResults"), attrs: { "aria-label": t("review.backToResults") }, on: { click: () => setView("nidurstodur") } },
      icon("chevronLeft", 15),
      h("span", { class: "back-label", text: t("review.backToResults") }),
    ),
    h("div", { class: "spacer" }),
    current && index >= 0 ? h("span", { class: "progress-text", text: `${formatNumber(index + 1)} ${t("common.of")} ${formatNumber(findings.length)}` }) : null,
    h(
      "button",
      { class: "btn ghost icon-only", title: t("review.prevFinding"), disabled: findings.length === 0, on: { click: () => go(-1) } },
      icon("chevronLeft", 16),
    ),
    h(
      "button",
      { class: "btn ghost icon-only", title: t("review.nextFinding"), disabled: findings.length === 0, on: { click: () => go(1) } },
      icon("chevronRight", 16),
    ),
    h(
      "button",
      { class: "btn ghost sm", title: t("review.nextUndecided"), on: { click: () => goToNextUndecided() } },
      t("review.nextUndecided"),
    ),
    h("div", { class: "spacer" }),
    current
      ? h(
          "div",
          { class: "row" },
          current.kind === "visual_finding"
            ? h(
                "button",
                { class: "segmented", style: { border: "none" } },
                h("button", { class: currentMaximize() === "none" ? "active" : "", title: t("review.sideBySide"), on: { click: () => setMaximize("none") } }, icon("restore", 15)),
                h("button", { class: currentMaximize() === "left" ? "active" : "", title: t("review.maximizeLeft", { action: t("review.maximize") }), on: { click: () => setMaximize("left") } }, icon("maximize", 15), h("span", { class: "seg-label", text: t("review.detail.source") })),
                h("button", { class: currentMaximize() === "right" ? "active" : "", title: t("review.maximizeRight", { action: t("review.maximize") }), on: { click: () => setMaximize("right") } }, icon("maximize", 15), h("span", { class: "seg-label", text: t("review.detail.target") })),
              )
            : h(
                "div",
                { class: "segmented" },
                h("button", { class: currentMaximize() === "none" ? "active" : "", title: t("review.sideBySide"), on: { click: () => setMaximize("none") } }, icon("restore", 15)),
                h("button", { class: currentMaximize() === "left" ? "active" : "", title: t("review.maximizeLeft", { action: t("review.maximize") }), on: { click: () => setMaximize("left") } }, icon("chevronLeft", 15), h("span", { class: "seg-label", text: t("review.detail.source") })),
                h("button", { class: currentMaximize() === "right" ? "active" : "", title: t("review.maximizeRight", { action: t("review.maximize") }), on: { click: () => setMaximize("right") } }, icon("chevronRight", 15), h("span", { class: "seg-label", text: t("review.detail.target") })),
              ),
        )
      : null,
  );
}

function setMaximize(mode: "none" | "left" | "right"): void {
  layoutChosen = true;
  state.selection = { ...state.selection, maximize: mode };
  emit("selection");
}

function renderFindingsList(listBody: HTMLElement, listHead: HTMLElement): void {
  const findings = filteredFindings();
  const total = state.contract?.findings.length ?? 0;
  const countEl = listHead.querySelector("#findings-count");
  if (countEl) {
    countEl.textContent = `${formatNumber(findings.length)} / ${formatNumber(total)}`;
    countEl.setAttribute("title", t("review.list.countHint"));
  }
  const focusedBefore =
    document.activeElement instanceof HTMLElement && listBody.contains(document.activeElement)
      ? document.activeElement.dataset.findingKey ?? null
      : null;
  const scrollBefore = listBody.scrollTop;
  clear(listBody);
  const multi = state.reviewMulti.active;
  listBody.setAttribute("role", multi ? "listbox" : "list");
  if (multi) listBody.setAttribute("aria-multiselectable", "true");
  else listBody.removeAttribute("aria-multiselectable");
  if (findings.length === 0) {
    if (total === 0) {
      listBody.appendChild(emptyState("results", t("results.empty.title"), t("results.empty.body")));
    } else if (state.reviewListMode === "rejected") {
      listBody.appendChild(emptyState("review", t("review.list.emptyRejected.title"), t("review.list.emptyRejected.body")));
    } else if (state.reviewListMode === "unreviewed") {
      listBody.appendChild(emptyState("review", t("review.list.emptyUnreviewed.title"), t("review.list.emptyUnreviewed.body")));
    } else if (state.reviewListMode === "previous") {
      listBody.appendChild(emptyState("review", t("review.list.emptyPrevious.title"), t("review.list.emptyPrevious.body")));
    } else if (state.reviewListMode === "active") {
      listBody.appendChild(emptyState("review", t("review.list.emptyActive.title"), t("review.list.emptyActive.body")));
    } else {
      listBody.appendChild(emptyState("review", t("results.empty.title"), t("results.empty.body")));
    }
    return;
  }
  const currentKey = state.selection.findingKey;
  const selected = new Set(multi ? state.reviewMulti.selected : []);
  const focusedKey = multi
    ? state.reviewMulti.focused ??
      (findings[0] ? findingKey(findings[0].kind, findings[0].finding_id) : null)
    : null;
  for (const f of findings) {
    const key = findingKey(f.kind, f.finding_id);
    const active = key === currentKey;
    const isSelected = selected.has(key);
    // Informational only: the carried-decision badge never changes the status
    // badge, ordering, counts or selection behaviour.
    const previous = previousDecisionView(f, false);
    const content = h(
      "div",
      { class: "li-main" },
      h("div", { class: "li-title", text: engineText(f, "title") }),
      h(
        "div",
        { class: "li-meta" },
        h("span", { class: "li-id", text: `#${f.finding_id}` }),
        reviewStatusBadge(f.review_status),
        previous
          ? badge(
              previous.kind === "candidate"
                ? t("review.list.previousBadge")
                : t("review.list.previousBadgeNeeds"),
              previous.kind === "candidate" ? "sev-inquiry" : "plain",
            )
          : null,
        h("span", { class: "li-sep", text: "·" }),
        severityBadge(f.severity),
        f.kind === "visual_finding" ? badge(t("findingKind.visual_finding"), "plain") : null,
      ),
    );
    const item = h(
      "div",
      {
        class: `list-item${active ? " active" : ""}${multi ? " multi-row" : ""}${isSelected ? " multi-selected" : ""}`,
        dataset: { findingKey: key },
        attrs: multi
          ? {
              role: "option",
              "aria-selected": isSelected ? "true" : "false",
              tabindex: key === focusedKey ? "0" : "-1",
            }
          : {},
        on: {
          click: (event) => onFindingRowClick(event as MouseEvent, f),
        },
      },
      multi
        ? h(
            "span",
            { class: `multi-check${isSelected ? " checked" : ""}`, attrs: { "aria-hidden": "true" } },
            icon("check", 12),
          )
        : null,
      content,
      multi
        ? h(
            "button",
            {
              class: "btn ghost icon-only sm list-open",
              title: t("review.multi.open"),
              on: {
                click: (event) => {
                  event.stopPropagation();
                  openFindingInReview(f.kind, f.finding_id);
                },
              },
            },
            icon("external", 14),
          )
        : null,
    );
    if (!multi) item.tabIndex = -1;
    listBody.appendChild(item);
  }
  listBody.scrollTop = scrollBefore;
  if (focusedBefore) focusListRow(listBody, focusedBefore);
}

function onFindingRowClick(event: MouseEvent, finding: Finding): void {
  const key = findingKey(finding.kind, finding.finding_id);
  if (!state.reviewMulti.active) {
    openFindingInReview(finding.kind, finding.finding_id);
    return;
  }
  if (event.shiftKey) {
    rangeReviewMultiFinding(key, event.ctrlKey || event.metaKey);
  } else {
    // A normal click (with or without Ctrl) toggles one row. Ctrl+click never
    // clears the rest of the selection, matching familiar Windows behavior.
    toggleReviewMultiFinding(key);
  }
  focusListRow(listBodyOf(event) ?? document.body, key);
}

function listBodyOf(event: MouseEvent): HTMLElement | null {
  return (event.currentTarget as HTMLElement | null)?.parentElement ?? null;
}

function focusListRow(listBody: HTMLElement, key: string): void {
  const node = [...listBody.querySelectorAll<HTMLElement>("[data-finding-key]")].find(
    (element) => element.dataset.findingKey === key,
  );
  node?.focus({ preventScroll: true });
  node?.scrollIntoView({ block: "nearest" });
}

function focusCurrentListRow(listBody: HTMLElement): void {
  const key = state.reviewMulti.focused;
  if (key) focusListRow(listBody, key);
}

function updateMultiSelectionUi(listBody: HTMLElement): void {
  if (!state.reviewMulti.active) return;
  const selected = new Set(state.reviewMulti.selected);
  for (const row of listBody.querySelectorAll<HTMLElement>("[data-finding-key]")) {
    const key = row.dataset.findingKey ?? "";
    const isSelected = selected.has(key);
    row.classList.toggle("multi-selected", isSelected);
    row.setAttribute("aria-selected", isSelected ? "true" : "false");
    row.tabIndex = key === state.reviewMulti.focused ? 0 : -1;
    row.querySelector(".multi-check")?.classList.toggle("checked", isSelected);
  }
}

function updateReviewMultiToggle(button: HTMLElement): void {
  const active = state.reviewMulti.active;
  button.classList.toggle("active", active);
  button.setAttribute("aria-pressed", active ? "true" : "false");
  clear(button);
  button.append(icon(active ? "close" : "check", 14), document.createTextNode(
    active ? t("review.multi.exit") : t("review.multi.enter"),
  ));
}

function renderBulkToolbar(host: HTMLElement): void {
  clear(host);
  const active = state.reviewMulti.active;
  host.hidden = !active;
  if (!active) return;
  const selected = new Set(state.reviewMulti.selected);
  const selectedFindings = filteredFindings().filter((f) =>
    selected.has(findingKey(f.kind, f.finding_id)),
  );
  const count = selectedFindings.length;
  const busy = state.reviewMulti.busy;
  const visibleCount = filteredFindings().length;

  host.appendChild(
    h(
      "div",
      { class: "bulk-head" },
      h("strong", { text: t("review.multi.selectedCount", { n: count }) }),
      h("div", { class: "spacer" }),
      h(
        "button",
        {
          class: "btn ghost icon-only sm",
          title: t("review.multi.exit"),
          disabled: busy,
          on: { click: () => setReviewMultiMode(false) },
        },
        icon("close", 14),
      ),
    ),
  );
  host.appendChild(
    h(
      "div",
      { class: "bulk-selection-actions" },
      h(
        "button",
        {
          class: "btn ghost sm",
          disabled: busy || visibleCount === 0,
          on: { click: () => selectAllReviewMultiVisible() },
        },
        t("review.multi.selectAll"),
      ),
      h(
        "button",
        {
          class: "btn ghost sm",
          disabled: busy || count === 0,
          on: { click: () => clearReviewMultiSelection(false) },
        },
        t("review.multi.clear"),
      ),
    ),
  );
  const actions = h("div", { class: "bulk-actions" });
  // The four supported reviewer decisions. "unreviewed" is intentionally not
  // offered in bulk: it is a reset, not a review decision.
  for (const choice of REVIEW_CHOICES.filter((c) => c.status !== "unreviewed")) {
    actions.appendChild(
      h(
        "button",
        {
          class: "btn ghost sm bulk-action",
          title: t(choice.labelKey),
          disabled: busy || count === 0,
          on: { click: () => void beginBulkAction(choice.status, choice.labelKey) },
        },
        icon(choice.icon, 13),
        t(`${choice.labelKey}.short`),
      ),
    );
  }
  host.appendChild(actions);
  if (busy) host.appendChild(h("div", { class: "hint", text: t("review.multi.busy") }));
}

async function beginBulkAction(status: string, labelKey: string): Promise<void> {
  const selected = new Set(state.reviewMulti.selected);
  const findings = filteredFindings().filter((f) =>
    selected.has(findingKey(f.kind, f.finding_id)),
  );
  if (findings.length === 0) {
    toast(t("review.bulk.noEligible"), "info");
    return;
  }
  const confirmed = await openBulkConfirm({
    status,
    actionLabel: t(labelKey),
    findings,
  });
  if (!confirmed) return;
  if (confirmed.items.length === 0) {
    toast(t("review.bulk.noEligible"), "info");
    return;
  }
  const result = await applyBulkReview(status, confirmed.note, confirmed.items);
  if (result) {
    setReviewMultiMode(false);
  }
}

interface BulkConfirmResult {
  note: string | null;
  items: BulkReviewItem[];
}

function openBulkConfirm(opts: {
  status: string;
  actionLabel: string;
  findings: Finding[];
}): Promise<BulkConfirmResult | null> {
  return new Promise((resolve) => {
    let closed = false;
    let eligible: Finding[] = [];
    let ineligible: Finding[] = [];
    const selectedKeys = opts.findings.map((f) => findingKey(f.kind, f.finding_id));
    const keyOf = (finding: Finding) => findingKey(finding.kind, finding.finding_id);

    const summary = h("p", { class: "bulk-confirm-summary" });
    const eligibleCount = h("p", { class: "hint" });
    const ineligibleNote = h("p", { class: "bulk-confirm-ineligible" });
    const listHost = h("div", { class: "bulk-confirm-lists" });
    const noteInput = h("textarea", {
      class: "input review-note",
      attrs: {
        rows: "3",
        placeholder: t("review.bulk.notePlaceholder"),
        "aria-label": t("review.bulk.noteLabel"),
      },
    }) as HTMLTextAreaElement;
    let close: () => void = () => {};
    const applyBtn = h("button", {
      class: "btn primary",
      text: t("review.bulk.apply"),
      disabled: true,
      on: { click: () => finish(true) },
    }) as HTMLButtonElement;

    const refresh = () => {
      const split = splitBulkEligibility(
        opts.findings,
        selectedKeys,
        keyOf,
        opts.status,
        noteInput.value,
      );
      eligible = split.eligible;
      ineligible = split.ineligible;
      summary.textContent = t("review.bulk.confirmMessage", {
        action: opts.actionLabel,
        n: eligible.length,
      });
      eligibleCount.textContent = t("review.bulk.eligibleCount", { n: eligible.length });
      ineligibleNote.style.display = ineligible.length ? "" : "none";
      ineligibleNote.textContent = ineligible.length
        ? t("review.bulk.ineligible", { n: ineligible.length })
        : "";
      clear(listHost);
      if (eligible.length) {
        listHost.appendChild(bulkConfirmGroup(t("review.bulk.listHeading"), eligible, keyOf));
      }
      if (ineligible.length) {
        listHost.appendChild(
          bulkConfirmGroup(t("review.bulk.listIneligibleHeading"), ineligible, keyOf),
        );
      }
      applyBtn.disabled = eligible.length === 0;
      applyBtn.textContent = t("review.bulk.applyCount", { n: eligible.length });
    };

    noteInput.addEventListener("input", refresh);
    refresh();

    const body = h(
      "div",
      { class: "bulk-confirm-body" },
      summary,
      eligibleCount,
      ineligibleNote,
      listHost,
      h("label", { class: "review-field-label", text: t("review.bulk.noteLabel") }),
      noteInput,
      h("div", { class: "hint", text: t("review.bulk.noteHelp") }),
    );
    const footer = h(
      "div",
      { class: "row" },
      h("button", {
        class: "btn",
        text: t("review.bulk.cancel"),
        on: { click: () => finish(false) },
      }),
      applyBtn,
    );

    const finish = (confirmed: boolean) => {
      if (closed) return;
      closed = true;
      close();
      if (!confirmed || eligible.length === 0) {
        resolve(null);
        return;
      }
      resolve({
        note: noteInput.value.trim() || null,
        items: eligible.map((finding) => ({
          kind: finding.kind,
          findingId: finding.finding_id,
          expectedRevision: finding.review_revision,
        })),
      });
    };

    close = openModal({
      title: t("review.bulk.confirmTitle"),
      body,
      footer,
      wide: true,
      onClose: () => finish(false),
    });
  });
}

function bulkConfirmGroup(
  heading: string,
  findings: Finding[],
  keyOf: (finding: Finding) => string,
): HTMLElement {
  const shown = findings.slice(0, 200);
  return h(
    "div",
    { class: "bulk-confirm-group" },
    h("h4", { text: `${heading} (${formatNumber(findings.length)})` }),
    h(
      "div",
      { class: "bulk-confirm-rows" },
      ...shown.map((finding) =>
        h(
          "div",
          { class: "bulk-confirm-row", dataset: { findingKey: keyOf(finding) } },
          h("span", { class: "li-id", text: `#${finding.finding_id}` }),
          h("span", { class: "bulk-confirm-title", text: engineText(finding, "title") }),
          reviewStatusBadge(finding.review_status),
        ),
      ),
    ),
    findings.length > shown.length
      ? h("div", {
          class: "hint",
          text: `${formatNumber(findings.length - shown.length)} fleiri athugasemdir`,
        })
      : null,
  );
}

// ---------------------------------------------------------------------------

async function updatePanes(sourceNav: HTMLElement, targetNav: HTMLElement): Promise<void> {
  const project = selectedProject();
  const finding = currentFinding();
  if (!project || !sourcePane || !targetPane) return;

  // Project *and* run identity scope every asynchronous PDF load. A re-analysis
  // can keep the project id while moving the run id, so checking the project
  // alone is insufficient.
  const paneContext: PaneEvidenceContext = {
    projectId: project.id,
    runId: state.contract?.run.run_id ?? null,
  };
  const generation = paneEvidenceGuard.begin(paneContext);
  const stillCurrent = () =>
    paneEvidenceGuard.isCurrent(generation.seq, paneContext) &&
    selectedProject()?.id === project.id;

  if (generation.changed) {
    sourcePane.clearDoc();
    targetPane.clearDoc();
    sourcePane.setEvidence([], 0);
    targetPane.setEvidence([], 0);
    renderEvidenceNav(sourceNav, [], 0, "source");
    renderEvidenceNav(targetNav, [], 0, "target");
  }

  if (!paneContext.runId) {
    // The new contract has not arrived. Never leave the previous project's
    // drawing visible while the identity is unresolved.
    sourcePane.clearDoc();
    targetPane.clearDoc();
    sourcePane.showEmpty(t("review.pdf.loading"), "");
    targetPane.showEmpty(t("review.pdf.loading"), "");
    return;
  }

  if (!finding) {
    sourcePane.clearDoc();
    targetPane.clearDoc();
    sourcePane.setEvidence([], 0);
    targetPane.setEvidence([], 0);
    renderEvidenceNav(sourceNav, [], 0, "source");
    renderEvidenceNav(targetNav, [], 0, "target");
    sourcePane.showEmpty(t("review.noDrawings"), "");
    targetPane.showEmpty(t("review.noDrawings"), "");
    return;
  }

  const sourceLocs = finding.evidence.source_locations.length
    ? finding.evidence.source_locations
    : finding.evidence.source
      ? [finding.evidence.source]
      : [];
  const targetLocs = finding.evidence.target_locations.length
    ? finding.evidence.target_locations
    : (finding.evidence.target_references ?? []).length
      ? (finding.evidence.target_references ?? []).map(referenceSide)
      : finding.evidence.target
        ? [finding.evidence.target]
        : [];

  const tIdx = Math.min(state.selection.targetIndex, Math.max(0, targetLocs.length - 1));

  // EV-3D: the persisted extension-line boxes of the contradicted member are
  // shown by the existing evidence overlay. They are appended after the real
  // evidence rows so the primary member/overall boxes keep their indices.
  const sourceWithExtents = sourceLocs.concat(
    chainMemberExtentSides(finding, sourceLocs[0]),
  );
  // The navigation clamp must use the presented list: clamping to the base
  // evidence count made the two appended extension-line items unreachable.
  const sIdx = Math.min(
    state.selection.sourceIndex,
    Math.max(0, sourceWithExtents.length - 1),
  );

  sourcePane.setEvidence(sourceWithExtents, sIdx);
  targetPane.setEvidence(targetLocs, tIdx);
  renderEvidenceNav(sourceNav, sourceWithExtents, sIdx, "source");
  renderEvidenceNav(targetNav, targetLocs, tIdx, "target");

  const sourceSide = sourceWithExtents[sIdx];
  const targetSide = targetLocs[tIdx];

  if (sourceSide?.pdf.rel_path) {
    await sourcePane.load(project.id, sourceSide.pdf.rel_path);
    if (!stillCurrent()) return;
    await sourcePane.focusEvidence();
    if (!stillCurrent()) return;
  } else {
    sourcePane.showEmpty(t("review.pdf.notFound"), t("review.noDrawings"));
  }

  if (targetSide?.pdf.rel_path && targetSide.pdf.available) {
    await targetPane.load(project.id, targetSide.pdf.rel_path);
    if (!stillCurrent()) return;
    await targetPane.focusEvidence();
    if (!stillCurrent()) return;
  } else if (targetSide && targetSide.observed_evidence === false) {
    // Reference context without a real target PDF. Never fall back to the
    // source PDF: the reviewer must see that the target itself is unresolved.
    targetPane.clearDoc();
    targetPane.showEmpty(
      t("review.evidence.missingTarget"),
      (targetSide.reference_resolution
        ? engineText(targetSide.reference_resolution, "note")
        : "") || engineTextPlain(targetSide.location.reason, targetSide.location.reason_en),
    );
  } else {
    targetPane.clearDoc();
    targetPane.showEmpty(t("review.noTarget"), "");
  }
}

/** A target reference rendered as explicit, non-observed context. */
function referenceSide(ref: TargetReference): EvidenceSide {
  return {
    role: "target",
    evidence_role: "target_reference",
    observed_evidence: false,
    evidence_id: null,
    drawing_identifier: ref.drawing_identifier,
    reference_identifier: ref.reference_identifier,
    marker_label: null,
    page_uid: ref.page_uid,
    page_index: ref.page_index,
    pdf: ref.pdf,
    frame: { cropbox: [], mediabox: [], page_rect: [], rotation: null, coordinate_origin: "top-left", coordinate_unit: "pt" },
    reference_resolution: {
      status: ref.resolution_status,
      label_is: ref.resolution_label_is,
      label_en: ref.resolution_label_en,
      class: ref.resolution_class ?? null,
      resolved: ref.resolved,
      pdf_available: ref.pdf?.available ?? false,
      observed_evidence: false,
      note_is: ref.evidence_note_is,
      note_en: ref.evidence_note_en,
    },
    location: {
      status: "sheet_only",
      reason: ref.evidence_note_is || "",
      reason_en: ref.evidence_note_en,
      rect: null,
      point: null,
      source_text: ref.reference_identifier,
      native_span_anchor: null,
      confidence: null,
      provenance: {
        origin: "target_reference",
        resolution_status: ref.resolution_status,
        observed_evidence: false,
      },
    },
  };
}

function sideRelPath(side: EvidenceSide | undefined): string | null {
  return side?.pdf.rel_path ?? null;
}

/**
 * The persisted extension-line boxes of the contradicted member, shown with the
 * existing evidence overlay. Only boxes recorded by R-J7 are used; nothing is
 * derived from the printed value or from other geometry.
 */
function chainMemberExtentSides(
  finding: Finding,
  source: EvidenceSide | undefined,
): EvidenceSide[] {
  const boxes = finding.chain_member?.member.extension_line_boxes ?? [];
  if (!source || !source.pdf.rel_path || boxes.length === 0) return [];
  return boxes.map((box, index) => {
    const [x0, y0, x1, y1] = box;
    return {
      role: "source",
      evidence_role: "chain_member_extent",
      observed_evidence: true,
      evidence_id: null,
      drawing_identifier: source.drawing_identifier,
      page_uid: source.page_uid,
      page_index: source.page_index,
      pdf: source.pdf,
      frame: source.frame,
      location: {
        status: "exact",
        reason: t("review.chainMember.memberDrawn"),
        rect: {
          x0,
          y0,
          x1,
          y1,
          width: x1 - x0,
          height: y1 - y0,
        },
        point: null,
        source_text: finding.chain_member?.member.printed_text ?? null,
        native_span_anchor: null,
        confidence: null,
        provenance: {
          origin: "chain_member_extension_lines",
          ordinal: index,
        },
      },
    };
  });
}

function evidenceTypeLabel(side: EvidenceSide): string {
  if (side.observed_evidence === false) {
    return (
      (side.reference_resolution ? engineText(side.reference_resolution, "label") : "") ||
      t("review.evidence.context")
    );
  }
  switch (side.evidence_role) {
    case "marker":
      return `${t("review.evidence.marker")} ${side.marker_label ?? ""}`.trim();
    case "reference":
      return `${t("review.evidence.reference")} ${side.reference_identifier ?? ""}`.trim();
    case "comparison_anchor":
    case "comparison_region":
      return t("review.evidence.comparison");
    case "visual_observation":
      return t("review.evidence.visual");
    case "chain_member_text":
      return t("review.evidence.chainMember");
    case "chain_overall_text":
      return t("review.evidence.chainOverall");
    case "chain_member_sibling":
      return t("review.evidence.chainSibling");
    case "chain_member_extent":
      return t("review.evidence.chainMemberExtent");
    default:
      return t("review.evidence.observed");
  }
}

function renderEvidenceNav(
  nav: HTMLElement,
  locations: EvidenceSide[],
  activeIndex: number,
  role: "source" | "target",
): void {
  clear(nav);
  if (locations.length === 0) {
    nav.appendChild(h("span", { class: "loc-reason", text: role === "target" ? t("review.noTarget") : t("review.noDrawings") }));
    return;
  }
  const active = locations[activeIndex];
  const status = active?.location.status ?? "sheet_only";
  const setIdx = (i: number) => {
    const clamped = Math.max(0, Math.min(locations.length - 1, i));
    state.selection = {
      ...state.selection,
      sourceIndex: role === "source" ? clamped : state.selection.sourceIndex,
      targetIndex: role === "target" ? clamped : state.selection.targetIndex,
    };
    emit("selection");
  };

  if (active?.observed_evidence === false) {
    nav.appendChild(badge(t("review.evidence.context"), "plain"));
  } else {
    nav.appendChild(locationBadge(status));
  }
  if (locations.length > 1) {
    nav.appendChild(
      h(
        "div",
        { class: "row", style: { gap: "4px" } },
        h("button", { class: "btn ghost icon-only sm", title: t("review.location.prev"), disabled: activeIndex <= 0, on: { click: () => setIdx(activeIndex - 1) } }, icon("chevronLeft", 14)),
        h("span", { class: "loc-label", text: t("review.location.navigator", { n: activeIndex + 1, total: locations.length }) }),
        h("button", { class: "btn ghost icon-only sm", title: t("review.location.next"), disabled: activeIndex >= locations.length - 1, on: { click: () => setIdx(activeIndex + 1) } }, icon("chevronRight", 14)),
      ),
    );
  } else {
    nav.appendChild(h("span", { class: "loc-label", text: t("review.location.navigator", { n: 1, total: 1 }) }));
  }
  if (active?.observed_evidence === false) {
    nav.appendChild(h("span", { class: "loc-reason", text: evidenceTypeLabel(active) }));
  } else {
    const reason =
      status === "approximate"
        ? t("review.location.approximateHelp")
        : status === "sheet_only"
          ? t("review.location.sheetOnlyHelp")
          : t("review.location.exactHelp");
    nav.appendChild(h("span", { class: "loc-reason", text: reason }));
  }
  const drawingLabel = active?.drawing_identifier
    || (sideRelPath(active) ? stripPdfExtension(fileNameOf(sideRelPath(active)!)) : "");
  if (drawingLabel) {
    nav.appendChild(h("span", { class: "pane-sub", text: drawingLabel }));
  }
  if (active?.observed_evidence !== false && active?.evidence_role) {
    nav.appendChild(h("span", { class: "pane-sub", text: evidenceTypeLabel(active) }));
  }
}

// ---------------------------------------------------------------------------

function renderDetailsPanel(container: HTMLElement): void {
  // A review-status change re-renders this panel. Preserve the reader's place
  // and the keyboard focus on the chosen status instead of silently jumping the
  // inner `.details-scroll` back to the top. A *different* finding, however,
  // must open at its own beginning.
  const currentKey = state.selection.findingKey ?? "";
  const previousKey = container.dataset.findingKey ?? null;
  const sameFinding = previousKey !== null && previousKey === currentKey;
  const priorScroll = sameFinding
    ? container.querySelector<HTMLElement>(".details-scroll")?.scrollTop ?? 0
    : 0;
  const focusedStatus = sameFinding
    ? (document.activeElement as HTMLElement | null)?.dataset?.reviewStatus ?? null
    : null;
  container.dataset.findingKey = currentKey;
  clear(container);
  const finding = currentFinding();
  const project = selectedProject();

  if (!finding || !project) {
    historyHost = null;
    dirtyMarker = null;
    discardButton = null;
    container.appendChild(emptyState("review", t("review.noFinding"), t("review.noFindingHelp")));
    return;
  }

  const section = (title: string, content: Node | string) =>
    h(
      "div",
      { class: "details-section" },
      h("h4", { text: title }),
      typeof content === "string" ? h("p", { text: content }) : content,
    );

  const sources = sourceDrawings(finding);
  const sourceId =
    sources.join("; ") ||
    finding.evidence.source?.drawing_identifier ||
    (finding.evidence.source?.pdf.rel_path ? stripPdfExtension(fileNameOf(finding.evidence.source.pdf.rel_path)) : "–");
  const refs = targetReferences(finding);
  const targetId =
    (refs.length ? targetReferenceLabel(finding) : "") ||
    finding.evidence.target?.drawing_identifier ||
    (finding.evidence.target?.pdf.rel_path ? stripPdfExtension(fileNameOf(finding.evidence.target.pdf.rel_path)) : t("review.noTarget"));
  const targetState = refs.length
    ? refs
        .map((r) => `${r.drawing_identifier}: ${engineText(r, "resolution_label") || referenceStatusLabel(r.resolution_status)}${r.pdf?.available ? "" : ` (${t("review.evidence.noPdf")})`}`)
        .join("; ")
    : "";

  const findingSummary = engineText(finding, "summary");
  const findingDetail = engineText(finding, "detail");
  const findingUncertainty = engineText(finding, "uncertainty");

  const head = h(
    "div",
    { class: "finding-nav" },
    h("div", { class: "row wrap" }, severityBadge(finding.severity), confidenceBadge(finding.confidence), reviewStatusBadge(finding.review_status), finding.machine_stale ? badge(t("review.stale"), "sev-warning") : null),
  );

  const scroll = h(
    "div",
    { class: "details-scroll" },
    h("div", { class: "details-title", text: engineText(finding, "title") }),
    // EV-15B-5: in English, say plainly when part of this finding's text is still Icelandic.
    fallsBackToIcelandic(finding, "title") ||
    fallsBackToIcelandic(finding, "summary") ||
    fallsBackToIcelandic(finding, "detail")
      ? h("div", { class: "hint", text: t("review.englishFallback") })
      : null,
    h("div", { class: "row wrap" }, categoryBadge(finding.category), badge(vocab("findingKind", finding.kind), "plain"), finding.rule_id ? h("span", { class: "pill-run", text: finding.rule_id }) : null),
    h(
      "div",
      { class: "callout info" },
      icon("info", 16),
      h("span", {
        text:
          finding.category === "revision_dimension_change"
            ? t("review.revisionTrustNote")
            : t("review.trustNote"),
      }),
    ),
    section(t("review.detail.explanation"), engineText(finding, "summary")),
    // The observations section is shown only when the detail adds something to the
    // summary; the comparison is made on the language actually displayed.
    findingDetail && findingDetail !== findingSummary ? section(t("review.detail.observations"), localizeFindingDetail(findingDetail)) : null,
    chainMemberDetailSection(finding.chain_member),
    section(
      t("review.detail.source"),
      h(
        "div",
        { class: "kv-list" },
        kv(t("review.detail.source"), sourceId),
        kv(t("review.detail.target"), targetId),
        targetState ? kv(t("review.detail.targetState"), targetState) : null,
        kv(t("review.detail.comparison"), vocab("category", finding.category)),
      ),
    ),
    section(
      t("review.detail.provenance"),
      h(
        "div",
        { class: "kv-list" },
        kv(t("review.detail.evidenceContract"), finding.evidence.source_locations[0]?.location.provenance?.origin as string || "–"),
        kv(t("review.detail.pageUid"), (finding.evidence.source?.page_uid || "–").slice(0, 16)),
        kv(t("review.detail.fingerprint"), finding.fingerprint.slice(0, 16)),
      ),
    ),
    findingUncertainty ? section(t("review.detail.uncertainty"), findingUncertainty) : null,
    finding.duplicate_claims?.length
      ? h("div", {
          class: "hint",
          text: t("review.detail.duplicateClaims"),
        })
      : null,
    section(
      t("review.detail.reviewStatus"),
      h(
        "div",
        {},
        h(
          "div",
          { class: "row wrap" },
          reviewStatusBadge(finding.review_status),
          finding.machine_stale ? badge(t("review.stale"), "sev-warning") : null,
          finding.reviewed_by ? h("span", { class: "hint", text: `${t("review.reviewer")}: ${finding.reviewed_by}` }) : null,
          finding.reviewed_at ? h("span", { class: "hint", text: formatDateTime(finding.reviewed_at) }) : null,
          h("span", { class: "hint", text: `${t("review.revision")}: ${formatNumber(finding.review_revision)}` }),
        ),
        finding.machine_stale ? h("div", { class: "hint", text: t("review.stale.help") }) : null,
        finding.review_note
          ? h(
              "div",
              {},
              h("div", { class: "review-field-label", text: t("review.note") }),
              h("div", { class: "history-note", text: finding.review_note }),
            )
          : null,
      ),
    ),
    reviewPanel(finding),
  );

  container.appendChild(head);
  container.appendChild(scroll);
  if (focusedStatus) {
    const buttons = [...scroll.querySelectorAll<HTMLElement>("button[data-review-status]")];
    buttons.find((b) => b.dataset.reviewStatus === focusedStatus)?.focus({ preventScroll: true });
  }
  // Restore after focusing: some WebView builds reveal a focused descendant
  // even with preventScroll, which would otherwise leave the panel at the end.
  if (priorScroll > 0) scroll.scrollTop = priorScroll;
}

function kv(k: string, v: string): HTMLElement {
  return h("div", { class: "kv" }, h("span", { class: "k", text: k }), h("span", { class: "v mono", text: v }));
}

/**
 * EV-3D R-J7 evidence block. Every displayed number comes from the review
 * contract; the UI formats it but never recomputes a length or chooses a
 * correct value.
 */
function chainMemberDetailSection(
  chainMember: ChainMemberEvidence | null | undefined,
): HTMLElement | null {
  if (!chainMember) return null;
  const member = chainMember.member ?? {};
  const overall = chainMember.overall ?? {};
  return h(
    "div",
    { class: "details-section" },
    h("h4", { text: t("review.chainMember.heading") }),
    h(
      "div",
      { class: "kv-list" },
      kv(
        t("review.chainMember.memberPrinted"),
        member.printed_text
          ? `${member.printed_text} mm`
          : formatMm(member.printed_mm),
      ),
      kv(t("review.chainMember.memberDrawn"), formatMmWithUnit(member.geometric_mm)),
      kv(
        t("review.chainMember.overallPrinted"),
        overall.printed_text
          ? `${overall.printed_text} mm`
          : formatMm(overall.printed_mm),
      ),
      kv(
        t("review.chainMember.geometricSum"),
        formatMmWithUnit(overall.geometric_sum_mm),
      ),
    ),
    h("div", { class: "hint", text: t("review.chainMember.note") }),
  );
}

// The human-review decisions offered in the workspace. Wording is deliberate:
// it never suggests the machine approved or rejected engineering work.
const REVIEW_CHOICES: { status: string; labelKey: string; icon: string }[] = [
  { status: "accepted", labelKey: "review.actions.confirm", icon: "check" },
  { status: "rejected", labelKey: "review.actions.reject", icon: "close" },
  { status: "deferred", labelKey: "review.actions.defer", icon: "alert" },
  { status: "resolved", labelKey: "review.actions.resolve", icon: "target" },
  { status: "unreviewed", labelKey: "review.actions.reset", icon: "restore" },
];

function goToNextFinding(): void {
  const findings = filteredFindings();
  if (findings.length === 0) return;
  const index = findings.findIndex(
    (f) => findingKey(f.kind, f.finding_id) === state.selection.findingKey,
  );
  const next = index >= 0 ? (index + 1) % findings.length : 0;
  openFindingInReview(findings[next].kind, findings[next].finding_id);
}

/**
 * Jump to the next finding that has no recorded decision, within the current
 * list view. A null result means the current view has no other undecided row, so
 * the selection is never silently wrapped back onto itself.
 */
function goToNextUndecided(): void {
  const next = nextUndecidedFinding(filteredFindings(), state.selection.findingKey);
  if (!next) {
    toast(t("review.nextUndecided.none"), "info");
    return;
  }
  openFindingInReview(next.kind, next.finding_id);
}

function renderHistory(host: HTMLElement): void {
  clear(host);
  const key = state.selection.findingKey;
  const events: ReviewEvent[] | undefined = key ? state.reviewHistory[key] : undefined;
  host.appendChild(h("h4", { text: t("review.history") }));
  if (!events || events.length === 0) {
    host.appendChild(h("p", { class: "hint", text: t("review.history.empty") }));
    return;
  }
  const list = h("div", { class: "kv-list" });
  for (const ev of [...events].reverse()) {
    list.appendChild(
      h(
        "div",
        { class: "history-item" },
        h(
          "div",
          { class: "row wrap" },
          reviewStatusBadge(ev.previous_status),
          h("span", { class: "hint", text: "→" }),
          reviewStatusBadge(ev.new_status),
          h("span", { class: "hint", text: formatDateTime(ev.reviewed_at) }),
        ),
        h("div", { class: "hint", text: `${t("review.history.by")}: ${ev.reviewed_by}` }),
        ev.note ? h("div", { class: "history-note", text: ev.note }) : null,
      ),
    );
  }
  host.appendChild(list);
}

/**
 * PHASE 3C-1 previous-decision banner.
 *
 * A carried decision is never applied automatically: the new finding stays
 * "Óyfirfarið" until the reviewer explicitly confirms or uses the previous
 * decision as a draft. A dirty draft can never confirm or prefill.
 */
function previousDecisionBanner(finding: Finding): HTMLElement | null {
  const view = previousDecisionView(finding, state.reviewDraft.dirty);
  previousConfirmButton = null;
  previousPrefillButton = null;
  previousConfirmCapability = false;
  if (!view) return null;

  const pd = view.previous;
  // EV-14G F1: the status is nullable; a confirmable banner always has one.
  const confirmStatus =
    pd.status === "accepted" || pd.status === "deferred" ? pd.status : null;
  const confirmable = view.kind === "candidate" && confirmStatus !== null;
  const actions = h("div", { class: "row wrap", style: { gap: "8px", marginTop: "8px" } });

  if (confirmable) {
    const confirmBtn = h(
      "button",
      {
        class: "btn primary sm",
        disabled: !view.canConfirm || state.reviewDraft.saving,
        title: state.reviewDraft.dirty ? t("review.previous.dirtyBlocked") : "",
        on: {
          click: async () => {
            if (state.reviewDraft.saving) return;
            // A confirmable banner always carries a status; the guard narrows
            // the nullable engine value for the draft setter.
            if (pd.status === null) return;
            // Fill status + provenance note through the existing draft setters.
            // Setting the note first ensures the following status emit performs
            // the single re-render that shows the completed draft.
            setReviewNote(confirmationNote(pd));
            chooseReviewStatus(pd.status);
            await saveReview();
          },
        },
      },
      t("review.previous.confirm"),
    ) as HTMLButtonElement;
    previousConfirmButton = confirmBtn;
    previousConfirmCapability = !state.reviewDraft.saving;
    actions.appendChild(confirmBtn);
  }

  // EV-14G F1: a status-less or unknown-status entry has nothing to prefill, so
  // no prefill control is rendered at all (the reason text still is).
  if (view.kind === "needs" && hasKnownReviewStatus(pd.status)) {
    const prefillStatus = pd.status;
    const prefillBtn = h(
      "button",
      {
        class: "btn ghost sm",
        disabled: !view.canPrefill,
        title: state.reviewDraft.dirty ? t("review.previous.dirtyBlocked") : "",
        on: {
          click: () => {
            if (state.reviewDraft.dirty || state.reviewDraft.saving) return;
            // Draft only: the Phase 1B-R/1D guards still apply until Save.
            setReviewNote(confirmationNote(pd));
            chooseReviewStatus(prefillStatus);
          },
        },
      },
      t("review.previous.prefill"),
    ) as HTMLButtonElement;
    previousPrefillButton = prefillBtn;
    actions.appendChild(prefillBtn);
  }

  return h(
    "div",
    { class: "callout info previous-decision" },
    h(
      "div",
      { class: "row wrap", style: { gap: "6px", alignItems: "center" } },
      icon("info", 16),
      h("strong", { text: t(view.titleKey) }),
    ),
    h("p", {
      class: "hint",
      text: t(
        view.kind === "candidate"
          ? "review.previous.candidate.body"
          : "review.previous.needs.body",
        view.bodyParams,
      ),
    }),
    view.reasonKey ? h("p", { class: "hint", text: t(view.reasonKey) }) : null,
    pd.note
      ? h("div", {
          class: "history-note",
          style: { whiteSpace: "pre-wrap" },
          text: pd.note,
        })
      : null,
    actions,
  );
}

function reviewPanel(finding: Finding): HTMLElement {
  const draft = state.reviewDraft;

  const savedRow = h(
    "div",
    { class: "row wrap" },
    h("span", { class: "k", text: t("review.currentDecision") }),
    reviewStatusBadge(finding.review_status),
  );

  const choiceRow = h("div", { class: "row wrap", style: { gap: "6px" } });
  for (const choice of REVIEW_CHOICES) {
    const active = draft.status === choice.status;
    choiceRow.appendChild(
      h(
        "button",
        {
          class: `btn sm ${active ? "primary" : "ghost"}`,
          title: t(choice.labelKey),
          dataset: { reviewStatus: choice.status },
          on: { click: () => chooseReviewStatus(choice.status) },
        },
        icon(choice.icon, 14),
        t(choice.labelKey),
      ),
    );
  }

  const textarea = h("textarea", {
    class: "input review-note",
    attrs: {
      placeholder: t("review.note.placeholder"),
      "aria-label": t("review.note"),
      rows: "4",
    },
    // Typing updates only the draft + dirty marker; it must not re-render the
    // panel (which would steal focus from the textarea on every keystroke).
    on: { input: (e) => setReviewNote((e.target as HTMLTextAreaElement).value) },
  }) as HTMLTextAreaElement;
  textarea.value = draft.note;

  dirtyMarker = h("span", {
    class: "badge status-open",
    text: t("review.unsaved.title"),
    style: { display: hasUnsavedReview() ? "" : "none" },
  });

  // The draft is discarded only by this explicit action: selecting another
  // finding while dirty is refused, and there is no asynchronous confirm.
  discardButton = h(
    "button",
    {
      class: "btn ghost sm",
      title: t("review.unsaved.discardDraft"),
      style: { display: hasUnsavedReview() ? "" : "none" },
      on: { click: () => discardReviewDraft() },
    },
    t("review.unsaved.discardDraft"),
  );

  const saveBtn = h(
    "button",
    {
      class: "btn primary sm",
      disabled: draft.saving,
      on: {
        click: async () => {
          await saveReview();
        },
      },
    },
    icon("check", 14),
    draft.saving ? t("review.saving") : t("review.save"),
  );

  const saveNextBtn = h(
    "button",
    {
      class: "btn ghost sm",
      disabled: draft.saving,
      on: {
        click: async () => {
          const before = state.selection.findingKey;
          if (!(await saveReview())) return;
          // A saved rejection can already have moved the selection to the next
          // active finding; do not skip over it a second time.
          if (state.selection.findingKey === before) goToNextFinding();
        },
      },
    },
    t("review.next"),
    icon("chevronRight", 14),
  );

  const historyWrap = h("div", { class: "review-history" });
  historyHost = historyWrap;
  renderHistory(historyWrap);

  return h(
    "div",
    { class: "details-section review-panel" },
    h("h4", { text: t("review.actions.title") }),
    h("div", { class: "callout info" }, icon("info", 16), h("span", { text: t("review.actions.humanNote") })),
    previousDecisionBanner(finding),
    savedRow,
    h("div", { class: "review-field-label", text: t("review.actions.choose") }),
    choiceRow,
    h("label", { class: "review-field-label", text: t("review.note") }),
    textarea,
    h("div", { class: "hint", text: t("review.note.help") }),
    h("div", { class: "row wrap", style: { gap: "8px", marginTop: "8px" } }, saveBtn, saveNextBtn, dirtyMarker, discardButton),
    historyWrap,
  );
}
