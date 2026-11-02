"""CORE-Q11 adversarial verification of the grid-axis review package.

Checks the production classification and the review package against explicit
engineering invariants. It is read-only and writes a JSON report.

Usage:
    python verify_package.py --classification <json> --package <json> \
        --db <sqlite> --inspection <json> \
        --reconciliation <json> --reconciliation-inputs <json> \
        --out <checks.json>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

CONFIRMED = "grid_axis_span_confirmed"
INSET = "inset_or_face_dimension"
AMBIG_GEOM = "ambiguous_geometry"
AMBIG_ID = "ambiguous_axis_identity"
INSUFFICIENT_SCALE = "insufficient_scale_evidence"

INSTALLED_ROOT = (Path.home() / "AppData" / "Local" / "Teikningayfirferd").resolve()


def _assert_disposable(db_path: Path) -> None:
    resolved = db_path.resolve()
    if resolved == INSTALLED_ROOT or INSTALLED_ROOT in resolved.parents:
        raise SystemExit("refusing installed production data")


def _family(axis: dict[str, Any]) -> str | None:
    """Family key used by the production classifier (not the axis ordinal)."""
    shape = axis.get("shape")
    family = axis.get("family")
    if not family:
        return None
    if shape == "letter_digits":
        return f"L:{family}"
    if shape == "letter":
        return "L:"
    if shape == "digit":
        return "N:"
    return f"?:{family}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--classification", required=True)
    parser.add_argument("--package", required=True)
    parser.add_argument("--db", required=True)
    parser.add_argument("--inspection")
    parser.add_argument("--reconciliation")
    parser.add_argument("--reconciliation-inputs")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    db_path = Path(args.db)
    _assert_disposable(db_path)
    classification = json.loads(Path(args.classification).read_text(encoding="utf-8"))
    package = json.loads(Path(args.package).read_text(encoding="utf-8"))
    inspection = (
        json.loads(Path(args.inspection).read_text(encoding="utf-8"))
        if args.inspection
        else None
    )
    reconciliation = (
        json.loads(Path(args.reconciliation).read_text(encoding="utf-8"))
        if args.reconciliation
        else None
    )
    reconciliation_inputs = (
        json.loads(Path(args.reconciliation_inputs).read_text(encoding="utf-8"))
        if args.reconciliation_inputs
        else None
    )

    failures: list[str] = []
    checks: dict[str, Any] = {}

    def require(condition: bool, message: str) -> None:
        if not condition:
            failures.append(message)

    rows: list[dict[str, Any]] = []
    for page_projection in classification["pages"]:
        sheet = classification["sheet_labels"][page_projection["page_uid"]]
        for annotation in page_projection["classifications"]:
            annotation = dict(annotation)
            annotation["_sheet"] = sheet
            annotation["_page_uid"] = page_projection["page_uid"]
            rows.append(annotation)

    confirmed = [row for row in rows if row["status"] == CONFIRMED]
    insets = [row for row in rows if row["status"] == INSET]
    amb_geom = [row for row in rows if row["status"] == AMBIG_GEOM]
    amb_id = [row for row in rows if row["status"] == AMBIG_ID]
    scale = [row for row in rows if row["status"] == INSUFFICIENT_SCALE]

    checks["status_counts"] = dict(Counter(row["status"] for row in rows))
    checks["confirmed_count"] = len(confirmed)
    checks["confirmed_primary"] = sum(1 for row in confirmed if row.get("role") == "primary")
    checks["confirmed_duplicate"] = sum(1 for row in confirmed if row.get("role") == "duplicate")
    checks["inset_count"] = len(insets)
    checks["ambiguous_geometry_count"] = len(amb_geom)
    checks["ambiguous_axis_identity_count"] = len(amb_id)
    checks["insufficient_scale_count"] = len(scale)

    require(len(confirmed) == 108, "expected 108 confirmed observations")
    require(checks["confirmed_primary"] == 98, "expected 98 primary confirmations")
    require(checks["confirmed_duplicate"] == 10, "expected 10 duplicate confirmations")

    # --- confirmed observation invariants -----------------------------------
    pair_identity_by_value: dict[tuple, set[str]] = defaultdict(set)
    confirmed_pairs = set()
    for row in confirmed:
        axis_a = row.get("axis_a") or {}
        axis_b = row.get("axis_b") or {}
        line_a = axis_a.get("grid_line") or {}
        line_b = axis_b.get("grid_line") or {}
        pair = row.get("axis_pair") or []
        sheet = row["_sheet"]
        require(row.get("native_value") is True, f"{sheet}: confirmed non-native value")
        require(row.get("unit") == "mm", f"{sheet}: confirmed non-mm unit")
        require(row.get("scale_agreement") is True, f"{sheet}: confirmed without scale agreement")
        require(
            row.get("scale_denominator") is not None
            and 5 <= int(row["scale_denominator"]) <= 500,
            f"{sheet}: confirmed without a valid declared scale",
        )
        require(len(pair) == 2, f"{sheet}: confirmed without two axes")
        require(
            axis_a.get("status") == "confirmed" and axis_b.get("status") == "confirmed",
            f"{sheet}: confirmed annotation with a non-confirmed axis",
        )
        require(
            axis_a.get("edge") == axis_b.get("edge"),
            f"{sheet}: confirmed axes on different borders",
        )
        require(
            _family(axis_a) == _family(axis_b),
            f"{sheet}: confirmed axes from different families",
        )
        require(
            row.get("cross_page_identity") == "not_established",
            f"{sheet}: confirmed row claims cross-page identity",
        )
        require(
            row.get("grid_relative_error") is not None
            and row["grid_relative_error"] <= 0.001,
            f"{sheet}: confirmed row outside 0.1 % grid tolerance",
        )
        for side, line, boundary in (
            ("a", line_a, row.get("boundaries") or [None, None]),
            ("b", line_b, row.get("boundaries") or [None, None]),
        ):
            require(line.get("coordinate") is not None, f"{sheet}: confirmed axis without line")
            extent = line.get("extent_pt") or [None, None]
            dimension_line = row.get("dimension_line")
            require(
                extent[0] is not None
                and extent[1] is not None
                and dimension_line is not None
                and extent[0] - 0.5 <= dimension_line <= extent[1] + 0.5,
                f"{sheet}: dimension line does not cross axis {side}",
            )
        offsets = row.get("endpoint_offsets_pt") or []
        require(
            len(offsets) == 2 and max(offsets) <= 6.0,
            f"{sheet}: confirmed endpoint outside the 6 pt analysis tolerance",
        )
        key = (sheet, row["orientation"], axis_a.get("edge"), tuple(sorted(pair)))
        confirmed_pairs.add(key)
        pair_identity_by_value[(sheet, tuple(sorted(pair)), int(row["scale_denominator"]))].add(
            str(row.get("axis_pair_identity"))
        )

    # The pair identity must not contain the measured value.
    require(
        all(len(values) == 1 for values in pair_identity_by_value.values()),
        "axis-pair identity changed with the measured value on one page/pair/scale",
    )
    checks["value_independent_pair_identities"] = len(pair_identity_by_value)

    # Duplicate observations must repeat a primary observation on the same
    # sheet and axis pair; they are never a second identity.
    primaries = {
        (row["_sheet"], row["orientation"], tuple(sorted(row.get("axis_pair") or [])))
        for row in confirmed
        if row.get("role") == "primary"
    }
    for row in confirmed:
        if row.get("role") == "duplicate":
            key = (row["_sheet"], row["orientation"], tuple(sorted(row.get("axis_pair") or [])))
            require(key in primaries, f"{row['_sheet']}: duplicate without a primary on the sheet")

    # --- inset / refusal invariants -----------------------------------------
    inset_values = sorted({round(float(row["printed_value"]), 3) for row in insets})
    checks["distinct_inset_values"] = inset_values
    for row in insets:
        require(
            row.get("printed_value") is not None
            and row.get("grid_line_span_mm") is not None
            and float(row["printed_value"]) < float(row["grid_line_span_mm"]),
            f"{row['_sheet']}: inset is not shorter than the grid span",
        )
    for row in amb_geom + amb_id + scale:
        require(
            row["status"] != CONFIRMED,
            f"{row['_sheet']}: ambiguous/scale refusal marked confirmed",
        )

    # --- CORE-Q9 reconciliation -------------------------------------------
    recon = package["q9_reconciliation"]
    checks["q9_selected"] = package["summary"]["q9_selected_rows"]
    checks["q9_confirmed_current"] = len(recon["matched"])
    checks["q9_unconfirmed_current"] = len(recon["unconfirmed"])
    checks["q9_unmatched_current"] = len(recon["unmatched"])
    require(len(recon["matched"]) == 98, "expected 98 Q9-selected rows confirmed")
    require(len(recon["unconfirmed"]) == 10, "expected 10 Q9-selected rows unconfirmed")
    require(len(recon["unmatched"]) == 0, "a Q9-selected row was not reconciled")

    # --- no production subject/comparison/finding --------------------------
    conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        keys = [row["annotation_key"] for row in confirmed]
        placeholders = ",".join("?" for _ in keys)
        subject_rows = list(
            conn.execute(
                f"SELECT annotation_key, identity_scope, evidence_json FROM dimension_annotations "
                f"WHERE annotation_key IN ({placeholders})",
                keys,
            )
        )
        require(len(subject_rows) == 108, "confirmed annotation keys are not all persisted")
        require(
            all(row["identity_scope"] is None for row in subject_rows),
            "a grid-confirmed annotation already carries a subject identity",
        )
        marks = 0
        for row in subject_rows:
            try:
                evidence = json.loads(row["evidence_json"] or "{}")
            except (TypeError, ValueError, json.JSONDecodeError):
                evidence = {}
            if isinstance(evidence, dict) and evidence.get("mark_association"):
                marks += 1
        require(marks == 0, "a grid-confirmed annotation carries a mark association")
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("visual_comparisons", "visual_findings", "dimension_annotations")
        }
        checks["persisted_counts"] = counts
        require(counts["visual_comparisons"] == 13, "existing comparisons changed")
        require(counts["visual_findings"] == 0, "a finding was created")
        require(counts["dimension_annotations"] == 2983, "annotation count changed")
    finally:
        conn.close()

    # --- readiness consistency ---------------------------------------------
    readiness = Counter(item["readiness"] for item in package["relationship_candidates"])
    checks["relationship_readiness"] = dict(sorted(readiness.items()))
    checks["relationship_candidate_count"] = len(package["relationship_candidates"])
    require(sum(readiness.values()) == len(package["relationship_candidates"]), "readiness count mismatch")
    require(readiness.get("READY_FOR_ENGINEER_SIGNOFF") == 7, "expected seven ready relationships")
    require(
        readiness.get("REQUIRES_MORE_SOURCE_EVIDENCE") == 356,
        "expected 356 relationships requiring more source evidence",
    )
    require(
        readiness.get("AMBIGUOUS_OR_COMPETING_EVIDENCE") == 28,
        "expected 28 page-ambiguity-blocked relationships",
    )
    ready = [
        item
        for item in package["relationship_candidates"]
        if item["readiness"] == "READY_FOR_ENGINEER_SIGNOFF"
    ]
    require(
        {(item["source_page"], item["target_page"]) for item in ready}
        == {("SHEET-010", "SHEET-012"), ("SHEET-011", "SHEET-013")},
        "ready relationships are not the seven inspected spans",
    )
    checks["ready_pairs"] = sorted(
        {f"{item['source_page']}->{item['target_page']}" for item in ready}
    )
    ambiguous_pages = set(package["summary"].get("page_ambiguous_sheets") or [])
    for item in package["relationship_candidates"]:
        if item["source_page"] in ambiguous_pages or item["target_page"] in ambiguous_pages:
            require(
                item["readiness"] == "AMBIGUOUS_OR_COMPETING_EVIDENCE",
                "a relationship involving a page-wide ambiguity is not blocked",
            )
    for item in package["relationship_candidates"]:
        require(item["source_page"] != item["target_page"], "relationship joins a page to itself")
        require(bool(item.get("source_annotation_keys")), "relationship has no source annotation")
        require(bool(item.get("target_annotation_keys")), "relationship has no target annotation")
        require(bool(item.get("source_grid_line_spans_mm")), "relationship has no source grid span")
        require(bool(item.get("target_grid_line_spans_mm")), "relationship has no target grid span")
        require(item.get("admission_status") == "not_admitted", "relationship claims admission")
        require(item.get("engineering_approval_required") is True, "relationship omits engineer approval")
        if item["readiness"] == "READY_FOR_ENGINEER_SIGNOFF":
            require(item.get("source_inspected") is True, "ready relationship was not source-inspected")
            require(item.get("shared_section_context") is True, "ready relationship lacks shared context")
            evidence = item.get("inspection_evidence") or {}
            require(bool(evidence), "ready relationship has no inspection evidence")
            source_reading = evidence.get("source_manual_reading") or {}
            target_reading = evidence.get("target_manual_reading") or {}
            require(
                abs(float(source_reading.get("value_mm", -1)) - float(item["printed_value"])) <= 0.001,
                "ready source manual reading does not match the printed value",
            )
            require(
                abs(float(target_reading.get("value_mm", -1)) - float(item["printed_value"])) <= 0.001,
                "ready target manual reading does not match the printed value",
            )
            require(
                evidence.get("source_annotation_key") in item.get("source_annotation_keys", []),
                "ready source annotation key is not in the relationship",
            )
            require(
                evidence.get("target_annotation_key") in item.get("target_annotation_keys", []),
                "ready target annotation key is not in the relationship",
            )
            require(
                evidence.get("scale_denominator")
                in item.get("source_scale_denominators", []),
                "ready inspection scale is not a source scale",
            )
            require(
                evidence.get("scale_denominator")
                in item.get("target_scale_denominators", []),
                "ready inspection scale is not a target scale",
            )
            source_page = package["pages"].get(item["source_page"]) or {}
            target_page = package["pages"].get(item["target_page"]) or {}
            require(
                (evidence.get("source_page_inspection") or {}).get("source_sha256_prefix")
                == source_page.get("source_sha256_prefix"),
                "ready source inspection hash does not match the current page",
            )
            require(
                (evidence.get("target_page_inspection") or {}).get("source_sha256_prefix")
                == target_page.get("source_sha256_prefix"),
                "ready target inspection hash does not match the current page",
            )
            require(
                bool((evidence.get("source_page_inspection") or {}).get("render_sha256")),
                "ready source inspection has no render hash",
            )
            require(
                bool((evidence.get("target_page_inspection") or {}).get("render_sha256")),
                "ready target inspection has no render hash",
            )

    checks["inspection_validation"] = package.get("inspection_validation", {})
    require(
        package.get("inspection_validation", {}).get("valid_relationship_count") == 7,
        "inspection validation did not admit exactly seven relationships",
    )
    require(
        not package.get("inspection_validation", {}).get("errors"),
        "inspection validation reported errors",
    )
    for item in ready:
        require(
            item.get("inspection_evidence") is not None,
            "ready relationship lacks validated inspection evidence",
        )
    if inspection is not None:
        require(inspection.get("version") == "1.0.0", "inspection record version is wrong")
        require(inspection.get("not_engineer_approved") is True, "inspection record claims approval")
        inspected_keys = {
            (
                str(rel.get("source_page")),
                str(rel.get("target_page")),
                tuple(sorted(str(value) for value in rel.get("axis_pair", []))),
                round(float(rel.get("value_mm", -1)), 3),
                int(rel.get("scale_denominator", -1)),
            )
            for rel in inspection.get("inspected_relationships", [])
        }
        for item in ready:
            key = (
                item["source_page"],
                item["target_page"],
                tuple(sorted(item["axis_pair"])),
                round(float(item["printed_value"]), 3),
                int((item.get("inspection_evidence") or {}).get("scale_denominator", -1)),
            )
            require(key in inspected_keys, "ready relationship is absent from the inspection record")

    if reconciliation is not None:
        require(reconciliation.get("row_level_identical") is True, "reconciliation rows are not identical")
        require(reconciliation.get("rows_compared") == 1602, "reconciliation row count is wrong")
        require(reconciliation.get("rows_equal") == 1602, "reconciliation equal count is wrong")
        require(reconciliation.get("only_preserved") == 0, "reconciliation has preserved-only rows")
        require(reconciliation.get("only_fresh") == 0, "reconciliation has fresh-only rows")
        require(reconciliation.get("source_hash_set_equal") is True, "source hash sets differ")
        require(reconciliation.get("source_file_count") == 44, "source file count is wrong")
        if reconciliation_inputs is not None:
            digest = hashlib.sha256()
            digest.update(
                json.dumps(reconciliation_inputs, sort_keys=True, ensure_ascii=False).encode("utf-8")
            )
            digest.update(b"\x00")
            require(
                reconciliation.get("inputs_sha256") == digest.hexdigest(),
                "reconciliation inputs hash does not match",
            )
            require(
                len(reconciliation_inputs.get("preserved", {}).get("rows", [])) == 1602,
                "reconciliation preserved input count is wrong",
            )
            require(
                len(reconciliation_inputs.get("fresh", {}).get("rows", [])) == 1602,
                "reconciliation fresh input count is wrong",
            )

    report = {
        "scope": "CORE-Q11 adversarial verification of grid-axis classification and review package",
        "checks": checks,
        "failures": failures,
        "passed": not failures,
        "limitations": [
            "This verifies deterministic invariants and the preserved evidence set, not engineering correctness of any real grid span.",
            "No comparison admission, finding generation, provider, OCR, VLM, installer or installed-data path was exercised.",
        ],
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=1, ensure_ascii=False))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
