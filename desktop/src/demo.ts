/**
 * Development-only demo mode.
 *
 * When the frontend runs outside the Tauri shell (for example in a browser for
 * a visual check), the Tauri commands are replaced with representative sample
 * data derived from a real engine run. The browser-only review stub below lets
 * the review-list interaction be exercised; it mutates only this in-memory demo
 * contract and never touches a database. This never runs inside the packaged
 * desktop application.
 */

import { api, inTauri } from "./api";
import type {
  AppInfo,
  Diagnostics,
  EngineRunsResponse,
  FolderInspection,
  JobState,
  Project,
  ProjectDraft,
  ResolvedFile,
  ReviewContract,
  ReviewEvent,
  ReviewHistoryResponse,
  ReviewMutationResult,
  RunStatus,
  Settings,
  VisualStatus,
} from "./types";
import demo from "./demo-data.json";

function str(v: unknown): string {
  return typeof v === "string" ? v : String(v);
}

function defaultSettings(): Settings {
  return { theme: "system", python_path: null, engine_dir: null, locale: "is" };
}

/**
 * Browser-check-only long list. `?longdemo=1` clones the two representative
 * findings into a 32-row table so the rendered navigation check can exercise
 * distinct deep scroll positions and repeated open/back cycles. `?bulkdemo=1`
 * clones them into the 38-row bulk-review scenario. It is never active in the
 * packaged Tauri application or in the default demo.
 */
function longDemoContract(contract: ReviewContract): ReviewContract {
  const params = new URLSearchParams(window.location.search);
  const long = params.get("longdemo") === "1";
  // `?bulkdemo=1` gives the documented 38-finding bulk-review scenario.
  const bulk = params.get("bulkdemo") === "1";
  if (!long && !bulk) return contract;
  const base = contract.findings;
  if (!base.length) return contract;
  const extraCount = bulk ? 36 : 30;
  const extra: typeof base = [];
  for (let i = 0; i < extraCount; i += 1) {
    const source = base[i % base.length];
    extra.push({
      ...source,
      finding_id: 1000 + i,
      fingerprint: `${source.fingerprint}-longdemo-${i}`,
      title_is: `${source.title_is} (sýnishorn ${i + 3})`,
      summary_is: `${source.summary_is} Sýnishornsröð ${i + 3}.`,
      // The synthetic extra rows keep an English sibling only when the source row has one.
      title_en: source.title_en ? `${source.title_en} (sample ${i + 3})` : source.title_en,
      summary_en: source.summary_en ? `${source.summary_en} Sample row ${i + 3}.` : source.summary_en,
    });
  }
  return {
    ...contract,
    findings: [...base, ...extra],
    counts: {
      ...contract.counts,
      total: contract.counts.total + extra.length,
      phase3: contract.counts.phase3 + extra.length,
      by_review_status: {
        ...contract.counts.by_review_status,
        unreviewed: (contract.counts.by_review_status.unreviewed ?? 0) + extra.length,
      },
      by_severity: {
        ...contract.counts.by_severity,
        inquiry: (contract.counts.by_severity.inquiry ?? 0) + extra.length,
      },
    },
  };
}

/**
 * Browser-check-only missing-drawing scenario (`?missingdemo=1`).
 *
 * Adds one clearly synthetic document-completeness finding so the rendered
 * user-centred missing-drawing card can be exercised without any real project
 * data. It is never active in the packaged application or the default demo.
 */
function missingDemoContract(contract: ReviewContract): ReviewContract {
  const params = new URLSearchParams(window.location.search);
  if (params.get("missingdemo") !== "1") return contract;
  const base = contract.findings[0];
  if (!base) return contract;
  const source = base.evidence.source_locations?.[0] ?? base.evidence.source ?? null;
  const synthetic = {
    ...base,
    finding_id: 9001,
    fingerprint: "missingdemo-document-completeness",
    rule_id: "R-D1",
    category: "missing_or_unresolved_target",
    issue_class: "document_completeness",
    issue_key: "missingdemo",
    severity: "inquiry",
    confidence: "possible_inconsistency",
    machine_stale: false,
    review_status: "unreviewed",
    review_revision: 0,
    title_is: "Tilvísun í teikningu sem er ekki í afhentu safninu",
    summary_is:
      "Sýnishorn: tilvísun bendir á teikningu sem er ekki í safninu. Þetta er skjallegt lokaatriði, ekki verkfræðileg villa.",
    detail_is:
      "Sýnishorn fyrir samþættingu notandaviðmóts: heimildarteikning vísar á markteikningu sem vantar í safnið.",
    uncertainty_is: "Vantandi markteikning er ekki sjálfkrafa villa.",
    evidence: {
      ...base.evidence,
      source_locations: source ? [source] : [],
      target_references: [
        {
          drawing_identifier: "SYNISHORN-20100-3-00-001",
          reference_identifier: "SYNISHORN-20100-3-00-001",
          resolution_status: "missing",
          stored_resolution_status: "target_absent",
          resolution_label_is: "Markteikning ekki í pakka",
          resolution_class: "missing",
          resolved: false,
          page_uid: null,
          page_index: null,
          rel_path: null,
          pdf: { rel_path: null, content_sha256: null, size_bytes: null, available: false },
          observed_evidence: false,
          evidence_note_is: "Sýnishorn: markteikningin er ekki í safninu.",
          reference_ids: [],
          source_page_uids: [],
          occurrence_count: 3,
        },
      ],
    },
  };
  return {
    ...contract,
    findings: [...contract.findings, synthetic as unknown as ReviewContract["findings"][number]],
  };
}

/** Build a minimal single-page PDF so the viewer has something to render. */
function blankSheetPdf(width: number, height: number): ArrayBuffer {
  const ops: string[] = [];
  ops.push("0.85 w", "0.72 0.72 0.72 RG");
  ops.push("8 8 " + (width - 16) + " " + (height - 16) + " re S");
  ops.push("0.9 w", "0.9 0.9 0.9 RG");
  for (let x = 40; x < width - 40; x += 80) ops.push(`${x} 40 m ${x} ${height - 40} l S`);
  for (let y = 40; y < height - 40; y += 80) ops.push(`40 ${y} m ${width - 40} ${y} l S`);
  ops.push("0.4 0.4 0.4 RG", "1.5 w");
  ops.push(`${width - 320} 20 ${300} ${120} re S`);
  const content = ops.join("\n");
  const objects: string[] = [];
  objects.push("<< /Type /Catalog /Pages 2 0 R >>");
  objects.push("<< /Type /Pages /Kids [3 0 R] /Count 1 >>");
  objects.push(
    `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${width} ${height}] /Resources << /Font << >> >> /Contents 4 0 R >>`,
  );
  objects.push(`<< /Length ${content.length} >>\nstream\n${content}\nendstream`);

  let pdf = "%PDF-1.4\n";
  const offsets: number[] = [];
  objects.forEach((body, i) => {
    offsets.push(pdf.length);
    pdf += `${i + 1} 0 obj\n${body}\nendobj\n`;
  });
  const xrefStart = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n`;
  pdf += "0000000000 65535 f \n";
  for (const off of offsets) pdf += `${String(off).padStart(10, "0")} 00000 n \n`;
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefStart}\n%%EOF`;
  const bytes = new Uint8Array(pdf.length);
  for (let i = 0; i < pdf.length; i++) bytes[i] = pdf.charCodeAt(i) & 0xff;
  return bytes.buffer;
}

export function installDemoMode(): void {
  if (inTauri()) return;
  // eslint-disable-next-line no-console
  console.info("[demo] Tauri ekki tiltækt — notar sýnigögn.");

  const projects = demo.projects as unknown as Project[];
  const contract = missingDemoContract(
  longDemoContract(demo.contract as unknown as ReviewContract),
);
  const runStatus = demo.run_status as unknown as RunStatus;
  const settings = defaultSettings();

  // The demo mirrors the backend, which always ships a computed `cloud_consent`
  // with every project. Authorization toggles the first (DEMO21) project so the
  // authorized/stale UI can be exercised without relying on the GUI fallback.
  let cloudAuthorized = !!projects[0]?.cloud_authorized;
  const withConsent = (): Project[] =>
    projects.map((p, i) =>
      i === 0
        ? {
            ...p,
            cloud_authorized: cloudAuthorized,
            cloud_authorized_run: cloudAuthorized ? p.run_id : null,
            cloud_consent: cloudAuthorized ? "authorized" : "required",
          }
        : p,
    );

  api.listProjects = async () => withConsent();
  api.getSettings = async () => settings;
  api.saveSettings = async (s) => Object.assign(settings, s);
  api.getAiSettings = async () => ({
    provider: "deepseek",
    model: "deepseek-v4.1-flash",
    model_label: "DeepSeek V4.1 Flash",
    source: "none",
    source_label: "",
    has_stored_key: false,
    has_env_key: false,
    connection_status: null,
    last_verified_at: null,
  });
  api.appInfo = async (): Promise<AppInfo> => ({
    app_data_dir: "C:\\Users\\demo\\AppData\\Roaming\\is.bimreview.teikningar",
    engine_data_root: "C:\\Users\\demo\\.teikningayfirferd\\engine",
    default_engine_data_dir: "C:\\Verkefni\\77031\\engine_data",
    settings,
  });
  api.diagnostics = async (): Promise<Diagnostics> => ({
    app_version: "0.5.0 (demo)",
    build_target: "x86_64-pc-windows-gnu",
    build_host: "x86_64-pc-windows-gnu",
    is_windows_gnu: true,
    webview2_loader_filename: "WebView2Loader.dll",
    debug_build: true,
    remote_debug_enabled: false,
    app_data_dir: "C:\\Users\\demo\\AppData\\Roaming\\is.bimreview.teikningar",
    engine_data_root: "C:\\Users\\demo\\.teikningayfirferd\\engine",
    python_path: "C:\\Python312\\python.exe (sýnishorn)",
    python_ok: true,
    bridge_script: "…\\desktop\\bridge\\bim_bridge.py",
    engine_dir: "…\\bim_review_engine",
    engine_importable: true,
    pymupdf_version: "1.27.2.3",
    spatial_engine_importable: true,
    shapely_version: "2.2.0/GEOS-3.14.1",
    geos_version: "3.14.1",
    engine_error: null,
    default_engine_data_dir: "C:\\Verkefni\\77031\\engine_data",
    startup_ok: true,
    startup_message_is: "Greiningarvélin er tiltæk.",
  });
  api.inspectFolder = async (folder): Promise<FolderInspection> => ({
    folder,
    pdf_count: projects[0].pdf_count,
    total_bytes: projects[0].pdf_total_bytes,
    files: [],
    unsupported: [],
    unsupported_count: 0,
    inaccessible: [],
    inaccessible_count: 0,
    subfolders: [],
    existing_registrations: [],
  });
  api.draftProject = async (folder): Promise<ProjectDraft> => ({
    source_root: folder,
    pdf_count: projects[0].pdf_count,
    total_bytes: projects[0].pdf_total_bytes,
    sampled: [],
    fields: [
      { key: "project", label_is: "Heiti verkefnis", value: "DEMO21", confidence: 0.85, sources: [{ rel_path: "77031-TC-902-20000-1-10-A41.pdf", page_index: 0, text: "DEMO21", x0: 0, y0: 0, x1: 0, y1: 0 }], conflicts: [], complete: true },
      { key: "project_number", label_is: "Verknúmer", value: "77031", confidence: 0.85, sources: [{ rel_path: "77031-TC-902-20000-1-10-A41.pdf", page_index: 0, text: "77031", x0: 0, y0: 0, x1: 0, y1: 0 }], conflicts: [], complete: true },
      { key: "discipline", label_is: "Fagsvið / AD", value: "Burðarvirki", confidence: 0.6, sources: [], conflicts: ["90200"], complete: false },
    ],
    drawing_numbers: [],
    warnings: [],
    ai_used: false,
    ai_note: null,
  });
  api.setCloudAuthorization = async (_id, authorized) => {
    cloudAuthorized = authorized;
    // Mirror the backend: the returned project (and any later listProjects call)
    // carries the computed consent state.
    return withConsent()[0];
  };
  api.visualStatus = async (): Promise<VisualStatus> => ({ run_id: projects[0].run_id, visual_run_id: null, status: "not_started" });
  api.projectVerify = async () => ({ folder_exists: true, ok: true });
  api.relinkProject = async () => ({ ok_all: true, total: 116 });
  api.listEngineRuns = async (dir): Promise<EngineRunsResponse> => ({
    data_dir: dir,
    db_path: `${dir}\\bim_review.sqlite3`,
    db_exists: true,
    runs: [
      {
        run_id: contract.run.run_id,
        status: contract.run.status,
        source_root: contract.run.source_root,
        created_at: "2026-10-08T20:18:26Z",
        started_at: "2026-10-08T20:18:27Z",
        completed_at: "2026-10-08T21:12:00Z",
        total_files: contract.run.total_files,
        total_pages: contract.run.total_pages,
        notes: null,
        page_states: { extracted: contract.run.total_pages },
        counts: { total: contract.counts.total, phase3: contract.counts.phase3, visual: 0, by_review_status: contract.counts.by_review_status, by_severity: contract.counts.by_severity },
      },
    ],
  });
  api.chooseFolder = async () => null;
  api.createProject = async (req) => ({ ...projects[0], id: "demo-new", name: req.name, folder: req.folder });
  api.importProject = async (req) => ({ ...projects[0], id: "demo-import", name: req.name, run_id: req.runId, engine_data_dir: req.engineDataDir });
  api.updateProject = async (req) => ({ ...projects[0], id: req.id, name: req.name, description: req.description });
  api.removeProject = async () => true;
  api.deleteProjectData = async () => ({ deleted: true, files_removed: 0, bytes_removed: 0, warnings: [] });
  api.scanOrphanedProjects = async () => ({ engine_data_root: "C:\\demo\\engine", candidates: [] });
  api.deleteOrphanedProjectData = async () => ({ deleted: true, files_removed: 0, bytes_removed: 0, warnings: [] });
  api.revealFolder = async () => undefined;
  api.readReviewContract = async () => contract;
  api.readDrawingEvidence = async () => ({ demo: true });
  api.resolveSource = async (_p, relPath): Promise<ResolvedFile> => ({
    status: "resolved",
    rel_path: relPath,
    abs_path: `C:\\Verkefni\\77031\\Drawings (images and pdf)\\${relPath}`,
    sha256: null,
    expected_sha256: null,
    project_root: "C:\\Verkefni\\77031",
    size_bytes: null,
    detail: "sýnishorn",
    ok: true,
  });
  api.readSourcePdf = async (_p, relPath): Promise<ArrayBuffer> => {
    const frame = contract.findings
      .flatMap((f) => [f.evidence.source, f.evidence.target])
      .find((s) => s?.pdf.rel_path === relPath)?.frame;
    const w = Number(frame?.page_rect?.[2] ?? 2384) || 2384;
    const hgt = Number(frame?.page_rect?.[3] ?? 1684) || 1684;
    return blankSheetPdf(Math.round(w), Math.round(hgt));
  };
  api.runStatus = async () => runStatus;
  api.startAnalysis = async (): Promise<JobState> => ({
    project_id: "demo",
    active: false,
    level: "grunn",
    phase: "Lokið",
    step: null,
    steps: ["extract", "index", "detect"],
    message: "Sýnishorn.",
    started_at: "2026-10-09T09:00:00Z",
    finished_at: "2026-10-09T09:00:05Z",
    error: null,
    completed_steps: ["extract", "index", "detect"],
    failed_step: null,
    visual_incomplete: false,
  });
  api.analysisJob = async () => null;
  api.stopAnalysis = async () => true;

  // Browser-check-only review stub. It mirrors the native response shape so the
  // production review view (including the optional note and active-list hiding)
  // can be exercised without a Tauri shell. `?reviewfail=1` simulates a refused
  // write; the view must leave its list and draft untouched in that case.
  const reviewEvents = new Map<string, ReviewEvent[]>();
  let reviewEventSeq = 1;
  const reviewFail = new URLSearchParams(window.location.search).get("reviewfail") === "1";
  const reviewKey = (kind: string, id: number) => `${kind}:${id}`;
  api.reviewFinding = async (req): Promise<ReviewMutationResult> => {
    if (reviewFail) throw new Error("Sýndarvilla: yfirferðarvistun tókst ekki.");
    const finding = contract.findings.find(
      (f) => f.kind === req.kind && f.finding_id === req.findingId,
    );
    if (!finding) throw new Error("Athugasemdin fannst ekki.");
    const key = reviewKey(req.kind, req.findingId);
    const nextNote = req.note?.trim() || null;
    const previousNote = finding.review_note ?? null;
    const previousStatus = finding.review_status;
    if (previousStatus === req.status && previousNote === nextNote) {
      throw new Error("ReviewConflictError: engin breyting á yfirferð");
    }
    const revision = Number(finding.review_revision ?? 0) + 1;
    const now = new Date().toISOString();
    const reviewer = "Sýnishorn";
    const event: ReviewEvent = {
      event_id: reviewEventSeq++,
      run_id: contract.run.run_id,
      finding_kind: req.kind,
      finding_id: req.findingId,
      visual_run_id: finding.visual_run_id ?? contract.visual_run_id ?? null,
      finding_fingerprint: finding.fingerprint ?? null,
      previous_status: previousStatus,
      new_status: req.status,
      previous_note: previousNote,
      note: nextNote,
      reviewed_by: reviewer,
      reviewed_at: now,
      expected_revision: req.expectedRevision ?? null,
      resulting_revision: revision,
      origin: "human_local",
      created_at: now,
    };
    const history = [...(reviewEvents.get(key) ?? []), event];
    reviewEvents.set(key, history);
    finding.review_status = req.status;
    finding.review_note = nextNote;
    finding.reviewed_by = reviewer;
    finding.reviewed_at = now;
    finding.review_revision = revision;
    const byStatus = contract.counts.by_review_status;
    byStatus[previousStatus] = Math.max(0, (byStatus[previousStatus] ?? 0) - 1);
    byStatus[req.status] = (byStatus[req.status] ?? 0) + 1;
    return {
      finding_kind: req.kind,
      finding_id: req.findingId,
      run_id: contract.run.run_id,
      visual_run_id: event.visual_run_id,
      previous_status: previousStatus,
      new_status: req.status,
      note: nextNote,
      reviewed_by: reviewer,
      reviewed_at: now,
      review_revision: revision,
      event_id: event.event_id,
      history,
      event_count: history.length,
    };
  };
  api.reviewFindingsBulk = async (req) => {
    if (reviewFail) throw new Error("Sýndarvilla: lotuyfirferð tókst ekki.");
    if (!req.items.length) throw new Error("Engin athugasemd valin.");
    const seen = new Set<string>();
    const nextNote = req.note?.trim() || null;
    // Preflight every item before mutating anything: the demo mirrors the
    // native all-or-nothing transaction.
    const plan = req.items.map((item) => {
      const key = reviewKey(item.kind, item.findingId);
      if (seen.has(key)) throw new Error("Athugasemd er tvítekin í lotunni.");
      seen.add(key);
      const finding = contract.findings.find(
        (f) => f.kind === item.kind && f.finding_id === item.findingId,
      );
      if (!finding) throw new Error("Athugasemdin fannst ekki.");
      if (
        item.expectedRevision !== null &&
        Number(finding.review_revision ?? 0) !== item.expectedRevision
      ) {
        throw new Error("ReviewConflictError: athugasemdin hefur breyst.");
      }
      const previousStatus = finding.review_status;
      const previousNote = finding.review_note ?? null;
      const changed = previousStatus !== req.status || previousNote !== nextNote;
      return { item, key, finding, previousStatus, previousNote, changed };
    });
    const now = new Date().toISOString();
    const reviewer = "Sýnishorn";
    const outcomes = plan.map(({ item, key, finding, previousStatus, previousNote, changed }) => {
      let revision = Number(finding.review_revision ?? 0);
      let eventId = 0;
      if (changed) {
        revision += 1;
        const event: ReviewEvent = {
          event_id: reviewEventSeq++,
          run_id: contract.run.run_id,
          finding_kind: item.kind,
          finding_id: item.findingId,
          visual_run_id: finding.visual_run_id ?? contract.visual_run_id ?? null,
          finding_fingerprint: finding.fingerprint ?? null,
          previous_status: previousStatus,
          new_status: req.status,
          previous_note: previousNote,
          note: nextNote,
          reviewed_by: reviewer,
          reviewed_at: now,
          expected_revision: item.expectedRevision ?? null,
          resulting_revision: revision,
          origin: "human_local",
          created_at: now,
        };
        const history = [...(reviewEvents.get(key) ?? []), event];
        reviewEvents.set(key, history);
        finding.review_status = req.status;
        finding.review_note = nextNote;
        finding.reviewed_by = reviewer;
        finding.reviewed_at = now;
        finding.review_revision = revision;
        eventId = event.event_id;
        const byStatus = contract.counts.by_review_status;
        byStatus[previousStatus] = Math.max(0, (byStatus[previousStatus] ?? 0) - 1);
        byStatus[req.status] = (byStatus[req.status] ?? 0) + 1;
      }
      return {
        finding_kind: item.kind,
        finding_id: item.findingId,
        run_id: contract.run.run_id,
        visual_run_id: finding.visual_run_id ?? contract.visual_run_id ?? null,
        previous_status: previousStatus,
        new_status: req.status,
        note: nextNote,
        reviewed_by: reviewer,
        reviewed_at: changed ? now : (finding.reviewed_at ?? now),
        review_revision: revision,
        event_id: eventId,
        changed,
      };
    });
    return {
      run_id: contract.run.run_id,
      new_status: req.status,
      note: nextNote,
      reviewed_by: reviewer,
      requested: req.items.length,
      changed: outcomes.filter((outcome) => outcome.changed).length,
      unchanged: outcomes.filter((outcome) => !outcome.changed).length,
      outcomes,
    };
  };
  api.reviewHistory = async (_projectId, kind, findingId): Promise<ReviewHistoryResponse> => {
    const events = reviewEvents.get(reviewKey(kind, findingId)) ?? [];
    return {
      run_id: contract.run.run_id,
      finding_kind: kind,
      finding_id: findingId,
      events,
      event_count: events.length,
    };
  };

  void str;
}
