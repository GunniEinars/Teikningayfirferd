"""CONSTRUCTION REVIEW-10 — R-J3 door/window type schedule coverage.

All fixtures are real PyMuPDF drawings driven through the production
``extract -> index -> detect`` path. Assertions read the persisted SQLite state,
not hand-written rows. The real-corpus test is opt-in via ``BIM_REAL_CR10_ROOT``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests._construction_review_10_fixture import (
    build_run,
    coverage,
    detect,
    findings,
    opening_plan_pdf,
    opening_schedule_pdf,
    plumbing_legend_pdf,
)

R_J3 = "R-J3"


def _run(tmp_path: Path, pdfs):
    return build_run(tmp_path, pdfs)


# ---------------------------------------------------------------------------
# Correct correspondence, equal/defined properties
# ---------------------------------------------------------------------------


def test_all_defined_marks_complete_cleanly(tmp_path):
    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "plan.pdf": lambda p: opening_plan_pdf(p, marks=("G1", "H1", "H2")),
        },
    )
    outcome = detect(db, cfg, run)
    assert outcome.rules_run == 1
    assert findings(db, run) == []
    cov = coverage(db, run)
    assert cov["status"] == "completed"
    assert cov["schedule_pages"] == 1
    assert cov["types_defined"] == 4
    assert cov["completed_checks"] == 3
    assert cov["consistent"] == 3
    assert cov["inconsistent"] == 0


def test_equal_values_are_never_used_for_identity(tmp_path):
    """The checked correspondence is the printed mark, not any measured value."""

    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p, marks=("H1", "H2")),
            "plan.pdf": lambda p: opening_plan_pdf(p, marks=("H1", "H2")),
        },
    )
    detect(db, cfg, run)
    assert findings(db, run) == []
    cov = coverage(db, run)
    assert cov["completed_checks"] == 2


# ---------------------------------------------------------------------------
# Correct correspondence, different/undefined property
# ---------------------------------------------------------------------------


def test_undefined_mark_creates_one_grouped_inquiry(tmp_path):
    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "plan-a.pdf": lambda p: opening_plan_pdf(
                p, number="A-01", marks=("G1", "H1", "H2", "H3")
            ),
            "plan-b.pdf": lambda p: opening_plan_pdf(
                p, number="A-02", marks=("G1", "H1", "H2", "H3")
            ),
        },
    )
    outcome = detect(db, cfg, run)
    assert outcome.findings_created == 2
    rows = findings(db, run)
    assert len(rows) == 2
    for row in rows:
        assert row["category"] == "opening_schedule_consistency"
        assert row["severity"] == "inquiry"
        assert row["review_status"] == "unreviewed"
        comparison = json.loads(row["comparison_json"])
        assert comparison["mark"] == "H3"
        assert comparison["drawing_series"] == "A"
        assert comparison["physical_instance_identity"] is False
        assert comparison["printed_value_used_for_identity"] is False
        assert comparison["schedule_drawing_identifier"] == "A-16"
        assert "H3" in row["target_identifiers_json"]
    # Both occurrences share one deterministic group key.
    assert len({row["group_key"] for row in rows}) == 1
    cov = coverage(db, run)
    assert cov["inconsistent"] == 2
    assert cov["consistent"] == 6


def test_occurrences_of_one_issue_group_together(tmp_path):
    from bim_engine.bulk_review import build_document_roles, build_issue_groups

    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "plan-a.pdf": lambda p: opening_plan_pdf(
                p, number="A-01", marks=("G1", "H1", "H2", "H3")
            ),
            "plan-b.pdf": lambda p: opening_plan_pdf(
                p, number="A-02", marks=("G1", "H1", "H2", "H3")
            ),
        },
    )
    detect(db, cfg, run)
    rows = db.conn.execute(
        "SELECT finding_id, rule_id, category, severity, review_status, "
        "group_key, comparison_json, source_identifier, target_identifiers_json, "
        "title_is, summary_is FROM findings WHERE run_id = ? AND rule_id = ?",
        (run, R_J3),
    ).fetchall()
    payload = [dict(row) for row in rows]
    roles = build_document_roles(db, run)
    projection = build_issue_groups(db, run, payload, document_roles=roles)
    assert projection["summary"]["distinct_issues"] == 1
    assert projection["summary"]["occurrences"] == 2
    group = projection["groups"][0]
    assert group["category"] == "opening_schedule_consistency"
    assert group["issue_class"] == "documentary"
    assert len(group["member_finding_ids"]) == 2


# ---------------------------------------------------------------------------
# Incorrect correspondence / same code in another discipline
# ---------------------------------------------------------------------------


def test_plumbing_legend_is_never_a_schedule_or_a_finding(tmp_path):
    """A real plumbing legend reuses G1..G5; none may become window types."""

    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p, marks=("G1", "G2")),
            "plumbing.pdf": lambda p: plumbing_legend_pdf(
                p, marks=("G1", "G2", "G3", "G4", "G5")
            ),
        },
    )
    detect(db, cfg, run)
    assert findings(db, run) == []
    cov = coverage(db, run)
    assert cov["excluded_pages"] >= 1
    assert (
        cov["refused_candidates"].get("page_is_not_an_architectural_view", 0) >= 1
    )


def test_family_without_a_schedule_is_not_a_finding(tmp_path):
    """A project with only a window schedule does not flag its doors."""

    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p, marks=("G1", "G2")),
            "plan.pdf": lambda p: opening_plan_pdf(p, marks=("G1", "H1")),
        },
    )
    detect(db, cfg, run)
    assert findings(db, run) == []
    cov = coverage(db, run)
    assert cov["excluded_pages"] >= 1 or (
        cov["refused_candidates"].get(
            "opening_type_family_not_scheduled", 0
        )
        >= 1
    )


def test_other_series_cannot_borrow_the_schedule(tmp_path):
    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p, number="A-16"),
            "plan.pdf": lambda p: opening_plan_pdf(
                p, number="B-01", marks=("H9",)
            ),
        },
    )
    detect(db, cfg, run)
    assert findings(db, run) == []


# ---------------------------------------------------------------------------
# Missing / ambiguous evidence
# ---------------------------------------------------------------------------


def test_schedule_requires_at_least_two_type_marks(tmp_path):
    db, cfg, run, _ = _run(
        tmp_path,
        {
            # A single-window detail title is not a schedule.
            "detail.pdf": lambda p: opening_schedule_pdf(p, marks=("G1",)),
            "plan.pdf": lambda p: opening_plan_pdf(p, marks=("G1", "H3")),
        },
    )
    detect(db, cfg, run)
    assert findings(db, run) == []
    cov = coverage(db, run)
    assert cov["status"] in {"not_applicable", "partial"}
    assert cov["refused_candidates"].get(
        "schedule_title_without_type_marks", 0
    ) >= 1


def test_schedule_without_printed_number_is_refused(tmp_path):
    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: _schedule_without_number(p),
            "plan.pdf": lambda p: opening_plan_pdf(p, marks=("G1", "H3")),
        },
    )
    detect(db, cfg, run)
    assert findings(db, run) == []
    cov = coverage(db, run)
    assert (
        cov["refused_candidates"].get(
            "schedule_without_printed_drawing_identifier", 0
        )
        >= 1
        or cov["status"] in {"not_applicable", "partial"}
    )


def _schedule_without_number(path: Path) -> None:
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=1191.0, height=842.0)
    page.insert_text((60.0, 80.0), "HURDA OG GLUGGATEIKNING", fontsize=12.0)
    page.insert_text((120.0, 160.0), "G1", fontsize=11.0)
    page.insert_text((210.0, 160.0), "G2", fontsize=11.0)
    page.insert_text((300.0, 160.0), "H1", fontsize=11.0)
    # No title-block drawing number at all.
    doc.save(str(path))
    doc.close()


def test_mixed_projects_with_the_same_series_do_not_cross_associate(tmp_path):
    """A printed project number prevents one project's schedule leaking to another."""

    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule-a.pdf": lambda p: opening_schedule_pdf(
                p, number="A-16", project="11111", marks=("H1", "H2")
            ),
            "schedule-b.pdf": lambda p: opening_schedule_pdf(
                p, number="A-16", project="22222", marks=("H1", "H2")
            ),
            # Project 11111 plan: H1 is defined.
            "plan-a.pdf": lambda p: opening_plan_pdf(
                p, number="A-01", project="11111", marks=("H1",)
            ),
            # Project 33333 plan: no schedule for this printed project.
            "plan-c.pdf": lambda p: opening_plan_pdf(
                p, number="A-02", project="33333", marks=("H1",)
            ),
        },
    )
    detect(db, cfg, run)
    cov = coverage(db, run)
    # The 33333 plan is refused, never checked against 11111/22222.
    assert cov["refused_candidates"].get("different_printed_project", 0) >= 1
    assert cov["inconsistent"] == 0
    assert findings(db, run) == []


# ---------------------------------------------------------------------------
# Repeatability / idempotence
# ---------------------------------------------------------------------------


def test_repeat_detection_does_not_duplicate(tmp_path):
    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "plan.pdf": lambda p: opening_plan_pdf(
                p, marks=("G1", "H1", "H2", "H3")
            ),
        },
    )
    detect(db, cfg, run)
    assert len(findings(db, run)) == 1
    detect(db, cfg, run)
    assert len(findings(db, run)) == 1


# ---------------------------------------------------------------------------
# Contract / projection
# ---------------------------------------------------------------------------


def test_review_contract_exposes_opening_schedule_coverage(tmp_path):
    from bim_engine.review_contract import build_review_contract

    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "plan.pdf": lambda p: opening_plan_pdf(p, marks=("G1", "H1", "H2")),
        },
    )
    detect(db, cfg, run)
    contract = build_review_contract(db, run)
    cov = contract["analysis_coverage"]["opening_schedule_coverage"]
    assert cov["version"] == "1.0.1"
    assert cov["completed_checks"] == 3
    assert cov["inconsistent"] == 0
    assert cov["authority"] == (
        "type_level_documentary_correspondence_not_physical_instance"
    )


def test_assistant_reports_opening_schedule_coverage(tmp_path):
    from bim_engine import review_assistant as ra
    from bim_engine.review_contract import build_review_contract

    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "plan.pdf": lambda p: opening_plan_pdf(
                p, marks=("G1", "H1", "H2", "H3")
            ),
        },
    )
    detect(db, cfg, run)
    contract = build_review_contract(db, run)
    answer = ra.answer_question(
        contract, "Hvað fannst í yfirferðinni?", project_id="prj-test"
    )
    assert answer["status"] in {"answered", "ok"}
    assert "Hurða- og gluggategundir" in answer["answer_is"]
    assert "prentuð opnunartákn" in answer["answer_is"]
    assert "3 eru skráð" in answer["answer_is"]
    facts = answer["facts"]["coverage"]["opening_schedule"]
    assert facts["completed_checks"] == 4
    assert facts["inconsistent"] == 1
    assert facts["types_defined"] == 4


def test_both_reports_state_opening_schedule_coverage(tmp_path):
    import fitz

    from bim_engine.report_pdf import ReportOptions, build_review_report_pdf

    db, cfg, run, _ = _run(
        tmp_path,
        {
            "schedule.pdf": lambda p: opening_schedule_pdf(p),
            "plan.pdf": lambda p: opening_plan_pdf(
                p, marks=("G1", "H1", "H2", "H3")
            ),
        },
    )
    detect(db, cfg, run)
    for kind in ("management", "detailed"):
        out = tmp_path / f"{kind}.pdf"
        build_review_report_pdf(
            db,
            run,
            options=ReportOptions(
                scope="all",
                include_evidence=False,
                report_kind=kind,
                project_name="CR10",
            ),
            output_path=out,
        )
        doc = fitz.open(out)
        text = "\n".join(page.get_text() for page in doc)
        doc.close()
        assert "Hurða- og gluggategundir" in text
        assert "opnunartákn" in text


# ---------------------------------------------------------------------------
# Optional real-corpus proof (not a synthetic substitute)
# ---------------------------------------------------------------------------


_REAL_ROOT = os.environ.get("BIM_REAL_CR10_ROOT")


@pytest.mark.skipif(
    not _REAL_ROOT,
    reason="BIM_REAL_CR10_ROOT is not configured (real authorized corpus)",
)
def test_real_corpus_schedule_coverage(tmp_path):
    """Real project USK23070155: one schedule, all uses defined, plumbing excluded."""

    import shutil

    source = Path(_REAL_ROOT)
    pdfs = sorted(source.glob("*.pdf"))
    assert pdfs, "BIM_REAL_CR10_ROOT contains no PDFs"
    src = tmp_path / "src"
    src.mkdir(parents=True, exist_ok=True)
    for item in pdfs:
        shutil.copy2(item, src / item.name)

    from bim_engine.config import Config
    from bim_engine.controller import ProcessingController
    from bim_engine.indexing import IndexingController
    from bim_engine.storage import Database

    cfg = Config(
        data_dir=tmp_path / "data",
        source_root=src,
        min_native_text_chars=20,
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    outcome = ProcessingController(db, cfg).start_run(src)
    IndexingController(db, cfg).index_run(outcome.run_id)
    detect(db, cfg, outcome.run_id)

    cov = coverage(db, outcome.run_id)
    assert cov["status"] == "completed"
    assert cov["schedule_pages"] >= 1
    assert cov["types_defined"] >= 7
    assert cov["completed_checks"] >= 10
    assert cov["inconsistent"] == 0
    # The plumbing legend reuses G1..G8; it must be excluded, not flagged.
    assert findings(db, outcome.run_id) == []
