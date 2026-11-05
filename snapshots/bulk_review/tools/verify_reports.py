"""Read-only verification of the installed-app management/detailed PDF reports.

Usage:
    python verify_reports.py --db <sqlite> --management <pdf> --detailed <pdf> [--out <json>]

It compares the report's own summary/group text with the authoritative review
rows in SQLite. It does not generate or modify anything.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path

import fitz

GROUP_TITLES = {
    "confirmed": "Staðfestar niðurstöður - yfirfarnar af manni",
    "investigation": "Niðurstöður sem þarfnast frekari rannsóknar",
    "unreviewed": "Óyfirfarnar niðurstöður greiningarvélarinnar",
    "rejected": "Hafnaðar eða leystar niðurstöður",
    "stale": "Úreltar niðurstöður - ekki staðfestar í nýjustu greiningu",
}

SUMMARY_LABELS = {
    "confirmed": "Staðfestar - samþykktar",
    "investigation": "Þarfnast frekari rannsóknar",
    "unreviewed": "Óyfirfarnar niðurstöður",
    "rejected": "Hafnaðar eða leystar",
    "stale": "Úreltar - ekki staðfestar",
    "total": "Samtals í skýrslu",
}


def bucket(status: str) -> str:
    if status == "accepted":
        return "confirmed"
    if status in ("open", "deferred"):
        return "investigation"
    if status in ("rejected", "resolved"):
        return "rejected"
    return "unreviewed"


def read_rows(db: Path) -> list[dict]:
    uri = f"file:{db.as_posix()}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    try:
        return [
            dict(row)
            for row in con.execute(
                "SELECT visual_finding_id AS id, review_status, review_revision, review_note "
                "FROM visual_findings ORDER BY visual_finding_id"
            )
        ]
    finally:
        con.close()


def pdf_text(path: Path) -> tuple[int, str]:
    doc = fitz.open(path)
    try:
        return doc.page_count, "\n".join(page.get_text() for page in doc)
    finally:
        doc.close()


def management_summary(text: str) -> dict[str, int | None]:
    """Parse the management report's aggregate sentence and report total."""
    out: dict[str, int | None] = {
        "total": None,
        "pending": None,
        "confirmed": None,
        "rejected": None,
        "stale": None,
    }
    total_match = re.search(r"Niðurstöður í skýrslu\s+(\d+)", text)
    if total_match:
        out["total"] = int(total_match.group(1))
    match = re.search(
        r"(\d+)\s+niðurst[a-zöð]*\s+eru í þessari skýrslu:\s+"
        r"(\d+)\s+bíða mannlegrar yfirferðar,\s+"
        r"(\d+)\s+eru staðfestar af manni,\s+"
        r"(\d+)\s+hafnað eða leystar og\s+"
        r"(\d+)\s+úreltar",
        text,
    )
    if match:
        out.update(
            {
                "total": int(match.group(1)),
                "pending": int(match.group(2)),
                "confirmed": int(match.group(3)),
                "rejected": int(match.group(4)),
                "stale": int(match.group(5)),
            }
        )
    return out


def summary_counts(text: str) -> dict[str, int | None]:
    out: dict[str, int | None] = {}
    for key, label in SUMMARY_LABELS.items():
        match = re.search(re.escape(label) + r"\s+(\d+)", text)
        out[key] = int(match.group(1)) if match else None
    return out


def detailed_groups(text: str) -> dict[str, list[int]]:
    positions: list[tuple[int, str]] = []
    for key, title in GROUP_TITLES.items():
        index = text.rfind(title)
        if index >= 0:
            positions.append((index, key))
    positions.sort()
    out = {key: [] for key in GROUP_TITLES}
    for position, (start, key) in enumerate(positions):
        end = positions[position + 1][0] if position + 1 < len(positions) else len(text)
        segment = text[start:end]
        ids = sorted({int(value) for value in re.findall(r"#\s*(\d+)", segment)})
        out[key] = ids
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--management", required=True)
    parser.add_argument("--detailed", required=True)
    parser.add_argument("--out")
    args = parser.parse_args()

    rows = read_rows(Path(args.db))
    expected = {key: [] for key in GROUP_TITLES}
    for row in rows:
        expected[bucket(row["review_status"] or "unreviewed")].append(int(row["id"]))
    expected = {key: sorted(value) for key, value in expected.items()}

    management_pages, management_text = pdf_text(Path(args.management))
    detailed_pages, detailed_text = pdf_text(Path(args.detailed))
    mgmt_summary = management_summary(management_text)
    detail_summary = summary_counts(detailed_text)
    groups = detailed_groups(detailed_text)

    expected_summary = {key: len(value) for key, value in expected.items()}
    expected_summary["total"] = len(rows)
    expected_management = {
        "total": len(rows),
        "pending": len(expected["investigation"]) + len(expected["unreviewed"]),
        "confirmed": len(expected["confirmed"]),
        "rejected": len(expected["rejected"]),
        "stale": len(expected["stale"]),
    }

    def compare_summary(observed: dict[str, int | None]) -> bool:
        return all(observed.get(key) == expected_summary[key] for key in expected_summary)

    def compare_management(observed: dict[str, int | None]) -> bool:
        return all(
            observed.get(key) == expected_management[key]
            for key in expected_management
        )

    shared_note = "Synthetic lotuyfirferð 0.9.3 installed acceptance"
    single_note = "Synthetic single-finding decision after restart"

    result = {
        "authoritative": {
            "total": len(rows),
            "counts": expected_summary,
            "management_counts": expected_management,
            "group_ids": expected,
        },
        "management": {
            "pages": management_pages,
            "summary": mgmt_summary,
            "summary_matches": compare_management(mgmt_summary),
            "has_rejected_summary": "hafnað eða leystar" in management_text,
        },
        "detailed": {
            "pages": detailed_pages,
            "summary": detail_summary,
            "summary_matches": compare_summary(detail_summary),
            "group_ids": groups,
            "groups_match": groups == expected,
            "shared_note_count": detailed_text.count(shared_note),
            "single_note_count": detailed_text.count(single_note),
            "has_shared_note": shared_note in detailed_text,
            "has_single_note": single_note in detailed_text,
            "has_all_finding_ids": all(
                re.search(rf"#\s*{row['id']}\b", detailed_text) for row in rows
            ),
        },
    }
    result["passed"] = (
        result["management"]["summary_matches"]
        and result["detailed"]["summary_matches"]
        and result["detailed"]["groups_match"]
        and result["detailed"]["has_shared_note"]
        and result["detailed"]["has_single_note"]
        and result["detailed"]["has_all_finding_ids"]
    )
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
