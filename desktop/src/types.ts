/** TypeScript shapes for the engine's read-only data contracts. */

export interface Project {
  id: string;
  name: string;
  description: string;
  folder: string;
  engine_data_dir: string;
  run_id: string;
  kind: string;
  registered_at: string;
  updated_at: string;
  pdf_count: number;
  pdf_total_bytes: number;
  source_folder_hash: string | null;
  notes: string;
  relink_root: string | null;
  project_number?: string;
  discipline?: string;
  work_package?: string;
  client?: string;
  stage?: string;
  metadata_sources?: unknown;
  cloud_authorized?: boolean;
  cloud_authorized_run?: string | null;
  cloud_authorized_fingerprint?: string | null;
  /** Authoritative consent state computed by the backend (never persisted). */
  cloud_consent?: "authorized" | "required" | "stale";
  ai_metadata_authorized_at?: string | null;
  ai_metadata_scope?: string | null;
}

export interface FolderFile {
  rel_path: string;
  name: string;
  size_bytes: number;
}

export interface ExistingRegistration {
  id: string;
  name: string;
  run_id: string;
}

/** Result of copying user-selected drawings into a project's source folder. */
export interface AddedSourceDrawing {
  file_name: string;
  bytes: number;
}

export interface RefusedSourceDrawing {
  file: string;
  reason_is: string;
}

export interface AddSourceDrawingsResult {
  target_folder: string;
  added: AddedSourceDrawing[];
  skipped_existing: string[];
  refused: RefusedSourceDrawing[];
  collection_changed: boolean;
  pdf_count: number;
  total_bytes: number;
}

export interface FolderInspection {
  folder: string;
  pdf_count: number;
  total_bytes: number;
  files: FolderFile[];
  unsupported: string[];
  unsupported_count: number;
  inaccessible: string[];
  inaccessible_count: number;
  subfolders: string[];
  existing_registrations: ExistingRegistration[];
}

export interface DraftSource {
  rel_path: string;
  page_index: number;
  text: string;
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  /** `pdf_text`, `ocr` or `visual`. */
  source_kind?: "pdf_text" | "ocr" | "visual" | string;
  /** `exact_text`, `ocr_text`, `native_verified` or `model_quote`. */
  verification?: string;
}

export interface DraftField {
  key: string;
  label_is: string;
  /** EV-15B-2: English field label from the engine glossary (null when unmapped). */
  label_en?: string | null;
  value: string | null;
  confidence: number;
  /** Provenance of the selected value: `pdf_text`, `ocr`, or null when missing. */
  source_kind?: "pdf_text" | "ocr" | string | null;
  sources: DraftSource[];
  conflicts: string[];
  complete: boolean;
  visually_inferred?: boolean;
  visual_value?: string | null;
  visual_evidence?: string | null;
  visual_confidence?: number | null;
  visual_status?: string | null;
}

export interface RefinementReport {
  provider_calls: number;
  fields_considered: string[];
  fields_filled: string[];
  fields_suggested: string[];
  truncated: boolean;
  note_is: string;
}

export interface DraftOcrSummary {
  requested: boolean;
  /** `null` means OCR was not requested, so readiness was not evaluated. */
  available: boolean | null;
  reason?: string | null;
  engine?: string | null;
  engine_version?: string | null;
  manifest_id?: string | null;
  pages_attempted?: number;
  pages_completed?: number;
  pages_with_fields?: number;
  inferences?: number;
  filled_fields?: string[];
  note_is?: string | null;
  /** EV-15B-2: the same note in English. */
  note_en?: string | null;
}

export interface ProjectDraft {
  source_root: string;
  pdf_count: number;
  total_bytes: number;
  sampled: Array<Record<string, unknown>>;
  fields: DraftField[];
  drawing_numbers: Array<{ identifier: string; count: number }>;
  warnings: string[];
  /** EV-15B-2: English siblings of `warnings`, same order (empty on older engines). */
  warnings_en?: string[];
  ai_used: boolean;
  ai_note: string | null;
  ai_provider?: string;
  ai_authorized?: boolean;
  refinement?: RefinementReport;
  ocr?: DraftOcrSummary;
  ocr_requested?: boolean;
  ocr_available?: boolean | null;
}

export interface FolderAiAuthorization {
  authorized: boolean;
  folder: string;
  fingerprint: string;
  scope: string;
  authorized_at: string | null;
}

export interface ComparisonSummary {
  relationships_present?: number;
  pairs_resolved?: number;
  pairs_fully_located?: number;
  planned?: number;
  completed?: number;
  failed?: number;
  skipped?: number;
  pending?: number;
  coverage_incomplete?: boolean;
  state?: string;
  all_planned_comparison_completed?: boolean;
}

/** One side of a durable comparison, as persisted by the deterministic skill. */
export interface ComparisonAnchor {
  page_uid?: string | null;
  source_identifier?: string | null;
  raw_value?: string | null;
  value?: number | null;
  unit?: string | null;
  family?: string | null;
  direction?: string | null;
  element_identifier?: string | null;
  property_name?: string | null;
  element_type?: string | null;
  matching_basis?: string | null;
  evidence_geometry?: Record<string, unknown> | null;
  datum?: string | null;
  basis?: string | null;
  unit_basis?: string | null;
  validation_status?: string | null;
  pdf_x?: number | null;
  pdf_y?: number | null;
  evidence_text?: string | null;
  approximate?: boolean;
  // V1 StructuredObservation fields (same concepts, different storage shape).
  observed_label?: string | null;
  normalized_value?: number | { value?: number | null; unit?: string | null } | null;
  image_evidence?: string | null;
  evidence_level?: string | null;
  native_text_corroborated?: boolean | null;
  verification_status?: string | null;
}

/**
 * One performed cross-drawing comparison. Equality is a completed comparison,
 * not a finding; a difference is an advisory candidate requiring human review.
 * `source_side`/`target_side` are the canonical evidence objects the drawing
 * workspace already consumes (exact vs approximate is explicit in each).
 */
export interface ComparisonRecord {
  comparison_id: number;
  comparison_key: string | null;
  comparison_kind: string | null;
  machine_stale?: boolean;
  machine_stale_reason?: string | null;
  comparison_type: string | null;
  skill_id?: string | null;
  skill_version?: string | null;
  rule_version?: string | null;
  outcome: string;
  comparison_state: string;
  reason: string | null;
  element_identifier: string | null;
  property_name: string | null;
  element_type?: string | null;
  matching_basis?: string | null;
  comparison_group?: string | null;
  subject_key?: string | null;
  direction: string | null;
  delta: number | null;
  evidence_authority: string | null;
  source_page_uid: string | null;
  target_page_uid: string | null;
  source_identifier: string | null;
  target_identifier: string | null;
  source_page_index: number | null;
  target_page_index: number | null;
  source_pdf_rel_path: string | null;
  target_pdf_rel_path: string | null;
  source_value: string | null;
  target_value: string | null;
  source_value_raw: string | null;
  target_value_raw: string | null;
  source_value_normalized: number | null;
  target_value_normalized: number | null;
  unit: string | null;
  unit_basis: { source?: string | null; target?: string | null };
  datum: { source?: string | null; target?: string | null };
  basis: { source?: string | null; target?: string | null };
  approximate: { source?: boolean; target?: boolean };
  source_evidence: ComparisonAnchor | null;
  target_evidence: ComparisonAnchor | null;
  source_side: EvidenceSide | null;
  target_side: EvidenceSide | null;
  both_sides_examined: boolean;
  attempted: boolean;
  classification?: string | null;
  /**
   * CORE-Q7 evidence authority. `scope` is the subject identity scope
   * (`type_level`, `same_sheet_distinct_views`, `cross_revision_type_level`).
   * `source_view_key`/`target_view_key` are populated only when a view-to-view
   * relationship was independently established; the view each reading was
   * observed in is `source_observation_view_key`/`target_observation_view_key`.
   */
  scope?: string | null;
  correspondence_basis?: string | null;
  relationship?: Record<string, unknown> | null;
  source_view_key?: string | null;
  target_view_key?: string | null;
  source_observation_view_key?: string | null;
  target_observation_view_key?: string | null;
  view_relationship_established?: boolean;
  revision_pair?: RevisionPairEvidence | null;
  revision_pair_refusal?: Record<string, unknown> | null;
  /**
   * GENERALIZATION-4A duplicate-submission correspondence. This is deliberately
   * not a printed drawing identity: `authoritative_drawing_number` is false and
   * `printed_sheet_identifier` is null when no authoritative number was printed.
   */
  duplicate_submission?: DuplicateSubmissionEvidence | null;
  duplicate_comparisons?: Array<{
    comparison_id?: number | null;
    comparison_kind?: string | null;
    comparison_state?: string | null;
    reason?: string | null;
  }>;
}

export interface RevisionPairSide {
  page_uid?: string | null;
  page_index?: number | null;
  rel_path?: string | null;
  source_identifier?: string | null;
  revision?: string | null;
  value?: number | null;
  raw_value?: string | null;
  unit?: string | null;
  chain_key?: string | null;
  scale?: string | null;
}

export interface RevisionPairEvidence {
  kind?: string | null;
  version?: string | null;
  base_identifier?: string | null;
  revision_order_known?: boolean;
  revision_order_basis?: string | null;
  attribution_consistent?: boolean;
  advisory_authority?: string | null;
  source?: RevisionPairSide | null;
  target?: RevisionPairSide | null;
}

export interface DuplicateSubmissionSide {
  page_uid?: string | null;
  page_index?: number | null;
  rel_path?: string | null;
  source_sha256?: string | null;
  scale?: string | null;
  submission_date?: string | null;
  submission_order_known?: boolean;
  printed_sheet_identifier?: string | null;
  authoritative_drawing_number?: boolean;
  structural_jaccard?: number | null;
  value?: number | null;
  raw_value?: string | null;
  unit?: string | null;
  text_bbox?: number[] | null;
  evidence_bbox?: number[] | null;
  dimension_line?: number | null;
  boundaries?: number[] | null;
}

export interface DuplicateSubmissionEvidence {
  kind?: string | null;
  version?: string | null;
  correspondence_basis?: string | null;
  value_independent_identity?: boolean;
  not_a_drawing_identity?: boolean;
  authoritative_drawing_number?: boolean;
  printed_sheet_identifier?: string | null;
  admission_reason?: string | null;
  advisory_authority?: string | null;
  identity?: {
    project_identity_sha256?: string | null;
    drawing_title_sha256?: string | null;
    scale?: string | null;
    page_structure_jaccard?: number | null;
    structural_floor?: number | null;
    submission_dates_differ?: boolean;
    source_pages_distinct?: boolean;
  } | null;
  source?: DuplicateSubmissionSide | null;
  target?: DuplicateSubmissionSide | null;
  matched_dimension_geometry_count?: number;
  ambiguous_dimension_geometry_count?: number;
  attribution_consistent?: boolean;
  delta?: number | null;
}

export interface ComparisonPairCoverage {
  candidate_pairs_total: number;
  planned_pair_requirements: number;
  planned_pairs: number;
  pairs_compared: number;
  pairs_refused: number;
  pairs_unexamined: number;
  pairs_not_eligible: number;
}

export interface ComparisonData {
  count: number;
  /** Current claims only; preserved history is excluded. */
  current_count?: number;
  /** Preserved historical claims that are no longer current. */
  stale_count?: number;
  by_outcome: Record<string, number>;
  by_state: Record<string, number>;
  by_kind: Record<string, number>;
  by_current_kind?: Record<string, number>;
  by_current_scope?: Record<string, number>;
  by_current_authority?: Record<string, number>;
  /** Page-independent engineering claims, not pairwise record count. */
  distinct_current_claims?: number;
  items: ComparisonRecord[];
  pair_coverage: ComparisonPairCoverage;
}

/** Persisted model observations, kept distinct from admitted comparisons. */
export interface ObservationSummary {
  count: number;
  by_type: Record<string, number>;
  by_validation_status: Record<string, number>;
  requires_further_inspection: number;
}

/** The complete V2 question ledger exposed by the canonical contract. */
export interface DurableQuestions {
  available: boolean;
  total: number;
  items: AnalysisModeOpenQuestion[];
}

/** Authoritative, engine-derived live progress (never a client estimate). */
export interface VisualProgress {
  overall: {
    total: number;
    completed: number;
    failed: number;
    skipped: number;
    running: number;
    pending: number;
    /** running + pending: work that is not yet terminal. */
    outstanding?: number;
    /** External requests that may have been sent without a durable response. */
    uncertain?: number;
    terminal: number;
    /** Completed + terminally cancelled, when the engine exposes it separately. */
    terminal_total?: number;
    percent: number;
    initial_planned: number;
    followup_tasks_added: number;
    workload_grew: boolean;
  };
  workers: { max_concurrency: number | null; active: number };
  provider: {
    requests: number;
    /** Successfully parsed AND consumed responses (ok=1 AND parsed_ok=1). */
    completed: number;
    failed: number;
    /** Transport-OK but unparseable/truncated responses. */
    parse_failed?: number;
    transport_ok?: number;
    transport_failed?: number;
    rate_limited: number;
    retried_tasks: number;
    /** External requests that may have been sent without a durable response. */
    uncertain?: number;
  };
  timing: {
    elapsed_s: number | null;
    throughput_tasks_per_min: number | null;
    eta_s: number | null;
  };
  current_stage: string | null;
  last_successful_response: { task_id: number | null; at: string } | null;
  resumable: boolean;
  paused: boolean;
  /** A pause request is accepted; in-flight work is settling at a safe checkpoint. */
  pausing?: boolean;
}

export interface VisualStatus {
  run_id?: string;
  visual_run_id: string | null;
  status?: string;
  phase?: string;
  task_states?: Record<string, number>;
  task_kinds?: Record<string, number>;
  observations?: Record<string, number>;
  visual_findings?: number;
  coverage?: Record<string, unknown>;
  comparison_summary?: ComparisonSummary;
  budget?: Record<string, unknown> | null;
  /** Interrupted in-flight tasks with no durable response (recoverable). */
  interrupted_task_count?: number;
  interrupted_task_ids?: number[];
  /** Last durable write time (used only to avoid stealing another live run). */
  last_activity_at?: string | null;
  /** Live progress derived from persisted state; present on newer engines. */
  progress?: VisualProgress;
  /** Core 2 occurrence/engineering reconciliation (read-only projection). */
  reconciliation?: InputReconciliation;
  inventory?: RunInventory;
  [key: string]: unknown;
}

export interface Settings {
  /** Server-owned schema version of the persisted document (not user-editable). */
  schema_version?: number;
  theme: "system" | "light" | "dark";
  python_path: string | null;
  engine_dir: string | null;
  locale: string;
  ai_provider?: string;
  ai_model?: string;
  ai_last_verified_at?: string | null;
  ai_last_status?: string | null;
}

export type CredentialSource = "stored" | "env" | "none";

/** Safe, non-secret view of the AI configuration (never carries the key). */
/** One probed local analysis service (see bim_engine/services_status.py). */
export interface ServiceStatusEntry {
  key: string;
  available: boolean;
  state: "available" | "unavailable";
  /** When the service is used: always, on the pages that need it, or only when opted in. */
  role: "always" | "as_needed" | "optional";
  version: string | null;
  reason: string | null;
  detail?: Record<string, unknown>;
}

export interface ServicesStatus {
  version: string;
  services: ServiceStatusEntry[];
  all_core_available: boolean;
}

export interface AiSettings {
  provider: string;
  model: string;
  model_label: string;
  source: CredentialSource;
  source_label: string;
  has_stored_key: boolean;
  has_env_key: boolean;
  connection_status: string | null;
  last_verified_at: string | null;
}

export interface ConnectionCheck {
  key: string;
  ok: boolean;
  detail_is: string;
}

export interface ConnectionResult {
  ok: boolean;
  status: string;
  status_is?: string;
  provider: string;
  model_requested: string;
  model_reported?: string | null;
  latency_ms?: number;
  http_status?: number | null;
  checks?: ConnectionCheck[];
  detail?: string | null;
  verified_at?: string | null;
}

export interface Diagnostics {
  app_version: string;
  build_target: string;
  build_host: string;
  is_windows_gnu: boolean;
  /** Runtime distribution: "portable", "installed" or "installed-dev". */
  distribution?: string;
  installed?: boolean;
  /** True for the isolated DEV qualification distribution. */
  installed_dev?: boolean;
  webview2_loader_filename: string;
  debug_build: boolean;
  remote_debug_enabled: boolean;
  app_data_dir: string;
  engine_data_root: string;
  python_path: string | null;
  python_ok: boolean;
  bridge_script: string | null;
  engine_dir: string | null;
  engine_importable: boolean;
  pymupdf_version: string | null;
  spatial_engine_importable: boolean;
  shapely_version: string | null;
  geos_version: string | null;
  engine_error: string | null;
  default_engine_data_dir: string | null;
  startup_ok: boolean;
  startup_message_is: string;
}

export interface AppInfo {
  app_data_dir: string;
  engine_data_root: string;
  default_engine_data_dir: string | null;
  settings: Settings;
}

export interface JobState {
  project_id: string;
  active: boolean;
  level: string;
  phase: string;
  step: string | null;
  steps: string[];
  message: string;
  started_at: string;
  finished_at: string | null;
  error: string | null;
  /** Machine-readable bridge refusal kind for the failed step, if any. */
  failure_kind?: string | null;
  completed_steps: string[];
  failed_step: string | null;
  visual_incomplete: boolean;
  /** True while the job is in a durable cooperative Pause (resumable). */
  paused?: boolean;
  /**
   * The explicit analysis mode selected for this run. `undefined`/`"v1"` is the
   * shipped V1 pipeline; `"v2_engineering"` is the opt-in, DEV-only V2 review.
   */
  analysis_mode?: string | null;
}

export interface PdfRef {
  rel_path: string | null;
  content_sha256: string | null;
  size_bytes: number | null;
  available: boolean;
}

export interface Frame {
  cropbox?: (number | null)[];
  mediabox?: (number | null)[];
  page_rect?: (number | null)[];
  rotation?: number | null;
  coordinate_origin?: string;
  coordinate_unit?: string;
}

export interface Rect {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  width: number;
  height: number;
}

export interface Point {
  x: number;
  y: number;
}

export interface Location {
  status: "exact" | "approximate" | "sheet_only" | string;
  /** Icelandic reason text (the engine's older unsuffixed form); see `reason_en`. */
  reason: string;
  reason_en?: string | null;
  rect: Rect | null;
  point: Point | null;
  source_text: string | null;
  native_span_anchor: unknown;
  confidence: string | null;
  provenance: Record<string, unknown>;
}

/**
 * DEV-only general dimension-annotation evidence.
 *
 * A record is one printed value and the native geometry reconstructed for it.
 * `stage` distinguishes the annotation itself from a geometric footprint
 * association or a printed size-note binding. `comparison_eligible` is false
 * for every record in this extractor; it never creates a comparison.
 */
export interface DimensionAnnotationRecord {
  annotation_key: string;
  page_uid: string;
  page_index: number | null;
  pdf_rel_path: string | null;
  page_width_pt: number | null;
  page_height_pt: number | null;
  frame: Frame;
  stage: string;
  status: string;
  printed_text: string;
  printed_value: number;
  orientation: "H" | "V" | string;
  text_bbox: [number, number, number, number] | null;
  dimension_line: number | null;
  boundary0: number | null;
  boundary1: number | null;
  span_pt: number | null;
  implied_mm_per_pt: number | null;
  declared_scale_denominator: number | null;
  scale_error: number | null;
  scale_agreement: boolean;
  termination: Record<string, unknown> | null;
  alternatives: Array<Record<string, unknown>> | null;
  association: Record<string, unknown> | null;
  note_binding: Record<string, unknown> | null;
  linkage: Record<string, unknown> | null;
  property_name: string | null;
  element_type: string | null;
  identity_scope: string | null;
  comparison_eligible: boolean;
  reason: string;
  evidence: Record<string, unknown> | null;
  extractor_version: string;
  view_key: string | null;
  view_assignment: string;
  view_scale_status: string;
  applicable_scales: number[];
  scale_authority: string;
  printed_unit: string | null;
  unit_status: string;
  annotation_kind: string;
  property_status: string;
  view: DimensionViewRecord | null;
  region: [number, number, number, number];
}

/**
 * Conservative, source-grounded view/scale evidence. A view is a printed
 * declaration anchor, not an invented rectangular boundary. `region` is only
 * populated when the PDF actually contains a closed frame.
 */
export interface DimensionViewRecord {
  view_key: string;
  run_id: string;
  page_uid: string;
  view_index: number;
  heading: string | null;
  heading_bbox: [number, number, number, number] | null;
  region: [number, number, number, number] | null;
  region_basis: string;
  scope: string;
  scope_kind: string;
  scale_declarations: Array<Record<string, unknown>>;
  applicable_scales: number[];
  scale_status: string;
  confidence: string;
  references: string[];
  evidence: Record<string, unknown> | null;
  detection_version: string;
}

export interface DimensionAnnotationResponse {
  available: boolean;
  run_id: string;
  schema_version?: number;
  counts: {
    total: number;
    by_stage?: Record<string, Record<string, number>>;
    by_view_assignment?: Record<string, number>;
    by_scale_authority?: Record<string, number>;
    by_unit_status?: Record<string, number>;
    by_annotation_kind?: Record<string, number>;
    views_total?: number;
  };
  views?: DimensionViewRecord[];
  annotations: DimensionAnnotationRecord[];
  reason?: string;
}

/**
 * DEV-only printed view-to-view reference evidence (Phase 20).
 *
 * An admitted link is a source-grounded navigation/context relationship:
 * printed callout -> unique printed target view. It is never proof that the two
 * views depict the same physical component, and it never writes a comparison.
 */
export interface ViewReferenceProperty {
  name: string;
  value: number;
  unit: string | null;
  unit_status: string;
  value_source: string;
  identity_scope: string;
  evidence_bbox: [number, number, number, number] | null;
  annotation_key: string | null;
  note_binding_supported: boolean;
}

export interface ViewReferenceSubject {
  subject_key: string;
  page_uid: string;
  view_key: string;
  view_namespaced_key: string;
  element_type: string;
  note_text: string;
  discipline: string | null;
  specialization: string | null;
  identity_scope: string;
  properties: ViewReferenceProperty[];
  basis: string[];
  bbox: [number, number, number, number] | null;
  uncertainty: string[];
}

export interface ViewReferenceSide {
  drawing_identifier: string | null;
  revision: string | null;
  page_uid: string | null;
  page_index: number | null;
  rel_path: string | null;
  sha256: string | null;
  size_bytes: number | null;
  frame: Frame;
  view_key: string | null;
  heading: string | null;
  scope_kind: string | null;
  scale_status: string | null;
  applicable_scales: number[];
  heading_bbox?: [number, number, number, number] | null;
}

export interface ViewReferenceLinkRecord {
  link_key: string;
  reference_id: number;
  printed_marker_label: string | null;
  raw_identifier: string;
  relationship_basis: string;
  source: ViewReferenceSide;
  target: ViewReferenceSide;
  evidence_bbox: [number, number, number, number] | null;
  marker_bbox: [number, number, number, number] | null;
  marker_method: string | null;
  marker_confidence: number | null;
  target_heading_kind: string;
  target_heading_marker_bbox: [number, number, number, number] | null;
  source_subjects: ViewReferenceSubject[];
  target_subjects: ViewReferenceSubject[];
  subject_link_status: string;
  comparison_status: string;
  comparison_eligible: boolean;
  comparison_admitted: boolean;
  comparison_record_written: boolean;
  comparison_refusal_reason: string | null;
  missing_evidence: string[];
  identity_scope: string;
  reciprocal_view_link: boolean;
  reciprocal_page_reference: boolean;
  /** GENERALIZATION-4G: a cross-drawing printed reference may legitimately
   * join two independent drawings whose title-block revisions differ. The
   * revision difference is persisted rather than silently applied. */
  revision_relationship?: string | null;
  revision_difference_accepted?: boolean;
  /**
   * GENERALIZATION-4F read-only source-pointer / stage-F evidence. A region or
   * assembly relationship is not a same-instance subject and never a comparison.
   */
  stage_f?: {
    status: string;
    qualified: boolean;
    correspondence_scope: string | null;
    region_correspondence_admitted: boolean;
    correspondence_admitted: boolean;
    reason: string | null;
    source_pointer: {
      status: string;
      region_bbox: [number, number, number, number] | null;
      component_count: number | null;
      reason: string | null;
    } | null;
  } | null;
}

export interface ViewReferenceGroup {
  group_key: string;
  element_type: string | null;
  note_text: string | null;
  identity_scope: string | null;
  properties: ViewReferenceProperty[];
  links: ViewReferenceLinkRecord[];
  missing_evidence: string[];
}

export interface DrawingSetReviewSide {
  drawing_identifier: string | null;
  normalized_identifier: string | null;
  revision: string | null;
  discipline: string | null;
  drawing_type: string | null;
  drawing_category: string | null;
  page_uid: string | null;
  page_index: number | null;
  rel_path: string | null;
  sha256: string | null;
  size_bytes: number | null;
  frame: Frame;
  pdf_available: boolean;
  view_key: string | null;
  heading: string | null;
  scope_kind: string | null;
  scale_status: string | null;
  applicable_scales: number[];
  view_basis: string | null;
  heading_bbox: [number, number, number, number] | null;
  evidence_bbox: [number, number, number, number] | null;
  marker_bbox: [number, number, number, number] | null;
  marker_label: string | null;
  marker_kind: string | null;
  marker_method: string | null;
  marker_confidence: number | null;
  source_text: string | null;
  reference_method: string | null;
  reference_confidence: number | null;
}

export interface DrawingSetReviewOccurrence {
  reference_id: number;
  reference_type: string;
  page_resolution_status: string | null;
  printed_reference: string;
  normalized_printed_reference: string;
  printed_marker_label: string | null;
  marker_kind: string | null;
  marker_bbox: [number, number, number, number] | null;
  marker_method: string | null;
  marker_confidence: number | null;
  source: DrawingSetReviewSide;
  target: DrawingSetReviewSide | null;
  target_availability: string;
  target_variant_identifiers: string[];
  target_variant_candidates: Array<Record<string, unknown>>;
  target_view_status: string | null;
  target_view_basis: string | null;
  target_view_reason: string | null;
  target_view_candidates: Array<Record<string, unknown>>;
  target_candidates: Array<Record<string, unknown>>;
  relationship_status: string | null;
  relationship_basis: string | null;
  relationship_refusal_reason: string | null;
  revision_status: string;
}

export interface DrawingSetReviewGroup {
  issue_key: string;
  version: string;
  category: string;
  category_title_is: string;
  title_is: string;
  summary_is: string;
  /** EV-15B-2 English siblings (null when no English message exists). */
  category_title_en?: string | null;
  title_en?: string | null;
  summary_en?: string | null;
  evidence_state: string;
  review_status: string;
  priority: number;
  target_drawing_identifier: string | null;
  target_drawing_identifiers: string[];
  normalized_target_identifier: string | null;
  target_availability: string;
  target_variant_identifiers: string[];
  source_drawing_identifiers: string[];
  discipline: string | null;
  occurrence_count: number;
  source_drawing_count: number;
  distinct_marker_labels: string[];
  checked_is: string;
  why_is: string;
  resolve_with_is: string;
  checked_en?: string | null;
  why_en?: string | null;
  resolve_with_en?: string | null;
  technical_reason: string | null;
  occurrences: DrawingSetReviewOccurrence[];
}

export interface DrawingSetReviewCategory {
  category: string;
  title_is: string;
  description_is: string;
  title_en?: string | null;
  description_en?: string | null;
  evidence_state: string;
  review_status: string;
  priority: number;
  group_count: number;
  occurrence_count: number;
  source_drawing_count: number;
  distinct_target_count: number;
}

export interface DrawingSetReviewResponse {
  version: string;
  run_id: string;
  counts: Record<string, number>;
  categories: DrawingSetReviewCategory[];
  groups: DrawingSetReviewGroup[];
  limitations: string[];
  /** EV-15B-2: English siblings of `limitations`, same order. */
  limitations_en?: string[];
  stale_evidence: boolean;
  stale_reasons: string[];
}

export interface ViewReferenceResponse {
  available: boolean;
  run_id: string;
  schema_version?: number;
  version?: string;
  counts: Record<string, number>;
  by_status?: Record<string, number>;
  by_target_view_basis?: Record<string, number>;
  by_marker_kind?: Record<string, number>;
  refusal_reasons?: Record<string, number>;
  groups: ViewReferenceGroup[];
  links: ViewReferenceLinkRecord[];
  ambiguous_references: Array<{
    reference_id: number;
    printed_marker_label: string | null;
    raw_identifier: string;
    source_drawing_identifier: string | null;
    reason: string;
    target_drawing_candidates: Array<Record<string, unknown>>;
    target_view_candidates: Array<Record<string, unknown>>;
  }>;
  refused_references?: Array<{
    reference_id: number;
    printed_marker_label: string | null;
    raw_identifier: string;
    source_drawing_identifier: string | null;
    source_page_uid: string | null;
    target_drawing_identifier: string | null;
    target_page_uid: string | null;
    reason: string;
  }>;
  refused_references_total?: number;
  drawing_set_review?: DrawingSetReviewResponse | null;
  evidence_versions?: Record<string, unknown>;
  stale_evidence?: boolean;
  limitations?: string[];
  reason?: string;
}

export interface EvidenceSide {
  role: string;
  /** marker | reference | target_reference | visual_observation | comparison_* */
  evidence_role?: string | null;
  /** True only when this location is real evidence on this page, not context. */
  observed_evidence?: boolean;
  evidence_id: number | null;
  drawing_identifier: string | null;
  /** The identifier a reference points at (may be missing from the collection). */
  reference_identifier?: string | null;
  marker_label?: string | null;
  page_uid: string | null;
  page_index: number | null;
  pdf: PdfRef;
  frame: Frame;
  reference_resolution?: ReferenceResolution | null;
  location: Location;
}

export interface ReferenceResolution {
  status: string;
  stored_resolution_status?: string | null;
  label_is?: string | null;
  label_en?: string | null;
  class?: string | null;
  resolved: boolean;
  pdf_available: boolean;
  observed_evidence: false;
  note_is?: string | null;
  note_en?: string | null;
}

export interface TargetReference {
  drawing_identifier: string;
  reference_identifier: string;
  resolution_status: string;
  stored_resolution_status?: string | null;
  resolution_label_is?: string | null;
  resolution_label_en?: string | null;
  resolution_class?: string | null;
  resolved: boolean;
  page_uid: string | null;
  page_index: number | null;
  rel_path: string | null;
  pdf: PdfRef;
  observed_evidence: false;
  evidence_note_is?: string | null;
  evidence_note_en?: string | null;
  reference_ids?: number[];
  source_page_uids?: string[];
  occurrence_count?: number;
}

export interface LinkedDrawing {
  relation: string;
  drawing_identifier: string | null;
  page_uid: string | null;
  rel_path: string | null;
  pdf?: PdfRef;
  available?: boolean;
  observed_evidence?: boolean;
}

export interface Evidence {
  /**
   * Finding-level provenance from the engine evidence producer. These are
   * distinct from the review contract's top-level evidence metadata and are
   * `null` when the producer did not report them (legacy/partial payload).
   */
  origin?: string | null;
  evidence_contract_version?: string | null;
  evidence_semantics?: Record<string, unknown> | null;
  source: EvidenceSide | null;
  target: EvidenceSide | null;
  source_locations: EvidenceSide[];
  target_locations: EvidenceSide[];
  target_references?: TargetReference[];
  linked_drawings: LinkedDrawing[];
}

/**
 * PHASE 3A read-only previous-decision projection for one finding.
 *
 * A `candidate` is safe to confirm in one click (same evidence, versions and
 * context, verified-current sources); `needs_confirmation` is informational.
 * Neither is ever applied automatically. `reason` is a closed engine value;
 * an unknown value is treated as the generic explanation, never a crash.
 */
export interface PreviousDecision {
  /**
   * EV-14G: the engine emits `null` for a carry entry with no prior decision
   * value (a `chain_gap` entry). A missing/invalid status is never prefilled.
   */
  status: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  /** Previous human note, already capped by the engine (~500 chars). */
  note: string | null;
  source_run_id: string | null;
  source_run_started_at: string | null;
  source_finding_id: number | null;
  source_kind: string | null;
  chain_depth: number;
  classification: "candidate" | "needs_confirmation" | string;
  reason: string | null;
  carry_policy_version: string;
}

/** Aggregate projection of the previous run's carried decisions. */
export interface ReviewCarry {
  policy_version: string;
  available: boolean;
  reason: string | null;
  candidate_count: number;
  needs_confirmation_count: number;
  reason_counts: Record<string, number>;
  previous_run_id: string | null;
}

/**
 * EV-3D R-J7 display projection. Every number and box is copied from the
 * persisted rule payload by the review contract; the UI never recomputes the
 * geometric length and never decides which printed value is correct.
 */
export interface ChainMemberEvidence {
  rule_id: string;
  authority?: string | null;
  page_uid?: string | null;
  view_key?: string | null;
  orientation?: string | null;
  declared_scale_denominator?: number | null;
  segment_count?: number | null;
  member: {
    annotation_key?: string | null;
    printed_text?: string | null;
    printed_mm?: number | null;
    geometric_mm?: number | null;
    anchor_source?: string | null;
    text_bbox?: number[] | null;
    /** EV-14G: a persisted non-finite box is dropped by the engine. */
    extension_line_boxes?: number[][] | null;
    plausible_geometry_count?: number | null;
    geometry_stable?: boolean | null;
  };
  overall: {
    annotation_key?: string | null;
    printed_text?: string | null;
    printed_mm?: number | null;
    geometric_sum_mm?: number | null;
    text_bbox?: number[] | null;
  };
  printed_value_used_for_chain_identity?: boolean | null;
  geometry_established_independently_of_values?: boolean | null;
  confirmed_defect?: boolean | null;
  states_which_value_is_correct?: boolean | null;
  physical_instance_identity?: boolean | null;
}

export interface Finding {
  finding_id: number;
  kind: "phase3_finding" | "visual_finding" | string;
  rule_id?: string;
  visual_run_id?: string;
  category: string;
  severity: string;
  confidence: string;
  machine_status?: string;
  review_status: string;
  review_note: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  /** Optimistic-concurrency counter for human review writes. */
  review_revision: number;
  /** True when the latest analysis pass no longer re-detects this finding. */
  machine_stale?: boolean;
  /** Detection pass that last produced this finding (Phase 3 findings). */
  last_seen_detection_id?: string | null;
  /** PHASE 3A read-only carried previous decision; null when none matched. */
  previous_decision?: PreviousDecision | null;
  title_is: string;
  summary_is: string;
  detail_is: string;
  uncertainty_is: string | null;
  /** EV-15B: the same sentences in English; null when no English message is stored. */
  title_en?: string | null;
  summary_en?: string | null;
  detail_en?: string | null;
  uncertainty_en?: string | null;
  fingerprint: string;
  trust_level?: string;
  /** CR9: deterministic distinct-issue identity; display-only, never a review key. */
  issue_key?: string;
  issue_class?: string;
  issue_subject?: Record<string, unknown>;
  evidence: Evidence;
  /** EV-3D R-J7 persisted evidence projection; null for every other rule. */
  chain_member?: ChainMemberEvidence | null;
  /** A lower-authority duplicate machine claim retained for provenance/review. */
  duplicate_claims?: Array<{
    finding_id?: number | null;
    producer?: string | null;
    origin?: string | null;
    category?: string | null;
    confidence?: string | null;
    review_status?: string | null;
    review_note?: string | null;
    machine_stale?: boolean;
    reason?: string | null;
  }>;
}

export interface DocumentRole {
  rel_path: string;
  page_count: number;
  identity_count: number;
  identities: string[];
  overlapping_identity_count: number;
  overlapping_identities: string[];
  role: string;
  role_confidence: string;
  role_basis: string;
  excluded: false;
}

export interface FindingIssueGroup {
  issue_key: string;
  grouping_version: string;
  grouping_method: string;
  rule_id: string;
  category: string;
  issue_class: string;
  title_is: string;
  summary_is: string;
  title_en?: string | null;
  summary_en?: string | null;
  subject: Record<string, unknown>;
  subject_is: string;
  subject_en?: string | null;
  severity: string;
  severity_counts: Record<string, number>;
  occurrence_count: number;
  current_count: number;
  stale_count: number;
  review_status_counts: Record<string, number>;
  review_state: string;
  pending_count: number;
  member_finding_ids: number[];
  member_keys: string[];
  member_kinds: Record<string, number>;
  members_preview: Array<{
    finding_id: number;
    kind: string;
    review_status: string;
    machine_stale: boolean;
    severity: string;
    source_document: string | null;
    summary_is: string;
  }>;
  members_total: number;
  members_preview_truncated: boolean;
  scope: Record<string, unknown>;
  affected_drawings: string[];
  affected_drawing_count: number;
  all_drawing_identifiers: string[];
  source_drawing_identifiers: string[];
  target_drawing_identifiers: string[];
  affected_source_documents: string[];
  affected_page_count: number;
  source_page_count: number;
  target_page_count: number;
  source_document_roles: Array<{
    rel_path: string;
    role: string;
    role_confidence: string;
  }>;
  package_context: string;
  package_context_is: string;
  package_context_en?: string | null;
  related_issue_keys?: string[];
  related_issues?: Array<{
    issue_key: string;
    rule_id: string;
    category: string;
    occurrence_count: number;
  }>;
  authority: string;
  evidence_occurrences_preserved: boolean;
}

export interface IssueGrouping {
  version: string;
  method: string;
  distinct_issues: number;
  occurrences: number;
  by_issue_class: Record<string, number>;
  by_review_state: Record<string, number>;
  current_occurrences: number;
  stale_occurrences: number;
  pending_occurrences: number;
  document_roles?: Record<string, number>;
}

/** One append-only human review decision (never rewritten). */
export interface ReviewEvent {
  event_id: number;
  run_id: string;
  finding_kind: string;
  finding_id: number;
  visual_run_id: string | null;
  finding_fingerprint: string | null;
  previous_status: string;
  new_status: string;
  previous_note: string | null;
  note: string | null;
  reviewed_by: string;
  reviewed_at: string;
  expected_revision: number | null;
  resulting_revision: number;
  origin: string;
  created_at: string;
}

export interface ReviewHistoryResponse {
  run_id: string;
  finding_kind: string;
  finding_id: number;
  events: ReviewEvent[];
  event_count: number;
}

export interface ReviewMutationResult {
  finding_kind: string;
  finding_id: number;
  run_id: string;
  visual_run_id: string | null;
  previous_status: string;
  new_status: string;
  note: string | null;
  reviewed_by: string;
  reviewed_at: string;
  review_revision: number;
  event_id: number;
  history: ReviewEvent[];
  event_count: number;
}

/** One explicit finding in a bulk reviewer action. */
export interface BulkReviewItem {
  kind: "phase3_finding" | "visual_finding" | string;
  findingId: number;
  expectedRevision: number | null;
}

/** The authoritative per-finding result of a bulk reviewer action. */
export interface BulkReviewOutcome {
  finding_kind: string;
  finding_id: number;
  run_id: string;
  visual_run_id: string | null;
  previous_status: string;
  new_status: string;
  note: string | null;
  reviewed_by: string;
  reviewed_at: string;
  review_revision: number;
  event_id: number;
  /** False when the finding was already in the requested status/note state. */
  changed: boolean;
}

/** The atomic result of one bulk reviewer action. */
export interface BulkReviewResult {
  run_id: string;
  new_status: string;
  note: string | null;
  reviewed_by: string;
  requested: number;
  changed: number;
  unchanged: number;
  outcomes: BulkReviewOutcome[];
}

export interface RunInfo {
  run_id: string;
  source_root: string;
  status: string;
  total_files: number;
  total_pages: number;
}

export interface CoveragePass {
  visual_run_id: string;
  phase?: string;
  coverage?: Record<string, unknown>;
  error?: string;
  [key: string]: unknown;
}

/** One selected input occurrence and its per-page examination state. */
export interface RunInventoryFile {
  input_id?: string;
  rel_path: string;
  /** `pdf` or `unsupported`; absent on a pre-Core-2 historical projection. */
  kind?: string;
  status: string;
  /** Terminal occurrence disposition: processed/limited/failed/unsupported/deferred/pending. */
  disposition?: string;
  reason?: string | null;
  content_duplicate_of_input_id?: string | null;
  duplicate_of_known_input?: boolean;
  error: string | null;
  page_count: number;
  pages_discovered?: number;
  pages_registered?: number;
  pages_processed?: number;
  pages_failed?: number;
  drawing_identifier: string | null;
  identity_agreement: string | null;
  needs_alternative: boolean;
  pages: {
    page_index: number;
    page_uid?: string;
    status: string;
    disposition?: string;
    reused: boolean;
    reason?: string | null;
  }[];
}

/** Occurrence/page/engineering reconciliation for a run. */
export interface InputReconciliation {
  version?: string;
  authoritative?: boolean;
  selected_occurrences?: number;
  pdf_occurrences?: number;
  unsupported_inputs?: number;
  accepted_supported_pdfs?: number;
  corrupted_unreadable_inputs?: number;
  duplicate_content_inputs?: number;
  discovered_pdf_pages?: number;
  registered_pages?: number;
  unique_evidence_pages?: number;
  input_processed_pages?: number;
  input_failed_pages?: number;
  shared_evidence_page_reuses?: number;
  pages_analyzed_natively?: number;
  pages_alternative_required?: number;
  pages_requiring_ocr?: number;
  pages_ocr_completed?: number;
  pages_ocr_incomplete?: number;
  ocr_unread_regions?: number;
  pages_limited_or_unreadable?: number;
  /** Individual limitation events; may exceed the unique page count above. */
  individual_limitation_events?: number;
  limited_page_uids?: string[];
  work_disposition?: {
    runnable_pending_tasks?: number;
    active_tasks?: number;
    terminal_task_failures?: number;
    uncertain_external_requests?: number;
    unsupported_inputs?: number;
    failed_input_occurrences?: number;
    limited_or_deferred_inputs?: number;
    limited_or_unreadable_pages?: number;
    individual_limitation_events?: number;
    ocr_required_incomplete_pages?: number;
    mandatory_open_questions?: number;
    advisory_open_questions?: number;
  };
  processed_inputs?: number;
  limited_inputs?: number;
  failed_inputs?: number;
  pending_inputs?: number;
  deferred_inputs?: number;
  outstanding_work?: number;
  pending_work?: number;
  accountability_complete?: boolean;
  processing_complete?: boolean;
  engineering_complete?: boolean;
  v1_complete?: boolean;
  v2_complete?: boolean;
  complete?: boolean;
  v2?: {
    status?: string | null;
    complete?: boolean;
    pending_tasks?: number;
    running_tasks?: number;
    failed_tasks?: number;
    uncertain_tasks?: number;
    uncertain_external_requests?: number;
    unresolved_mandatory?: number;
    unresolved_advisory?: number;
  };
  page_states?: Record<string, number>;
  limitations?: string[];
  inputs?: RunInventoryFile[];
  [key: string]: unknown;
}

/** The complete selected-input inventory of a run (read-only projection). */
export interface RunInventory {
  inventory_version?: string;
  occurrence_authoritative?: boolean;
  total_files: number;
  total_pages: number;
  processed_pages: number;
  incomplete_pages: number;
  alternative_required_pages: number;
  failed_pages: number;
  unique_evidence_pages?: number;
  unique_processed_pages?: number;
  page_states: Record<string, number>;
  file_states: Record<string, number>;
  files: RunInventoryFile[];
  reconciliation?: InputReconciliation;
  /** CR9 read-only source-document role classification (never an exclusion). */
  document_roles?: DocumentRole[];
  document_role_summary?: Record<string, number>;
  document_role_limitations?: string[];
  document_role_version?: string;
}

/** Local pinned OCR readiness (no inference and no provider). */
export interface OcrStatus {
  state: "available" | "disabled" | "unavailable" | string;
  available: boolean;
  reason: string | null;
  frozen_build?: boolean;
  qualification_authorized?: boolean;
  ocr_requested?: boolean;
  ocr_fusion_enabled?: boolean;
  native_comparison?: boolean;
  ocr_engineering_comparison?: boolean;
  models_verified?: boolean;
  backend_available?: boolean;
  manifest_id?: string | null;
  composite_model_sha256?: string | null;
  engine?: string;
  engine_version?: string;
  runtime?: string;
  /** Wall-clock ceiling for one page's local OCR pass (0 = unbounded). */
  page_time_budget_s?: number;
  [key: string]: unknown;
}

/** Persisted V1 native type-level comparison coverage, including CORE 3A. */
export interface NativeComparisonCoverage {
  status?: string;
  version?: string;
  engineering_complete?: boolean;
  pairs_considered?: number;
  pairs_admitted?: number;
  pairs_refused?: number;
  pairs_suppressed_by_subject_anchor?: number;
  subject_pages_covered?: number;
  pair_selection?: string;
  refusal_counts?: Record<string, number>;
  advisory_candidates?: number;
  view_reference_status?: string;
  view_reference_reason?: string | null;
  view_reference_refusal_counts?: Record<string, number>;
  view_reference_limited?: boolean;
  cross_view_status?: string;
  /** CORE 3A-F: explicit non-completed cross-view status, null when neutral. */
  cross_view_engineering_gap?: string | null;
  cross_view_version?: string;
  cross_view_pages_considered?: number;
  cross_view_pairs_considered?: number;
  cross_view_pairs_admitted?: number;
  cross_view_pairs_refused?: number;
  cross_view_refusal_events?: number;
  /** CORE 3A-R explicit units of counting. */
  cross_view_distinct_views?: number;
  cross_view_view_pairs_considered?: number;
  cross_view_view_pairs_admitted?: number;
  cross_view_property_comparisons_considered?: number;
  cross_view_property_comparisons_admitted?: number;
  cross_view_quarantined_candidates?: number;
  cross_view_limited?: boolean;
  cross_view_equal_comparisons?: number;
  cross_view_different_comparisons?: number;
  cross_view_incompatible_comparisons?: number;
  cross_view_findings?: number;
  cross_view_refusal_counts?: Record<string, number>;
  cross_view_reason?: string | null;
  cross_revision_status?: string;
  cross_revision_engineering_gap?: string | null;
  cross_revision_version?: string;
  cross_revision_pairs_considered?: number;
  cross_revision_pairs_admitted?: number;
  cross_revision_pairs_refused?: number;
  cross_revision_pairs_suppressed_by_subject_anchor?: number;
  cross_revision_equal_comparisons?: number;
  cross_revision_different_comparisons?: number;
  cross_revision_incompatible_comparisons?: number;
  cross_revision_findings?: number;
  cross_revision_quarantined_candidates?: number;
  cross_revision_refusal_counts?: Record<string, number>;
  cross_revision_reason?: string | null;
  cross_revision_limited?: boolean;
  /** GENERALIZATION-4A duplicate-submission correspondence. */
  duplicate_submission_status?: string;
  duplicate_submission_version?: string;
  duplicate_submission_engineering_gap?: string | null;
  duplicate_submission_reason?: string | null;
  duplicate_submission_pairs_considered?: number;
  duplicate_submission_pairs_admitted?: number;
  duplicate_submission_pairs_refused?: number;
  duplicate_submission_pairs_screened?: number;
  duplicate_submission_dimension_matches_admitted?: number;
  duplicate_submission_equal_comparisons?: number;
  duplicate_submission_different_comparisons?: number;
  duplicate_submission_incompatible_comparisons?: number;
  duplicate_submission_findings?: number;
  duplicate_submission_refusal_counts?: Record<string, number>;
  duplicate_submission_calibration?: Record<string, unknown>;
  duplicate_submission_limited?: boolean;
  /** CONSTRUCTION REVIEW-1 cross-page grid-axis-span correspondence. */
  grid_correspondence_status?: string;
  grid_correspondence_version?: string;
  grid_correspondence_correspondence_contract_version?: string | null;
  grid_correspondence_engineering_gap?: string | null;
  grid_correspondence_reason?: string | null;
  grid_correspondence_systems_confirmed?: number;
  grid_correspondence_value_agreement_systems_confirmed?: number;
  grid_correspondence_value_independent_systems_confirmed?: number;
  grid_correspondence_value_independent?: boolean;
  grid_correspondence_page_pairs_confirmed?: number;
  grid_correspondence_pairs_considered?: number;
  grid_correspondence_pairs_admitted?: number;
  grid_correspondence_value_independent_pairs_admitted?: number;
  grid_correspondence_pairs_with_value_difference?: number;
  grid_correspondence_pairs_refused?: number;
  grid_correspondence_distinct_axis_pairs?: number;
  grid_correspondence_equal_comparisons?: number;
  grid_correspondence_different_comparisons?: number;
  grid_correspondence_incompatible_comparisons?: number;
  grid_correspondence_findings?: number;
  grid_correspondence_refusal_counts?: Record<string, number>;
  grid_correspondence_limited?: boolean;
  /** CONSTRUCTION REVIEW-3 project-scoped explicit-property consistency. */
  project_property_status?: string;
  project_property_version?: string;
  project_property_reason?: string | null;
  project_property_engineering_gap?: string | null;
  project_property_limited?: boolean;
  project_property_pages_total?: number;
  project_property_pages_resolved?: number;
  project_property_pages_unresolved?: number;
  project_property_pages_conflict?: number;
  project_property_scopes?: number;
  project_property_project_numbers?: string[];
  project_property_identity_conflicts?: number;
  project_property_candidate_pages?: number;
  project_property_pages_read?: number;
  project_property_readings?: number;
  project_property_subjects?: number;
  project_property_pairs_considered?: number;
  project_property_pairs_admitted?: number;
  project_property_equal_comparisons?: number;
  project_property_different_comparisons?: number;
  project_property_incompatible_comparisons?: number;
  project_property_unpaired_subjects?: number;
  project_property_findings?: number;
  project_property_same_page_conflicts?: number;
  project_property_identity_findings?: number;
  project_property_findings_inserted?: number;
  project_property_findings_refreshed?: number;
  project_property_refusal_counts?: Record<string, number>;
  [key: string]: unknown;
}

export interface MeasurementSubjectCoverage {
  measurement_subject_version?: string;
  authority?: string;
  subject_class_counts?: Record<string, number>;
  qualified_observations?: number;
  qualified_distinct_identities?: number;
  withheld_observations?: number;
  withheld_by_reason?: Record<string, number>;
  comparison_admitted_subjects?: number;
  comparison_authority?: string;
  note?: string;
}

export interface DimensionChainCoverage {
  version?: string;
  authority?: string;
  status?: string;
  pages_evaluated?: number;
  pages_applicable?: number;
  qualified_chains?: number;
  consistent_exact?: number;
  consistent_within_rounding?: number;
  arithmetic_disagreements?: number;
  raster_qualified_chains?: number;
  raster_qualified_segments?: number;
  checked_segment_readings?: number;
  refused_candidates?: Record<string, number>;
  excluded_readings?: Record<string, number>;
  explanation_is?: string;
}

/** EV-3D R-J7 coverage: what the chain-member check examined and skipped. */
export interface DimensionChainMemberCoverage {
  version?: string;
  authority?: string;
  status?: string;
  pages_evaluated?: number;
  pages_applicable?: number;
  qualified_chains?: number;
  signature_chains?: number;
  advisory_inquiries?: number;
  gated_out?: number;
  contradicted_members?: number;
  overall_not_corroborated_chains?: number;
  readings_included?: number;
  contradicted_readings?: number;
  gate_passing_contradicted?: number;
  members_skipped_by_gate?: number;
  members_without_usable_ends?: number;
  members_lost_millimetre_qualification?: number;
  chains_overall_not_corroborated?: number;
  refused_candidates?: Record<string, number>;
  excluded_readings?: Record<string, number>;
  explanation_is?: string;
}

export interface FoundationPadCoverage {
  version?: string;
  authority?: string;
  status?: string;
  pages_evaluated?: number;
  pages_applicable?: number;
  type_definitions?: number;
  occurrences?: number;
  completed_checks?: number;
  consistent?: number;
  inconsistent?: number;
  refused_candidates?: Record<string, number>;
  explanation_is?: string;
}

export interface OpeningScheduleCoverage {
  version?: string;
  authority?: string;
  status?: string;
  pages_evaluated?: number;
  pages_applicable?: number;
  schedule_pages?: number;
  types_defined?: number;
  occurrences?: number;
  completed_checks?: number;
  consistent?: number;
  inconsistent?: number;
  excluded_pages?: number;
  drawing_series?: string[];
  refused_candidates?: Record<string, number>;
  explanation_is?: string;
}

export interface OpeningPropertyCoverage {
  version?: string;
  authority?: string;
  status?: string;
  pages_evaluated?: number;
  pages_applicable?: number;
  schedule_pages?: number;
  hole_pages?: number;
  observations?: number;
  completed_checks?: number;
  consistent?: number;
  inconsistent?: number;
  incompatible_basis_pairs?: number;
  refused_counts?: Record<string, number>;
  transformation_authority?: string;
  explanation_is?: string;
}

export interface AnalysisCoverage {
  coverage_version?: string;
  status?: string;
  overall_status?: string;
  task_complete?: boolean | null;
  pages_total?: number;
  pages_evaluated?: number;
  pass_status?: string | null;
  extraction?: Record<string, number>;
  ocr_required_pages?: number;
  ocr_completed_pages?: number;
  ocr_regions_total?: number;
  ocr_regions_completed?: number;
  ocr_regions_unread?: number;
  ocr_regions_inspected_no_text?: number;
  ocr_regions_no_text?: number;
  engineering_rules?: string;
  engineering_analysis_status?: string;
  native_dimension_comparison?: NativeComparisonCoverage;
  findings_total?: number | null;
  identity_coverage?: Record<string, number | string | null>;
  engineering_evidence?: Record<string, number>;
  ocr_engineering_evidence?: Record<string, number>;
  measurement_subject_coverage?: MeasurementSubjectCoverage;
  dimension_chain_coverage?: DimensionChainCoverage;
  dimension_chain_member_coverage?: DimensionChainMemberCoverage;
  foundation_pad_coverage?: FoundationPadCoverage;
  opening_schedule_coverage?: OpeningScheduleCoverage;
  opening_property_coverage?: OpeningPropertyCoverage;
  ocr_documentary_coverage?: Record<string, unknown>;
  ocr_documentary_qualification?: Record<string, unknown>;
  limitations?: string[];
  [key: string]: unknown;
}

export interface LocalVlmProjection {
  available: boolean;
  status: string;
  status_is?: string | null;
  report_key?: string | null;
  generated_at?: string | null;
  model?: Record<string, unknown> | null;
  coverage?: Record<string, number>;
  limitations?: Array<{ code?: string; detail?: string | null; task_key?: string }>;
  engineering_authority?: string;
  advisory_only?: boolean;
  engineering_admitted?: number;
  comparisons_created?: number;
  findings_created?: number;
  note_is?: string;
  note_en?: string | null;
}

export interface ReviewContract {
  contract: string;
  contract_version: string;
  evidence_contract_version: string;
  generated_at: string;
  run: RunInfo;
  visual_run_id: string | null;
  visual_run_ids: string[];
  comparison_run_ids: string[];
  /**
   * The AI/canonical visual materialization run, or null when the pass was
   * deterministic-only (no provider read).
   */
  v2_visual_run_id: string | null;
  /**
   * The persisted visual-run container that holds the comparison rows. This may
   * be a deterministic `v2_engineering_comparison` container and does not imply
   * that a provider was called.
   */
  comparison_materialization_run_id: string | null;
  /** Every container holding V2 comparison rows (a run may have more than one). */
  comparison_materialization_run_ids: string[];
  /**
   * True only when every comparison container is deterministic; null when no
   * V2 comparison rows exist.
   */
  comparison_materialization_deterministic: boolean | null;
  /** The subset of comparison containers known to be deterministic. */
  comparison_materialization_deterministic_run_ids: string[];
  analysis: Record<string, unknown>;
  viewer: Record<string, unknown>;
  findings: Finding[];
  finding_issue_groups?: FindingIssueGroup[];
  issue_grouping?: IssueGrouping;
  comparisons: ComparisonData;
  observations: ObservationSummary;
  questions: DurableQuestions;
  counts: {
    total: number;
    phase3: number;
    visual: number;
    comparisons: number;
    observations?: number;
    declared_questions?: number;
    provider_visual_findings?: number;
    ocr_assisted_findings?: number;
    by_review_status: Record<string, number>;
    by_severity: Record<string, number>;
    current?: number;
    stale?: number;
    confirmed_current?: number;
    verification_limited?: number;
    current_by_review_status?: Record<string, number>;
    distinct_issue_groups?: number;
    finding_occurrences?: number;
    distinct_issue_groups_by_class?: Record<string, number>;
  };
  /** Hash-based reconciliation of the registered source snapshot with disk. */
  source_freshness?: {
    version?: string;
    status?: string;
    current?: boolean;
    stale?: boolean;
    verification_limited?: boolean;
    source_root_available?: boolean;
    checked_files?: number;
    changed_files?: string[];
    missing_files?: string[];
    unreadable_files?: string[];
    unverifiable_files?: string[];
    affected_page_uids?: string[];
    limitations?: string[];
    entries?: Array<{
      rel_path?: string;
      status?: string;
      reason?: string | null;
      expected_sha256?: string | null;
      actual_sha256?: string | null;
    }>;
  };
  coverage: { available: boolean; passes?: CoveragePass[]; note?: string };
  /** Truthful read/identity/engineering coverage projection. */
  analysis_coverage?: AnalysisCoverage;
  /** The persisted V1 native type-level comparison report (CORE 3A additive). */
  native_dimension_comparison?: NativeComparisonCoverage | null;
  /** Bounded advisory local visual assistance (WP4A); never engineering truth. */
  local_vlm?: LocalVlmProjection;
  uncertainty: { available: boolean; passes?: unknown[] };
  inventory?: RunInventory;
  /** The run's explicit analysis mode and (for V2) its honest coverage. */
  analysis_mode?: AnalysisModeProjection;
  /** PHASE 3A read-only previous-run carry projection (informational only). */
  review_carry?: ReviewCarry | null;
  notes: string[];
  /** EV-15B-0: the language the in-place rendered text (coverage limitations) is in. */
  locale?: string;
  /** EV-15B-0: how many findings carry English text; drives the fallback notice. */
  english_text?: {
    catalog_version?: string;
    findings?: number;
    english_complete?: number;
    english_partial?: number;
    icelandic_only?: number;
  };
}

export interface AnalysisModeOpenQuestion {
  question_id?: string;
  origin?: string;
  status?: string;
  page_uid?: string | null;
  statement?: string;
}

/** One supported assistant question in the explicit engine contract. */
export interface AssistantIntent {
  id: string;
  /** In the language requested from `review-assistant-info` (Icelandic by default). */
  question: string;
  description: string;
  question_en?: string;
  description_en?: string;
}

export interface AssistantInfo {
  contract: string;
  version: string;
  language: string;
  /** EV-15B-4a: the language the published questions/descriptions were rendered in. */
  answer_language?: string;
  question_languages?: string[];
  capabilities?: {
    review_assistant?: boolean;
    grounded_retrieval?: boolean;
    model_required?: boolean;
    network_required?: boolean;
  };
  intents: AssistantIntent[];
  examples: AssistantIntent[];
  grounding: string;
}

/** One item returned by the grounded review assistant. */
export interface AssistantItem {
  kind: "finding" | "comparison" | "drawing" | "summary" | "coverage";
  finding_kind?: string;
  finding_id?: number;
  rule_id?: string | null;
  category?: string | null;
  severity?: string | null;
  review_status?: string;
  machine_stale?: boolean;
  title_is?: string;
  summary_is?: string;
  uncertainty_is?: string | null;
  /** EV-15B-4: finding text in the requested language (Icelandic when no English exists). */
  title?: string;
  summary?: string;
  uncertainty?: string | null;
  title_en?: string | null;
  summary_en?: string | null;
  uncertainty_en?: string | null;
  drawings?: string[];
  linked_drawings?: string[];
  comparison_id?: number;
  comparison_kind?: string | null;
  comparison_state?: string | null;
  outcome?: string | null;
  classification?: string | null;
  machine_stale_reason?: string | null;
  element_identifier?: string | null;
  property_name?: string | null;
  direction?: string | null;
  unit?: string | null;
  source_identifier?: string | null;
  target_identifier?: string | null;
  source_drawing?: string | null;
  target_drawing?: string | null;
  source_value?: string | null;
  target_value?: string | null;
  delta?: number | null;
  source_page_uid?: string | null;
  target_page_uid?: string | null;
  drawing_identifier?: string;
  finding_count?: number;
  unreviewed?: number;
  findings_current?: number;
  comparisons_current?: number;
  current?: number;
  equal?: number;
  different?: number;
  not_comparable?: number;
  unresolved?: number;
  incomplete?: number;
  unknown?: number;
  revision_change?: number;
  status?: string;
  coverage_status?: string;
  vlm_status?: string | null;
  engineering_complete?: boolean;
  engineering_gap_reasons?: string[];
  geometry_corroborated?: number;
  comparison_admitted?: number;
  ocr_geometry_corroborated?: number;
  ocr_comparison_admitted?: number;
  pages_evaluated?: number;
  pages_total?: number;
  ocr_annotations?: number;
  ocr_admitted?: number;
  open_questions?: number;
  native_status?: string | null;
  pairs_considered?: number;
  pairs_admitted?: number;
  pairs_refused?: number;
  refusal_counts?: Record<string, number>;
  required_pages?: number;
  completed_pages?: number;
  regions_total?: number;
  regions_completed?: number;
  annotations_total?: number;
  available?: boolean;
  engineering_admitted?: number;
  comparisons_created?: number;
  findings_created?: number;
  advisory_only?: boolean;
}

export interface AssistantEvidenceLink {
  kind: "finding" | "comparison";
  finding_kind?: string;
  finding_id?: number;
  title_is?: string;
  comparison_id?: number;
  element_identifier?: string | null;
  property_name?: string | null;
  source_page_uid?: string | null;
  target_page_uid?: string | null;
  /** True when the link is the record the user explicitly selected. */
  context_selected?: boolean;
}

/**
 * Optional selected-record reference for a contextual question.
 *
 * The reference is validated in the Rust command against the registered
 * project/run and again in the engine against the exact review contract. It is
 * never a free-form id that can select another project or run.
 */
export interface ReviewAssistantContext {
  kind: "finding" | "comparison";
  project_id: string;
  run_id: string;
  finding_kind?: string;
  finding_id?: number;
  comparison_id?: number;
}

/** One grounded answer. `data_layer` is the machine-readable retrieval result. */
export interface ReviewAssistantAnswer {
  contract: string;
  version: string;
  question: string;
  intent: string;
  supported: boolean;
  parameters: Record<string, unknown>;
  scope: {
    project_id: string | null;
    run_id: string;
    contract_version: string;
    generated_at: string;
  };
  context?: {
    version?: string;
    status?: "absent" | "resolved" | "rejected";
    reason?: string | null;
    kind?: "finding" | "comparison" | null;
    mode?: string | null;
    project_id?: string | null;
    run_id?: string | null;
    finding_kind?: string;
    finding_id?: number;
    comparison_id?: number;
  };
  status:
    | "answered"
    | "unsupported"
    | "clarification_required"
    | "not_found";
  /** Always Icelandic; the stored/reference rendering. */
  answer_is: string;
  warnings_is: string[];
  /**
   * EV-15B-4: the same answer in the language the question was asked for (equal to
   * `answer_is` for Icelandic). Absent on an answer from an older engine.
   */
  answer?: string;
  warnings?: string[];
  /** The language of `answer` / `warnings` ("is" | "en"). */
  locale?: string;
  items: AssistantItem[];
  evidence_links: AssistantEvidenceLink[];
  facts: Record<string, unknown>;
  data_layer: Record<string, unknown>;
  clarification?: {
    kind: string;
    candidates: string[];
    questions?: string[];
    /** English wording of `questions` (EV-15B-4d), index for index. */
    questions_en?: string[];
  };
}

export interface V1VisualProjection {
  /** `not_started` when no full visual pass exists; otherwise the derived state. */
  execution_status?: string | null;
  provider_state?: string | null;
  full_visual?: {
    available?: boolean | null;
    visual_run_id?: string | null;
    status?: string | null;
    provider?: string | null;
    model?: string | null;
    is_live?: boolean | null;
    tasks_total?: number;
    tasks_completed?: number;
    tasks_failed?: number;
    pages_total?: number;
    pages_full?: number;
    pages_failed?: number;
    pages_not_full?: number;
  } | null;
  provider_accounting?: {
    available?: boolean;
    configured?: boolean;
    attempted_external?: boolean;
    used_external?: boolean;
    external_provider_responses?: number;
    external_ok_responses?: number;
    external_parsed_ok_responses?: number;
    local_refused_provider_responses?: number;
    scripted_provider_responses?: number;
    http_status_counts?: Record<string, number>;
  } | null;
}

export interface AnalysisModeProjection {
  mode: string;
  recorded: boolean;
  pipeline_versions?: Record<string, string>;
  /**
   * V1 visual execution/provider accounting. `null` for a V2 run, whose durable
   * ledger remains the authority.
   */
  v1?: V1VisualProjection | null;
  v2?: {
    execution_status?: string | null;
    durable_status?: string | null;
    engineering_complete: boolean;
    partial_coverage: boolean;
    provider_live: boolean;
    live_requests: number;
    /** AI/canonical visual materialization run; null for a deterministic pass. */
    visual_run_id?: string | null;
    /** Deterministic/AI container that holds the persisted comparison rows. */
    comparison_run_id?: string | null;
    /** Every container holding V2 comparison rows. */
    comparison_run_ids?: string[];
    /** Provider-reported cost of the measured reads (all executed passes). */
    measured_cost_usd?: number | null;
    /** Conservative peak upper-bound cost over the same measured tokens. */
    estimated_cost_usd?: number | null;
    unresolved_mandatory: number;
    unresolved_advisory: number;
    task_states?: Record<string, number>;
    pending_tasks?: number;
    running_tasks?: number;
    failed_tasks?: number;
    failure_reason?: string | null;
    /**
     * The V2 pass's own comparison accounting. These are the comparison records
     * the V2 executor produced; a V2 row that restates a V1 claim is attached to
     * the canonical row as provenance and is not counted twice in the combined
     * current-comparison projection.
     */
    comparisons?: {
      comparison_version?: string;
      inserted?: number;
      deduplicated?: number;
      summary?: {
        records?: number;
        pairs?: number;
        by_outcome?: Record<string, number>;
        by_state?: Record<string, number>;
        pairs_compared?: number;
        pairs_refused?: number;
        pairs_unexamined?: number;
        pairs_attempted?: number;
      };
    } | null;
    open_questions: AnalysisModeOpenQuestion[];
    /**
     * DEV-only offline provider fixture provenance (`null` when no fixture was
     * used). A synthetic-fixture finding is never a live-model finding.
     */
    provider_fixture?: { kind?: string; fixture_version?: string } | null;
  } | null;
}

export interface EngineRunSummary {
  run_id: string;
  status: string;
  source_root: string;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  total_files: number;
  total_pages: number;
  notes: string | null;
  page_states: Record<string, number>;
  counts: {
    total: number;
    phase3: number;
    visual: number;
    by_review_status: Record<string, number>;
    by_severity: Record<string, number>;
  };
}

export interface EngineRunsResponse {
  data_dir: string;
  db_path: string;
  db_exists: boolean;
  runs: EngineRunSummary[];
}

/**
 * Result of a permanent project-data deletion (Phase 10).
 *
 * `warnings` is non-empty when the operation completed with a caveat (for
 * example the directory was already gone); it is never a disguised success.
 */
export interface DeletionResult {
  project_id?: string;
  directory_name?: string;
  registration_removed?: boolean;
  data_dir?: string;
  data_dir_existed?: boolean;
  deleted?: boolean;
  files_removed: number;
  bytes_removed: number;
  source_preserved?: boolean;
  warnings: string[];
}

/** One directory found under the engine data root by the orphan scan. */
export interface OrphanCandidate {
  directory_name: string;
  project_id: string | null;
  recoverable_name: string | null;
  run_ids: string[];
  source_root: string | null;
  status: "orphaned" | "ambiguous" | "unsafe" | string;
  reason_is: string;
  deletable: boolean;
  files: number;
  bytes: number;
  db_present: boolean;
}

export interface OrphanScan {
  engine_data_root: string;
  candidates: OrphanCandidate[];
}

export interface ResolvedFile {
  status: "resolved" | "relinked" | "missing" | "mismatch" | "rejected" | string;
  rel_path: string;
  abs_path: string | null;
  sha256: string | null;
  expected_sha256: string | null;
  project_root: string | null;
  size_bytes: number | null;
  detail: string;
  ok: boolean;
}

export interface RunStatus {
  run_id: string;
  status: string;
  source_root: string;
  total_files: number;
  total_pages: number;
  page_states: Record<string, number>;
  file_states: Record<string, number>;
  spans: number;
  reused_pages: number;
  errors: number;
  counts?: EngineRunSummary["counts"];
  reconciliation?: InputReconciliation;
  inventory?: RunInventory;
  [key: string]: unknown;
}

/** Options for the professional PDF review report (Phase 5D). */
export interface ReportRequest {
  scope?: "confirmed" | "reviewed" | "reviewed_incl_stale" | "all" | string;
  include_confirmed?: boolean | null;
  include_investigation?: boolean | null;
  include_unreviewed?: boolean | null;
  include_rejected?: boolean | null;
  include_stale?: boolean | null;
  include_history?: boolean;
  include_evidence?: boolean;
  include_approximate_evidence?: boolean;
  report_revision?: string;
  generated_by?: string;
  company?: string;
  /** Presentation template: "default" (neutral) or "verkis" (branded). */
  template?: "default" | "verkis" | string;
  /** Reporting experience: "management" (concise) or "detailed" (full appendix). */
  report_kind?: "management" | "detailed" | string;
}

/** Result of a report export. `saved` is false when the user cancelled. */
export interface ReportResult {
  saved: boolean;
  output_path?: string;
  page_count?: number;
  included_findings?: number;
  excluded_findings?: number;
  evidence_images?: number;
  evidence_unavailable?: number;
  sha256?: string;
  size_bytes?: number;
  generated_at?: string;
  buckets?: Record<string, number>;
  warnings?: string[];
  report_type?: string;
  report_version?: string;
  report_kind?: string;
}

// --- V2 development runtime (Phase 7, DEV-only) ---
export interface V2DevOpenQuestion {
  question_id: string;
  origin: string;
  status: string;
  page_uid?: string | null;
  statement?: string;
}

export interface V2DevCoverageScope {
  scope_key?: string;
  completeness?: string;
  [key: string]: unknown;
}

export interface V2DevRoundReport {
  run_id: string;
  execution_status: string;
  engineering_complete: boolean;
  partial_coverage: boolean;
  necessary_follow_ups: number;
  unnecessary_follow_ups: number;
  provider_requests: number;
  provider_outcomes: Record<string, number>;
  open_questions: V2DevOpenQuestion[];
  coverage: V2DevCoverageScope[];
  findings: unknown[];
  content_fingerprint: string;
  durable_counts?: Record<string, number>;
  suspended?: boolean;
  [key: string]: unknown;
}

export interface V2DevRunResult extends V2DevRoundReport {
  rounds?: V2DevRoundReport[];
  round_count?: number;
}

export interface V2DevStatus {
  available: boolean;
  run_id?: string;
  status?: string;
  counts?: Record<string, number>;
  content_fingerprint?: string;
  [key: string]: unknown;
}

// --- Live V2 engineering analysis consent (DEV-only, content-bound) ---
export interface V2LiveScope {
  overview: boolean;
  localized_crops: boolean;
  crop_expansion: boolean;
}

export interface V2LiveAuthorizationRecordView {
  authorization_id: string;
  source_fingerprint: string;
  scope: V2LiveScope;
  /** `null` = no arbitrary project spending cap (run to the natural end). */
  max_requests: number | null;
  authorized_at: string;
  source_identity_count: number;
  /** The engine data directory the consent binds (the DEV trial root). */
  data_root?: string;
}

export interface V2LiveAuthorizationInfo {
  state: "required" | "authorized" | "stale";
  authorization: V2LiveAuthorizationRecordView | null;
}/** G5A in-app technical-drafter qualification (separate from finding review). */
export interface QualificationCapability {
  available: boolean;
  distribution: string;
  /** True only for the separately identified PILOT technical-drafter build. */
  pilot?: boolean;
  synthetic_test: boolean;
  attribution: "self_declared";
  reason_is: string | null;
  note_is?: string;
}

export interface QualificationReviewer {
  role: string;
  label: string;
  session: string | null;
  /** Present only in the runtime package hint, not in exported summaries. */
  os_identity?: string;
}

export interface QualificationObserved {
  decision_seconds: number;
  source_lookup_seconds: number;
  timing_basis: "application_observed" | "self_reported" | "mixed";
}

export interface QualificationDecisionSummary {
  record_id: string;
  task_id: string;
  decision: string;
  recorded_at: string;
  run_id: string;
  reviewer: QualificationReviewer;
  attribution: "self_declared";
  record_class: "human_qualification" | "synthetic_test";
  supersedes: string | null;
  observed: QualificationObserved | null;
  assistance_quality: string | null;
  engineering_interpretation_sha256: string | null;
  rationale_sha256: string | null;
  missing_evidence_present: boolean | null;
  feature_request_count: number | null;
}

export interface QualificationDraftSummary {
  record_id: string;
  task_id: string;
  recorded_at: string;
  run_id: string;
  reviewer: QualificationReviewer;
  attribution: "self_declared";
  record_class: "human_qualification" | "synthetic_test";
  draft_kind?: "decision" | "trial";
  decision: string | null;
  has_interpretation: boolean;
  has_rationale: boolean;
  has_missing_evidence: boolean;
  feature_request_count: number;
}

export interface QualificationTaskStatus {
  state: "pending" | "draft" | "completed" | "synthetic";
  completed: boolean;
  synthetic?: boolean;
  decision: QualificationDecisionSummary | null;
  draft: QualificationDraftSummary | null;
  carried_forward: boolean;
  draft_form?: Record<string, unknown> | null;
}

export interface QualificationEvidenceSide {
  sheet: string | null;
  page_index: number | null;
  view_heading: string | null;
  evidence_side: EvidenceSide | null;
}

export interface QualificationTask {
  task_id: string;
  origin_case_id: string;
  kind: string;
  title_is: string;
  question_is: string;
  review_intent: string;
  run_id: string;
  source: QualificationEvidenceSide;
  target: QualificationEvidenceSide;
  missing_evidence: string[];
  evidence_status: "available" | "unavailable";
  evidence_reason_is: string | null;
  engine_provenance_sha256: string;
  package_sha256: string;
  source_set_sha256: string;
  can_save: boolean;
  status: QualificationTaskStatus;
}

export interface QualificationTrial {
  task_id: string;
  origin_case_id: string;
  pair: string;
  mode: "manual" | "assisted";
  order: number;
  manual_first: boolean;
  question_is: string;
  source: Record<string, unknown>;
  target: Record<string, unknown>;
  status: {
    state: "pending" | "draft" | "completed" | "synthetic";
    completed: boolean;
    synthetic?: boolean;
    measurement: Record<string, unknown> | null;
    draft: QualificationDraftSummary | null;
    draft_form?: Record<string, unknown> | null;
  };
}

export interface QualificationProgress {
  tasks_total: number;
  completed: number;
  synthetic_completed?: number;
  drafts: number;
  pending: number;
  by_task: Record<string, QualificationTaskStatus>;
}

export interface QualificationPackage {
  available: boolean;
  run_id: string;
  run_status: string | null;
  source_set: { pages: number; combined_source_sha256: string };
  package_sha256: string;
  source_set_sha256: string;
  engine_versions: Record<string, string>;
  package_engine_versions: Record<string, string>;
  version_mismatches: Record<string, { package: string | null; engine: string | null }>;
  reasons: string[];
  tasks: QualificationTask[];
  trials: QualificationTrial[];
  status: QualificationProgress;
  trial_status: QualificationProgress;
  reviewer_identity_hint: string;
  attribution: "self_declared";
  evidence_gate: string;
}

export interface QualificationInterpretation {
  task_id: string;
  title_is: string;
  disclaimer_is: string;
  engine_interpretation: Record<string, unknown>;
}

export interface QualificationSaveResult {
  written: boolean;
  unchanged?: boolean;
  record_id: string;
  task_id: string;
  record_class: "human_qualification" | "synthetic_test";
  attribution: "self_declared";
  decision?: string;
  mode?: string;
  supersedes?: string | null;
  draft_kind?: "decision" | "trial";
  completed?: boolean;
}

export interface QualificationExportResult {
  summary: Record<string, unknown>;
  out_path: string;
  out_dir: string;
}
