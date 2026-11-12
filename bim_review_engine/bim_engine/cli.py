"""Command-line interface for the BIM drawing ingestion engine."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from .config import Config, default_data_dir
from .constants import INDEX_RULE_VERSION, REVIEW_STATUSES, RUN_FAILED
from .controller import ManifestChangedError, ProcessingController, RunNotFoundError
from .detection import DetectionController, DetectionRunNotFoundError, NotIndexedError
from .deepseek import (
    DEEPSEEK_BASE_URL,
    DEEPSEEK_DETAIL_LEVELS,
    DEEPSEEK_MODEL_ID,
    DEEPSEEK_REASONING_EFFORTS,
)
from .envloader import load_default_env
from .findings_report import (
    build_finding_candidates,
    build_rule_coverage,
    export_detection_report_alias,
    export_finding_reports,
    export_rule_coverage,
    finding_detail_json,
    render_findings_human,
    render_rule_coverage_human,
)
from .findings_store import FindingsStore
from .indexing import IndexingController, IndexRunNotFoundError
from .index_store import IndexStore
from .reporting import (
    build_coverage,
    build_index_coverage,
    export_index_reports,
    export_reports,
    render_human,
    render_index_human,
)
from .storage import Database
from .vision import (
    ScriptedVisionProvider,
    VisionConfig,
    VisionConfigError,
    build_provider,
    load_vision_config,
)
from .benchmark import (
    DEFAULT_MAX_COST,
    DEFAULT_MAX_REQUESTS,
    export_report,
    run_benchmark,
)
from .benchmark_fixtures import (
    live_extraction_cases,
    reference_responders,
    synthetic_cases,
)
from .visual_controller import (
    NotVisualizableError,
    VisualController,
    VisualRunBlockedError,
    VisualRunNotFoundError,
)
from .visual_planning import VisualBudget, budget_exceeded
from .visual_reporting import (
    build_visual_coverage,
    build_visual_report,
    export_visual_alias,
    export_visual_coverage,
    export_visual_reports,
    render_visual_coverage_human,
    render_visual_human,
    visual_finding_detail_json,
)
from .visual_store import VisualStore
from .constants import VIS_PHASE_COMPARE, VIS_PHASE_DISCOVERY, VIS_PHASE_FULL, VIS_PHASE_VERIFY
from .drawing_evidence import build_evidence_document
from .review_contract import build_review_contract
from .project_files import ProjectFileError, relink_source, resolve_source


def _make_config(args: argparse.Namespace) -> Config:
    data_dir = Path(args.data_dir) if getattr(args, "data_dir", None) else default_data_dir()
    offline_ocr = bool(getattr(args, "offline_ocr", False))
    return Config(
        data_dir=data_dir,
        source_root=getattr(args, "source", None),
        min_native_text_chars=getattr(args, "min_native_text_chars", 20) or 20,
        profile=getattr(args, "profile", None) or "auto",
        # The explicit source-analysis OCR activation switch. Offline Core 1
        # requires both the Stage 1 master flag and the Stage 3 fusion flag; this
        # single CLI switch is the documented qualification-mode opt-in for the
        # normal source pipeline. It never activates OCR in a frozen/installed
        # build (ocr_feature still enforces the qualification marker).
        ocr_experimental_enabled=offline_ocr,
        ocr_fusion_enabled=offline_ocr,
        # Offline Core 1R: qualification mode also runs the existing
        # deterministic V1 type-level comparison, consuming only OCR-assisted
        # chains that native geometry, scale and element identity corroborate.
        ocr_engineering_comparison_enabled=offline_ocr,
        ocr_engineering_min_confidence=float(
            getattr(args, "ocr_engineering_min_confidence", 0.80) or 0.80
        ),
        # WP4A: bounded advisory local visual assistance. It is a separate
        # explicit switch and never selects a cloud provider.
        local_vlm_enabled=bool(getattr(args, "local_vlm", False)),
        local_vlm_manifest=getattr(args, "local_vlm_manifest", None),
        local_vlm_max_tasks=int(
            getattr(args, "local_vlm_max_tasks", None)
            if getattr(args, "local_vlm_max_tasks", None) is not None
            else 20
        ),
        local_vlm_per_page=int(
            getattr(args, "local_vlm_per_page", None)
            if getattr(args, "local_vlm_per_page", None) is not None
            else 1
        ),
        # CONSTRUCTION REVIEW-27: advisory raster apparatus evidence is part of
        # the explicit offline OCR profile only.
        raster_apparatus_enabled=offline_ocr,
    )


def _open(args: argparse.Namespace) -> tuple[Config, Database, ProcessingController]:
    cfg = _make_config(args)
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    controller = ProcessingController(db, cfg)
    return cfg, db, controller


def _open_readonly(args: argparse.Namespace) -> tuple[Config, Database | None]:
    """Open the engine database strictly read-only for a read-only contract.

    Unlike :func:`_open`, this never migrates the schema, never creates
    directories and never fabricates an empty database: a historical project is
    read exactly as-is (any schema version). ``review-contract`` and
    ``drawing-evidence`` are contracts, so reading them must not mutate the
    project. Returns ``(cfg, None)`` when no database exists or it cannot be
    opened read-only (a read must fail closed, never fall back to a write).
    """
    cfg = _make_config(args)
    if not cfg.db_path.exists():
        return cfg, None
    try:
        db = Database.open_readonly(cfg.db_path)
    except sqlite3.OperationalError as exc:
        print(
            f"ERROR: gagnagrunnurinn er ekki opnanlegur í lesham: {exc}",
            file=sys.stderr,
        )
        return cfg, None
    return cfg, db


def _reconfigure_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:  # pragma: no cover
        pass


def cmd_scan(args: argparse.Namespace) -> int:
    _, db, controller = _open(args)
    try:
        run_id = controller.create_run(args.source, notes=args.notes)
        status = controller.status(run_id)
        print(f"Scan complete. run_id = {run_id}")
        print(f"  source_root : {status['source_root']}")
        print(f"  files       : {status['total_files']}")
        print(f"  pages       : {status['total_pages']}")
        print(f"  file states : {status['file_states']}")
        print(f"  errors      : {status['errors']}")
        print(f"  manifest    : {status['source_root_hash']}")
        return 0
    finally:
        db.close()


def _finish(args: argparse.Namespace, db: Database, run_id: str, duration_s: float) -> int:
    json_path, txt_path = export_reports(
        db, run_id, _make_config(args).reports_dir, duration_s=duration_s
    )
    coverage = build_coverage(db, run_id, duration_s=duration_s)
    print(render_human(coverage))
    print(f"\nJSON report : {json_path}")
    print(f"Text report : {txt_path}")
    status = coverage["run"]["status"]
    if status == RUN_FAILED:
        return 2
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    _, db, controller = _open(args)
    try:
        outcome = controller.start_run(args.source, notes=args.notes, limit=args.limit)
        return _finish(args, db, outcome.run_id, outcome.duration_s)
    finally:
        db.close()


def cmd_resume(args: argparse.Namespace) -> int:
    _, db, controller = _open(args)
    try:
        outcome = controller.resume(args.run_id, limit=args.limit)
        return _finish(args, db, outcome.run_id, outcome.duration_s)
    except RunNotFoundError:
        print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
        return 1
    except ManifestChangedError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        print(
            "The source folder changed since this run was created. Start a new run "
            "with the 'run' command; unchanged content will be reused automatically.",
            file=sys.stderr,
        )
        return 3
    finally:
        db.close()


def cmd_status(args: argparse.Namespace) -> int:
    _, db, controller = _open(args)
    try:
        status = controller.status(args.run_id)
        print(json.dumps(status, ensure_ascii=False, indent=2, default=str))
        return 0
    except RunNotFoundError:
        print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_report(args: argparse.Namespace) -> int:
    cfg, db, _ = _open(args)
    try:
        run = db.get_run(args.run_id)
        if run is None:
            print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
            return 1
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            coverage = build_coverage(db, args.run_id)
            out.write_text(
                json.dumps(coverage, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"Wrote JSON coverage: {out}")
        json_path, txt_path = export_reports(db, args.run_id, cfg.reports_dir)
        print(render_human(build_coverage(db, args.run_id)))
        print(f"\nJSON report : {json_path}")
        print(f"Text report : {txt_path}")
        return 0
    finally:
        db.close()


def cmd_runs(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        runs = db.list_runs()
        if not runs:
            print("No runs recorded.")
            return 0
        for r in runs:
            counts = db.count_run_pages_by_status(r["run_id"])
            print(
                f"{r['run_id']}  status={r['status']:<10} files={r['total_files']:<4} "
                f"pages={r['total_pages']:<5} pages_states={counts}"
            )
            print(f"    source: {r['source_root']}")
        return 0
    finally:
        db.close()


def _print_index_outcome(outcome) -> None:
    print("=" * 72)
    print("PHASE 2 DRAWING INTELLIGENCE — INDEX")
    print("=" * 72)
    print(f"Run ID            : {outcome.run_id}")
    print(f"Status            : {outcome.status}")
    print(f"Pages total       : {outcome.pages_total}")
    print(f"Indexed (total)   : {outcome.indexed}")
    print(f"Indexed this call : {outcome.indexed_now}")
    print(f"Failed            : {outcome.failed}")
    print(f"Not indexed       : {outcome.pending}")
    print(f"Identities        : {outcome.identities}")
    print(f"Markers           : {outcome.markers}")
    print(f"References        : {outcome.references}")
    print(f"Graph edges       : {outcome.edges}")
    print(f"Duration          : {outcome.duration_s} s")
    print(f"Graph digest      : {outcome.digest}")
    print("=" * 72)


def _finish_index(args: argparse.Namespace, db: Database, outcome) -> int:
    cov = build_index_coverage(db, outcome.run_id, duration_s=outcome.duration_s)
    json_path, txt_path = export_index_reports(
        db, outcome.run_id, _make_config(args).reports_dir, duration_s=outcome.duration_s
    )
    print(render_index_human(cov))
    print(f"\nJSON report : {json_path}")
    print(f"Text report : {txt_path}")
    return 0 if outcome.failed == 0 else 2


def cmd_index(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        controller = IndexingController(db, _make_config(args))
        outcome = controller.index_run(args.run_id, limit=args.limit, do_reconcile=not args.no_reconcile)
        return _finish_index(args, db, outcome)
    except IndexRunNotFoundError:
        print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_reindex(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        controller = IndexingController(db, _make_config(args))
        controller.store.ensure_index_states(args.run_id, INDEX_RULE_VERSION)
        outcome = controller.reindex(args.run_id, limit=args.limit)
        return _finish_index(args, db, outcome)
    except IndexRunNotFoundError:
        print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_reconcile(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        controller = IndexingController(db, _make_config(args))
        result = controller.reconcile(args.run_id)
        status = controller.status(args.run_id)
        print("=" * 72)
        print("PHASE 2 — CROSS-DRAWING RECONCILIATION")
        print("=" * 72)
        print(f"Run ID            : {args.run_id}")
        print(f"References        : {result['references']}")
        print(f"Graph nodes/edges : {status['derived']['nodes']} / {status['derived']['edges']}")
        print(f"Resolution states : {status['resolution_states']}")
        print(f"Graph digest      : {status['digest']}")
        json_path, txt_path = export_index_reports(
            db, args.run_id, _make_config(args).reports_dir
        )
        print(f"\nJSON report : {json_path}")
        print(f"Text report : {txt_path}")
        return 0
    except IndexRunNotFoundError:
        print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_index_status(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        controller = IndexingController(db, _make_config(args))
        print(json.dumps(controller.status(args.run_id), ensure_ascii=False, indent=2, default=str))
        return 0
    except IndexRunNotFoundError:
        print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
        return 1
    finally:
        db.close()


def _reference_rows(db: Database, run_id: str, filter_text: str | None, only_unresolved: bool):
    sql = (
        "SELECT rf.rel_path, r.reference_type, r.normalized_identifier, r.resolution_status, "
        "r.candidate_count, r.is_self_reference, mk.marker_label, mk.marker_kind, r.context_text "
        'FROM "references" r '
        "LEFT JOIN run_pages rp ON rp.run_id = r.run_id AND rp.page_uid = r.page_uid "
        "LEFT JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "LEFT JOIN markers mk ON mk.marker_id = r.marker_id "
        "WHERE r.run_id = ?"
    )
    params: list = [run_id]
    if filter_text:
        sql += " AND (rf.rel_path LIKE ? OR r.normalized_identifier LIKE ?)"
        params.extend([f"%{filter_text}%", f"%{filter_text}%"])
    if only_unresolved:
        sql += " AND r.resolution_status NOT IN ('resolved_unique','resolved_self')"
    sql += " ORDER BY rf.rel_path, r.reference_id"
    return db.conn.execute(sql, tuple(params)).fetchall()


def cmd_refs(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        rows = _reference_rows(db, args.run_id, args.drawing, only_unresolved=False)
        print(f"{len(rows)} reference(s):")
        for r in rows:
            marker = f"marker={r['marker_label']!r}({r['marker_kind']})" if r["marker_label"] else "marker=-"
            print(
                f"  [{r['reference_type']:<18}] {r['normalized_identifier']:<32} "
                f"{r['resolution_status']:<16} {marker}  <- {r['rel_path']}"
            )
        return 0
    finally:
        db.close()


def cmd_unresolved(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        rows = _reference_rows(db, args.run_id, args.drawing, only_unresolved=True)
        print(f"{len(rows)} unresolved/ambiguous reference(s):")
        for r in rows:
            marker = f"marker={r['marker_label']!r}" if r["marker_label"] else "marker=-"
            print(
                f"  [{r['reference_type']:<18}] {r['normalized_identifier']:<34} "
                f"{r['resolution_status']:<16} cand={r['candidate_count']} {marker}  <- {r['rel_path']}"
            )
        return 0
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Phase 3 commands
# ---------------------------------------------------------------------------


def cmd_detect(args: argparse.Namespace) -> int:
    cfg, db, _ = _open(args)
    try:
        controller = DetectionController(db, cfg)
        outcome = controller.detect(
            args.run_id,
            rule_ids=args.rule,
            force=args.force,
            limit=args.limit,
            detection_id=args.detection_id,
            resume=args.resume,
            notes=args.notes,
        )
        report = build_finding_candidates(db, args.run_id, detection_id=outcome.detection_id)
        json_path, txt_path = export_finding_reports(
            db, args.run_id, cfg.reports_dir, detection_id=outcome.detection_id
        )
        export_rule_coverage(db, args.run_id, cfg.reports_dir, detection_id=outcome.detection_id)
        export_detection_report_alias(db, args.run_id, cfg.reports_dir, detection_id=outcome.detection_id)
        print(render_findings_human(report))
        print(f"\nJSON report : {json_path}")
        print(f"Text report : {txt_path}")
        if outcome.rules_failed:
            return 2
        return 0
    except DetectionRunNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except NotIndexedError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 4
    except KeyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_detections(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        store = FindingsStore(db)
        if db.get_run(args.run_id) is None:
            print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
            return 1
        dets = store.list_detections(args.run_id)
        if not dets:
            print("No detection passes recorded.")
            return 0
        for d in dets:
            print(
                f"{d['detection_id']}  status={d['status']:<22} rules={d['rule_set_version']}  "
                f"started={d['started_at']}  completed={d['completed_at']}"
            )
        return 0
    finally:
        db.close()


def cmd_findings(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        store = FindingsStore(db)
        rows = store.list_findings(
            args.run_id,
            rule_id=args.rule,
            severity=args.severity,
            confidence=args.confidence,
            review_status=args.review_status,
            group_key=args.group,
            limit=args.limit,
        )
        print(f"{len(rows)} finding(s):")
        for r in rows:
            print(
                f"  [{r['finding_id']:<4}] {r['rule_id']:<6} {r['severity']:<7} "
                f"{r['confidence']:<24} review={r['review_status']:<10} {r['title_is']}"
            )
            print(f"           {r['summary_is']}")
        return 0
    finally:
        db.close()


def cmd_finding(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        payload = finding_detail_json(db, args.finding_id)
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return 0
    except KeyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_rule_coverage(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        cov = build_rule_coverage(db, args.run_id, detection_id=args.detection_id)
        cfg = _make_config(args)
        json_path, txt_path = export_rule_coverage(
            db, args.run_id, cfg.reports_dir, detection_id=args.detection_id
        )
        print(render_rule_coverage_human(cov))
        print(f"\nJSON report : {json_path}")
        print(f"Text report : {txt_path}")
        return 0
    except KeyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_export_findings(args: argparse.Namespace) -> int:
    cfg, db, _ = _open(args)
    try:
        report = build_finding_candidates(db, args.run_id, detection_id=args.detection_id)
        if args.out:
            out = Path(args.out)
        else:
            out = cfg.reports_dir / f"{args.run_id}_finding_candidates.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Wrote {len(report['candidates'])} candidate finding(s) to: {out}")
        return 0
    except KeyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_review_finding(args: argparse.Namespace) -> int:
    from .constants import REVIEW_KIND_PHASE3
    from .review_mutation import (
        ReviewError,
        apply_review,
        local_reviewer_identity,
    )

    _, db, _ = _open(args)
    try:
        store = FindingsStore(db)
        row = store.get_finding(args.finding_id)
        if row is None:
            print(f"ERROR: finding not found: {args.finding_id}", file=sys.stderr)
            return 1
        reviewed_by = args.reviewed_by or local_reviewer_identity()
        try:
            outcome = apply_review(
                db,
                run_id=row["run_id"],
                finding_kind=REVIEW_KIND_PHASE3,
                finding_id=args.finding_id,
                new_status=args.status,
                note=args.note,
                reviewed_by=reviewed_by,
                expected_revision=getattr(args, "expected_revision", None),
            )
        except ReviewError as exc:
            print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        print(
            f"Finding {args.finding_id} review_status set to '{args.status}' "
            f"(revision {outcome.review_revision}, review_events event {outcome.event_id})."
        )
        return 0
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Phase 4 commands
# ---------------------------------------------------------------------------


def _vision_config_from_args(args: argparse.Namespace) -> VisionConfig:
    overrides: dict = {}
    for key in ("provider", "model", "base_url"):
        value = getattr(args, key, None)
        if value:
            overrides[key] = value
    if getattr(args, "authorize", False):
        overrides["authorized"] = True
    if getattr(args, "authorize_collection", False):
        overrides["collection_authorized"] = True
    if getattr(args, "reasoning_effort", None):
        overrides["reasoning_effort"] = args.reasoning_effort
    if getattr(args, "thinking", None) is not None:
        overrides["thinking"] = args.thinking
    if getattr(args, "image_detail", None):
        overrides["image_detail"] = args.image_detail
    if getattr(args, "no_json_mode", False):
        overrides["json_mode"] = False
    if getattr(args, "no_adaptive_tiling", False):
        overrides["adaptive_tiling"] = False
    if getattr(args, "provider_retries", None) is not None:
        overrides["max_retries"] = args.provider_retries
    for key in ("dpi", "max_pixels", "timeout_s", "max_output_tokens", "context_pt"):
        value = getattr(args, key, None)
        if value is not None:
            overrides[key] = value
    return load_vision_config(getattr(args, "vision_config", None), overrides)


def _budget_from_args(args: argparse.Namespace) -> VisualBudget:
    return VisualBudget(
        max_tasks=getattr(args, "max_tasks", None),
        max_pages=getattr(args, "max_pages", None),
        max_images=getattr(args, "max_images", None),
        max_input_tokens=getattr(args, "max_input_tokens", None),
        max_output_tokens=getattr(args, "max_budget_output_tokens", None),
        max_cost=getattr(args, "max_cost", None),
        max_retries=getattr(args, "max_retries", 1) or 1,
        max_concurrency=getattr(args, "max_concurrency", 1) or 1,
    )


def _make_visual_controller(db: Database, cfg, args):
    vcfg = _vision_config_from_args(args)
    try:
        provider = build_provider(vcfg)
    except VisionConfigError as exc:
        print(f"ERROR: invalid vision configuration: {exc}", file=sys.stderr)
        return None, None
    controller = VisualController(db, cfg, vision_config=vcfg, provider=provider)
    return controller, vcfg


def cmd_visual_plan(args: argparse.Namespace) -> int:
    cfg, db, _ = _open(args)
    try:
        controller, vcfg = _make_visual_controller(db, cfg, args)
        if controller is None:
            return 1
        budget = _budget_from_args(args)
        vrid, tasks, estimate = controller.plan(
            args.run_id, phase=args.phase, budget=budget,
            limit_pages=args.limit_pages, limit_tasks=args.limit,
            detection_id=args.detection_id, finding_ids=args.finding_id,
            notes=args.notes,
        )
        over = budget_exceeded(estimate, {}, budget)
        print("=" * 72)
        print("PHASE 4 — VISUAL ANALYSIS PLAN (dry planning, no model calls)")
        print("=" * 72)
        print(f"Run ID            : {args.run_id}")
        print(f"Visual run ID     : {vrid}")
        print(f"Phase             : {args.phase}")
        print(f"Provider          : {vcfg.provider} (configured={vcfg.is_configured}, "
              f"authorized={vcfg.authorized})")
        print(f"Tasks planned     : {estimate.tasks}")
        print(f"  distinct pages  : {estimate.pages}")
        print(f"  overviews       : {estimate.overviews}")
        print(f"  tiles           : {estimate.tiles}")
        print(f"  regions         : {estimate.regions}")
        print(f"  verifications   : {estimate.verifications}")
        print(f"  comparisons     : {estimate.comparisons}")
        print(f"  extractions     : {estimate.extractions}")
        print(f"Images (est.)     : {estimate.images}")
        print(f"Input tokens (est): {estimate.est_input_tokens}")
        print(f"Output tokens (est): {estimate.est_output_tokens}")
        print(f"Cost (est.)       : {estimate.est_cost} {estimate.currency or ''}")
        print(f"Queued tasks      : {len(tasks)} persisted (safe to run or resume later)")
        if over:
            print("\nBUDGET WARNING: " + "; ".join(over))
        else:
            print("\nBudget             : within configured limits")
        print("=" * 72)
        return 0
    except VisualRunNotFoundError:
        print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
        return 1
    except NotVisualizableError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 4
    finally:
        db.close()


def _print_visual_outcome(outcome) -> None:
    print("=" * 72)
    print("PHASE 4 — VISUAL ANALYSIS OUTCOME")
    print("=" * 72)
    for key in (
        "visual_run_id", "run_id", "phase", "status", "provider", "model",
        "is_live", "authorized", "dry_run", "blocked_reason",
    ):
        print(f"{key:<18}: {outcome.to_dict().get(key)}")
    t = outcome.to_dict()["tasks"]
    print(f"tasks             : total={t['total']} completed={t['completed']} "
          f"failed={t['failed']} skipped={t['skipped']} pending={t['pending']}")
    print(f"observations      : {outcome.observations}  potential={outcome.potential_inconsistencies}")
    print(f"verifications     : {outcome.verifications}  comparisons={outcome.comparisons}")
    print(f"new visual findings: {outcome.new_findings}")
    print(f"coverage          : {outcome.coverage}")
    print(f"usage             : {outcome.usage}")
    print(f"duration          : {outcome.duration_s} s")
    print("=" * 72)


def _do_visual_run(args: argparse.Namespace, *, resume: bool, dry_run: bool) -> int:
    cfg, db, _ = _open(args)
    try:
        controller, vcfg = _make_visual_controller(db, cfg, args)
        if controller is None:
            return 1
        if not dry_run and not vcfg.is_configured:
            print(
                "ERROR: no visual model provider is configured. Set --provider (and "
                "credentials/authorization) before running a live visual analysis.",
                file=sys.stderr,
            )
            return 3
        outcome = controller.run(
            args.run_id,
            visual_run_id=getattr(args, "visual_run_id", None),
            phase=args.phase, budget=_budget_from_args(args), limit=args.limit,
            detection_id=getattr(args, "detection_id", None),
            finding_ids=getattr(args, "finding_id", None),
            resume=resume, notes=getattr(args, "notes", None), dry_run=dry_run,
            allow_unbounded=bool(getattr(args, "allow_unbounded", False)),
        )
        _print_visual_outcome(outcome)
        if outcome.status == "blocked":
            print(f"\nBLOCKED: {outcome.blocked_reason}", file=sys.stderr)
            return 3
        if outcome.status == "completed_with_failures":
            return 2
        return 0
    except VisualRunNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except VisualRunBlockedError as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 3
    except NotVisualizableError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 4
    finally:
        db.close()


def cmd_visual_run(args: argparse.Namespace) -> int:
    return _do_visual_run(args, resume=False, dry_run=False)


def cmd_visual_dry_run(args: argparse.Namespace) -> int:
    return _do_visual_run(args, resume=False, dry_run=True)


def cmd_visual_resume(args: argparse.Namespace) -> int:
    return _do_visual_run(args, resume=True, dry_run=False)


def cmd_visual_verify(args: argparse.Namespace) -> int:
    args.phase = VIS_PHASE_VERIFY
    return _do_visual_run(args, resume=False, dry_run=False)


def cmd_visual_status(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        controller, _vcfg = _make_visual_controller(db, cfg=_make_config(args), args=args)
        if controller is None:
            return 1
        print(json.dumps(
            controller.status(args.run_id, getattr(args, "visual_run_id", None)),
            ensure_ascii=False, indent=2, default=str,
        ))
        return 0
    except VisualRunNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_visual_observations(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        store = VisualStore(db)
        if db.get_run(args.run_id) is None:
            print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
            return 1
        vrun = store.get_visual_run(args.visual_run_id) if args.visual_run_id else store.latest_visual_run(args.run_id)
        if vrun is None:
            print("No visual run recorded.", file=sys.stderr)
            return 1
        rows = store.list_observations(vrun["visual_run_id"], page_uid=args.page, observation_type=args.type)
        if args.limit is not None:
            rows = rows[: args.limit]
        print(f"{len(rows)} observation(s) in {vrun['visual_run_id']}:")
        for r in rows:
            loc = ""
            if r["pdf_x0"] is not None:
                loc = f" @({r['pdf_x0']:.0f},{r['pdf_y0']:.0f})"
            print(
                f"  [{r['observation_id']:<5}] {r['observation_type']:<28} "
                f"valid={r['validation_status']:<32}"
            )
            text = (r["text_seen"] or r["explanation_is"] or "")[:90]
            if text:
                print(f"          {text}{loc}")
        return 0
    finally:
        db.close()


def cmd_visual_findings(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        store = VisualStore(db)
        if db.get_run(args.run_id) is None:
            print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
            return 1
        vrun = store.get_visual_run(args.visual_run_id) if args.visual_run_id else store.latest_visual_run(args.run_id)
        vrid = vrun["visual_run_id"] if vrun else None
        rows = store.list_visual_findings(args.run_id, vrid, category=args.category)
        print(f"{len(rows)} newly discovered visual finding(s):")
        for r in rows:
            dup = f" (duplicate of finding {r['duplicate_of_finding_id']})" if r["duplicate_of_finding_id"] else ""
            print(
                f"  [{r['visual_finding_id']:<4}] {r['severity']:<7} {r['category']:<30} "
                f"review={r['review_status']:<10}{dup}"
            )
            print(f"          {r['summary_is']}")
        return 0
    finally:
        db.close()


def cmd_visual_finding(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        print(json.dumps(
            visual_finding_detail_json(db, args.visual_finding_id),
            ensure_ascii=False, indent=2, default=str,
        ))
        return 0
    except KeyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_visual_export(args: argparse.Namespace) -> int:
    cfg, db, _ = _open(args)
    try:
        if db.get_run(args.run_id) is None:
            print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
            return 1
        vrid = args.visual_run_id
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            report = build_visual_report(db, args.run_id, vrid)
            out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Wrote visual report: {out}")
        json_path, txt_path = export_visual_reports(db, args.run_id, cfg.reports_dir, vrid)
        alias = export_visual_alias(db, args.run_id, cfg.reports_dir, vrid)
        cov_json, cov_txt = export_visual_coverage(db, args.run_id, cfg.reports_dir, vrid)
        print(render_visual_human(build_visual_report(db, args.run_id, vrid)))
        print(f"\nJSON report   : {json_path}")
        print(f"Text report   : {txt_path}")
        print(f"Run alias     : {alias}")
        print(f"Coverage JSON : {cov_json}")
        print(f"Coverage text : {cov_txt}")
        return 0
    except KeyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_visual_coverage(args: argparse.Namespace) -> int:
    cfg, db, _ = _open(args)
    try:
        if db.get_run(args.run_id) is None:
            print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
            return 1
        cov = build_visual_coverage(db, args.run_id, args.visual_run_id)
        json_path, txt_path = export_visual_coverage(db, args.run_id, cfg.reports_dir, args.visual_run_id)
        print(render_visual_coverage_human(cov))
        print(f"\nJSON report : {json_path}")
        print(f"Text report : {txt_path}")
        return 0
    except KeyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_visual_followups(args: argparse.Namespace) -> int:
    """Plan and enqueue higher-resolution follow-up inspection tasks.

    Offline: reads the latest visual pass, finds unreadable/failed/flagged
    regions and queues ``region_discovery`` tasks. No model call is made; the
    queued tasks run on the next ``visual-resume`` (within budget).
    """
    from .visual_planning import VisualPlanner

    cfg, db, _ = _open(args)
    try:
        store = VisualStore(db)
        if db.get_run(args.run_id) is None:
            print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
            return 1
        vrun = (
            store.get_visual_run(args.visual_run_id)
            if getattr(args, "visual_run_id", None)
            else store.latest_visual_run(args.run_id)
        )
        if vrun is None:
            print("ERROR: no visual run to extend.", file=sys.stderr)
            return 1
        vrid = vrun["visual_run_id"]
        tasks = VisualPlanner(db).plan_followup_inspection(
            args.run_id, vrid, limit=getattr(args, "limit", None)
        )
        inserted = store.enqueue_tasks(vrid, args.run_id, tasks)
        print(f"Planned {len(tasks)} follow-up region task(s); queued {inserted} new.")
        for t in tasks[:20]:
            print(f"  {t.task_kind:<18} page={t.page_uid} reason={t.context.get('followup_reason')}")
        if tasks:
            print("Run 'visual-resume' (with authorization) to execute them within budget.")
        return 0
    finally:
        db.close()


def cmd_visual_reconcile_followups(args: argparse.Namespace) -> int:
    """Reconcile pending follow-up tasks against the current eligibility policy.

    Read-only unless ``--apply`` is given. Reporting classifies every *pending*
    follow-up task by its recorded provenance; ``--apply`` cancels only the
    pending tasks the corrected policy no longer selects and records one
    auditable ``visual_followup_reconciled`` event. Completed/failed tasks and all
    evidence are never touched. No model call is made.
    """
    from .visual_planning import DEFAULT_FOLLOWUP_PER_PAGE_CAP, VisualPlanner

    cfg, db, _ = _open(args)
    try:
        store = VisualStore(db)
        if db.get_run(args.run_id) is None:
            print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
            return 1
        vrun = (
            store.get_visual_run(args.visual_run_id)
            if getattr(args, "visual_run_id", None)
            else store.latest_visual_run(args.run_id)
        )
        if vrun is None:
            print("ERROR: no visual run to reconcile.", file=sys.stderr)
            return 1
        vrid = vrun["visual_run_id"]
        cap = getattr(args, "per_page_cap", None)
        if cap is None:
            cap = DEFAULT_FOLLOWUP_PER_PAGE_CAP
        plan = VisualPlanner(db).followup_reconciliation(
            args.run_id, vrid, per_page_cap=cap
        )
        print(
            f"policy v{plan['policy_version']}: pending={plan['pending_total']} "
            f"keep={len(plan['keep'])} cancel={len(plan['cancel'])} "
            f"(per-page cap {plan['per_page_cap']})"
        )
        for reason, count in sorted(plan["kept_by_reason"].items()):
            print(f"  keep   {reason}: {count}")
        for reason, count in sorted(plan["cancelled_by_reason"].items()):
            print(f"  cancel {reason}: {count}")
        if not getattr(args, "apply", False):
            print(
                "Dry run: no change. Re-run with --apply to cancel the ineligible "
                "pending tasks."
            )
            return 0
        cancelled = store.cancel_pending_tasks(
            vrid, plan["cancel"],
            f"eligibility policy v{plan['policy_version']} reconciliation",
        )
        db.add_event(
            args.run_id,
            "visual_followup_reconciled",
            json.dumps({
                "visual_run_id": vrid,
                "policy_version": plan["policy_version"],
                "per_page_cap": plan["per_page_cap"],
                "pending_total": plan["pending_total"],
                "kept": len(plan["keep"]),
                "cancelled": int(cancelled),
                "cancelled_by_reason": plan["cancelled_by_reason"],
                "kept_by_reason": plan["kept_by_reason"],
            }),
        )
        print(
            f"Cancelled {cancelled} ineligible pending follow-up task(s); "
            "completed work and evidence preserved."
        )
        return 0
    finally:
        db.close()


def cmd_visual_review(args: argparse.Namespace) -> int:
    from .constants import REVIEW_KIND_VISUAL
    from .review_mutation import (
        ReviewError,
        apply_review,
        local_reviewer_identity,
    )

    _, db, _ = _open(args)
    try:
        store = VisualStore(db)
        row = store.get_visual_finding(args.visual_finding_id)
        if row is None:
            print(f"ERROR: visual finding not found: {args.visual_finding_id}", file=sys.stderr)
            return 1
        reviewed_by = args.reviewed_by or local_reviewer_identity()
        try:
            outcome = apply_review(
                db,
                run_id=row["run_id"],
                finding_kind=REVIEW_KIND_VISUAL,
                finding_id=args.visual_finding_id,
                new_status=args.status,
                note=args.note,
                reviewed_by=reviewed_by,
                expected_revision=getattr(args, "expected_revision", None),
            )
        except ReviewError as exc:
            print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        print(
            f"Visual finding {args.visual_finding_id} review_status set to "
            f"'{args.status}' (revision {outcome.review_revision}, review_events "
            f"event {outcome.event_id})."
        )
        return 0
    finally:
        db.close()


def cmd_drawing_evidence(args: argparse.Namespace) -> int:
    """Export the versioned, read-only Drawing Evidence Locator contract."""
    cfg, db = _open_readonly(args)
    if db is None:
        print(f"ERROR: gagnagrunnur fannst ekki: {cfg.db_path}", file=sys.stderr)
        return 3
    try:
        if db.get_run(args.run_id) is None:
            print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
            return 1
        doc = build_evidence_document(
            db, args.run_id, visual_run_id=getattr(args, "visual_run_id", None),
            include_phase3=not getattr(args, "visual_only", False),
            include_visual=not getattr(args, "phase3_only", False),
        )
        text = json.dumps(doc, ensure_ascii=False, indent=2, default=str)
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text, encoding="utf-8")
            print(f"Wrote drawing evidence contract: {out}")
        else:
            print(text)
        return 0
    except KeyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_review_contract(args: argparse.Namespace) -> int:
    """Export the read-only Drawing Review workspace data contract."""
    cfg, db = _open_readonly(args)
    if db is None:
        print(f"ERROR: gagnagrunnur fannst ekki: {cfg.db_path}", file=sys.stderr)
        return 3
    try:
        if db.get_run(args.run_id) is None:
            print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
            return 1
        contract = build_review_contract(db, args.run_id, getattr(args, "visual_run_id", None))
        text = json.dumps(contract, ensure_ascii=False, indent=2, default=str)
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text, encoding="utf-8")
            print(f"Wrote review workspace contract: {out}")
        else:
            print(text)
        return 0
    except KeyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


def cmd_source_file(args: argparse.Namespace) -> int:
    """Safely resolve (or user-directedly relink) a registered source PDF."""
    _, db, _ = _open(args)
    try:
        if db.get_run(args.run_id) is None:
            print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
            return 1
        try:
            if getattr(args, "relink_to", None):
                result = relink_source(
                    db, args.run_id, args.rel_path, args.relink_to,
                    project_root=getattr(args, "project_root", None),
                )
            else:
                result = resolve_source(
                    db, args.run_id, args.rel_path,
                    project_root=getattr(args, "project_root", None),
                )
        except ProjectFileError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2, default=str))
        return 0 if result.ok else 1
    finally:
        db.close()


def cmd_upgrade_database(args: argparse.Namespace) -> int:
    """Explicitly migrate the project database to the engine schema (write).

    This is the deliberate, separate write operation that runs the additive
    schema migration. Ordinary read commands (``review-contract``,
    ``drawing-evidence``, run status/list, review history) never migrate a
    historical database; use this when a project must be upgraded for the
    review-revision and audit-history features.
    """
    from .constants import SCHEMA_VERSION

    cfg, db, _ = _open(args)
    try:
        print(
            json.dumps(
                {
                    "data_dir": str(cfg.data_dir),
                    "schema_version": db.get_meta("schema_version"),
                    "engine_schema_version": SCHEMA_VERSION,
                    "integrity": db.integrity_check(),
                    "upgraded": True,
                },
                ensure_ascii=False,
                indent=2,
                default=str,
            )
        )
        return 0
    finally:
        db.close()


def _deepseek_live_check(provider, vcfg: VisionConfig) -> int:
    """Run a minimal SYNTHETIC connectivity test. Never sends a real drawing."""
    from .benchmark_fixtures import render_text_png
    from .vision import ImageInput, VisionRequest
    from .visual_schema import DISCOVERY_SYSTEM

    if not provider.is_live:
        print("ERROR: --live requires a live provider (e.g. --provider deepseek).", file=sys.stderr)
        return 3
    if not vcfg.authorized:
        print("BLOCKED: provider calls are not authorized (pass --authorize).", file=sys.stderr)
        return 3
    if not vcfg.api_key_present():
        print(
            f"BLOCKED: no API key found in {vcfg.effective_api_key_env()}. "
            "Set it in the environment (or a local .env) and retry.",
            file=sys.stderr,
        )
        return 3
    print("Connectivity test uses a SYNTHETIC, non-confidential image only.")
    image = ImageInput(
        media_type="image/png",
        data=render_text_png([
            "DEEPSEEK CONNECTIVITY TEST (SYNTHETIC)",
            "SNID 1",
            "77031-TC-902-20000-1-10-A41",
        ]),
        label="synthetic_connectivity", page_uid="synthetic",
        detail=vcfg.image_detail or "high",
    )
    request = VisionRequest(
        task_kind="connectivity_check",
        request_fingerprint="connectivity-synthetic",
        prompt_version="4b",
        response_schema_version="bench",
        system_prompt=DISCOVERY_SYSTEM,
        user_prompt=(
            "Return a single JSON object of the form "
            '{"ok": true, "read": "<the text you can read>"} '
            "and nothing else."
        ),
        images=[image],
        max_output_tokens=256,
        timeout_s=vcfg.timeout_s,
    )
    response = provider.analyze(request)
    payload = {
        "ok": response.ok,
        "transport_status": response.transport_status,
        "http_status": response.http_status,
        "error": response.error,
        "latency_ms": response.latency_ms,
        "attempts": response.attempts,
        "usage": response.usage.to_dict(),
        "text_preview": (response.text or "")[:500],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
    return 0 if response.ok else 2


def cmd_deepseek_check(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        vcfg = _vision_config_from_args(args)
        try:
            provider = build_provider(vcfg)
        except VisionConfigError as exc:
            print(f"ERROR: invalid vision configuration: {exc}", file=sys.stderr)
            return 1
        endpoint = None
        endpoint_fn = getattr(provider, "_endpoint", None)
        if callable(endpoint_fn):
            try:
                endpoint = endpoint_fn()
            except Exception:  # pragma: no cover - defensive
                endpoint = None
        key_present = vcfg.api_key_present()
        pricing_fn = getattr(provider, "pricing_snapshot", None)
        info = {
            "provider": provider.kind,
            "is_local": not vcfg.is_cloud,  # effective destination, not a self-declaration
            "is_live": provider.is_live,
            "model": provider.model,
            "model_version": provider.model_version,
            "base_url": vcfg.base_url or (DEEPSEEK_BASE_URL if provider.kind == "deepseek" else None),
            "endpoint": endpoint,
            "api_key_env": vcfg.effective_api_key_env(),
            "api_key_present": key_present,  # boolean only; the value is never shown
            "authorized": bool(vcfg.authorized),
            "collection_authorized": bool(vcfg.collection_authorized),
            "is_cloud": vcfg.is_cloud,
            "can_call": vcfg.can_call,
            "can_transmit_collection": vcfg.can_transmit_collection,
            "reasoning_effort": vcfg.reasoning_effort,
            "thinking": vcfg.thinking,
            "image_detail": vcfg.image_detail,
            "json_mode": vcfg.json_mode,
            "max_retries": provider.max_retries,
            "capabilities": provider.capabilities().to_dict(),
            "pricing": pricing_fn() if callable(pricing_fn) else None,
        }
        print(json.dumps(info, ensure_ascii=False, indent=2, default=str))
        if getattr(args, "live", False):
            return _deepseek_live_check(provider, vcfg)
        return 0
    finally:
        db.close()


def cmd_visual_usage(args: argparse.Namespace) -> int:
    _, db, _ = _open(args)
    try:
        store = VisualStore(db)
        if db.get_run(args.run_id) is None:
            print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
            return 1
        vrun = (
            store.get_visual_run(args.visual_run_id)
            if getattr(args, "visual_run_id", None)
            else store.latest_visual_run(args.run_id)
        )
        if vrun is None:
            print("No visual run recorded.", file=sys.stderr)
            return 1
        vrid = vrun["visual_run_id"]
        totals = store.usage_totals(vrid)
        cache_hit = cache_miss = reasoning = attempts = peak_tasks = 0
        per_task: dict[int, dict] = {}
        rows = db.conn.execute(
            "SELECT task_id, input_tokens, output_tokens, images, cost_estimate, raw_usage_json "
            "FROM visual_usage WHERE visual_run_id = ?",
            (vrid,),
        ).fetchall()
        for r in rows:
            raw = json.loads(r["raw_usage_json"]) if r["raw_usage_json"] else {}
            cache_hit += int(raw.get("prompt_cache_hit_tokens") or 0)
            cache_miss += int(raw.get("prompt_cache_miss_tokens") or 0)
            reasoning += int(raw.get("reasoning_tokens") or 0)
            attempts += int(raw.get("provider_attempts") or 0)
            if (raw.get("cost_breakdown") or {}).get("peak"):
                peak_tasks += 1
            if r["task_id"] is not None:
                pt = per_task.setdefault(
                    int(r["task_id"]),
                    {"input_tokens": 0, "output_tokens": 0, "images": 0, "cost": 0.0},
                )
                pt["input_tokens"] += r["input_tokens"] or 0
                pt["output_tokens"] += r["output_tokens"] or 0
                pt["images"] += r["images"] or 0
                pt["cost"] = round(pt["cost"] + (r["cost_estimate"] or 0.0), 9)
        responses = db.conn.execute(
            "SELECT COUNT(*) n FROM visual_model_responses WHERE visual_run_id = ?", (vrid,)
        ).fetchone()["n"]
        payload = {
            "visual_run_id": vrid,
            "provider": vrun["provider"],
            "model": vrun["model"],
            "usage_totals": totals,
            "cache_hit_tokens": cache_hit,
            "cache_miss_tokens": cache_miss,
            "reasoning_tokens": reasoning,
            "provider_attempts": attempts,
            "tasks_at_peak_pricing": peak_tasks,
            "model_responses": int(responses),
            "per_task": per_task,
            "note": "Costs reflect measured usage where the provider reported it; otherwise estimates.",
        }
        if getattr(args, "out", None):
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Wrote usage report: {out}")
        else:
            print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return 0
    finally:
        db.close()


def cmd_local_vlm_status(args: argparse.Namespace) -> int:
    from .offline_review import local_vlm_status

    cfg = _make_config(args)
    print(json.dumps(local_vlm_status(cfg), ensure_ascii=False, indent=2, default=str))
    return 0


def cmd_vlm_assist(args: argparse.Namespace) -> int:
    """Run the bounded advisory local-VLM pass (never creates engineering truth)."""
    from .vlm_assist import run_vlm_assist

    cfg, db, _ = _open(args)
    try:
        if db.get_run(args.run_id) is None:
            print(f"ERROR: run not found: {args.run_id}", file=sys.stderr)
            return 1
        report = run_vlm_assist(
            db,
            cfg,
            args.run_id,
            max_tasks=getattr(args, "max_tasks", None),
            use_cache=not bool(getattr(args, "no_cache", False)),
        )
        payload = report.to_dict()
        if getattr(args, "out", None):
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2, default=str),
                encoding="utf-8",
            )
            print(f"Wrote local VLM assist report: {out}")
        else:
            print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return 0
    finally:
        db.close()


def cmd_deepseek_benchmark(args: argparse.Namespace) -> int:
    from datetime import datetime, timezone

    cfg, db, _ = _open(args)
    try:
        vcfg = _vision_config_from_args(args)
        mode = "live" if getattr(args, "live", False) else "offline"
        if args.live:
            if not args.run_id:
                print("ERROR: --run-id is required for a live benchmark.", file=sys.stderr)
                return 1
            if not vcfg.authorized or not vcfg.api_key_present():
                print(
                    "BLOCKED: a live benchmark needs --authorize and an API key in "
                    f"{vcfg.effective_api_key_env()}.",
                    file=sys.stderr,
                )
                return 3
            if vcfg.is_cloud and not vcfg.collection_authorized:
                print(
                    "BLOCKED: uploading drawings requires collection-specific "
                    "authorization (--authorize-collection).",
                    file=sys.stderr,
                )
                return 3
            provider = build_provider(vcfg)
            cases = live_extraction_cases(
                db, cfg, args.run_id, limit=args.limit or 4,
                dpi=vcfg.dpi, max_pixels=vcfg.max_pixels,
            )
            if not cases:
                print("ERROR: no benchmarkable pages with a persisted identity.", file=sys.stderr)
                return 4
        else:
            cases, perfect, flawed = synthetic_cases()
            responder, flawed_responder = reference_responders(cases, perfect, flawed)
            provider = ScriptedVisionProvider(
                responder=(flawed_responder if getattr(args, "flawed", False) else responder)
            )
        report = run_benchmark(
            cases, provider, mode=mode, vision_config=vcfg,
            # A live, paid run keeps the explicit request cap; the offline scripted
            # suite is free and runs to completion.
            max_requests=(args.max_requests if mode == "live" else None),
            max_cost=args.max_cost,
        )
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        out = (
            Path(args.out) if getattr(args, "out", None)
            else cfg.data_dir / "benchmark" / f"benchmark-{mode}-{stamp}.json"
        )
        path = export_report(report, out)
        m = report.metrics()["totals"]
        print("=" * 72)
        print(f"PHASE 4B — ENGINEERING BENCHMARK ({mode})")
        print("=" * 72)
        for key in (
            "cases", "requests", "ok", "schema_valid", "correct",
            "false_positive", "false_negative", "uncertain",
            "comparison_evaluated", "comparison_correct", "comparison_correct_rate",
            "extraction_evaluated", "extraction_correct", "extraction_correct_rate",
            "false_consistency", "false_conflict", "verdict_conflicts",
            "verdict_unsupported",
            "correct_rate", "schema_valid_rate", "cost",
        ):
            print(f"{key:<18}: {m.get(key)}")
        print(f"report            : {path}")
        return 0
    finally:
        db.close()


def _add_vision_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--vision-config", dest="vision_config", default=None,
                   help="Path to a JSON vision configuration file (no secrets).")
    p.add_argument("--provider", default=None,
                   help="Visual provider kind (null|scripted_fixture|openai_compatible|deepseek|ollama).")
    p.add_argument("--model", default=None)
    p.add_argument("--base-url", dest="base_url", default=None)
    p.add_argument("--authorize", action="store_true",
                   help="Explicitly authorize calls to the configured (paid) provider.")
    p.add_argument("--authorize-collection", dest="authorize_collection", action="store_true",
                   help="Authorize transmitting THIS source collection to a cloud provider.")
    p.add_argument("--reasoning-effort", dest="reasoning_effort", default=None,
                   choices=list(DEEPSEEK_REASONING_EFFORTS),
                   help="DeepSeek thinking effort (low|high|max; none disables).")
    p.add_argument("--thinking", dest="thinking", action="store_true", default=None,
                   help="Force DeepSeek thinking mode on.")
    p.add_argument("--no-thinking", dest="thinking", action="store_false",
                   help="Force DeepSeek thinking mode off.")
    p.add_argument("--image-detail", dest="image_detail", default=None,
                   choices=list(DEEPSEEK_DETAIL_LEVELS),
                   help="Per-image detail level (low|high|original|auto).")
    p.add_argument("--no-json-mode", dest="no_json_mode", action="store_true",
                   help="Disable provider JSON Output (response_format).")
    p.add_argument("--no-adaptive-tiling", dest="no_adaptive_tiling", action="store_true",
                   help="Disable readability-driven tiling (send one overview per page).")
    p.add_argument("--provider-retries", dest="provider_retries", type=int, default=None,
                   help="Bounded provider-level retries for transient errors.")
    p.add_argument("--dpi", type=float, default=None)
    p.add_argument("--max-pixels", dest="max_pixels", type=int, default=None)
    p.add_argument("--timeout", dest="timeout_s", type=float, default=None)
    p.add_argument("--max-output-tokens", dest="max_output_tokens", type=int, default=None)
    p.add_argument("--context-pt", dest="context_pt", type=float, default=None)


def _add_budget_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--max-tasks", dest="max_tasks", type=int, default=None)
    p.add_argument("--max-pages", dest="max_pages", type=int, default=None)
    p.add_argument("--max-images", dest="max_images", type=int, default=None)
    p.add_argument("--max-input-tokens", dest="max_input_tokens", type=int, default=None)
    p.add_argument("--max-budget-output-tokens", dest="max_budget_output_tokens", type=int, default=None)
    p.add_argument("--max-cost", dest="max_cost", type=float, default=None)
    p.add_argument("--max-retries", dest="max_retries", type=int, default=1)
    p.add_argument("--max-concurrency", dest="max_concurrency", type=int, default=1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bim_engine",
        description="Deterministic BIM drawing PDF ingestion, extraction and drawing intelligence (Phases 1-2).",
    )
    parser.add_argument(
        "--data-dir",
        default=None,
        help="Directory for the database and reports (default: <engine>/data).",
    )
    parser.add_argument(
        "--profile",
        default="auto",
        help="Extraction profile for Phase 2 indexing (default: auto).",
    )
    parser.add_argument(
        "--offline-ocr",
        dest="offline_ocr",
        action="store_true",
        help=(
            "Qualification mode: enable the existing local OCR/fusion path in the "
            "normal source analysis pipeline. Native evidence is read first and "
            "OCR is selected only where the evidence requires it. This switch has "
            "no effect in a frozen/installed build without an explicit "
            "qualification marker."
        ),
    )
    parser.add_argument(
        "--ocr-engineering-min-confidence",
        dest="ocr_engineering_min_confidence",
        type=float,
        default=0.80,
        help=(
            "Minimum OCR confidence for admitting an OCR observation into the "
            "dimension-annotation evidence layer (default: 0.80)."
        ),
    )
    parser.add_argument(
        "--no-env-file",
        dest="no_env_file",
        action="store_true",
        help="Do not load a local .env file (allow-listed variable names only).",
    )
    parser.add_argument(
        "--local-vlm",
        dest="local_vlm",
        action="store_true",
        help=(
            "Enable bounded local visual assistance (loopback llama.cpp) for "
            "unresolved associations. Advisory only; no cloud provider is used."
        ),
    )
    parser.add_argument(
        "--local-vlm-manifest",
        dest="local_vlm_manifest",
        default=None,
        help="Verified local VLM model manifest (development assets).",
    )
    parser.add_argument(
        "--local-vlm-max-tasks",
        dest="local_vlm_max_tasks",
        type=int,
        default=None,
    )
    parser.add_argument(
        "--local-vlm-per-page",
        dest="local_vlm_per_page",
        type=int,
        default=None,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="Discover and hash a drawing folder into a new run.")
    p_scan.add_argument("--source", required=True, help="Root folder containing PDF drawings.")
    p_scan.add_argument("--notes", default=None)
    p_scan.set_defaults(func=cmd_scan)

    p_run = sub.add_parser("run", help="Create a run and extract the whole collection.")
    p_run.add_argument("--source", required=True, help="Root folder containing PDF drawings.")
    p_run.add_argument("--limit", type=int, default=None, help="Max pages to extract this call.")
    p_run.add_argument("--notes", default=None)
    p_run.set_defaults(func=cmd_run)

    p_resume = sub.add_parser("resume", help="Continue an interrupted run.")
    p_resume.add_argument("--run-id", required=True)
    p_resume.add_argument("--limit", type=int, default=None)
    p_resume.set_defaults(func=cmd_resume)

    p_status = sub.add_parser("status", help="Show run status and coverage counters.")
    p_status.add_argument("--run-id", required=True)
    p_status.set_defaults(func=cmd_status)

    p_report = sub.add_parser("report", help="Export JSON and human coverage reports.")
    p_report.add_argument("--run-id", required=True)
    p_report.add_argument("--out", default=None, help="Optional explicit JSON output path.")
    p_report.set_defaults(func=cmd_report)

    p_runs = sub.add_parser("runs", help="List recorded runs.")
    p_runs.set_defaults(func=cmd_runs)

    # -- Phase 2 -----------------------------------------------------------
    p_index = sub.add_parser("index", help="Index drawing identities and references (Phase 2).")
    p_index.add_argument("--run-id", required=True)
    p_index.add_argument("--limit", type=int, default=None, help="Max pages to index this call.")
    p_index.add_argument("--no-reconcile", action="store_true", help="Skip cross-drawing reconciliation.")
    p_index.set_defaults(func=cmd_index)

    p_reindex = sub.add_parser("reindex", help="Rebuild the derived index for a run (rule change).")
    p_reindex.add_argument("--run-id", required=True)
    p_reindex.add_argument("--limit", type=int, default=None)
    p_reindex.set_defaults(func=cmd_reindex)

    p_recon = sub.add_parser("reconcile", help="Resolve cross-drawing references and rebuild the graph.")
    p_recon.add_argument("--run-id", required=True)
    p_recon.set_defaults(func=cmd_reconcile)

    p_istatus = sub.add_parser("index-status", help="Show Phase 2 indexing status and coverage.")
    p_istatus.add_argument("--run-id", required=True)
    p_istatus.set_defaults(func=cmd_index_status)

    p_refs = sub.add_parser("refs", help="List references for a drawing or identifier.")
    p_refs.add_argument("--run-id", required=True)
    p_refs.add_argument("--drawing", default=None, help="Filter by drawing file or identifier substring.")
    p_refs.set_defaults(func=cmd_refs)

    p_unres = sub.add_parser("unresolved", help="List unresolved and ambiguous references.")
    p_unres.add_argument("--run-id", required=True)
    p_unres.add_argument("--drawing", default=None, help="Filter by drawing file or identifier substring.")
    p_unres.set_defaults(func=cmd_unresolved)

    # -- Phase 3 -----------------------------------------------------------
    p_detect = sub.add_parser("detect", help="Run deterministic discrepancy detection (Phase 3).")
    p_detect.add_argument("--run-id", required=True)
    p_detect.add_argument("--rule", action="append", default=None, help="Run only this rule id (repeatable).")
    p_detect.add_argument("--limit", type=int, default=None, help="Max rules to evaluate this call.")
    p_detect.add_argument("--force", action="store_true", help="Re-evaluate rules even if already completed.")
    p_detect.add_argument("--detection-id", default=None, help="Target a specific detection pass.")
    p_detect.add_argument("--resume", action="store_true", help="Resume the latest incomplete detection pass.")
    p_detect.add_argument("--notes", default=None)
    p_detect.set_defaults(func=cmd_detect)

    p_dets = sub.add_parser("detections", help="List detection passes for a run.")
    p_dets.add_argument("--run-id", required=True)
    p_dets.set_defaults(func=cmd_detections)

    p_findings = sub.add_parser("findings", help="List candidate findings.")
    p_findings.add_argument("--run-id", required=True)
    p_findings.add_argument("--rule", default=None)
    p_findings.add_argument("--severity", default=None)
    p_findings.add_argument("--confidence", default=None)
    p_findings.add_argument("--review-status", dest="review_status", default=None)
    p_findings.add_argument("--group", default=None, help="Filter by group key.")
    p_findings.add_argument("--limit", type=int, default=None)
    p_findings.set_defaults(func=cmd_findings)

    p_finding = sub.add_parser("finding", help="Show one finding with full evidence.")
    p_finding.add_argument("--finding-id", type=int, required=True)
    p_finding.set_defaults(func=cmd_finding)

    p_cov = sub.add_parser("rule-coverage", help="Report rule evaluation coverage.")
    p_cov.add_argument("--run-id", required=True)
    p_cov.add_argument("--detection-id", default=None)
    p_cov.set_defaults(func=cmd_rule_coverage)

    p_export = sub.add_parser("export-findings", help="Export structured candidate findings JSON.")
    p_export.add_argument("--run-id", required=True)
    p_export.add_argument("--detection-id", default=None)
    p_export.add_argument("--out", default=None)
    p_export.set_defaults(func=cmd_export_findings)

    p_review = sub.add_parser("review-finding", help="Set the human review status of a finding.")
    p_review.add_argument("--finding-id", type=int, required=True)
    p_review.add_argument("--status", required=True, choices=list(REVIEW_STATUSES))
    p_review.add_argument("--note", default=None)
    p_review.add_argument("--reviewed-by", dest="reviewed_by", default=None)
    p_review.add_argument("--expected-revision", dest="expected_revision", type=int, default=None)
    p_review.set_defaults(func=cmd_review_finding)

    # -- Phase 4 -----------------------------------------------------------
    p_vplan = sub.add_parser("visual-plan", help="Plan a visual analysis and estimate cost (no model calls).")
    p_vplan.add_argument("--run-id", required=True)
    p_vplan.add_argument("--phase", default=VIS_PHASE_DISCOVERY,
                         choices=[VIS_PHASE_DISCOVERY, VIS_PHASE_VERIFY, VIS_PHASE_COMPARE, VIS_PHASE_FULL])
    p_vplan.add_argument("--detection-id", dest="detection_id", default=None)
    p_vplan.add_argument("--finding-id", dest="finding_id", action="append", type=int, default=None)
    p_vplan.add_argument("--limit", type=int, default=None, help="Max tasks to plan.")
    p_vplan.add_argument("--limit-pages", dest="limit_pages", type=int, default=None)
    p_vplan.add_argument("--notes", default=None)
    _add_vision_args(p_vplan)
    _add_budget_args(p_vplan)
    p_vplan.set_defaults(func=cmd_visual_plan)

    p_vdry = sub.add_parser("visual-dry-run", help="Render + validate the visual pipeline offline (no model calls).")
    p_vdry.add_argument("--run-id", required=True)
    p_vdry.add_argument("--phase", default=VIS_PHASE_DISCOVERY,
                        choices=[VIS_PHASE_DISCOVERY, VIS_PHASE_VERIFY, VIS_PHASE_COMPARE, VIS_PHASE_FULL])
    p_vdry.add_argument("--limit", type=int, default=None)
    p_vdry.add_argument("--detection-id", dest="detection_id", default=None)
    p_vdry.add_argument("--finding-id", dest="finding_id", action="append", type=int, default=None)
    _add_vision_args(p_vdry)
    _add_budget_args(p_vdry)
    p_vdry.set_defaults(func=cmd_visual_dry_run)

    p_vrun = sub.add_parser("visual-run", help="Run an authorized visual analysis pass.")
    p_vrun.add_argument("--run-id", required=True)
    p_vrun.add_argument("--phase", default=VIS_PHASE_FULL,
                        choices=[VIS_PHASE_DISCOVERY, VIS_PHASE_VERIFY, VIS_PHASE_COMPARE, VIS_PHASE_FULL])
    p_vrun.add_argument("--limit", type=int, default=None)
    p_vrun.add_argument("--detection-id", dest="detection_id", default=None)
    p_vrun.add_argument("--finding-id", dest="finding_id", action="append", type=int, default=None)
    p_vrun.add_argument("--notes", default=None)
    _add_vision_args(p_vrun)
    _add_budget_args(p_vrun)
    p_vrun.add_argument("--allow-unbounded", dest="allow_unbounded", action="store_true",
                        help="Allow a live run with no budget limit (explicit spend decision).")
    p_vrun.set_defaults(func=cmd_visual_run)

    p_vres = sub.add_parser("visual-resume", help="Resume an interrupted visual analysis pass.")
    p_vres.add_argument("--run-id", required=True)
    p_vres.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_vres.add_argument("--phase", default=None,
                        choices=[VIS_PHASE_DISCOVERY, VIS_PHASE_VERIFY, VIS_PHASE_COMPARE, VIS_PHASE_FULL])
    p_vres.add_argument("--limit", type=int, default=None)
    p_vres.add_argument("--detection-id", dest="detection_id", default=None)
    p_vres.add_argument("--finding-id", dest="finding_id", action="append", type=int, default=None)
    _add_vision_args(p_vres)
    _add_budget_args(p_vres)
    p_vres.add_argument("--allow-unbounded", dest="allow_unbounded", action="store_true",
                        help="Allow a live resume with no budget limit (explicit spend decision).")
    p_vres.set_defaults(func=cmd_visual_resume)

    p_vstatus = sub.add_parser("visual-status", help="Show visual task, budget and usage status.")
    p_vstatus.add_argument("--run-id", required=True)
    p_vstatus.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    _add_vision_args(p_vstatus)
    p_vstatus.set_defaults(func=cmd_visual_status)

    p_vobs = sub.add_parser("visual-observations", help="List stored visual observations.")
    p_vobs.add_argument("--run-id", required=True)
    p_vobs.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_vobs.add_argument("--page", default=None, help="Filter by page_uid.")
    p_vobs.add_argument("--type", default=None, help="Filter by observation type.")
    p_vobs.add_argument("--limit", type=int, default=None)
    p_vobs.set_defaults(func=cmd_visual_observations)

    p_vverify = sub.add_parser("visual-verify-candidates", help="Visually reassess the Phase 3 candidates.")
    p_vverify.add_argument("--run-id", required=True)
    p_vverify.add_argument("--detection-id", dest="detection_id", default=None)
    p_vverify.add_argument("--finding-id", dest="finding_id", action="append", type=int, default=None)
    p_vverify.add_argument("--limit", type=int, default=None)
    _add_vision_args(p_vverify)
    _add_budget_args(p_vverify)
    p_vverify.add_argument("--allow-unbounded", dest="allow_unbounded", action="store_true",
                           help="Allow a live verification with no budget limit (explicit spend decision).")
    p_vverify.set_defaults(func=cmd_visual_verify)

    p_vfind = sub.add_parser("visual-findings", help="List newly discovered visual candidate findings.")
    p_vfind.add_argument("--run-id", required=True)
    p_vfind.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_vfind.add_argument("--category", default=None)
    p_vfind.set_defaults(func=cmd_visual_findings)

    p_vfdetail = sub.add_parser("visual-finding", help="Show one visual finding with full detail.")
    p_vfdetail.add_argument("--visual-finding-id", dest="visual_finding_id", type=int, required=True)
    p_vfdetail.set_defaults(func=cmd_visual_finding)

    p_vexport = sub.add_parser("visual-export", help="Export structured visual results and coverage.")
    p_vexport.add_argument("--run-id", required=True)
    p_vexport.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_vexport.add_argument("--out", default=None)
    p_vexport.set_defaults(func=cmd_visual_export)

    p_vcov = sub.add_parser("visual-coverage", help="Generate a visual-analysis coverage report.")
    p_vcov.add_argument("--run-id", required=True)
    p_vcov.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_vcov.set_defaults(func=cmd_visual_coverage)

    p_vfollow = sub.add_parser(
        "visual-followups",
        help="Queue higher-resolution follow-up inspections for unreadable regions (no calls).",
    )
    p_vfollow.add_argument("--run-id", required=True)
    p_vfollow.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_vfollow.add_argument("--limit", type=int, default=None)
    p_vfollow.set_defaults(func=cmd_visual_followups)

    p_vreconcile = sub.add_parser(
        "visual-reconcile-followups",
        help=(
            "Audit pending follow-up tasks against the current eligibility policy "
            "and (with --apply) cancel the ineligible ones. No model call."
        ),
    )
    p_vreconcile.add_argument("--run-id", required=True)
    p_vreconcile.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_vreconcile.add_argument("--per-page-cap", dest="per_page_cap", type=int, default=None)
    p_vreconcile.add_argument(
        "--apply", action="store_true",
        help="Cancel the ineligible pending tasks (default: dry-run plan only).",
    )
    p_vreconcile.set_defaults(func=cmd_visual_reconcile_followups)

    p_vrev = sub.add_parser("visual-review", help="Set the human review status of a visual finding.")
    p_vrev.add_argument("--visual-finding-id", dest="visual_finding_id", type=int, required=True)
    p_vrev.add_argument("--status", required=True, choices=list(REVIEW_STATUSES))
    p_vrev.add_argument("--note", default=None)
    p_vrev.add_argument("--reviewed-by", dest="reviewed_by", default=None)
    p_vrev.add_argument("--expected-revision", dest="expected_revision", type=int, default=None)
    p_vrev.set_defaults(func=cmd_visual_review)

    # -- Phase 4B: direct DeepSeek cloud runtime ---------------------------
    p_dscheck = sub.add_parser(
        "deepseek-check",
        help="Inspect DeepSeek configuration and capabilities (never reveals the key).",
    )
    p_dscheck.add_argument("--live", action="store_true",
                           help="Run a synthetic, non-confidential connectivity test.")
    _add_vision_args(p_dscheck)
    p_dscheck.set_defaults(func=cmd_deepseek_check)

    p_vusage = sub.add_parser("visual-usage", help="Report visual-run usage, tokens and cost.")
    p_vusage.add_argument("--run-id", required=True)
    p_vusage.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_vusage.add_argument("--out", default=None)
    p_vusage.set_defaults(func=cmd_visual_usage)

    p_lvs = sub.add_parser(
        "local-vlm-status",
        help="Report local visual-assistance readiness (no inference, no DB write).",
    )
    p_lvs.set_defaults(func=cmd_local_vlm_status)

    p_lva = sub.add_parser(
        "vlm-assist",
        help="Run the bounded advisory local-VLM pass for an existing run.",
    )
    p_lva.add_argument("--run-id", required=True)
    p_lva.add_argument("--max-tasks", dest="max_tasks", type=int, default=None)
    p_lva.add_argument("--no-cache", dest="no_cache", action="store_true")
    p_lva.add_argument("--out", default=None)
    p_lva.set_defaults(func=cmd_vlm_assist)

    p_bench = sub.add_parser(
        "deepseek-benchmark",
        help="Run the bounded engineering benchmark (offline synthetic by default).",
    )
    p_bench.add_argument("--run-id", default=None, help="Required for --live.")
    p_bench.add_argument("--live", action="store_true",
                         help="Use real drawings (requires key + collection authorization).")
    p_bench.add_argument("--flawed", action="store_true",
                         help="Offline: use the intentionally flawed responder to prove scoring.")
    p_bench.add_argument("--limit", type=int, default=None)
    p_bench.add_argument("--max-requests", dest="max_requests", type=int, default=DEFAULT_MAX_REQUESTS)
    p_bench.add_argument("--max-cost", dest="max_cost", type=float, default=DEFAULT_MAX_COST)
    p_bench.add_argument("--out", default=None)
    _add_vision_args(p_bench)
    p_bench.set_defaults(func=cmd_deepseek_benchmark)

    # -- Phase 4E.4: read-only evidence/review contracts + safe file resolver --
    p_dev = sub.add_parser(
        "drawing-evidence",
        help="Export the versioned Drawing Evidence Locator contract (read-only).",
    )
    p_dev.add_argument("--run-id", required=True)
    p_dev.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_dev.add_argument("--phase3-only", dest="phase3_only", action="store_true")
    p_dev.add_argument("--visual-only", dest="visual_only", action="store_true")
    p_dev.add_argument("--out", default=None)
    p_dev.set_defaults(func=cmd_drawing_evidence)

    p_rc = sub.add_parser(
        "review-contract",
        help="Export the Drawing Review workspace data contract (read-only).",
    )
    p_rc.add_argument("--run-id", required=True)
    p_rc.add_argument("--visual-run-id", dest="visual_run_id", default=None)
    p_rc.add_argument("--out", default=None)
    p_rc.set_defaults(func=cmd_review_contract)

    p_up = sub.add_parser(
        "upgrade-database",
        help="Explicitly migrate the project database to the engine schema (write).",
    )
    p_up.set_defaults(func=cmd_upgrade_database)

    p_sf = sub.add_parser(
        "source-file",
        help="Safely resolve/relink a registered source PDF (path-traversal safe).",
    )
    p_sf.add_argument("--run-id", required=True)
    p_sf.add_argument("--rel-path", dest="rel_path", required=True)
    p_sf.add_argument("--project-root", dest="project_root", default=None)
    p_sf.add_argument("--relink-to", dest="relink_to", default=None)
    p_sf.set_defaults(func=cmd_source_file)

    return parser


def main(argv: list[str] | None = None) -> int:
    _reconfigure_stdout()
    parser = build_parser()
    args = parser.parse_args(argv)
    # Load a local .env only after argument parsing and only for allow-listed
    # variable names; an already-set process variable always wins. Values are
    # never logged.
    if not getattr(args, "no_env_file", False):
        loaded = load_default_env()
        if loaded:
            print(
                f"Loaded {len(loaded)} configuration variable(s) from a local .env file.",
                file=sys.stderr,
            )
    try:
        return int(args.func(args))
    except KeyboardInterrupt:  # pragma: no cover
        print("\nInterrupted. State is safe; resume with the same run id.", file=sys.stderr)
        return 130


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
