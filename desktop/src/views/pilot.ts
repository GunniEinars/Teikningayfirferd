/**
 * G5A in-app technical-drafter qualification.
 *
 * This view is intentionally separate from the ordinary Results/review
 * workspace. It presents the six neutral G5 questions and the six planned
 * manual/assisted measurements. A reviewer can inspect the recorded source and
 * target PDF evidence, save partial progress, record a decision, correct an
 * earlier decision with a supersession reason, and export a sanitized
 * completed/pending summary.
 *
 * The engine interpretation is never fetched or rendered until the reviewer
 * explicitly presses "Sýna túlkun kerfisins". The neutral question, evidence
 * anchors and the reviewer's own interpretation are always shown first.
 */

import { api, errorMessage } from "../api";
import { clear, h, icon } from "../dom";
import { t } from "../i18n.ts";
import { getLang } from "../lang.ts";
import { on, selectedProject, state, toast } from "../state";
import { badge, emptyState, openModal, runStatusBadge } from "../components/ui";
import { PdfPane } from "../pdf/viewer";
import type {
  QualificationCapability,
  QualificationExportResult,
  QualificationInterpretation,
  QualificationPackage,
  QualificationTask,
  QualificationTrial,
} from "../types";

type DecisionValue = "valid" | "invalid" | "cannot_determine";
type CorrectnessValue = "correct" | "incorrect" | "cannot_determine";

interface DecisionForm {
  decision: DecisionValue | "";
  interpretation: string;
  rationale: string;
  missingEvidence: string;
  featureFeedback: string;
  assistance: string;
  confidence: number;
  sourceLookupSeconds: number;
  correctionReason: string;
}

interface TrialForm {
  taskSecondsSelfReported: number;
  sourceLookupSeconds: number;
  navigationSteps: number;
  decision: DecisionValue | "";
  correctness: CorrectnessValue | "";
  taskSupported: "yes" | "no" | "";
  engineAssertions: number;
  incorrectAssertions: number;
  usefulHighlights: number;
  manualCorrections: number;
  notes: string;
  acknowledged: boolean;
  correctionReason: string;
}

interface TaskUi {
  openedAt: number;
  timerStartedAt: number | null;
  timerSeconds: number;
  interpretation: QualificationInterpretation | null;
  interpretationOpen: boolean;
  interpretationLoading: boolean;
  correcting: boolean;
  saving: boolean;
  draftSaving: boolean;
}

interface TrialUi {
  startedAt: number | null;
  startedAtIso: string | null;
  completedAtIso: string | null;
  elapsed: number;
  saving: boolean;
  draftSaving: boolean;
  correcting: boolean;
}

interface ViewContext {
  root: HTMLElement;
  capability: QualificationCapability | null;
  pkg: QualificationPackage | null;
  error: string | null;
  loading: boolean;
  reviewerRole: string;
  reviewerLabel: string;
  reviewerSession: string;
  taskUi: Map<string, TaskUi>;
  forms: Map<string, DecisionForm>;
  trialUi: Map<string, TrialUi>;
  trialForms: Map<string, TrialForm>;
  loadToken: number;
}

const REVIEWER_STORAGE = "bim.qualification.reviewer.v1";

function loadReviewer(): { role: string; label: string; session: string } {
  try {
    const raw = localStorage.getItem(REVIEWER_STORAGE);
    if (raw) {
      const parsed = JSON.parse(raw) as Record<string, unknown>;
      return {
        role: String(parsed.role ?? ""),
        label: String(parsed.label ?? ""),
        session: String(parsed.session ?? ""),
      };
    }
  } catch {
    // A corrupt local preference must never block the pilot.
  }
  return { role: "", label: "", session: "" };
}

function saveReviewer(ctx: ViewContext): void {
  try {
    localStorage.setItem(
      REVIEWER_STORAGE,
      JSON.stringify({
        role: ctx.reviewerRole,
        label: ctx.reviewerLabel,
        session: ctx.reviewerSession,
      }),
    );
  } catch {
    // Persisting the convenience value is optional.
  }
}

function defaultDecisionForm(_taskId: string, draft?: Record<string, unknown> | null): DecisionForm {
  const form: DecisionForm = {
    decision: "",
    interpretation: "",
    rationale: "",
    missingEvidence: "",
    featureFeedback: "",
    assistance: "not_observed",
    confidence: 3,
    sourceLookupSeconds: 0,
    correctionReason: "",
  };
  if (draft && typeof draft === "object") {
    form.decision = (draft["decision"] as DecisionValue) || "";
    form.interpretation = String(draft["engineering_interpretation_is"] ?? "");
    form.rationale = String(draft["rationale_is"] ?? "");
    form.missingEvidence = String(draft["missing_evidence_observed"] ?? "");
    const requests = draft["feature_requests"];
    form.featureFeedback = Array.isArray(requests) ? requests.join("\n") : "";
    form.assistance = String(draft["assistance_quality"] ?? "not_observed");
    const confidence = Number(draft["reviewer_confidence"]);
    form.confidence = Number.isFinite(confidence) && confidence >= 1 && confidence <= 5
      ? confidence
      : 3;
  }
  return form;
}

function defaultTrialForm(draft?: Record<string, unknown> | null): TrialForm {
  const form: TrialForm = {
    taskSecondsSelfReported: 0,
    sourceLookupSeconds: 0,
    navigationSteps: 0,
    decision: "",
    correctness: "",
    taskSupported: "",
    engineAssertions: 0,
    incorrectAssertions: 0,
    usefulHighlights: 0,
    manualCorrections: 0,
    notes: "",
    acknowledged: false,
    correctionReason: "",
  };
  if (draft && typeof draft === "object") {
    form.taskSecondsSelfReported = Number(draft["task_seconds_self_reported"] ?? 0) || 0;
    form.sourceLookupSeconds = Number(draft["source_lookup_seconds"] ?? 0) || 0;
    form.navigationSteps = Number(draft["navigation_steps"] ?? 0) || 0;
    form.decision = (draft["decision"] as DecisionValue) || "";
    form.correctness = (draft["correctness_judgment"] as CorrectnessValue) || "";
    const supported = draft["task_supported"];
    form.taskSupported = supported === true ? "yes" : supported === false ? "no" : "";
    form.engineAssertions = Number(draft["engine_assertions_seen"] ?? 0) || 0;
    form.incorrectAssertions =
      Number(draft["incorrect_or_misleading_assertions"] ?? 0) || 0;
    form.usefulHighlights = Number(draft["useful_evidence_highlighted"] ?? 0) || 0;
    form.manualCorrections = Number(draft["manual_corrections"] ?? 0) || 0;
    form.notes = String(draft["notes"] ?? "");
  }
  return form;
}


function trialFormFromMeasurement(measurement: Record<string, unknown>): TrialForm {
  const form = defaultTrialForm();
  form.taskSecondsSelfReported = Number(measurement["task_seconds"] ?? 0) || 0;
  form.sourceLookupSeconds = Number(measurement["source_lookup_seconds"] ?? 0) || 0;
  form.navigationSteps = Number(measurement["navigation_steps"] ?? 0) || 0;
  form.decision = (measurement["decision"] as DecisionValue) || "";
  form.correctness = (measurement["correctness_judgment"] as CorrectnessValue) || "";
  const supported = measurement["task_supported"];
  form.taskSupported = supported === true ? "yes" : supported === false ? "no" : "";
  form.engineAssertions = Number(measurement["engine_assertions_seen"] ?? 0) || 0;
  form.incorrectAssertions =
    Number(measurement["incorrect_or_misleading_assertions"] ?? 0) || 0;
  form.usefulHighlights = Number(measurement["useful_evidence_highlighted"] ?? 0) || 0;
  form.manualCorrections = Number(measurement["manual_corrections"] ?? 0) || 0;
  form.acknowledged = false;
  return form;
}

function taskUi(ctx: ViewContext, taskId: string): TaskUi {
  let ui = ctx.taskUi.get(taskId);
  if (!ui) {
    ui = {
      openedAt: performance.now(),
      timerStartedAt: null,
      timerSeconds: 0,
      interpretation: null,
      interpretationOpen: false,
      interpretationLoading: false,
      correcting: false,
      saving: false,
      draftSaving: false,
    };
    ctx.taskUi.set(taskId, ui);
  }
  return ui;
}

function trialUi(ctx: ViewContext, taskId: string): TrialUi {
  let ui = ctx.trialUi.get(taskId);
  if (!ui) {
    ui = {
      startedAt: null,
      startedAtIso: null,
      completedAtIso: null,
      elapsed: 0,
      saving: false,
      draftSaving: false,
      correcting: false,
    };
    ctx.trialUi.set(taskId, ui);
  }
  return ui;
}

function ensureForms(ctx: ViewContext): void {
  if (!ctx.pkg) return;
  for (const task of ctx.pkg.tasks) {
    if (!ctx.forms.has(task.task_id)) {
      ctx.forms.set(
        task.task_id,
        defaultDecisionForm(
          task.task_id,
          task.status?.decision ? null : task.status?.draft_form ?? null,
        ),
      );
    }
  }
  for (const trial of ctx.pkg.trials) {
    if (!ctx.trialForms.has(trial.task_id)) {
      ctx.trialForms.set(
        trial.task_id,
        trial.status?.measurement
          ? trialFormFromMeasurement(trial.status.measurement)
          : defaultTrialForm(trial.status?.draft_form ?? null),
      );
    }
  }
}

function currentReviewer(ctx: ViewContext): {
  role: string;
  label: string;
  session: string;
} {
  return {
    role: ctx.reviewerRole.trim(),
    label: ctx.reviewerLabel.trim(),
    session: ctx.reviewerSession.trim(),
  };
}

function provenancePayload(ctx: ViewContext, task: QualificationTask): Record<string, unknown> {
  return {
    run_id: ctx.pkg?.run_id ?? task.run_id,
    source_set_sha256: task.source_set_sha256,
    package_sha256: task.package_sha256,
    engine_provenance_sha256: task.engine_provenance_sha256,
  };
}

function reviewerPayload(ctx: ViewContext): Record<string, unknown> {
  const reviewer = currentReviewer(ctx);
  return {
    reviewer_role: reviewer.role,
    reviewer_label: reviewer.label,
    reviewer_session: reviewer.session || null,
  };
}

function requireReviewer(ctx: ViewContext): boolean {
  const reviewer = currentReviewer(ctx);
  if (!reviewer.role || !reviewer.label) {
    toast(t("pilot.reviewerRequired"), "error");
    return false;
  }
  return true;
}


const INTERPRETATION_LABELS: Record<string, string> = {
  scope: "Umfang",
  element_identifier: "Auðkenni einingar",
  property_name: "Eiginleiki",
  direction: "Stefna",
  source_value: "Upprunagildi",
  target_value: "Markgildi",
  source_unit: "Eining uppruna",
  target_unit: "Eining marks",
  source_scale: "Kvarði uppruna",
  target_scale: "Kvarði marks",
  comparison_state: "Staða samanburðar",
  provenance_class: "Uppruni gagna",
  evidence_authority: "Heimild gagna",
  correspondence_basis: "Grundvöllur samsvörunar",
  type_level_not_physical_instance: "Gerðarstig, ekki líkamleg eining",
  comparison_record_written: "Samanburður vistaður",
  finding_written: "Athugasemd skráð",
  printed_marker_label: "Prentað merki",
  page_resolution_status: "Staða blaðs",
  target_view_status: "Staða marksýnar",
  relationship_status: "Staða sambands",
  relationship_basis: "Grundvöllur sambands",
  revision_relationship: "Tengsl útgáfa",
  revision_difference_accepted: "Mismunur útgáfa samþykktur",
  source_revision: "Útgáfa uppruna",
  target_revision: "Útgáfa marks",
  reciprocal_page_reference: "Gagnkvæm blaðtilvísun",
  comparison_status: "Staða samanburðar",
  comparison_admitted: "Samanburður heimilaður",
  subject_link_status: "Staða einingartengingar",
  native_subject_status: "Staða innbyggðrar einingar",
  stage_f_status: "Staða stigs F",
  stage_e_subject: "Stig-E eining",
  cross_view_status: "Staða millisýnar",
  cross_view_comparison_admitted: "Millisýnar-samanburður heimilaður",
  cross_view_reason: "Ástæða millisýnar (vélræn)",
  identity_scope: "Umfang auðkennis",
  type_label: "Tegundartákn",
  value_independent: "Óháð mældu gildi",
};

const INTERPRETATION_VALUES: Record<string, Record<string, string>> = {
  scope: { type_level: "Gerðarstig", navigation: "Leiðsögn" },
  comparison_state: {
    comparable_equal: "Gildi samsvara",
    comparable_different: "Mögulegur munur",
    not_comparable: "Ekki sambærilegt",
    insufficient_evidence: "Sönnun ekki næg",
    conflicting_source_observations: "Misræmi í upprunagögnum",
    incomplete_or_failed: "Ófullnægjandi eða mistókst",
  },
  relationship_status: {
    admitted: "Viðurkennt",
    unresolved: "Óleyst",
    refused: "Hafnað",
    ambiguous: "Óljóst",
  },
  target_view_status: {
    resolved_unique: "Eitt mark",
    unresolved: "Óleyst",
    ambiguous: "Óljóst",
  },
  page_resolution_status: {
    resolved_unique: "Eitt markblað",
    unresolved: "Óleyst",
    ambiguous: "Óljóst",
  },
  provenance_class: {
    deterministic_native_advisory: "Innbyggð gögn, leiðbeinandi",
  },
  evidence_authority: {
    native_mark_association_candidate: "Innbyggð merking, frambjóðandi",
  },
  correspondence_basis: {
    "printed_element_mark+dimension_line_association":
      "Prentað einingarmerki og málsmerking",
    "member_profile_designation+dimension_line_association":
      "Prófíltákn og málsmerking",
    printed_callout_and_unique_target_view_label_cross_drawing_revision_difference:
      "Prentað kall og ótvíræð marksýn; mismunandi útgáfur",
  },
  relationship_basis: {
    printed_callout_and_unique_target_view_label_cross_drawing_revision_difference:
      "Prentað kall, ótvíræð marksýn og mismunandi útgáfur",
    shared_section_reference_context: "Sameiginlegt deili-/sniðsammhengi",
    no_printed_view_label_match: "Engin prentuð sýnarheiti passa",
  },
  comparison_status: {
    not_attempted: "Ekki reynt",
    admitted: "Heimilað",
    refused: "Hafnað",
    withheld: "Haldið eftir",
  },
  direction: { horizontal: "Lárétt", vertical: "Lóðrétt" },
  property_name: {
    marked_element_extent: "Mál merktrar einingar",
    member_transverse_extent: "Þverskurðarmál",
    cross_section_width: "Þverskurðarbreidd",
    component_extent_along_annotation_axis: "Lengd einingar eftir málás",
    view_overall_extent: "Heildarstærð sýnar",
  },
  identity_scope: {
    type_level: "Gerðarstig",
    type_level_member_profile: "Gerðarstig (prófíll)",
    view_component_designation: "Einingartákn innan sýnar",
  },
  cross_view_status: {
    withheld_no_validated_view_relationship:
      "Haldið eftir: ekkert staðfest sýnarsamband",
    admitted: "Viðurkennt",
    refused: "Hafnað",
  },
  revision_relationship: {
    different_drawings: "Mismunandi teikningar",
    same_printed_base: "Sama prentaða grunnauðkenni",
    unknown: "Óþekkt",
  },
  subject_link_status: {
    no_source_grounded_subject: "Engin staðfest eining í uppruna",
    localized_component: "Staðfest eining",
    localized_region: "Staðfest svæði",
  },
  native_subject_status: {
    insufficient_evidence: "Sönnun ekki næg",
    reference_resolved: "Tilvísun leyst",
  },
};

function interpretationLabel(key: string): string {
  return INTERPRETATION_LABELS[key] ?? key;
}

function interpretationValue(key: string, value: unknown): string {
  if (typeof value === "string") {
    const mapped = INTERPRETATION_VALUES[key]?.[value];
    if (mapped) return mapped;
    if (key === "element_identifier" && value.startsWith("TYPELEVEL:")) {
      return `Gerðarstig: ${value.slice("TYPELEVEL:".length)}`;
    }
  }
  return formatValue(value);
}

function formatValue(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "boolean") return value ? t("pilot.yes") : t("pilot.no");
  if (Array.isArray(value)) return value.map((item) => formatValue(item)).join(", ");
  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    if (entries.length === 0) return "—";
    return entries.map(([key, item]) => `${key}: ${formatValue(item)}`).join("; ");
  }
  return String(value);
}

function formatTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString(getLang() === "en" ? "en-GB" : "is-IS");
  } catch {
    return iso;
  }
}

function statusBadge(status: string): HTMLElement {
  if (status === "completed") return badge(t("pilot.completed"), "status-accepted");
  if (status === "synthetic") return badge(t("pilot.synthetic"), "status-open");
  if (status === "draft") return badge(t("pilot.drafts"), "status-open");
  return badge(t("pilot.pending"), "status-unreviewed");
}

function evidenceBadge(task: QualificationTask): HTMLElement {
  if (task.evidence_status === "available") {
    return badge(t("pilot.evidenceAvailable"), "status-accepted");
  }
  return badge(t("pilot.evidenceUnavailableBadge"), "status-rejected");
}

function textArea(
  value: string,
  placeholder: string,
  rows = 3,
  onInput?: (value: string) => void,
): HTMLTextAreaElement {
  void value;
  return h("textarea", {
    class: "input",
    attrs: { rows: String(rows), placeholder, "aria-label": placeholder },
    on: {
      input: (event) => onInput?.((event.target as HTMLTextAreaElement).value),
    },
  }) as HTMLTextAreaElement;
}

function numberInput(
  value: number,
  label: string,
  onInput?: (value: number) => void,
  step = "1",
  min = "0",
): HTMLInputElement {
  return h("input", {
    class: "input",
    attrs: {
      type: "number",
      value: String(value),
      step,
      min,
      "aria-label": label,
    },
    on: {
      input: (event) => {
        const parsed = Number((event.target as HTMLInputElement).value);
        onInput?.(Number.isFinite(parsed) ? parsed : 0);
      },
    },
  }) as HTMLInputElement;
}

function select(
  value: string,
  options: Array<{ value: string; label: string }>,
  label: string,
  onChange?: (value: string) => void,
): HTMLSelectElement {
  const node = h(
    "select",
    {
      class: "select",
      attrs: { "aria-label": label },
      on: { change: (event) => onChange?.((event.target as HTMLSelectElement).value) },
    },
    ...options.map((option) =>
      h("option", {
        text: option.label,
        attrs: { value: option.value, selected: option.value === value },
      }),
    ),
  ) as HTMLSelectElement;
  node.value = value;
  return node;
}

function field(label: string, control: HTMLElement, help?: string): HTMLElement {
  return h(
    "div",
    { class: "field" },
    h("label", { text: label }),
    control,
    help ? h("div", { class: "help", text: help }) : null,
  );
}

function openEvidence(task: QualificationTask): void {
  const project = selectedProject();
  if (!project) {
    toast(t("pilot.noProject"), "error");
    return;
  }
  const panes: PdfPane[] = [];
  const grid = h("div", { class: "comparison-detail-grid" });
  const source = task.source.evidence_side;
  const target = task.target.evidence_side;
  if (source) {
    const pane = new PdfPane({
      title: `${t("pilot.source")}: ${task.source.sheet ?? ""}`,
      role: "source",
    });
    panes.push(pane);
    grid.appendChild(pane.el);
    pane.setEvidence([source], 0);
    void pane.load(project.id, source.pdf.rel_path ?? "").then(() => pane.focusEvidence());
  }
  if (target) {
    const pane = new PdfPane({
      title: `${t("pilot.target")}: ${task.target.sheet ?? ""}`,
      role: "target",
    });
    panes.push(pane);
    grid.appendChild(pane.el);
    pane.setEvidence([target], 0);
    void pane.load(project.id, target.pdf.rel_path ?? "").then(() => pane.focusEvidence());
  }
  const body = h(
    "div",
    { class: "stack" },
    h("div", { class: "callout info" }, icon("alert", 16), h("span", { text: t("pilot.evidenceNote") })),
    grid,
  );
  openModal({
    title: t("pilot.evidenceTitle", { id: task.task_id }),
    body,
    wide: true,
    onClose: () => {
      for (const pane of panes) pane.destroy();
    },
  });
}

function renderInterpretation(ctx: ViewContext, task: QualificationTask, ui: TaskUi): HTMLElement {
  const host = h("div", { class: "stack" });
  if (!ui.interpretationOpen) {
    host.appendChild(
      h(
        "button",
        {
          class: "btn",
          text: t("pilot.showInterpretation"),
          on: { click: () => void revealInterpretation(ctx, task, ui) },
        },
        icon("info", 15),
      ),
    );
    return host;
  }
  if (ui.interpretationLoading) {
    host.appendChild(h("div", { class: "hint", text: t("pilot.interpretationLoading") }));
    return host;
  }
  if (!ui.interpretation) {
    host.appendChild(
      h("div", { class: "callout danger" }, icon("alert", 16), h("span", { text: t("pilot.interpretationFailed") })),
    );
    return host;
  }
  host.appendChild(
    h("div", { class: "callout warning" }, icon("alert", 16), h("span", { text: t("pilot.interpretationWarning") })),
  );
  const rows = h("div", { class: "kv" });
  for (const [key, value] of Object.entries(ui.interpretation.engine_interpretation)) {
    rows.appendChild(h("span", { class: "k", text: interpretationLabel(key) }));
    if (value !== null && typeof value === "object" && !Array.isArray(value)) {
      const nested = h("div", { class: "kv" });
      for (const [nestedKey, nestedValue] of Object.entries(value as Record<string, unknown>)) {
        nested.appendChild(h("span", { class: "k", text: interpretationLabel(nestedKey) }));
        nested.appendChild(h("span", { class: "v", text: interpretationValue(nestedKey, nestedValue) }));
      }
      rows.appendChild(
        h("span", { class: "v" },
          h("details", { class: "pilot-details" },
            h("summary", { text: t("pilot.showTechnicalDetail") }),
            nested,
          ),
        ),
      );
    } else {
      rows.appendChild(h("span", { class: "v", text: interpretationValue(key, value) }));
    }
  }
  host.appendChild(rows);
  host.appendChild(
    h(
      "button",
      {
        class: "btn ghost",
        text: t("pilot.hideInterpretation"),
        on: { click: () => {
          ui.interpretationOpen = false;
          render(ctx);
        } },
      },
      icon("close", 14),
    ),
  );
  return host;
}

async function revealInterpretation(
  ctx: ViewContext,
  task: QualificationTask,
  ui: TaskUi,
): Promise<void> {
  const project = selectedProject();
  if (!project) return;
  ui.interpretationOpen = true;
  ui.interpretationLoading = true;
  render(ctx);
  try {
    ui.interpretation = await api.qualificationInterpretation(project.id, task.task_id);
  } catch (error) {
    ui.interpretation = null;
    toast(errorMessage(error), "error");
  } finally {
    ui.interpretationLoading = false;
    render(ctx);
  }
}

function renderDecisionForm(
  ctx: ViewContext,
  task: QualificationTask,
  ui: TaskUi,
): HTMLElement {
  const form = ctx.forms.get(task.task_id) ?? defaultDecisionForm(task.task_id);
  const existed = Boolean(task.status?.decision);
  const host = h("div", { class: "stack" });
  if (existed && !ui.correcting) {
    host.appendChild(
      h("div", { class: "hint", text: t("pilot.decisionAlreadyRecorded") }),
    );
    host.appendChild(
      h(
        "button",
        {
          class: "btn",
          text: t("pilot.correctDecision"),
          on: { click: () => {
            ui.correcting = true;
            form.correctionReason = "";
            render(ctx);
          } },
        },
        icon("review", 14),
      ),
    );
    return host;
  }
  host.appendChild(
    h(
      "div",
      { class: "field" },
      h("label", { text: t("pilot.decision") }),
      h(
        "div",
        { class: "pilot-choice-row" },
        ...([
          ["valid", t("pilot.valid")],
          ["invalid", t("pilot.invalid")],
          ["cannot_determine", t("pilot.cannotDetermine")],
        ] as Array<[DecisionValue, string]>).map(([value, label]) =>
          h(
            "button",
            {
              class: `btn ${form.decision === value ? "primary" : ""}`,
              text: label,
              on: {
                click: () => {
                  form.decision = value;
                  render(ctx);
                },
              },
            },
          ),
        ),
      ),
    ),
  );
  if (existed && ui.correcting) {
    host.appendChild(
      field(
        t("pilot.correctionReason"),
        (() => {
          const input = textArea(form.correctionReason, t("pilot.correctionReason"), 2, (value) => {
            form.correctionReason = value;
          });
          input.value = form.correctionReason;
          return input;
        })(),
        t("pilot.correctionHelp"),
      ),
    );
  }
  host.appendChild(
    field(
      t("pilot.engineeringInterpretation"),
      (() => {
        const input = textArea(form.interpretation, t("pilot.engineeringInterpretation"), 4, (value) => {
          form.interpretation = value;
        });
        input.value = form.interpretation;
        return input;
      })(),
      t("pilot.engineeringInterpretationHelp"),
    ),
  );
  host.appendChild(
    field(
      t("pilot.rationale"),
      (() => {
        const input = textArea(form.rationale, t("pilot.rationale"), 3, (value) => {
          form.rationale = value;
        });
        input.value = form.rationale;
        return input;
      })(),
    ),
  );
  host.appendChild(
    field(
      t("pilot.missingEvidenceObserved"),
      (() => {
        const input = textArea(form.missingEvidence, t("pilot.missingEvidenceObserved"), 3, (value) => {
          form.missingEvidence = value;
        });
        input.value = form.missingEvidence;
        return input;
      })(),
    ),
  );
  host.appendChild(
    field(
      t("pilot.assistance"),
      select(form.assistance, [
        { value: "not_observed", label: t("pilot.assistance.notObserved") },
        { value: "useful", label: t("pilot.assistance.useful") },
        { value: "misleading", label: t("pilot.assistance.misleading") },
        { value: "not_applicable", label: t("pilot.assistance.notApplicable") },
      ], t("pilot.assistance"), (value) => {
        form.assistance = value;
      }),
    ),
  );
  host.appendChild(
    field(
      t("pilot.confidence"),
      select(
        String(form.confidence),
        [1, 2, 3, 4, 5].map((value) => ({
          value: String(value),
          label: String(value),
        })),
        t("pilot.confidence"),
        (value) => {
          form.confidence = Number(value) || 3;
        },
      ),
    ),
  );
  host.appendChild(
    field(
      t("pilot.sourceLookupSeconds"),
      numberInput(form.sourceLookupSeconds, t("pilot.sourceLookupSeconds"), (value) => {
        form.sourceLookupSeconds = Math.max(0, value);
      }),
      t("pilot.sourceLookupHelp"),
    ),
  );
  host.appendChild(
    field(
      t("pilot.featureFeedback"),
      (() => {
        const input = textArea(form.featureFeedback, t("pilot.featureFeedback"), 3, (value) => {
          form.featureFeedback = value;
        });
        input.value = form.featureFeedback;
        return input;
      })(),
      t("pilot.featureFeedbackHelp"),
    ),
  );

  const timer = h("div", { class: "hint" });
  const updateTimer = () => {
    if (ui.timerStartedAt !== null) {
      ui.timerSeconds = (performance.now() - ui.timerStartedAt) / 1000;
      timer.textContent = t("pilot.timer", { s: ui.timerSeconds.toFixed(1) });
    } else if (ui.timerSeconds > 0) {
      timer.textContent = t("pilot.timer", { s: ui.timerSeconds.toFixed(1) });
    } else {
      timer.textContent = t("pilot.timerNotStarted");
    }
  };
  updateTimer();
  host.appendChild(
    h(
      "div",
      { class: "row" },
      h(
        "button",
        {
          class: "btn ghost",
          text: ui.timerStartedAt === null ? t("pilot.startTimer") : t("pilot.stopTimer"),
          on: {
            click: () => {
              if (ui.timerStartedAt === null) {
                ui.timerStartedAt = performance.now();
                ui.timerSeconds = 0;
              } else {
                ui.timerSeconds = (performance.now() - ui.timerStartedAt) / 1000;
                ui.timerStartedAt = null;
              }
              updateTimer();
              render(ctx);
            },
          },
        },
        icon("play", 14),
      ),
      timer,
    ),
  );

  const draftBtn = h(
    "button",
    {
      class: "btn",
      text: t("pilot.saveDraft"),
      disabled: ui.draftSaving || ui.saving,
      on: { click: () => void saveDraft(ctx, task, form) },
    },
    icon("check", 14),
  );
  const saveBtn = h(
    "button",
    {
      class: "btn primary",
      text: existed ? t("pilot.saveCorrection") : t("pilot.saveDecision"),
      disabled: ui.saving || ui.draftSaving,
      on: { click: () => void saveDecision(ctx, task, ui, form) },
    },
    icon("check", 14),
  );
  host.appendChild(
    h("div", { class: "row" }, existed ? null : draftBtn, saveBtn),
  );
  return host;
}

async function saveDraft(
  ctx: ViewContext,
  task: QualificationTask,
  form: DecisionForm,
): Promise<void> {
  const project = selectedProject();
  if (!project || !ctx.pkg) return;
  if (!requireReviewer(ctx)) return;
  const ui = taskUi(ctx, task.task_id);
  ui.draftSaving = true;
  try {
    await api.qualificationSave(project.id, task.task_id, "draft", {
      ...provenancePayload(ctx, task),
      ...reviewerPayload(ctx),
      form: decisionFormPayload(form),
    });
    toast(t("pilot.draftSaved"), "success");
    await loadPackage(ctx, project.id);
  } catch (error) {
    toast(errorMessage(error), "error");
  } finally {
    ui.draftSaving = false;
    render(ctx);
  }
}

async function saveDecision(
  ctx: ViewContext,
  task: QualificationTask,
  ui: TaskUi,
  form: DecisionForm,
): Promise<void> {
  const project = selectedProject();
  if (!project || !ctx.pkg) return;
  if (!requireReviewer(ctx)) return;
  const existed = Boolean(task.status?.decision);
  if (!form.decision) {
    toast(t("pilot.decisionRequired"), "error");
    return;
  }
  if (!form.interpretation.trim()) {
    toast(t("pilot.interpretationRequired"), "error");
    return;
  }
  if (form.rationale.trim().length < 10) {
    toast(t("pilot.rationaleRequired"), "error");
    return;
  }
  if (existed && ui.correcting && form.correctionReason.trim().length < 5) {
    toast(t("pilot.correctionReasonRequired"), "error");
    return;
  }
  const decisionSeconds =
    ui.timerStartedAt !== null
      ? (performance.now() - ui.timerStartedAt) / 1000
      : ui.timerSeconds > 0
        ? ui.timerSeconds
        : Math.max(0.5, (performance.now() - ui.openedAt) / 1000);
  ui.saving = true;
  try {
    await api.qualificationSave(project.id, task.task_id, "decision", {
      ...provenancePayload(ctx, task),
      ...reviewerPayload(ctx),
      decision: form.decision,
      reviewer_confidence: form.confidence,
      engineering_interpretation_is: form.interpretation,
      rationale_is: form.rationale,
      missing_evidence_observed: form.missingEvidence,
      feature_requests: form.featureFeedback
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean)
        .slice(0, 10),
      assistance_quality: form.assistance,
      observed: {
        decision_seconds: Math.round(decisionSeconds * 10) / 10,
        source_lookup_seconds: Math.max(0, form.sourceLookupSeconds),
        timing_basis: "mixed",
      },
      supersedes: existed ? task.status?.decision?.record_id : null,
      supersedes_reason: existed && ui.correcting ? form.correctionReason : null,
    });
    toast(t("pilot.saved"), "success");
    ui.correcting = false;
    await loadPackage(ctx, project.id);
  } catch (error) {
    toast(errorMessage(error), "error");
  } finally {
    ui.saving = false;
    render(ctx);
  }
}

function decisionFormPayload(form: DecisionForm): Record<string, unknown> {
  return {
    decision: form.decision || null,
    engineering_interpretation_is: form.interpretation,
    rationale_is: form.rationale,
    missing_evidence_observed: form.missingEvidence,
    feature_requests: form.featureFeedback
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean)
      .slice(0, 10),
    assistance_quality: form.assistance || null,
    reviewer_confidence: form.confidence,
    notes: "",
  };
}

function renderTaskCard(ctx: ViewContext, task: QualificationTask): HTMLElement {
  const ui = taskUi(ctx, task.task_id);
  const status = task.status?.state ?? "pending";
  const card = h("section", { class: "card pilot-card" });
  const head = h(
    "div",
    { class: "card-head" },
    h(
      "div",
      {},
      h("h2", { text: `${task.task_id} · ${task.title_is}` }),
      h(
        "div",
        { class: "sub" },
        h("span", { text: task.question_is }),
      ),
    ),
    h(
      "div",
      { class: "row" },
      statusBadge(status),
      evidenceBadge(task),
      task.status?.decision?.record_class === "synthetic_test"
        ? badge(t("pilot.synthetic"), "status-open")
        : null,
    ),
  );
  card.appendChild(head);

  const body = h("div", { class: "card-body stack" });
  if (task.evidence_status !== "available") {
    body.appendChild(
      h(
        "div",
        { class: "callout danger" },
        icon("alert", 16),
        h("span", {
          text: t("pilot.evidenceUnavailable", {
            reason: task.evidence_reason_is ?? t("common.unknown"),
          }),
        }),
      ),
    );
  } else {
    const nav = h(
      "div",
      { class: "row" },
      h(
        "button",
        {
          class: "btn",
          text: t("pilot.openEvidence"),
          on: {
            click: () => {
              ui.openedAt = ui.openedAt || performance.now();
              openEvidence(task);
            },
          },
        },
        icon("file", 15),
      ),
      h("span", {
        class: "hint",
        text: [
          task.source.sheet,
          task.source.view_heading ? `· ${task.source.view_heading}` : "",
          task.target.sheet ? `→ ${task.target.sheet}` : "",
          task.target.view_heading ? `· ${task.target.view_heading}` : "",
        ]
          .filter(Boolean)
          .join(" "),
      }),
    );
    body.appendChild(nav);
    if (task.missing_evidence.length > 0) {
      body.appendChild(
        h(
          "details",
          { class: "pilot-details" },
          h("summary", { text: t("pilot.missingEvidence") }),
          h(
            "ul",
            {},
            ...task.missing_evidence.map((item) => h("li", { text: item })),
          ),
        ),
      );
    }
    body.appendChild(renderDecisionForm(ctx, task, ui));
    body.appendChild(renderInterpretation(ctx, task, ui));
  }

  const decision = task.status?.decision;
  if (decision) {
    body.appendChild(
      h(
        "details",
        { class: "pilot-details" },
        h("summary", {
          text: t("pilot.decisionRecorded", {
            decision: decisionLabel(decision.decision),
          }),
        }),
        h(
          "div",
          { class: "kv" },
          h("span", { class: "k", text: t("pilot.recordId") }),
          h("span", { class: "v", text: decision.record_id }),
          h("span", { class: "k", text: t("pilot.recordedAt") }),
          h("span", { class: "v", text: formatTime(decision.recorded_at) }),
          h("span", { class: "k", text: t("pilot.reviewer") }),
          h("span", {
            class: "v",
            text: `${decision.reviewer.role} · ${decision.reviewer.label}`,
          }),
          h("span", { class: "k", text: t("pilot.attribution") }),
          h("span", { class: "v", text: decision.attribution }),
          h("span", { class: "k", text: t("pilot.recordClass") }),
          h("span", { class: "v", text: decision.record_class }),
          decision.supersedes
            ? h("span", { class: "k", text: t("pilot.supersedes") })
            : null,
          decision.supersedes ? h("span", { class: "v", text: decision.supersedes }) : null,
        ),
      ),
    );
  } else if (task.status?.draft) {
    body.appendChild(
      h("div", { class: "hint", text: t("pilot.draftPresent", {
        time: formatTime(task.status.draft.recorded_at),
      }) }),
    );
  }
  card.appendChild(body);
  return card;
}

function decisionLabel(value: string | null | undefined): string {
  if (value === "valid") return t("pilot.valid");
  if (value === "invalid") return t("pilot.invalid");
  if (value === "cannot_determine") return t("pilot.cannotDetermine");
  if (value === "ambiguous") return t("pilot.ambiguous");
  return value ?? "—";
}

function renderTrialCard(ctx: ViewContext, trial: QualificationTrial): HTMLElement {
  const ui = trialUi(ctx, trial.task_id);
  const form = ctx.trialForms.get(trial.task_id) ?? defaultTrialForm();
  const status = trial.status?.state ?? "pending";
  const card = h("section", { class: "card pilot-card" });
  card.appendChild(
    h(
      "div",
      { class: "card-head" },
      h(
        "div",
        {},
        h("h2", {
          text: t("pilot.trialTitle", {
            id: trial.task_id,
            mode: trial.mode === "manual" ? t("pilot.trial.manual") : t("pilot.trial.assisted"),
          }),
        }),
        h("div", { class: "sub", text: trial.question_is }),
        h("div", {
          class: "hint",
          text: t("pilot.trialOrder", {
            order: trial.order,
            pair: trial.pair,
            first: trial.manual_first ? t("pilot.trial.manualFirst") : t("pilot.trial.assistedFirst"),
          }),
        }),
      ),
      h("div", { class: "row" }, statusBadge(status)),
    ),
  );
  const body = h("div", { class: "card-body stack" });
  const measurement = trial.status?.measurement;
  if (measurement && !ui.correcting) {
    body.appendChild(
      h("div", { class: "hint", text: t("pilot.measurementAlreadyRecorded") }),
    );
    body.appendChild(
      h(
        "details",
        { class: "pilot-details" },
        h("summary", { text: t("pilot.trialRecorded") }),
        h(
          "div",
          { class: "kv" },
          ...Object.entries(measurement).flatMap(([key, value]) => [
            h("span", { class: "k", text: key }),
            h("span", { class: "v", text: formatValue(value) }),
          ]),
        ),
      ),
    );
    body.appendChild(
      h(
        "button",
        {
          class: "btn",
          text: t("pilot.correctTrial"),
          on: {
            click: () => {
              ui.correcting = true;
              ui.elapsed = Number(measurement["task_seconds"] ?? 0) || 0;
              ui.startedAtIso = (measurement["started_at"] as string | null) ?? null;
              ui.completedAtIso = (measurement["completed_at"] as string | null) ?? null;
              form.correctionReason = "";
              render(ctx);
            },
          },
        },
        icon("review", 14),
      ),
    );
    card.appendChild(body);
    return card;
  }
  body.appendChild(
    h("div", { class: "callout warning" }, icon("alert", 16), h("span", {
      text: t("pilot.trialWarning"),
    })),
  );
  body.appendChild(
    h(
      "label",
      { class: "pilot-acknowledge" },
      h("input", {
        attrs: { type: "checkbox", checked: form.acknowledged },
        on: {
          change: (event) => {
            form.acknowledged = (event.target as HTMLInputElement).checked;
          },
        },
      }),
      h("span", { text: t("pilot.trialAcknowledge") }),
    ),
  );
  const timer = h("div", { class: "hint" });
  const updateTimer = () => {
    if (ui.startedAt !== null) {
      ui.elapsed = (performance.now() - ui.startedAt) / 1000;
      timer.textContent = t("pilot.trialRunning", { s: ui.elapsed.toFixed(1) });
    } else if (ui.elapsed > 0) {
      timer.textContent = t("pilot.trialMeasured", { s: ui.elapsed.toFixed(1) });
    } else {
      timer.textContent = t("pilot.trialNotStarted");
    }
  };
  updateTimer();
  body.appendChild(
    h(
      "div",
      { class: "row" },
      h(
        "button",
        {
          class: "btn ghost",
          text: ui.startedAt === null ? t("pilot.startTimer") : t("pilot.stopTimer"),
          on: {
            click: () => {
              if (ui.startedAt === null) {
                ui.startedAt = performance.now();
                ui.startedAtIso = new Date().toISOString();
                ui.completedAtIso = null;
                ui.elapsed = 0;
              } else {
                ui.elapsed = (performance.now() - ui.startedAt) / 1000;
                ui.startedAt = null;
                ui.completedAtIso = new Date().toISOString();
              }
              updateTimer();
              render(ctx);
            },
          },
        },
        icon("play", 14),
      ),
      timer,
    ),
  );
  const grid = h("div", { class: "pilot-grid" });
  grid.appendChild(
    field(
      t("pilot.trialTaskSecondsSelfReported"),
      numberInput(form.taskSecondsSelfReported, t("pilot.trialTaskSecondsSelfReported"), (value) => {
        form.taskSecondsSelfReported = Math.max(0, value);
      }),
      t("pilot.selfReportedHelp"),
    ),
  );
  grid.appendChild(
    field(
      t("pilot.sourceLookupSeconds"),
      numberInput(form.sourceLookupSeconds, t("pilot.sourceLookupSeconds"), (value) => {
        form.sourceLookupSeconds = Math.max(0, value);
      }),
    ),
  );
  grid.appendChild(
    field(
      t("pilot.trialNavigationSteps"),
      numberInput(form.navigationSteps, t("pilot.trialNavigationSteps"), (value) => {
        form.navigationSteps = Math.max(0, Math.round(value));
      }, "1"),
    ),
  );
  grid.appendChild(
    field(
      t("pilot.decision"),
      select(
        form.decision,
        [
          { value: "", label: t("pilot.notChosen") },
          { value: "valid", label: t("pilot.valid") },
          { value: "invalid", label: t("pilot.invalid") },
          { value: "cannot_determine", label: t("pilot.cannotDetermine") },
        ],
        t("pilot.decision"),
        (value) => {
          form.decision = value as DecisionValue | "";
        },
      ),
    ),
  );
  grid.appendChild(
    field(
      t("pilot.trialCorrectness"),
      select(
        form.correctness,
        [
          { value: "", label: t("pilot.notChosen") },
          { value: "correct", label: t("pilot.trialCorrect") },
          { value: "incorrect", label: t("pilot.trialIncorrect") },
          { value: "cannot_determine", label: t("pilot.trialCannotDetermine") },
        ],
        t("pilot.trialCorrectness"),
        (value) => {
          form.correctness = value as CorrectnessValue | "";
        },
      ),
    ),
  );
  grid.appendChild(
    field(
      t("pilot.trialSupported"),
      select(
        form.taskSupported,
        [
          { value: "", label: t("pilot.notChosen") },
          { value: "yes", label: t("pilot.trialYes") },
          { value: "no", label: t("pilot.trialNo") },
        ],
        t("pilot.trialSupported"),
        (value) => {
          form.taskSupported = value as "yes" | "no" | "";
        },
      ),
    ),
  );
  grid.appendChild(
    field(
      t("pilot.trialEngineAssertions"),
      numberInput(form.engineAssertions, t("pilot.trialEngineAssertions"), (value) => {
        form.engineAssertions = Math.max(0, Math.round(value));
      }),
    ),
  );
  grid.appendChild(
    field(
      t("pilot.trialIncorrectAssertions"),
      numberInput(form.incorrectAssertions, t("pilot.trialIncorrectAssertions"), (value) => {
        form.incorrectAssertions = Math.max(0, Math.round(value));
      }),
    ),
  );
  grid.appendChild(
    field(
      t("pilot.trialUsefulHighlights"),
      numberInput(form.usefulHighlights, t("pilot.trialUsefulHighlights"), (value) => {
        form.usefulHighlights = Math.max(0, Math.round(value));
      }),
    ),
  );
  grid.appendChild(
    field(
      t("pilot.trialManualCorrections"),
      numberInput(form.manualCorrections, t("pilot.trialManualCorrections"), (value) => {
        form.manualCorrections = Math.max(0, Math.round(value));
      }),
    ),
  );
  body.appendChild(grid);
  body.appendChild(
    field(
      t("pilot.trialNotes"),
      (() => {
        const input = textArea(form.notes, t("pilot.trialNotes"), 3, (value) => {
          form.notes = value;
        });
        input.value = form.notes;
        return input;
      })(),
    ),
  );
  if (measurement && ui.correcting) {
    body.appendChild(
      field(
        t("pilot.correctionReason"),
        (() => {
          const input = textArea(
            form.correctionReason,
            t("pilot.correctionReason"),
            2,
            (value) => {
              form.correctionReason = value;
            },
          );
          input.value = form.correctionReason;
          return input;
        })(),
        t("pilot.trialCorrectionHelp"),
      ),
    );
  }
  if (trial.status?.measurement) {
    body.appendChild(
      h(
        "details",
        { class: "pilot-details" },
        h("summary", { text: t("pilot.trialRecorded") }),
        h("div", { class: "kv" }, ...Object.entries(trial.status.measurement).flatMap(([key, value]) => [
          h("span", { class: "k", text: key }),
          h("span", { class: "v", text: formatValue(value) }),
        ])),
      ),
    );
  }
  body.appendChild(
    h(
      "div",
      { class: "row" },
      measurement
        ? null
        : h(
            "button",
            {
              class: "btn",
              text: t("pilot.trialDraft"),
              disabled: ui.draftSaving || ui.saving,
              on: { click: () => void saveTrialDraft(ctx, trial, form) },
            },
            icon("check", 14),
          ),
      h(
        "button",
        {
          class: "btn primary",
          text: measurement ? t("pilot.saveTrialCorrection") : t("pilot.saveTrial"),
          disabled: ui.saving || ui.draftSaving,
          on: { click: () => void saveTrial(ctx, trial, ui, form) },
        },
        icon("check", 14),
      ),
    ),
  );
  card.appendChild(body);
  return card;
}

function trialDecisionTask(ctx: ViewContext, trial: QualificationTrial): QualificationTask | null {
  if (!ctx.pkg) return null;
  const suffix = trial.origin_case_id.split("-").pop();
  return ctx.pkg.tasks.find((task) => task.task_id === `G5-${suffix}`) ?? null;
}

function uiStartIso(ctx: ViewContext, trial: QualificationTrial): string | null {
  return trialUi(ctx, trial.task_id).startedAtIso;
}

function uiCompletedIso(ctx: ViewContext, trial: QualificationTrial): string | null {
  return trialUi(ctx, trial.task_id).completedAtIso;
}

function trialPayload(ctx: ViewContext, trial: QualificationTrial, form: TrialForm): Record<string, unknown> {
  const decisionTask = trialDecisionTask(ctx, trial);
  if (!decisionTask) throw new Error("origin task missing");
  return {
    ...provenancePayload(ctx, decisionTask),
    ...reviewerPayload(ctx),
    mode: trial.mode,
    task_seconds_self_reported: Math.max(0, form.taskSecondsSelfReported),
    source_lookup_seconds: Math.max(0, form.sourceLookupSeconds),
    navigation_steps: Math.max(0, Math.round(form.navigationSteps)),
    decision: form.decision || null,
    correctness_judgment: form.correctness || null,
    task_supported: form.taskSupported === "" ? null : form.taskSupported === "yes",
    engine_assertions_seen: Math.max(0, Math.round(form.engineAssertions)),
    incorrect_or_misleading_assertions: Math.max(0, Math.round(form.incorrectAssertions)),
    useful_evidence_highlighted: Math.max(0, Math.round(form.usefulHighlights)),
    manual_corrections: Math.max(0, Math.round(form.manualCorrections)),
    independent_ground_truth: false,
    memory_reuse_warning_acknowledged: form.acknowledged,
    notes: form.notes,
    started_at: uiStartIso(ctx, trial),
    completed_at: uiCompletedIso(ctx, trial),
  };
}

async function saveTrialDraft(
  ctx: ViewContext,
  trial: QualificationTrial,
  form: TrialForm,
): Promise<void> {
  const project = selectedProject();
  if (!project) return;
  if (!requireReviewer(ctx)) return;
  const decisionTask = trialDecisionTask(ctx, trial);
  if (!decisionTask) {
    toast(t("pilot.originTaskMissing"), "error");
    return;
  }
  const ui = trialUi(ctx, trial.task_id);
  ui.draftSaving = true;
  try {
    await api.qualificationSave(project.id, trial.task_id, "draft", {
      ...provenancePayload(ctx, decisionTask),
      ...reviewerPayload(ctx),
      form: {
        mode: trial.mode,
        task_seconds_self_reported: Math.max(0, form.taskSecondsSelfReported),
        source_lookup_seconds: Math.max(0, form.sourceLookupSeconds),
        navigation_steps: Math.max(0, Math.round(form.navigationSteps)),
        decision: form.decision || null,
        correctness_judgment: form.correctness || null,
        task_supported: form.taskSupported === "" ? null : form.taskSupported === "yes",
        engine_assertions_seen: Math.max(0, Math.round(form.engineAssertions)),
        incorrect_or_misleading_assertions: Math.max(0, Math.round(form.incorrectAssertions)),
        useful_evidence_highlighted: Math.max(0, Math.round(form.usefulHighlights)),
        manual_corrections: Math.max(0, Math.round(form.manualCorrections)),
        notes: form.notes,
      },
    });
    toast(t("pilot.draftSaved"), "success");
    await loadPackage(ctx, project.id);
  } catch (error) {
    toast(errorMessage(error), "error");
  } finally {
    ui.draftSaving = false;
    render(ctx);
  }
}

async function saveTrial(
  ctx: ViewContext,
  trial: QualificationTrial,
  ui: TrialUi,
  form: TrialForm,
): Promise<void> {
  const project = selectedProject();
  if (!project) return;
  if (!requireReviewer(ctx)) return;
  const taskSeconds =
    ui.startedAt !== null
      ? (performance.now() - ui.startedAt) / 1000
      : ui.elapsed > 0
        ? ui.elapsed
        : form.taskSecondsSelfReported;
  if (!(taskSeconds > 0)) {
    toast(t("pilot.trialTimeRequired"), "error");
    return;
  }
  if (!form.correctness) {
    toast(t("pilot.trialCorrectnessRequired"), "error");
    return;
  }
  if (!form.acknowledged) {
    toast(t("pilot.trialAcknowledgeRequired"), "error");
    return;
  }
  const existed = Boolean(trial.status?.measurement);
  if (existed && ui.correcting && form.correctionReason.trim().length < 5) {
    toast(t("pilot.correctionReasonRequired"), "error");
    return;
  }
  const uiState = trialUi(ctx, trial.task_id);
  uiState.saving = true;
  try {
    const payload = trialPayload(ctx, trial, form);
    payload.task_seconds = Math.round(taskSeconds * 10) / 10;
    payload.timing_basis =
      ui.startedAt !== null || ui.elapsed > 0 ? "mixed" : "self_reported";
    if (existed && ui.correcting) {
      payload.supersedes_reason = form.correctionReason;
    }
    if (payload.mode === "manual") {
      // Manual mode never receives engine assertions from this UI.
      payload.engine_assertions_seen = 0;
    }
    await api.qualificationSave(project.id, trial.task_id, "trial", payload);
    toast(t("pilot.trialSaved"), "success");
    await loadPackage(ctx, project.id);
  } catch (error) {
    toast(errorMessage(error), "error");
  } finally {
    uiState.saving = false;
    render(ctx);
  }
}

function renderReviewerCard(ctx: ViewContext): HTMLElement {
  const card = h("section", { class: "card" });
  card.appendChild(
    h(
      "div",
      { class: "card-head" },
      h("div", {}, h("h2", { text: t("pilot.reviewer") }), h("div", {
        class: "sub",
        text: t("pilot.attributionHelp"),
      })),
      badge(t("pilot.selfDeclared"), "plain"),
    ),
  );
  const body = h("div", { class: "card-body pilot-grid" });
  const role = h("input", {
    class: "input",
    attrs: { value: ctx.reviewerRole, placeholder: t("pilot.reviewerRole"), "aria-label": t("pilot.reviewerRole") },
    on: {
      input: (event) => {
        ctx.reviewerRole = (event.target as HTMLInputElement).value;
        saveReviewer(ctx);
      },
    },
  }) as HTMLInputElement;
  role.value = ctx.reviewerRole;
  const label = h("input", {
    class: "input",
    attrs: { value: ctx.reviewerLabel, placeholder: t("pilot.reviewerLabel"), "aria-label": t("pilot.reviewerLabel") },
    on: {
      input: (event) => {
        ctx.reviewerLabel = (event.target as HTMLInputElement).value;
        saveReviewer(ctx);
      },
    },
  }) as HTMLInputElement;
  label.value = ctx.reviewerLabel;
  const session = h("input", {
    class: "input",
    attrs: { value: ctx.reviewerSession, placeholder: t("pilot.reviewerSession"), "aria-label": t("pilot.reviewerSession") },
    on: {
      input: (event) => {
        ctx.reviewerSession = (event.target as HTMLInputElement).value;
        saveReviewer(ctx);
      },
    },
  }) as HTMLInputElement;
  session.value = ctx.reviewerSession;
  body.appendChild(field(t("pilot.reviewerRole"), role));
  body.appendChild(field(t("pilot.reviewerLabel"), label));
  body.appendChild(field(t("pilot.reviewerSession"), session));
  body.appendChild(
    field(
      t("pilot.osIdentity"),
      h("div", { class: "hint", text: ctx.pkg?.reviewer_identity_hint || t("common.unknown") }),
      t("pilot.osIdentityHelp"),
    ),
  );
  card.appendChild(body);
  return card;
}

function renderProgress(ctx: ViewContext): HTMLElement {
  const pkg = ctx.pkg;
  const card = h("section", { class: "card" });
  card.appendChild(
    h(
      "div",
      { class: "card-head" },
      h("div", {}, h("h2", { text: t("pilot.progress") }), h("div", {
        class: "sub",
        text: t("pilot.progressSub", {
          pages: pkg?.source_set.pages ?? 0,
          source: (pkg?.source_set.combined_source_sha256 ?? "").slice(0, 12),
        }),
      })),
      pkg?.run_status ? runStatusBadge(pkg.run_status) : null,
    ),
  );
  const body = h("div", { class: "card-body stack" });
  if (pkg) {
    const grid = h("div", { class: "pilot-metrics" });
    grid.appendChild(metric(t("pilot.completed"), `${pkg.status.completed} / ${pkg.status.tasks_total}`));
    grid.appendChild(metric(t("pilot.drafts"), String(pkg.status.drafts)));
    grid.appendChild(metric(t("pilot.pending"), String(pkg.status.pending)));
    if ((pkg.status.synthetic_completed ?? 0) > 0) {
      grid.appendChild(metric(t("pilot.syntheticExcluded"), String(pkg.status.synthetic_completed)));
    }
    grid.appendChild(metric(t("pilot.trialsCompleted"), `${pkg.trial_status.completed} / ${pkg.trial_status.tasks_total}`));
    body.appendChild(grid);
    body.appendChild(
      h("div", { class: "callout info" }, icon("alert", 16), h("span", {
        text: t("pilot.partialCoverageNote"),
      })),
    );
    if (pkg.reasons.length > 0) {
      body.appendChild(
        h("div", { class: "callout danger" }, icon("alert", 16), h("span", {
          text: pkg.reasons.join("; "),
        })),
      );
    }
    if (pkg.version_mismatches && Object.keys(pkg.version_mismatches).length > 0) {
      body.appendChild(
        h("div", { class: "callout warning" }, icon("alert", 16), h("span", {
          text: t("pilot.versionMismatch"),
        })),
      );
    }
  }
  const actions = h(
    "div",
    { class: "row" },
    h(
      "button",
      { class: "btn", text: t("common.refresh"), on: { click: () => void loadPackage(ctx, selectedProject()?.id ?? null) } },
      icon("refresh", 14),
    ),
    h(
      "button",
      {
        class: "btn primary",
        text: t("pilot.export"),
        on: { click: () => void exportSummary() },
      },
      icon("import", 14),
    ),
  );
  body.appendChild(actions);
  card.appendChild(body);
  return card;
}

function metric(label: string, value: string): HTMLElement {
  return h(
    "div",
    { class: "pilot-metric" },
    h("div", { class: "pilot-metric-value", text: value }),
    h("div", { class: "pilot-metric-label", text: label }),
  );
}

async function exportSummary(): Promise<void> {
  const project = selectedProject();
  if (!project) {
    toast(t("pilot.noProject"), "error");
    return;
  }
  try {
    const result: QualificationExportResult = await api.qualificationExport(project.id);
    const summary = result.summary as Record<string, unknown>;
    const coverage = (summary["coverage"] ?? {}) as Record<string, unknown>;
    const findings = (summary["findings_reconciliation"] ?? {}) as Record<string, unknown>;
    const pairs = (summary["manual_vs_assisted"] ?? {}) as Record<string, unknown>;
    const body = h(
      "div",
      { class: "stack" },
      h("div", { class: "callout info" }, icon("alert", 16), h("span", { text: t("pilot.exportNote") })),
      h(
        "div",
        { class: "kv" },
        h("span", { class: "k", text: t("pilot.exportStatus") }),
        h("span", { class: "v", text: formatValue(summary["status"]) }),
        h("span", { class: "k", text: t("pilot.completed") }),
        h("span", {
          class: "v",
          text: `${coverage["completed_human_decisions"] ?? 0} / ${coverage["tasks_total"] ?? 0}`,
        }),
        h("span", { class: "k", text: t("pilot.syntheticExcluded") }),
        h("span", { class: "v", text: formatValue(coverage["synthetic_decisions_excluded"]) }),
        h("span", { class: "k", text: t("pilot.pairsCompleted") }),
        h("span", {
          class: "v",
          text: `${pairs["pairs_completed"] ?? 0} / ${pairs["pairs_total"] ?? 0}`,
        }),
        h("span", { class: "k", text: t("pilot.storedFindings") }),
        h("span", { class: "v", text: formatValue(findings["stored_findings_total"]) }),
        h("span", { class: "k", text: t("pilot.dimensionFindings") }),
        h("span", { class: "v", text: formatValue(findings["dimension_findings"]) }),
        h("span", { class: "k", text: t("pilot.drawingSetInquiries") }),
        h("span", { class: "v", text: formatValue(findings["drawing_set_consistency_inquiries"]) }),
        h("span", { class: "k", text: t("pilot.exportPath") }),
        h("span", { class: "v", text: result.out_path }),
      ),
    );
    const footer = h(
      "div",
      { class: "row" },
      h(
        "button",
        {
          class: "btn",
          text: t("pilot.revealFolder"),
          on: { click: () => void api.revealFolder(result.out_dir) },
        },
        icon("folder", 14),
      ),
      h(
        "button",
        {
          class: "btn",
          text: t("common.copy"),
          on: {
            click: () => {
              void navigator.clipboard.writeText(JSON.stringify(summary, null, 2));
              toast(t("common.copied"), "success");
            },
          },
        },
        icon("link", 14),
      ),
    );
    openModal({ title: t("pilot.exportTitle"), body, footer, wide: true });
  } catch (error) {
    toast(errorMessage(error), "error");
  }
}

function renderFooterNote(): HTMLElement {
  return h(
    "div",
    { class: "callout warning" },
    icon("alert", 16),
    h("span", { text: t("pilot.independenceNote") }),
  );
}

async function loadCapability(ctx: ViewContext): Promise<void> {
  try {
    ctx.capability = await api.qualificationCapability();
  } catch (error) {
    ctx.capability = null;
    ctx.error = errorMessage(error);
  }
}

async function loadPackage(ctx: ViewContext, projectId: string | null): Promise<void> {
  const token = ++ctx.loadToken;
  if (!projectId) {
    ctx.pkg = null;
    ctx.loading = false;
    render(ctx);
    return;
  }
  ctx.loading = true;
  ctx.error = null;
  render(ctx);
  try {
    const pkg = await api.qualificationPackage(projectId);
    if (token !== ctx.loadToken) return;
    ctx.pkg = pkg;
    ensureForms(ctx);
  } catch (error) {
    if (token !== ctx.loadToken) return;
    ctx.pkg = null;
    ctx.error = errorMessage(error);
  } finally {
    if (token === ctx.loadToken) {
      ctx.loading = false;
      render(ctx);
    }
  }
}

function render(ctx: ViewContext): void {
  clear(ctx.root);
  const page = h("div", { class: "content" });
  const header = h(
    "div",
    { class: "page-head" },
    h(
      "div",
      {},
      h("h1", { text: t("pilot.title") }),
      h("p", { class: "sub", text: t("pilot.subtitle") }),
    ),
    h(
      "div",
      { class: "row" },
      ctx.capability?.synthetic_test
        ? badge(t("pilot.syntheticMode"), "status-open")
        : null,
      ctx.capability?.pilot
        ? badge(t("pilot.pilotBadge"), "status-accepted")
        : null,
      ctx.capability
        ? badge(ctx.capability.distribution, "plain")
        : null,
    ),
  );
  page.appendChild(header);

  if (ctx.capability?.pilot) {
    page.appendChild(
      h(
        "div",
        { class: "callout info" },
        icon("alert", 16),
        h("span", { text: t("pilot.pilotBanner") }),
      ),
    );
  }

  if (ctx.capability && !ctx.capability.available) {
    page.appendChild(
      h(
        "div",
        { class: "card" },
        h("div", { class: "card-body" }, emptyState(
          "alert",
          t("pilot.unavailable"),
          ctx.capability.reason_is ?? t("common.unavailable"),
        )),
      ),
    );
    ctx.root.appendChild(page);
    return;
  }

  const project = selectedProject();
  if (!project) {
    page.appendChild(
      h("div", { class: "card" }, h("div", { class: "card-body" },
        emptyState("projects", t("pilot.noProject"), t("pilot.noProjectBody")),
      )),
    );
    ctx.root.appendChild(page);
    return;
  }
  if (!project.run_id) {
    page.appendChild(
      h("div", { class: "card" }, h("div", { class: "card-body" },
        emptyState("results", t("pilot.noRun"), t("pilot.noRunBody")),
      )),
    );
    ctx.root.appendChild(page);
    return;
  }

  if (ctx.loading) {
    page.appendChild(
      h("div", { class: "card" }, h("div", { class: "card-body" },
        h("div", { class: "hint", text: t("pilot.loading") }),
      )),
    );
    ctx.root.appendChild(page);
    return;
  }

  if (ctx.error) {
    page.appendChild(
      h(
        "div",
        { class: "card" },
        h(
          "div",
          { class: "card-body stack" },
          h("div", { class: "callout danger" }, icon("alert", 16), h("span", { text: ctx.error })),
          h("button", {
            class: "btn",
            text: t("common.retry"),
            on: { click: () => void loadPackage(ctx, project.id) },
          }),
        ),
      ),
    );
    ctx.root.appendChild(page);
    return;
  }

  if (!ctx.pkg) {
    ctx.root.appendChild(page);
    return;
  }

  page.appendChild(renderReviewerCard(ctx));
  page.appendChild(renderProgress(ctx));
  page.appendChild(renderFooterNote());

  const taskHost = h("div", { class: "stack pilot-list" });
  for (const task of ctx.pkg.tasks) taskHost.appendChild(renderTaskCard(ctx, task));
  page.appendChild(
    h(
      "section",
      { class: "stack" },
      h("h2", { class: "section-title", text: t("pilot.casesTitle") }),
      taskHost,
    ),
  );

  const trialHost = h("div", { class: "stack pilot-list" });
  const ordered = [...ctx.pkg.trials].sort((a, b) => a.order - b.order);
  for (const trial of ordered) trialHost.appendChild(renderTrialCard(ctx, trial));
  page.appendChild(
    h(
      "section",
      { class: "stack" },
      h("h2", { class: "section-title", text: t("pilot.trialsTitle") }),
      trialHost,
    ),
  );

  ctx.root.appendChild(page);
  // No polling: the measured value is computed from explicit start/stop
  // events and saved with the record.
}

export function mountPilot(container: HTMLElement): void {
  const reviewer = loadReviewer();
  const ctx: ViewContext = {
    root: container,
    capability: null,
    pkg: null,
    error: null,
    loading: false,
    reviewerRole: reviewer.role,
    reviewerLabel: reviewer.label,
    reviewerSession: reviewer.session,
    taskUi: new Map(),
    forms: new Map(),
    trialUi: new Map(),
    trialForms: new Map(),
    loadToken: 0,
  };
  void loadCapability(ctx).then(() => {
    if (state.view === "pilot") void loadPackage(ctx, selectedProject()?.id ?? null);
    else render(ctx);
  });
  on("route", () => {
    if (state.view === "pilot") void loadPackage(ctx, selectedProject()?.id ?? null);
  });
  on("project", () => {
    if (state.view === "pilot") void loadPackage(ctx, selectedProject()?.id ?? null);
  });
  render(ctx);
}
