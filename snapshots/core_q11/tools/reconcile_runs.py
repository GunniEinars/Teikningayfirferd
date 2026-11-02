"""CORE-Q11 deterministic reconciliation of two grid-classification runs.

The tool is read-only. It normalises the production CORE-Q10 classification
projection into a compact, sanitised row form, compares the multiset of rows and
the source-file hash sets, and writes both the comparison result and the exact
inputs needed to recompute it.

Usage (build inputs and compare):
    python reconcile_runs.py \
        --preserved-classification <json> --preserved-db <sqlite> \
        --fresh-classification <json> --fresh-db <sqlite> \
        --out reconciliation.json --write-inputs reconciliation-inputs.json

Usage (recompute from checked-in inputs):
    python reconcile_runs.py --inputs reconciliation-inputs.json \
        --out reconciliation.json

The normalised rows deliberately exclude run-dependent identifiers
(``grid_system_id``, ``axis_pair_identity``, ``view_key``, ``annotation_key``).
Every persisted engineering field used by the CORE-Q10 classifier is compared.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

INSTALLED_ROOT = (Path.home() / "AppData" / "Local" / "Teikningayfirferd").resolve()

ROW_COLUMNS = [
    "sheet",
    "status",
    "role",
    "orientation",
    "stored_orientation",
    "edge",
    "axis_pair",
    "printed_text",
    "printed_value",
    "scale_denominator",
    "scale_agreement",
    "unit",
    "native_value",
    "grid_line_span_pt",
    "grid_line_span_mm",
    "grid_relative_error",
    "grid_system_scope",
    "cross_page_identity",
    "authority",
    "dimension_line",
    "boundaries",
    "endpoint_offsets_pt",
    "band_distance_pt",
    "axis_a_label",
    "axis_a_status",
    "axis_a_edge",
    "axis_a_line",
    "axis_a_extent",
    "axis_b_label",
    "axis_b_status",
    "axis_b_edge",
    "axis_b_line",
    "axis_b_extent",
    "reason",
]


def _digest(*parts: Any) -> str:
    h = hashlib.sha256()
    for part in parts:
        h.update(str(part).encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


def _assert_disposable(db_path: Path) -> None:
    resolved = db_path.resolve()
    if resolved == INSTALLED_ROOT or INSTALLED_ROOT in resolved.parents:
        raise SystemExit(
            "refusing to read the installed production data directory; use a "
            "disposable copy"
        )


def _round(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 6)
    return value


def _axis(annotation: dict[str, Any], side: str) -> dict[str, Any]:
    return annotation.get(side) or {}


def _normalise_row(sheet: str, annotation: dict[str, Any]) -> list[Any]:
    axis_a = _axis(annotation, "axis_a")
    axis_b = _axis(annotation, "axis_b")
    line_a = axis_a.get("grid_line") or {}
    line_b = axis_b.get("grid_line") or {}
    pair = annotation.get("axis_pair")
    return [
        sheet,
        annotation.get("status"),
        annotation.get("role"),
        annotation.get("orientation"),
        annotation.get("stored_orientation"),
        axis_a.get("edge"),
        sorted(str(item) for item in pair) if pair else None,
        annotation.get("printed_text"),
        _round(annotation.get("printed_value")),
        annotation.get("scale_denominator"),
        annotation.get("scale_agreement"),
        annotation.get("unit"),
        annotation.get("native_value"),
        _round(annotation.get("grid_line_span_pt")),
        _round(annotation.get("grid_line_span_mm")),
        _round(annotation.get("grid_relative_error")),
        annotation.get("grid_system_scope"),
        annotation.get("cross_page_identity"),
        annotation.get("authority"),
        _round(annotation.get("dimension_line")),
        annotation.get("boundaries"),
        annotation.get("endpoint_offsets_pt"),
        _round(annotation.get("band_distance_pt")),
        axis_a.get("label"),
        axis_a.get("status"),
        axis_a.get("edge"),
        _round(line_a.get("coordinate")),
        line_a.get("extent_pt"),
        axis_b.get("label"),
        axis_b.get("status"),
        axis_b.get("edge"),
        _round(line_b.get("coordinate")),
        line_b.get("extent_pt"),
        annotation.get("reason"),
    ]


def _rows_from_classification(path: Path) -> tuple[str, list[list[Any]]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    labels = payload["sheet_labels"]
    rows: list[list[Any]] = []
    for page in payload["pages"]:
        sheet = labels[page["page_uid"]]
        for annotation in page["classifications"]:
            rows.append(_normalise_row(sheet, annotation))
    rows.sort(key=lambda row: json.dumps(row, sort_keys=True, ensure_ascii=False))
    return payload.get("run_id", ""), rows


def _source_hashes(db_path: Path) -> list[str]:
    _assert_disposable(db_path)
    conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    try:
        return sorted(
            str(row[0])
            for row in conn.execute(
                "SELECT sha256 FROM run_files WHERE sha256 IS NOT NULL"
            )
        )
    finally:
        conn.close()


def _run_digest(rows: list[list[Any]]) -> str:
    return _digest(
        "core-q11-rows-v1",
        *[json.dumps(row, sort_keys=True, ensure_ascii=False) for row in rows],
    )


def _compare(preserved: dict[str, Any], fresh: dict[str, Any]) -> dict[str, Any]:
    preserved_rows = [json.dumps(row, sort_keys=True, ensure_ascii=False) for row in preserved["rows"]]
    fresh_rows = [json.dumps(row, sort_keys=True, ensure_ascii=False) for row in fresh["rows"]]
    preserved_counter = Counter(preserved_rows)
    fresh_counter = Counter(fresh_rows)
    equal = sum((preserved_counter & fresh_counter).values())
    only_preserved = sum((preserved_counter - fresh_counter).values())
    only_fresh = sum((fresh_counter - preserved_counter).values())
    preserved_hashes = list(preserved.get("source_hashes") or [])
    fresh_hashes = list(fresh.get("source_hashes") or [])
    return {
        "version": "1.0.0",
        "rows_compared": len(preserved_rows),
        "rows_equal": equal,
        "only_preserved": only_preserved,
        "only_fresh": only_fresh,
        "row_level_identical": (
            len(preserved_rows) == len(fresh_rows)
            and only_preserved == 0
            and only_fresh == 0
        ),
        "preserved_row_digest": _run_digest(preserved["rows"]),
        "fresh_row_digest": _run_digest(fresh["rows"]),
        "source_file_count": len(preserved_hashes),
        "source_hash_set_equal": preserved_hashes == fresh_hashes,
        "source_manifest_digest": _digest("source-manifest", *sorted(preserved_hashes))[:32],
        "preserved_run_id_sha_prefix": _digest("run", preserved.get("run_id", ""))[:16],
        "fresh_run_id_sha_prefix": _digest("run", fresh.get("run_id", ""))[:16],
        "row_columns": ROW_COLUMNS,
        "note": (
            "The comparison is a multiset comparison of the normalised fields listed "
            "in row_columns: status, axis identity, orientation/border, value, scale, "
            "native geometry and reason. Run-dependent identifiers and "
            "presentation-only bboxes/hashes are excluded."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--preserved-classification")
    parser.add_argument("--fresh-classification")
    parser.add_argument("--preserved-db")
    parser.add_argument("--fresh-db")
    parser.add_argument("--inputs")
    parser.add_argument("--write-inputs")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    if args.inputs:
        inputs = json.loads(Path(args.inputs).read_text(encoding="utf-8"))
        if inputs.get("version") != "1.0.0":
            raise SystemExit("unsupported reconciliation-input version")
        preserved = inputs["preserved"]
        fresh = inputs["fresh"]
    else:
        if not all(
            (
                args.preserved_classification,
                args.fresh_classification,
                args.preserved_db,
                args.fresh_db,
            )
        ):
            raise SystemExit(
                "provide --inputs or all of --preserved-classification, "
                "--fresh-classification, --preserved-db and --fresh-db"
            )
        preserved_run, preserved_rows = _rows_from_classification(
            Path(args.preserved_classification)
        )
        fresh_run, fresh_rows = _rows_from_classification(Path(args.fresh_classification))
        preserved = {
            "run_id": preserved_run,
            "rows": preserved_rows,
            "source_hashes": _source_hashes(Path(args.preserved_db)),
        }
        fresh = {
            "run_id": fresh_run,
            "rows": fresh_rows,
            "source_hashes": _source_hashes(Path(args.fresh_db)),
        }
        inputs = {
            "version": "1.0.0",
            "row_columns": ROW_COLUMNS,
            "preserved": preserved,
            "fresh": fresh,
            "note": (
                "Sanitised reconciliation inputs. No drawing number, file name, "
                "project name or rendered content is stored."
            ),
        }
        if args.write_inputs:
            Path(args.write_inputs).parent.mkdir(parents=True, exist_ok=True)
            Path(args.write_inputs).write_text(
                json.dumps(inputs, indent=1, ensure_ascii=False), encoding="utf-8"
            )

    result = _compare(preserved, fresh)
    result["inputs_sha256"] = _digest(
        json.dumps(inputs, sort_keys=True, ensure_ascii=False)
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")

    print(json.dumps(result, indent=1, ensure_ascii=False))
    return 0 if result["row_level_identical"] and result["source_hash_set_equal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
