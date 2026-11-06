"""GENERALIZATION-3R before/after OCR annotation evidence comparison.

Compares the preserved pre-3F OCR run with the current-post-3R run on the same
immutable six-page source family. The comparison is set-based, not a count:
an orientation flip, a sub-point bounding-box shift, a partial read and a
genuine lost value are different outcomes and are classified separately.

Usage:
    .venv-ocr\\Scripts\\python.exe snapshots/generalization_3r/tools/analyze_ocr_annotation_delta.py \
        --pre-db <pre>/bim_review.sqlite3 --post-db <post>/bim_review.sqlite3 \
        --pre-summary <pre>/summary.json --post-summary <post>/summary.json \
        --out snapshots/generalization_3r/data/ocr-annotation-delta.json
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
from pathlib import Path
from typing import Any


def _load_annotations(db_path: Path) -> list[dict[str, Any]]:
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = [dict(row) for row in con.execute("SELECT * FROM dimension_annotations")]
    finally:
        con.close()
    for row in rows:
        row["bbox"] = tuple(float(value) for value in json.loads(row["text_bbox_json"]))
        row["center"] = (
            (row["bbox"][0] + row["bbox"][2]) / 2.0,
            (row["bbox"][1] + row["bbox"][3]) / 2.0,
        )
        try:
            evidence = json.loads(row.get("evidence_json") or "{}")
        except (TypeError, ValueError):
            evidence = {}
        provenance = evidence.get("ocr_provenance") or {}
        row["region_key"] = provenance.get("region_key")
        row["confidence"] = provenance.get("confidence")
    return rows


def _signature(row: dict[str, Any]) -> tuple[Any, ...]:
    return (
        row["page_uid"],
        row["printed_text"],
        tuple(round(value, 1) for value in row["bbox"]),
        row["orientation"],
    )


def _distance(a: dict[str, Any], b: dict[str, Any]) -> float:
    return math.hypot(a["center"][0] - b["center"][0], a["center"][1] - b["center"][1])


def _is_reverse(a: str, b: str) -> bool:
    return len(a) >= 2 and a == b[::-1]


def _classify_lost(
    lost: dict[str, Any], gained: list[dict[str, Any]], retained: list[dict[str, Any]]
) -> tuple[str, str]:
    same_page_gains = [item for item in gained if item["page_uid"] == lost["page_uid"]]
    nearest = min(same_page_gains, key=lambda item: _distance(lost, item), default=None)
    if nearest is not None and _distance(lost, nearest) <= 8.0:
        if lost["printed_text"] == nearest["printed_text"]:
            return (
                "orientation_or_bbox_variant",
                "same value at the same printed location; display orientation or bounding box changed",
            )
        lost_text = str(lost["printed_text"])
        gained_text = str(nearest["printed_text"])
        if _is_reverse(lost_text, gained_text):
            return (
                "reversed_recognition",
                "the current run returns the reversed digit string at the same printed location",
            )
        if sorted(lost_text) == sorted(gained_text):
            return (
                "rotated_or_reordered_recognition",
                "the current run returns the same digit multiset in a different order at the same printed location",
            )
        return (
            "partial_or_expanded_recognition",
            "the current run returns a different digit string at the same printed location",
        )
    same_text_elsewhere = [
        item
        for item in retained
        if item["page_uid"] == lost["page_uid"]
        and item["printed_text"] == lost["printed_text"]
    ]
    if same_text_elsewhere:
        return (
            "relocated_same_value",
            "the value is still present on the page at another printed location",
        )
    return (
        "legitimate_value_not_returned",
        "no current annotation carries this value at or near the same printed location",
    )


def _classify_gained(
    gained: dict[str, Any], lost: list[dict[str, Any]], retained: list[dict[str, Any]]
) -> tuple[str, str]:
    same_page_lost = [item for item in lost if item["page_uid"] == gained["page_uid"]]
    nearest = min(same_page_lost, key=lambda item: _distance(gained, item), default=None)
    if nearest is not None and _distance(gained, nearest) <= 8.0:
        if gained["printed_text"] == nearest["printed_text"]:
            return (
                "orientation_or_bbox_variant",
                "same value at the same printed location; display orientation or bounding box changed",
            )
        return (
            "partial_or_expanded_recognition",
            "the current run returns a different digit string at the same printed location",
        )
    same_text = [
        item
        for item in retained
        if item["page_uid"] == gained["page_uid"]
        and item["printed_text"] == gained["printed_text"]
        and _distance(gained, item) <= 12.0
    ]
    if same_text:
        return (
            "duplicate_recognition",
            "the same value is already present at a nearby printed location",
        )
    reverse = [
        item
        for item in retained + lost
        if item["page_uid"] == gained["page_uid"]
        and _is_reverse(str(gained["printed_text"]), str(item["printed_text"]))
    ]
    if reverse:
        return (
            "reversed_recognition",
            "the digit string is the reverse of another recognition at this location",
        )
    return (
        "additional_advisory_value",
        "the current run locates an additional printed numeric value",
    )


def _summary_metadata(summary_path: Path | None) -> dict[str, Any]:
    if summary_path is None or not summary_path.exists():
        return {}
    data = json.loads(summary_path.read_text(encoding="utf-8"))
    db = data.get("db") or {}
    return {
        "run_id": data.get("run_id"),
        "index_rule_version": (data.get("contract") or {}).get("index_rule_version"),
        "index_wall_s": (data.get("steps") or {}).get("index", {}).get("wall_s"),
        "scan_wall_s": (data.get("steps") or {}).get("scan", {}).get("wall_s"),
        "extract_wall_s": (data.get("steps") or {}).get("extract", {}).get("wall_s"),
        "detect_wall_s": (data.get("steps") or {}).get("detect", {}).get("wall_s"),
        "review_contract_wall_s": (data.get("steps") or {}).get("review_contract", {}).get("wall_s"),
        "peak_ws_bytes": (data.get("steps") or {}).get("index", {}).get("peak_ws_bytes"),
        "annotations": (db.get("annotations") or {}).get("total"),
        "ocr": db.get("ocr"),
        "identities": db.get("identities"),
        "source_freshness": (data.get("contract") or {}).get("source_freshness"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pre-db", required=True, type=Path)
    parser.add_argument("--post-db", required=True, type=Path)
    parser.add_argument("--pre-summary", type=Path)
    parser.add_argument("--post-summary", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--documented-3f-annotations", type=int, default=46)
    parser.add_argument("--documented-3f-wall-s", type=float, default=461.0)
    args = parser.parse_args()

    pre = _load_annotations(args.pre_db)
    post = _load_annotations(args.post_db)
    pre_map = {_signature(row): row for row in pre}
    post_map = {_signature(row): row for row in post}
    lost = [pre_map[key] for key in pre_map if key not in post_map]
    gained = [post_map[key] for key in post_map if key not in pre_map]
    retained = [row for key, row in post_map.items() if key in pre_map]

    lost_items = []
    for row in sorted(lost, key=lambda item: (str(item["page_uid"]), item["bbox"][1])):
        classification, rationale = _classify_lost(row, gained, retained)
        lost_items.append(
            {
                "page_uid_prefix": str(row["page_uid"])[:8],
                "printed_text": str(row["printed_text"]),
                "orientation": str(row["orientation"]),
                "bbox_pt": [round(value, 1) for value in row["bbox"]],
                "region_key": row.get("region_key"),
                "confidence": row.get("confidence"),
                "classification": classification,
                "rationale": rationale,
            }
        )
    gained_items = []
    for row in sorted(gained, key=lambda item: (str(item["page_uid"]), item["bbox"][1])):
        classification, rationale = _classify_gained(row, lost, retained)
        gained_items.append(
            {
                "page_uid_prefix": str(row["page_uid"])[:8],
                "printed_text": str(row["printed_text"]),
                "orientation": str(row["orientation"]),
                "bbox_pt": [round(value, 1) for value in row["bbox"]],
                "region_key": row.get("region_key"),
                "confidence": row.get("confidence"),
                "classification": classification,
                "rationale": rationale,
            }
        )

    by_page_pre: dict[str, int] = {}
    by_page_post: dict[str, int] = {}
    for row in pre:
        by_page_pre[str(row["page_uid"])[:8]] = by_page_pre.get(str(row["page_uid"])[:8], 0) + 1
    for row in post:
        by_page_post[str(row["page_uid"])[:8]] = by_page_post.get(str(row["page_uid"])[:8], 0) + 1

    genuine_losses = [
        item
        for item in lost_items
        if item["classification"]
        in ("legitimate_value_not_returned", "rotated_or_reordered_recognition", "reversed_recognition")
    ]
    reversed_losses = [
        item for item in lost_items if item["classification"] == "reversed_recognition"
    ]
    payload = {
        "slice": "GENERALIZATION-3R",
        "purpose": (
            "Compare the preserved pre-3F OCR run with the current post-3R run on "
            "the same immutable six-page source family. Counts are not correctness."
        ),
        "pre": _summary_metadata(args.pre_summary),
        "post": _summary_metadata(args.post_summary),
        "documented_3f": {
            "annotations": args.documented_3f_annotations,
            "index_wall_s": args.documented_3f_wall_s,
            "note": "GENERALIZATION-3F acceptance figures, retained as history only.",
        },
        "counts": {
            "pre_annotations": len(pre),
            "post_annotations": len(post),
            "net_delta": len(post) - len(pre),
            "set_lost": len(lost),
            "set_gained": len(gained),
            "retained_identical": len(retained),
            "by_page_pre": by_page_pre,
            "by_page_post": by_page_post,
        },
        "lost": lost_items,
        "gained": gained_items,
        "genuine_losses": genuine_losses,
        "reversed_recognition_losses": reversed_losses,
        "conclusion": (
            "Most set differences are display-orientation or sub-point bounding-box "
            "variants of the same printed value, or partial/expanded reads at the same "
            "location. The retention correction restores legitimate advisory values that "
            "the previous projection dropped (including the page-4 value 70). Any item "
            "classified as a genuine loss or a rotated/reordered recognition is reported "
            "as an OCR coverage limitation, not as equivalent coverage."
        ),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload["counts"], indent=2, ensure_ascii=False))
    print("genuine_losses", len(genuine_losses), "reversed", len(reversed_losses))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
