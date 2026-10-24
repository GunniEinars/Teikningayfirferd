"""Phase 11 — the 116-document offline end-to-end integration rehearsal.

This harness answers a single question: *can the shipped product pipeline ingest
and analyse a realistic collection of 116 distinct engineering PDFs, produce
defensible candidate findings, keep genuine uncertainty visible, and terminate
predictably* — all offline, on disposable synthetic data, with no provider call?

It deliberately uses the **real** application components, not a re-implementation:

* ingestion — ``ProcessingController`` (``discovery`` hashing + extraction) and
  ``IndexingController`` (identities, markers, references, reconcile), exactly as
  ``run_pdf_run`` / the bridge drive them;
* deterministic detection — the production ``DetectionController``;
* the shipped engineering-skills stage — ``v2_qualification.run_v1_engineering_analysis``
  (which calls the real ``VisualController._run_engineering_skills``);
* the V2 specialist/orchestrator layer through the sanctioned **DEV runtime**
  (``run_v2_dev_analysis``) with the deterministic instrumented mock provider, to
  measure the accepted source-grounded grid-span reconciliation on raster-only
  sheets and the per-question coverage/unresolved accounting.

The provider is **substituted** by an instrumented deterministic mock; every other
stage is the integrated production code. ``live_requests`` stays 0 throughout.
Because the provider is deterministic, it is scripted with the expected reading for
each region (as any deterministic mock must be) — so this run proves the *pipeline*
given a perfect reader, not model perception; the raster reads deliberately use the
live mis-declaration shape so the engine's geometry-based span *reconstruction* is
the code path exercised.

Ground truth is defined here, before any analysis, and never enters the validator,
the adapter or the finding matcher; it only *scores* the outcome. No real drawing,
customer content, credential or installed database is touched, and the harness
refuses to operate inside any known production data root before it writes anything.

The measured report is written to ``snapshots/phase11-116/phase11-116-rehearsal.json``
by :func:`main`; :func:`run_rehearsal` returns the same dict for a test to assert.
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
import threading
import time
from pathlib import Path

from bim_engine.cross_drawing import build_cross_drawing_graph
from bim_engine.detection import DetectionController
from bim_engine.drawing_model import build_collection_model
from bim_engine.index_store import IndexStore
from bim_engine.storage import Database
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    run_v2_dev_analysis,
    run_v2_dev_rounds,
)
from bim_engine.v2_qualification import (
    GroundTruthCase,
    GroundTruthDiscrepancy,
    _false_positives,
    _recall,
    run_v1_engineering_analysis,
)

from tests._pdf_fixture import drawing_pdf, run_pdf_run
from tests._v2_binding_support import (
    AB_LABELS,
    AB_VALUE_PT,
    crop_bbox,
    norm,
)
from tests._v2_phase6_fixtures import scanned_from
from tests._v2_realistic_fixture import W, H, ident, realistic_dimension_pdf

REHEARSAL_VERSION = "1.0.0"
#: The exact document count this rehearsal is designed to exercise.
DOCUMENT_COUNT = 116
#: The mock is deterministic and only ever dispatches against these two regimes.
_ELEMENT = "GRID A-B"
#: The live mis-declaration shape the engine must reconcile from located geometry.
_LIVE_MIS_DECLARATION = "GRID 1 - B"

# ---------------------------------------------------------------------------
# The synthetic collection: 116 distinct engineering PDFs + planted ground truth
# ---------------------------------------------------------------------------


class _Collection:
    """The generated collection, its relationship graph and its ground truth."""

    def __init__(self) -> None:
        self.pdfs: dict[str, object] = {}
        self.kinds: dict[str, str] = {}
        self.edges: list[tuple[str, str]] = []
        self.discrepancies: list[GroundTruthDiscrepancy] = []
        #: the subset of plantings only a localized (raster) read can recover.
        self.raster_discrepancies: list[GroundTruthDiscrepancy] = []
        #: raster-only sheets that a localized read must recover: rel -> value.
        self.raster_values: dict[str, str] = {}
        #: the element declaration the scripted reader makes per raster sheet. A
        #: planted conflict uses the live mis-declaration shape (``GRID 1 - B``) so
        #: the engine must *reconstruct* the span from located labels; a matching
        #: control declares the span correctly.
        self.raster_declarations: dict[str, str] = {}
        self.unreadable: list[str] = []
        self._sheet = 0

    def _number(self) -> str:
        self._sheet += 1
        return ident(f"{20000 + self._sheet}")

    def _add(self, rel: str, kind: str, builder, *, raster: bool = False) -> None:
        self.pdfs[rel] = builder
        self.kinds[rel] = kind

    def native_pair(self, *, kind: str, prefix: str, value_a: str, value_b: str) -> None:
        a_rel = f"{prefix}-A.pdf"
        b_rel = f"{prefix}-B.pdf"
        na, nb = self._number(), self._number()
        self._add(a_rel, kind, lambda p, n=na, v=value_a: realistic_dimension_pdf(
            p, number=n, ab=v, bc="5000", cd="3000", detail="2600"))
        self._add(b_rel, kind, lambda p, n=nb, v=value_b: realistic_dimension_pdf(
            p, number=n, ab=v, bc="5000", cd="3000", detail="2600"))
        self.edges.append((a_rel, b_rel))
        if value_a != value_b:
            self.discrepancies.append(
                GroundTruthDiscrepancy(_ELEMENT, na, nb, (value_a, value_b))
            )

    def raster_pair(self, *, prefix: str, value_native: str, value_raster: str,
                    planted: bool) -> None:
        na, nb = self._number(), self._number()
        a_rel = f"{prefix}-N.pdf"
        # A scanned sheet carries no native text, so its drawing identity can only
        # come from its file name — the realistic convention for archived scans.
        b_rel = f"{nb}.pdf"
        self._add(a_rel, "raster_pair_native", lambda p, n=na, v=value_native:
                  realistic_dimension_pdf(p, number=n, ab=v, bc="5000", cd="3000",
                                          detail="2600"))
        self._add(b_rel, "raster_pair_scan", lambda p, n=nb, v=value_raster:
                  scanned_from(lambda q: realistic_dimension_pdf(
                      q, number=n, ab=v, bc="5000", cd="3000", detail="2600"),
                      p, deterministic=True))
        self.edges.append((a_rel, b_rel))
        self.raster_values[b_rel] = value_raster
        self.raster_declarations[b_rel] = (
            _LIVE_MIS_DECLARATION if planted else _ELEMENT
        )
        if planted:
            discrepancy = GroundTruthDiscrepancy(
                _ELEMENT, na, nb, (value_native, value_raster)
            )
            self.discrepancies.append(discrepancy)
            self.raster_discrepancies.append(discrepancy)

    def unrelated(self, *, prefix: str, n_sheets: int, base: int) -> None:
        for i in range(n_sheets):
            rel = f"{prefix}-{i:02d}.pdf"
            num = self._number()
            self._add(rel, "unrelated", lambda p, n=num, v=str(base + i * 5):
                      realistic_dimension_pdf(p, number=n, ab=v, bc="5000",
                                              cd="3000", detail="2600"))

    def ambiguous(self, *, prefix: str, n_sheets: int) -> None:
        # A combined/ambiguous quantity ("7200/7500") is quarantined, never compared.
        for i in range(n_sheets):
            rel = f"{prefix}-{i:02d}.pdf"
            num = self._number()
            self._add(rel, "ambiguous", lambda p, n=num: drawing_pdf(
                p, number=n, dimensions=((297.0, "7200/7500"),), deterministic=True))

    def blank_unreadable(self, *, prefix: str, n_sheets: int) -> None:
        from tests._pdf_fixture import blank_pdf

        for i in range(n_sheets):
            rel = f"{prefix}-{i:02d}.pdf"
            # Distinct page sizes keep each scan byte-unique, so the rehearsal
            # exercises three separate unreadable pages rather than one file that
            # content-deduplication would legitimately collapse.
            self._add(rel, "unreadable", lambda p, w=W + i: blank_pdf(
                p, width=w, height=H + i, deterministic=True))
            self.unreadable.append(rel)

    def equivalent_units(self, *, prefix: str) -> None:
        a_rel, b_rel = f"{prefix}-A.pdf", f"{prefix}-B.pdf"
        na, nb = self._number(), self._number()
        self._add(a_rel, "equivalent_units", lambda p, n=na: drawing_pdf(
            p, number=n, dimensions=((297.0, "7200"),), deterministic=True))
        self._add(b_rel, "equivalent_units", lambda p, n=nb: drawing_pdf(
            p, number=n, dimensions=((297.0, "7200 mm"),), deterministic=True))
        self.edges.append((a_rel, b_rel))

    def rotated(self, *, prefix: str) -> None:
        import fitz

        from tests._pdf_save import save_deterministic

        rel = f"{prefix}.pdf"
        num = self._number()

        def _build(p):
            drawing_pdf(p, number=num, dimensions=((297.0, "6400"),), deterministic=True)
            doc = fitz.open(str(p))
            try:
                doc[0].set_rotation(90)
                rot = p.with_suffix(".rot.pdf")
                save_deterministic(doc, rot)
            finally:
                doc.close()
            rot.replace(p)
            return p

        self._add(rel, "rotated", _build)


def build_collection_spec() -> _Collection:
    """The fixed 116-document collection: composition and planted ground truth."""
    c = _Collection()
    # 20 native conflict pairs (40 sheets) — must be surfaced deterministically.
    for i in range(20):
        c.native_pair(kind="native_conflict", prefix=f"NC-{i:02d}",
                      value_a=str(7000 + i * 10), value_b=str(7000 + i * 10 + 250))
    # 12 matching control pairs (24 sheets) — equal readings must NOT fire.
    for i in range(12):
        c.native_pair(kind="matching_control", prefix=f"MC-{i:02d}",
                      value_a=str(5000 + i * 10), value_b=str(5000 + i * 10))
    # 20 unrelated single sheets — no edge, so no cross-comparison.
    c.unrelated(prefix="UN", n_sheets=20, base=6200)
    # 8 raster-only conflict pairs (16 sheets) — recoverable only via a localized read.
    for i in range(8):
        c.raster_pair(prefix=f"RC-{i:02d}", value_native=str(8000 + i * 10),
                      value_raster=str(8000 + i * 10 + 300), planted=True)
    # 4 raster matching pairs (8 sheets) — equal on both sides, no finding.
    for i in range(4):
        c.raster_pair(prefix=f"RP-{i:02d}", value_native=str(4500 + i * 20),
                      value_raster=str(4500 + i * 20), planted=False)
    # 3 genuinely unreadable sheets, 2 ambiguous, 2 equivalent-units, 1 rotated.
    c.blank_unreadable(prefix="BL", n_sheets=3)
    c.ambiguous(prefix="AM", n_sheets=2)
    c.equivalent_units(prefix="EQ")
    c.rotated(prefix="ROT")
    return c


def _truth(c: _Collection) -> GroundTruthCase:
    return GroundTruthCase(
        name="phase11_116",
        discrepancies=tuple(c.discrepancies),
        non_discrepancy_elements=(_ELEMENT,),
        unreadable_pages=len(c.unreadable),
        expected_open_origins=("native_evidence_incomplete",),
    )


# ---------------------------------------------------------------------------
# Instrumented responder (deterministic; no network)
# ---------------------------------------------------------------------------


def _responder(uid_to_value: dict[str, str], uid_to_declaration: dict[str, str]):
    """A deterministic model-shaped responder keyed by the page being read.

    Overview reads answer weakly (a short label read from a whole page is
    quarantined); localized crop reads answer per the corrected contract — the
    value at the crop centre plus the two located bracketing axis labels. A planted
    conflict sheet is answered with the live *mis-declaration* shape (``GRID 1 - B``,
    mixing a section-marker numeral with axis A), so the engine must reconstruct the
    span from the located labels alone; a matching control declares the span
    correctly. Unknown pages (unreadable) answer no observations, honestly open.
    """

    def _respond(request):
        images = getattr(request, "images", ()) or ()
        if not images:
            return json.dumps({"observations": []})
        page = str(getattr(images[0], "page_uid", "") or "")
        value = uid_to_value.get(page)
        if value is None:
            return json.dumps({"observations": []})
        origin = str((getattr(request, "context", None) or {}).get("v2_origin") or "")
        if origin == "low_trust_observation":
            bbox = crop_bbox(*AB_VALUE_PT)
            obs = [{
                "observation_type": "dimension", "text_seen": value,
                "coordinate_space": "normalized", "x_norm": 0.5, "y_norm": 0.5,
                "element_identifier": uid_to_declaration.get(page, _ELEMENT),
                "property": "span_length", "unit": "mm",
                "evidence_text": f"{value} printed on its grid dimension line",
                "confidence": "high",
            }]
            for tok, pdf in AB_LABELS:
                x, y = norm(pdf, bbox)
                obs.append({
                    "observation_type": "visible_text", "text_seen": tok,
                    "coordinate_space": "normalized", "x_norm": x, "y_norm": y,
                    "evidence_text": f"grid axis label {tok}", "confidence": "high",
                })
            return json.dumps({"observations": obs})
        x, y = norm(AB_VALUE_PT, (0.0, 0.0, W, H))
        return json.dumps({"observations": [{
            "observation_type": "dimension", "text_seen": value,
            "coordinate_space": "normalized", "x_norm": x, "y_norm": y,
            "evidence_text": value, "confidence": "low",
        }]})

    return _respond


def _empty_responder(_request):
    return json.dumps({"observations": []})


# ---------------------------------------------------------------------------
# Rehearsal
# ---------------------------------------------------------------------------


def _source_hashes(root: Path) -> set[str]:
    """SHA-256 of every generated source PDF (distinctness evidence)."""
    import hashlib

    return {
        hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted((root / "src").glob("*.pdf"))
    }


def _dir_size(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def _table_count(db: Database, table: str, run_id: str, key: str = "run_id") -> int:
    try:
        row = db.conn.execute(
            f"SELECT COUNT(*) AS c FROM {table} WHERE {key} = ?", (run_id,)
        ).fetchone()
        return int(row["c"]) if row else 0
    except sqlite3.Error:
        return 0


def _total_count(db: Database, table: str) -> int:
    try:
        row = db.conn.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()
        return int(row["c"]) if row else 0
    except sqlite3.Error:
        return 0


def _group_counts(db: Database, table: str, column: str, run_id: str) -> dict[str, int]:
    try:
        rows = db.conn.execute(
            f"SELECT {column} AS k, COUNT(*) AS c FROM {table} WHERE run_id = ? "
            f"GROUP BY {column}",
            (run_id,),
        ).fetchall()
        return {str(r["k"]): int(r["c"]) for r in rows}
    except sqlite3.Error:
        return {}


def _forbid_production_root(path: Path) -> None:
    """Refuse to write anywhere inside a known installed/portable production root.

    The harness creates files *before* the V2 DEV gate runs, so it must apply its
    own fail-closed guard first: the ``--work`` directory is a disposable synthetic
    root, and pointing it at (or inside) the installed, installed-DEV or portable
    data root would violate the repository's non-negotiable "do not modify installed
    data" rule. A root that merely *contains* a production root is refused too.
    """
    from bim_engine.v2_dev_runtime import _is_within, _production_data_roots

    resolved = path.expanduser().resolve()
    for production in _production_data_roots():
        if _is_within(resolved, production) or _is_within(production, resolved):
            raise AssertionError(
                f"refusing to run the 116-document rehearsal inside the production "
                f"data root {str(production)!r}; use a disposable synthetic directory"
            )


def _midflight_cancel_probe(root: Path, env: dict) -> dict:
    """Prove cooperative cancellation stops dispatch after the first call.

    Built on a *fresh* 2-sheet synthetic project (a real relationship plus one
    raster sheet) so a region is genuinely dispatchable, then the stop event is
    set from inside the responder's first call — the mid-flight path, not the
    trivial pre-set case.
    """
    from tests._v2_realistic_fixture import project_realistic_conflict

    probe = project_realistic_conflict(root / "cancel_probe")
    cancel = threading.Event()

    def _cancel_on_first(_request):
        cancel.set()
        return json.dumps({"observations": []})

    mock = InstrumentedMockProvider(responses={}, responder=_cancel_on_first)
    try:
        report = run_v2_dev_analysis(
            probe.db, probe.config, probe.run_id, provider=mock, env=env,
            render=True, localized_escalation=True, cancel_event=cancel,
        )
        return {
            "telemetry_calls": int(report.provider_telemetry.get("calls") or 0),
            "provider_requests": report.provider_requests,
            "live_requests": report.live_requests,
            "necessary_follow_ups": report.necessary_follow_ups,
            "stopped_after_first_call": len(mock.calls) == 1,
        }
    finally:
        probe.db.close()


def run_rehearsal(base: Path) -> dict:
    """Build, ingest and analyse the 116-document collection; return the report."""
    base = Path(base).resolve()
    _forbid_production_root(base)  # fail closed: never write into installed data
    root = base / "phase11_116"
    root.mkdir(parents=True, exist_ok=True)

    spec = build_collection_spec()
    if len(spec.pdfs) != DOCUMENT_COUNT:
        raise AssertionError(
            f"collection composition error: {len(spec.pdfs)} != {DOCUMENT_COUNT}"
        )
    truth = _truth(spec)

    started = time.perf_counter()
    db, cfg, run_id, mapping = run_pdf_run(root, spec.pdfs, edges=spec.edges)
    ingest_ms = (time.perf_counter() - started) * 1000.0

    uid_to_value = {mapping[rel]: value for rel, value in spec.raster_values.items()}
    uid_to_declaration = {
        mapping[rel]: decl for rel, decl in spec.raster_declarations.items()
    }
    env = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(root)}

    # -- production deterministic detection ---------------------------------
    detection = DetectionController(db, cfg).detect(run_id)

    # -- shipped V1 engineering-skills stage (deterministic, no provider) ---
    t0 = time.perf_counter()
    v1 = run_v1_engineering_analysis(db, cfg, run_id)
    v1_ms = (time.perf_counter() - t0) * 1000.0
    v1_recall = _recall(v1.findings, truth)
    v1_fp = _false_positives(v1.findings, truth)

    # -- V2 specialist/orchestrator layer via the DEV runtime ---------------
    # Pass 1 (overview) materializes weak readings; pass 2 (localized escalation)
    # crops and trusts them; pass 3 is an empty-responder replay.
    overview = run_v2_dev_analysis(
        db, cfg, run_id, provider=InstrumentedMockProvider(
            responses={}, responder=_responder(uid_to_value, uid_to_declaration)),
        env=env, render=True, localized_escalation=False,
    )
    localized = run_v2_dev_analysis(
        db, cfg, run_id, provider=InstrumentedMockProvider(
            responses={}, responder=_responder(uid_to_value, uid_to_declaration)),
        env=env, render=True, localized_escalation=True,
    )
    replay = run_v2_dev_analysis(
        db, cfg, run_id, provider=InstrumentedMockProvider(
            responses={}, responder=_empty_responder),
        env=env, render=True, localized_escalation=True,
    )

    # -- cancellation / bounded rounds / restart-replay ---------------------
    cancel_event = threading.Event()
    cancel_event.set()
    cancelled = run_v2_dev_analysis(
        db, cfg, run_id, provider=InstrumentedMockProvider(
            responses={}, responder=_empty_responder),
        env=env, render=True, localized_escalation=True, cancel_event=cancel_event,
    )
    bounded_rounds = run_v2_dev_rounds(
        db, cfg, run_id, provider=InstrumentedMockProvider(
            responses={}, responder=_empty_responder),
        max_rounds=5, env=env, resume=True,
    )

    # A genuine mid-flight cancel, on a fresh isolated probe project so a region
    # is actually dispatchable (the main run's regions are already resolved).
    midway = _midflight_cancel_probe(root, env)

    # -- measurements -------------------------------------------------------
    v2_findings = [f.to_dict() for f in localized.findings]
    v2_recall = _recall(localized.findings, truth)
    v2_fp = _false_positives(localized.findings, truth)
    replay_findings = [f.to_dict() for f in replay.findings]
    by_authority: dict[str, int] = {}
    for f in localized.findings:
        by_authority[f.evidence_class] = by_authority.get(f.evidence_class, 0) + 1

    collection_model = build_collection_model(db, run_id)
    graph = build_cross_drawing_graph(db, run_id)
    qc = localized.question_coverage or {}
    subjects = qc.get("subjects") or []

    # -- end-to-end reporting (the exact function the desktop shell calls) -----
    from bim_engine.report_pdf import ReportOptions, build_review_report_pdf
    from bim_engine.review_contract import build_review_contract

    contract = build_review_contract(db, run_id)
    t0 = time.perf_counter()
    report_result = build_review_report_pdf(
        db, run_id,
        options=ReportOptions(
            scope="all", include_confirmed=True, include_investigation=True,
            include_unreviewed=True, include_rejected=True, include_stale=True,
            include_evidence=False, max_evidence_images=0,
        ),
        output_path=root / "review-report.pdf",
    )
    report_path = root / "review-report.pdf"
    report_ms = (time.perf_counter() - t0) * 1000.0
    report_dict = report_result.to_dict()
    report_size = report_path.stat().st_size if report_path.exists() else 0

    durable_reads = db.conn.execute(
        "SELECT COUNT(*) AS c FROM v2_requirement_results WHERE run_id = ? "
        "AND skill_id = 'provider_visual_read' AND status = 'completed'",
        (run_id,),
    ).fetchone()["c"]

    wall_ms = (time.perf_counter() - started) * 1000.0
    db_bytes = sum(p.stat().st_size for p in (cfg.data_dir).rglob("*") if p.is_file())
    derived_counts = IndexStore(db).count_derived(run_id)

    report = {
        "type": "bim_review_engine.phase11_116_rehearsal",
        "rehearsal_version": REHEARSAL_VERSION,
        "synthetic": True,
        "confidential": False,
        "provider": "instrumented deterministic mock (no live call)",
        "live_calls": 0,
        "inventory": {
            "documents": len(spec.pdfs),
            "pages": len(mapping),
            "by_category": _counts(spec.kinds.values()),
            "relationship_edges": len(spec.edges) + derived_counts["view_reference_edges"],
            "page_relationship_edges": len(spec.edges),
            "view_reference_edges": derived_counts["view_reference_edges"],
            "unreadable_pages": len(spec.unreadable),
            "distinct_source_sha256": len(_source_hashes(root)),
            "all_source_distinct": len(_source_hashes(root)) == len(spec.pdfs),
        },
        "ingest": {
            "duration_ms": round(ingest_ms, 2),
            "run_files": _table_count(db, "run_files", run_id),
            "file_states": _group_counts(db, "run_files", "status", run_id),
            "text_spans": _total_count(db, "text_spans"),
            "drawing_identities": _table_count(db, "drawing_identities", run_id),
            "detection_findings": len(getattr(detection, "findings", ()) or ()),
        },
        "engineering_v1": {
            "duration_ms": round(v1_ms, 2),
            "native_reads": v1.native_reads,
            "findings": [f.to_dict() for f in v1.findings],
            "finding_count": len(v1.findings),
            "planted_discrepancies": len(truth.discrepancies),
            "recall": v1_recall,
            "false_positives": v1_fp,
            "has_coverage_ledger": bool(v1.coverage),
        },
        "engineering_v2": {
            "findings": v2_findings,
            "finding_count": len(v2_findings),
            "recall": v2_recall,
            "false_positives": v2_fp,
            "by_authority_class": dict(sorted(by_authority.items())),
            "planted_raster_discrepancies": len(spec.raster_discrepancies),
            "raster_recall": _recall(localized.findings, GroundTruthCase(
                name="raster", discrepancies=tuple(spec.raster_discrepancies))),
            "pipeline_diagnostics": (
                localized.pipeline_diagnostics or {}
            ).get("counts", {}),
        },
        "termination": {
            "overview": _pass_summary(overview),
            "localized": _pass_summary(localized),
            "replay": {
                **_pass_summary(replay),
                "findings_identical_to_localized": replay_findings == v2_findings,
            },
            "cancelled": {
                **_pass_summary(cancelled),
                "dispatched_nothing": cancelled.provider_requests == 0,
                "telemetry_calls": int(cancelled.provider_telemetry.get("calls") or 0),
            },
            "midway_cancel": midway,
            "bounded_rounds": {
                "rounds_run": len(bounded_rounds),
                "max_rounds": 5,
                "bounded": len(bounded_rounds) <= 5,
                "open_questions_per_round": [
                    len(rp.open_questions) for rp in bounded_rounds],
                "provider_requests_per_round": [
                    rp.provider_requests for rp in bounded_rounds],
                "telemetry_calls_per_round": [
                    int(rp.provider_telemetry.get("calls") or 0)
                    for rp in bounded_rounds],
            },
        },
        "coverage": {
            "subjects_total": len(subjects),
            "subjects_resolved": sum(
                1 for s in subjects if str(s.get("status")) == "resolved"),
            "subjects_unresolved": sum(
                1 for s in subjects if str(s.get("status")) != "resolved"),
            "unresolved_mandatory_questions": int(qc.get("unresolved_mandatory") or 0),
            "coverage_complete": bool(qc.get("complete")),
            "open_question_origins": sorted(
                {str(q["origin"]) for q in localized.open_questions}),
            "open_question_pages": sorted(
                {str(q["page_uid"]) for q in localized.open_questions if q.get("page_uid")}),
            "engineering_complete": localized.engineering_complete,
        },
        "provider_budget": {
            "live_requests": localized.live_requests,
            "provider_live": localized.provider_live,
            "provider_requests_localized": localized.provider_requests,
            "provider_outcomes": dict(localized.provider_outcomes),
            "durable_provider_reads_committed": int(durable_reads),
            "no_duplicate_dispatch": replay.provider_requests == 0,
        },
        "durable_reconciliation": {
            "task_counts": dict(localized.durable_counts),
            "provider_reads_committed": int(durable_reads),
            "overview_requests": overview.provider_requests,
            "localized_requests": localized.provider_requests,
            "dispatched_total": (
                overview.provider_requests + localized.provider_requests
            ),
            "telemetry_calls_total": (
                int(overview.provider_telemetry.get("calls") or 0)
                + int(localized.provider_telemetry.get("calls") or 0)
            ),
            "reconciled": int(durable_reads) == (
                overview.provider_requests + localized.provider_requests
            ),
            "attempts_reconciled": (
                int(overview.provider_telemetry.get("calls") or 0)
                + int(localized.provider_telemetry.get("calls") or 0)
            ) == (
                overview.provider_requests + localized.provider_requests
                + sum(v for k, v in overview.provider_outcomes.items()
                      if k != "dispatched")
                + sum(v for k, v in localized.provider_outcomes.items()
                      if k != "dispatched")
            ),
        },
        "report": {
            "contract_findings": contract["counts"]["total"],
            "contract_inventory_files": contract["inventory"]["total_files"],
            "duration_ms": round(report_ms, 2),
            "page_count": int(report_dict.get("page_count") or 0),
            "included_findings": int(report_dict.get("included_findings") or 0),
            "excluded_findings": int(report_dict.get("excluded_findings") or 0),
            "sha256": report_dict.get("sha256"),
            "size_bytes": int(report_size),
            "buckets": report_dict.get("buckets"),
        },
        "resources": {
            "wall_ms": round(wall_ms, 2),
            "data_dir_bytes": db_bytes,
            "db_bytes": (
                Path(cfg.db_path).stat().st_size if Path(cfg.db_path).exists() else 0
            ),
            "cpu_memory_note": "CPU/RSS not sampled in-process; wall time and on-disk "
                               "growth are the recorded resource signals.",
            "collection": _collection_summary(
                collection_model, graph, db, run_id),
        },
        "ground_truth": {
            "discrepancies": len(truth.discrepancies),
            "unreadable_pages": truth.unreadable_pages,
            "expected_open_origins": list(truth.expected_open_origins),
        },
        "limitations": [
            "The provider is a deterministic mock; mock accuracy does not predict "
            "DeepSeek accuracy.",
            "Only natively-readable and model-localized discrepancies are compared; "
            "a conflict visible only in an unreadable scan stays an open question.",
            "The V2 layer is off the production path; this rehearsal drives it "
            "through the sanctioned, synthetic-only DEV runtime.",
        ],
    }
    db.close()
    return report


def _counts(values) -> dict[str, int]:
    out: dict[str, int] = {}
    for v in values:
        out[str(v)] = out.get(str(v), 0) + 1
    return dict(sorted(out.items()))


def _pass_summary(report) -> dict:
    return {
        "provider_requests": report.provider_requests,
        "necessary_follow_ups": report.necessary_follow_ups,
        "rendered_regions": report.rendered_regions,
        "unrenderable_regions": len(report.unrenderable_regions),
        "live_requests": report.live_requests,
        "provider_live": report.provider_live,
        "open_questions": len(report.open_questions),
        "engineering_complete": report.engineering_complete,
        "provider_telemetry": dict(report.provider_telemetry),
    }


def _collection_summary(collection, graph, db: Database, run_id: str) -> dict:
    return {
        "drawings": len(getattr(collection, "drawings", ()) or ()),
        "resolved_page_pairs": len(graph.resolved_page_pairs()),
        "relationship_edges": len(getattr(graph, "relationships", ()) or ()),
        "identity_agreement": _group_counts(
            db, "drawing_identities", "agreement", run_id),
    }


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="phase116_rehearsal")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--work", type=Path, default=None)
    args = parser.parse_args(argv)

    work = args.work or Path(tempfile.mkdtemp(prefix="phase116_"))
    work.mkdir(parents=True, exist_ok=True)
    report = run_rehearsal(work)

    out = args.out
    if out is None:
        out = (
            Path(__file__).resolve().parents[2]
            / "snapshots" / "phase11-116" / "phase11-116-rehearsal.json"
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "out": str(out),
        "documents": report["inventory"]["documents"],
        "v1_recall": report["engineering_v1"]["recall"],
        "v1_fp": report["engineering_v1"]["false_positives"],
        "v2_recall": report["engineering_v2"]["recall"],
        "v2_fp": report["engineering_v2"]["false_positives"],
        "live_calls": report["live_calls"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
