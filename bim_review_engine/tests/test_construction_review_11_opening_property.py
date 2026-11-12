"""CONSTRUCTION REVIEW-11 — R-J4 door/window opening property consistency.

Every fixture is a real PyMuPDF drawing driven through the production
``extract -> index -> detect`` path. Assertions read persisted SQLite state.
The real architectural test is opt-in via ``BIM_REAL_CR11_ROOT``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests._construction_review_11_fixture import (
    build_run,
    coverage,
    detect,
    findings,
    hole_pdf,
    opening_schedule_pdf,
)
from tests._construction_review_10_fixture import (
    build_run as build_run_10,
    detect as detect_10,
    findings as findings_10,
    opening_plan_pdf,
    opening_schedule_pdf as opening_schedule_pdf_10,
)

R_J4 = "R-J4"
R_J3 = "R-J3"


def _json(value):
    return json.loads(value) if isinstance(value, str) else value


def _run(tmp_path: Path, pdfs):
    return build_run(tmp_path, pdfs)


def test_same_basis_equal_property_is_clean(tmp_path):
    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "north.pdf": lambda p: hole_pdf(p, number="A-11"),
            "south.pdf": lambda p: hole_pdf(p, number="A-12"),
        },
    )
    outcome = detect(db, cfg, run)
    assert outcome.rules_run == 1
    assert findings(db, run) == []
    cov = coverage(db, run)
    assert cov["status"] == "completed"
    assert cov["schedule_pages"] == 1
    assert cov["hole_pages"] == 2
    assert cov["observations"] >= 8
    assert cov["completed_checks"] >= 4
    assert cov["consistent"] == cov["completed_checks"]
    assert cov["inconsistent"] == 0
    # The real 20 mm fabrication/hole difference is visible only as refused
    # incompatible basis, never as a comparison or a finding.
    assert cov["incompatible_basis_pairs"] > 0
    assert cov["transformation_authority"] == "none_admitted"


def test_same_basis_different_property_is_advisory_finding(tmp_path):
    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "north.pdf": lambda p: hole_pdf(p, number="A-11"),
            "south.pdf": lambda p: hole_pdf(
                p,
                number="A-12",
                types=(("H1", 1120.0, 2120.0), ("G1", 2020.0, 1420.0)),
            ),
        },
    )
    detect(db, cfg, run)
    rows = findings(db, run)
    cov = coverage(db, run)
    assert cov["inconsistent"] == 1
    assert len(rows) == 1
    row = rows[0]
    assert row["category"] == "opening_property_consistency"
    assert row["severity"] == "inquiry"
    comparison = _json(row["comparison_json"])
    assert comparison["mark"] == "H1"
    assert comparison["property_kind"] == "opening_width"
    assert comparison["basis"] == "hole_dimension"
    assert {comparison["source_mm"], comparison["target_mm"]} == {1020.0, 1120.0}
    assert comparison["difference_mm"] == 100.0
    assert comparison["same_measurement_basis_only"] is True
    assert comparison["transformation_applied"] is False
    assert comparison["physical_instance_identity"] is False
    assert comparison["printed_value_used_for_identity"] is False


def test_equal_values_across_bases_are_not_compared(tmp_path):
    """Equal numbers on different measurement bases must still be refused."""

    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(
                p, types=(("H1", 1020.0, 2120.0), ("G1", 2020.0, 1420.0))
            ),
            "north.pdf": lambda p: hole_pdf(
                p,
                number="A-11",
                types=(("H1", 1020.0, 2120.0), ("G1", 2020.0, 1420.0)),
            ),
        },
    )
    detect(db, cfg, run)
    cov = coverage(db, run)
    assert cov["incompatible_basis_pairs"] > 0
    assert findings(db, run) == []
    # Only the hole-reading has one observation per view; no same-basis pair.
    assert cov["completed_checks"] == 0


def test_unrelated_types_with_equal_values_do_not_compare(tmp_path):
    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(
                p, types=(("H1", 1000.0, 2100.0), ("G1", 1000.0, 2100.0))
            ),
            "north.pdf": lambda p: hole_pdf(
                p,
                number="A-11",
                types=(("H1", 1000.0, 2100.0), ("G1", 1000.0, 2100.0)),
            ),
            "south.pdf": lambda p: hole_pdf(
                p,
                number="A-12",
                types=(("H1", 1000.0, 2100.0), ("G1", 1000.0, 2100.0)),
            ),
        },
    )
    detect(db, cfg, run)
    cov = coverage(db, run)
    # H1 compares with H1, G1 with G1; the equal cross-type value never creates
    # a comparison or a finding.
    assert cov["inconsistent"] == 0
    assert findings(db, run) == []
    rows = db.conn.execute(
        "SELECT DISTINCT comparison_json FROM findings WHERE run_id = ?",
        (run,),
    ).fetchall()
    assert rows == []


def test_different_projects_do_not_compare(tmp_path):
    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p, project="23022"),
            "north.pdf": lambda p: hole_pdf(
                p, number="A-11", project="23022"
            ),
            "south.pdf": lambda p: hole_pdf(
                p,
                number="A-12",
                project="99999",
                types=(("H1", 1120.0, 2120.0), ("G1", 2020.0, 1420.0)),
            ),
        },
    )
    detect(db, cfg, run)
    cov = coverage(db, run)
    assert cov["inconsistent"] == 0
    assert findings(db, run) == []


def test_rotated_coordinate_transform_is_exercised_by_real_pages():
    """The real north/south GATMÁL sheets are stored rotated (270°).

    The live comparison against those pages is recorded in the opt-in real
    corpus test and in CR11's real-world evaluation. This unit test pins the
    coordinate transform used by the detector so a future change cannot silently
    swap the stored/display frames.
    """

    from bim_engine.opening_property_consistency import _display_point

    # 270°: stored (x, y) -> display (y, stored_width - x).
    assert _display_point(270, 1191.0, 842.0, 100.0, 200.0) == (200.0, 1091.0)
    # 90°: stored (x, y) -> display (stored_height - y, x).
    assert _display_point(90, 1191.0, 842.0, 100.0, 200.0) == (642.0, 100.0)


def test_missing_fabrication_note_blocks_schedule_basis(tmp_path):
    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(
                p, fabrication_note=False
            ),
            "north.pdf": lambda p: hole_pdf(p, number="A-11"),
        },
    )
    detect(db, cfg, run)
    cov = coverage(db, run)
    assert cov["status"] == "partial"
    assert cov["completed_checks"] == 0
    # The hole page still yields its own observations; what must be absent is a
    # fabrication basis and therefore any cross-basis refusal or comparison.
    assert cov["incompatible_basis_pairs"] == 0
    assert "measurement_basis_unproven" in cov["refused_counts"]
    assert findings(db, run) == []


def test_changed_source_bytes_are_refused(tmp_path):
    db, cfg, run, mapping = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "north.pdf": lambda p: hole_pdf(p, number="A-11"),
        },
    )
    path = tmp_path / "src" / "north.pdf"
    with path.open("ab") as handle:
        handle.write(b"\n% changed after indexing\n")
    detect(db, cfg, run)
    cov = coverage(db, run)
    assert "source_content_mismatch" in cov["refused_counts"]
    assert cov["completed_checks"] == 0
    assert findings(db, run) == []


def test_rerun_keeps_one_finding(tmp_path):
    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "north.pdf": lambda p: hole_pdf(p, number="A-11"),
            "south.pdf": lambda p: hole_pdf(
                p,
                number="A-12",
                types=(("H1", 1120.0, 2120.0), ("G1", 2020.0, 1420.0)),
            ),
        },
    )
    detect(db, cfg, run)
    first = findings(db, run)
    detect(db, cfg, run)
    second = findings(db, run)
    assert len(first) == 1
    assert [row["finding_id"] for row in first] == [
        row["finding_id"] for row in second
    ]


# ---------------------------------------------------------------------------
# Phase A — CR10 corrections
# ---------------------------------------------------------------------------


def test_schedule_title_without_schedule_cue_is_not_a_schedule(tmp_path):
    db, cfg, run, _ = build_run_10(
        tmp_path,
        {
            "elevation.pdf": lambda p: opening_schedule_pdf_10(
                p,
                title="HURDIR OG GLUGGAR A SUDURHLID",
                marks=("G1", "G2", "H1", "H2"),
            ),
            "plan.pdf": lambda p: opening_plan_pdf(p, marks=("G1", "H1")),
        },
    )
    detect_10(db, cfg, run)
    cov = build_coverage_summary_compat(db, run, "opening_schedule_coverage")
    assert cov["schedule_pages"] == 0
    assert cov["completed_checks"] == 0


def test_candidate_uses_the_occurrence_project_schedule(tmp_path):
    db, cfg, run, _ = build_run_10(
        tmp_path,
        {
            "schedule-a.pdf": lambda p: opening_schedule_pdf_10(
                p, number="A-16", project="11111", marks=("H1", "H2")
            ),
            "schedule-b.pdf": lambda p: opening_schedule_pdf_10(
                p, number="A-17", project="22222", marks=("H3", "H4")
            ),
            "plan-a.pdf": lambda p: opening_plan_pdf(
                p, number="A-01", project="11111", marks=("H3",)
            ),
        },
    )
    detect_10(db, cfg, run)
    rows = findings_10(db, run)
    assert len(rows) == 1
    comparison = _json(rows[0]["comparison_json"])
    assert comparison["mark"] == "H3"
    assert comparison["schedule_drawing_identifier"] == "A-16"
    assert comparison["schedule_project_number"] == "11111"
    assert comparison["occurrence_project_number"] == "11111"


def build_coverage_summary_compat(db, run_id: str, key: str) -> dict:
    from bim_engine.analysis_coverage import build_coverage_summary

    summary = build_coverage_summary(db, run_id)
    return json.loads(json.dumps(getattr(summary, key), ensure_ascii=False))


# ---------------------------------------------------------------------------
# Real architectural corpus (opt-in)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(
    not os.environ.get("BIM_REAL_CR11_ROOT"),
    reason="set BIM_REAL_CR11_ROOT to the authorized USK23070155 folder",
)
def test_real_architectural_opening_properties():
    """Read-only proof against a disposable copy of the real collection.

    The test intentionally opens an existing run's database only; it does not
    mutate installed data. It expects the CR11 result recorded in
    ``CONSTRUCTION_REVIEW_11_REAL_WORLD_EVALUATION.md``.
    """

    root = Path(os.environ["BIM_REAL_CR11_ROOT"])
    db_path = root / "bim_review.sqlite3"
    if not db_path.exists():
        pytest.skip("disposable indexed database not present")
    from bim_engine.storage import Database

    db = Database(db_path)
    run_id = db.conn.execute(
        "SELECT run_id FROM runs ORDER BY rowid DESC LIMIT 1"
    ).fetchone()["run_id"]
    cov = build_coverage_summary_compat(db, run_id, "opening_property_coverage")
    db.close()
    assert cov["version"] == "1.0.1"
    # The real run's raw observation pairs were 10; after one page is treated as
    # one view, two independent cross-page type/property claims remain.
    assert cov["completed_checks"] == 2
    assert cov["distinct_claims"] == 2
    assert cov["inconsistent"] == 0
    assert cov["incompatible_basis_claims"] == 4
    assert cov["incompatible_basis_pairs"] >= 4
