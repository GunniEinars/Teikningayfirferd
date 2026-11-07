"""In-app technical-drafter qualification workflow (GENERALIZATION-5A).

This module is deliberately *separate* from the engineering evidence and from
the ordinary Phase 5C finding-review service. It does three bounded things:

1. It exposes the six neutral G5 reviewer tasks for the selected, authoritative
   analysis run, but only after the persisted evidence has been re-verified
   against the sanitized task package and the run's source-set digest.
2. It gives the reviewer neutral PDF evidence anchors (source/target sheet,
   page and recorded bounding box) without revealing the engine conclusion.
   The engine interpretation is a separate, explicit read.
3. It records human decisions, partial drafts and manual-vs-assisted
   observations in an append-only JSONL sidecar. A record is never written into
   the review database and never changes comparison, finding, annotation or
   review state.

What this module does **not** claim
-----------------------------------
* A record's ``human_qualification`` flag is a self-declaration, not an
  authenticated identity. Records carry ``attribution="self_declared"``.
* Synthetic/test records are marked ``record_class="synthetic_test"`` and never
  count as a completed human case.
* A partial draft never counts as a completed decision.
* No time saving is computed unless both sides of a planned pair are observed.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

QUALIFICATION_VERSION = "1.0.0"
RECORD_VERSION = "1.1.0"
DRAFT_RECORD_VERSION = "1.0.0"
TRIAL_RECORD_VERSION = "1.1.0"
TASK_ASSET_VERSION = "1.0.0"
TASK_ASSET_FILENAME = "generalization_5_qualification.json"

DECISIONS = ("valid", "invalid", "ambiguous", "cannot_determine")
RECORD_CLASSES = ("human_qualification", "synthetic_test")
CAPTURE_CHANNELS = ("in_app_qualification_ui", "synthetic_bridge_test")
CORRECTNESS = ("correct", "incorrect", "cannot_determine")
TIMING_BASES = ("application_observed", "self_reported", "mixed")
ASSISTANCE_QUALITY = ("useful", "misleading", "not_applicable", "not_observed")

#: Neutral in-app titles. The G5 task titles for several cases contain wording
#: that presupposes a verdict; the neutral question and this title are what the
#: reviewer sees before the engine interpretation is explicitly revealed.
NEUTRAL_TITLES: dict[str, str] = {
    "G5-Q1": "Grunnmynd og deiliteikning: hvað segja gögnin?",
    "G5-Q2": "Prentað einingarmerki og mál innan sýnar",
    "G5-Q3": "HEB160 þverskurðarmál á tveimur teikningum",
    "G5-Q4": "Upprunasýn og markvísun: hvaða samband er staðfest?",
    "G5-Q5": "U2-mál á tveimur teikningum: hvaða fullyrðingu styðja gögnin?",
    "G5-Q6": "Prentað kall og markteikning: hvað þarf til að staðfesta leiðsögn?",
}

#: Conservative confidentiality detector, matching the G5 sidecar workflow.
CONFIDENTIAL_PATTERNS: tuple[str, ...] = (
    r"[A-Za-z]:\\",
    r"\.pdf\b",
    r"\bC\d{2}\.\d{3}\b",
    r"\bprj-[0-9a-f]{8,}\b",
    r"\brun-\d{8}-",
    r"\bcase-[A-Za-z0-9]+",
)


class QualificationError(RuntimeError):
    """Base class for a refused qualification operation."""


class QualificationUnavailableError(QualificationError):
    """The task package does not match the selected run or the engine."""


class QualificationValidationError(QualificationError):
    """A reviewer record is incomplete, inconsistent or confidential."""


# ---------------------------------------------------------------------------
# Small deterministic helpers
# ---------------------------------------------------------------------------


def now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
    )


def short(value: Any) -> str:
    text = str(value or "")
    return sha256_text(text)[:12] if text else ""


def _asset_candidates() -> list[Path]:
    here = Path(__file__).resolve().parent
    candidates = [here / "assets" / TASK_ASSET_FILENAME]
    meipass = getattr(__import__("sys"), "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "bim_engine" / "assets" / TASK_ASSET_FILENAME)
    return candidates


def load_task_asset(path: Path | str | None = None) -> dict[str, Any]:
    """Load the sanitized G5 task asset and validate its shape."""

    candidates = [Path(path)] if path else _asset_candidates()
    last_error: Exception | None = None
    for candidate in candidates:
        try:
            if not candidate.is_file():
                continue
            payload = json.loads(candidate.read_text(encoding="utf-8"))
            break
        except Exception as exc:  # noqa: BLE001 - report the real local reason
            last_error = exc
            continue
    else:
        raise QualificationUnavailableError(
            "G5 verkefnapakkinn fannst ekki í greiningarvélinni"
            + (f": {last_error}" if last_error else "")
        )
    if not isinstance(payload, dict) or not isinstance(payload.get("tasks"), list):
        raise QualificationUnavailableError("G5 verkefnapakkinn er ógildur")
    if len(payload["tasks"]) != 6:
        raise QualificationUnavailableError(
            "G5 verkefnapakkinn verður að innihalda sex verkefni"
        )
    return payload


def current_engine_versions() -> dict[str, str]:
    """Read the authoritative presentation/contract versions without mutation."""

    from . import (
        analysis_coverage,
        drawing_set_review,
        report_pdf,
        review_assistant,
        review_contract,
        view_references,
    )

    return {
        "contract_version": getattr(review_contract, "CONTRACT_VERSION", ""),
        "coverage_version": getattr(analysis_coverage, "COVERAGE_VERSION", ""),
        "view_reference_version": getattr(view_references, "VIEW_REFERENCE_VERSION", ""),
        "drawing_set_review_version": getattr(
            drawing_set_review, "DRAWING_SET_REVIEW_VERSION", ""
        ),
        "report_version": getattr(report_pdf, "REPORT_VERSION", ""),
        "assistant_version": getattr(review_assistant, "ASSISTANT_VERSION", ""),
    }


def _row_dict(row: Any) -> dict[str, Any]:
    return {key: row[key] for key in row.keys()}


def _bbox(value: Any) -> list[float] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    try:
        return [float(item) for item in value]
    except (TypeError, ValueError):
        return None


def _bbox_close(left: Any, right: Any, tolerance: float = 0.06) -> bool:
    lbox, rbox = _bbox(left), _bbox(right)
    if lbox is None or rbox is None:
        return False
    return all(abs(a - b) <= tolerance for a, b in zip(lbox, rbox))


def _union_bboxes(*values: Any) -> list[float] | None:
    boxes = [box for box in (_bbox(value) for value in values) if box is not None]
    if not boxes:
        return None
    return [
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    ]


def _inside(bbox: Any, page: Mapping[str, Any]) -> bool:
    box = _bbox(bbox)
    if box is None:
        return False
    width = page.get("width_pt")
    height = page.get("height_pt")
    if width is None or height is None:
        return False
    x0, y0, x1, y1 = box
    return 0.0 <= x0 <= x1 <= float(width) and 0.0 <= y0 <= y1 <= float(height)


def _heading_matches_label(heading: Any, label: Any) -> bool:
    """True when a printed view heading identifies the callout label."""

    text = re.sub(r"\s+", " ", str(heading or "").strip().upper())
    wanted = str(label or "").strip().upper()
    if not text or not wanted:
        return False
    tokens = text.replace(".", " ").split()
    return bool(tokens) and tokens[0] == wanted


def _sanitize_text(value: Any, field: str) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    for pattern in CONFIDENTIAL_PATTERNS:
        if re.search(pattern, text, re.I):
            raise QualificationValidationError(
                f"{field} virðist innihalda trúnaðarupplýsingar um teikningu; "
                "notaðu SHEET-NNN heiti"
            )
    return text


def _sanitize_list(value: Any, field: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise QualificationValidationError(f"{field} verður að vera listi")
    if len(value) > 10:
        raise QualificationValidationError(f"{field} má innihalda að hámarki 10 atriði")
    out: list[str] = []
    for item in value:
        text = _sanitize_text(item, field)
        if len(text) > 200:
            raise QualificationValidationError(
                f"{field} atriði mega vera að hámarki 200 stafir"
            )
        if text:
            out.append(text)
    return out


def _require_choice(value: Any, field: str, choices: Iterable[str]) -> str:
    text = str(value or "").strip()
    allowed = set(choices)
    if text not in allowed:
        raise QualificationValidationError(
            f"{field} verður að vera eitt af: {', '.join(sorted(allowed))}"
        )
    return text


def _optional_bool(value: Any, field: str) -> bool | None:
    if value is None:
        return None
    if not isinstance(value, bool):
        raise QualificationValidationError(f"{field} verður að vera true, false eða null")
    return value


def _number(value: Any, field: str, *, minimum: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise QualificationValidationError(f"{field} verður að vera mæld tala")
    number = float(value)
    if not number >= minimum:
        raise QualificationValidationError(f"{field} verður að vera >= {minimum}")
    return round(number, 3)


def _integer(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise QualificationValidationError(f"{field} verður að vera heiltala")
    if value < 0:
        raise QualificationValidationError(f"{field} má ekki vera neikvætt")
    return value


def _optional_number(value: Any, field: str) -> float | None:
    if value is None:
        return None
    return _number(value, field)


def _optional_integer(value: Any, field: str) -> int | None:
    if value is None:
        return None
    return _integer(value, field)


def _optional_choice(
    value: Any, field: str, choices: Iterable[str]
) -> str | None:
    if value is None:
        return None
    return _require_choice(value, field, choices)


# ---------------------------------------------------------------------------
# Persisted-evidence verification
# ---------------------------------------------------------------------------


def _run_row(conn: sqlite3.Connection, run_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    if row is None:
        raise QualificationUnavailableError(f"greining fannst ekki: {run_id}")
    return _row_dict(row)


def _page_map(conn: sqlite3.Connection, run_id: str) -> dict[str, dict[str, Any]]:
    rows = conn.execute(
        "SELECT rp.page_uid, rp.page_index, rf.rel_path, rf.sha256, rf.page_count, "
        "p.width_pt, p.height_pt, p.rotation "
        "FROM run_pages rp JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "LEFT JOIN pages p ON p.page_uid = rp.page_uid "
        "WHERE rp.run_id = ? ORDER BY rf.run_file_id, rp.page_index",
        (run_id,),
    )
    out: dict[str, dict[str, Any]] = {}
    for rank, row in enumerate(rows, start=1):
        item = _row_dict(row)
        item["sheet"] = f"SHEET-{rank:03d}"
        out[str(item["page_uid"])] = item
    return out


def _views(conn: sqlite3.Connection, run_id: str) -> dict[str, dict[str, Any]]:
    rows = conn.execute(
        "SELECT view_key, page_uid, heading, heading_bbox_json, scope_kind, "
        "scale_status FROM drawing_views WHERE run_id = ?",
        (run_id,),
    )
    return {short(row["view_key"]): _row_dict(row) for row in rows}


def _annotations(conn: sqlite3.Connection, run_id: str) -> dict[str, dict[str, Any]]:
    rows = conn.execute(
        "SELECT annotation_key, page_uid, status, printed_value, property_name, "
        "text_bbox_json, evidence_json, identity_scope, stage "
        "FROM dimension_annotations WHERE run_id = ?",
        (run_id,),
    )
    return {short(row["annotation_key"]): _row_dict(row) for row in rows}


def _references(conn: sqlite3.Connection, run_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT r.reference_id, r.page_uid, r.reference_type, r.raw_identifier, "
        "r.normalized_identifier, r.resolved_target_page_uid, r.resolution_status, "
        "r.x0, r.y0, r.x1, r.y1, r.marker_id, m.marker_label, m.marker_kind, "
        "m.x0 AS mx0, m.y0 AS my0, m.x1 AS mx1, m.y1 AS my1 "
        'FROM "references" r LEFT JOIN markers m ON m.marker_id = r.marker_id '
        "WHERE r.run_id = ?",
        (run_id,),
    )
    return [_row_dict(row) for row in rows]


def _comparisons(conn: sqlite3.Connection, run_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT comparison_id, source_page_uid, target_page_uid, source_value, "
        "target_value, comparison_state, deterministic_json "
        "FROM visual_comparisons WHERE run_id = ? ORDER BY comparison_id",
        (run_id,),
    )
    out: list[dict[str, Any]] = []
    for row in rows:
        item = _row_dict(row)
        try:
            item["payload"] = json.loads(item.get("deterministic_json") or "{}")
        except json.JSONDecodeError:
            item["payload"] = {}
        out.append(item)
    return out


def source_set_digest(conn: sqlite3.Connection, run_id: str) -> str:
    """The same combined source-set digest used by the G4H/G5 package builders."""

    hashes: list[str] = []
    for row in conn.execute(
        "SELECT evidence_json FROM drawing_identities WHERE run_id = ?", (run_id,)
    ):
        try:
            evidence = json.loads(row["evidence_json"] or "{}")
        except json.JSONDecodeError:
            continue
        if evidence.get("source_sha256"):
            hashes.append(str(evidence["source_sha256"]))
    if not hashes:
        return ""
    return sha256_text("".join(sorted(hashes)))


def _case_engine_digest(case: Mapping[str, Any]) -> str:
    return sha256_text(canonical_json(case.get("engine_conclusion") or {}))


def _page_for_sheet(
    pages: Mapping[str, Mapping[str, Any]], sheet: Any
) -> tuple[str, dict[str, Any]] | tuple[None, None]:
    for uid, page in pages.items():
        if page.get("sheet") == sheet:
            return uid, dict(page)
    return None, None


def _evidence_side(
    page: Mapping[str, Any],
    bbox: Any,
    *,
    role: str,
    view: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Build one already-shaped EvidenceSide for the existing PdfPane."""

    box = _bbox(bbox)
    width = page.get("width_pt")
    height = page.get("height_pt")
    rect = None
    if box is not None:
        rect = {
            "x0": box[0],
            "y0": box[1],
            "x1": box[2],
            "y1": box[3],
            "width": box[2] - box[0],
            "height": box[3] - box[1],
        }
    return {
        "role": role,
        "evidence_role": "qualification_evidence",
        "observed_evidence": True,
        "evidence_id": None,
        "drawing_identifier": page.get("sheet"),
        "reference_identifier": None,
        "marker_label": None,
        "page_uid": page.get("page_uid"),
        "page_index": page.get("page_index"),
        "pdf": {
            "rel_path": page.get("rel_path"),
            "content_sha256": page.get("sha256"),
            "size_bytes": None,
            "available": bool(page.get("rel_path")),
        },
        "frame": {
            "page_rect": [0.0, 0.0, float(width or 0.0), float(height or 0.0)],
            "rotation": page.get("rotation"),
            "coordinate_origin": "top_left",
            "coordinate_unit": "pt",
        },
        "location": {
            "status": "exact" if rect else "sheet_only",
            "reason": "recorded qualification evidence bbox",
            "rect": rect,
            "point": None,
            "source_text": None,
            "native_span_anchor": None,
            "confidence": None,
            "provenance": {
                "view_key": view.get("view_key") if view else None,
                "view_heading": view.get("heading") if view else None,
                "qualification_evidence": True,
            },
        },
    }


def _match_comparison(
    task: Mapping[str, Any],
    source_uid: str | None,
    target_uid: str | None,
    comparisons: Iterable[Mapping[str, Any]],
) -> dict[str, Any] | None:
    conclusion = task.get("engine_conclusion") or {}
    expected_source = conclusion.get("source") or {}
    expected_target = conclusion.get("target") or {}
    for row in comparisons:
        payload = row.get("payload") or {}
        if payload.get("element_identifier") != conclusion.get("element_identifier"):
            continue
        if payload.get("property_name") != conclusion.get("property_name"):
            continue
        if payload.get("direction") != conclusion.get("direction"):
            continue
        if row.get("source_page_uid") != source_uid:
            continue
        if row.get("target_page_uid") != target_uid:
            continue
        source_geometry = (payload.get("source") or {}).get("evidence_geometry") or {}
        target_geometry = (payload.get("target") or {}).get("evidence_geometry") or {}
        if short(source_geometry.get("annotation_key")) != expected_source.get(
            "annotation_key"
        ):
            continue
        if short(target_geometry.get("annotation_key")) != expected_target.get(
            "annotation_key"
        ):
            continue
        return row
    return None


def _match_reference(
    task: Mapping[str, Any],
    source_uid: str | None,
    references: Iterable[Mapping[str, Any]],
) -> dict[str, Any] | None:
    source = task.get("source") or {}
    expected_bbox = source.get("evidence_bbox")
    expected_marker = source.get("marker_bbox") or source.get("mark_bbox")
    for row in references:
        if row.get("page_uid") != source_uid:
            continue
        if not _bbox_close(
            [row.get("x0"), row.get("y0"), row.get("x1"), row.get("y1")], expected_bbox
        ):
            continue
        if expected_marker and not _bbox_close(
            [row.get("mx0"), row.get("my0"), row.get("mx1"), row.get("my1")],
            expected_marker,
        ):
            continue
        return dict(row)
    return None


def _verify_comparison_task(
    task: Mapping[str, Any],
    pages: Mapping[str, Mapping[str, Any]],
    views: Mapping[str, Mapping[str, Any]],
    annotations: Mapping[str, Mapping[str, Any]],
    comparisons: Iterable[Mapping[str, Any]],
) -> tuple[bool, list[str], dict[str, Any] | None]:
    reasons: list[str] = []
    conclusion = task.get("engine_conclusion") or {}
    expected_source = conclusion.get("source") or {}
    expected_target = conclusion.get("target") or {}
    source_uid, source_page = _page_for_sheet(pages, expected_source.get("sheet"))
    target_uid, target_page = _page_for_sheet(pages, expected_target.get("sheet"))
    if not source_page:
        reasons.append("upprunablað fannst ekki í greiningunni")
    if not target_page:
        reasons.append("markblað fannst ekki í greiningunni")
    if source_page and not _inside(expected_source.get("evidence_bbox"), source_page):
        reasons.append("upprunamerking er utan blaðs")
    if target_page and not _inside(expected_target.get("evidence_bbox"), target_page):
        reasons.append("markmerking er utan blaðs")
    if source_page and expected_source.get("mark_bbox") and not _inside(
        expected_source.get("mark_bbox"), source_page
    ):
        reasons.append("upprunamerki er utan blaðs")
    if target_page and expected_target.get("mark_bbox") and not _inside(
        expected_target.get("mark_bbox"), target_page
    ):
        reasons.append("markmerki er utan blaðs")

    matched = (
        _match_comparison(task, source_uid, target_uid, comparisons)
        if source_page and target_page
        else None
    )
    if matched is None:
        reasons.append("samanburðarskrá fannst ekki eða passar ekki við verkefnið")
        return False, reasons, None

    payload = matched.get("payload") or {}
    checks: list[tuple[str, bool]] = [
        ("scope", payload.get("scope") == conclusion.get("scope")),
        (
            "comparison_state",
            payload.get("comparison_state") == conclusion.get("comparison_state"),
        ),
        (
            "provenance_class",
            payload.get("provenance_class") == conclusion.get("provenance_class"),
        ),
        (
            "evidence_authority",
            payload.get("evidence_authority") == conclusion.get("evidence_authority"),
        ),
        (
            "correspondence_basis",
            payload.get("correspondence_basis") == conclusion.get("correspondence_basis"),
        ),
    ]
    for name, ok in checks:
        if not ok:
            reasons.append(f"samanburður passar ekki við verkefnið ({name})")

    source_geometry = (payload.get("source") or {}).get("evidence_geometry") or {}
    target_geometry = (payload.get("target") or {}).get("evidence_geometry") or {}
    if not _bbox_close(
        source_geometry.get("text_bbox"), expected_source.get("evidence_bbox")
    ):
        reasons.append("upprunamerking passar ekki við samanburðarskrá")
    if not _bbox_close(
        target_geometry.get("text_bbox"), expected_target.get("evidence_bbox")
    ):
        reasons.append("markmerking passar ekki við samanburðarskrá")
    if not _bbox_close(
        source_geometry.get("mark_bbox"), expected_source.get("mark_bbox")
    ):
        reasons.append("upprunamerki passar ekki við samanburðarskrá")
    if not _bbox_close(
        target_geometry.get("mark_bbox"), expected_target.get("mark_bbox")
    ):
        reasons.append("markmerki passar ekki við samanburðarskrá")

    try:
        source_value = float(matched.get("source_value"))
        target_value = float(matched.get("target_value"))
        if abs(source_value - float(conclusion.get("source_value"))) > 0.001:
            reasons.append("upprunagildi passar ekki við samanburðarskrá")
        if abs(target_value - float(conclusion.get("target_value"))) > 0.001:
            reasons.append("markgildi passar ekki við samanburðarskrá")
    except (TypeError, ValueError):
        reasons.append("samanburðargildi vantar")

    if source_geometry.get("declared_scale") != conclusion.get("source_scale"):
        reasons.append("upprunakvarði passar ekki við samanburðarskrá")
    if target_geometry.get("declared_scale") != conclusion.get("target_scale"):
        reasons.append("markkvarði passar ekki við samanburðarskrá")

    # The annotation keys must also exist in the persisted annotation layer.
    if short(
        (annotations.get(str(expected_source.get("annotation_key") or "")) or {}).get(
            "annotation_key"
        )
    ) != expected_source.get("annotation_key"):
        reasons.append("upprunaskýring fannst ekki")
    if short(
        (annotations.get(str(expected_target.get("annotation_key") or "")) or {}).get(
            "annotation_key"
        )
    ) != expected_target.get("annotation_key"):
        reasons.append("markskýring fannst ekki")

    summary = {
        "comparison_id": matched.get("comparison_id"),
        "source_value": matched.get("source_value"),
        "target_value": matched.get("target_value"),
        "source_scale": source_geometry.get("declared_scale"),
        "target_scale": target_geometry.get("declared_scale"),
    }
    return not reasons, reasons, summary


def _navigation_conclusion(task: Mapping[str, Any]) -> Mapping[str, Any]:
    conclusion = task.get("engine_conclusion") or {}
    nested = conclusion.get("navigation_candidate")
    return nested if isinstance(nested, Mapping) else conclusion


def _verify_navigation_task(
    task: Mapping[str, Any],
    pages: Mapping[str, Mapping[str, Any]],
    views: Mapping[str, Mapping[str, Any]],
    references: Iterable[Mapping[str, Any]],
) -> tuple[bool, list[str], dict[str, Any] | None]:
    reasons: list[str] = []
    conclusion = _navigation_conclusion(task)
    source = task.get("source") or {}
    target = task.get("target") or {}
    source_uid, source_page = _page_for_sheet(pages, source.get("sheet"))
    target_uid, target_page = _page_for_sheet(pages, target.get("sheet"))
    if not source_page:
        reasons.append("upprunablað fannst ekki í greiningunni")
    if not target_page:
        reasons.append("markblað fannst ekki í greiningunni")
    if source_page and not _inside(source.get("evidence_bbox"), source_page):
        reasons.append("upprunamerking er utan blaðs")
    if source_page and (source.get("marker_bbox") or source.get("mark_bbox")):
        if not _inside(
            source.get("marker_bbox") or source.get("mark_bbox"), source_page
        ):
            reasons.append("upprunamerki er utan blaðs")

    reference = (
        _match_reference(task, source_uid, references) if source_page else None
    )
    if reference is None:
        reasons.append("tilvísunarskrá fannst ekki eða passar ekki við verkefnið")
        return False, reasons, None
    if reference.get("resolved_target_page_uid") != target_uid:
        reasons.append("tilvísun bendir ekki á markblaðið")

    target_view_key = target.get("view_key")
    target_view = views.get(str(target_view_key or ""))
    if conclusion.get("relationship_status") == "admitted":
        if not target_view or target_view.get("page_uid") != target_uid:
            reasons.append("marksýn fannst ekki á markblaðinu")
        if not _heading_matches_label(
            (target_view or {}).get("heading"), conclusion.get("printed_marker_label")
        ):
            reasons.append("fyrirsögn marksýnar passar ekki við hringmerkinguna")
    else:
        # An unresolved case must not have acquired a selected target view.
        if target_view_key:
            reasons.append("óleyst verkefni hefur óvænta marksýn")

    return (
        not reasons,
        reasons,
        {
            "reference_id": reference.get("reference_id"),
            "resolved_target_page_uid": reference.get("resolved_target_page_uid"),
            "resolution_status": reference.get("resolution_status"),
            "target_view_key": target_view_key,
        },
    )


def _verify_stage_e(
    task: Mapping[str, Any],
    annotations: Mapping[str, Mapping[str, Any]],
) -> list[str]:
    stage_e = (task.get("engine_conclusion") or {}).get("stage_e_subject")
    if not isinstance(stage_e, Mapping):
        return []
    reasons: list[str] = []
    annotation = annotations.get(str(stage_e.get("annotation_key") or ""))
    if annotation is None:
        return ["stig-E skýring fannst ekki"]
    try:
        evidence = json.loads(annotation.get("evidence_json") or "{}")
    except json.JSONDecodeError:
        evidence = {}
    geometric = evidence.get("geometric_subject") or {}
    if str(geometric.get("stage") or "").upper() != "E":
        reasons.append("skýringin er ekki skráð á stigi E")
    if not _bbox_close(evidence.get("text_bbox"), stage_e.get("evidence_bbox")):
        reasons.append("stig-E merking passar ekki við skýringuna")
    cross = geometric.get("cross_view_correspondence") or {}
    if cross.get("status") != "withheld_no_validated_view_relationship":
        reasons.append("millisýnar-tenging stig-E er ekki skráð óstaðfest")
    if cross.get("comparison_admitted"):
        reasons.append("stig-E hefur óvænta samanburðarheimild")
    return reasons


def evaluate_run(
    db: Any, run_id: str, asset: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Verify the task package against one authoritative run.

    The returned payload is safe to show *before* the reviewer chooses to reveal
    the engine interpretation: it contains neutral questions, evidence anchors
    and missing-evidence prompts, not the engine conclusion.
    """

    package = dict(asset or load_task_asset())
    conn = db.conn
    run = _run_row(conn, run_id)
    pages = _page_map(conn, run_id)
    views = _views(conn, run_id)
    annotations = _annotations(conn, run_id)
    references = _references(conn, run_id)
    comparisons = _comparisons(conn, run_id)

    current_source = source_set_digest(conn, run_id)
    package_source = str(
        (package.get("source_set") or {}).get("combined_source_sha256") or ""
    )
    versions = current_engine_versions()
    package_versions = package.get("engine_versions") or {}
    version_mismatches = {
        key: {"package": value, "engine": versions.get(key)}
        for key, value in package_versions.items()
        if versions.get(key) != value
    }

    reasons: list[str] = []
    if not current_source:
        reasons.append("upprunasafn greiningarinnar hefur ekkert auðkenni")
    elif current_source != package_source:
        reasons.append("upprunasafn passar ekki við G5 verkefnapakkann")
    if version_mismatches:
        reasons.append("útgáfur greiningarvélarinnar passa ekki við G5 verkefnapakkann")

    source_ok = not reasons
    tasks: list[dict[str, Any]] = []
    task_by_id: dict[str, dict[str, Any]] = {}
    for task in package.get("tasks") or []:
        task_id = str(task.get("task_id"))
        task_engine_digest = _case_engine_digest(task)
        checks: list[str] = []
        current_evidence: dict[str, Any] | None = None
        if source_ok:
            conclusion = task.get("engine_conclusion") or {}
            if "element_identifier" in conclusion:
                ok, checks, current_evidence = _verify_comparison_task(
                    task, pages, views, annotations, comparisons
                )
            else:
                ok, checks, current_evidence = _verify_navigation_task(
                    task, pages, views, references
                )
            if ok:
                checks = _verify_stage_e(task, annotations)
                ok = not checks
            if not ok:
                reasons_here = checks or ["gögn passar ekki við verkefnið"]
            else:
                reasons_here = []
        else:
            reasons_here = list(reasons)
        available = source_ok and not reasons_here

        source = task.get("source") or {}
        target = task.get("target") or {}
        source_uid, source_page = _page_for_sheet(pages, source.get("sheet"))
        target_uid, target_page = _page_for_sheet(pages, target.get("sheet"))
        source_view = views.get(str(source.get("view_key") or ""))
        target_view = views.get(str(target.get("view_key") or ""))

        neutral = {
            "task_id": task_id,
            "origin_case_id": task.get("origin_case_id"),
            "kind": task.get("kind"),
            "title_is": NEUTRAL_TITLES.get(task_id, task.get("title_is")),
            "question_is": task.get("question_is"),
            "review_intent": task.get("review_intent"),
            "run_id": run_id,
            "source": {
                "sheet": source.get("sheet"),
                "page_index": source_page.get("page_index") if source_page else None,
                "view_heading": source_view.get("heading") if source_view else source.get("view_heading"),
                "evidence_side": (
                    _evidence_side(
                        source_page,
                        _union_bboxes(
                            source.get("evidence_bbox"),
                            source.get("marker_bbox") or source.get("mark_bbox"),
                        ),
                        role="source",
                        view=source_view,
                    )
                    if source_page
                    else None
                ),
            },
            "target": {
                "sheet": target.get("sheet"),
                "page_index": target_page.get("page_index") if target_page else None,
                "view_heading": target_view.get("heading") if target_view else target.get("view_heading"),
                "evidence_side": (
                    _evidence_side(
                        target_page,
                        _union_bboxes(
                            target.get("evidence_bbox"),
                            target.get("mark_bbox"),
                            target.get("marker_bbox"),
                        ),
                        role="target",
                        view=target_view,
                    )
                    if target_page
                    else None
                ),
            },
            "missing_evidence": list(task.get("missing_evidence") or []),
            "evidence_status": "available" if available else "unavailable",
            "evidence_reason_is": (
                None if available else "; ".join(reasons_here)
            ),
            "engine_provenance_sha256": task_engine_digest,
            "package_sha256": package.get("package_sha256"),
            "source_set_sha256": package_source,
            "can_save": available,
            "evidence_id": (
                current_evidence.get("comparison_id")
                if current_evidence and "comparison_id" in current_evidence
                else current_evidence.get("reference_id")
                if current_evidence
                else None
            ),
        }
        tasks.append(neutral)
        task_by_id[task_id] = neutral

    return {
        "available": source_ok and any(t["can_save"] for t in tasks),
        "run_id": run_id,
        "run_status": run.get("status"),
        "source_set": {
            "pages": len(pages),
            "combined_source_sha256": current_source,
        },
        "package_sha256": package.get("package_sha256"),
        "source_set_sha256": package_source,
        "engine_versions": versions,
        "package_engine_versions": package_versions,
        "version_mismatches": version_mismatches,
        "reasons": reasons,
        "tasks": tasks,
        "trials": neutral_trials(package),
        "task_by_id": task_by_id,
        "asset": package,
    }


# ---------------------------------------------------------------------------
# Interpretation (explicit reveal only)
# ---------------------------------------------------------------------------


def neutral_trials(package: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The six planned manual/assisted tasks, without engine authority."""

    out: list[dict[str, Any]] = []
    for trial in package.get("trials") or []:
        out.append(
            {
                "task_id": trial.get("task_id"),
                "origin_case_id": trial.get("origin_case_id"),
                "pair": trial.get("pair"),
                "mode": trial.get("mode"),
                "order": trial.get("order"),
                "manual_first": trial.get("manual_first"),
                "question_is": trial.get("question_is"),
                "source": trial.get("source"),
                "target": trial.get("target"),
            }
        )
    return out


def _interpretation_for(task: Mapping[str, Any]) -> dict[str, Any]:
    conclusion = task.get("engine_conclusion") or {}
    authority = task.get("engine_authority") or {}
    if "element_identifier" in conclusion:
        return {
            "scope": conclusion.get("scope"),
            "element_identifier": conclusion.get("element_identifier"),
            "property_name": conclusion.get("property_name"),
            "direction": conclusion.get("direction"),
            "source_value": conclusion.get("source_value"),
            "target_value": conclusion.get("target_value"),
            "source_unit": conclusion.get("source_unit"),
            "target_unit": conclusion.get("target_unit"),
            "source_scale": conclusion.get("source_scale"),
            "target_scale": conclusion.get("target_scale"),
            "comparison_state": conclusion.get("comparison_state"),
            "provenance_class": conclusion.get("provenance_class"),
            "evidence_authority": conclusion.get("evidence_authority"),
            "correspondence_basis": conclusion.get("correspondence_basis"),
            "type_level_not_physical_instance": authority.get(
                "type_level_not_physical_instance"
            ),
            "comparison_record_written": authority.get("comparison_record_written"),
            "finding_written": authority.get("finding_written"),
        }
    link = _navigation_conclusion(task)
    result = {
        "scope": authority.get("scope"),
        "printed_marker_label": link.get("printed_marker_label"),
        "page_resolution_status": link.get("page_resolution_status"),
        "target_view_status": link.get("target_view_status"),
        "relationship_status": link.get("relationship_status"),
        "relationship_basis": link.get("relationship_basis"),
        "revision_relationship": link.get("revision_relationship"),
        "revision_difference_accepted": link.get("revision_difference_accepted"),
        "source_revision": link.get("source_revision"),
        "target_revision": link.get("target_revision"),
        "reciprocal_page_reference": link.get("reciprocal_page_reference"),
        "comparison_status": link.get("comparison_status"),
        "comparison_admitted": link.get("comparison_admitted"),
        "comparison_record_written": link.get("comparison_record_written"),
        "subject_link_status": link.get("subject_link_status"),
        "native_subject_status": link.get("native_subject_status"),
        "stage_f_status": link.get("stage_f_status"),
    }
    stage_e = conclusion.get("stage_e_subject")
    if isinstance(stage_e, Mapping):
        cross = stage_e.get("cross_view_correspondence") or {}
        result["stage_e_subject"] = {
            "identity_scope": stage_e.get("identity_scope"),
            "property_name": stage_e.get("property_name"),
            "type_label": stage_e.get("type_label"),
            "value_independent": stage_e.get("value_independent"),
            "cross_view_status": cross.get("status"),
            "cross_view_comparison_admitted": cross.get("comparison_admitted"),
            "cross_view_reason": cross.get("reason"),
        }
    return result


def interpretation(
    db: Any, run_id: str, task_id: str, asset: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    evaluated = evaluate_run(db, run_id, asset)
    task = evaluated["task_by_id"].get(task_id)
    if task is None:
        raise QualificationValidationError(f"óþekkt verkefni: {task_id}")
    if task["evidence_status"] != "available":
        raise QualificationUnavailableError(
            "ekki er hægt að sýna túlkun: " + str(task.get("evidence_reason_is"))
        )
    asset_task = next(
        (
            item
            for item in (evaluated["asset"].get("tasks") or [])
            if item.get("task_id") == task_id
        ),
        None,
    )
    if asset_task is None:
        raise QualificationValidationError(f"óþekkt verkefni: {task_id}")
    return {
        "task_id": task_id,
        "title_is": task.get("title_is"),
        "disclaimer_is": (
            "Þetta er túlkun greiningarvélarinnar, ekki rétt svar. "
            "Svaraðu hlutlausu spurningunni fyrst og mettu túlkunina síðan."
        ),
        "engine_interpretation": _interpretation_for(asset_task),
    }


# ---------------------------------------------------------------------------
# Append-only sidecar
# ---------------------------------------------------------------------------


def load_records(path: Path | str) -> list[dict[str, Any]]:
    file_path = Path(path)
    if not file_path.exists():
        return []
    records: list[dict[str, Any]] = []
    for line_number, line in enumerate(
        file_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise QualificationValidationError(
                f"ógilt JSON á línu {line_number} í {file_path}: {exc}"
            )
        if not isinstance(record, dict):
            raise QualificationValidationError(
                f"lína {line_number} í {file_path} er ekki hlutur"
            )
        records.append(record)
    return records


def append_record(path: Path | str, record: Mapping[str, Any]) -> str:
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(record)
    payload["record_id"] = sha256_text(
        canonical_json(payload) + now_iso() + os.urandom(8).hex()
    )[:20]
    with file_path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=False) + "\n")
    return str(payload["record_id"])


def _active_records(
    records: Iterable[Mapping[str, Any]], record_type: str
) -> list[dict[str, Any]]:
    all_records = [dict(r) for r in records if r.get("record_type") == record_type]
    superseded = {
        str(record.get("supersedes"))
        for record in all_records
        if record.get("supersedes")
    }
    return [r for r in all_records if str(r.get("record_id")) not in superseded]


def _latest_for_task(
    records: Iterable[Mapping[str, Any]], record_type: str, task_id: str
) -> list[dict[str, Any]]:
    return [
        record
        for record in _active_records(records, record_type)
        if str(record.get("task_id")) == task_id
    ]


def _active_decision(
    records: Iterable[Mapping[str, Any]],
    task_id: str,
    source_set_sha256: str,
) -> dict[str, Any] | None:
    for record in _latest_for_task(records, "qualification_decision", task_id):
        if record.get("source_set_sha256") == source_set_sha256:
            return record
    return None


def _active_draft(
    records: Iterable[Mapping[str, Any]],
    task_id: str,
    source_set_sha256: str,
) -> dict[str, Any] | None:
    drafts = _latest_for_task(records, "qualification_draft", task_id)
    for record in sorted(
        drafts, key=lambda item: str(item.get("recorded_at") or ""), reverse=True
    ):
        if record.get("source_set_sha256") == source_set_sha256:
            return record
    return None


def _record_summary(record: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if record is None:
        return None
    return {
        "record_id": record.get("record_id"),
        "task_id": record.get("task_id"),
        "decision": record.get("decision"),
        "recorded_at": record.get("recorded_at"),
        "run_id": record.get("run_id"),
        "reviewer": {
            key: (record.get("reviewer") or {}).get(key)
            for key in ("role", "label", "session")
        },
        "attribution": record.get("attribution"),
        "record_class": record.get("record_class"),
        "supersedes": record.get("supersedes"),
        "observed": record.get("observed"),
        "assistance_quality": record.get("assistance_quality"),
        "engineering_interpretation_sha256": record.get(
            "engineering_interpretation_sha256"
        ),
        "rationale_sha256": record.get("rationale_sha256"),
        "missing_evidence_present": record.get("missing_evidence_present"),
        "feature_request_count": record.get("feature_request_count"),
    }


def _draft_summary(record: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if record is None:
        return None
    form = record.get("form") or {}
    return {
        "record_id": record.get("record_id"),
        "task_id": record.get("task_id"),
        "recorded_at": record.get("recorded_at"),
        "run_id": record.get("run_id"),
        "reviewer": {
            key: (record.get("reviewer") or {}).get(key)
            for key in ("role", "label", "session")
        },
        "attribution": record.get("attribution"),
        "record_class": record.get("record_class"),
        "decision": form.get("decision"),
        "has_interpretation": bool(form.get("engineering_interpretation_is")),
        "has_rationale": bool(form.get("rationale_is")),
        "has_missing_evidence": bool(form.get("missing_evidence_observed")),
        "feature_request_count": len(form.get("feature_requests") or []),
    }


def task_status(
    records: Iterable[Mapping[str, Any]],
    tasks: Iterable[Mapping[str, Any]],
    source_set_sha256: str,
) -> dict[str, Any]:
    """Build per-task status from active, source-bound sidecar records."""

    all_records = list(records)
    out: dict[str, Any] = {}
    completed = 0
    synthetic_completed = 0
    drafts = 0
    for task in tasks:
        task_id = str(task.get("task_id"))
        decision = _active_decision(all_records, task_id, source_set_sha256)
        draft = _active_draft(all_records, task_id, source_set_sha256)
        is_human = bool(
            decision and decision.get("record_class") == "human_qualification"
        )
        is_synthetic = bool(
            decision and decision.get("record_class") == "synthetic_test"
        )
        if is_human:
            completed += 1
            state = "completed"
        elif is_synthetic:
            synthetic_completed += 1
            state = "synthetic"
        elif draft is not None:
            drafts += 1
            state = "draft"
        else:
            state = "pending"
        out[task_id] = {
            "state": state,
            "completed": is_human,
            "synthetic": is_synthetic,
            "decision": _record_summary(decision),
            "draft": _draft_summary(draft),
            "carried_forward": bool(
                decision
                and decision.get("source_set_sha256") == source_set_sha256
                and decision.get("run_id") != task.get("run_id")
            ),
        }
    return {
        "tasks_total": len(out),
        "completed": completed,
        "synthetic_completed": synthetic_completed,
        "drafts": drafts,
        # Tasks with no decision and no draft at all. This is deliberately
        # different from "not yet human-completed": a synthetic/test decision
        # is recorded but is not a human completion and remains pending human
        # review.
        "pending": len(out) - completed - synthetic_completed - drafts,
        "pending_human": len(out) - completed,
        "by_task": out,
    }


def active_draft_record(
    records: Iterable[Mapping[str, Any]],
    task_id: str,
    source_set_sha256: str,
) -> dict[str, Any] | None:
    """Public read of the latest active draft for one task (UI resume only)."""

    return _active_draft(records, task_id, source_set_sha256)


def trial_status(
    records: Iterable[Mapping[str, Any]],
    trials: Iterable[Mapping[str, Any]],
    source_set_sha256: str,
) -> dict[str, Any]:
    """Status for the six manual/assisted trial tasks."""

    all_records = list(records)
    out: dict[str, Any] = {}
    completed = 0
    synthetic_completed = 0
    drafts = 0
    for trial in trials:
        task_id = str(trial.get("task_id"))
        mode = str(trial.get("mode"))
        measurement = next(
            (
                record
                for record in _latest_for_task(
                    all_records, "trial_measurement", task_id
                )
                if record.get("source_set_sha256") == source_set_sha256
                and record.get("mode") == mode
            ),
            None,
        )
        draft = _active_draft(all_records, task_id, source_set_sha256)
        is_human = bool(
            measurement
            and measurement.get("record_class") == "human_qualification"
        )
        is_synthetic = bool(
            measurement and measurement.get("record_class") == "synthetic_test"
        )
        if is_human:
            completed += 1
            state = "completed"
        elif is_synthetic:
            synthetic_completed += 1
            state = "synthetic"
        elif draft is not None:
            drafts += 1
            state = "draft"
        else:
            state = "pending"
        out[task_id] = {
            "state": state,
            "completed": is_human,
            "synthetic": is_synthetic,
            "measurement": _trial_summary(measurement),
            "draft": _draft_summary(draft),
        }
    return {
        "tasks_total": len(out),
        "completed": completed,
        "synthetic_completed": synthetic_completed,
        "drafts": drafts,
        # Tasks with no decision and no draft at all. This is deliberately
        # different from "not yet human-completed": a synthetic/test decision
        # is recorded but is not a human completion and remains pending human
        # review.
        "pending": len(out) - completed - synthetic_completed - drafts,
        "pending_human": len(out) - completed,
        "by_task": out,
    }


def _reviewer_payload(
    payload: Mapping[str, Any], *, reviewer_identity: str
) -> dict[str, Any]:
    role = _sanitize_text(payload.get("reviewer_role"), "reviewer_role")
    label = _sanitize_text(payload.get("reviewer_label"), "reviewer_label")
    if not role or not label:
        raise QualificationValidationError(
            "reviewer_role og reviewer_label eru nauðsynleg"
        )
    session = _sanitize_text(payload.get("reviewer_session"), "reviewer_session")
    return {
        "role": role,
        "label": label,
        "session": session or None,
        # Derived from the trusted native process, never from the UI.
        "os_identity": reviewer_identity,
    }


def _validate_provenance(
    payload: Mapping[str, Any],
    *,
    run_id: str,
    task: Mapping[str, Any],
    evaluated: Mapping[str, Any],
) -> None:
    if str(payload.get("run_id") or "") != run_id:
        raise QualificationValidationError(
            "greiningarauðkenni passar ekki við opna greiningu"
        )
    if str(payload.get("source_set_sha256") or "") != evaluated["source_set_sha256"]:
        raise QualificationValidationError(
            "upprunasafn passar ekki við núverandi greiningu; ekki er hægt að vista"
        )
    if str(payload.get("package_sha256") or "") != evaluated["package_sha256"]:
        raise QualificationValidationError(
            "verkefnapakkinn passar ekki við núverandi greiningu"
        )
    if str(payload.get("engine_provenance_sha256") or "") != task.get(
        "engine_provenance_sha256"
    ):
        raise QualificationValidationError(
            "gögn verkefnisins hafa breyst; opnaðu verkefnið aftur"
        )


def _decision_fields(
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    decision = _require_choice(payload.get("decision"), "decision", DECISIONS)
    rationale = _sanitize_text(payload.get("rationale_is"), "rationale_is")
    interpretation = _sanitize_text(
        payload.get("engineering_interpretation_is"), "engineering_interpretation_is"
    )
    missing = _sanitize_text(
        payload.get("missing_evidence_observed"), "missing_evidence_observed"
    )
    feature_requests = _sanitize_list(
        payload.get("feature_requests"), "feature_requests"
    )
    if len(rationale) < 10:
        raise QualificationValidationError(
            "rationale_is verður að innihalda röksemd yfirferðarmanns"
        )
    if decision in ("valid", "invalid", "ambiguous") and not interpretation:
        raise QualificationValidationError(
            "engineering_interpretation_is er nauðsynlegt fyrir efnislega ákvörðun"
        )
    confidence = payload.get("reviewer_confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, int):
        raise QualificationValidationError(
            "reviewer_confidence verður að vera heiltala 1-5"
        )
    if not 1 <= confidence <= 5:
        raise QualificationValidationError("reviewer_confidence verður að vera 1-5")

    observed = payload.get("observed") or {}
    decision_seconds = _number(
        observed.get("decision_seconds"), "observed.decision_seconds"
    )
    source_lookup_seconds = _number(
        observed.get("source_lookup_seconds"), "observed.source_lookup_seconds"
    )
    timing_basis = _require_choice(
        observed.get("timing_basis") or "self_reported",
        "observed.timing_basis",
        TIMING_BASES,
    )

    assistance_quality = _require_choice(
        payload.get("assistance_quality") or "not_observed",
        "assistance_quality",
        ASSISTANCE_QUALITY,
    )
    relationship_valid = _optional_bool(
        payload.get("relationship_valid"), "relationship_valid"
    )
    same_subject = _optional_bool(
        payload.get("same_engineering_subject"), "same_engineering_subject"
    )
    same_component = _optional_bool(
        payload.get("same_physical_component"), "same_physical_component"
    )
    property_sufficient = _optional_bool(
        payload.get("property_evidence_sufficient"), "property_evidence_sufficient"
    )

    return {
        "decision": decision,
        "relationship_valid": relationship_valid,
        "same_engineering_subject": same_subject,
        "same_physical_component": same_component,
        "property_evidence_sufficient": property_sufficient,
        "rationale_is": rationale,
        "engineering_interpretation_is": interpretation or None,
        "missing_evidence_observed": missing or None,
        "feature_requests": feature_requests,
        "reviewer_confidence": confidence,
        "observed": {
            "decision_seconds": decision_seconds,
            "source_lookup_seconds": source_lookup_seconds,
            "timing_basis": timing_basis,
        },
        "assistance_quality": assistance_quality,
        "useful_assistance": assistance_quality == "useful",
        "incorrect_or_misleading_suggestion": assistance_quality == "misleading",
        "notes": _sanitize_text(payload.get("notes"), "notes") or None,
    }


def record_decision(
    db: Any,
    run_id: str,
    task_id: str,
    payload: Mapping[str, Any],
    *,
    decisions_path: Path | str,
    record_class: str = "human_qualification",
    capture_channel: str = "in_app_qualification_ui",
    reviewer_identity: str = "",
    asset: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    record_class = _require_choice(record_class, "record_class", RECORD_CLASSES)
    capture_channel = _require_choice(
        capture_channel, "capture_channel", CAPTURE_CHANNELS
    )
    evaluated = evaluate_run(db, run_id, asset)
    task = evaluated["task_by_id"].get(task_id)
    if task is None:
        raise QualificationValidationError(f"óþekkt verkefni: {task_id}")
    if not task.get("can_save"):
        raise QualificationUnavailableError(
            "ekki er hægt að vista: " + str(task.get("evidence_reason_is"))
        )
    _validate_provenance(payload, run_id=run_id, task=task, evaluated=evaluated)
    reviewer = _reviewer_payload(payload, reviewer_identity=reviewer_identity)
    fields = _decision_fields(payload)

    records = load_records(decisions_path)
    previous = _active_decision(
        records, task_id, str(evaluated["source_set_sha256"])
    )
    supersedes = payload.get("supersedes")
    supersedes_reason = _sanitize_text(
        payload.get("supersedes_reason"), "supersedes_reason"
    )
    if previous is not None and supersedes and supersedes != previous.get(
        "record_id"
    ):
        raise QualificationValidationError(
            "supersedes passar ekki við núverandi virka ákvörðun"
        )

    # An identical repeat is an explicit no-op; it never inflates the count.
    if previous is not None:
        same = all(
            previous.get(key) == fields.get(key)
            for key in (
                "decision",
                "relationship_valid",
                "same_engineering_subject",
                "same_physical_component",
                "property_evidence_sufficient",
                "rationale_is",
                "engineering_interpretation_is",
                "missing_evidence_observed",
                "feature_requests",
                "assistance_quality",
                "reviewer_confidence",
                "notes",
            )
        )
        if same and previous.get("reviewer", {}).get("label") == reviewer["label"]:
            return {
                "written": False,
                "unchanged": True,
                "record_id": previous.get("record_id"),
                "task_id": task_id,
                "decision": previous.get("decision"),
                "record_class": previous.get("record_class"),
                "attribution": previous.get("attribution"),
            }
        if not supersedes_reason:
            raise QualificationValidationError(
                "leiðrétting krefst supersedes_reason"
            )
        supersedes = previous.get("record_id")

    record = {
        "record_type": "qualification_decision",
        "record_version": RECORD_VERSION,
        "recorded_at": now_iso(),
        "run_id": run_id,
        "task_id": task_id,
        "origin_case_id": task.get("origin_case_id"),
        "reviewer": reviewer,
        "record_class": record_class,
        "capture_channel": capture_channel,
        "attribution": "self_declared",
        "human_qualification": record_class == "human_qualification",
        "human_judgement": record_class == "human_qualification",
        "counts_as_human": record_class == "human_qualification",
        "engine_evidence_modified": False,
        "engine_provenance_sha256": task.get("engine_provenance_sha256"),
        "package_sha256": evaluated["package_sha256"],
        "source_set_sha256": evaluated["source_set_sha256"],
        "supersedes": supersedes or None,
        "supersedes_reason": supersedes_reason or None,
        **fields,
    }
    # Keep the durable record small and privacy-preserving: free-text feedback
    # is stored, but the aggregate summary exposes only its presence and hash.
    record["rationale_sha256"] = sha256_text(fields["rationale_is"])
    record["engineering_interpretation_sha256"] = (
        sha256_text(fields["engineering_interpretation_is"])
        if fields.get("engineering_interpretation_is")
        else None
    )
    record["missing_evidence_present"] = bool(fields.get("missing_evidence_observed"))
    record["feature_request_count"] = len(fields.get("feature_requests") or [])
    record_id = append_record(decisions_path, record)
    return {
        "written": True,
        "unchanged": False,
        "record_id": record_id,
        "task_id": task_id,
        "decision": record["decision"],
        "record_class": record_class,
        "attribution": "self_declared",
        "supersedes": record.get("supersedes"),
    }


def record_draft(
    db: Any,
    run_id: str,
    task_id: str,
    payload: Mapping[str, Any],
    *,
    decisions_path: Path | str,
    record_class: str = "human_qualification",
    capture_channel: str = "in_app_qualification_ui",
    reviewer_identity: str = "",
    asset: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    record_class = _require_choice(record_class, "record_class", RECORD_CLASSES)
    capture_channel = _require_choice(
        capture_channel, "capture_channel", CAPTURE_CHANNELS
    )
    evaluated = evaluate_run(db, run_id, asset)
    is_trial = task_id.startswith("G5-T")
    trial = None
    if is_trial:
        trial = next(
            (
                item
                for item in (evaluated["asset"].get("trials") or [])
                if item.get("task_id") == task_id
            ),
            None,
        )
        if trial is None:
            raise QualificationValidationError(f"óþekkt mæling: {task_id}")
        decision_task_id = "G5-" + str(trial.get("origin_case_id", "")).split("-")[-1]
        task = evaluated["task_by_id"].get(decision_task_id)
        origin_case_id = trial.get("origin_case_id")
        draft_kind = "trial"
    else:
        task = evaluated["task_by_id"].get(task_id)
        origin_case_id = task.get("origin_case_id") if task else None
        draft_kind = "decision"
    if task is None:
        raise QualificationValidationError(f"óþekkt verkefni: {task_id}")
    if not task.get("can_save"):
        raise QualificationUnavailableError(
            "ekki er hægt að vista: " + str(task.get("evidence_reason_is"))
        )
    _validate_provenance(payload, run_id=run_id, task=task, evaluated=evaluated)
    reviewer = _reviewer_payload(payload, reviewer_identity=reviewer_identity)

    form = payload.get("form") or {}
    if draft_kind == "decision":
        decision = form.get("decision")
        if decision is not None:
            decision = _require_choice(decision, "form.decision", DECISIONS)
        confidence = form.get("reviewer_confidence")
        if confidence is not None:
            if isinstance(confidence, bool) or not isinstance(confidence, int):
                raise QualificationValidationError(
                    "form.reviewer_confidence verður að vera heiltala 1-5"
                )
            if not 1 <= confidence <= 5:
                raise QualificationValidationError(
                    "form.reviewer_confidence verður að vera 1-5"
                )
        safe_form = {
            "decision": decision,
            "rationale_is": _sanitize_text(
                form.get("rationale_is"), "form.rationale_is"
            ),
            "engineering_interpretation_is": _sanitize_text(
                form.get("engineering_interpretation_is"),
                "form.engineering_interpretation_is",
            ),
            "missing_evidence_observed": _sanitize_text(
                form.get("missing_evidence_observed"),
                "form.missing_evidence_observed",
            ),
            "feature_requests": _sanitize_list(
                form.get("feature_requests"), "form.feature_requests"
            ),
            "reviewer_confidence": confidence,
            "assistance_quality": _optional_choice(
                form.get("assistance_quality"),
                "form.assistance_quality",
                ASSISTANCE_QUALITY,
            ),
            "notes": _sanitize_text(form.get("notes"), "form.notes"),
        }
    else:
        safe_form = {
            "mode": _optional_choice(
                form.get("mode") or trial.get("mode"), "form.mode", ("manual", "assisted")
            ),
            "task_seconds_self_reported": _optional_number(
                form.get("task_seconds_self_reported"),
                "form.task_seconds_self_reported",
            ),
            "source_lookup_seconds": _optional_number(
                form.get("source_lookup_seconds"), "form.source_lookup_seconds"
            ),
            "navigation_steps": _optional_integer(
                form.get("navigation_steps"), "form.navigation_steps"
            ),
            "decision": _optional_choice(
                form.get("decision"), "form.decision", DECISIONS
            ),
            "correctness_judgment": _optional_choice(
                form.get("correctness_judgment"),
                "form.correctness_judgment",
                CORRECTNESS,
            ),
            "task_supported": (
                _optional_bool(form.get("task_supported"), "form.task_supported")
            ),
            "engine_assertions_seen": _optional_integer(
                form.get("engine_assertions_seen"),
                "form.engine_assertions_seen",
            ),
            "incorrect_or_misleading_assertions": _optional_integer(
                form.get("incorrect_or_misleading_assertions"),
                "form.incorrect_or_misleading_assertions",
            ),
            "useful_evidence_highlighted": _optional_integer(
                form.get("useful_evidence_highlighted"),
                "form.useful_evidence_highlighted",
            ),
            "manual_corrections": _optional_integer(
                form.get("manual_corrections"), "form.manual_corrections"
            ),
            "started_at": _sanitize_text(
                form.get("started_at"), "form.started_at"
            ),
            "completed_at": _sanitize_text(
                form.get("completed_at"), "form.completed_at"
            ),
            "notes": _sanitize_text(form.get("notes"), "form.notes"),
        }
    records = load_records(decisions_path)
    previous = _active_draft(records, task_id, str(evaluated["source_set_sha256"]))
    if draft_kind == "decision" and _active_decision(
        records, task_id, str(evaluated["source_set_sha256"])
    ):
        raise QualificationValidationError(
            "þetta verkefni er þegar með skráða ákvörðun; notaðu leiðréttingu "
            "með supersedes_reason í stað drög"
        )
    if draft_kind == "trial":
        completed_trial = any(
            record.get("task_id") == task_id
            and record.get("mode") == trial.get("mode")
            and record.get("source_set_sha256") == evaluated["source_set_sha256"]
            for record in _active_records(records, "trial_measurement")
        )
        if completed_trial:
            raise QualificationValidationError(
                "þessi mæling er þegar skráð; notaðu leiðréttingu með "
                "supersedes_reason í stað drög"
            )
    record = {
        "record_type": "qualification_draft",
        "record_version": DRAFT_RECORD_VERSION,
        "recorded_at": now_iso(),
        "run_id": run_id,
        "task_id": task_id,
        "origin_case_id": origin_case_id,
        "draft_kind": draft_kind,
        "reviewer": reviewer,
        "record_class": record_class,
        "capture_channel": capture_channel,
        "attribution": "self_declared",
        "human_qualification": record_class == "human_qualification",
        "human_judgement": False,
        "counts_as_human": False,
        "engine_evidence_modified": False,
        "engine_provenance_sha256": task.get("engine_provenance_sha256"),
        "package_sha256": evaluated["package_sha256"],
        "source_set_sha256": evaluated["source_set_sha256"],
        "supersedes": previous.get("record_id") if previous else None,
        "form": safe_form,
    }
    record_id = append_record(decisions_path, record)
    return {
        "written": True,
        "record_id": record_id,
        "task_id": task_id,
        "draft_kind": draft_kind,
        "record_class": record_class,
        "attribution": "self_declared",
        "completed": False,
    }


def record_trial(
    db: Any,
    run_id: str,
    task_id: str,
    payload: Mapping[str, Any],
    *,
    decisions_path: Path | str,
    record_class: str = "human_qualification",
    capture_channel: str = "in_app_qualification_ui",
    reviewer_identity: str = "",
    asset: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    record_class = _require_choice(record_class, "record_class", RECORD_CLASSES)
    capture_channel = _require_choice(
        capture_channel, "capture_channel", CAPTURE_CHANNELS
    )
    evaluated = evaluate_run(db, run_id, asset)
    trials = {
        str(item.get("task_id")): item
        for item in (evaluated["asset"].get("trials") or [])
    }
    trial = trials.get(task_id)
    if trial is None:
        raise QualificationValidationError(f"óþekkt mæling: {task_id}")
    # A trial may target a case whose evidence is unavailable only if the case
    # itself is still source-bound; the neutral question is the same.
    decision_task = evaluated["task_by_id"].get(
        "G5-" + str(trial.get("origin_case_id", "")).split("-")[-1]
    )
    if decision_task is None or not decision_task.get("can_save"):
        raise QualificationUnavailableError(
            "ekki er hægt að vista mælingu: gögn verkefnisins eru ekki tiltæk"
        )
    _validate_provenance(
        payload, run_id=run_id, task=decision_task, evaluated=evaluated
    )
    reviewer = _reviewer_payload(payload, reviewer_identity=reviewer_identity)
    mode = _require_choice(payload.get("mode"), "mode", ("manual", "assisted"))
    if mode != trial.get("mode"):
        raise QualificationValidationError(
            f"mæling {task_id} er áætluð sem {trial.get('mode')}, ekki {mode}"
        )
    task_seconds = _number(payload.get("task_seconds"), "task_seconds")
    source_lookup_seconds = _number(
        payload.get("source_lookup_seconds"), "source_lookup_seconds"
    )
    navigation_steps = _integer(payload.get("navigation_steps"), "navigation_steps")
    correctness = _require_choice(
        payload.get("correctness_judgment"),
        "correctness_judgment",
        CORRECTNESS,
    )
    decision = payload.get("decision")
    if decision is not None:
        decision = _require_choice(decision, "decision", DECISIONS)
    timing_basis = _require_choice(
        payload.get("timing_basis") or "self_reported",
        "timing_basis",
        TIMING_BASES,
    )
    independent = payload.get("independent_ground_truth")
    if independent is not None and not isinstance(independent, bool):
        raise QualificationValidationError(
            "independent_ground_truth verður að vera true eða false"
        )
    engine_assertions = payload.get("engine_assertions_seen")
    if engine_assertions is not None:
        engine_assertions = _integer(
            engine_assertions, "engine_assertions_seen"
        )
    incorrect_assertions = payload.get("incorrect_or_misleading_assertions")
    if incorrect_assertions is not None:
        incorrect_assertions = _integer(
            incorrect_assertions, "incorrect_or_misleading_assertions"
        )
    useful_evidence = payload.get("useful_evidence_highlighted")
    if useful_evidence is not None:
        useful_evidence = _integer(
            useful_evidence, "useful_evidence_highlighted"
        )
    manual_corrections = payload.get("manual_corrections")
    if manual_corrections is not None:
        manual_corrections = _integer(manual_corrections, "manual_corrections")
    task_supported = payload.get("task_supported")
    if task_supported is not None and not isinstance(task_supported, bool):
        raise QualificationValidationError("task_supported verður að vera true/false")

    records = load_records(decisions_path)
    previous = next(
        (
            record
            for record in _latest_for_task(records, "trial_measurement", task_id)
            if record.get("source_set_sha256") == evaluated["source_set_sha256"]
            and record.get("mode") == mode
        ),
        None,
    )
    supersedes_reason = _sanitize_text(
        payload.get("supersedes_reason"), "supersedes_reason"
    )
    if previous is not None:
        same = all(
            previous.get(key) == payload.get(key)
            for key in (
                "task_seconds",
                "source_lookup_seconds",
                "navigation_steps",
                "decision",
                "correctness_judgment",
                "task_supported",
                "engine_assertions_seen",
                "incorrect_or_misleading_assertions",
                "useful_evidence_highlighted",
                "manual_corrections",
                "timing_basis",
                "started_at",
                "completed_at",
                "notes",
            )
        )
        if same and previous.get("reviewer", {}).get("label") == reviewer["label"]:
            return {
                "written": False,
                "unchanged": True,
                "record_id": previous.get("record_id"),
                "task_id": task_id,
                "mode": mode,
                "record_class": previous.get("record_class"),
            }
        if not supersedes_reason:
            raise QualificationValidationError(
                "leiðrétting mælingar krefst supersedes_reason"
            )
    record = {
        "record_type": "trial_measurement",
        "record_version": TRIAL_RECORD_VERSION,
        "recorded_at": now_iso(),
        "run_id": run_id,
        "task_id": task_id,
        "origin_case_id": trial.get("origin_case_id"),
        "pair": trial.get("pair"),
        "mode": mode,
        "order": trial.get("order"),
        "manual_first": trial.get("manual_first"),
        "reviewer": reviewer,
        "record_class": record_class,
        "capture_channel": capture_channel,
        "attribution": "self_declared",
        "human_qualification": record_class == "human_qualification",
        "human_judgement": record_class == "human_qualification",
        "counts_as_human": record_class == "human_qualification",
        "engine_evidence_modified": False,
        "engine_provenance_sha256": decision_task.get("engine_provenance_sha256"),
        "package_sha256": evaluated["package_sha256"],
        "source_set_sha256": evaluated["source_set_sha256"],
        "task_seconds": task_seconds,
        "source_lookup_seconds": source_lookup_seconds,
        "timing_basis": timing_basis,
        "navigation_steps": navigation_steps,
        "started_at": _sanitize_text(payload.get("started_at"), "started_at") or None,
        "completed_at": _sanitize_text(payload.get("completed_at"), "completed_at")
        or None,
        "decision": decision,
        "correctness_judgment": correctness,
        "ground_truth_source": _sanitize_text(
            payload.get("ground_truth_source") or "qualified_reviewer",
            "ground_truth_source",
        ),
        "independent_ground_truth": bool(independent) if independent else False,
        "engine_assertions_seen": engine_assertions,
        "incorrect_or_misleading_assertions": incorrect_assertions,
        "useful_evidence_highlighted": useful_evidence,
        "manual_corrections": manual_corrections,
        "task_supported": task_supported,
        "memory_reuse_warning_acknowledged": bool(
            payload.get("memory_reuse_warning_acknowledged")
        ),
        "notes": _sanitize_text(payload.get("notes"), "notes") or None,
        "supersedes": previous.get("record_id") if previous else None,
        "supersedes_reason": supersedes_reason or None,
    }
    record_id = append_record(decisions_path, record)
    return {
        "written": True,
        "unchanged": False,
        "record_id": record_id,
        "task_id": task_id,
        "mode": mode,
        "record_class": record_class,
        "attribution": "self_declared",
        "supersedes": record.get("supersedes"),
    }


# ---------------------------------------------------------------------------
# Export / aggregate summary
# ---------------------------------------------------------------------------


def findings_reconciliation(conn: sqlite3.Connection, run_id: str) -> dict[str, Any]:
    """Trace stored findings and the distinct accounting populations."""

    rows = conn.execute("SELECT * FROM findings WHERE run_id = ?", (run_id,)).fetchall()
    by_category: dict[str, int] = {}
    by_severity: dict[str, int] = {}
    by_review_status: dict[str, int] = {}
    for row in rows:
        item = _row_dict(row)
        by_category[str(item.get("category"))] = (
            by_category.get(str(item.get("category")), 0) + 1
        )
        by_severity[str(item.get("severity"))] = (
            by_severity.get(str(item.get("severity")), 0) + 1
        )
        by_review_status[str(item.get("review_status"))] = (
            by_review_status.get(str(item.get("review_status")), 0) + 1
        )
    visual_rows = conn.execute(
        "SELECT * FROM visual_findings WHERE run_id = ?", (run_id,)
    ).fetchall()
    visual_by_review: dict[str, int] = {}
    for row in visual_rows:
        item = _row_dict(row)
        status = str(item.get("review_status") or "unreviewed")
        visual_by_review[status] = visual_by_review.get(status, 0) + 1
    comparisons = conn.execute(
        "SELECT comparison_state, COUNT(*) AS n FROM visual_comparisons "
        "WHERE run_id = ? GROUP BY comparison_state",
        (run_id,),
    ).fetchall()
    comparison_states = {str(r["comparison_state"]): int(r["n"]) for r in comparisons}
    dimension_categories = {
        "dimension_consistency",
        "revision_dimension_change",
        "duplicate_submission_change",
        "dimension_mismatch",
    }
    dimension_findings = sum(
        1
        for row in rows
        if str(_row_dict(row).get("category")) in dimension_categories
    )
    drawing_set_findings = sum(
        1
        for row in rows
        if str(_row_dict(row).get("category")) == "drawing_set_consistency"
    )
    other_stored_findings = (
        len(rows) - dimension_findings - drawing_set_findings
    )
    confirmed = sum(
        1
        for row in rows
        if str(_row_dict(row).get("review_status")) in ("accepted", "resolved")
    )
    return {
        "stored_findings_total": len(rows),
        "stored_visual_findings_total": len(visual_rows),
        "stored_findings_by_category": by_category,
        "stored_findings_by_severity": by_severity,
        "stored_findings_by_review_status": by_review_status,
        "stored_visual_findings_by_review_status": visual_by_review,
        "dimension_findings": dimension_findings,
        "drawing_set_consistency_inquiries": drawing_set_findings,
        "other_stored_findings": other_stored_findings,
        "confirmed_or_resolved_findings": confirmed,
        "comparison_records_by_state": comparison_states,
        "note": (
            "Stored findings include a pre-existing deterministic drawing-set "
            "identifier inquiry (R-H1) that is not produced by the dimension "
            "comparison pipeline. A zero dimension-comparison finding count is "
            "therefore not a clean engineering review."
        ),
    }


def export_summary(
    db: Any,
    run_id: str,
    *,
    decisions_path: Path | str,
    asset: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    evaluated = evaluate_run(db, run_id, asset)
    records = load_records(decisions_path)
    source_set = evaluated["source_set_sha256"]
    status = task_status(records, evaluated["tasks"], source_set)
    human_decisions = [
        record
        for record in _active_records(records, "qualification_decision")
        if record.get("record_class") == "human_qualification"
        and record.get("source_set_sha256") == source_set
    ]
    synthetic_decisions = [
        record
        for record in _active_records(records, "qualification_decision")
        if record.get("record_class") == "synthetic_test"
        and record.get("source_set_sha256") == source_set
    ]
    human_trials = [
        record
        for record in _active_records(records, "trial_measurement")
        if record.get("record_class") == "human_qualification"
        and record.get("source_set_sha256") == source_set
    ]
    synthetic_trials = [
        record
        for record in _active_records(records, "trial_measurement")
        if record.get("record_class") == "synthetic_test"
        and record.get("source_set_sha256") == source_set
    ]
    drafts = [
        record
        for record in _active_records(records, "qualification_draft")
        if record.get("source_set_sha256") == source_set
    ]

    pair_results = _pair_results(human_trials, evaluated["asset"])
    return {
        "scope": "GENERALIZATION-5A in-app drafter pilot summary",
        "version": QUALIFICATION_VERSION,
        "generated_at": now_iso(),
        "run_id": run_id,
        "status": (
            "pending_human_reviewer"
            if not human_decisions
            else "partially_completed"
            if status["completed"] < status["tasks_total"]
            else "completed_human_review"
        ),
        "attribution": {
            "kind": "self_declared",
            "independently_authenticated": False,
            "note": (
                "Human records are self-declared. The local OS identity is a "
                "process-derived account hint, not an authenticated reviewer."
            ),
        },
        "provenance": {
            "qualification_version": QUALIFICATION_VERSION,
            "task_asset_version": evaluated["asset"].get("version"),
            "source_set_sha256": source_set,
            "package_sha256": evaluated["package_sha256"],
            "engine_versions": evaluated["engine_versions"],
            "engine_evidence_modified": False,
            "human_judgement_prefilled": False,
        },
        "coverage": {
            "tasks_total": status["tasks_total"],
            "completed_human_decisions": len(human_decisions),
            "drafts": len(drafts),
            "no_record": status["pending"],
            "pending_human_decisions": status["tasks_total"] - len(human_decisions),
            "synthetic_decisions_excluded": len(synthetic_decisions),
            "synthetic_trials_excluded": len(synthetic_trials),
            "trials_completed_human": len(human_trials),
        },
        "tasks": [
            {
                **status["by_task"].get(task["task_id"], {}),
                "task_id": task["task_id"],
                "origin_case_id": task["origin_case_id"],
                "title_is": task["title_is"],
                "review_intent": task["review_intent"],
                "evidence_status": task["evidence_status"],
                "evidence_reason_is": task["evidence_reason_is"],
            }
            for task in evaluated["tasks"]
        ],
        "manual_vs_assisted": {
            "time_saving_claimed": False,
            "pairs_total": len(pair_results),
            "pairs_completed": sum(
                1 for pair in pair_results if pair["manual"] and pair["assisted"]
            ),
            "task_pairs": pair_results,
            "note": (
                "Only paired observed values are reported. No estimate, "
                "extrapolation or general time saving is claimed."
            ),
        },
        "findings_reconciliation": findings_reconciliation(db.conn, run_id),
        "confidentiality": {
            "free_text_exported": False,
            "note": (
                "Reviewer free text remains in the append-only local sidecar. "
                "This summary exposes presence, counts and hashes only."
            ),
        },
        "not_verified": [
            "No human qualification decision is implied by this file.",
            "No time saving is claimed without matched observed trial pairs.",
            "The installed release does not contain this pilot workflow.",
        ],
    }


def _pair_results(
    trials: Iterable[Mapping[str, Any]], asset: Mapping[str, Any]
) -> list[dict[str, Any]]:
    planned = list(asset.get("trials") or [])
    pairs = sorted({str(trial.get("pair")) for trial in planned})
    latest: dict[tuple[str, str], dict[str, Any]] = {}
    for record in trials:
        key = (str(record.get("pair")), str(record.get("mode")))
        previous = latest.get(key)
        if previous is None or str(record.get("recorded_at") or "") >= str(
            previous.get("recorded_at") or ""
        ):
            latest[key] = dict(record)
    out: list[dict[str, Any]] = []
    for pair in pairs:
        manual = latest.get((pair, "manual"))
        assisted = latest.get((pair, "assisted"))
        item: dict[str, Any] = {
            "pair": pair,
            "manual": _trial_summary(manual),
            "assisted": _trial_summary(assisted),
            "observed_task_seconds_difference": None,
            "observed_source_lookup_seconds_difference": None,
            "note": "Pending: both sides of the pair must be observed.",
        }
        if manual and assisted:
            item["observed_task_seconds_difference"] = round(
                float(manual.get("task_seconds") or 0)
                - float(assisted.get("task_seconds") or 0),
                3,
            )
            item["observed_source_lookup_seconds_difference"] = round(
                float(manual.get("source_lookup_seconds") or 0)
                - float(assisted.get("source_lookup_seconds") or 0),
                3,
            )
            item["note"] = (
                "Paired observed difference for this task pair; not a general "
                "time-saving claim."
            )
        out.append(item)
    return out


def _trial_summary(record: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if record is None:
        return None
    return {
        "record_id": record.get("record_id"),
        "task_id": record.get("task_id"),
        "mode": record.get("mode"),
        "task_seconds": record.get("task_seconds"),
        "source_lookup_seconds": record.get("source_lookup_seconds"),
        "timing_basis": record.get("timing_basis"),
        "started_at": record.get("started_at"),
        "completed_at": record.get("completed_at"),
        "navigation_steps": record.get("navigation_steps"),
        "decision": record.get("decision"),
        "correctness_judgment": record.get("correctness_judgment"),
        "independent_ground_truth": record.get("independent_ground_truth"),
        "engine_assertions_seen": record.get("engine_assertions_seen"),
        "incorrect_or_misleading_assertions": record.get(
            "incorrect_or_misleading_assertions"
        ),
        "useful_evidence_highlighted": record.get("useful_evidence_highlighted"),
        "manual_corrections": record.get("manual_corrections"),
        "task_supported": record.get("task_supported"),
        "record_class": record.get("record_class"),
        "attribution": record.get("attribution"),
    }


__all__ = [
    "QUALIFICATION_VERSION",
    "RECORD_VERSION",
    "DRAFT_RECORD_VERSION",
    "TRIAL_RECORD_VERSION",
    "TASK_ASSET_VERSION",
    "TASK_ASSET_FILENAME",
    "DECISIONS",
    "RECORD_CLASSES",
    "CAPTURE_CHANNELS",
    "CORRECTNESS",
    "TIMING_BASES",
    "ASSISTANCE_QUALITY",
    "QualificationError",
    "QualificationUnavailableError",
    "QualificationValidationError",
    "load_task_asset",
    "current_engine_versions",
    "source_set_digest",
    "evaluate_run",
    "interpretation",
    "load_records",
    "append_record",
    "task_status",
    "record_decision",
    "record_draft",
    "record_trial",
    "findings_reconciliation",
    "export_summary",
]

