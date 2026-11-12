"""Universal input accountability for Offline Core 2 (read-only projection).

The engine already separates *content identity* (``source_files`` / ``pages``)
from *run membership* (``run_files`` / ``run_pages``). That model intentionally
lets two paths with identical bytes reuse the same extracted page evidence.

Offline Core 2 adds a third, additive layer: ``run_inputs`` records one durable
row per **selected input occurrence** (supported PDF, duplicate-content PDF,
unsupported file, corrupt file, encrypted file, zero-page PDF, ...) and
``run_input_pages`` maps each occurrence onto the shared evidence. This module
only *reads* that layer and reconciles it with the existing run/page state; it
never writes, migrates, calls a provider or invents a disposition.

Two different claims must never be conflated:

* **processing accountability** — every selected occurrence has a traceable
  terminal or pending disposition;
* **engineering comprehension** — whether the drawings were actually understood.
  A processed raster page with no OCR is accountable but not understood.

The projection returns both, explicitly.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any, Mapping

from .constants import (
    DET_COMPLETED,
    PAGE_ALTERNATIVE_REQUIRED,
    PAGE_EXTRACTED,
    PAGE_FAILED,
    PAGE_PENDING,
    PAGE_PROCESSING,
)

INPUT_ACCOUNTABILITY_VERSION = "1.1.0"

INPUT_KIND_PDF = "pdf"
INPUT_KIND_UNSUPPORTED = "unsupported"

INPUT_STATUS_ACCEPTED = "accepted"
INPUT_STATUS_PENDING = "pending"
INPUT_STATUS_PROCESSING = "processing"
INPUT_STATUS_PROCESSED = "processed"
INPUT_STATUS_PROCESSED_WITH_LIMITS = "processed_with_limits"
INPUT_STATUS_FAILED = "failed"
INPUT_STATUS_UNSUPPORTED = "unsupported"
INPUT_STATUS_UNREADABLE = "unreadable"
INPUT_STATUS_INVALID = "invalid"
INPUT_STATUS_ENCRYPTED = "encrypted"
INPUT_STATUS_ZERO_PAGES = "zero_pages"
INPUT_STATUS_CHANGED = "changed"
INPUT_STATUS_DISAPPEARED = "disappeared"
INPUT_STATUS_DEFERRED = "deferred"

DISPOSITION_PENDING = "pending"
DISPOSITION_PROCESSED = "processed"
DISPOSITION_LIMITED = "limited"
DISPOSITION_FAILED = "failed"
DISPOSITION_UNSUPPORTED = "unsupported"
DISPOSITION_DEFERRED = "deferred"

_TERMINAL_INPUT_STATUSES = frozenset({
    INPUT_STATUS_PROCESSED,
    INPUT_STATUS_PROCESSED_WITH_LIMITS,
    INPUT_STATUS_FAILED,
    INPUT_STATUS_UNSUPPORTED,
    INPUT_STATUS_UNREADABLE,
    INPUT_STATUS_INVALID,
    INPUT_STATUS_ENCRYPTED,
    INPUT_STATUS_ZERO_PAGES,
    INPUT_STATUS_CHANGED,
    INPUT_STATUS_DISAPPEARED,
})

_FAILED_INPUT_STATUSES = frozenset({
    INPUT_STATUS_FAILED,
    INPUT_STATUS_UNREADABLE,
    INPUT_STATUS_INVALID,
    INPUT_STATUS_ENCRYPTED,
    INPUT_STATUS_ZERO_PAGES,
    INPUT_STATUS_CHANGED,
    INPUT_STATUS_DISAPPEARED,
})


def disposition_for_status(status: str) -> str:
    """Map a detailed input status to its occurrence disposition."""

    value = str(status or "").strip()
    if value == INPUT_STATUS_UNSUPPORTED:
        return DISPOSITION_UNSUPPORTED
    if value == INPUT_STATUS_DEFERRED:
        return DISPOSITION_DEFERRED
    if value in _FAILED_INPUT_STATUSES:
        return DISPOSITION_FAILED
    if value == INPUT_STATUS_PROCESSED:
        return DISPOSITION_PROCESSED
    if value == INPUT_STATUS_PROCESSED_WITH_LIMITS:
        return DISPOSITION_LIMITED
    return DISPOSITION_PENDING


def input_occurrence_id(run_id: str, rel_path: str, kind: str, occurrence: int = 0) -> str:
    """Stable run-scoped occurrence identity (never derived from page content).

    Content hash deliberately does not participate: two distinct selected
    occurrences with identical bytes must remain distinct inputs. The optional
    ``occurrence`` index distinguishes an explicitly repeated selection of the
    same path.
    """

    payload = "\x1f".join(
        ("run-input-v1", str(run_id), str(kind), str(rel_path), str(int(occurrence)))
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"inp-{digest[:32]}"


def is_terminal_input_status(status: str) -> bool:
    return str(status or "") in _TERMINAL_INPUT_STATUSES


def _table_exists(db: Any, name: str) -> bool:
    try:
        row = db.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
        ).fetchone()
    except Exception:
        return False
    return row is not None


def _latest_detection(db: Any, run_id: str):
    try:
        return db.conn.execute(
            "SELECT detection_id, status, rule_set_version, index_digest, "
            "selected_rules_json FROM detection_runs WHERE run_id = ? "
            "ORDER BY COALESCE(completed_at, started_at, '') DESC, rowid DESC LIMIT 1",
            (run_id,),
        ).fetchone()
    except sqlite3.OperationalError:
        return None


def _native_comparison_event(db: Any, run_id: str) -> Mapping[str, Any] | None:
    try:
        row = db.conn.execute(
            "SELECT detail FROM run_events WHERE run_id = ? AND kind = ? "
            "ORDER BY event_id DESC LIMIT 1",
            (run_id, "native_dimension_comparison"),
        ).fetchone()
    except sqlite3.OperationalError:
        return None
    if row is None or not row["detail"]:
        return None
    try:
        payload = json.loads(row["detail"])
    except (TypeError, ValueError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, Mapping) else None


def _analysis_completeness_counts(db: Any, run_id: str) -> dict[str, int]:
    """OCR/native counts for the current run-scoped coverage rows (read-only)."""

    out = {
        "pages_total": 0,
        "native_complete_pages": 0,
        "ocr_required_pages": 0,
        "ocr_completed_pages": 0,
        "ocr_unread_regions": 0,
        "ocr_incomplete_pages": 0,
    }
    if not _table_exists(db, "analysis_run_completeness"):
        return out
    try:
        row = db.conn.execute(
            """
            SELECT
                COUNT(*) AS pages_total,
                COALESCE(SUM(CASE WHEN native_complete = 1 THEN 1 ELSE 0 END), 0)
                    AS native_complete_pages,
                COALESCE(SUM(CASE WHEN ocr_required = 1 THEN 1 ELSE 0 END), 0)
                    AS ocr_required_pages,
                COALESCE(SUM(CASE WHEN ocr_required = 1 AND ocr_complete = 1
                    THEN 1 ELSE 0 END), 0) AS ocr_completed_pages,
                COALESCE(SUM(regions_unread), 0) AS ocr_unread_regions,
                COALESCE(SUM(CASE WHEN ocr_required = 1 AND ocr_complete = 0
                    THEN 1 ELSE 0 END), 0) AS ocr_incomplete_pages
            FROM analysis_run_completeness
            WHERE analysis_run_id = ?
            """,
            (run_id,),
        ).fetchone()
    except sqlite3.OperationalError:
        return out
    if row is not None:
        for key in out:
            out[key] = int(row[key] or 0)
    return out


def _page_state_counts(db: Any, run_id: str) -> dict[str, int]:
    try:
        rows = db.conn.execute(
            "SELECT status, COUNT(*) AS n FROM run_pages WHERE run_id = ? "
            "GROUP BY status",
            (run_id,),
        ).fetchall()
    except sqlite3.OperationalError:
        return {}
    return {str(row["status"]): int(row["n"] or 0) for row in rows}


def _limited_page_uids(db: Any, run_id: str) -> set[str]:
    """Unique page identities carrying at least one limitation (read-only).

    A page can be failed, alternative-required *and* OCR-incomplete at the same
    time. A metric labelled "pages" must count that page once; the individual
    limitation events are reported separately.
    """
    found: set[str] = set()
    try:
        rows = db.conn.execute(
            "SELECT page_uid FROM run_pages WHERE run_id = ? AND status IN (?, ?)",
            (run_id, PAGE_FAILED, PAGE_ALTERNATIVE_REQUIRED),
        ).fetchall()
        found.update(str(row["page_uid"]) for row in rows if row["page_uid"])
    except sqlite3.OperationalError:
        pass
    if _table_exists(db, "analysis_run_completeness"):
        try:
            rows = db.conn.execute(
                "SELECT page_uid FROM analysis_run_completeness "
                "WHERE analysis_run_id = ? AND ocr_required = 1 AND ocr_complete = 0",
                (run_id,),
            ).fetchall()
            found.update(str(row["page_uid"]) for row in rows if row["page_uid"])
        except sqlite3.OperationalError:
            pass
    return found


def _occurrence_rows(db: Any, run_id: str) -> tuple[list[Any], dict[str, list[Any]], bool]:
    authoritative = _table_exists(db, "run_inputs")
    if not authoritative:
        return [], {}, False
    try:
        inputs = db.get_run_inputs(run_id)
        pages: dict[str, list[Any]] = {}
        for row in db.get_run_input_pages_for_run(run_id):
            pages.setdefault(str(row["input_id"]), []).append(row)
    except sqlite3.OperationalError:
        return [], {}, False
    return list(inputs), pages, True


def _legacy_occurrences(db: Any, run_id: str) -> list[dict[str, Any]]:
    """Explicit fallback for runs created before schema v18.

    It is marked ``authoritative: false`` in the projection and never invents a
    duplicate/unsupported disposition that was not recorded.
    """

    out: list[dict[str, Any]] = []
    try:
        run_files = db.get_run_files(run_id)
    except sqlite3.OperationalError:
        run_files = []
    for row in run_files:
        pages = db.get_run_pages_for_file(int(row["run_file_id"]))
        statuses = [str(p["status"]) for p in pages]
        if any(s in (PAGE_PENDING, PAGE_PROCESSING) for s in statuses):
            status = INPUT_STATUS_PENDING
        elif any(s == PAGE_FAILED for s in statuses):
            status = INPUT_STATUS_PROCESSED_WITH_LIMITS
        elif pages:
            status = INPUT_STATUS_PROCESSED
        else:
            status = str(row["status"] or INPUT_STATUS_PENDING)
        out.append({
            "input_id": f"legacy-{row['run_file_id']}",
            "rel_path": row["rel_path"],
            "kind": INPUT_KIND_PDF,
            "status": status,
            "disposition": disposition_for_status(status),
            "reason": row["first_error"],
            "page_count": int(row["page_count"] or len(pages)),
            "pages_discovered": int(row["page_count"] or len(pages)),
            "pages_registered": len(pages),
            "pages_processed": sum(
                1 for s in statuses
                if s in (PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED)
            ),
            "pages_failed": statuses.count(PAGE_FAILED),
            "content_duplicate_of_input_id": None,
            "run_file_id": int(row["run_file_id"]),
            "pages": [
                {
                    "page_index": int(p["page_index"]),
                    "page_uid": p["page_uid"],
                    "status": p["status"],
                    "disposition": _page_disposition(p["status"], p["reused"]),
                    "reused": bool(p["reused"]),
                    "reason": None,
                }
                for p in pages
            ],
        })
    return out


def _page_disposition(status: str, reused: Any) -> str:
    value = str(status or "")
    if value in (PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED):
        return "shared_evidence" if reused else "processed"
    if value == PAGE_FAILED:
        return "failed"
    if value in (PAGE_PENDING, PAGE_PROCESSING):
        return "pending"
    return value or "pending"


def _input_record(row: Any, pages: list[Any]) -> dict[str, Any]:
    data = dict(row)
    status = str(data.get("status") or INPUT_STATUS_PENDING)
    detail_pages: list[dict[str, Any]] = []
    for page in pages:
        detail_pages.append({
            "page_index": int(page["page_index"]),
            "page_uid": page["page_uid"],
            "status": page["disposition"],
            "disposition": page["disposition"],
            "reused": bool(page["reused"]),
            "reason": page["reason"],
            "run_page_id": page["run_page_id"],
        })
    return {
        "input_id": data["input_id"],
        "ordinal": int(data["ordinal"]),
        "rel_path": data["rel_path"],
        "kind": data["kind"],
        "status": status,
        "disposition": disposition_for_status(status),
        "reason": data.get("reason"),
        "sha256": data.get("sha256"),
        "size_bytes": data.get("size_bytes"),
        "run_file_id": data.get("run_file_id"),
        "page_count": int(data.get("page_count") or 0),
        "pages_discovered": int(
            data.get("pages_discovered") or data.get("page_count") or 0
        ),
        "pages_registered": int(data.get("pages_registered") or len(pages)),
        "pages_processed": int(data.get("pages_processed") or 0),
        "pages_failed": int(data.get("pages_failed") or 0),
        "content_duplicate_of_input_id": data.get("content_duplicate_of_input_id"),
        "pages": detail_pages,
    }


def reconcile_inputs(db: Any, run_id: str) -> dict[str, Any]:
    """Reconcile selected occurrences, pages and engineering stages (read-only)."""

    inputs, input_pages, authoritative = _occurrence_rows(db, run_id)
    if authoritative and inputs:
        records = [_input_record(row, input_pages.get(str(row["input_id"]), []))
                   for row in inputs]
    else:
        records = _legacy_occurrences(db, run_id)
        authoritative = False

    page_states = _page_state_counts(db, run_id)
    completeness = _analysis_completeness_counts(db, run_id)
    detection = _latest_detection(db, run_id)
    native_event = _native_comparison_event(db, run_id)

    selected = len(records)
    pdf_records = [r for r in records if r["kind"] == INPUT_KIND_PDF]
    unsupported = sum(1 for r in records if r["kind"] == INPUT_KIND_UNSUPPORTED)
    corrupted = sum(
        1 for r in records
        if r["status"] in {
            INPUT_STATUS_INVALID,
            INPUT_STATUS_UNREADABLE,
            INPUT_STATUS_ENCRYPTED,
            INPUT_STATUS_ZERO_PAGES,
            INPUT_STATUS_CHANGED,
            INPUT_STATUS_DISAPPEARED,
        }
    )
    accepted_pdfs = sum(
        1 for r in pdf_records
        if r["status"] not in {
            INPUT_STATUS_INVALID,
            INPUT_STATUS_UNREADABLE,
            INPUT_STATUS_ENCRYPTED,
            INPUT_STATUS_ZERO_PAGES,
            INPUT_STATUS_CHANGED,
            INPUT_STATUS_DISAPPEARED,
            INPUT_STATUS_UNSUPPORTED,
        }
    )
    pending_inputs = sum(1 for r in records if r["disposition"] == DISPOSITION_PENDING)
    deferred_inputs = sum(1 for r in records if r["disposition"] == DISPOSITION_DEFERRED)
    failed_inputs = sum(1 for r in records if r["disposition"] == DISPOSITION_FAILED)
    limited_inputs = sum(1 for r in records if r["disposition"] == DISPOSITION_LIMITED)
    processed_inputs = sum(1 for r in records if r["disposition"] == DISPOSITION_PROCESSED)
    duplicate_inputs = sum(
        1 for r in records if r.get("content_duplicate_of_input_id")
    )

    discovered_pages = sum(int(r["pages_discovered"]) for r in pdf_records)
    registered_pages = sum(int(r["pages_registered"]) for r in pdf_records)
    input_processed_pages = sum(int(r["pages_processed"]) for r in pdf_records)
    input_failed_pages = sum(int(r["pages_failed"]) for r in pdf_records)

    unique_pages = sum(page_states.values())
    pending_pages = int(page_states.get(PAGE_PENDING, 0)) + int(
        page_states.get(PAGE_PROCESSING, 0)
    )
    failed_pages = int(page_states.get(PAGE_FAILED, 0))
    alternative_pages = int(page_states.get(PAGE_ALTERNATIVE_REQUIRED, 0))
    native_pages = int(page_states.get(PAGE_EXTRACTED, 0))
    shared_evidence_reuses = sum(
        1 for r in records for p in r["pages"] if p.get("reused")
    )

    det_status = str(detection["status"]) if detection is not None else ""
    v1_complete = det_status == DET_COMPLETED
    native_status = ""
    native_refused = 0
    if native_event is not None:
        native_status = str(native_event.get("status") or "")
        native_refused = int(native_event.get("pairs_refused") or 0)
        v1_complete = v1_complete and native_status == "completed" and native_refused == 0

    ocr_incomplete = int(completeness["ocr_incomplete_pages"])
    limited_page_uids = _limited_page_uids(db, run_id)
    individual_limitation_events = failed_pages + alternative_pages + ocr_incomplete
    pending_work = pending_inputs + deferred_inputs + pending_pages
    # Every selected occurrence has a terminal disposition. This says the
    # inventory was reconciled, not that the drawings were analyzed successfully.
    accountability_complete = bool(
        selected > 0
        and pending_inputs == 0
        and deferred_inputs == 0
        and pending_pages == 0
        and all(is_terminal_input_status(r["status"]) for r in records)
    )
    # Successful processing additionally requires that no selected input or page
    # is failed/unsupported/corrupt and that required OCR completed. A run may
    # legitimately finish *accountable* with explicit limitations; it must not be
    # presented as a complete analysis.
    processing_complete = bool(
        accountability_complete
        and failed_inputs == 0
        and unsupported == 0
        and failed_pages == 0
        and ocr_incomplete == 0
    )
    # Workspace "outstanding" includes work that still needs an operator or a
    # successful stage, not merely rows that are still pending. Page-level
    # limitations are counted once per unique page (never as the sum of failed,
    # alternative-required and OCR-incomplete events); the individual event count
    # is reported separately in ``individual_limitation_events``.
    outstanding_work = (
        pending_work
        + failed_inputs
        + unsupported
        + len(limited_page_uids)
    )

    limitations: list[str] = []
    if not authoritative:
        limitations.append(
            "Occurrence-level accountability is not available for this historical "
            "run; the projection uses the legacy run_files/run_pages rows."
        )
    if unsupported:
        limitations.append(
            f"{unsupported} selected input(s) are not supported PDF files and were "
            "not analyzed."
        )
    if corrupted:
        limitations.append(
            f"{corrupted} selected PDF input(s) are corrupt, unreadable, encrypted "
            "or structurally unusable."
        )
    if duplicate_inputs:
        limitations.append(
            f"{duplicate_inputs} selected occurrence(s) reuse identical content; "
            "their evidence is shared but each occurrence keeps its own disposition."
        )
    if ocr_incomplete:
        limitations.append(
            f"{ocr_incomplete} page(s) required local OCR but did not complete it; "
            "they are not fully analyzed."
        )
    if alternative_pages:
        limitations.append(
            f"{alternative_pages} page(s) carry no native text and remain limited "
            "without a successful alternative read."
        )
    if failed_pages:
        limitations.append(f"{failed_pages} page(s) failed extraction.")
    if detection is None:
        limitations.append("No engineering detection pass exists yet.")
    elif det_status != DET_COMPLETED:
        limitations.append(
            f"The latest engineering detection pass is {det_status or 'unknown'}; "
            "engineering coverage is not complete."
        )
    if native_event is not None and v1_complete is False and native_status:
        limitations.append(
            f"The native type-level comparison is {native_status or 'unknown'}"
            + (f" with {native_refused} refused pair(s)" if native_refused else "")
            + "."
        )

    return {
        "version": INPUT_ACCOUNTABILITY_VERSION,
        "authoritative": bool(authoritative),
        "selected_occurrences": selected,
        "pdf_occurrences": len(pdf_records),
        "unsupported_inputs": unsupported,
        "accepted_supported_pdfs": accepted_pdfs,
        "corrupted_unreadable_inputs": corrupted,
        "duplicate_content_inputs": duplicate_inputs,
        "discovered_pdf_pages": discovered_pages,
        "registered_pages": registered_pages,
        "unique_evidence_pages": unique_pages,
        "input_processed_pages": input_processed_pages,
        "input_failed_pages": input_failed_pages,
        "shared_evidence_page_reuses": shared_evidence_reuses,
        "pages_analyzed_natively": native_pages,
        "pages_alternative_required": alternative_pages,
        "pages_requiring_ocr": int(completeness["ocr_required_pages"]),
        "pages_ocr_completed": int(completeness["ocr_completed_pages"]),
        "pages_ocr_incomplete": ocr_incomplete,
        "ocr_unread_regions": int(completeness["ocr_unread_regions"]),
        # Distinct unique page identities with at least one limitation, plus the
        # individual limitation events (which may be greater than the page count
        # when one page carries more than one limitation). Never present the
        # event count as a page count.
        "pages_limited_or_unreadable": len(limited_page_uids),
        "individual_limitation_events": individual_limitation_events,
        "limited_page_uids": sorted(limited_page_uids),
        "processed_inputs": processed_inputs,
        "limited_inputs": limited_inputs,
        "failed_inputs": failed_inputs,
        "pending_inputs": pending_inputs,
        "deferred_inputs": deferred_inputs,
        "outstanding_work": outstanding_work,
        "pending_work": pending_work,
        "work_disposition": {
            "runnable_pending_tasks": pending_work,
            "active_tasks": 0,
            "terminal_task_failures": 0,
            "uncertain_external_requests": 0,
            "unsupported_inputs": unsupported,
            "failed_input_occurrences": failed_inputs,
            "limited_or_deferred_inputs": limited_inputs + deferred_inputs,
            "limited_or_unreadable_pages": len(limited_page_uids),
            "individual_limitation_events": individual_limitation_events,
            "ocr_required_incomplete_pages": ocr_incomplete,
            "mandatory_open_questions": 0,
            "advisory_open_questions": 0,
        },
        "accountability_complete": accountability_complete,
        "processing_complete": processing_complete,
        "v1_complete": bool(v1_complete),
        "v1": {
            "detection_id": str(detection["detection_id"]) if detection else None,
            "detection_status": det_status or None,
            "native_comparison_status": native_status or None,
            "native_comparison_refused": native_refused,
        },
        "page_states": page_states,
        "inputs": records,
        "limitations": limitations,
    }


def merge_visual_completeness(
    reconciliation: Mapping[str, Any], visual: Mapping[str, Any] | None
) -> dict[str, Any]:
    """Combine processing/V1 accountability with the V2 visual ledger.

    V2 completeness is owned by the persisted visual task ledger; this function
    only lifts it into the same projection. It never converts a missing or
    uncertain V2 state into a success.
    """

    out = dict(reconciliation)
    v2_complete = False
    v2_status = None
    v2_pending = 0
    v2_running = 0
    v2_failed = 0
    v2_uncertain = 0
    v2_uncertain_external = 0
    unresolved_mandatory = 0
    unresolved_advisory = 0
    explicit_engineering_complete: bool | None = None
    explicit_partial: bool | None = None
    if isinstance(visual, Mapping):
        # The durable V2 ledger is authoritative even when a visual-run id is not
        # separately surfaced; never hide a real V2 outcome merely because the id
        # is absent, and never invent one when the caller says unavailable.
        if visual.get("available") is False or (
            visual.get("visual_run_id") is None and not visual.get("status")
        ):
            v2_status = None
        else:
            v2_status = str(visual.get("status") or "") or None
            if visual.get("engineering_complete") is not None:
                explicit_engineering_complete = bool(
                    visual.get("engineering_complete")
                )
            if visual.get("partial_coverage") is not None:
                explicit_partial = bool(visual.get("partial_coverage"))
        counts = visual.get("task_states")
        if isinstance(counts, Mapping):
            for key in ("pending", "blocked", "deferred", "running", "failed",
                        "skipped", "uncertain"):
                try:
                    value = int(counts.get(key) or 0)
                except (TypeError, ValueError):
                    value = 0
                if key == "pending":
                    v2_pending += value
                elif key == "running":
                    v2_running += value
                elif key in ("failed", "skipped", "blocked"):
                    v2_failed += value
                elif key in ("uncertain", "deferred"):
                    v2_uncertain += value
        try:
            unresolved_mandatory = int(visual.get("unresolved_mandatory") or 0)
            unresolved_advisory = int(visual.get("unresolved_advisory") or 0)
            unresolved = unresolved_mandatory + unresolved_advisory
        except (TypeError, ValueError):
            unresolved_mandatory = 0
            unresolved_advisory = 0
            unresolved = 0
        # A deferred/uncertain *local* task is outstanding work, not evidence
        # that an external provider request may have been transmitted. Only the
        # explicit provider accounting supplied by the caller may raise the
        # external-request count; missing accounting stays at zero (fail closed
        # towards "nothing was sent", never towards "something may have been").
        try:
            v2_uncertain_external = max(
                0, int(visual.get("uncertain_external_requests") or 0)
            )
        except (TypeError, ValueError):
            v2_uncertain_external = 0
        v2_uncertain += max(0, unresolved)
        v2_complete = bool(
            v2_status == "completed"
            and v2_pending == 0
            and v2_running == 0
            and v2_failed == 0
            and v2_uncertain == 0
        )
        if explicit_engineering_complete is False:
            v2_complete = False
        if explicit_partial is True:
            v2_complete = False
    out["v2"] = {
        "status": v2_status,
        "complete": v2_complete,
        "pending_tasks": v2_pending,
        "running_tasks": v2_running,
        "failed_tasks": v2_failed,
        "uncertain_tasks": v2_uncertain,
        "uncertain_external_requests": v2_uncertain_external,
        "unresolved_mandatory": unresolved_mandatory,
        "unresolved_advisory": unresolved_advisory,
    }
    out["v2_complete"] = v2_complete
    out["engineering_complete"] = bool(out.get("v1_complete") and v2_complete)
    out["outstanding_work"] = int(out.get("outstanding_work") or 0) + (
        v2_pending + v2_running + v2_uncertain
    )
    out["complete"] = bool(
        out.get("processing_complete") and out.get("engineering_complete")
    )
    # Keep the dimensions separate. ``outstanding_work`` is a single aggregate for
    # compatibility; the UI/PDF must use this breakdown so a terminal failure or a
    # mandatory open question is never labelled as a runnable "pending job".
    out["work_disposition"] = {
        "runnable_pending_tasks": int(out.get("pending_work") or 0) + int(v2_pending),
        "active_tasks": int(v2_running),
        "terminal_task_failures": int(v2_failed),
        "uncertain_external_requests": int(
            (out.get("v2") or {}).get("uncertain_external_requests") or 0
        ),
        "unsupported_inputs": int(out.get("unsupported_inputs") or 0),
        "failed_input_occurrences": int(out.get("failed_inputs") or 0),
        "limited_or_deferred_inputs": int(out.get("limited_inputs") or 0)
        + int(out.get("deferred_inputs") or 0),
        "limited_or_unreadable_pages": int(
            out.get("pages_limited_or_unreadable") or 0
        ),
        "individual_limitation_events": int(
            out.get("individual_limitation_events") or 0
        ),
        "ocr_required_incomplete_pages": int(out.get("pages_ocr_incomplete") or 0),
        "mandatory_open_questions": int(unresolved_mandatory),
        "advisory_open_questions": int(unresolved_advisory),
    }
    if not v2_complete:
        limitations = list(out.get("limitations") or [])
        if v2_status is None:
            limitations.append("No V2 engineering pass exists yet.")
        else:
            limitations.append(
                f"The V2 engineering pass is {v2_status or 'unknown'} with "
                f"{v2_pending + v2_running + v2_failed + v2_uncertain} unresolved "
                "task(s)."
            )
        out["limitations"] = list(dict.fromkeys(limitations))
    return out


__all__ = [
    "DISPOSITION_DEFERRED",
    "DISPOSITION_FAILED",
    "DISPOSITION_LIMITED",
    "DISPOSITION_PENDING",
    "DISPOSITION_PROCESSED",
    "DISPOSITION_UNSUPPORTED",
    "INPUT_ACCOUNTABILITY_VERSION",
    "INPUT_KIND_PDF",
    "INPUT_KIND_UNSUPPORTED",
    "INPUT_STATUS_ACCEPTED",
    "INPUT_STATUS_CHANGED",
    "INPUT_STATUS_DEFERRED",
    "INPUT_STATUS_DISAPPEARED",
    "INPUT_STATUS_ENCRYPTED",
    "INPUT_STATUS_FAILED",
    "INPUT_STATUS_INVALID",
    "INPUT_STATUS_PENDING",
    "INPUT_STATUS_PROCESSED",
    "INPUT_STATUS_PROCESSED_WITH_LIMITS",
    "INPUT_STATUS_PROCESSING",
    "INPUT_STATUS_UNREADABLE",
    "INPUT_STATUS_UNSUPPORTED",
    "INPUT_STATUS_ZERO_PAGES",
    "disposition_for_status",
    "input_occurrence_id",
    "is_terminal_input_status",
    "merge_visual_completeness",
    "reconcile_inputs",
]
