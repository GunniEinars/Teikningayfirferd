"""CONSTRUCTION REVIEW-12 — R-J4 same-page independence regression.

The real CR11 run's 10 raw comparison pairs were 6 same-page 1:50/1:100
duplicates and 4 pairs representing 2 distinct cross-page claims. These tests
pin the corrected accounting: a page is never two independent views merely
because it prints two scales, and a claim is not duplicated in the projection.
"""

from __future__ import annotations

from tests._construction_review_12_fixture import (
    build_run,
    coverage,
    detect,
    findings,
    hole_pdf_two_scales,
    opening_schedule_pdf,
)
from tests._construction_review_11_fixture import hole_pdf

R_J4 = "R-J4"


def test_same_page_scale_cohorts_are_not_independent_views(tmp_path):
    db, cfg, run, _ = build_run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "north.pdf": lambda p: hole_pdf_two_scales(p, number="A-11"),
            "south.pdf": lambda p: hole_pdf(p, number="A-12"),
        },
    )
    detect(db, cfg, run)
    cov = coverage(db, run)
    assert findings(db, run) == []
    # One page cannot corroborate itself. Only the north/south cross-page
    # H1 width and height claims remain.
    assert cov["completed_checks"] == 2
    assert cov["distinct_claims"] == 2
    assert cov["consistent"] == 2
    assert cov["inconsistent"] == 0
    assert cov["collapsed_duplicates"] >= 2


def test_same_page_conflicting_readings_are_refused_not_compared(tmp_path):
    db, cfg, run, _ = build_run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "north.pdf": lambda p: hole_pdf_two_scales(
                p, number="A-11", second=(1120.0, 2120.0)
            ),
            "south.pdf": lambda p: hole_pdf(p, number="A-12"),
        },
    )
    detect(db, cfg, run)
    cov = coverage(db, run)
    # The 1:50 and 1:100 width readings disagree on one page. That page cannot
    # corroborate either width reading, so the width claim is refused. The
    # height readings agree and remain one independent cross-page comparison.
    assert cov["inconsistent"] == 0
    assert cov["completed_checks"] == 1
    assert cov["distinct_claims"] == 1
    assert cov["refused_counts"].get("same_page_disagreement", 0) >= 1
    assert findings(db, run) == []


def test_changed_cross_page_claim_is_one_finding_not_a_duplicate(tmp_path):
    db, cfg, run, _ = build_run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "north.pdf": lambda p: hole_pdf_two_scales(
                p, number="A-11", second=(1020.0, 2120.0)
            ),
            "south.pdf": lambda p: hole_pdf(
                p, number="A-12", types=(("H1", 1200.0, 2120.0),)
            ),
        },
    )
    detect(db, cfg, run)
    rows = findings(db, run)
    assert len(rows) == 1
    assert rows[0]["category"] == "opening_property_consistency"
    cov = coverage(db, run)
    assert cov["completed_checks"] == 2
    assert cov["inconsistent"] == 1
    assert cov["distinct_claims"] == 2


def test_unregistered_source_hash_refuses_before_reading(tmp_path):
    db, cfg, run, _ = build_run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "north.pdf": lambda p: hole_pdf_two_scales(p, number="A-11"),
            "south.pdf": lambda p: hole_pdf(p, number="A-12"),
        },
    )
    db.conn.execute(
        "UPDATE run_files SET sha256 = NULL WHERE run_id = ? AND rel_path = 'north.pdf'",
        (run,),
    )
    db.conn.commit()
    detect(db, cfg, run)
    cov = coverage(db, run)
    assert cov["refused_counts"].get("source_hash_unavailable", 0) >= 1
    assert cov["completed_checks"] == 0
    assert findings(db, run) == []
