"""EV-1B classifier: does a planted printed-value change reach the reviewer?

Pure functions over a persisted database. No production code, no writes.

The classifier compares a mutated run with its IDENTITY control (the same
redaction/reinsertion pipeline applied with ``new_text == old_text``). A
mutation is ``CAUGHT`` only when a *new* current finding, or a comparison whose
outcome changed to different/open, cites the mutated page and its evidence
location is within 30 pt of the mutated box (or of the counterpart's box). A
new advisory open question is ``SHOWN_AS_QUESTION``; anything else is
``MISSED`` and records the engine's own persisted reason.

Privacy: callers pass boxes and page identifiers in memory; nothing here prints
drawing text.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from typing import Any, Iterable, Mapping, Sequence

_EQUAL_OUTCOMES = {
    "equal",
    "equal_comparable",
    "same",
    "consistent",
    "matches",
}
_SIGNAL_WORDS = ("different", "conflict", "disagree", "open", "deferred", "incomparable")
_BOX_KEYS = ("bbox", "footprint", "rectangle", "region", "box", "text_bbox", "evidence_geometry", "bounds")
_PAGE_KEYS = ("page_uid", "page_uids", "pages", "source_page_uid", "target_page_uid", "page")


def _json(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return None


def _is_box(value: Any) -> bool:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return False
    try:
        box = [float(item) for item in value]
    except (TypeError, ValueError):
        return False
    return box[2] > box[0] and box[3] > box[1]


def _collect_pages(payload: Any, page_uids: set[str], out: set[str], depth: int = 0) -> None:
    if depth > 8:
        return
    if isinstance(payload, str):
        if payload in page_uids:
            out.add(payload)
        return
    if isinstance(payload, (list, tuple)):
        for item in payload:
            _collect_pages(item, page_uids, out, depth + 1)
        return
    if isinstance(payload, Mapping):
        for key, value in payload.items():
            key_text = str(key).lower()
            if key_text in _PAGE_KEYS:
                _collect_pages(value, page_uids, out, depth + 1)
            else:
                _collect_pages(value, page_uids, out, depth + 1)


def _collect_boxes(payload: Any, out: list[list[float]], depth: int = 0) -> None:
    if depth > 8:
        return
    if isinstance(payload, (list, tuple)):
        if _is_box(payload):
            out.append([float(item) for item in payload])
            return
        for item in payload:
            _collect_boxes(item, out, depth + 1)
        return
    if isinstance(payload, Mapping):
        for key, value in payload.items():
            key_text = str(key).lower()
            if any(token in key_text for token in _BOX_KEYS):
                if _is_box(value):
                    out.append([float(item) for item in value])
                    continue
            _collect_boxes(value, out, depth + 1)


def _collect_points(payload: Any, out: list[tuple[float, float]], depth: int = 0) -> None:
    if depth > 8:
        return
    if isinstance(payload, Mapping):
        if "pdf_x" in payload and "pdf_y" in payload:
            try:
                out.append((float(payload["pdf_x"]), float(payload["pdf_y"])))
            except (TypeError, ValueError):
                pass
        for value in payload.values():
            _collect_points(value, out, depth + 1)
    elif isinstance(payload, (list, tuple)):
        for item in payload:
            _collect_points(item, out, depth + 1)


def point_box_distance(point: tuple[float, float], box: Sequence[float]) -> float:
    x, y = point
    dx = max(box[0] - x, 0.0, x - box[2])
    dy = max(box[1] - y, 0.0, y - box[3])
    return (dx * dx + dy * dy) ** 0.5


def box_box_distance(left: Sequence[float], right: Sequence[float]) -> float:
    dx = max(right[0] - left[2], 0.0, left[0] - right[2])
    dy = max(right[1] - left[3], 0.0, left[1] - right[3])
    return (dx * dx + dy * dy) ** 0.5


def evidence_near(
    pages: Iterable[str],
    boxes: Iterable[Sequence[float]],
    points: Iterable[tuple[float, float]],
    page_uid: str,
    target_box: Sequence[float],
    tolerance: float = 30.0,
) -> bool:
    if page_uid not in set(pages):
        return False
    if any(box_box_distance(box, target_box) <= tolerance for box in boxes):
        return True
    return any(point_box_distance(point, target_box) <= tolerance for point in points)


def latest_detection_id(conn: sqlite3.Connection, run_id: str) -> str | None:
    row = conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id = ? "
        "ORDER BY rowid DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    return str(row[0]) if row else None


def current_findings(conn: sqlite3.Connection, run_id: str, page_uids: set[str]) -> list[dict[str, Any]]:
    detection_id = latest_detection_id(conn, run_id)
    if detection_id is None:
        rows = conn.execute(
            "SELECT finding_id, finding_fingerprint, rule_id, severity, comparison_json, "
            "source_identifier, target_identifiers_json, detail_is "
            "FROM findings WHERE run_id = ?",
            (run_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT finding_id, finding_fingerprint, rule_id, severity, comparison_json, "
            "source_identifier, target_identifiers_json, detail_is "
            "FROM findings WHERE run_id = ? AND last_seen_detection_id = ?",
            (run_id, detection_id),
        ).fetchall()
    result: list[dict[str, Any]] = []
    for row in rows:
        fingerprint = (
            str(row["finding_fingerprint"])
            if row["finding_fingerprint"]
            else f"{row['rule_id']}:{row['finding_id']}"
        )
        payloads = [
            _json(row["comparison_json"]),
            _json(row["target_identifiers_json"]),
        ]
        pages: set[str] = set()
        boxes: list[list[float]] = []
        points: list[tuple[float, float]] = []
        for payload in payloads:
            if payload is None:
                continue
            _collect_pages(payload, page_uids, pages)
            _collect_boxes(payload, boxes)
            _collect_points(payload, points)
        result.append(
            {
                "fingerprint": fingerprint,
                "rule_id": str(row["rule_id"] or ""),
                "severity": str(row["severity"] or ""),
                "pages": pages,
                "boxes": boxes,
                "points": points,
            }
        )
    return result


def _wire_pages(payload: Any, page_uids: set[str]) -> set[str]:
    pages: set[str] = set()
    _collect_pages(payload, page_uids, pages)
    return pages


def current_comparisons(
    conn: sqlite3.Connection, run_id: str, page_uids: set[str]
) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT comparison_id, outcome, comparison_state, deterministic_json, "
        "source_region_json, target_region_json, source_page_uid, target_page_uid "
        "FROM visual_comparisons WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    result: list[dict[str, Any]] = []
    for row in rows:
        deterministic = _json(row["deterministic_json"])
        key = ""
        if isinstance(deterministic, Mapping):
            key = str(deterministic.get("comparison_key") or "").strip()
        if not key:
            key = str(row["comparison_id"])
        outcome = str(row["outcome"] or "")
        state = str(row["comparison_state"] or "")
        pages: set[str] = set()
        boxes: list[list[float]] = []
        points: list[tuple[float, float]] = []
        for raw in (row["source_region_json"], row["target_region_json"]):
            payload = _json(raw)
            if payload is not None:
                pages |= _wire_pages(payload, page_uids)
                _collect_boxes(payload, boxes)
                _collect_points(payload, points)
        for column in ("source_page_uid", "target_page_uid"):
            value = row[column]
            if value and str(value) in page_uids:
                pages.add(str(value))
        signal = state.lower() not in {"", "comparable_equal", "equal"} and any(
            token in state.lower() for token in _SIGNAL_WORDS
        )
        if not signal and outcome.lower() not in _EQUAL_OUTCOMES:
            signal = any(token in outcome.lower() for token in _SIGNAL_WORDS)
        result.append(
            {
                "key": key,
                "outcome": outcome,
                "state": state,
                "signal": signal,
                "pages": pages,
                "boxes": boxes,
                "points": points,
            }
        )
    return result


def classify_batch(
    mutations: Sequence[Mapping[str, Any]],
    identity_findings: Sequence[Mapping[str, Any]],
    identity_comparisons: Sequence[Mapping[str, Any]],
    mutated_findings: Sequence[Mapping[str, Any]],
    mutated_comparisons: Sequence[Mapping[str, Any]],
    open_questions: Sequence[Mapping[str, Any]] = (),
) -> list[dict[str, Any]]:
    """Classify each planted, clean mutation against its identity control."""
    identity_finding_keys = {item["fingerprint"] for item in identity_findings}
    identity_comparison_map = {item["key"]: item for item in identity_comparisons}
    new_findings = [
        item for item in mutated_findings if item["fingerprint"] not in identity_finding_keys
    ]
    new_comparisons = [
        item for item in mutated_comparisons if item["key"] not in identity_comparison_map
    ]
    changed_comparisons = []
    for item in mutated_comparisons:
        previous = identity_comparison_map.get(item["key"])
        if previous is None:
            continue
        if item["signal"] and not previous["signal"]:
            changed_comparisons.append(item)

    results: list[dict[str, Any]] = []
    for mutation in mutations:
        page_uid = str(mutation["page_uid"])
        box = [float(value) for value in mutation["bbox"]]
        caught_by: str | None = None
        question_by: str | None = None
        for finding in new_findings:
            if evidence_near(
                finding["pages"],
                finding["boxes"],
                finding["points"],
                page_uid,
                box,
            ):
                caught_by = f"finding:{finding['rule_id']}"
                break
        if caught_by is None:
            for comparison in new_comparisons + changed_comparisons:
                if comparison["signal"] and evidence_near(
                    comparison["pages"],
                    comparison["boxes"],
                    comparison["points"],
                    page_uid,
                    box,
                ):
                    caught_by = "comparison_changed"
                    break
        if caught_by is None:
            for question in open_questions:
                if evidence_near(
                    question["pages"],
                    question["boxes"],
                    question["points"],
                    page_uid,
                    box,
                ):
                    question_by = str(question.get("kind") or "open_question")
                    break
        status = "CAUGHT" if caught_by else ("SHOWN_AS_QUESTION" if question_by else "MISSED")
        results.append(
            {
                "mutation_id": mutation["mutation_id"],
                "status": status,
                "caught_by": caught_by,
                "question_by": question_by,
            }
        )
    return results


def unattributed_new_findings(
    identity_findings: Sequence[Mapping[str, Any]],
    mutated_findings: Sequence[Mapping[str, Any]],
    mutations: Sequence[Mapping[str, Any]],
) -> int:
    identity_keys = {item["fingerprint"] for item in identity_findings}
    count = 0
    for finding in mutated_findings:
        if finding["fingerprint"] in identity_keys:
            continue
        attributed = any(
            evidence_near(
                finding["pages"],
                finding["boxes"],
                finding["points"],
                str(mutation["page_uid"]),
                [float(value) for value in mutation["bbox"]],
            )
            for mutation in mutations
        )
        if not attributed:
            count += 1
    return count


def _annotation_near(
    conn: sqlite3.Connection, run_id: str, page_uid: str, new_text: str, box: Sequence[float]
) -> Mapping[str, Any] | None:
    rows = conn.execute(
        "SELECT annotation_key, printed_text, text_bbox_json, status, reason, "
        "comparison_eligible, property_name, evidence_json "
        "FROM dimension_annotations WHERE run_id = ? AND page_uid = ?",
        (run_id, page_uid),
    ).fetchall()
    best: tuple[float, Mapping[str, Any]] | None = None
    for row in rows:
        bbox = _json(row["text_bbox_json"])
        if not _is_box(bbox):
            continue
        distance = box_box_distance([float(v) for v in bbox], box)
        if distance > 20.0:
            continue
        exact = str(row["printed_text"] or "").strip() == new_text
        score = distance if not exact else -1.0
        if best is None or score < best[0]:
            best = (score, row)
    return best[1] if best else None


def _reason_class(reason: str) -> str:
    """Bounded category for an engine reason; never copy the reason text."""
    text = (reason or "").lower()
    if not text:
        return "not_recorded"
    if "scale" in text or "declaration" in text:
        return "scale_or_declaration"
    if "termination" in text or "boundary" in text or "span" in text:
        return "termination_or_span"
    if "mark" in text or "subject" in text or "footprint" in text:
        return "subject_or_mark"
    if "refus" in text or "not " in text:
        return "refused"
    return "other"


def missed_reason(
    conn: sqlite3.Connection,
    run_id: str,
    mutation: Mapping[str, Any],
    mutated_comparisons: Sequence[Mapping[str, Any]],
) -> str:
    class_name = str(mutation.get("class_name") or "")
    page_uid = str(mutation["page_uid"])
    new_text = str(mutation["new_text"])

    row = _annotation_near(conn, run_id, page_uid, new_text, mutation["bbox"])
    if row is not None:
        evidence = _json(row["evidence_json"])
        if not isinstance(evidence, Mapping):
            evidence = {}
        status = str(row["status"] or "unknown")
        if status == "ambiguous":
            return "annotation_ambiguous"
        if status == "refused":
            return "annotation_refused"
        if status == "observed":
            return "annotation_observed_only"
        if status == "partial":
            return "annotation_partial"
        subject = evidence.get("geometric_subject")
        if isinstance(subject, Mapping):
            admission = str(subject.get("admission") or "")
            if admission and admission not in {"admitted", "qualified"}:
                return f"subject_not_admitted:{admission}"
        association = evidence.get("mark_association")
        if isinstance(association, Mapping):
            mark_status = str(association.get("status") or "")
            if mark_status and mark_status != "associated":
                return f"mark_not_associated:{mark_status}"
        eligible = row["comparison_eligible"]
        if eligible in (0, "0"):
            return f"supported_not_comparison_eligible:{_reason_class(str(row['reason'] or ''))}"
        return "comparison_eligible_but_no_emitted_comparison"

    if class_name in {"property_statement_value", "schedule_table_value"}:
        return "printed_value_not_a_dimension_annotation"
    if class_name == "named_level":
        return "level_marker_not_associated_to_a_comparison"
    if class_name == "chain_member":
        return "chain_member_not_emitted_as_comparison"
    if any(
        page_uid in comparison["pages"] for comparison in mutated_comparisons
    ):
        return "comparison_on_page_but_not_at_mutated_value"
    return "not_annotated_by_engine"


def counts_by(items: Iterable[Mapping[str, Any]], key: str) -> dict[str, int]:
    counter = Counter(str(item.get(key) or "unknown") for item in items)
    return {name: count for name, count in sorted(counter.items())}
