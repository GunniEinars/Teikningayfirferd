"""Adaptive Engine-1 — evidence classification, selection and plan persistence."""

from __future__ import annotations

import json

from bim_engine.adaptive_analysis import (
    ADAPTIVE_PLAN_EVENT_KIND,
    CHECK_BY_ID,
    DECISION_NOT_APPLICABLE,
    DECISION_SELECTED,
    DECISION_UNSUPPORTED,
    STRATEGY_MIXED,
    STRATEGY_NATIVE_DOCUMENTARY,
    STRATEGY_NATIVE_GEOMETRY,
    build_adaptive_plan,
    latest_adaptive_plan,
    plan_limitations_for_contract,
)
from bim_engine.detection import DetectionController
from bim_engine.review_contract import build_review_contract
from tests._pdf_fixture import drawing_pdf, run_pdf_run
from tests.test_duplicate_dimension import _sheet


def test_plan_classifies_the_actual_page_evidence(tmp_path):
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "native.pdf": lambda p: _sheet(
                p, number="AE1-PLAN-01", values=("2000", "2000"), second_y=30.0
            )
        },
    )
    try:
        plan = build_adaptive_plan(db, run_id, engine_version="test")
        page = next(p for p in plan.pages if p.page_uid == mapping["native.pdf"])
        assert page.strategy in (
            STRATEGY_NATIVE_GEOMETRY,
            STRATEGY_MIXED,
            STRATEGY_NATIVE_DOCUMENTARY,
        )
        assert page.annotation_supported >= 2
        assert page.drawing_identifier == "AE1-PLAN-01"
        assert page.checks["R-I1"] == DECISION_SELECTED
        assert page.checks["R-C1"] == DECISION_UNSUPPORTED
        assert page.checks["R-G1"] == DECISION_UNSUPPORTED
        # The unsupported checks remain explicit and are never silently dropped.
        assert CHECK_BY_ID["R-C1"]["implemented"] is False
        assert CHECK_BY_ID["R-G1"]["implemented"] is False
        assert (
            page.checks["v1_native_frame_comparison"]
            in (DECISION_NOT_APPLICABLE, "eligible")
        )
    finally:
        db.close()


def test_detection_persists_planned_and_completed_records(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "planned.pdf": lambda p: _sheet(
                p, number="AE1-PLAN-02", values=("2000", "2100"), second_y=30.0
            )
        },
    )
    try:
        DetectionController(db, cfg).detect(run_id)
        events = list(
            db.conn.execute(
                "SELECT detail FROM run_events WHERE run_id = ? AND kind = ? "
                "ORDER BY event_id",
                (run_id, ADAPTIVE_PLAN_EVENT_KIND),
            )
        )
        assert len(events) >= 2
        states = [json.loads(e["detail"])["state"] for e in events]
        assert states[0] == "planned"
        assert states[-1] == "outcome_recorded"
        latest = latest_adaptive_plan(db, run_id)
        assert latest is not None
        assert latest["outcome"]["duplicate_dimension"]["conflicting_groups"] == 1
    finally:
        db.close()


def test_review_contract_exposes_the_plan_and_its_limitations(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "contract.pdf": lambda p: _sheet(
                p, number="AE1-PLAN-03", values=("2000", "2100"), second_y=30.0
            )
        },
    )
    try:
        DetectionController(db, cfg).detect(run_id)
        contract = build_review_contract(db, run_id)
        adaptive = contract["adaptive_analysis"]
        assert adaptive["available"] is True
        assert adaptive["state"] == "outcome_recorded"
        assert adaptive["selection"]["pages_total"] == 1
        assert any(
            item["check_id"] == "R-I1" and item["selected"] == 1
            for item in adaptive["selection"]["checks"]
        )
        coverage = contract["analysis_coverage"]
        assert coverage["adaptive_analysis"]["available"] is True
        limitations = coverage.get("limitations") or []
        assert any("Aðlögunarstýring" in str(line) for line in limitations)
        assert any("R-C1/R-G1" in str(line) for line in limitations)
    finally:
        db.close()


def test_report_pdfs_are_produced_from_the_adaptive_contract(tmp_path):
    from bim_engine.report_pdf import (
        REPORT_KIND_DETAILED,
        REPORT_KIND_MANAGEMENT,
        ReportOptions,
        build_review_report_pdf,
        collect_report_data,
    )

    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "reports.pdf": lambda p: _sheet(
                p, number="AE1-PLAN-REPORT", values=("2000", "2100"), second_y=30.0
            )
        },
    )
    try:
        DetectionController(db, cfg).detect(run_id)
        for kind in (REPORT_KIND_MANAGEMENT, REPORT_KIND_DETAILED):
            options = ReportOptions(
                scope="all", include_evidence=False, report_kind=kind
            )
            # The report's limitation source must carry the adaptive disclosure.
            data = collect_report_data(db, run_id, options)
            coverage_limitations = (
                (data.get("analysis_coverage") or {}).get("limitations") or []
            )
            assert any(
                "Aðlögunarstýring" in str(line) or "R-C1/R-G1" in str(line)
                for line in coverage_limitations
            ), kind
            out = tmp_path / f"{kind}.pdf"
            result = build_review_report_pdf(
                db, run_id, options=options, output_path=out
            )
            assert out.exists() and out.stat().st_size > 0
            assert result.report_kind == kind
    finally:
        db.close()


def test_legacy_run_without_a_plan_is_reported_as_absent(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "legacy.pdf": lambda p: drawing_pdf(p, number="AE1-LEGACY-01"),
        },
    )
    try:
        db.conn.execute(
            "DELETE FROM run_events WHERE run_id = ? AND kind = ?",
            (run_id, ADAPTIVE_PLAN_EVENT_KIND),
        )
        db.conn.commit()
        contract = build_review_contract(db, run_id)
        assert contract["adaptive_analysis"]["available"] is False
        assert "no persisted adaptive plan" in contract["adaptive_analysis"]["reason"]
        assert any(
            "aðlögunarstýringin" in str(note) for note in contract["notes"]
        )
    finally:
        db.close()


def test_limitations_are_bounded_and_truthful():
    plan = {
        "selection": {
            "pages_total": 3,
            "strategies": {STRATEGY_MIXED: 2, STRATEGY_NATIVE_GEOMETRY: 1},
            "unsupported_checks": ["R-C1", "R-G1"],
        },
        "outcome": {
            "duplicate_dimension": {
                "corroborated_groups": 2,
                "conflicting_groups": 1,
                "pages_applicable": 2,
            }
        },
        "limitations": ["one explicit limitation"],
    }
    lines = plan_limitations_for_contract(plan)
    assert 1 <= len(lines) <= 6
    assert any("Aðlögunarstýring" in line for line in lines)
    assert any("staðfest samhljóða" in line for line in lines)
    assert any("one explicit limitation" in line for line in lines)
