/** Verkefni — project management, creation wizard and analysis controls. */

import { api, errorMessage } from "../api";
import { assistancePresentation } from "../analysis_status";
import { clear, h, icon, mount } from "../dom";
import { t, vocab } from "../i18n";
import { formatBytes, formatDateTime, formatNumber, shortenPath } from "../format";
import {
  emit,
  loadContract,
  loadProjects,
  on,
  pauseAnalysis,
  refreshVisualStatus,
  selectedProject,
  selectProject,
  setView,
  startAnalysis,
  state,
  stopAnalysis,
  toast,
} from "../state";
import type { AiSettings, ComparisonPairCoverage, ComparisonSummary, DraftField, FolderInspection, NativeComparisonCoverage, Project, ProjectDraft, V2LiveAuthorizationInfo } from "../types";
import { badge, confirmDialog, emptyState, openModal, runStatusBadge } from "../components/ui";

// The ordinary workflow starts one full engineering review. The older native-only
// level remains available only in a development runtime, where the mode selector
// is also exposed for controlled experiments.
let selectedLevel = "heild";
/**
 * Development-only explicit V2 selection control. The installed release always
 * uses the integrated V2 engineering layer for a full review; a development
 * process may opt in for controlled experiments.
 */
// Core 2: the ordinary full review defaults to the integrated offline
// engineering layer. A developer may still uncheck it explicitly to use the
// labelled V1 cloud path.
let selectedV2Mode = true;
/**
 * Development-only live/offline toggle. In the installed release the application
 * automatically uses DeepSeek when a recorded, content-bound consent exists and
 * otherwise performs the native/deterministic review and discloses the omission.
 */
let v2LiveMode = false;
let v2LiveInfo: V2LiveAuthorizationInfo | null = null;
let v2LiveLoadedFor: string | null = null;
// Safe, non-secret AI configuration for the product-neutral analysis status.
// `null` means "not loaded yet"; a failed load must not be retried every render.
let aiInfo: AiSettings | null = null;
let aiInfoLoading = false;
let aiInfoFailed = false;

function ensureAiInfo(): void {
  if (aiInfo !== null || aiInfoLoading || aiInfoFailed) return;
  aiInfoLoading = true;
  void api
    .getAiSettings()
    .then((info) => {
      aiInfo = info;
      emit("project");
    })
    .catch(() => {
      // Settings/key read failure is not an analysis error; keep the neutral
      // "optional assistance" state and do not retry on every render.
      aiInfoFailed = true;
    })
    .finally(() => {
      aiInfoLoading = false;
    });
}
let importing = false;
// Guards against duplicate remove/delete submissions while one is in flight.
let mutating = false;

export function mountVerkefni(container: HTMLElement): void {
  container.className = "content";
  const page = h("div", { class: "page" });
  const head = h("div", { class: "page-head" });
  const body = h("div", { class: "project-layout" });
  page.appendChild(head);
  page.appendChild(body);
  container.appendChild(page);

  // A settings change can add/remove the optional provider key. Refresh the
  // neutral analysis status without changing consent or analysis execution.
  on("ai", () => {
    aiInfo = null;
    aiInfoFailed = false;
    emit("project");
  });

  const renderHead = () => {
    mount(
      head,
      h("div", {}, h("h1", { text: t("projects.title") }), h("div", { class: "sub", text: t("projects.subtitle") })),
      h(
        "div",
        { class: "row" },
        h("button", { class: "btn", on: { click: openImportModal } }, icon("import", 16), t("projects.import")),
        h(
          "button",
          { class: "btn primary", on: { click: openNewProjectModal } },
          icon("plus", 16),
          t("projects.new"),
        ),
      ),
    );
  };

  const renderBody = () => {
    // Level/mode/consent controls rebuild this panel. Keep the reader's scroll
    // position and the keyboard focus on the control they just used instead of
    // letting `clear(body)` collapse the page and clamp `.content` to the top.
    const priorScroll = container.scrollTop;
    const active = document.activeElement;
    const focusKey =
      active instanceof HTMLInputElement && body.contains(active) && active.name
        ? { name: active.name, value: active.value }
        : null;
    const restoreViewport = () => {
      if (priorScroll > 0) container.scrollTop = priorScroll;
      if (!focusKey) return;
      const match = [...body.querySelectorAll<HTMLInputElement>("input")].find(
        (i) => i.name === focusKey.name && i.value === focusKey.value,
      );
      match?.focus({ preventScroll: true });
    };

    clear(body);
    if (state.projects.length === 0) {
      body.style.gridTemplateColumns = "1fr";
      body.appendChild(
        h(
          "div",
          { class: "card" },
          emptyState(
            "projects",
            t("projects.empty.title"),
            t("projects.empty.body"),
            h(
              "button",
              { class: "btn primary", on: { click: openNewProjectModal } },
              icon("plus", 16),
              t("projects.new"),
            ),
          ),
        ),
      );
      restoreViewport();
      return;
    }
    body.style.gridTemplateColumns = "";
    body.appendChild(projectList());
    body.appendChild(projectPanel());
    restoreViewport();
  };

  renderHead();
  renderBody();
  on("projects", renderBody);
  on("project", renderBody);
  on("job", renderBody);
  on("runStatus", renderBody);
  on("visualStatus", renderBody);
  on("contract", renderBody);
}

// ---------------------------------------------------------------------------

function projectList(): HTMLElement {
  const list = h("div", { class: "list" });
  const projects = [...state.projects].sort((a, b) => b.updated_at.localeCompare(a.updated_at));
  for (const project of projects) list.appendChild(projectCard(project));
  return h(
    "div",
    { class: "card" },
    h("div", { class: "card-head" }, h("h2", { text: `Verkefnalisti (${state.projects.length})` })),
    list,
  );
}

function projectCard(project: Project): HTMLElement {
  const active = state.selectedProjectId === project.id;
  const counts = projectCounts(project);
  return h(
    "div",
    { class: `list-item${active ? " active" : ""}`, on: { click: () => void selectProject(project.id) } },
    h(
      "div",
      { class: "row", style: { justifyContent: "space-between", gap: "10px" } },
      h("div", { class: "li-title", text: project.name }),
      project.kind === "imported" ? badge(t("projects.kind.imported"), "plain") : null,
    ),
    h("div", { class: "cell-sub", text: shortenPath(project.folder, 62) }),
    h(
      "div",
      { class: "li-meta" },
      badge(`${formatNumber(project.pdf_count)} ${t("projects.pdfCount")}`, "plain"),
      counts,
    ),
  );
}

/**
 * Durable execution outcome for the selected project.
 *
 * The in-memory job is gone after a restart, and the extraction run status can
 * say `completed` long before (or despite) the engineering pass. The persisted
 * V2/visual status and the merged reconciliation are authoritative, so a failed
 * or stopped run keeps its honest badge after reopen.
 */
function effectiveOutcome(): string | null {
  // A live shell job is authoritative while it runs: an already-failed input
  // must not make the whole project badge look like the analysis failed while
  // later stages are still processing.
  if (state.job?.active) return "running";
  const visual = state.visualStatus as
    | (typeof state.visualStatus & { status?: string; reconciliation?: Record<string, unknown> })
    | null;
  const contractV2 = state.contract?.analysis_mode?.v2;
  const recon =
    (visual?.reconciliation as Record<string, unknown> | undefined) ??
    (state.runStatus?.reconciliation as Record<string, unknown> | undefined) ??
    state.contract?.inventory?.reconciliation;
  const raw = String(
    (contractV2 as { execution_status?: string } | undefined)?.execution_status ??
      visual?.status ??
      "",
  ).toLowerCase();
  if (raw === "failed" || raw === "error") return "failed";
  if (raw === "stopped" || raw === "cancelled") return "stopped";
  if (raw === "paused" || raw === "pausing") return "paused";
  if (raw === "running") return "running";
  if (raw === "insufficient") return "completed_with_failures";
  if (recon) {
    if (recon.complete === true) return "completed";
    if (recon.processing_complete === true && recon.engineering_complete !== true) {
      return "completed_with_failures";
    }
  }
  const run = state.runStatus;
  if (run) {
    if (run.status === "failed") return "failed";
    if (run.status === "running" || run.status === "queued") return "running";
    if (run.status === "completed" || run.status === "complete") return "completed";
  }
  return null;
}

function projectCounts(project: Project): HTMLElement | null {
  if (state.selectedProjectId !== project.id) return null;
  const job = state.job;
  if (job && job.active) return badge(job.phase, "status-open");
  const outcome = effectiveOutcome();
  if (outcome && ["failed", "stopped", "paused", "completed_with_failures"].includes(outcome)) {
    return runStatusBadge(outcome);
  }
  const contract = state.contract;
  if (contract) return badge(`${formatNumber(contract.counts.total)} ${t("results.sum.athugasemdir")}`, "sev-inquiry");
  return null;
}

// ---------------------------------------------------------------------------

function projectPanel(): HTMLElement {
  const project = selectedProject();
  const panel = h("div", { class: "stack" });
  if (!project) {
    panel.appendChild(
      h("div", { class: "card" }, h("div", { class: "card-body" }, emptyState("target", t("projects.title"), t("projects.empty.body")))),
    );
    return panel;
  }
  panel.appendChild(projectDetailCard(project));
  panel.appendChild(analysisCard(project));
  panel.appendChild(analysisProgressCard());
  return panel;
}

function detailRow(key: string, value: Node | string): HTMLElement {
  return h(
    "div",
    { class: "kv" },
    h("span", { class: "k", text: key }),
    typeof value === "string" ? h("span", { class: "v", text: value }) : value,
  );
}

function projectDetailCard(project: Project): HTMLElement {
  const run = state.runStatus;
  const actions = h(
    "div",
    { class: "row wrap" },
    h(
      "button",
      { class: "btn", on: { click: async () => { await selectProject(project.id); setView("nidurstodur"); } } },
      icon("results", 15),
      t("projects.viewResults"),
    ),
    h(
      "button",
      { class: "btn ghost", title: t("common.revealInExplorer"), on: { click: () => api.revealFolder(project.relink_root || project.folder).catch((e) => toast(errorMessage(e), "error")) } },
      icon("folder", 15),
      t("common.revealInExplorer"),
    ),
    h(
      "button",
      { class: "btn ghost", on: { click: (e) => { e.stopPropagation(); void relinkProject(project); } } },
      icon("link", 15),
      t("projects.relink"),
    ),
    h(
      "button",
      {
        class: "btn ghost",
        title: t("projects.remove.title"),
        on: { click: (e) => { e.stopPropagation(); void removeFromApp(project); } },
      },
      icon("close", 15),
      t("projects.removeFromApp"),
    ),
    h(
      "button",
      {
        class: "btn danger ghost",
        title: t("projects.deleteModal.title"),
        on: { click: (e) => { e.stopPropagation(); void deleteProjectData(project); } },
      },
      icon("trash", 15),
      t("projects.deletePermanently"),
    ),
    h("div", { class: "spacer" }),
    h(
      "button",
      {
        class: "btn ghost sm",
        title: t("projects.verify"),
        on: {
          click: async () => {
            try {
              const res = await api.projectVerify(project.id);
              const folderExists = res.folder_exists as boolean;
              const note = (res.recovery_note as string) || "";
              if (res.recovered) {
                toast(note, "info");
                await loadProjects();
              } else {
                toast(folderExists ? t("projects.verifyToast") : t("projects.folderMissing"), folderExists ? "success" : "error");
              }
            } catch (err) {
              toast(errorMessage(err), "error");
            }
          },
        },
      },
      icon("check", 15),
      t("projects.verify"),
    ),
  );

  const body = h(
    "div",
    { class: "card-body stack" },
    h(
      "div",
      { class: "kv-list" },
      detailRow(t("projects.folder"), h("span", { class: "v mono", text: shortenPath(project.relink_root || project.folder, 46), title: project.relink_root || project.folder })),
      project.project_number ? detailRow(t("wizard.field.number"), project.project_number) : null,
      project.discipline ? detailRow(t("wizard.field.discipline"), project.discipline) : null,
      project.work_package ? detailRow(t("wizard.field.workPackage"), project.work_package) : null,
      detailRow(t("projects.pdfCount"), formatNumber(project.pdf_count)),
      detailRow(t("projects.size"), formatBytes(project.pdf_total_bytes)),
      detailRow(t("projects.run"), h("span", { class: "pill-run", text: project.run_id })),
      detailRow(
        t("projects.lastAnalysis"),
        runStatusBadge(effectiveOutcome() ?? "unknown"),
      ),
      detailRow(t("projects.registered"), formatDateTime(project.registered_at)),
      detailRow(t("projects.dataDir"), h("span", { class: "v mono", text: shortenPath(project.engine_data_dir, 42) })),
    ),
    project.description ? h("p", { class: "hint", text: project.description }) : null,
    run && typeof run.total_pages === "number"
      ? h("p", { class: "hint", text: `${formatNumber(run.total_pages)} síður · ${formatNumber(run.total_files)} skrár` })
      : null,
    h("div", { class: "divider" }),
    actions,
  );

  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "card-head" },
      h("h2", { text: project.name }),
      h("div", { class: "spacer" }),
      state.runStatus ? runStatusBadge(effectiveOutcome() ?? state.runStatus.status) : null,
    ),
    body,
  );
}

// ---------------------------------------------------------------------------
// Analysis controls
// ---------------------------------------------------------------------------

function analysisCard(project: Project): HTMLElement {
  const job = state.job;
  const active = !!job?.active;
  ensureAiInfo();
  // The consent state is computed by the Rust backend and sent with the project.
  // Consent is bound to the *content* identity of the registered collection, so
  // unchanged drawings stay authorized across repeated analyses and restarts (no
  // repeated prompt), while a changed collection becomes `stale` and must be
  // re-confirmed once. The GUI never upgrades a missing state to authorized:
  // a legacy/demo payload with no `cloud_consent` fails closed to `required`.
  const consent = project.cloud_consent ?? "required";
  const cloudReady = consent === "authorized";
  const consentStale = consent === "stale";

  const levelOption = (id: string, titleKey: string, descKey: string, enabled: boolean): HTMLElement => {
    const isSel = selectedLevel === id;
    return h(
      "label",
      { class: `stat${isSel ? " accent" : ""}`, style: { cursor: enabled ? "pointer" : "not-allowed", opacity: enabled ? "1" : "0.72" } },
      h(
        "div",
        { class: "row", style: { gap: "9px" } },
        h("input", {
          attrs: { type: "radio", name: "level", value: id, ...(isSel ? { checked: "checked" } : {}), ...(enabled ? {} : { disabled: "disabled" }) },
          on: {
            change: () => {
              if (!enabled) return;
              selectedLevel = id;
              // Core 2: the full-review default is the integrated offline
              // engineering layer. Selecting the explicit quick level does not
              // discard that default; returning to `heild` keeps it.
              emit("project");
            },
          },
        }),
        h("span", { class: "label", text: t(titleKey) }),
      ),
      h("p", { class: "hint", style: { marginTop: "6px" }, text: t(descKey) }),
    );
  };

  const cloudBlock = () =>
    h(
      "div",
      { class: "callout info stack" },
      h("div", { class: "row" }, icon("info", 16), h("b", { text: t("analysis.cloud.title") })),
      h("p", { class: "hint", text: t("analysis.cloud.explain") }),
      consentStale
        ? h(
            "div",
            { class: "callout warning stack" },
            h("span", { text: t("analysis.cloud.expired") }),
            h(
              "button",
              {
                class: "btn",
                on: {
                  click: async () => {
                    try {
                      await api.setCloudAuthorization(project.id, true);
                      await loadProjects();
                      toast(t("analysis.cloud.authorized"), "success");
                    } catch (err) {
                      toast(errorMessage(err), "error");
                    }
                  },
                },
              },
              icon("check", 15),
              t("analysis.cloud.reconfirm"),
            ),
          )
        : cloudReady
          ? h(
              "div",
              { class: "row" },
              badge(t("analysis.cloud.authorized"), "status-accepted"),
              h(
                "button",
                {
                  class: "btn ghost sm",
                  on: {
                    click: async () => {
                      try {
                        await api.setCloudAuthorization(project.id, false);
                        await loadProjects();
                        toast(t("analysis.cloud.revoke"), "info");
                      } catch (err) {
                        toast(errorMessage(err), "error");
                      }
                    },
                  },
                },
                t("analysis.cloud.revoke"),
              ),
            )
          : h(
              "button",
              {
                class: "btn",
                on: {
                  click: async () => {
                    try {
                      await api.setCloudAuthorization(project.id, true);
                      await loadProjects();
                      toast(t("analysis.cloud.authorized"), "success");
                    } catch (err) {
                      toast(errorMessage(err), "error");
                    }
                  },
                },
              },
              icon("check", 15),
              t("analysis.cloud.authorize"),
            ),
    );

  // The installed release always runs the integrated V2 engineering layer for a
  // full review; the ordinary user does not choose native vs AI. A development
  // process may still opt in explicitly. It is only in effect at `heild`, so the
  // displayed scope always matches the analysis actually launched.
  const v2Production = state.v2Available && !state.v2DevAvailable;
  const v2Mode =
    state.v2Available &&
    selectedLevel === "heild" &&
    (v2Production || selectedV2Mode);

  // Load the recorded live-V2 consent state once per project. The state is
  // authoritative from the backend and content-bound; the GUI never upgrades an
  // unknown/absent state to authorized.
  if (state.v2Available && v2LiveLoadedFor !== project.id) {
    v2LiveLoadedFor = project.id;
    v2LiveMode = false;
    v2LiveInfo = null;
    void api
      .v2LiveAuthorization(project.id)
      .then((info) => {
        v2LiveInfo = info;
        emit("project");
      })
      .catch(() => {
        /* leave unknown -> treated as required (fail closed) */
      });
  }
  const v2LiveConsent = v2LiveInfo?.state ?? "required";
  const v2LiveAuthorized = v2LiveConsent === "authorized";
  const v2LiveStale = v2LiveConsent === "stale";
  const aiKeyConfigured =
    aiInfo === null
      ? null
      : aiInfo.has_stored_key || aiInfo.has_env_key || aiInfo.source !== "none";
  const assistance = assistancePresentation({
    authorized: v2Mode ? v2LiveAuthorized : cloudReady,
    consentState: v2Mode ? v2LiveConsent : consent,
    aiKeyConfigured,
  });
  // In the installed release the technical choice is automatic: a valid consent
  // means DeepSeek is used where the planner justifies it; otherwise the review
  // still runs natively and says that AI-capable tasks were not executed.

  const grantV2Live = async () => {
    try {
      v2LiveInfo = await api.setV2LiveAuthorization(project.id, {
        authorized: true,
        overview: true,
        localizedCrops: true,
        cropExpansion: true,
        maxRequests: null,
      });
      v2LiveLoadedFor = project.id;
      toast(t("analysis.v2live.authorized"), "success");
      emit("project");
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  };
  const revokeV2Live = async () => {
    try {
      v2LiveInfo = await api.setV2LiveAuthorization(project.id, { authorized: false });
      v2LiveMode = false;
      toast(t("analysis.v2live.revoke"), "info");
      emit("project");
    } catch (err) {
      toast(errorMessage(err), "error");
    }
  };

  // The live V2 consent block. It states, explicitly, that rendered image
  // content (a whole-page overview and/or bounded localized crops) may leave the
  // workstation when live is chosen; the original PDFs and the project database
  // stay local.
  const v2LiveBlock = (): HTMLElement =>
    h(
      "div",
      { class: "callout info stack" },
      h("div", { class: "row" }, icon("info", 16), h("b", { text: t("analysis.v2live.title") })),
      h("p", { class: "hint", text: t("analysis.v2live.explain") }),
      v2LiveStale
        ? h(
            "div",
            { class: "callout warning stack" },
            h("span", { text: t("analysis.v2live.stale") }),
            h(
              "button",
              { class: "btn", on: { click: () => void grantV2Live() } },
              icon("check", 15),
              t("analysis.v2live.reconfirm"),
            ),
          )
        : v2LiveAuthorized
          ? h(
              "div",
              { class: "stack" },
              h(
                "div",
                { class: "row wrap" },
                badge(t("analysis.v2live.authorized"), "status-accepted"),
                h(
                  "button",
                  { class: "btn ghost sm", on: { click: () => void revokeV2Live() } },
                  t("analysis.v2live.revoke"),
                ),
              ),
              v2Production
                ? h("p", { class: "hint", text: t("analysis.v2live.auto") })
                : h(
                    "label",
                    { class: "row", style: { gap: "9px", cursor: "pointer" } },
                    h("input", {
                      attrs: {
                        type: "checkbox",
                        name: "v2livemode",
                        ...(v2LiveMode ? { checked: "checked" } : {}),
                      },
                      on: {
                        change: () => {
                          v2LiveMode = !v2LiveMode;
                          emit("project");
                        },
                      },
                    }),
                    h("span", { class: "label", text: t("analysis.v2live.run") }),
                  ),
            )
          : h(
              "button",
              { class: "btn", on: { click: () => void grantV2Live() } },
              icon("check", 15),
              t("analysis.v2live.authorize"),
            ),
    );

  const modeOption = (): HTMLElement =>
    h(
      "label",
      {
        class: `stat${v2Mode ? " accent" : ""}`,
        style: { cursor: "pointer" },
      },
      h(
        "div",
        { class: "row", style: { gap: "9px" } },
        h("input", {
          attrs: { type: "checkbox", name: "v2mode", ...(v2Mode ? { checked: "checked" } : {}) },
          on: {
            change: () => {
              selectedV2Mode = !selectedV2Mode;
              if (selectedV2Mode) selectedLevel = "heild";
              emit("project");
            },
          },
        }),
        h("span", { class: "label", text: t("analysis.mode.v2") }),
      ),
      h("p", { class: "hint", style: { marginTop: "6px" }, text: t("analysis.mode.v2.desc") }),
    );

  // The production review runs without a mode decision. A recorded consent makes
  // DeepSeek dispatch automatic; without one the native review still runs and the
  // UI states that AI-capable tasks were not executed. Development keeps its
  // explicit live/offline choice.
  const heildReady = v2Mode
    ? v2Production
      ? true
      : !v2LiveMode || v2LiveAuthorized
    : selectedLevel !== "heild" || cloudReady;

  // A historical run recorded as V1 must never be resumed as V2. The engine
  // refuses that mismatch by design, so the installed UI disables the action and
  // explains it rather than starting a doomed job. A new full review still uses
  // the integrated V2 workflow.
  const recordedMode = state.contract?.analysis_mode;
  // Historical V1 runs often carry `mode: "v1"` with `recorded: false` (the
  // legacy pipeline never wrote a mode row). Treat any contract that is not
  // explicitly V2 as V1 for the resume decision; an absent contract is left to
  // the existing readiness logic.
  const recordedV1 = Boolean(
    state.contract && recordedMode?.mode !== "v2_engineering",
  );
  const resumeBlocked = v2Production && recordedV1;

  const startFullReview = (resume: boolean) => {
    if (resume && resumeBlocked) {
      toast(t("analysis.resume.v1Unsupported"), "error");
      return;
    }
    if (!heildReady) {
      toast(v2Mode ? t("analysis.v2live.required") : t("analysis.cloud.required"), "error");
      return;
    }
    if (v2Mode) {
      const live = v2Production ? v2LiveAuthorized : v2LiveMode;
      if (v2Production && !v2LiveAuthorized) {
        toast(t("analysis.ai.skipped"), "info");
      }
      void startAnalysis("heild", {
        analysis_mode: "v2_engineering",
        offline_full_review: true,
        ocr: true,
        ...(live ? { cloud: true, provider: "deepseek" } : {}),
        ...(resume ? { resume: true } : {}),
      });
    } else if (selectedLevel === "heild") {
      void startAnalysis("heild", {
        cloud: true,
        provider: "deepseek",
        ...(resume ? { resume: true } : {}),
      });
    } else {
      void startAnalysis("grunn", resume ? { resume: true } : {});
    }
  };

  const runAgain = () => startFullReview(false);

  // "Halda greiningu áfram" is a distinct action from starting a new analysis:
  // it asks the backend to resume the latest compatible persisted visual run
  // (reusing its completed work) instead of planning a brand-new run.
  const resumeAnalysis = () => startFullReview(true);

  const controls = h(
    "div",
    { class: "row wrap" },
    active
      ? h(
          "div",
          { class: "row wrap", style: { gap: "8px" } },
          // Pause = durable cooperative stop that settles in-flight work and
          // stays resumable, distinct from Stop (which ends the run). The V2
          // provider loop has no cooperative-pause contract, so the installed
          // release must not offer a control that would silently do nothing.
          v2Production && v2Mode
            ? h("span", { class: "hint", text: t("analysis.pause.v2Unsupported") })
            : h(
                "button",
                {
                  class: "btn",
                  title: t("analysis.pause.hint"),
                  disabled:
                    !!job?.paused || !!state.visualStatus?.progress?.pausing,
                  on: { click: () => void pauseAnalysis() },
                },
                icon("pause", 16),
                t("analysis.pause"),
              ),
          h("button", { class: "btn danger", on: { click: () => void stopAnalysis() } }, icon("stop", 16), t("analysis.stop")),
        )
      : h(
          "button",
          {
            class: "btn primary",
            disabled: !heildReady,
            title: heildReady ? "" : t("analysis.cloud.required"),
            on: { click: runAgain },
          },
          icon("play", 16),
          v2Production
            ? t("analysis.review.start")
            : v2Mode
              ? t("analysis.mode.v2")
              : selectedLevel === "heild"
                ? t("analysis.heild.start")
                : t("analysis.run"),
        ),
    h(
      "button",
      {
        class: "btn ghost",
        title: resumeBlocked ? t("analysis.resume.v1Unsupported") : t("analysis.resume"),
        disabled: active || !heildReady || resumeBlocked,
        on: { click: resumeAnalysis },
      },
      icon("refresh", 15),
      t("analysis.resume"),
    ),
  );

  // Local OCR is an engine capability, never an inference from a provider key.
  // The box states the real availability state and the limitation when it is not
  // available; a page that needs OCR is never silently reported as fully read.
  const ocrCallout = (): HTMLElement => {
    if (selectedLevel !== "heild" || !v2Mode) {
      return h(
        "div",
        { class: "callout info" },
        icon("info", 16),
        h("span", { text: t("analysis.ocr.disabled") }),
      );
    }
    const ocr = state.ocrStatus;
    if (!ocr) {
      return h(
        "div",
        { class: "callout info" },
        icon("info", 16),
        h("span", { text: t("analysis.ocr.unknown") }),
      );
    }
    if (ocr.available) {
      return h(
        "div",
        { class: "callout info stack" },
        h(
          "div",
          { class: "row" },
          icon("check", 16),
          h("b", { text: t("analysis.ocr.title") }),
        ),
        h("span", { text: t("analysis.ocr.available") }),
        h("span", { class: "hint", text: t("analysis.ocr.limited") }),
      );
    }
    if (ocr.state === "disabled") {
      return h(
        "div",
        { class: "callout info" },
        icon("info", 16),
        h("span", { text: t("analysis.ocr.disabled") }),
      );
    }
    return h(
      "div",
      { class: "callout warning stack" },
      h(
        "div",
        { class: "row" },
        icon("alert", 16),
        h("b", { text: t("analysis.ocr.title") }),
      ),
      h("span", {
        text: t("analysis.ocr.unavailable", {
          reason: ocr.reason ?? "staðbundin keyrsla fannst ekki",
        }),
      }),
      h("span", { class: "hint", text: t("analysis.ocr.limited") }),
    );
  };

  const body = h(
    "div",
    { class: "card-body stack" },
    h(
      "div",
      { class: "stack" },
      // The installed release presents one full-review scope; the native-only
      // level and the explicit mode switch remain development diagnostics.
      v2Production
        ? null
        : levelOption("grunn", "analysis.level.grunn", "analysis.level.grunn.desc", true),
      levelOption("heild", "analysis.level.heild", "analysis.level.heild.desc", true),
    ),
    state.v2DevAvailable ? modeOption() : null,
    selectedLevel === "heild" && !v2Mode ? cloudBlock() : null,
    v2Mode ? v2LiveBlock() : null,
    h(
      "div",
      { class: `callout ${assistance.tone} stack` },
      h(
        "div",
        { class: "row" },
        icon("info", 16),
        h("b", { text: t(assistance.titleKey) }),
      ),
      h("span", { text: t(assistance.offlineKey) }),
      h("span", { text: t(assistance.assistanceKey) }),
      assistance.keyKey
        ? h("span", { class: "hint", text: t(assistance.keyKey) })
        : null,
    ),
    ocrCallout(),
    h("div", { class: "callout info" }, icon("info", 16), h("span", { text: t("analysis.noFabricated") })),
    controls,
  );

  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "card-head" },
      h("h2", { text: t("analysis.title") }),
      h("div", { class: "spacer" }),
      h("span", { class: "pill-run", text: project.run_id }),
    ),
    body,
  );
}

type StageState = "pending" | "running" | "complete" | "partial" | "skipped" | "failed";

/** Combine two stage verdicts without ever softening a failure. */
function worstStage(a: StageState, b: StageState): StageState {
  const severity: Record<StageState, number> = {
    complete: 0,
    skipped: 1,
    pending: 1,
    running: 2,
    partial: 3,
    failed: 4,
  };
  return severity[b] > severity[a] ? b : a;
}

function stageBadge(status: StageState): HTMLElement {
  const cls =
    status === "complete"
      ? "status-accepted"
      : status === "failed"
        ? "status-rejected"
        : status === "partial"
          ? "sev-warning"
          : status === "running"
            ? "status-open"
            : "status-unreviewed";
  return badge(t(`analysis.stage.state.${status}`), cls);
}

interface V2ComparisonCoverage {
  total: number;
  equal: number;
  different: number;
  notComparable: number;
  pc: ComparisonPairCoverage;
  engineeringComplete: boolean;
  unansweredMandatory: number;
  questionsTotal: number;
}

/**
 * The V2 comparison stage must be derived from the persisted V2 plan and
 * comparison records, not from the legacy V1 visual-task summary (which is empty
 * for a V2 run and would wrongly read as "no comparison work planned").
 *
 * V1 projects have no recorded V2 analysis mode and keep the existing stage
 * derivation untouched.
 */
function v2ComparisonCoverage(): V2ComparisonCoverage | null {
  const contract = state.contract;
  const mode = contract?.analysis_mode;
  const v2 = mode?.v2;
  if (!contract || !v2 || !mode || mode.mode === "v1") return null;
  const cmp = contract.comparisons;
  if (!cmp || !cmp.pair_coverage) return null;
  const pc = cmp.pair_coverage;
  const byState = cmp.by_state ?? {};
  return {
    total: cmp.count ?? 0,
    equal: Number(byState.comparable_equal ?? 0),
    different: Number(byState.comparable_different ?? 0),
    notComparable: Number(byState.not_comparable ?? 0),
    pc,
    engineeringComplete: Boolean(v2.engineering_complete),
    unansweredMandatory: Number(v2.unresolved_mandatory ?? 0),
    questionsTotal: Number(contract.questions?.total ?? 0),
  };
}

/**
 * CORE 3A: a same-sheet cross-view comparison is not a cross-drawing
 * relationship. When the legacy V1 summary says "no relationships", the stage
 * must still report the deterministic same-sheet work truthfully instead of
 * claiming that nothing was compared.
 *
 * CORE 3A-R keeps the units of counting explicit: distinct views, admitted view
 * pairs and engineering property comparisons are different quantities. A
 * property-comparison count is never labelled as a count of views.
 */
function nativeCrossViewCoverage(): NativeComparisonCoverage | null {
  const coverage = state.contract?.native_dimension_comparison;
  if (!coverage) return null;
  const status = String(coverage.cross_view_status ?? "").toLowerCase();
  // CORE 3A-F: a failed/stopped/interrupted pass is an engineering gap and must
  // stay visible even when it persisted no comparison, refusal or finding. The
  // neutral values are a completed pass and an inapplicable pass; a missing
  // value is a legacy report that never had cross-view metadata.
  const gap = !!status && status !== "completed" && status !== "not_applicable";
  if (gap) return coverage;
  if (status !== "completed") return null;
  const comparisons = Number(
    coverage.cross_view_property_comparisons_admitted ??
      coverage.cross_view_pairs_admitted ??
      0,
  );
  // ``refusal_events`` is the authoritative number of distinct refused or
  // unresolved candidate events and is a superset of ``pairs_refused`` (a pair
  // that reaches the pair stage and is refused contributes to both). It also
  // already includes ``cross_view_quarantined_candidates``. Summing any of them
  // double counts the same limitation. Keep one unit: limitation events.
  const refused = Number(
    coverage.cross_view_refusal_events ??
      coverage.cross_view_pairs_refused ??
      0,
  );
  const findings = Number(coverage.cross_view_findings ?? 0);
  if (comparisons === 0 && refused === 0 && findings === 0) return null;
  return coverage;
}

function crossViewStage(): { state: StageState; detail: string } | null {
  const coverage = nativeCrossViewCoverage();
  if (!coverage) return null;
  const status = String(coverage.cross_view_status ?? "").toLowerCase();
  if (status && status !== "completed" && status !== "not_applicable") {
    const reasonText = String(coverage.cross_view_reason ?? "").trim();
    const reason = reasonText ? `: ${reasonText}` : "";
    if (status === "failed") {
      return {
        state: "failed",
        detail: t("analysis.comparison.crossViewFailed", { reason }),
      };
    }
    if (status === "stopped") {
      return {
        state: "partial",
        detail: t("analysis.comparison.crossViewStopped", { reason }),
      };
    }
    if (status === "interrupted") {
      return {
        state: "partial",
        detail: t("analysis.comparison.crossViewInterrupted", { reason }),
      };
    }
    return {
      state: "partial",
      detail: t("analysis.comparison.crossViewIncomplete", { status, reason }),
    };
  }
  const views = Number(coverage.cross_view_distinct_views ?? 0);
  const viewPairs = Number(coverage.cross_view_view_pairs_admitted ?? 0);
  const comparisons = Number(
    coverage.cross_view_property_comparisons_admitted ??
      coverage.cross_view_pairs_admitted ??
      0,
  );
  const refused = Number(
    coverage.cross_view_refusal_events ??
      coverage.cross_view_pairs_refused ??
      0,
  );
  const different = Number(coverage.cross_view_different_comparisons ?? 0);
  const params = {
    v: formatNumber(views),
    p: formatNumber(viewPairs),
    n: formatNumber(comparisons),
    r: formatNumber(refused),
    d: formatNumber(different),
  };
  if (refused > 0) {
    return {
      state: "partial",
      detail: t("analysis.comparison.crossViewPartial", params),
    };
  }
  if (different > 0) {
    return {
      state: "complete",
      detail: t("analysis.comparison.crossViewComplete", params),
    };
  }
  return {
    state: "complete",
    detail: t("analysis.comparison.crossViewEqual", params),
  };
}

/**
 * CORE 3B: explicit revisions of the same base drawing are a real comparison
 * stage even when the legacy page-relationship summary says "no relationships".
 * A revision change is counted separately from an actionable difference, and a
 * refused/quarantined pair keeps the stage partial.
 */
function nativeCrossRevisionCoverage(): NativeComparisonCoverage | null {
  const coverage = state.contract?.native_dimension_comparison;
  if (!coverage) return null;
  const status = String(coverage.cross_revision_status ?? "").toLowerCase();
  if (!status) return null;
  if (status !== "completed" && status !== "not_applicable") return coverage;
  if (status !== "completed") return null;
  const admitted = Number(coverage.cross_revision_pairs_admitted ?? 0);
  const refused = Number(coverage.cross_revision_pairs_refused ?? 0);
  const quarantined = Number(
    coverage.cross_revision_quarantined_candidates ?? 0,
  );
  const different = Number(
    coverage.cross_revision_different_comparisons ?? 0,
  );
  if (admitted === 0 && refused === 0 && quarantined === 0 && different === 0) {
    return null;
  }
  return coverage;
}

function crossRevisionStage(): { state: StageState; detail: string } | null {
  const coverage = nativeCrossRevisionCoverage();
  if (!coverage) return null;
  const status = String(coverage.cross_revision_status ?? "").toLowerCase();
  const reasonText = String(coverage.cross_revision_reason ?? "").trim();
  const reason = reasonText ? `: ${reasonText}` : "";
  if (status === "failed") {
    return {
      state: "failed",
      detail: t("analysis.comparison.crossRevisionFailed", { reason }),
    };
  }
  if (status && status !== "completed") {
    return {
      state: "partial",
      detail: t("analysis.comparison.crossRevisionIncomplete", {
        status,
        reason,
      }),
    };
  }
  const admitted = Number(coverage.cross_revision_pairs_admitted ?? 0);
  const different = Number(
    coverage.cross_revision_different_comparisons ?? 0,
  );
  const refused =
    Number(coverage.cross_revision_pairs_refused ?? 0) +
    Number(coverage.cross_revision_quarantined_candidates ?? 0);
  const params = {
    admitted: formatNumber(admitted),
    d: formatNumber(different),
    r: formatNumber(refused),
  };
  if (refused > 0) {
    return {
      state: "partial",
      detail: t("analysis.comparison.crossRevisionPartial", params),
    };
  }
  if (different > 0) {
    return {
      state: "complete",
      detail: t("analysis.comparison.crossRevisionComplete", params),
    };
  }
  return {
    state: "complete",
    detail: t("analysis.comparison.crossRevisionEqual", params),
  };
}

function computeStages(): Array<{ label: string; state: StageState; detail: string }> {
  const job = state.job;
  const run = state.runStatus;
  const visual = state.visualStatus;
  const active = !!job?.active;
  const done = job?.completed_steps ?? [];

  // Registration — a project's run is created at registration time.
  const registration: StageState = run || job ? "complete" : "pending";

  // Reading — deterministic extraction/index coverage from the persisted DB.
  const states = (run?.page_states ?? {}) as Record<string, number>;
  const total = Number(run?.total_pages ?? 0);
  const extracted = Number(states.extracted ?? 0) + Number(states.alternative_required ?? 0);
  const failedPages = Number(states.failed ?? 0);
  let reading: StageState = "pending";
  let readingDetail = "";
  if (total > 0) {
    readingDetail = `${formatNumber(extracted + failedPages)} / ${formatNumber(total)} síður`;
    if (extracted + failedPages >= total) reading = failedPages > 0 ? "complete" : "complete";
    else reading = active ? "running" : "pending";
  } else if (done.includes("extract") && done.includes("index")) {
    reading = "complete";
  } else if (job?.step === "extract" || job?.step === "index") {
    reading = "running";
  }

  // Visual + comparison — only from persisted visual state (never invented).
  const vStatus = (visual?.status as string) || "";
  const vs: Record<string, number> = (visual?.task_states as Record<string, number>) || {};
  const vTotal = Object.values(vs).reduce((a, b) => a + b, 0);
  // A "completed" run status does not by itself mean full page coverage: the
  // per-page coverage map is authoritative. Any page not fully covered makes
  // the run a partial engineering review.
  const cov = (visual?.coverage as Record<string, number>) || {};
  const uncoveredPages =
    Number(cov.partial ?? 0) +
    Number(cov.not_covered ?? 0) +
    Number(cov.failed ?? 0) +
    Number(cov.incomplete_unreadable ?? 0);
  let visualState: StageState = "pending";
  let visualDetail = t("analysis.stage.visualNote");
  if (visual?.visual_run_id) {
    if (vStatus === "completed" || vStatus === "completed_with_failures") {
      if (vStatus === "completed_with_failures" || uncoveredPages > 0) {
        visualState = "partial";
        visualDetail = `${formatNumber(vTotal)} verk · ${formatNumber(uncoveredPages)} síður án fullrar yfirferðar`;
      } else {
        visualState = "complete";
        visualDetail = `${formatNumber(vTotal)} verk`;
      }
    } else if (vStatus === "running") {
      // A still-`running` visual run after the job has finished means planned
      // visual work did not complete (for example a stopped run that was not
      // resumed). That is a partial engineering review, never a completion.
      visualState = active ? "running" : "partial";
      if (!active) visualDetail = t("analysis.coveragePartial");
    } else if (vStatus === "paused") {
      // A durable cooperative Pause: work is preserved and resumable, but the
      // engineering review is not complete.
      visualState = "partial";
      visualDetail = t("analysis.stage.paused");
    } else if (vStatus === "pausing") {
      // The engine accepted a pause request and is settling in-flight work at its
      // next safe checkpoint. It is not yet paused and not complete.
      visualState = active ? "running" : "partial";
      visualDetail = t("analysis.stage.pausing");
    } else if (vStatus === "stopped") {
      // A cooperative stop leaves the durable work resumable; it is not complete.
      visualState = "partial";
      visualDetail = t("analysis.stage.stopped");
    } else if (vStatus === "insufficient") {
      // The work ran but mandatory engineering questions remain unresolved.
      visualState = "partial";
      visualDetail = t("analysis.coveragePartial");
    } else if (vStatus === "blocked") {
      visualState = "skipped";
      visualDetail = t("analysis.cloud.required");
    } else if (vStatus === "failed" || vStatus === "cancelled") {
      visualState = "failed";
    }
  } else if (done.includes("visual")) {
    visualState = "complete";
  } else if (job?.step === "visual") {
    visualState = "running";
  }

  let comparison: StageState = "pending";
  let comparisonDetail = "";
  let crossViewMerged = false;
  // V2: the canonical review contract is authoritative for comparison planning
  // and coverage. The legacy V1 visual-task summary is empty for V2 and must
  // never be used to claim that no comparison work was planned.
  const v2cmp = v2ComparisonCoverage();
  if (v2cmp) {
    const coverageDetail = t("analysis.comparison.coverageV2", {
      candidates: formatNumber(v2cmp.pc.candidate_pairs_total),
      compared: formatNumber(v2cmp.pc.pairs_compared),
      notEligible: formatNumber(v2cmp.pc.pairs_not_eligible),
    });
    if (v2cmp.pc.candidate_pairs_total === 0) {
      // An active run may not have persisted its graph/plan yet. Never call that
      // "no relationships" before the run can prove it.
      comparison = active ? "running" : "skipped";
      comparisonDetail = active
        ? t("analysis.comparison.inProgress")
        : t("analysis.comparison.noRelationships");
    } else if (v2cmp.pc.planned_pairs === 0) {
      comparison = "pending";
      comparisonDetail = t("analysis.comparison.notPlanned");
    } else if (v2cmp.pc.pairs_unexamined > 0) {
      comparison = active ? "running" : "partial";
      comparisonDetail = t("analysis.comparison.coverageV2Partial", {
        candidates: formatNumber(v2cmp.pc.candidate_pairs_total),
        compared: formatNumber(v2cmp.pc.pairs_compared),
        unexamined: formatNumber(v2cmp.pc.pairs_unexamined),
        notEligible: formatNumber(v2cmp.pc.pairs_not_eligible),
      });
    } else {
      comparison = "complete";
      comparisonDetail = coverageDetail;
    }
    // CORE 3A-R: V2 page-pair coverage is not the whole story. Same-sheet
    // cross-view work must be visible in a mixed run too, with its own units.
    if (!active) {
      const xv = crossViewStage();
      if (xv) {
        crossViewMerged = true;
        if (v2cmp.pc.candidate_pairs_total === 0) {
          comparison = xv.state;
          comparisonDetail = xv.detail;
        } else {
          comparison = worstStage(comparison, xv.state);
          comparisonDetail = `${comparisonDetail} ${xv.detail}`;
        }
      }
    }
  } else {
    // Phase 5B.3 (Checkpoint D): V1 comparison stage is driven by the engine's
    // explicit per-stage accounting, not inferred from the visual pass. A run
    // with zero comparable relationships is reported honestly and never as a
    // successful cross-drawing comparison.
    const cmp = visual?.comparison_summary as ComparisonSummary | undefined;
    if (cmp?.state) {
      switch (cmp.state) {
        case "no_relationships": {
          // A same-sheet cross-view comparison has no page relationship. Do not
          // claim that nothing was compared when the contract proves otherwise.
          const xv = crossViewStage();
          if (xv) {
            crossViewMerged = true;
            comparison = xv.state;
            comparisonDetail = xv.detail;
          } else {
            comparison = "skipped";
            comparisonDetail = t("analysis.comparison.noRelationships");
          }
          break;
        }
        case "unresolved_relationships":
          comparison = "partial";
          comparisonDetail = t("analysis.comparison.unresolved");
          break;
        case "relationships_not_planned":
          comparison = "pending";
          comparisonDetail = t("analysis.comparison.notPlanned");
          break;
        case "planned_in_progress":
          comparison = "running";
          comparisonDetail = t("analysis.comparison.inProgress");
          break;
        case "completed_with_failures":
          comparison = "failed";
          comparisonDetail = t("analysis.comparison.failed");
          break;
        case "completed_coverage_incomplete":
          comparison = "partial";
          comparisonDetail = t("analysis.comparison.coverageIncomplete");
          break;
        case "completed_successfully": {
          // Mixed runs can have both page relationships and same-sheet
          // cross-view findings. Show the cross-view work and downgrade to
          // partial when a relevant candidate could not be confirmed.
          const xv = crossViewStage();
          if (xv) {
            crossViewMerged = true;
            comparison = xv.state;
            comparisonDetail =
              xv.state === "complete"
                ? `${t("analysis.comparison.completed")} ${xv.detail}`
                : xv.detail;
          } else {
            comparison = "complete";
            comparisonDetail = t("analysis.comparison.completed");
          }
          break;
        }
        default:
          break;
      }
    } else if (visualState === "complete") {
      comparison = "complete";
    } else if (visualState === "partial") {
      comparison = "partial";
    } else if (visualState === "running") {
      comparison = "running";
    } else if (visualState === "skipped") {
      comparison = "skipped";
    } else if (visualState === "failed") {
      comparison = "failed";
    }
  }

  // CORE 3A-F: a failed/partial cross-view result must remain visible even when
  // the legacy visual task summary is absent (for example a native-only run).
  // Apply the worst verdict rather than silently falling back to the visual
  // stage, and never soften a failure into a completion claim.
  if (!active && !crossViewMerged) {
    const xv = crossViewStage();
    if (xv) {
      comparison = worstStage(comparison, xv.state);
      comparisonDetail = comparisonDetail
        ? `${comparisonDetail} ${xv.detail}`
        : xv.detail;
    }
  }
  if (!active) {
    const xr = crossRevisionStage();
    if (xr) {
      if (comparison === "pending" || comparison === "skipped") {
        comparison = xr.state;
        comparisonDetail = xr.detail;
      } else {
        comparison = worstStage(comparison, xr.state);
        comparisonDetail = comparisonDetail
          ? `${comparisonDetail} ${xr.detail}`
          : xr.detail;
      }
    }
  }

  // Consolidation — findings are persisted and the view contract is available.
  let consolidation: StageState = "pending";
  if (state.contract && !active) consolidation = "complete";
  else if (done.includes("detect")) consolidation = "running";

  const runFinished =
    !active &&
    (job?.phase === "Lokið" ||
      job?.phase === "Lokið að hluta" ||
      run?.status === "completed");
  // The backend job carries the authoritative completeness verdict
  // (`visual_incomplete`); the locally derived stage state only corroborates it.
  // Never let the two disagree: the "done" stage is partial whenever the backend
  // says so, even if the visual-status snapshot looks complete.
  const backendIncomplete = !!job?.visual_incomplete;
  const comparisonIncomplete =
    comparison === "partial" || comparison === "failed";
  const visualIncomplete =
    backendIncomplete ||
    visualState === "partial" ||
    visualState === "failed" ||
    comparisonIncomplete;
  const finished = runFinished && !visualIncomplete;
  const doneStage: StageState = finished
    ? "complete"
    : backendIncomplete || visualState === "partial" || comparisonIncomplete
      ? "partial"
      : "pending";

  return [
    { label: t("analysis.stage.registration"), state: registration, detail: "" },
    { label: t("analysis.stage.reading"), state: reading, detail: readingDetail },
    { label: t("analysis.stage.visual"), state: visualState, detail: visualDetail },
    { label: t("analysis.stage.comparison"), state: comparison, detail: comparisonDetail },
    { label: t("analysis.stage.consolidation"), state: consolidation, detail: "" },
    { label: t("analysis.stage.done"), state: doneStage, detail: "" },
  ];
}

function fmtDuration(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  const hh = Math.floor(s / 3600);
  const mm = Math.floor((s % 3600) / 60);
  const ss = s % 60;
  if (hh > 0) return `${hh} klst ${mm} mín`;
  if (mm > 0) return `${mm} mín ${ss} sek`;
  return `${ss} sek`;
}

/** The engine step name → the same stage label shown in the progress card. */
function stepLabel(step: string | null): string {
  switch (step) {
    case "extract":
    case "index":
      return t("analysis.stage.reading");
    case "detect":
      return t("analysis.stage.consolidation");
    case "visual":
      return t("analysis.stage.visual");
    default:
      return step || t("analysis.failure.unknownStep");
  }
}

function analysisProgressCard(): HTMLElement {
  const job = state.job;
  const run = state.runStatus;
  const body = h("div", { class: "card-body stack" });

  if (!run && !job) {
    body.appendChild(emptyState("layers", t("analysis.progress.notStarted"), ""));
    return h("div", { class: "card" }, h("div", { class: "card-head" }, h("h2", { text: t("analysis.progress.title") })), body);
  }

  const stages = computeStages();
  const visualState = stages[2].state;
  const comparisonState = stages[3].state;

  // Overall outcome: page/task coverage is never conflated with a completed
  // engineering analysis. If the visual pass skipped or failed work, the parent
  // status says so even when the job technically finished.
  if (job) {
    const phasePartial = job.phase === "Lokið að hluta";
    const phaseComplete = job.phase === "Lokið";
    let label = job.phase;
    let iconName = job.active
      ? "layers"
      : phaseComplete && !job.visual_incomplete
        ? "check"
        : "alert";
    if (!job.active && (phaseComplete || phasePartial)) {
      // The backend's own completion classification is authoritative; the
      // independently computed stage state corroborates it. A parent job must
      // never show a clean "Lokið" while unresolved visual work remains.
      if (
        job.visual_incomplete ||
        phasePartial ||
        visualState === "partial" ||
        visualState === "skipped"
      ) {
        label = t("analysis.state.lokidAdHluta");
        iconName = "alert";
      } else {
        label = t("analysis.state.lokid");
        iconName = "check";
      }
    }
    body.appendChild(
      h(
        "div",
        { class: "row", style: { justifyContent: "space-between" } },
        h("div", { class: "row" }, icon(iconName, 16), h("b", { text: label })),
        h("span", { class: "hint", text: job.message }),
      ),
    );
    // A genuine stage failure is actionable information, not a generic crash.
    // The backend contract already carries the failing step and an Icelandic
    // user-facing error; render both. Technical detail stays in the logs.
    if (!job.active && (job.phase === "Villa" || job.failed_step)) {
      const detail = (job.error || "").trim();
      body.appendChild(
        h(
          "div",
          { class: "callout warning stack" },
          h(
            "div",
            { class: "row" },
            icon("alert", 16),
            h("b", { text: t("analysis.failure.title") }),
          ),
          h("div", {
            class: "hint",
            text: t("analysis.failure.step", { step: stepLabel(job.failed_step) }),
          }),
          detail && detail !== label
            ? h("div", { class: "hint", text: detail })
            : null,
        ),
      );
    }
  }

  const stageList = h("div", { class: "stack" });
  for (const s of stages) {
    stageList.appendChild(
      h(
        "div",
        { class: "row", style: { justifyContent: "space-between", gap: "10px" } },
        h("span", { text: s.label }),
        h("span", { class: "row", style: { gap: "8px" } }, s.detail ? h("span", { class: "hint", text: s.detail }) : null, stageBadge(s.state)),
      ),
    );
  }
  body.appendChild(h("div", { class: "stack" }, h("div", { class: "hint", text: t("analysis.stages") }), stageList));

  const v2Coverage = comparisonCoverageCard();
  if (v2Coverage) body.appendChild(v2Coverage);

  const active = !!job?.active;
  const total = Number(run?.total_pages ?? 0);
  const states = (run?.page_states ?? {}) as Record<string, number>;
  const extracted = Number(states.extracted ?? 0) + Number(states.alternative_required ?? 0);
  const failedPages = Number(states.failed ?? 0);
  const remaining = Math.max(0, total - extracted - failedPages);
  // Floor (never round up) and never show 100% while pages remain, so reading
  // progress can never be mistaken for a completed analysis.
  let readPct = total > 0 ? Math.floor((extracted / total) * 100) : 0;
  if (remaining > 0 && readPct >= 100) readPct = 99;

  // Authoritative analysis workload, read from the engine's persisted task
  // rows. The engine is the single source of truth: these values survive a
  // Pause, Stop, application closure or Windows restart and are never derived
  // from a client-side counter.
  const vp = state.visualStatus?.progress;
  const hasVisualProgress = !!vp && vp.overall.total > 0;
  const pausing = !!vp?.pausing;
  const paused = !pausing && (!!job?.paused || !!vp?.paused);
  const uncertain = Number(vp?.overall.uncertain ?? vp?.provider.uncertain ?? 0);
  // The headline is the FULL analysis progress, never PDF indexing alone. When
  // a `heild` visual run exists its task workload is authoritative, so a fully
  // read/indexed PDF set can never be shown as a completed analysis.
  const headlinePct = hasVisualProgress ? vp!.overall.percent : readPct;

  const stat = (label: string, value: string, def?: string) =>
    h(
      "div",
      { class: "stat", title: def ?? "" },
      h("div", { class: "label", text: label }),
      h("div", { class: "value small", text: value }),
    );

  body.appendChild(
    h(
      "div",
      { class: "hint" },
      h("b", { text: hasVisualProgress ? t("analysis.progress.overall") : t("analysis.progress.readingOnly") }),
      h("span", { text: ` ${headlinePct}%` }),
    ),
  );
  body.appendChild(
    h("div", { class: `progress${active && headlinePct === 0 && total === 0 ? " indeterminate" : ""}` },
      h("span", { style: { width: `${headlinePct}%` } })),
  );

  // Reading (PDF) progress — clearly labelled and never conflated with the
  // analysis workload.
  body.appendChild(
    h(
      "div",
      { class: "stack" },
      h("div", { class: "hint", text: t("analysis.progress.reading") }),
      h(
        "div",
        { class: "grid cols-2" },
        stat(t("analysis.progress.completed"), formatNumber(extracted), t("analysis.progress.coverageDef")),
        stat(t("analysis.progress.remaining"), formatNumber(remaining), t("analysis.progress.coverageDef")),
        stat(t("analysis.progress.failed"), formatNumber(failedPages), t("analysis.progress.coverageDef")),
        stat(t("analysis.progress.coverage"), total > 0 ? `${readPct}%` : "–", t("analysis.progress.coverageDef")),
      ),
    ),
  );

  // Core 2 occurrence-level accountability. The counts come from the engine's
  // persisted reconciliation, not a client-side estimate. "Processed" and
  // "understood" remain separate: OCR-required pages are shown explicitly.
  const reconciliation =
    state.visualStatus?.reconciliation ?? state.runStatus?.reconciliation;
  if (reconciliation) {
    const occurrence = (value: unknown) => formatNumber(Number(value ?? 0));
    const statusLabel = (complete: unknown, pending: unknown) =>
      pending
        ? t("analysis.progress.pending")
        : complete
          ? t("analysis.progress.complete")
          : t("analysis.progress.notStarted");
    const disposition = (reconciliation.work_disposition ?? {}) as Record<string, unknown>;
    const v2Raw = String(reconciliation.v2?.status ?? "").toLowerCase();
    const v2Label =
      v2Raw === "failed" || v2Raw === "error"
        ? t("analysis.progress.failedShort")
        : v2Raw === "stopped" || v2Raw === "cancelled" || v2Raw === "interrupted"
          ? t("analysis.progress.stoppedShort")
          : v2Raw === "paused" || v2Raw === "pausing"
            ? t("analysis.progress.pending")
            : v2Raw === "running"
              ? t("analysis.progress.pending")
              : v2Raw === "insufficient"
                ? t("analysis.progress.partial")
                : v2Raw === "completed" && !reconciliation.v2_complete
                  ? t("analysis.progress.partial")
                  : statusLabel(reconciliation.v2_complete, reconciliation.v2?.pending_tasks);
    // V1 work can be complete while the native comparison is partial (refused
    // pairs). That is "að hluta", never "ekki byrjað" merely because the pending
    // counter is zero.
    const v1Detail = reconciliation.v1 as Record<string, unknown> | undefined;
    const v1Started =
      String(v1Detail?.detection_status ?? "") === "completed" ||
      Number((reconciliation.page_states as Record<string, unknown> | undefined)?.extracted ?? 0) > 0;
    const v1Label = reconciliation.v1_complete
      ? t("analysis.progress.complete")
      : reconciliation.pending_inputs
        ? t("analysis.progress.pending")
        : v1Started
          ? t("analysis.progress.partial")
          : t("analysis.progress.notStarted");
    body.appendChild(
      h(
        "div",
        { class: "stack" },
        h("div", { class: "hint", text: t("analysis.accountability.title") }),
        h(
          "div",
          { class: "grid cols-2" },
          stat(t("analysis.progress.selected"), occurrence(reconciliation.selected_occurrences)),
          stat(t("analysis.progress.pdfs"), occurrence(reconciliation.pdf_occurrences)),
          stat(t("analysis.progress.unsupported"), occurrence(reconciliation.unsupported_inputs)),
          stat(t("analysis.progress.corrupt"), occurrence(reconciliation.corrupted_unreadable_inputs)),
          stat(t("analysis.progress.discoveredPages"), occurrence(reconciliation.discovered_pdf_pages)),
          stat(t("analysis.progress.registeredPages"), occurrence(reconciliation.registered_pages)),
          stat(t("analysis.progress.ocrRequired"), occurrence(reconciliation.pages_requiring_ocr)),
          stat(t("analysis.progress.ocrCompleted"), occurrence(reconciliation.pages_ocr_completed)),
          stat(t("analysis.progress.outstanding"), occurrence(reconciliation.outstanding_work)),
          stat(t("analysis.progress.runnablePending"), occurrence(disposition.runnable_pending_tasks)),
          stat(t("analysis.progress.activeTasks"), occurrence(disposition.active_tasks)),
          stat(t("analysis.progress.terminalFailures"), occurrence(disposition.terminal_task_failures)),
          stat(t("analysis.progress.mandatoryQuestions"), occurrence(disposition.mandatory_open_questions)),
          stat(t("analysis.progress.limitationEvents"), occurrence(disposition.individual_limitation_events)),
          stat(t("analysis.progress.v1"), v1Label),
          stat(
            t("analysis.progress.v2"),
            state.contract?.analysis_mode?.mode === "v2_engineering"
              ? v2Label
              : t("analysis.progress.notApplicable"),
          ),
        ),
      ),
    );
  }

  // Analysis (visual task) progress — present only once the engine has planned
  // visual work. It discloses adaptive follow-up growth and live workers.
  if (hasVisualProgress && vp) {
    const o = vp.overall;
    const elapsed = vp.timing.elapsed_s;
    const eta = vp.timing.eta_s;
    const throughput = vp.timing.throughput_tasks_per_min;
    const rows: (HTMLElement | null)[] = [
      stat(t("analysis.progress.planned"), formatNumber(o.total), t("analysis.progress.plannedDef")),
      stat(t("analysis.progress.completed"), formatNumber(o.completed), t("analysis.progress.coverageDef")),
      stat(t("analysis.progress.pending"), formatNumber(o.pending + o.running), t("analysis.progress.coverageDef")),
      stat(t("analysis.progress.failed"), formatNumber(o.failed), t("analysis.progress.coverageDef")),
      stat(t("analysis.progress.coverage"), `${o.percent}%`, t("analysis.progress.coverageDef")),
      vp.workers.max_concurrency != null
        ? stat(t("analysis.progress.workers"), `${formatNumber(vp.workers.active)} / ${formatNumber(vp.workers.max_concurrency)}`, t("analysis.progress.workersDef"))
        : null,
      throughput != null ? stat(t("analysis.progress.throughput"), `${formatNumber(Math.round(throughput))} / mín`, t("analysis.progress.throughputDef")) : null,
      elapsed != null ? stat(t("analysis.progress.elapsed"), fmtDuration(elapsed), t("analysis.progress.elapsedDef")) : null,
      eta != null && eta > 0 ? stat(t("analysis.progress.eta"), `≈ ${fmtDuration(eta)}`, t("analysis.progress.etaDef")) : null,
      vp.provider.retried_tasks > 0 ? stat(t("analysis.progress.retries"), formatNumber(vp.provider.retried_tasks), t("analysis.progress.retriesDef")) : null,
      uncertain > 0 ? stat(t("analysis.progress.uncertain"), formatNumber(uncertain), t("analysis.progress.uncertainDef")) : null,
    ];
    body.appendChild(
      h(
        "div",
        { class: "stack" },
        h("div", { class: "hint", text: t("analysis.progress.analysis") }),
        h("div", { class: "grid cols-2" }, ...rows),
      ),
    );
    if (o.workload_grew) {
      body.appendChild(
        h(
          "div",
          { class: "callout info" },
          icon("info", 16),
          h("span", {
            text: t("analysis.progress.workloadGrew", {
              initial: formatNumber(o.initial_planned),
              added: formatNumber(o.followup_tasks_added),
              total: formatNumber(o.total),
            }),
          }),
        ),
      );
    }
  }

  body.appendChild(h("div", { class: "hint", text: t("analysis.progress.sourceNote") }));

  const visualSkipped = stages[2].state === "skipped";
  if (visualSkipped) {
    body.appendChild(h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: t("analysis.cloud.required") })));
  }
  if (pausing) {
    body.appendChild(h("div", { class: "callout info" }, icon("info", 16), h("span", { text: t("analysis.pausingNotice") })));
  } else if (paused) {
    body.appendChild(h("div", { class: "callout info" }, icon("info", 16), h("span", { text: t("analysis.pausedNotice") })));
  } else if (stages[2].state === "partial") {
    body.appendChild(h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: t("analysis.coveragePartial") })));
  }
  if (uncertain > 0) {
    body.appendChild(h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: t("analysis.uncertainNotice") })));
  }
  if (!active && comparisonState === "skipped") {
    body.appendChild(h("div", { class: "callout info" }, icon("info", 16), h("span", { text: t("analysis.comparison.noRelationships") })));
  }
  if (!active && !paused && (remaining > 0 || (vp?.resumable ?? false))) {
    body.appendChild(h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: t("analysis.resumeAvailable") })));
  }
  if (run && run.status && run.status !== "completed" && !active) {
    body.appendChild(h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: t("results.coverageNotComplete") })));
  }

  return h(
    "div",
    { class: "card" },
    h(
      "div",
      { class: "card-head" },
      h("h2", { text: t("analysis.progress.title") }),
      h("div", { class: "spacer" }),
      run ? runStatusBadge(effectiveOutcome() ?? run.status) : null,
    ),
    body,
  );
}

function comparisonCoverageCard(): HTMLElement | null {
  const coverage = v2ComparisonCoverage();
  if (!coverage) return null;
  const stat = (label: string, value: string, def?: string) =>
    h(
      "div",
      { class: "stat", title: def ?? t("analysis.comparison.v2.def") },
      h("div", { class: "label", text: label }),
      h("div", { class: "value small", text: value }),
    );
  const completeness = coverage.engineeringComplete
    ? t("analysis.comparison.v2.complete")
    : t("analysis.comparison.v2.partial", {
        n: formatNumber(coverage.unansweredMandatory),
      });
  return h(
    "div",
    { class: "stack", style: { marginTop: "6px" } },
    h("div", { class: "hint", text: t("analysis.comparison.v2.title") }),
    h("div", { class: "hint", text: t("analysis.comparison.v2.subtitle") }),
    h(
      "div",
      { class: "grid cols-2" },
      stat(t("analysis.comparison.v2.candidates"), formatNumber(coverage.pc.candidate_pairs_total)),
      stat(t("analysis.comparison.v2.planned"), formatNumber(coverage.pc.planned_pairs)),
      stat(t("analysis.comparison.v2.compared"), formatNumber(coverage.pc.pairs_compared)),
      stat(t("analysis.comparison.v2.notEligible"), formatNumber(coverage.pc.pairs_not_eligible)),
      stat(t("analysis.comparison.v2.refused"), formatNumber(coverage.pc.pairs_refused)),
      stat(t("analysis.comparison.v2.unexamined"), formatNumber(coverage.pc.pairs_unexamined)),
      stat(t("analysis.comparison.v2.records"), formatNumber(coverage.total)),
      stat(t("analysis.comparison.v2.completeness"), completeness),
      stat(
        t("analysis.comparison.v2.questions"),
        t("analysis.comparison.v2.questionsValue", {
          total: formatNumber(coverage.questionsTotal),
          mandatory: formatNumber(coverage.unansweredMandatory),
        }),
      ),
    ),
  );
}

// ---------------------------------------------------------------------------
// New project wizard
// ---------------------------------------------------------------------------

interface WizardValues {
  name: string;
  number: string;
  description: string;
  workPackage: string;
  discipline: string;
  client: string;
  stage: string;
}

function openNewProjectModal(): void {
  const wizard = {
    step: 1 as 1 | 2 | 3,
    folder: "",
    inspection: null as FolderInspection | null,
    method: "manual" as "manual" | "ai",
    draft: null as ProjectDraft | null,
    drafting: false,
    inspecting: false,
    aiAuthorized: false,
    values: { name: "", number: "", description: "", workPackage: "", discipline: "", client: "", stage: "" } as WizardValues,
    metadataSources: null as unknown,
  };

  const bodyEl = h("div", { class: "stack" });
  const footEl = h("div", { class: "row wrap" });
  let close = () => {};

  const navButtons = (...extra: Node[]) => {
    clear(footEl);
    if (wizard.step > 1) {
      footEl.appendChild(
        h("button", { class: "btn", text: t("wizard.back"), on: { click: () => { wizard.step = (wizard.step - 1) as 1 | 2; render(); } } }),
      );
    }
    footEl.appendChild(h("button", { class: "btn", text: t("common.cancel"), on: { click: () => close() } }));
    const spacer = h("div", { class: "spacer" });
    footEl.appendChild(spacer);
    for (const e of extra) footEl.appendChild(e);
  };

  const render = () => {
    clear(bodyEl);
    bodyEl.appendChild(h("div", { class: "hint", text: t("wizard.stepCounter", { n: wizard.step, total: 3 }) }));
    if (wizard.step === 1) renderFolderStep();
    else if (wizard.step === 2) renderMethodStep();
    else renderConfirmStep();
  };

  const renderFolderStep = () => {
    const info = h("div", { class: "stack" });
    const paint = () => {
      clear(info);
      if (wizard.inspecting) {
        info.appendChild(h("div", { class: "hint", text: t("wizard.inspecting") }));
        return;
      }
      const insp = wizard.inspection;
      if (!insp) return;
      info.appendChild(h("div", { class: "row" }, icon("folder", 15), h("span", { class: "mono", text: insp.folder })));
      if (insp.pdf_count === 0) {
        info.appendChild(h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: t("wizard.folderEmpty") })));
      } else {
        info.appendChild(
          h(
            "div",
            { class: "row wrap" },
            badge(t("wizard.folderReady", { n: formatNumber(insp.pdf_count) }), "status-accepted"),
            badge(t("wizard.folderTotalSize", { size: formatBytes(insp.total_bytes) }), "plain"),
          ),
        );
      }
      if (insp.inaccessible_count > 0) {
        info.appendChild(h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: t("wizard.inaccessible", { n: insp.inaccessible_count }) })));
      }
      if (insp.unsupported_count > 0) {
        info.appendChild(h("div", { class: "hint", text: t("wizard.unsupported", { n: insp.unsupported_count }) }));
      }
      if (insp.existing_registrations.length > 0) {
        info.appendChild(
          h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: t("wizard.duplicate", { names: insp.existing_registrations.map((r) => r.name).join(", ") }) })),
        );
      }
      info.appendChild(h("div", { class: "hint", text: t("wizard.noCopy") }));
    };
    paint();

    const pick = h(
      "button",
      {
        class: "btn",
        on: {
          click: async () => {
            const chosen = await api.chooseFolder();
            if (!chosen) return;
            wizard.folder = chosen;
            wizard.inspecting = true;
            wizard.inspection = null;
            paint();
            try {
              wizard.inspection = await api.inspectFolder(chosen);
            } catch (err) {
              toast(errorMessage(err), "error");
            } finally {
              wizard.inspecting = false;
              paint();
              updateFolderNav();
            }
          },
        },
      },
      icon("folder", 16),
      wizard.folder ? t("wizard.changeFolder") : t("wizard.chooseFolder"),
    );

    bodyEl.appendChild(h("div", { class: "field" }, h("label", { text: t("wizard.step.folder") }), pick, info));

    const next = h(
      "button",
      {
        class: "btn primary",
        text: t("wizard.next"),
        disabled: true,
        on: { click: () => { if (canAdvanceFolder()) { wizard.step = 2; render(); } } },
      },
    );
    const updateFolderNav = () => {
      next.disabled = !canAdvanceFolder();
    };
    navButtons(next);
    updateFolderNav();
  };

  const canAdvanceFolder = () =>
    !!wizard.inspection && wizard.inspection.pdf_count > 0;

  const renderMethodStep = () => {
    const option = (id: "manual" | "ai", titleKey: string, descKey: string) => {
      const selected = wizard.method === id;
      return h(
        "label",
        { class: `stat${selected ? " accent" : ""}`, style: { cursor: "pointer" } },
        h(
          "div",
          { class: "row", style: { gap: "9px" } },
          h("input", { attrs: { type: "radio", name: "method", value: id, ...(selected ? { checked: "checked" } : {}) }, on: { change: () => { wizard.method = id; render(); } } }),
          h("span", { class: "label", text: t(titleKey) }),
          id === "ai" ? badge(t("wizard.method.aiRecommended"), "status-accepted") : null,
        ),
        h("p", { class: "hint", style: { marginTop: "6px" }, text: t(descKey) }),
      );
    };

    bodyEl.appendChild(
      h("div", { class: "stack" }, option("manual", "wizard.method.manual", "wizard.method.manualDesc"), option("ai", "wizard.method.ai", "wizard.method.aiDesc")),
    );

    if (wizard.method === "ai") {
      const draftBtn = h(
        "button",
        {
          class: "btn",
          on: {
            click: async () => {
              wizard.drafting = true;
              render();
              try {
                const draft = await api.draftProject(wizard.folder);
                wizard.draft = draft;
                applyDraftToValues(draft, wizard);
              } catch (err) {
                toast(errorMessage(err), "error");
              } finally {
                wizard.drafting = false;
                render();
              }
            },
          },
        },
        icon("search", 15),
        wizard.drafting ? t("wizard.ai.drafting") : t("wizard.ai.draft"),
      );

      const refineBtn = h(
        "button",
        {
          class: "btn",
          on: {
            click: async () => {
              try {
                const auth = await api.folderAiAuthorization(wizard.folder);
                if (!auth.authorized) {
                  const ok = await confirmDialog({
                    title: t("wizard.ai.authorizeTitle"),
                    message: t("wizard.ai.authorizeBody"),
                    confirmLabel: t("wizard.ai.authorize"),
                  });
                  if (!ok) return;
                  await api.authorizeFolderAi(wizard.folder);
                  wizard.aiAuthorized = true;
                }
                wizard.drafting = true;
                render();
                const draft = await api.draftProjectAi(wizard.folder);
                wizard.draft = draft;
                applyDraftToValues(draft, wizard);
                if (draft.refinement?.note_is) {
                  toast(draft.refinement.note_is, draft.ai_used ? "success" : "info");
                }
              } catch (err) {
                toast(errorMessage(err), "error");
              } finally {
                wizard.drafting = false;
                render();
              }
            },
          },
        },
        icon("target", 15),
        wizard.drafting ? t("wizard.ai.refining") : t("wizard.ai.refine"),
      );

      bodyEl.appendChild(h("div", { class: "row wrap" }, draftBtn, refineBtn));
      bodyEl.appendChild(h("div", { class: "hint", text: t("wizard.ai.localOnly") }));
      bodyEl.appendChild(h("div", { class: "hint", text: t("wizard.ai.refineHint") }));
      if (wizard.aiAuthorized) {
        bodyEl.appendChild(
          h(
            "div",
            { class: "row wrap" },
            badge(t("wizard.ai.authorized"), "status-accepted"),
            h(
              "button",
              {
                class: "btn ghost sm",
                on: {
                  click: async () => {
                    try {
                      await api.revokeFolderAi(wizard.folder);
                      wizard.aiAuthorized = false;
                      toast(t("wizard.ai.revoke"), "info");
                      render();
                    } catch (err) {
                      toast(errorMessage(err), "error");
                    }
                  },
                },
              },
              t("wizard.ai.revoke"),
            ),
          ),
        );
      }
      if (wizard.draft) bodyEl.appendChild(renderDraftSummary(wizard.draft));
    }

    navButtons(
      h(
        "button",
        {
          class: "btn primary",
          text: t("wizard.next"),
          on: { click: () => { wizard.step = 3; render(); } },
        },
      ),
    );
  };

  const renderConfirmStep = () => {
    const v = wizard.values;
    const field = (label: string, value: string, key: keyof WizardValues, optional = false) =>
      h(
        "div",
        { class: "field" },
        h("label", { text: optional ? `${label} (${t("wizard.field.optional")})` : label }),
        h("input", {
          class: "input",
          attrs: { value },
          on: { input: (e) => { v[key] = (e.target as HTMLInputElement).value; } },
        }) as HTMLInputElement,
      );

    bodyEl.appendChild(h("div", { class: "stack" }, h("b", { text: t("wizard.summary") })));
    bodyEl.appendChild(
      h(
        "div",
        { class: "stack" },
        field(t("wizard.field.name"), v.name, "name"),
        field(t("wizard.field.number"), v.number, "number", true),
        field(t("wizard.field.discipline"), v.discipline, "discipline", true),
        field(t("wizard.field.workPackage"), v.workPackage, "workPackage", true),
        field(t("wizard.field.client"), v.client, "client", true),
        field(t("wizard.field.stage"), v.stage, "stage", true),
        h(
          "div",
          { class: "field" },
          h("label", { text: t("wizard.field.description") }),
          h("textarea", { class: "input", attrs: { rows: "3" }, text: v.description, on: { input: (e) => { v.description = (e.target as HTMLTextAreaElement).value; } } }),
        ),
        h("div", { class: "field" }, h("label", { text: t("wizard.field.folder") }), h("div", { class: "mono hint", text: wizard.folder })),
      ),
    );

    const create = async (start: boolean) => {
      if (!v.name.trim()) {
        toast(t("wizard.nameRequired"), "error");
        return;
      }
      try {
        const project = await api.createProject({
          name: v.name.trim(),
          description: v.description,
          folder: wizard.folder,
          project_number: v.number,
          discipline: v.discipline,
          work_package: v.workPackage,
          client: v.client,
          stage: v.stage,
          metadata_sources: wizard.metadataSources,
        });
        await loadProjects();
        await selectProject(project.id);
        toast(t("projects.createdToast", { name: project.name }), "success");
        close();
        if (start) {
          await startAnalysis("grunn");
          setView("verkefni");
        }
      } catch (err) {
        toast(errorMessage(err), "error");
      }
    };

    navButtons(
      h("button", { class: "btn", text: t("wizard.createOnly"), on: { click: () => void create(false) } }),
      h("button", { class: "btn primary", text: t("wizard.createAndAnalyse"), on: { click: () => void create(true) } }),
    );
  };

  render();
  close = openModal({ title: t("wizard.title"), body: bodyEl, footer: footEl, wide: true });
}

function applyDraftToValues(draft: ProjectDraft, wizard: { values: WizardValues; metadataSources: unknown }): void {
  const byKey = new Map(draft.fields.map((f) => [f.key, f]));
  const val = (key: string) => byKey.get(key)?.value ?? "";
  const v = wizard.values;
  v.name = val("project") || v.name;
  v.number = val("project_number") || v.number;
  v.discipline = val("discipline") || v.discipline;
  // drawing_type is stored as "discipline | area | type"; the first segment is
  // the closest thing to a work package.
  const dt = val("drawing_type");
  if (dt) v.workPackage = dt.split("|")[0].trim();
  v.client = val("company") || v.client;
  v.stage = val("project_stage") || v.stage;
  wizard.metadataSources = { draft: draft.fields, source_root: draft.source_root };
}

function draftFieldStatus(f: DraftField): { text: string; cls: string } {
  if (f.conflicts.length > 0) return { text: t("wizard.ai.conflict"), cls: "sev-warning" };
  if (!f.value) return { text: t("wizard.ai.incomplete"), cls: "sev-inquiry" };
  if (f.visually_inferred) return { text: t("wizard.ai.visualFilled"), cls: "sev-inquiry" };
  return { text: t("wizard.ai.sources", { n: f.sources.length }), cls: "status-accepted" };
}

function renderDraftSummary(draft: ProjectDraft): HTMLElement {
  const wrap = h("div", { class: "stack" }, h("b", { text: t("wizard.summary") }));
  if (draft.ai_note || draft.refinement) {
    wrap.appendChild(
      h(
        "div",
        { class: `callout ${draft.ai_used ? "info" : ""}` },
        icon(draft.ai_used ? "target" : "info", 15),
        h("span", { text: draft.refinement?.note_is || draft.ai_note || "" }),
      ),
    );
  }
  for (const f of draft.fields) {
    const state = draftFieldStatus(f);
    const sources = h(
      "details",
      { class: "hint" },
      h("summary", { text: `${t("wizard.ai.sources", { n: f.sources.length })}` }),
      ...f.sources.slice(0, 5).map((s) =>
        h("div", { class: "mono", text: `${s.source_kind === "visual" ? "[myndgreining] " : ""}${s.rel_path}: ${s.text}` }),
      ),
    );
    wrap.appendChild(
      h(
        "div",
        { class: "kv" },
        h("span", { class: "k", text: f.label_is }),
        h(
          "span",
          { class: "v stack" },
          h("span", { text: f.value ?? "—" }),
          h(
            "span",
            { class: "row", style: { gap: "8px" } },
            badge(state.text, state.cls),
            f.visually_inferred ? badge(t("wizard.ai.visualFilled"), "sev-inquiry") : null,
            f.sources.length ? sources : null,
          ),
          f.conflicts.length ? h("span", { class: "hint", text: `${t("wizard.ai.conflict")}: ${f.conflicts.join(", ")}` }) : null,
          f.visual_value
            ? h(
                "span",
                { class: "hint" },
                t("wizard.ai.visualSuggestion", { v: f.visual_value }),
                f.visual_evidence ? h("span", { class: "mono", text: ` (${f.visual_evidence})` }) : null,
              )
            : null,
        ),
      ),
    );
  }
  return wrap;
}

// ---------------------------------------------------------------------------
// Import modal
// ---------------------------------------------------------------------------

async function openImportModal(): Promise<void> {
  if (importing) return;
  const info = await api.appInfo().catch(() => null);
  const defaultDir = info?.default_engine_data_dir || "";

  const nameInput = h("input", { class: "input", attrs: { placeholder: t("projects.namePlaceholder") } }) as HTMLInputElement;
  const dirInput = h("input", { class: "input mono", attrs: { value: defaultDir } }) as HTMLInputElement;
  const runSelect = h("select", { class: "select" }) as HTMLSelectElement;
  const status = h("div", { class: "hint" });

  const loadRuns = async () => {
    runSelect.innerHTML = "";
    status.textContent = t("app.loading");
    try {
      const res = await api.listEngineRuns(dirInput.value.trim());
      if (!res.db_exists || res.runs.length === 0) {
        status.textContent = t("projects.noRuns");
        return;
      }
      for (const run of res.runs) {
        runSelect.appendChild(
          h("option", { attrs: { value: run.run_id }, text: `${run.run_id}  ·  ${vocab("runStatus", run.status)}  ·  ${run.counts.total} athugasemdir` }),
        );
      }
      status.textContent = "";
    } catch (err) {
      status.textContent = errorMessage(err);
    }
  };

  const form = h(
    "div",
    { class: "stack" },
    h("div", { class: "field" }, h("label", { text: t("projects.name") }), nameInput),
    h("div", { class: "field" }, h("label", { text: t("projects.dataDir") }), dirInput, h("div", { class: "help", text: t("projects.importHelp") })),
    h(
      "div",
      { class: "field" },
      h("label", { text: t("projects.run") }),
      h("div", { class: "row" }, runSelect, h("button", { class: "btn", on: { click: () => void loadRuns() } }, icon("refresh", 15), t("projects.loadRuns"))),
      status,
    ),
  );

  let close = () => {};
  const submit = h("button", {
    class: "btn primary",
    text: t("projects.importDo"),
    on: {
      click: async () => {
        if (!runSelect.value) {
          toast(t("projects.noRuns"), "error");
          return;
        }
        submit.setAttribute("disabled", "disabled");
        submit.textContent = t("projects.importing");
        try {
          const project = await api.importProject({ name: nameInput.value.trim() || runSelect.value, description: "", engineDataDir: dirInput.value.trim(), runId: runSelect.value });
          await loadProjects();
          await selectProject(project.id);
          toast(t("projects.createdToast", { name: project.name }), "success");
          close();
        } catch (err) {
          toast(errorMessage(err), "error");
          submit.removeAttribute("disabled");
          submit.textContent = t("projects.importDo");
        }
      },
    },
  });

  const footer = h("div", { class: "row" }, h("button", { class: "btn", text: t("common.cancel"), on: { click: () => close() } }), submit);
  close = openModal({ title: t("projects.importTitle"), body: form, footer, wide: true });
  if (defaultDir) void loadRuns();
  nameInput.focus();
}

async function relinkProject(project: Project): Promise<void> {
  const chosen = await api.chooseFolder();
  if (!chosen) return;
  try {
    toast(t("projects.verifying"), "info");
    const res = await api.relinkProject(project.id, chosen);
    const total = Number(res.total ?? 0);
    toast(`${t("projects.relink")}: ${total} skrár staðfestar.`, "success");
    await loadProjects();
    await selectProject(project.id);
  } catch (err) {
    toast(errorMessage(err), "error");
  }
}

/** Update the selected-project view after its registration has gone. */
async function afterProjectGone(project: Project): Promise<void> {
  await loadProjects();
  if (state.selectedProjectId === project.id) {
    state.selectedProjectId = state.projects[0]?.id ?? null;
    state.contract = null;
    state.runStatus = null;
    state.visualStatus = null;
    emit("project", "contract", "runStatus", "visualStatus");
    if (state.selectedProjectId) await selectProject(state.selectedProjectId);
    await loadContract();
  }
  await refreshVisualStatus();
}

/**
 * Option A — remove the project from the application. Non-destructive: it drops
 * only the registration. The engine database, all analysis and the original
 * PDFs stay on disk; it does not free disk space.
 */
async function removeFromApp(project: Project): Promise<void> {
  if (mutating) return;
  const ok = await confirmDialog({
    title: t("projects.remove.title"),
    message: `${t("projects.remove.body", { name: project.name })} ${t("projects.remove.diskNote")}`,
    confirmLabel: t("projects.removeFromApp"),
  });
  if (!ok) return;
  mutating = true;
  try {
    await api.removeProject(project.id);
    await afterProjectGone(project);
    toast(t("projects.remove.done"), "success");
  } catch (err) {
    toast(errorMessage(err), "error");
  } finally {
    mutating = false;
  }
}

/**
 * Option B — permanently delete the project and its analysis data. Destructive
 * and irreversible; requires the user to type the project name. The original
 * source PDFs are always preserved.
 */
async function deleteProjectData(project: Project): Promise<void> {
  if (mutating) return;
  const ok = await confirmDeleteProject(project);
  if (!ok) return;
  mutating = true;
  try {
    const res = await api.deleteProjectData(project.id);
    await afterProjectGone(project);
    const warnings = Array.isArray(res.warnings) ? res.warnings.filter(Boolean) : [];
    if (warnings.length) {
      toast(`${t("projects.deleteModal.done")} ${warnings.join(" ")}`, "info");
    } else {
      toast(t("projects.deleteModal.done"), "success");
    }
  } catch (err) {
    toast(errorMessage(err), "error");
  } finally {
    mutating = false;
  }
}

/** Deliberate, type-the-name confirmation before a permanent deletion. */
function confirmDeleteProject(project: Project): Promise<boolean> {
  return new Promise((resolve) => {
    let closed = false;
    const finish = (value: boolean) => {
      if (closed) return;
      closed = true;
      close();
      resolve(value);
    };

    const input = h("input", {
      class: "input",
      attrs: { autocomplete: "off", spellcheck: "false", placeholder: project.name },
    }) as HTMLInputElement;
    const confirmBtn = h("button", {
      class: "btn danger",
      text: t("projects.deleteAction"),
      attrs: { disabled: "disabled" },
    }) as HTMLButtonElement;
    const sync = () => {
      const matches = project.name.trim() !== "" && input.value.trim() === project.name.trim();
      if (matches) confirmBtn.removeAttribute("disabled");
      else confirmBtn.setAttribute("disabled", "disabled");
    };
    input.addEventListener("input", sync);
    confirmBtn.addEventListener("click", () => {
      if (input.value.trim() !== project.name.trim()) return;
      finish(true);
    });

    const itemList = (heading: string, items: string[]) =>
      h(
        "div",
        { class: "stack" },
        h("div", { class: "k", text: heading }),
        h("ul", { class: "hint" }, ...items.map((it) => h("li", { text: it }))),
      );

    const body = h(
      "div",
      { class: "stack" },
      h("p", { text: t("projects.deleteModal.intro", { name: project.name }) }),
      h(
        "div",
        { class: "callout danger" },
        icon("alert", 15),
        h("span", { text: t("projects.deleteModal.irreversible") }),
      ),
      itemList(t("projects.deleteModal.willDelete"), [
        t("projects.deleteModal.willDeleteDb"),
        t("projects.deleteModal.willDeleteCache"),
      ]),
      itemList(t("projects.deleteModal.willPreserve"), [
        t("projects.deleteModal.willPreservePdfs"),
        t("projects.deleteModal.willPreserveOthers"),
      ]),
      h("div", { class: "hint", text: t("projects.deleteModal.scope") }),
      h(
        "div",
        { class: "field" },
        h("label", { text: t("projects.deleteModal.typePrompt", { name: project.name }) }),
        input,
      ),
    );

    const footer = h(
      "div",
      { class: "row" },
      h("button", { class: "btn", text: t("common.cancel"), on: { click: () => finish(false) } }),
      confirmBtn,
    );

    const close = openModal({
      title: t("projects.deleteModal.title"),
      body,
      footer,
      wide: true,
      onClose: () => finish(false),
    });
    input.focus();
  });
}
