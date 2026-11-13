"""Unit tests for the EV-1B classifier (synthetic persisted rows only)."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev1b_classifier as classifier


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE detection_runs (
            detection_id TEXT, run_id TEXT, status TEXT, started_at TEXT
        );
        CREATE TABLE findings (
            finding_id TEXT, run_id TEXT, last_seen_detection_id TEXT,
            finding_fingerprint TEXT, rule_id TEXT, severity TEXT,
            comparison_json TEXT, source_identifier TEXT,
            target_identifiers_json TEXT, detail_is TEXT
        );
        CREATE TABLE visual_comparisons (
            comparison_id TEXT, run_id TEXT, outcome TEXT, comparison_state TEXT,
            deterministic_json TEXT, source_region_json TEXT,
            target_region_json TEXT, source_page_uid TEXT, target_page_uid TEXT
        );
        CREATE TABLE dimension_annotations (
            annotation_key TEXT, run_id TEXT, page_uid TEXT, printed_text TEXT,
            text_bbox_json TEXT, status TEXT, reason TEXT,
            comparison_eligible INTEGER, property_name TEXT, evidence_json TEXT
        );
        """
    )
    return conn


def test_current_findings_uses_latest_detection_and_collects_evidence() -> None:
    conn = _db()
    conn.execute("INSERT INTO detection_runs VALUES ('det-1', 'run', 'completed', '1')")
    conn.execute("INSERT INTO detection_runs VALUES ('det-2', 'run', 'completed', '2')")
    conn.execute(
        "INSERT INTO findings VALUES ('f1', 'run', 'det-1', 'fp-old', 'R-D1', 'inquiry', "
        "'{}', '', '[]', '')"
    )
    conn.execute(
        "INSERT INTO findings VALUES ('f2', 'run', 'det-2', 'fp-new', 'R-I1', 'inquiry', ?, '', '[]', '')",
        (json.dumps({"page_uid": "p2", "footprint": [10, 10, 20, 20]}),),
    )
    rows = classifier.current_findings(conn, "run", {"p1", "p2"})
    assert [row["fingerprint"] for row in rows] == ["fp-new"]
    assert "p2" in rows[0]["pages"]
    assert rows[0]["boxes"] == [[10.0, 10.0, 20.0, 20.0]]


def test_evidence_near_boxes_and_points() -> None:
    assert classifier.evidence_near({"p"}, [[15, 15, 25, 25]], [], "p", [10, 10, 20, 20])
    assert classifier.evidence_near({"p"}, [], [(25.0, 25.0)], "p", [10, 10, 20, 20])
    assert not classifier.evidence_near({"q"}, [], [(25.0, 25.0)], "p", [10, 10, 20, 20])
    assert not classifier.evidence_near({"p"}, [], [(100.0, 100.0)], "p", [10, 10, 20, 20])


def test_classify_caught_question_missed_and_noise() -> None:
    mutations = [
        {"mutation_id": "m1", "page_uid": "p1", "bbox": [10, 10, 20, 20]},
        {"mutation_id": "m2", "page_uid": "p2", "bbox": [10, 10, 20, 20]},
        {"mutation_id": "m3", "page_uid": "p3", "bbox": [10, 10, 20, 20]},
    ]
    identity_findings = [
        {"fingerprint": "base", "rule_id": "R-X", "severity": "inquiry", "pages": {"p9"}, "boxes": [], "points": []}
    ]
    mutated_findings = [
        {"fingerprint": "new-caught", "rule_id": "R-I1", "severity": "inquiry", "pages": {"p1"}, "boxes": [[12, 12, 18, 18]], "points": []},
        {"fingerprint": "new-noise", "rule_id": "R-D1", "severity": "inquiry", "pages": {"p9"}, "boxes": [], "points": []},
    ]
    identity_comparisons = [
        {"key": "c1", "signal": False, "pages": {"p3"}, "boxes": [], "points": [(100.0, 100.0)]}
    ]
    mutated_comparisons = [
        {"key": "c1", "signal": True, "pages": {"p3"}, "boxes": [], "points": [(12.0, 12.0)]}
    ]
    results = classifier.classify_batch(
        mutations,
        identity_findings,
        identity_comparisons,
        mutated_findings,
        mutated_comparisons,
    )
    by_id = {item["mutation_id"]: item for item in results}
    assert by_id["m1"]["status"] == "CAUGHT"
    assert by_id["m2"]["status"] == "MISSED"
    assert by_id["m3"]["status"] == "CAUGHT"
    assert classifier.unattributed_new_findings(
        identity_findings, mutated_findings, mutations
    ) == 1


def test_shown_as_question_from_open_question_near_the_mutation() -> None:
    mutations = [{"mutation_id": "m1", "page_uid": "p1", "bbox": [10, 10, 20, 20]}]
    results = classifier.classify_batch(
        mutations,
        [],
        [],
        [],
        [],
        open_questions=[
            {
                "kind": "v2_open_question",
                "pages": {"p1"},
                "boxes": [],
                "points": [(15.0, 15.0)],
            }
        ],
    )
    assert results[0]["status"] == "SHOWN_AS_QUESTION"
    assert results[0]["question_by"] == "v2_open_question"


def test_missed_reason_from_ambiguous_annotation() -> None:
    conn = _db()
    conn.execute(
        "INSERT INTO dimension_annotations VALUES ('a', 'run', 'p1', '2020', "
        "'[10,10,20,15]', 'ambiguous', 'competing_mark', 0, 'marked_element_extent', '{}')"
    )
    reason = classifier.missed_reason(
        conn,
        "run",
        {"mutation_id": "m", "page_uid": "p1", "bbox": [10, 10, 20, 15], "new_text": "2020", "class_name": "element_mark_dimension"},
        [],
    )
    assert reason == "annotation_ambiguous"
