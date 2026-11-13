"""Unit test for the EV-0B printed-identity census on a synthetic database.

The test builds one disposable production-schema database in ``tmp_path`` and
proves (a) the class counts, (b) that the tool reads through the strict
read-only connection, and (c) that a write attempt on that connection fails.
It makes no claim about real drawings.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "snapshots" / "ev0" / "tools"))
sys.path.insert(0, str(REPO_ROOT / "bim_review_engine"))

from identity_census import census_family, open_readonly  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

NOW = "2026-11-12T00:00:00Z"


def _seed(path: Path) -> None:
    db = Database(path)
    db.init_schema()
    conn = db.conn
    conn.execute(
        "INSERT INTO source_files (sha256, size_bytes, first_seen_at, validation_status) "
        "VALUES ('sha', 1, ?, 'ok')",
        (NOW,),
    )
    conn.execute(
        "INSERT INTO runs (run_id, created_at, source_root, status, engine_version, "
        "schema_version, min_native_text_chars) "
        "VALUES ('run-1', ?, 'root', 'completed', 'test', 18, 20)",
        (NOW,),
    )
    conn.execute(
        "INSERT INTO run_files (run_id, rel_path, status, discovered_at) "
        "VALUES ('run-1', 'a.pdf', 'ok', ?)",
        (NOW,),
    )
    for index in (1, 2, 3):
        page = f"p{index}"
        conn.execute(
            "INSERT INTO pages (page_uid, sha256, page_index, extraction_status) "
            "VALUES (?, 'sha', ?, 'ok')",
            (page, index),
        )
        conn.execute(
            "INSERT INTO run_pages (run_id, run_file_id, page_uid, page_index, status) "
            "VALUES ('run-1', 1, ?, ?, 'ok')",
            (page, index),
        )

    def annotation(page: str, key: str, value: float, evidence: dict) -> None:
        conn.execute(
            "INSERT INTO dimension_annotations (annotation_key, run_id, page_uid, stage, "
            "status, printed_text, printed_value, orientation, text_bbox_json, "
            "termination_json, alternatives_json, reason, evidence_json, "
            "extractor_version, created_at, identity_scope, property_name) "
            "VALUES (?, 'run-1', ?, 'D', 'supported', 'x', ?, 'H', '[]', '{}', '[]', "
            "'test', ?, 'test', ?, NULL, NULL)",
            (key, page, value, json.dumps(evidence), NOW),
        )

    association = {
        "status": "associated",
        "kind": "printed_element_mark",
        "mark": "U1",
        "subject_identifier": "TYPELEVEL:U1",
        "identity_scope": "type_level_printed_mark",
        "property_name": "marked_element_extent",
    }
    annotation("p1", "a1", 1200.0, {"mark_association": association})
    annotation("p2", "a2", 1200.0, {"mark_association": association})
    annotation(
        "p3",
        "a3",
        600.0,
        {
            "mark_association": {
                "status": "associated",
                "kind": "printed_element_mark",
                "mark": "K1",
                "subject_identifier": "TYPELEVEL:K1",
            }
        },
    )
    annotation(
        "p3",
        "a4",
        300.0,
        {
            "mark_association": {
                "status": "ambiguous",
                "kind": "printed_element_mark",
                "marks": ["U2", "U3"],
            }
        },
    )

    conn.execute(
        "INSERT INTO dimension_chains (chain_key, run_id, page_uid, element_mark, "
        "element_type, property_name, direction, value, unit, footprint_json, "
        "chain_json, evidence_text, validation_status, extractor_version, created_at) "
        "VALUES ('c1', 'run-1', 'p1', 'U1', 'pad', 'extent', 'H', 1200.0, 'mm', "
        "'[]', '{}', 'x', 'validated', 'test', ?)",
        (NOW,),
    )

    def reference(page: str, key: str, ident: str, status: str) -> None:
        conn.execute(
            'INSERT INTO "references" (reference_key, run_id, page_uid, reference_type, '
            "raw_identifier, normalized_identifier, method, is_self_reference, "
            "resolution_status, candidate_count, rule_version, created_at) "
            "VALUES (?, 'run-1', ?, 'callout_target', ?, ?, 'test', 0, ?, 0, 'test', ?)",
            (key, page, ident, ident, status, NOW),
        )

    reference("p1", "r1", "X1", "resolved_unique")
    reference("p2", "r2", "X1", "resolved_unique")
    reference("p3", "r3", "X2", "target_absent")

    for page, text in (
        ("p1", "C30/37"),
        ("p2", "C30/37"),
        ("p3", "C35/45"),
        ("p1", "EI60"),
        ("p2", "EI60"),
        ("p1", "Steypuhulur: 40 mm"),
    ):
        conn.execute(
            "INSERT INTO text_spans (page_uid, block_no, line_no, span_no, text) "
            "VALUES (?, 0, 0, 0, ?)",
            (page, text),
        )

    conn.execute(
        "INSERT INTO detection_runs (detection_id, run_id, rule_set_version, status, "
        "started_at, completed_at, engine_version, schema_version) "
        "VALUES ('det-1', 'run-1', 'test', 'completed', ?, ?, 'test', 18)",
        (NOW, NOW),
    )
    conn.execute(
        "INSERT INTO visual_runs (visual_run_id, run_id, phase, status, prompt_version, "
        "response_schema_version, visual_rule_version, engine_version, schema_version) "
        "VALUES ('vrun-1', 'run-1', 'v1_native_dimension_comparison', 'completed', "
        "'test', 'test', 'test', 'test', 18)"
    )
    conn.execute(
        "INSERT INTO run_events (run_id, ts, kind, detail) VALUES ('run-1', ?, "
        "'native_dimension_comparison', ?)",
        (
            NOW,
            json.dumps(
                {
                    "status": "completed",
                    "visual_run_id": "vrun-1",
                    "pairs_considered": 3,
                    "pairs_admitted": 1,
                    "equal_comparisons": 1,
                }
            ),
        ),
    )
    payload = {
        "element_identifier": "TYPELEVEL:U1",
        "property_name": "marked_element_extent",
        "source": {"element_identifier": "TYPELEVEL:U1", "value": 1200.0},
        "target": {"element_identifier": "TYPELEVEL:U1", "value": 1200.0},
    }
    conn.execute(
        "INSERT INTO visual_comparisons (visual_run_id, run_id, comparison_kind, "
        "outcome, comparison_state, deterministic_json, created_at) "
        "VALUES ('vrun-1', 'run-1', 'v1_native_dimension_consistency', 'equal', "
        "'comparable_equal', ?, ?)",
        (json.dumps(payload), NOW),
    )
    db.close()


def test_census_counts_and_read_only_connection(tmp_path: Path) -> None:
    path = tmp_path / "data" / "bim_review.sqlite3"
    path.parent.mkdir(parents=True)
    _seed(path)

    family = {
        "family": "synthetic",
        "kind": "test",
        "pdf": {"native_pages": 3, "register_like_pages": 0, "table_like_pages": 0},
    }
    result = census_family(family, db_path=path)
    classes = result["classes"]

    marks = classes["element_mark"]
    assert marks["distinct_identities"] == 2
    assert marks["single_sheet"] == 1
    assert marks["multiple_sheets"] == 1
    assert marks["comparable_in_principle"] == 1
    assert marks["compared_today"] == 1
    assert marks["remainder"] == 0
    assert marks["withheld_observations_by_reason"]["mark_association_ambiguous"] == 1

    references = classes["drawing_reference"]
    assert references["distinct_identities"] == 2
    assert references["multiple_sheets"] == 1
    assert references["comparable_in_principle"] == 1
    assert references["compared_today"] == 0
    assert references["withheld_observations_by_reason"]["target_absent"] == 1
    assert references["withheld_observations_by_reason"]["resolved_unique"] == 2

    properties = classes["printed_property_statement"]
    assert properties["occurrences_by_property"]["concrete_class"] == 3
    assert properties["occurrences_by_property"]["fire_rating"] == 2
    assert properties["occurrences_by_property"]["concrete_cover"] == 1
    assert properties["multiple_sheets"] == 2  # C30/37 and EI60
    assert properties["comparable_in_principle"] == 2
    assert properties["compared_today"] == 0

    assert result["current_comparison_records"] == 1
    assert classes["register_entry"]["status"] == "none_found"

    # The tool's connection is strictly read-only.
    db = open_readonly(path)
    try:
        with pytest.raises(sqlite3.OperationalError):
            db.conn.execute("INSERT INTO meta (key, value) VALUES ('x', 'y')")
    finally:
        db.close()
