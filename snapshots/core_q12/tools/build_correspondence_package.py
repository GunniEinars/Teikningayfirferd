"""CORE-Q12 read-only cross-page grid-system correspondence package builder.

This tool does not modify the engine. It consumes:

* a disposable run database produced by
  ``snapshots/core_q8/tools/reference_run.py`` (opened ``mode=ro``);
* the production :func:`bim_engine.grid_correspondence.build_grid_correspondence`
  projection;
* the preserved CORE-Q11 engineer-review package for reconciliation only.

It writes a sanitised, rank-based package. No drawing number, file name, project
number, project name, source PDF or rendered crop is stored.

Usage:
    python build_correspondence_package.py --db <sqlite> \
        --q11 snapshots/core_q11/engineer-review-package.json \
        --out snapshots/core_q12/data/correspondence-package.json \
        --summary snapshots/core_q12/data/summary.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Mapping

INSTALLED_ROOT = (Path.home() / "AppData" / "Local" / "Teikningayfirferd").resolve()


def _assert_disposable(db_path: Path) -> None:
    resolved = db_path.resolve()
    if resolved == INSTALLED_ROOT or INSTALLED_ROOT in resolved.parents:
        raise SystemExit(
            "refusing to read the installed production data directory; use a "
            "disposable copy"
        )


def _digest(*parts: Any) -> str:
    h = hashlib.sha256()
    for part in parts:
        h.update(str(part).encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


class _ReadOnlyDatabase:
    """The attributes ``grid_correspondence`` needs, opened read-only.

    ``Database.get_page_geometry`` is reproduced here because the production
    wrapper opens a write-capable connection (WAL pragma). This tool must not
    write to the source database at all, so it keeps the same decode rule on a
    ``mode=ro`` connection.
    """

    def __init__(self, path: Path) -> None:
        self.conn = sqlite3.connect(
            f"file:{path.resolve().as_posix()}?mode=ro", uri=True
        )
        self.conn.row_factory = sqlite3.Row

    def get_page_geometry(self, page_uid: str) -> tuple[dict[str, Any], ...]:
        import zlib

        from bim_engine.constants import (
            LEGACY_TAGGED_GEOMETRY_VERSIONS,
            TAGGED_DIMENSION_EXTRACTOR_VERSION,
        )

        row = self.conn.execute(
            "SELECT geometry_version, geometry_blob FROM page_geometry "
            "WHERE page_uid = ?",
            (page_uid,),
        ).fetchone()
        if row is None or row["geometry_blob"] is None:
            return ()
        if str(row["geometry_version"]) != TAGGED_DIMENSION_EXTRACTOR_VERSION:
            if str(row["geometry_version"]) not in LEGACY_TAGGED_GEOMETRY_VERSIONS:
                return ()
        try:
            decoded = json.loads(
                zlib.decompress(row["geometry_blob"]).decode("utf-8")
            )
        except (ValueError, zlib.error, UnicodeDecodeError):
            return ()
        if not isinstance(decoded, list):
            return ()
        return tuple(decoded)

    def close(self) -> None:
        self.conn.close()


def _run_id(conn: sqlite3.Connection, explicit: str | None) -> str:
    if explicit:
        row = conn.execute("SELECT run_id FROM runs WHERE run_id = ?", (explicit,)).fetchone()
        if row is None:
            raise SystemExit(f"run id not found: {explicit}")
        return str(row[0])
    rows = list(conn.execute("SELECT run_id FROM runs ORDER BY rowid"))
    if len(rows) != 1:
        raise SystemExit(
            f"database has {len(rows)} runs; pass --run-id to select one"
        )
    return str(rows[0][0])


def _sheet_labels(conn: sqlite3.Connection, run_id: str) -> dict[str, str]:
    labels: dict[str, str] = {}
    for rank, row in enumerate(
        conn.execute(
            "SELECT rp.page_uid FROM run_pages rp "
            "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
            "WHERE rp.run_id = ? ORDER BY rf.run_file_id, rp.page_index",
            (run_id,),
        ),
        start=1,
    ):
        labels[str(row[0])] = f"SHEET-{rank:03d}"
    return labels


def _source_manifest(conn: sqlite3.Connection, run_id: str) -> dict[str, Any]:
    hashes = [
        str(row[0])
        for row in conn.execute(
            "SELECT sha256 FROM run_files WHERE run_id = ? AND sha256 IS NOT NULL "
            "ORDER BY sha256",
            (run_id,),
        )
    ]
    return {
        "source_file_count": len(hashes),
        "source_manifest_digest": _digest("source-manifest", *hashes)[:32],
        "source_hashes_sha256": _digest("source-hashes", *hashes),
        "source_hashes": hashes,
    }


def _expected_source_set(path: str | None) -> set[str] | None:
    """Read the preserved CORE-Q11 fresh source-hash set, if supplied."""
    if not path:
        return None
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    raw = payload.get("source_hashes")
    if raw is None:
        raw = (payload.get("fresh") or {}).get("source_hashes")
    if not isinstance(raw, list):
        raise SystemExit(
            "expected-source-set must contain source_hashes or fresh.source_hashes"
        )
    return {str(value) for value in raw if str(value)}


def _source_set_state(
    conn: sqlite3.Connection,
    run_id: str,
    expected: set[str] | None,
    manifest: Mapping[str, Any],
) -> dict[str, Any]:
    if expected is None:
        return {
            "expected_source_set_supplied": False,
            "expected_source_set_digest": None,
            "source_set_agreement": None,
            "source_set_missing_count": None,
            "source_set_unexpected_count": None,
            "current_on_disk_source_verified": False,
            "source_freshness_scope": "internal_run_consistency_only",
            "source_freshness_note": (
                "No expected source set or on-disk source path was supplied; the "
                "package proves run-internal consistency only."
            ),
        }
    actual = list(manifest["source_hashes"])
    actual_set = set(actual)
    missing = sorted(expected - actual_set)
    unexpected = sorted(actual_set - expected)
    return {
        "expected_source_set_supplied": True,
        "expected_source_set_digest": _digest("expected-source-set", *sorted(expected)),
        "source_set_agreement": not missing and not unexpected,
        "source_set_missing_count": len(missing),
        "source_set_unexpected_count": len(unexpected),
        "current_on_disk_source_verified": False,
        "source_freshness_scope": "preserved_source_set_agreement_not_on_disk",
        "source_freshness_note": (
            "The run's file hashes are compared with the preserved CORE-Q11 "
            "source set. This proves the same source bytes are represented, not "
            "that those bytes are still present unchanged on disk. On-disk "
            "freshness was not established in this isolated build."
        ),
    }


def _expected_page_hashes(
    conn: sqlite3.Connection, run_id: str, expected: set[str] | None
) -> dict[str, str] | None:
    if expected is None:
        return None
    out: dict[str, str] = {}
    for row in conn.execute(
        "SELECT rp.page_uid, rf.sha256 FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.run_id = ?",
        (run_id,),
    ):
        sha = str(row[1] or "")
        out[str(row[0])] = sha if sha in expected else "0" * 64
    return out


def _family_key_for_pair(axis_pair: list[str] | tuple[str, ...]) -> str | None:
    from bim_engine.grid_axes import _family_key
    from bim_engine.v2_element_binding import canonical_axis_label

    labels = [canonical_axis_label(item) for item in axis_pair]
    if any(label is None for label in labels):
        return None
    first = labels[0]
    assert first is not None
    return _family_key(first)


def _sanitize_relationship(relationship: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if not relationship:
        return None
    bases = list(relationship.get("bases") or ())
    details = [
        {
            "source": item.get("source"),
            "edge_basis": item.get("edge_basis") or item.get("edge_type"),
            "shared_context_basis": item.get("shared_context_basis"),
            "properties": list(item.get("properties") or ()),
            "resolution_status": item.get("resolution_status"),
        }
        for item in (relationship.get("details") or ())
        if isinstance(item, Mapping)
    ]
    return {
        "bases": bases,
        "shared_section_context": "shared_section_reference_context" in bases,
        "shared_target_page_count": int(
            relationship.get("shared_target_page_count")
            or len(relationship.get("shared_target_page_uids") or ())
        ),
        "shared_target_set_witness": relationship.get("shared_target_set_witness"),
        "shared_target_identifier_count": int(
            relationship.get("shared_target_identifier_count") or 0
        ),
        "shared_target_identifier_set_witness": relationship.get(
            "shared_target_identifier_set_witness"
        ),
        "comparison_count": int(relationship.get("comparison_count") or 0),
        "project_count": len(relationship.get("project_values") or ()),
        "discipline_count": len(relationship.get("discipline_values") or ()),
        "details": details,
    }


def _sanitize_system(
    record: Mapping[str, Any], labels: Mapping[str, str]
) -> dict[str, Any]:
    system = dict(record.get("system") or {})
    matched = []
    for span in record.get("matched_spans") or ():
        matched.append(
            {
                "axis_pair": list(span.get("axis_pair") or ()),
                "printed_value": span.get("printed_value"),
                "source_printed_value": span.get("source_printed_value"),
                "target_printed_value": span.get("target_printed_value"),
                "source_scale_denominator": span.get("source_scale_denominator"),
                "target_scale_denominator": span.get("target_scale_denominator"),
                "source_grid_line_span_mm": span.get("source_grid_line_span_mm"),
                "target_grid_line_span_mm": span.get("target_grid_line_span_mm"),
                "spacing_relative_difference": span.get("spacing_relative_difference"),
                "source_grid_relative_error": span.get("source_grid_relative_error"),
                "target_grid_relative_error": span.get("target_grid_relative_error"),
                "source_grid_line_coordinates": span.get("source_grid_line_coordinates"),
                "target_grid_line_coordinates": span.get("target_grid_line_coordinates"),
                "source_annotation_key": span.get("source_annotation_key"),
                "target_annotation_key": span.get("target_annotation_key"),
            }
        )
    return {
        "source_sheet": labels.get(str(record.get("source_page_uid")), "SHEET-?"),
        "target_sheet": labels.get(str(record.get("target_page_uid")), "SHEET-?"),
        "system": {
            "orientation": system.get("orientation"),
            "edge": system.get("edge"),
            "family_key": system.get("family_key"),
            "labels": list(system.get("labels") or ()),
            "measured_spans": list(system.get("measured_spans") or ()),
        },
        "classification": record.get("classification"),
        "shared_axis_labels": list(record.get("shared_axis_labels") or ()),
        "shared_span_count": int(record.get("shared_span_count") or 0),
        "matched_spans": matched,
        "source_drawing_identity_token": record.get("source_drawing_identity_token"),
        "target_drawing_identity_token": record.get("target_drawing_identity_token"),
        "printed_drawing_identifiers_distinct": record.get(
            "printed_drawing_identifiers_distinct"
        ),
        "source_discipline": record.get("source_discipline"),
        "target_discipline": record.get("target_discipline"),
        "source_authority": record.get("source_authority"),
        "target_authority": record.get("target_authority"),
        "equality_witnesses": record.get("equality_witnesses"),
        "expected_source_check": record.get("expected_source_check"),
        "source_unresolved_observations": list(
            record.get("source_unresolved_observations") or ()
        ),
        "target_unresolved_observations": list(
            record.get("target_unresolved_observations") or ()
        ),
        "source_unresolved_page_wide": bool(
            record.get("source_unresolved_page_wide")
        ),
        "target_unresolved_page_wide": bool(
            record.get("target_unresolved_page_wide")
        ),
        "source_project_count": len(record.get("source_project_values") or ()),
        "target_project_count": len(record.get("target_project_values") or ()),
        "source_project_ambiguous": bool(record.get("source_project_ambiguous")),
        "target_project_ambiguous": bool(record.get("target_project_ambiguous")),
        "source_project_problem": record.get("source_project_problem"),
        "target_project_problem": record.get("target_project_problem"),
        "source_source_sha256_prefix": (
            str(record.get("source_source_sha256") or "")[:16] or None
        ),
        "target_source_sha256_prefix": (
            str(record.get("target_source_sha256") or "")[:16] or None
        ),
        "relationship": _sanitize_relationship(record.get("relationship")),
        "independent_support": list(record.get("independent_support") or ()),
        "consistency_gates": list(record.get("consistency_gates") or ()),
        "derived_observations": list(record.get("derived_observations") or ()),
        "conflicts": list(record.get("conflicts") or ()),
        "limitations": list(record.get("limitations") or ()),
        "refusal_reasons": list(record.get("refusal_reasons") or ()),
        "supporting_reasons": list(record.get("supporting_reasons") or ()),
        "authority": record.get("authority"),
        "version": record.get("version"),
    }


def _sanitize_page(
    page: Mapping[str, Any], labels: Mapping[str, str]
) -> dict[str, Any]:
    puid = str(page.get("page_uid"))
    return {
        "sheet": labels.get(puid, "SHEET-?"),
        "page_index": page.get("page_index"),
        "rotation": page.get("rotation"),
        "stored_width_pt": page.get("stored_width_pt"),
        "stored_height_pt": page.get("stored_height_pt"),
        "source_sha256_prefix": (str(page.get("source_sha256") or "")[:16] or None),
        "source_ok": page.get("source_ok"),
        "drawing_identity_token": page.get("drawing_identity_token"),
        "identity_agreement": page.get("identity_agreement"),
        "identity_ok": page.get("identity_ok"),
        "identity_ambiguity_present": bool(page.get("identity_ambiguity")),
        "identity_row_count": page.get("identity_row_count"),
        "discipline": page.get("discipline"),
        "discipline_problem": page.get("discipline_problem"),
        "text_evidence_origin": page.get("text_evidence_origin"),
        "titleblock_evidence_origin": page.get("titleblock_evidence_origin"),
        "ocr_only_titleblock_identity": bool(
            page.get("ocr_only_titleblock_identity")
        ),
        "field_origins": page.get("field_origins"),
        "project_value_count": len(page.get("project_values") or ()),
        "project_ambiguous": bool(page.get("project_ambiguous")),
        "project_problem": page.get("project_problem"),
        "printed_identity_present": bool(page.get("printed_identity_present")),
        "printed_identity_problem": page.get("printed_identity_problem"),
        "grid_systems": page.get("grid_systems") or [],
    }


def _system_index(
    systems: list[dict[str, Any]], labels: Mapping[str, str]
) -> dict[tuple[str, str], list[dict[str, Any]]]:
    index: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in systems:
        source = labels.get(str(record.get("source_page_uid")), "")
        target = labels.get(str(record.get("target_page_uid")), "")
        if not source or not target:
            continue
        index[(source, target)].append(record)
        index[(target, source)].append(record)
    return index


def _reconcile_q11(
    q11: Mapping[str, Any],
    systems: list[dict[str, Any]],
    labels: Mapping[str, str],
) -> dict[str, Any]:
    """Map every CORE-Q11 axis-pair candidate to the applicable Q12 system.

    CORE-Q12R requires the Q11 axis pair to be *contained* in the Q12 shared
    interval for every non-ambiguous record. The 28 page-wide ambiguous
    SHEET-016 records have no resolved Q12 interval; they may map only to a Q12
    record that is itself ambiguous because of a page-wide unresolved axis
    identity. A family/border match alone is not sufficient.
    """
    index = _system_index(systems, labels)
    records: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    rank = {
        "CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE": 0,
        "CORRESPONDENCE_CANDIDATE_REQUIRES_REVIEW": 1,
        "AMBIGUOUS_OR_COMPETING_GRID_SYSTEM": 2,
        "INSUFFICIENT_EVIDENCE": 3,
        "UNSUPPORTED": 4,
    }
    for relationship in q11.get("relationship_candidates") or ():
        source = str(relationship.get("source_page"))
        target = str(relationship.get("target_page"))
        axis_pair = [str(item) for item in (relationship.get("axis_pair") or ())]
        orientation = relationship.get("orientation")
        edge = relationship.get("edge")
        family = _family_key_for_pair(axis_pair)
        readiness = str(relationship.get("readiness") or "")
        ambiguous_q11 = readiness == "AMBIGUOUS_OR_COMPETING_EVIDENCE"
        pair_labels = set(axis_pair)
        matches: list[dict[str, Any]] = []
        for record in index.get((source, target), ()):
            system = record.get("system") or {}
            if system.get("orientation") != orientation or system.get("edge") != edge:
                continue
            if family and system.get("family_key") != family:
                continue
            if ambiguous_q11:
                # A page-wide unresolved identity has no resolved Q12 interval.
                # It may only map to the Q12 ambiguity that records the same
                # page-wide condition, never to a clean candidate/confirmation.
                if record.get("classification") != "AMBIGUOUS_OR_COMPETING_GRID_SYSTEM":
                    continue
                if not (
                    record.get("source_unresolved_page_wide")
                    or record.get("target_unresolved_page_wide")
                    or any(
                        "unresolved axis-identity observation with no resolved "
                        "axis pair" in str(conflict)
                        for conflict in (record.get("conflicts") or ())
                    )
                ):
                    continue
            else:
                # Every non-ambiguous Q11 axis pair must be inside the Q12
                # shared interval. Containment is the correction; a family
                # match alone is not enough.
                if not pair_labels <= set(record.get("shared_axis_labels") or ()):
                    continue
            matches.append(record)
        if not matches:
            missing.append(
                {
                    "source_page": source,
                    "target_page": target,
                    "axis_pair": axis_pair,
                    "q11_readiness": readiness,
                    "reason": (
                        "no Q12 system contains the Q11 axis pair in its shared interval"
                        if not ambiguous_q11
                        else "no Q12 page-wide ambiguity records this unresolved pair"
                    ),
                }
            )
            continue
        best = min(
            matches,
            key=lambda item: (
                rank.get(str(item.get("classification")), 99),
                tuple(item.get("shared_axis_labels") or ()),
                str((item.get("system") or {}).get("family_key") or ""),
            ),
        )
        records.append(
            {
                "source_page": source,
                "target_page": target,
                "axis_pair": axis_pair,
                "printed_value": relationship.get("printed_value"),
                "orientation": orientation,
                "edge": edge,
                "q11_readiness": readiness,
                "q12_classification": best.get("classification"),
                "q12_axis_pair_contained": (
                    pair_labels <= set(best.get("shared_axis_labels") or ())
                ),
                "q12_page_wide_ambiguity": bool(
                    best.get("source_unresolved_page_wide")
                    or best.get("target_unresolved_page_wide")
                ),
                "q12_system": {
                    "orientation": (best.get("system") or {}).get("orientation"),
                    "edge": (best.get("system") or {}).get("edge"),
                    "family_key": (best.get("system") or {}).get("family_key"),
                },
                "q12_shared_axis_labels": list(best.get("shared_axis_labels") or ()),
                "q12_shared_span_count": best.get("shared_span_count"),
                "q12_conflicts": list(best.get("conflicts") or ()),
                "q12_limitations": list(best.get("limitations") or ()),
                "q12_refusal_reasons": list(best.get("refusal_reasons") or ()),
                "q12_supporting_reasons": list(best.get("supporting_reasons") or ()),
            }
        )
    counts = Counter(
        (item["q11_readiness"], item["q12_classification"]) for item in records
    )
    return {
        "q11_relationship_candidates": len(q11.get("relationship_candidates") or ()),
        "mapped": len(records),
        "unmapped": missing,
        "counts": [
            {
                "q11_readiness": readiness,
                "q12_classification": classification,
                "count": count,
            }
            for (readiness, classification), count in sorted(counts.items())
        ],
        "records": records,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--summary", required=True)
    parser.add_argument("--q11")
    parser.add_argument("--run-id")
    parser.add_argument("--expected-source-manifest")
    parser.add_argument(
        "--expected-source-set",
        help=(
            "JSON containing source_hashes or fresh.source_hashes; verifies the "
            "run source set against the preserved CORE-Q11 evidence"
        ),
    )
    args = parser.parse_args()

    db_path = Path(args.db)
    _assert_disposable(db_path)
    database = _ReadOnlyDatabase(db_path)
    try:
        conn = database.conn
        run_id = _run_id(conn, args.run_id)
        labels = _sheet_labels(conn, run_id)
        manifest = _source_manifest(conn, run_id)
        expected_set = _expected_source_set(args.expected_source_set)
        source_state = _source_set_state(conn, run_id, expected_set, manifest)
        expected = (
            json.loads(Path(args.expected_source_manifest).read_text(encoding="utf-8"))
            if args.expected_source_manifest
            else _expected_page_hashes(conn, run_id, expected_set)
        )
        from bim_engine.grid_correspondence import build_grid_correspondence

        projection = build_grid_correspondence(
            database, run_id, expected_source_sha256=expected
        )
    finally:
        database.close()

    q11 = (
        json.loads(Path(args.q11).read_text(encoding="utf-8"))
        if args.q11
        else {"relationship_candidates": []}
    )
    systems = projection.get("systems") or []
    sanitized_systems = [_sanitize_system(record, labels) for record in systems]
    sanitized_systems.sort(
        key=lambda item: (
            item["source_sheet"],
            item["target_sheet"],
            (item.get("system") or {}).get("orientation") or "",
            (item.get("system") or {}).get("edge") or "",
            (item.get("system") or {}).get("family_key") or "",
        )
    )
    sanitized_pages = {
        labels.get(str(puid), "SHEET-?"): _sanitize_page(page, labels)
        for puid, page in sorted(
            (projection.get("pages") or {}).items(),
            key=lambda item: labels.get(str(item[0]), "SHEET-?"),
        )
    }
    page_pairs = []
    for pair in projection.get("page_pairs") or ():
        page_pairs.append(
            {
                "source_sheet": labels.get(str(pair.get("source_page_uid")), "SHEET-?"),
                "target_sheet": labels.get(str(pair.get("target_page_uid")), "SHEET-?"),
                "classification": pair.get("classification"),
                "system_count": pair.get("system_count"),
                "classifications": pair.get("classifications"),
            }
        )
    page_pairs.sort(key=lambda item: (item["source_sheet"], item["target_sheet"]))

    reconciliation = _reconcile_q11(q11, systems, labels)
    summary = {
        "scope": "CORE-Q12 read-only cross-page grid-system correspondence",
        "version": projection.get("version"),
        "authority": projection.get("authority"),
        "run_id_sha_prefix": _digest("run", run_id)[:16],
        "engine_versions": projection.get("engine_versions"),
        "grid_system_scope": projection.get("grid_system_scope"),
        "cross_page_identity": projection.get("cross_page_identity"),
        "source": {
            "source_file_count": manifest["source_file_count"],
            "source_manifest_digest": manifest["source_manifest_digest"],
            "source_hashes_sha256": manifest["source_hashes_sha256"],
            **source_state,
        },
        "pages": projection.get("summary", {}).get("pages"),
        "pages_with_confirmed_grid_systems": projection.get("summary", {}).get(
            "pages_with_confirmed_grid_systems"
        ),
        "page_pairs_evaluated": projection.get("summary", {}).get(
            "page_pairs_evaluated"
        ),
        "systems_evaluated": projection.get("summary", {}).get("systems_evaluated"),
        "by_classification": projection.get("summary", {}).get("by_classification"),
        "page_pairs_by_classification": projection.get("summary", {}).get(
            "page_pairs_by_classification"
        ),
        "confirmed_page_pairs": projection.get("summary", {}).get(
            "confirmed_page_pairs"
        ),
        "confirmed_systems": projection.get("summary", {}).get("confirmed_systems"),
        "visual_comparisons_created": projection.get("summary", {}).get(
            "visual_comparisons_created"
        ),
        "visual_findings_created": projection.get("summary", {}).get(
            "visual_findings_created"
        ),
        "subject_identities_created": projection.get("summary", {}).get(
            "subject_identities_created"
        ),
        "review_decisions_created": projection.get("summary", {}).get(
            "review_decisions_created"
        ),
        "q11_reconciliation": {
            "q11_relationship_candidates": reconciliation[
                "q11_relationship_candidates"
            ],
            "mapped": reconciliation["mapped"],
            "unmapped_count": len(reconciliation["unmapped"]),
            "counts": reconciliation["counts"],
        },
    }

    package = {
        "summary": summary,
        "pages": sanitized_pages,
        "page_pairs": page_pairs,
        "systems": sanitized_systems,
        "q11_reconciliation": reconciliation,
        "confidentiality": (
            "Only rank-based SHEET-nnn labels, opaque page/identity tokens, "
            "source SHA-256 prefixes, hashes and numeric engineering readings are "
            "stored. No drawing number, file name, project number, project name, "
            "PDF or rendered crop is written."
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
