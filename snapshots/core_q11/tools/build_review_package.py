"""CORE-Q11 read-only engineer-review package builder.

This tool does not modify the engine. It consumes:

* the production CORE-Q10 projection (``classify_run_grid_axes``) written by
  ``snapshots/core_q10/tools/classify_run.py``;
* a disposable run database produced by
  ``snapshots/core_q8/tools/reference_run.py`` (opened ``mode=ro``);
* an independent visual source-inspection record with manual readings, source
  hashes, render hashes and annotation identities;
* the preserved CORE-Q9 inventory for reconciliation only.

It writes a review package with page-level evidence, repeated-grid-span
families, page-pair relationship candidates, readiness classifications and
explicit limitations. A relationship cannot become ``READY_FOR_ENGINEER_SIGNOFF``
unless the inspection record validates against the current source hashes,
manual readings and confirmed annotation identities.

Usage:
    python build_review_package.py --classification <json> --db <sqlite> \
        --inspection <json> --q9 <inventory.json> \
        --out <review-package.json> --summary <readiness-summary.json>

Confidentiality: only rank-based ``SHEET-nnn`` labels and opaque identity
tokens are emitted. No drawing number, file name, project name or rendered
crop is written.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

INSTALLED_ROOT = (Path.home() / "AppData" / "Local" / "Teikningayfirferd").resolve()

READY = "READY_FOR_ENGINEER_SIGNOFF"
MORE = "REQUIRES_MORE_SOURCE_EVIDENCE"
AMBIGUOUS = "AMBIGUOUS_OR_COMPETING_EVIDENCE"
UNSUPPORTED = "UNSUPPORTED"
UNVERIFIED = "NOT VERIFIED"

CONFIRMED = "grid_axis_span_confirmed"
INSET = "inset_or_face_dimension"
AMBIG_GEOM = "ambiguous_geometry"
AMBIG_ID = "ambiguous_axis_identity"
INSUFFICIENT_SCALE = "insufficient_scale_evidence"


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


def _canonical_pair(pair: list[str] | None, orientation: str | None = None) -> tuple[str, ...] | None:
    """Return the unordered axis pair in deterministic presentation order."""
    del orientation  # kept for call-site compatibility; identity is unordered
    if not pair:
        return None
    return tuple(sorted(str(value) for value in pair))


def _family_key(orientation: str | None, edge: str | None, pair: tuple[str, ...] | list[str] | None, value: float) -> tuple:
    return (
        orientation,
        edge,
        tuple(sorted(str(item) for item in (pair or ()))),
        round(float(value), 3),
    )


def _identity_rows(conn: sqlite3.Connection, label_by_page: dict[str, str]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in conn.execute(
        "SELECT page_uid, identity_key, identifier_source, agreement, discipline, "
        "drawing_type, drawing_category, revision_issue, confidence, "
        "evidence_json FROM drawing_identities"
    ):
        sheet = label_by_page.get(row["page_uid"])
        if not sheet:
            continue
        evidence: dict[str, Any] = {}
        try:
            parsed = json.loads(row["evidence_json"] or "{}")
            if isinstance(parsed, dict):
                evidence = parsed
        except (TypeError, ValueError, json.JSONDecodeError):
            pass
        out[sheet] = {
            "sheet": sheet,
            "identity_token": _digest("drawing-identity", row["identity_key"])[:16],
            "identifier_source": row["identifier_source"],
            "agreement": row["agreement"],
            "discipline": row["discipline"],
            "drawing_type": row["drawing_type"],
            "drawing_category": row["drawing_category"],
            "revision_present": bool(row["revision_issue"]),
            "confidence": row["confidence"],
            "titleblock_field_origins_present": isinstance(
                evidence.get("titleblock_field_origins"), dict
            ),
        }
    return out


def _page_rows(conn: sqlite3.Connection, label_by_page: dict[str, str]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in conn.execute(
        "SELECT p.page_uid, p.page_index, p.rotation, p.crop_x1-p.crop_x0 AS crop_w, "
        "p.crop_y1-p.crop_y0 AS crop_h, rf.sha256 AS source_sha256 "
        "FROM pages p LEFT JOIN run_pages rp ON rp.page_uid = p.page_uid "
        "LEFT JOIN run_files rf ON rf.run_file_id = rp.run_file_id"
    ):
        sheet = label_by_page.get(row["page_uid"])
        if not sheet:
            continue
        out[sheet] = {
            "sheet": sheet,
            "page_index": row["page_index"],
            "rotation": row["rotation"],
            "stored_width_pt": round(float(row["crop_w"]), 3),
            "stored_height_pt": round(float(row["crop_h"]), 3),
            "source_sha256_prefix": (row["source_sha256"] or "")[:16] or None,
        }
    return out


def _source_manifest_digest(conn: sqlite3.Connection) -> dict[str, Any]:
    hashes = [
        str(row[0])
        for row in conn.execute(
            "SELECT sha256 FROM run_files WHERE sha256 IS NOT NULL ORDER BY sha256"
        )
    ]
    return {
        "source_file_count": len(hashes),
        "source_manifest_digest": _digest("source-manifest", *hashes)[:32],
    }


def _existing_relations(conn: sqlite3.Connection, label_by_page: dict[str, str]) -> dict[str, Any]:
    comparison_pairs: set[tuple[str, str]] = set()
    shared_groups: dict[tuple[str, ...], set[str]] = defaultdict(set)
    for row in conn.execute(
        "SELECT source_page_uid, target_page_uid, deterministic_json "
        "FROM visual_comparisons"
    ):
        source = label_by_page.get(row["source_page_uid"])
        target = label_by_page.get(row["target_page_uid"])
        if source and target:
            comparison_pairs.add(tuple(sorted((source, target))))
        try:
            payload = json.loads(row["deterministic_json"] or "{}")
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
        relationship = payload.get("relationship") or {}
        shared = relationship.get("shared_target_page_uids") or []
        if relationship.get("edge_basis") == "shared_section_reference_context" and shared:
            key = tuple(sorted(str(value) for value in shared))
            if source and target:
                shared_groups[key].update((source, target))
    group_of: dict[str, str] = {}
    for index, (_key, pages) in enumerate(sorted(shared_groups.items()), start=1):
        token = f"SHARED-CONTEXT-{index:02d}"
        for page in pages:
            group_of[page] = token
    return {
        "comparison_pairs": sorted(comparison_pairs),
        "shared_section_context_group": group_of,
    }


def _observation_record(
    sheet: str,
    annotation: dict[str, Any],
    *,
    identity: dict[str, Any] | None,
    page: dict[str, Any] | None,
) -> dict[str, Any]:
    axis_a = annotation.get("axis_a") or {}
    axis_b = annotation.get("axis_b") or {}
    return {
        "sheet": sheet,
        "page": page,
        "drawing": identity,
        "annotation_key": annotation.get("annotation_key"),
        "view_key": annotation.get("view_key"),
        "status": annotation.get("status"),
        "role": annotation.get("role"),
        "orientation": annotation.get("orientation"),
        "stored_orientation": annotation.get("stored_orientation"),
        "edge": axis_a.get("edge"),
        "axis_pair": annotation.get("axis_pair"),
        "axis_pair_identity": annotation.get("axis_pair_identity"),
        "printed_text": annotation.get("printed_text"),
        "printed_value": annotation.get("printed_value"),
        "scale_denominator": annotation.get("scale_denominator"),
        "scale_agreement": annotation.get("scale_agreement"),
        "unit": annotation.get("unit"),
        "native_value": annotation.get("native_value"),
        "grid_line_span_pt": annotation.get("grid_line_span_pt"),
        "grid_line_span_mm": annotation.get("grid_line_span_mm"),
        "grid_relative_error": annotation.get("grid_relative_error"),
        "grid_system_scope": annotation.get("grid_system_scope"),
        "cross_page_identity": annotation.get("cross_page_identity"),
        "authority": annotation.get("authority"),
        "dimension_line": annotation.get("dimension_line"),
        "boundaries": annotation.get("boundaries"),
        "endpoint_offsets_pt": annotation.get("endpoint_offsets_pt"),
        "band_distance_pt": annotation.get("band_distance_pt"),
        "text_bbox": annotation.get("text_bbox"),
        "axis_a": axis_a or None,
        "axis_b": axis_b or None,
        "reason": annotation.get("reason"),
    }


def _unresolved_state(
    refusals: list[dict[str, Any]],
) -> tuple[dict[str, set[tuple]], set[str], dict[str, list[dict[str, Any]]]]:
    """Return exact-pair, page-wide and page-observation unresolved evidence.

    A refusal with no resolved axis pair is treated as page-wide unresolved:
    the tool cannot prove that it is unrelated to a confirmed pair on the same
    page, so readiness is blocked conservatively.
    """

    exact: dict[str, set[tuple]] = defaultdict(set)
    page_wide: set[str] = set()
    observations: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in refusals:
        if item["status"] not in (AMBIG_GEOM, AMBIG_ID, INSUFFICIENT_SCALE):
            continue
        summary = {
            "status": item["status"],
            "orientation": item["orientation"],
            "edge": item["edge"],
            "axis_pair": item["axis_pair"],
            "printed_value": item["printed_value"],
            "scale_denominator": item["scale_denominator"],
            "reason": item["reason"],
            "annotation_key": item["annotation_key"],
            "view_key": item["view_key"],
        }
        observations[item["sheet"]].append(summary)
        if not item["axis_pair"]:
            page_wide.add(item["sheet"])
            continue
        # An unresolved reading for the same orientation/border/axis pair is
        # relevant even when its printed value differs; it cannot be proven
        # unrelated to the confirmed value.
        exact[item["sheet"]].add(
            (
                item["orientation"],
                item["edge"],
                _canonical_pair(item["axis_pair"]),
            )
        )
    return exact, page_wide, observations


def _manual_reading(
    page_record: dict[str, Any] | None,
    pair: tuple[str, ...],
    value: float,
) -> dict[str, Any] | None:
    if not isinstance(page_record, dict):
        return None
    readings = page_record.get("manual_readings") or []
    if not isinstance(readings, list):
        return None
    for reading in readings:
        if not isinstance(reading, dict):
            continue
        raw_pair = reading.get("axis_pair")
        if not isinstance(raw_pair, (list, tuple)):
            continue
        if _canonical_pair(list(raw_pair)) != pair:
            continue
        try:
            if abs(float(reading.get("value_mm")) - float(value)) <= 0.001:
                return reading
        except (TypeError, ValueError):
            continue
    return None


def validate_inspection_record(
    inspection: dict[str, Any] | None,
    *,
    confirmed_by_sheet: dict[str, list[dict[str, Any]]],
    pages: dict[str, dict[str, Any]],
    relations: dict[str, Any],
) -> tuple[dict[tuple, dict[str, Any]], list[str]]:
    """Validate an independent visual-inspection record.

    Returns ``(valid_relationships, errors)``. Only a relationship that matches
    the current source hash, both manual readings, both confirmed annotation
    identities, the orientation/border, the value and the existing shared
    context can become valid. Everything else is omitted and therefore cannot
    be marked READY.
    """

    valid: dict[tuple, dict[str, Any]] = {}
    errors: list[str] = []
    if not inspection:
        return valid, ["no source-inspection record was supplied"]
    if not isinstance(inspection, dict):
        return valid, ["source-inspection record is not a JSON object"]
    if inspection.get("version") != "1.0.0":
        return valid, ["unsupported or missing inspection-record version"]
    if inspection.get("not_engineer_approved") is not True:
        return valid, ["inspection record does not explicitly deny engineer approval"]
    inspected_pages = inspection.get("pages") or {}
    if not isinstance(inspected_pages, dict):
        return valid, ["inspection pages are not a JSON object"]
    relationships = inspection.get("inspected_relationships") or []
    if not isinstance(relationships, list):
        return valid, ["inspected_relationships is not a JSON array"]
    shared_group = relations.get("shared_section_context_group") or {}
    for index, relationship in enumerate(relationships):
        label = f"inspected_relationships[{index}]"
        if not isinstance(relationship, dict):
            errors.append(f"{label}: relationship is not a JSON object")
            continue
        try:
            source = str(relationship["source_page"])
            target = str(relationship["target_page"])
            raw_pair = relationship["axis_pair"]
            if not isinstance(raw_pair, (list, tuple)):
                raise TypeError("axis_pair is not a list")
            pair = _canonical_pair(list(raw_pair))
            value = round(float(relationship["value_mm"]), 3)
            scale = int(relationship["scale_denominator"])
            orientation = relationship.get("orientation")
            edge = relationship.get("edge")
        except (KeyError, TypeError, ValueError):
            errors.append(f"{label}: malformed relationship identity")
            continue
        if not pair or len(pair) != 2 or source == target:
            errors.append(f"{label}: invalid page or axis pair")
            continue
        if source not in pages or target not in pages:
            errors.append(f"{label}: page not present in the current run")
            continue
        for side, sheet in (("source", source), ("target", target)):
            page_record = inspected_pages.get(sheet)
            if not isinstance(page_record, dict):
                errors.append(f"{label}: {side} page has no inspection record")
                continue
            if not pages[sheet].get("source_sha256_prefix"):
                errors.append(f"{label}: {side} page has no current source hash")
            elif page_record.get("source_sha256_prefix") != pages[sheet].get("source_sha256_prefix"):
                errors.append(f"{label}: {side} source hash does not match the current run")
            if not page_record.get("render_sha256"):
                errors.append(f"{label}: {side} page has no render hash")
            roi = page_record.get("roi_pt")
            if not (
                isinstance(roi, list)
                and len(roi) == 4
                and all(isinstance(value, (int, float)) for value in roi)
            ):
                errors.append(f"{label}: {side} page has no valid inspected ROI")
            if _manual_reading(page_record, pair, value) is None:
                errors.append(f"{label}: {side} page has no matching manual reading")
        source_candidates = [
            item
            for item in confirmed_by_sheet.get(source, [])
            if _canonical_pair(item.get("axis_pair")) == pair
            and abs(float(item.get("printed_value")) - value) <= 0.001
        ]
        target_candidates = [
            item
            for item in confirmed_by_sheet.get(target, [])
            if _canonical_pair(item.get("axis_pair")) == pair
            and abs(float(item.get("printed_value")) - value) <= 0.001
        ]
        if not source_candidates:
            errors.append(f"{label}: source confirmed annotation identity is missing")
        if not target_candidates:
            errors.append(f"{label}: target confirmed annotation identity is missing")
        if source_candidates and target_candidates:
            source_obs = source_candidates[0]
            target_obs = target_candidates[0]
            if source_obs.get("orientation") != orientation or target_obs.get("orientation") != orientation:
                errors.append(f"{label}: orientation does not match the confirmed observations")
            if source_obs.get("edge") != edge or target_obs.get("edge") != edge:
                errors.append(f"{label}: border/edge does not match the confirmed observations")
            if source_obs.get("scale_denominator") != scale or target_obs.get(
                "scale_denominator"
            ) != scale:
                errors.append(f"{label}: declared scale does not match the confirmed observations")
            if relationship.get("source_annotation_key") not in {
                item.get("annotation_key") for item in source_candidates
            }:
                errors.append(f"{label}: source annotation key does not match")
            if relationship.get("target_annotation_key") not in {
                item.get("annotation_key") for item in target_candidates
            }:
                errors.append(f"{label}: target annotation key does not match")
        if relationship.get("relationship_basis") != "shared_section_reference_context":
            errors.append(f"{label}: unsupported relationship basis")
        if not shared_group.get(source) or shared_group.get(source) != shared_group.get(target):
            errors.append(f"{label}: current run has no shared-context relationship")
        if relationship.get("shared_context_group") and relationship.get(
            "shared_context_group"
        ) != shared_group.get(source):
            errors.append(f"{label}: recorded shared-context group does not match")
        key = (source, target, pair, value, scale)
        if not any(error.startswith(f"{label}:") for error in errors):
            valid[key] = {
                "record_index": index,
                "source_manual_reading": _manual_reading(inspected_pages[source], pair, value),
                "target_manual_reading": _manual_reading(inspected_pages[target], pair, value),
                "source_page_inspection": inspected_pages[source],
                "target_page_inspection": inspected_pages[target],
                "source_annotation_key": relationship.get("source_annotation_key"),
                "target_annotation_key": relationship.get("target_annotation_key"),
                "relationship_basis": relationship.get("relationship_basis"),
                "scale_denominator": scale,
                "shared_context_group": shared_group.get(source),
                "inspection_method": inspection.get("inspection_method"),
                "render": inspection.get("render"),
            }
    return valid, errors


def readiness_for_relationship(
    *,
    source: str,
    target: str,
    family: tuple,
    source_obs: list[dict[str, Any]],
    target_obs: list[dict[str, Any]],
    page_unresolved_pairs: dict[str, set[tuple]],
    page_ambiguous_sheets: set[str],
    inspection_match: dict[str, Any] | None,
    shared_context: bool,
) -> tuple[str, list[str]]:
    missing: list[str] = []
    if not source_obs or not target_obs:
        return UNVERIFIED, ["No confirmed observation on both sides."]
    values = {round(float(item["printed_value"]), 3) for item in source_obs + target_obs}
    if len(values) != 1:
        return AMBIGUOUS, ["The two sides do not agree on the printed span value."]
    if source in page_ambiguous_sheets or target in page_ambiguous_sheets:
        return AMBIGUOUS, [
            "At least one page carries an unresolved axis-identity observation "
            "with no resolved axis pair; it cannot be proven unrelated to this "
            "relationship."
        ]
    pair_key = (family[0], family[1], family[2])
    if pair_key in page_unresolved_pairs.get(source, set()) or pair_key in page_unresolved_pairs.get(
        target, set()
    ):
        return AMBIGUOUS, [
            "At least one page carries an unresolved same-axis-pair reading "
            "(ambiguous geometry/identity or an unresolved scale)."
        ]
    if inspection_match is not None:
        if not shared_context:
            return MORE, [
                "the inspection record names a relationship, but the current run "
                "has no shared-context relationship for this page pair"
            ]
        return READY, [
            "Independent manual readings, current source hashes, render provenance "
            "and confirmed annotation identities all match; classification evidence "
            "is ready for engineer sign-off."
        ]
    missing.append("cross-page grid-system identity is not established (page-scoped classifier)")
    if not shared_context:
        missing.append("no existing engineering page relationship joins the pair")
    missing.append("no validated visual source-inspection record matches this exact page pair")
    return MORE, missing


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--classification", required=True)
    parser.add_argument("--db", required=True)
    parser.add_argument("--inspection")
    parser.add_argument("--q9", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--summary", required=True)
    args = parser.parse_args()

    db_path = Path(args.db)
    _assert_disposable(db_path)
    classification = json.loads(Path(args.classification).read_text(encoding="utf-8"))
    q9 = json.loads(Path(args.q9).read_text(encoding="utf-8"))
    inspection = (
        json.loads(Path(args.inspection).read_text(encoding="utf-8"))
        if args.inspection
        else None
    )
    label_by_page = dict(classification["sheet_labels"])

    conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        identities = _identity_rows(conn, label_by_page)
        pages = _page_rows(conn, label_by_page)
        manifest = _source_manifest_digest(conn)
        relations = _existing_relations(conn, label_by_page)
    finally:
        conn.close()

    all_annotations: list[tuple[str, dict[str, Any]]] = []
    for page_projection in classification["pages"]:
        sheet = label_by_page[page_projection["page_uid"]]
        for annotation in page_projection["classifications"]:
            all_annotations.append((sheet, annotation))

    confirmed: list[dict[str, Any]] = []
    refusals: list[dict[str, Any]] = []
    for sheet, annotation in all_annotations:
        if annotation["status"] == CONFIRMED:
            confirmed.append(
                _observation_record(
                    sheet, annotation, identity=identities.get(sheet), page=pages.get(sheet)
                )
            )
        elif annotation["status"] in (INSET, AMBIG_GEOM, AMBIG_ID, INSUFFICIENT_SCALE):
            refusals.append(
                _observation_record(
                    sheet, annotation, identity=identities.get(sheet), page=pages.get(sheet)
                )
            )

    confirmed_by_sheet: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in confirmed:
        confirmed_by_sheet[item["sheet"]].append(item)

    valid_inspections, inspection_errors = validate_inspection_record(
        inspection,
        confirmed_by_sheet=confirmed_by_sheet,
        pages=pages,
        relations=relations,
    )

    # Same-pair refusals are competing/inset evidence for a confirmed reading.
    # They are never merged into the confirmed identity.
    competition: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for item in refusals:
        if not item["axis_pair"]:
            continue
        key = (
            item["sheet"],
            item["orientation"],
            item["edge"],
            _canonical_pair(item["axis_pair"]),
        )
        competition[key].append(
            {
                "printed_value": item["printed_value"],
                "status": item["status"],
                "role": item["role"],
                "grid_line_span_mm": item["grid_line_span_mm"],
                "grid_relative_error": item["grid_relative_error"],
                "scale_denominator": item["scale_denominator"],
                "reason": item["reason"],
            }
        )

    # Families group the confirmed evidence by value-independent axis identity
    # plus the printed value. The value is a *comparison* quantity, never an
    # identity component.
    families: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for item in confirmed:
        families[
            _family_key(
                item["orientation"],
                item["edge"],
                _canonical_pair(item["axis_pair"]),
                item["printed_value"],
            )
        ].append(item)

    page_unresolved_pairs, page_ambiguous_sheets, page_unresolved_observations = _unresolved_state(
        refusals
    )

    family_records: list[dict[str, Any]] = []
    relationship_records: list[dict[str, Any]] = []
    for key, observations in sorted(families.items(), key=lambda kv: (-len(kv[1]), str(kv[0]))):
        orientation, edge, pair, value = key
        by_sheet: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for item in observations:
            by_sheet[item["sheet"]].append(item)
        sheets = sorted(by_sheet)
        scales = sorted(
            {
                int(item["scale_denominator"])
                for item in observations
                if item["scale_denominator"] is not None
            }
        )
        family = {
            "orientation": orientation,
            "edge": edge,
            "axis_pair": list(pair),
            "printed_value": value,
            "sheet_count": len(sheets),
            "sheets": sheets,
            "scale_denominators": scales,
            "observation_count": len(observations),
            "primary_count": sum(1 for item in observations if item["role"] == "primary"),
            "duplicate_count": sum(1 for item in observations if item["role"] == "duplicate"),
            "source_inspected_pair_count": 0,
            "relationship_candidate_count": 0,
        }
        for source, target in itertools.combinations(sheets, 2):
            family["relationship_candidate_count"] += 1
            source_obs = [
                item for item in by_sheet[source] if item["role"] == "primary"
            ] or by_sheet[source]
            target_obs = [
                item for item in by_sheet[target] if item["role"] == "primary"
            ] or by_sheet[target]
            source_scale = source_obs[0].get("scale_denominator") if source_obs else None
            target_scale = target_obs[0].get("scale_denominator") if target_obs else None
            inspection_match = None
            if source_scale is not None and source_scale == target_scale:
                inspection_match = valid_inspections.get(
                    (source, target, pair, value, int(source_scale))
                )
            if inspection_match:
                family["source_inspected_pair_count"] += 1
            side_group = relations["shared_section_context_group"]
            shared_context = bool(
                side_group.get(source) and side_group.get(source) == side_group.get(target)
            )
            readiness, missing = readiness_for_relationship(
                source=source,
                target=target,
                family=key,
                source_obs=source_obs,
                target_obs=target_obs,
                page_unresolved_pairs=page_unresolved_pairs,
                page_ambiguous_sheets=page_ambiguous_sheets,
                inspection_match=inspection_match,
                shared_context=shared_context,
            )
            relationship_records.append(
                {
                    "orientation": orientation,
                    "edge": edge,
                    "axis_pair": list(pair),
                    "printed_value": value,
                    "source_page": source,
                    "target_page": target,
                    "source_drawing_token": (identities.get(source) or {}).get("identity_token"),
                    "target_drawing_token": (identities.get(target) or {}).get("identity_token"),
                    "distinct_printed_drawing_identifiers": (
                        (identities.get(source) or {}).get("identity_token")
                        != (identities.get(target) or {}).get("identity_token")
                    ),
                    "source_scale_denominators": sorted(
                        {
                            int(item["scale_denominator"])
                            for item in source_obs
                            if item["scale_denominator"] is not None
                        }
                    ),
                    "target_scale_denominators": sorted(
                        {
                            int(item["scale_denominator"])
                            for item in target_obs
                            if item["scale_denominator"] is not None
                        }
                    ),
                    "source_annotation_keys": [item["annotation_key"] for item in source_obs],
                    "target_annotation_keys": [item["annotation_key"] for item in target_obs],
                    "source_view_keys": [item["view_key"] for item in source_obs],
                    "target_view_keys": [item["view_key"] for item in target_obs],
                    "source_grid_relative_errors": [
                        item["grid_relative_error"] for item in source_obs
                    ],
                    "target_grid_relative_errors": [
                        item["grid_relative_error"] for item in target_obs
                    ],
                    "source_grid_line_spans_mm": [
                        item["grid_line_span_mm"] for item in source_obs
                    ],
                    "target_grid_line_spans_mm": [
                        item["grid_line_span_mm"] for item in target_obs
                    ],
                    "source_grid_line_spans_pt": [
                        item["grid_line_span_pt"] for item in source_obs
                    ],
                    "target_grid_line_spans_pt": [
                        item["grid_line_span_pt"] for item in target_obs
                    ],
                    "source_dimension_lines": [item["dimension_line"] for item in source_obs],
                    "target_dimension_lines": [item["dimension_line"] for item in target_obs],
                    "source_boundaries": [item["boundaries"] for item in source_obs],
                    "target_boundaries": [item["boundaries"] for item in target_obs],
                    "source_axis_labels": [
                        [
                            (item["axis_a"] or {}).get("label"),
                            (item["axis_b"] or {}).get("label"),
                        ]
                        for item in source_obs
                    ],
                    "target_axis_labels": [
                        [
                            (item["axis_a"] or {}).get("label"),
                            (item["axis_b"] or {}).get("label"),
                        ]
                        for item in target_obs
                    ],
                    "source_axis_line_coordinates": [
                        [
                            (item["axis_a"] or {}).get("grid_line", {}).get("coordinate"),
                            (item["axis_b"] or {}).get("grid_line", {}).get("coordinate"),
                        ]
                        for item in source_obs
                    ],
                    "target_axis_line_coordinates": [
                        [
                            (item["axis_a"] or {}).get("grid_line", {}).get("coordinate"),
                            (item["axis_b"] or {}).get("grid_line", {}).get("coordinate"),
                        ]
                        for item in target_obs
                    ],
                    "shared_section_context": shared_context,
                    "source_competing_or_inset_evidence": competition.get(
                        (source, orientation, edge, pair), []
                    ),
                    "target_competing_or_inset_evidence": competition.get(
                        (target, orientation, edge, pair), []
                    ),
                    "source_unresolved_page_observations": page_unresolved_observations.get(
                        source, []
                    ),
                    "target_unresolved_page_observations": page_unresolved_observations.get(
                        target, []
                    ),
                    "source_inspected": inspection_match is not None,
                    "inspection_evidence": inspection_match,
                    "engineering_approval_required": True,
                    "admission_status": "not_admitted",
                    "readiness": readiness,
                    "missing_evidence": missing,
                }
            )
        family_records.append(family)

    # Reconcile the historical CORE-Q9 selected inventory against the current
    # production classification. Match on sheet, orientation, axis pair and
    # printed value; report anything that the current classifier does not
    # confirm so a changed result is never silently dropped.
    any_index: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for item in confirmed + refusals:
        if not item["axis_pair"]:
            continue
        key = (
            item["sheet"],
            item["orientation"],
            tuple(item["axis_pair"]),
            round(float(item["printed_value"]), 3),
        )
        any_index[key].append(item)

    q9_matched: list[dict[str, Any]] = []
    q9_unconfirmed: list[dict[str, Any]] = []
    q9_unmatched: list[dict[str, Any]] = []
    for row in q9["selected_outermost"]:
        key = (
            row["sheet"],
            row["orientation"],
            tuple(row["axis_pair"]),
            round(float(row["value"]), 3),
        )
        current = any_index.get(key, [])
        if not current:
            fallback = [
                item
                for item in confirmed + refusals
                if item["sheet"] == row["sheet"]
                and item["orientation"] == row["orientation"]
                and abs(float(item["printed_value"]) - float(row["value"])) <= 0.001
            ]
            if len(fallback) == 1:
                current = fallback
            else:
                q9_unmatched.append(
                    {
                        "sheet": row["sheet"],
                        "orientation": row["orientation"],
                        "axis_pair": row["axis_pair"],
                        "printed_value": row["value"],
                        "reason": "no unique current classification row matches this historical selection",
                    }
                )
                continue
        confirmed_rows = [item for item in current if item["status"] == CONFIRMED]
        if confirmed_rows:
            q9_matched.append(
                {
                    "sheet": row["sheet"],
                    "orientation": row["orientation"],
                    "axis_pair": row["axis_pair"],
                    "printed_value": row["value"],
                    "current_status": CONFIRMED,
                    "current_roles": sorted({item["role"] for item in confirmed_rows}),
                }
            )
        else:
            q9_unconfirmed.append(
                {
                    "sheet": row["sheet"],
                    "orientation": row["orientation"],
                    "axis_pair": row["axis_pair"],
                    "printed_value": row["value"],
                    "current_statuses": sorted({item["status"] for item in current}),
                    "current_reasons": sorted(
                        {item["reason"] for item in current if item["reason"]}
                    ),
                    "readiness": (
                        UNSUPPORTED
                        if any(item["status"] == INSET for item in current)
                        else AMBIGUOUS
                        if any(item["status"] in (AMBIG_GEOM, AMBIG_ID) for item in current)
                        else MORE
                    ),
                }
            )

    observation_candidates: list[dict[str, Any]] = []
    for item in refusals:
        if item["status"] in (AMBIG_GEOM, AMBIG_ID):
            readiness = AMBIGUOUS
        elif item["status"] == INSUFFICIENT_SCALE:
            readiness = MORE
        else:
            readiness = UNSUPPORTED
        observation_candidates.append(
            {
                "sheet": item["sheet"],
                "orientation": item["orientation"],
                "edge": item["edge"],
                "axis_pair": item["axis_pair"],
                "printed_value": item["printed_value"],
                "status": item["status"],
                "role": item["role"],
                "reason": item["reason"],
                "scale_denominator": item["scale_denominator"],
                "scale_agreement": item["scale_agreement"],
                "unit": item["unit"],
                "grid_line_span_pt": item["grid_line_span_pt"],
                "grid_line_span_mm": item["grid_line_span_mm"],
                "grid_relative_error": item["grid_relative_error"],
                "boundaries": item["boundaries"],
                "dimension_line": item["dimension_line"],
                "annotation_key": item["annotation_key"],
                "view_key": item["view_key"],
                "readiness": readiness,
            }
        )

    readiness_counts = Counter(item["readiness"] for item in relationship_records)
    observation_readiness_counts = Counter(
        item["readiness"] for item in observation_candidates
    )
    family_readiness: dict[str, Counter] = defaultdict(Counter)
    for item in relationship_records:
        key = _family_key(
            item["orientation"],
            item["edge"],
            _canonical_pair(item["axis_pair"]),
            item["printed_value"],
        )
        family_readiness[str(key)][item["readiness"]] += 1

    summary = {
        "scope": "CORE-Q11 read-only grid-axis engineering-review package",
        "classification_version": classification["version"],
        "authority": classification["authority"],
        "run_id_sha_prefix": _digest("run", classification["run_id"])[:16],
        "engine_versions": classification["engine_versions"],
        "grid_system_scope": classification["grid_system_scope"],
        "cross_page_identity": classification["cross_page_identity"],
        "source": manifest,
        "pages": classification["summary"]["pages"],
        "annotation_status": classification["summary"]["annotations_by_status"],
        "confirmed_observations": len(confirmed),
        "confirmed_primary": sum(1 for item in confirmed if item["role"] == "primary"),
        "confirmed_duplicates": sum(1 for item in confirmed if item["role"] == "duplicate"),
        "unique_primary_axis_pairs": classification["summary"]["unique_confirmed_axis_pairs"],
        "repeated_family_count": len(family_records),
        "relationship_candidate_count": len(relationship_records),
        "relationship_readiness": dict(sorted(readiness_counts.items())),
        "refusal_observation_count": len(observation_candidates),
        "refusal_readiness": dict(sorted(observation_readiness_counts.items())),
        "q9_selected_rows": len(q9["selected_outermost"]),
        "q9_confirmed_current": len(q9_matched),
        "q9_unconfirmed_current": len(q9_unconfirmed),
        "q9_unmatched_current": len(q9_unmatched),
        "page_ambiguous_sheets": sorted(page_ambiguous_sheets),
        "inspection_record": {
            "supplied": inspection is not None,
            "valid_relationship_count": len(valid_inspections),
            "errors": inspection_errors,
        },
        "visual_comparisons_created": classification["summary"]["visual_comparisons_created"],
        "visual_findings_created": classification["summary"]["visual_findings_created"],
        "note": (
            "A classification is not an admitted comparison subject. No page-level "
            "grid system identity is established across pages, and no engineering "
            "sign-off exists for any candidate in this package."
        ),
    }

    package = {
        "summary": summary,
        "pages": pages,
        "drawing_identities": identities,
        "confirmed_observations": confirmed,
        "families": family_records,
        "relationship_candidates": relationship_records,
        "refusal_observations": observation_candidates,
        "q9_reconciliation": {
            "matched": q9_matched,
            "unconfirmed": q9_unconfirmed,
            "unmatched": q9_unmatched,
        },
        "family_readiness": {
            key: dict(sorted(counts.items())) for key, counts in sorted(family_readiness.items())
        },
        "existing_relations": relations,
        "inspection_validation": {
            "supplied": inspection is not None,
            "valid_relationship_count": len(valid_inspections),
            "valid_relationship_keys": [
                {
                    "source_page": key[0],
                    "target_page": key[1],
                    "axis_pair": list(key[2]),
                    "printed_value": key[3],
                    "scale_denominator": key[4],
                }
                for key in sorted(valid_inspections)
            ],
            "errors": inspection_errors,
        },
        "confidentiality": (
            "Only rank-based SHEET-nnn labels and opaque identity tokens are "
            "emitted. No drawing number, file name, project name or crop is stored."
        ),
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(package, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    summary_path = Path(args.summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(
        json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
