/** Typed wrappers around the Tauri command surface. */

import { invoke } from "@tauri-apps/api/core";
import type {
  AddSourceDrawingsResult,
  AiSettings,
  AppInfo,
  BulkReviewItem,
  BulkReviewResult,
  ConnectionResult,
  DeletionResult,
  Diagnostics,
  DimensionAnnotationResponse,
  EngineRunsResponse,
  FolderAiAuthorization,
  FolderInspection,
  JobState,
  OcrStatus,
  ServicesStatus,
  OrphanScan,
  Project,
  ProjectDraft,
  QualificationCapability,
  QualificationExportResult,
  QualificationInterpretation,
  QualificationPackage,
  QualificationSaveResult,
  ResolvedFile,
  ReviewContract,
  ReviewHistoryResponse,
  ReviewMutationResult,
  ReportRequest,
  ReportResult,
  RunStatus,
  ReviewAssistantAnswer,
  ReviewAssistantContext,
  AssistantInfo,
  Settings,
  VisualStatus,
  V2DevRunResult,
  V2DevStatus,
  V2LiveAuthorizationInfo,
  ViewReferenceResponse,
} from "./types";

export function inTauri(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

async function call<T>(cmd: string, args?: Record<string, unknown>): Promise<T> {
  return invoke<T>(cmd, args);
}

export const api = {
  diagnostics: () => call<Diagnostics>("diagnostics"),
  getSettings: () => call<Settings>("get_settings"),
  saveSettings: (settings: Settings) => call<Settings>("save_settings", { settings }),
  appInfo: () => call<AppInfo>("app_info"),

  // AI settings & secure credential. Note: there is deliberately no command
  // that returns a saved key; these only expose presence/status.
  getAiSettings: () => call<AiSettings>("get_ai_settings"),
  saveAiKey: (apiKey: string) => call<AiSettings>("save_ai_key", { apiKey }),
  deleteAiKey: () => call<AiSettings>("delete_ai_key"),
  testAiConnection: () => call<ConnectionResult>("test_ai_connection"),

  listProjects: () => call<Project[]>("list_projects"),
  createProject: (req: {
    name: string;
    description: string;
    folder: string;
    project_number?: string;
    discipline?: string;
    work_package?: string;
    client?: string;
    stage?: string;
    metadata_sources?: unknown;
  }) => call<Project>("create_project", { req }),
  inspectFolder: (folder: string) =>
    call<FolderInspection>("inspect_folder", { folder }),
  draftProject: (folder: string, limit?: number) =>
    call<ProjectDraft>("draft_project", { req: { folder, limit } }),
  draftProjectAi: (folder: string, limit?: number) =>
    call<ProjectDraft>("draft_project_ai", { req: { folder, limit } }),
  folderAiAuthorization: (folder: string) =>
    call<FolderAiAuthorization>("folder_ai_authorization", { folder }),
  authorizeFolderAi: (folder: string) =>
    call<FolderAiAuthorization>("authorize_folder_ai", { folder }),
  revokeFolderAi: (folder: string) =>
    call<boolean>("revoke_folder_ai", { folder }),
  importProject: (req: {
    name: string;
    description: string;
    engineDataDir: string;
    runId: string;
  }) =>
    call<Project>("import_project", {
      req: {
        name: req.name,
        description: req.description,
        engine_data_dir: req.engineDataDir,
        run_id: req.runId,
      },
    }),
  updateProject: (req: { id: string; name: string; description: string }) =>
    call<Project>("update_project", { req }),
  removeProject: (id: string) => call<boolean>("remove_project", { id }),
  /**
   * Permanently delete a registered project's analysis data and registration.
   * Destructive and irreversible; requires deliberate user confirmation in the
   * UI. The original source PDFs are always preserved.
   */
  deleteProjectData: (id: string) => call<DeletionResult>("delete_project_data", { id }),
  /** Read-only scan for engine data directories no registration points at. */
  scanOrphanedProjects: () => call<OrphanScan>("scan_orphaned_projects"),
  /** Permanently delete one verified orphaned project directory. */
  deleteOrphanedProjectData: (directoryName: string) =>
    call<DeletionResult>("delete_orphaned_project_data", { directoryName }),
  projectVerify: (id: string) => call<Record<string, unknown>>("project_verify", { id }),
  relinkProject: (projectId: string, folder: string) =>
    call<Record<string, unknown>>("relink_project", { projectId, folder }),
  listEngineRuns: (engineDataDir: string) =>
    call<EngineRunsResponse>("list_engine_runs", { engineDataDir }),
  revealFolder: (path: string) => call<void>("reveal_folder", { path }),
  chooseFolder: () => call<string | null>("choose_folder"),
  /** Native multi-PDF picker for the missing-drawing completion workflow. */
  choosePdfFiles: () => call<string[]>("choose_pdf_files"),
  /**
   * Copy the selected drawings into the project's registered source collection.
   * Originals are only read; nothing is overwritten; a separate explicit
   * re-analysis is required before results reflect the added drawings.
   */
  addSourceDrawings: (projectId: string, files: string[]) =>
    call<AddSourceDrawingsResult>("add_source_drawings", {
      req: { project_id: projectId, files },
    }),

  readReviewContract: (projectId: string) =>
    call<ReviewContract>("read_review_contract", { projectId }),
  /** Grounded, read-only Icelandic question over the selected project's review. */
  askReview: (
    projectId: string,
    question: string,
    context?: ReviewAssistantContext,
  ) =>
    call<ReviewAssistantAnswer>("ask_review", {
      projectId,
      question,
      context: context ?? null,
    }),
  /** The explicit supported-question contract (no project data is read). */
  reviewAssistantInfo: () => call<AssistantInfo>("review_assistant_info"),
  readDrawingEvidence: (projectId: string) =>
    call<Record<string, unknown>>("read_drawing_evidence", { projectId }),
  // DEV-only: general dimension-annotation evidence. The production installed
  // shell rejects this command; the Results view hides the inspector there.
  dimensionAnnotations: (projectId: string) =>
    call<DimensionAnnotationResponse>("read_dimension_annotations", { projectId }),
  // DEV-only: printed view-to-view reference evidence and the Phase 22
  // drawing-set package review. Read-only; the production installed shell
  // rejects this command.
  viewReferences: (projectId: string) =>
    call<ViewReferenceResponse>("read_view_references", { projectId }),
  reviewFinding: (req: {
    projectId: string;
    kind: string;
    findingId: number;
    status: string;
    note?: string | null;
    expectedRevision?: number | null;
  }) =>
    call<ReviewMutationResult>("review_finding", {
      projectId: req.projectId,
      kind: req.kind,
      findingId: req.findingId,
      status: req.status,
      note: req.note ?? null,
      expectedRevision: req.expectedRevision ?? null,
    }),
  /**
   * Apply one reviewer decision to explicitly identified findings through the
   * same Phase 5C review service. The engine revalidates the run, each finding
   * identity/revision and transition, and applies the batch atomically.
   */
  reviewFindingsBulk: (req: {
    projectId: string;
    status: string;
    note?: string | null;
    items: BulkReviewItem[];
  }) =>
    call<BulkReviewResult>("review_findings_bulk", {
      projectId: req.projectId,
      status: req.status,
      note: req.note ?? null,
      items: req.items.map((item) => ({
        kind: item.kind,
        finding_id: item.findingId,
        expected_revision: item.expectedRevision,
      })),
    }),
  reviewHistory: (projectId: string, kind: string, findingId: number) =>
    call<ReviewHistoryResponse>("review_history", { projectId, kind, findingId }),
  // G5A in-app technical-drafter qualification. These are deliberately
  // separate from the Phase 5C finding review commands.
  qualificationCapability: () =>
    call<QualificationCapability>("qualification_capability"),
  qualificationPackage: (projectId: string) =>
    call<QualificationPackage>("qualification_package", { projectId }),
  qualificationInterpretation: (projectId: string, taskId: string) =>
    call<QualificationInterpretation>("qualification_interpretation", {
      projectId,
      taskId,
    }),
  qualificationSave: (
    projectId: string,
    taskId: string,
    recordKind: "draft" | "decision" | "trial",
    payload: Record<string, unknown>,
  ) =>
    call<QualificationSaveResult>("qualification_save", {
      projectId,
      taskId,
      recordKind,
      payload,
    }),
  qualificationExport: (projectId: string) =>
    call<QualificationExportResult>("qualification_export", { projectId }),
  resolveSource: (projectId: string, relPath: string) =>
    call<ResolvedFile>("resolve_source", { projectId, relPath }),
  readSourcePdf: (projectId: string, relPath: string) =>
    call<ArrayBuffer>("read_source_pdf", { projectId, relPath }),

  runStatus: (projectId: string) => call<RunStatus>("run_status", { projectId }),
  visualStatus: (projectId: string) => call<VisualStatus>("visual_status", { projectId }),
  recoverInterrupted: (
    projectId: string,
    analysisMode: "v1" | "v2_engineering",
    reason: "stopped" | "interrupted" = "interrupted",
  ) =>
    call<Record<string, unknown>>("recover_interrupted_analysis", {
      projectId,
      analysisMode,
      reason,
    }),
  /** Reconcile a core extraction run left `running` by a terminated worker. */
  reconcileInterruptedRun: (projectId: string) =>
    call<Record<string, unknown>>("reconcile_interrupted_run", { projectId }),
  ocrStatus: (projectId: string) => call<OcrStatus>("ocr_status", { projectId }),
  servicesStatus: (projectId?: string | null) =>
    call<ServicesStatus>("services_status", { projectId: projectId ?? null }),
  setCloudAuthorization: (projectId: string, authorized: boolean) =>
    call<Project>("set_cloud_authorization", { projectId, authorized }),
  // Live V2 engineering analysis consent (DEV-only). Content-bound; never
  // implied by an API key.
  v2LiveAuthorization: (projectId: string) =>
    call<V2LiveAuthorizationInfo>("v2_live_authorization", { projectId }),
  setV2LiveAuthorization: (
    projectId: string,
    req: {
      authorized: boolean;
      overview?: boolean;
      localizedCrops?: boolean;
      cropExpansion?: boolean;
      maxRequests?: number | null;
    },
  ) =>
    call<V2LiveAuthorizationInfo>("set_v2_live_authorization", {
      projectId,
      authorized: req.authorized,
      overview: req.overview ?? null,
      localizedCrops: req.localizedCrops ?? null,
      cropExpansion: req.cropExpansion ?? null,
      maxRequests: req.maxRequests ?? null,
    }),
  startAnalysis: (req: {
    project_id: string;
    level: string;
    cloud?: boolean;
    resume?: boolean;
    provider?: string;
    max_requests?: number;
    max_cost?: number;
    concurrency?: number;
    analysis_mode?: string;
    offline_full_review?: boolean;
    ocr?: boolean;
  }) => call<JobState>("start_analysis", { req }),
  analysisJob: (projectId: string) => call<JobState | null>("analysis_job", { projectId }),
  stopAnalysis: (projectId: string) => call<boolean>("stop_analysis", { projectId }),
  pauseAnalysis: (projectId: string) => call<boolean>("pause_analysis", { projectId }),

  // Phase 7 - DEV-only V2 runtime. These commands are inert unless the
  // application process explicitly sets BIM_V2_DEV=1; they never transmit
  // content and are never exposed as an ordinary production option.
  v2Available: () => call<boolean>("v2_available"),
  v2DevAvailable: () => call<boolean>("v2_dev_available"),
  v2DevRun: (
    projectId: string,
    options?: { rounds?: number; mock?: boolean; responses?: string },
  ) =>
    call<V2DevRunResult>("v2_dev_run", {
      projectId,
      rounds: options?.rounds ?? null,
      mock: options?.mock ?? null,
      responses: options?.responses ?? null,
    }),
  v2DevStatus: (projectId: string) => call<V2DevStatus>("v2_dev_status", { projectId }),

  // Phase 5D — professional PDF review report. The report is generated entirely
  // locally by the engine; the save location comes from the native save dialog.
  generateReviewReport: (projectId: string, options: ReportRequest) =>
    call<ReportResult>("generate_review_report", { projectId, options }),
  openLastReport: () => call<boolean>("open_last_report"),
};

// The last technical backend detail, kept out of ordinary UI text and shown
// only in the developer diagnostics view.
let lastErrorDetail: string | null = null;

export function consumeLastErrorDetail(): string | null {
  return lastErrorDetail;
}

/**
 * Extract the user-facing Icelandic message from an error value.
 *
 * The backend serialises unexpected backend exceptions as `{message, detail}`;
 * the message is shown to the user and the detail is stashed for diagnostics.
 */
export function errorMessage(err: unknown): string {
  if (typeof err === "string") return err;
  if (err instanceof Error) return err.message;
  if (err && typeof err === "object") {
    const maybe = err as { message?: unknown; detail?: unknown };
    if (typeof maybe.message === "string") {
      if (typeof maybe.detail === "string") lastErrorDetail = maybe.detail;
      return maybe.message;
    }
    try {
      return JSON.stringify(err);
    } catch {
      return String(err);
    }
  }
  return String(err);
}
