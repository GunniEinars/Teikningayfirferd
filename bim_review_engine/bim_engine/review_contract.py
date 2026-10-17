"""Phase 4E.4 §6 — data contract for the future Tauri Drawing Review workspace.

This module defines the **read-only** JSON contract the future desktop UI will
consume. It does not implement any UI. It assembles, for a run:

* the findings list (Phase 3 deterministic findings and Phase 4 visual findings
  kept distinct, never merged into one trust level);
* each finding's details and its source/target evidence locations (through the
  Phase 4E.4 evidence-locator contract, so exact vs approximate is preserved);
* the PDF location and viewer/zoom information needed to open a page;
* review status and comments (comments are read; writes stay with the existing
  ``review-finding`` / ``visual-review`` commands);
* coverage and uncertainty, so the workspace cannot present a partially analysed
  run as complete.

The desktop build must use **Tauri 2 with the Windows GNU target
``x86_64-pc-windows-gnu`` exclusively**, must not introduce MSVC tooling, and must
package the WebView2 loader (``WebView2Loader.dll``) for restricted corporate
Windows environments. Those facts are emitted as static ``viewer`` metadata so
the UI and the packaging pipeline share one source of truth.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from .drawing_evidence import (
    CONTRACT_VERSION as EVIDENCE_CONTRACT_VERSION,
    build_finding_evidence,
    build_visual_finding_evidence,
)
from .constants import (
    PAGE_ALTERNATIVE_REQUIRED,
    PAGE_EXTRACTED,
    PAGE_FAILED,
)
from .findings_store import FindingsStore
from .storage import Database
from .visual_store import page_file_index

CONTRACT_TYPE = "bim_review_engine.drawing_review"
CONTRACT_VERSION = "1.3.0"

# Viewer / packaging contract. Static facts, not runtime data.
VIEWER_CONTRACT = {
    "host": "tauri",
    "tauri_major": 2,
    "windows_target": "x86_64-pc-windows-gnu",
    "target_exclusive": True,
    "msvc_tooling_allowed": False,
    "requires_webview2_loader": True,
    "webview2_loader_filename": "WebView2Loader.dll",
    "packaging_note": (
        "Build with Tauri 2 for the Windows GNU target x86_64-pc-windows-gnu only. "
        "Do NOT introduce MSVC tooling. WebView2Loader.dll must be shipped alongside "
        "the executable for restricted corporate Windows environments where the "
        "WebView2 runtime/loader cannot be assumed to be preinstalled."
    ),
    "zoom": {
        "model": "pdf_page_to_viewport",
        "fit": "page",
        "min": 0.1,
        "max": 8.0,
        "default": "fit_page",
        "note": "The viewer computes zoom from the page rect; no zoom is baked in.",
    },
    "pdf_renderer": {
        "source": "project_local_pdf",
        "coordinate_origin": "top-left",
        "coordinate_unit": "pt",
        "frame_note": "Apply CropBox and page rotation from each evidence location's frame.",
    },
}


def _review_schema_state(db: Database) -> tuple[int, bool]:
    """Read the schema version and audit availability without mutating anything.

    A legacy database is read as-is (this contract read is read-only and never
    migrates). ``audit_events_available`` is ``False`` when the v8
    ``review_events`` table is absent, so the workspace can report that honestly
    instead of presenting an absent audit log as an empty one. No historical
    event is ever invented.
    """
    try:
        raw = db.get_meta("schema_version")
        version = int(raw) if raw is not None else 0
    except (sqlite3.OperationalError, TypeError, ValueError):
        version = 0
    try:
        has_events = (
            db.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'review_events'"
            ).fetchone()
            is not None
        )
    except sqlite3.OperationalError:
        has_events = False
    return version, has_events


def _latest_detection_id(db: Database, run_id: str) -> str | None:
    row = db.conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id = ? "
        "ORDER BY COALESCE(completed_at, started_at, '') DESC, rowid DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    return row["detection_id"] if row is not None else None


def _phase3_findings(
    db: Database, run_id: str, index, latest_detection_id: str | None = None
) -> list[dict]:
    out: list[dict] = []
    for f in FindingsStore(db).list_findings(run_id):
        fid = int(f["finding_id"])
        ev = build_finding_evidence(db, run_id, fid, index=index)
        last_seen = f["last_seen_detection_id"]
        # A finding not re-detected by the latest pass is superseded/stale: its
        # machine identity still exists, but its evidence was not confirmed by
        # the newest analysis. A human review on it is shown as stale, never
        # silently discarded and never carried onto different evidence.
        stale = bool(latest_detection_id and last_seen != latest_detection_id)
        out.append({
            "finding_id": fid,
            "kind": "phase3_finding",
            "rule_id": f["rule_id"],
            "category": f["category"],
            "severity": f["severity"],
            "confidence": f["confidence"],
            "machine_status": f["machine_status"],
            "review_status": f["review_status"],
            "review_note": f["review_note"],
            "reviewed_by": f["reviewed_by"],
            "reviewed_at": f["reviewed_at"],
            "review_revision": int(f["review_revision"] or 0)
            if "review_revision" in f.keys() else 0,
            "last_seen_detection_id": last_seen,
            "machine_stale": stale,
            "title_is": f["title_is"],
            "summary_is": f["summary_is"],
            "detail_is": f["detail_is"],
            "uncertainty_is": f["uncertainty_is"],
            "fingerprint": f["finding_fingerprint"],
            "evidence": {"source": ev["source"], "target": ev["target"],
                         "source_locations": ev["source_locations"],
                         "target_locations": ev["target_locations"],
                         "linked_drawings": ev["linked_drawings"]},
        })
    return out


def _visual_run_ids(db: Database, run_id: str, visual_run_id: str | None) -> list[str]:
    if visual_run_id:
        return [visual_run_id]
    return [
        r["visual_run_id"]
        for r in db.conn.execute(
            "SELECT visual_run_id FROM visual_runs WHERE run_id = ? "
            "ORDER BY started_at, visual_run_id",
            (run_id,),
        ).fetchall()
    ]


def _visual_findings(
    db: Database, run_id: str, vrids: list[str], index,
    latest_visual_run_id: str | None = None,
) -> list[dict]:
    out: list[dict] = []
    for vrid in vrids:
        for f in db.conn.execute(
            "SELECT * FROM visual_findings WHERE visual_run_id = ? ORDER BY visual_finding_id",
            (vrid,),
        ).fetchall():
            vfid = int(f["visual_finding_id"])
            ev = build_visual_finding_evidence(db, vfid, index=index)
            out.append({
                "finding_id": vfid,
                "kind": "visual_finding",
                "visual_run_id": vrid,
                "category": f["category"],
                "severity": f["severity"],
                "confidence": f["confidence"],
                "review_status": f["review_status"],
                "review_note": f["review_note"],
                "reviewed_by": f["reviewed_by"],
                "reviewed_at": f["reviewed_at"],
                "review_revision": int(f["review_revision"] or 0)
                if "review_revision" in f.keys() else 0,
                # A finding from an older visual pass than the latest pass is
                # superseded; its review is shown as stale rather than erased.
                "machine_stale": bool(
                    latest_visual_run_id and vrid != latest_visual_run_id
                ),
                "title_is": f["title_is"],
                "summary_is": f["summary_is"],
                "detail_is": f["detail_is"],
                "uncertainty_is": f["uncertainty_is"],
                "fingerprint": f["fingerprint"],
                "trust_level": "machine_inference_not_human_confirmed",
                "evidence": {"source": ev["source"], "target": ev["target"],
                             "source_locations": ev["source_locations"],
                             "target_locations": ev["target_locations"],
                             "linked_drawings": ev["linked_drawings"]},
            })
    return out


def _coverage_and_uncertainty(db: Database, run_id: str, vrids: list[str]) -> tuple[dict, dict, dict]:
    if not vrids:
        return (
            {"available": False, "note": "no visual analysis pass for this run"},
            {"available": False},
            {},
        )
    from .visual_reporting import build_visual_report

    passes: list[dict] = []
    uncertainty_passes: list[dict] = []
    analysis: dict = {}
    for vrid in vrids:
        try:
            report = build_visual_report(db, run_id, vrid)
        except Exception as exc:  # pragma: no cover - defensive
            passes.append({"visual_run_id": vrid, "error": f"{type(exc).__name__}: {exc}"})
            continue
        passes.append({
            "visual_run_id": vrid,
            "phase": report["analysis"]["phase"],
            "coverage": report.get("coverage", {}),
        })
        uncertainty_passes.append({
            "visual_run_id": vrid,
            **(report.get("uncertainty_summary", {}) or {}),
        })
        if not analysis:
            analysis = {
                "provider": report["analysis"]["provider"],
                "model": report["analysis"]["model"],
                "is_live": report["analysis"]["is_live"],
                "prompt_version": report["analysis"]["prompt_version"],
            }
    return (
        {"available": True, "passes": passes,
         "note": "coverage is reported per analysis pass; it counts inspection work, "
                 "not every possible discrepancy"},
        {"available": True, "passes": uncertainty_passes},
        analysis,
    )


def _inventory(db: Database, run_id: str) -> dict:
    """The complete registered-document inventory for a run (read-only projection).

    The desktop reviewer must be able to confirm *which* drawings were registered
    and see, per document, whether it was examined — the gap a 116-document review
    cannot work around. This is a pure projection over the existing
    ``run_files`` / ``run_pages`` membership rows and the ``drawing_identities``
    index; it adds no new source of truth and writes nothing.
    """
    # Deterministic pick: the primary identity row for the file's first page. The
    # index normally keeps one row per page; the explicit ORDER BY makes the
    # projection order-independent if a future migration ever stores more than one.
    identities: dict[str, object] = {}
    for row in db.conn.execute(
        "SELECT page_uid, full_identifier, agreement, confidence "
        "FROM drawing_identities WHERE run_id = ? "
        "ORDER BY page_uid, confidence DESC, rowid",
        (run_id,),
    ):
        identities.setdefault(row["page_uid"], row)
    files: list[dict] = []
    for row in db.get_run_files(run_id):
        pages = db.get_run_pages_for_file(int(row["run_file_id"]))
        first_uid = pages[0]["page_uid"] if pages else None
        identity = identities.get(first_uid) if first_uid else None
        page_statuses = [p["status"] for p in pages]
        files.append({
            "rel_path": row["rel_path"],
            "status": row["status"],
            "error": row["first_error"],
            "page_count": int(row["page_count"] or len(pages)),
            "drawing_identifier": identity["full_identifier"] if identity else None,
            "identity_agreement": identity["agreement"] if identity else None,
            # A file whose page(s) carry no native text is registered and
            # extracted, but it still needs an alternative (visual) read before
            # it can be analysed: the reviewer must not read it as fully examined.
            "needs_alternative": PAGE_ALTERNATIVE_REQUIRED in page_statuses,
            "pages": [
                {
                    "page_index": int(p["page_index"]),
                    "status": p["status"],
                    "reused": bool(p["reused"]),
                }
                for p in pages
            ],
        })
    page_states = db.count_run_pages_by_status(run_id)
    total_pages = sum(page_states.values())
    # Extraction is "processed" once a page reached a terminal, accounted state
    # (native text extracted, or an explicit alternative-required marker). A page
    # still pending/processing/failed has not been processed; the reviewer sees it
    # as outstanding, and it is never counted as analysed.
    processed_pages = sum(
        n for state, n in page_states.items() if state in _PROCESSED_PAGE_STATES
    )
    return {
        "total_files": len(files),
        "total_pages": total_pages,
        "processed_pages": processed_pages,
        "incomplete_pages": total_pages - processed_pages,
        "alternative_required_pages": int(
            page_states.get(PAGE_ALTERNATIVE_REQUIRED, 0)),
        "failed_pages": int(page_states.get(PAGE_FAILED, 0)),
        "page_states": page_states,
        "file_states": db.count_run_files_by_status(run_id),
        "files": files,
    }


#: Page statuses whose extraction reached a terminal, accounted state. A page that
#: is pending/processing/failed is deliberately *not* counted as processed.
_PROCESSED_PAGE_STATES = frozenset({PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED})


def _analysis_mode_projection(db: Database, run_id: str) -> dict:
    """The run's explicit analysis mode and (for V2) its honest coverage.

    A run with no recorded mode is V1 and reports ``recorded=False`` — the
    default is never presented as if the operator had selected it. For a V2 run
    the recorded coverage/completeness and unresolved question count are surfaced
    so the workspace can present a *partial* engineering review truthfully. This
    is a read-only projection over the append-only ``run_events`` record; it adds
    no new source of truth.
    """
    from .v2_analysis_mode import (
        ANALYSIS_MODE_V1,
        normalize_analysis_mode,
        recorded_analysis_mode,
        recorded_provider_authorization,
        recorded_provider_fixture,
    )

    record = recorded_analysis_mode(db, run_id)
    if record is None:
        return {
            "mode": ANALYSIS_MODE_V1,
            "recorded": False,
            "pipeline_versions": {},
            "v2": None,
        }
    # Derive the mode from the record already fetched (no second run_events scan).
    try:
        mode = normalize_analysis_mode(record.get("mode"))
    except Exception:  # pragma: no cover - defensive
        mode = str(record.get("mode") or ANALYSIS_MODE_V1)
    v2 = None
    if mode != ANALYSIS_MODE_V1:
        # Durable across a fixture-less replay: see ``recorded_provider_fixture``.
        fixture = recorded_provider_fixture(db, run_id)
        authorization = recorded_provider_authorization(db, run_id)
        v2 = {
            "execution_status": record.get("execution_status"),
            "engineering_complete": bool(record.get("engineering_complete")),
            "partial_coverage": bool(record.get("partial_coverage")),
            "provider_live": bool(record.get("provider_live")),
            "live_requests": int(record.get("live_requests") or 0),
            "provider_usage": dict(record.get("provider_usage") or {}),
            # Provider-reported cost of the measured reads, distinct from the
            # conservative peak upper bound below. Both cover *all* executed
            # passes (a ready-only replay of the last pass would under-report).
            "measured_cost_usd": record.get("measured_cost_usd"),
            "estimated_cost_usd": record.get("estimated_cost_usd"),
            "unresolved_mandatory": int(record.get("unresolved_mandatory") or 0),
            "unresolved_advisory": int(record.get("unresolved_advisory") or 0),
            "open_questions": [dict(q) for q in (record.get("open_questions") or [])],
            # Honest provenance: a DEV offline fixture (no external request) versus
            # a live provider. A synthetic-fixture finding must never be mistaken
            # for a real provider finding in a normal user project.
            "provider_fixture": dict(fixture) if isinstance(fixture, dict) else None,
            # The content-bound live authorization that admitted any external
            # transmission (None when the run transmitted nothing).
            "provider_authorization": (
                dict(authorization) if isinstance(authorization, dict) else None
            ),
        }
    return {
        "mode": mode,
        "recorded": True,
        "pipeline_versions": dict(record.get("pipeline_versions") or {}),
        "v2": v2,
    }


def build_review_contract(
    db: Database, run_id: str, visual_run_id: str | None = None
) -> dict:
    """The complete, versioned Drawing Review workspace data contract."""
    run = db.get_run(run_id)
    if run is None:
        raise KeyError(f"run not found: {run_id}")
    index = page_file_index(db, run_id)
    phase3 = _phase3_findings(db, run_id, index, _latest_detection_id(db, run_id))
    vrids = _visual_run_ids(db, run_id, visual_run_id)
    visual = _visual_findings(db, run_id, vrids, index, vrids[-1] if vrids else None)
    coverage, uncertainty, analysis = _coverage_and_uncertainty(db, run_id, vrids)
    inventory = _inventory(db, run_id)
    findings = phase3 + visual
    schema_version, audit_available = _review_schema_state(db)
    notes = [
        "Phase 3 deterministic findings and Phase 4 visual findings are kept "
        "distinct; a visual finding is a machine inference, not human approval.",
        "Evidence locations are exact only when their geometry is from the "
        "native PDF text layer; model-estimated positions are approximate.",
        "Coverage counts inspection work completed, not every possible discrepancy.",
    ]
    if not audit_available:
        notes.append(
            "This database predates schema v8: the append-only review_events audit "
            "table does not exist. Persisted review status/note values are shown, "
            "but no historical event history is available and none is fabricated. "
            "Run the explicit 'upgrade-database' operation to enable audit history."
        )
    analysis_mode = _analysis_mode_projection(db, run_id)
    if analysis_mode.get("v2") and not analysis_mode["v2"]["engineering_complete"]:
        notes.append(
            "This run used the opt-in V2 engineering analysis mode and its coverage "
            "is PARTIAL: mandatory questions remain unresolved. That is not a "
            "completed engineering review; each finding still requires human review."
        )
    if analysis_mode.get("v2") and analysis_mode["v2"].get("provider_fixture"):
        notes.append(
            "This run was produced with a DEV offline provider fixture (synthetic "
            "responses; no external provider was contacted). Its findings are "
            "test/synthetic in provenance and must not be read as findings from a "
            "live model."
        )
    if analysis_mode.get("v2") and analysis_mode["v2"].get("provider_authorization"):
        notes.append(
            "This run performed a live V2 provider analysis under an explicit, "
            "content-bound operator authorization recorded on the run "
            "(provider_authorization). The authorization binds the transmitted "
            "source identities; the original PDFs and project database remain local."
        )
    return {
        "contract": CONTRACT_TYPE,
        "contract_version": CONTRACT_VERSION,
        "evidence_contract_version": EVIDENCE_CONTRACT_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run": {
            "run_id": run_id,
            "source_root": run["source_root"],
            "status": run["status"],
            "total_files": run["total_files"],
            "total_pages": run["total_pages"],
        },
        "visual_run_id": visual_run_id,
        "visual_run_ids": vrids,
        "analysis": analysis,
        "viewer": VIEWER_CONTRACT,
        "review_history": {
            "schema_version": schema_version,
            "audit_events_available": audit_available,
            "note": None if audit_available else (
                "Legacy (pre-v8) database read without migration; review history is "
                "unavailable and no historical event is invented."
            ),
        },
        "findings": findings,
        "counts": {
            "total": len(findings),
            "phase3": len(phase3),
            "visual": len(visual),
            "by_review_status": _counts(findings, "review_status"),
            "by_severity": _counts(findings, "severity"),
        },
        "coverage": coverage,
        "uncertainty": uncertainty,
        "inventory": inventory,
        "analysis_mode": analysis_mode,
        "notes": notes,
    }


def _counts(items: list[dict], key: str) -> dict:
    out: dict[str, int] = {}
    for it in items:
        value = it.get(key) or "unset"
        out[value] = out.get(value, 0) + 1
    return out


__all__ = [
    "CONTRACT_TYPE",
    "CONTRACT_VERSION",
    "VIEWER_CONTRACT",
    "build_review_contract",
]
