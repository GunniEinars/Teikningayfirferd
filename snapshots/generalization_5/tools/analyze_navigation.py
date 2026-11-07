"""GENERALIZATION-5 review of the remaining 191 navigation questions.

Read-only. Groups the persisted drawing-set review by its existing reason codes
and exposes repeated evidence gaps. It does not change any question, priority,
drawing identifier or review status, and it does not invent a severity score.

Usage:
    python snapshots/generalization_5/tools/analyze_navigation.py \
        --db <isolated bim_review.sqlite3> \
        --out snapshots/generalization_5/data/navigation-review-groups.json
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.drawing_set_review import (  # noqa: E402
    build_review_from_context,
    load_view_reference_context,
)
from bim_engine.index_store import IndexStore  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.view_references import build_view_reference_graph  # noqa: E402


def _short(value: object) -> str:
    text = str(value or "")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12] if text else ""


def _labels(db: Database, run_id: str) -> dict[str, str]:
    rows = db.conn.execute(
        "SELECT rp.page_uid FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.run_id = ? ORDER BY rf.run_file_id, rp.page_index",
        (run_id,),
    )
    return {row[0]: f"SHEET-{rank:03d}" for rank, row in enumerate(rows, start=1)}


def _occurrence(occ: dict, labels: dict[str, str]) -> dict:
    source = occ.get("source") or {}
    target = occ.get("target") or {}
    return {
        "source_sheet": labels.get(str(source.get("page_uid") or "")),
        "source_view_heading": source.get("heading"),
        "target_sheet": labels.get(str(target.get("page_uid") or "")),
        "printed_marker_label": occ.get("printed_marker_label"),
        "target_availability": occ.get("target_availability"),
        "target_view_status": occ.get("target_view_status"),
        "target_view_reason": occ.get("target_view_reason"),
        "relationship_status": occ.get("relationship_status"),
        "relationship_basis": occ.get("relationship_basis"),
        "relationship_refusal_reason": occ.get("relationship_refusal_reason"),
        "revision_status": occ.get("revision_status"),
    }


def _reason_code(category: str, technical_reason: object) -> str:
    """Normalize the persisted free-text reason to a stable review code.

    The raw reason often includes the printed callout label (for example
    ``... callout label '5'``). The label is preserved on the occurrence; the
    family key must not split on it.
    """

    text = str(technical_reason or "").strip().lower()
    if category == "target_view_not_located":
        if "no printed target view heading" in text:
            return "no_printed_view_label_match"
        return "target_view_not_located_other"
    if category == "source_view_not_grounded":
        if "source callout could not be assigned" in text:
            return "source_view_unresolved"
        return "source_view_not_grounded_other"
    if category == "revision_authority_unresolved":
        return "source_target_revision_mismatch"
    if category == "ambiguous_view_relationship":
        if "bare" in text and "marker" in text:
            return "bare_target_marker_bubble"
        if "target heading" in text and "bbox" in text:
            return "target_heading_bbox_missing"
        return "ambiguous_target_view"
    if category == "unresolved_view_relationship":
        return "relationship_refused_or_unresolved"
    if category == "target_resolution_incomplete":
        return "target_resolution_incomplete"
    if category == "ambiguous_target_drawing":
        return "ambiguous_target_drawing"
    if category == "incomplete_reference_identifier":
        return "incomplete_reference_identifier"
    if category == "referenced_target_not_supplied":
        return "target_not_supplied"
    return f"{category}_unclassified"


def _group(group: dict, labels: dict[str, str]) -> dict:
    occurrences = [
        _occurrence(occ, labels) for occ in (group.get("occurrences") or [])
    ]
    source_sheets = sorted(
        {occ["source_sheet"] for occ in occurrences if occ.get("source_sheet")}
    )
    target_sheets = sorted(
        {occ["target_sheet"] for occ in occurrences if occ.get("target_sheet")}
    )
    category = str(group.get("category"))
    raw_reason = group.get("technical_reason")
    return {
        "group_hash": _short(group.get("issue_key")),
        "category": category,
        "category_title_is": group.get("category_title_is"),
        "reason_code": _reason_code(category, raw_reason),
        "technical_reason_raw": raw_reason,
        "target_availability": group.get("target_availability"),
        "priority": group.get("priority"),
        "evidence_state": group.get("evidence_state"),
        "review_status": group.get("review_status"),
        "occurrence_count": int(group.get("occurrence_count") or 0),
        "source_drawing_count": int(group.get("source_drawing_count") or 0),
        "distinct_marker_labels": list(group.get("distinct_marker_labels") or []),
        "source_sheets": source_sheets,
        "target_sheets": target_sheets,
        "checked_is": group.get("checked_is"),
        "why_is": group.get("why_is"),
        "resolve_with_is": group.get("resolve_with_is"),
        "occurrences": occurrences,
    }


def analyze(db_path: Path) -> dict:
    db = Database.open_readonly(db_path)
    try:
        run_row = db.conn.execute("SELECT run_id FROM runs LIMIT 1").fetchone()
        if run_row is None:
            raise SystemExit(f"no run in database: {db_path}")
        run_id = str(run_row[0])
        labels = _labels(db, run_id)
        review = build_review_from_context(load_view_reference_context(db, run_id))
        projection = build_view_reference_graph(db, IndexStore(db), run_id)
    finally:
        db.close()

    groups = [_group(group, labels) for group in review.get("groups") or []]
    groups.sort(
        key=lambda item: (
            -int(item.get("occurrence_count") or 0),
            -int(item.get("source_drawing_count") or 0),
            str(item.get("category")),
            str(item.get("reason_code")),
            str(item.get("group_hash")),
        )
    )

    reason_families: dict[tuple[str, str, str], dict] = {}
    for group in groups:
        key = (
            str(group.get("category")),
            str(group.get("reason_code")),
            str(group.get("target_availability")),
        )
        bucket = reason_families.setdefault(
            key,
            {
                "category": key[0],
                "reason_code": key[1],
                "target_availability": key[2],
                "groups": 0,
                "occurrences": 0,
                "source_drawings": 0,
                "group_hashes": [],
                "raw_reason_examples": [],
            },
        )
        bucket["groups"] += 1
        bucket["occurrences"] += int(group.get("occurrence_count") or 0)
        bucket["source_drawings"] += int(group.get("source_drawing_count") or 0)
        bucket["group_hashes"].append(group["group_hash"])
        raw = str(group.get("technical_reason_raw") or "")
        if raw and raw not in bucket["raw_reason_examples"]:
            bucket["raw_reason_examples"].append(raw)

    families = sorted(
        reason_families.values(),
        key=lambda item: (-item["occurrences"], item["category"], item["reason_code"]),
    )

    by_category = collections.Counter()
    by_target_availability = collections.Counter()
    by_priority = collections.Counter()
    total_occurrences = 0
    for group in groups:
        by_category[str(group.get("category"))] += int(group.get("occurrence_count") or 0)
        by_target_availability[str(group.get("target_availability"))] += int(
            group.get("occurrence_count") or 0
        )
        by_priority[str(group.get("priority"))] += int(group.get("occurrence_count") or 0)
        total_occurrences += int(group.get("occurrence_count") or 0)

    unresolved = [
        link
        for link in projection.links
        if link.relationship_status == "unresolved"
    ]
    unresolved_reasons = collections.Counter()
    unresolved_target_status = collections.Counter()
    for link in unresolved:
        reason = str(link.relationship_refusal_reason or "unrecorded")
        target_status = str(link.target_view_resolution.status or "unknown")
        unresolved_reasons[reason] += 1
        unresolved_target_status[target_status] += 1

    refused = [
        link for link in projection.links if link.relationship_status == "refused"
    ]
    refused_reasons = collections.Counter(
        str(link.relationship_refusal_reason or link.relationship_basis or "unrecorded")
        for link in refused
    )

    return {
        "scope": "GENERALIZATION-5 remaining navigation review",
        "version": "1.0.0",
        "source_set": {
            "pages": len(labels),
            "run_id_short": _short(run_id),
        },
        "sanitization": (
            "SHEET-NNN labels, view headings, printed marker labels, reason codes, "
            "counts and short hashes only. No drawing number, title, file name, "
            "path, project identifier or drawing content."
        ),
        "persisted_review": {
            "references_needing_review": int(
                (review.get("counts") or {}).get("references_needing_review") or 0
            ),
            "review_groups": int((review.get("counts") or {}).get("review_groups") or 0),
            "by_category": dict(sorted(by_category.items())),
            "by_target_availability": dict(sorted(by_target_availability.items())),
            "by_persisted_priority": dict(sorted(by_priority.items())),
            "note": (
                "Priority is the persisted category order, not a new severity score. "
                "Occurrence counts are a triage aid only."
            ),
        },
        "reason_families": families,
        "common_gap_analysis": {
            "total_occurrences": total_occurrences,
            "distinct_groups": len(groups),
            "distinct_reason_families": len(families),
            "all_targets_supplied_exact": set(by_target_availability)
            == {"supplied_exact"},
            "missing_target_drawing_occurrences": int(
                by_target_availability.get("not_supplied", 0)
            ),
            "ambiguous_target_occurrences": int(
                by_target_availability.get("ambiguous_multiple_supplied", 0)
            ),
            "revision_conflict_occurrences": int(by_category.get("revision_authority_unresolved", 0)),
            "ambiguous_view_occurrences": int(
                by_category.get("ambiguous_view_relationship", 0)
            ),
            "target_view_not_located_occurrences": int(
                by_category.get("target_view_not_located", 0)
            ),
            "source_view_not_grounded_occurrences": int(
                by_category.get("source_view_not_grounded", 0)
            ),
            "finding": (
                "The 191 items are not 191 independent questions. They are 26 groups "
                "in two persisted reason families: a target drawing is present but no "
                "unique printed target view heading matches the callout label, or the "
                "callout cannot be assigned to a grounded source view. Missing target "
                "drawings, ambiguous targets, ambiguous views and revision conflicts "
                "are zero in this run."
            ),
        },
        "top_opportunities": [
            {
                "rank": index + 1,
                "group_hash": group["group_hash"],
                "category": group["category"],
                "reason_code": group["reason_code"],
                "technical_reason_raw": group["technical_reason_raw"],
                "occurrence_count": group["occurrence_count"],
                "source_drawing_count": group["source_drawing_count"],
                "distinct_marker_labels": group["distinct_marker_labels"],
                "source_sheets": group["source_sheets"],
                "target_sheets": group["target_sheets"],
                "why_is": group["why_is"],
                "resolve_with_is": group["resolve_with_is"],
                "triage_note": (
                    "Ranked by persisted occurrence count, then source drawing breadth. "
                    "This is not an engineering severity ranking."
                ),
            }
            for index, group in enumerate(groups[:12])
        ],
        "groups": groups,
        "projection_context": {
            "by_status": dict(projection.by_status),
            "refused": {
                "count": len(refused),
                "reasons": dict(sorted(refused_reasons.items())),
            },
            "unresolved": {
                "count": len(unresolved),
                "target_view_status": dict(sorted(unresolved_target_status.items())),
                "reasons": dict(sorted(unresolved_reasons.items())),
            },
            "note": (
                "The projection evaluates all 744 references; the drawing-set review "
                "classifies printed callouts. The 45 projection refusals and the 33 "
                "drawing-set source-view items are different populations."
            ),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    payload = analyze(Path(args.db))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "references_needing_review": payload["persisted_review"][
                    "references_needing_review"
                ],
                "review_groups": payload["persisted_review"]["review_groups"],
                "reason_families": len(payload["reason_families"]),
                "by_category": payload["persisted_review"]["by_category"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
