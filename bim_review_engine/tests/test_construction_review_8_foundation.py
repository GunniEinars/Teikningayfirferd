"""CONSTRUCTION REVIEW-8 — production-path tests for R-J2 (foundation types).

Every positive fixture is a real synthetic PDF driven through the canonical
``extract -> index`` path. Negative fixtures change only the drawing evidence a
reviewer would see, so the refusal gates are exercised on the same production
evidence model.
"""

from __future__ import annotations

import json

from bim_engine.foundation_pads import (
    FOUNDATION_PAD_RULE_ID,
    FOUNDATION_PAD_VERSION,
    OUTCOME_CONSISTENT,
    OUTCOME_DIFFERENT,
    detect_foundation_pads,
)
from tests._construction_review_8_fixture import (
    build_run,
    contract_counts,
    detect,
    findings,
    foundation_plan_pdf,
    foundation_type_pdf,
)


def _pair_run(tmp_path, *, occurrence_mm: int = 2000, **plan_kwargs):
    return build_run(
        tmp_path,
        {
            "type-U7.pdf": lambda p: foundation_type_pdf(p, size_mm=2000),
            "plan-U7.pdf": lambda p: foundation_plan_pdf(
                p, size_mm=occurrence_mm, **plan_kwargs
            ),
        },
    )


def test_matching_plan_occurrence_is_a_completed_check(tmp_path):
    db, cfg, run_id, mapping = _pair_run(tmp_path)
    try:
        detect(db, cfg, run_id)
        result = detect_foundation_pads(db, run_id)
        assert result.version == FOUNDATION_PAD_VERSION
        assert len(result.types) == 1
        assert result.types[0].mark == "U7"
        assert len(result.occurrences) == 1
        assert abs(result.occurrences[0].width_mm - result.types[0].width_mm) < 1.0
        assert result.completed_checks == 1
        assert result.comparisons[0].outcome == OUTCOME_CONSISTENT
        assert findings(db, run_id) == []
        assert result.refused == {}
    finally:
        db.close()


def test_different_occurrence_reaches_the_check_and_becomes_an_inquiry(tmp_path):
    db, cfg, run_id, mapping = _pair_run(tmp_path, occurrence_mm=1800)
    try:
        detect(db, cfg, run_id)
        result = detect_foundation_pads(db, run_id)
        assert result.completed_checks == 1
        assert result.inconsistent == 1
        assert result.comparisons[0].outcome == OUTCOME_DIFFERENT
        assert abs(result.comparisons[0].difference_width_mm) >= 150.0

        rows = findings(db, run_id)
        assert len(rows) == 1
        row = rows[0]
        assert row["category"] == "foundation_type_consistency"
        assert row["severity"] == "inquiry"
        assert row["review_status"] == "unreviewed"
        payload = json.loads(row["comparison_json"])
        assert payload["mark"] == "U7"
        assert abs(payload["type_mm"][0] - 2000.0) < 1.0
        assert abs(payload["type_mm"][1] - 2000.0) < 1.0
        assert abs(payload["occurrence_mm"][0] - 1800.0) < 1.0
        assert payload["physical_instance_identity"] is False
        assert payload["printed_value_used_for_identity"] is False
        assert payload["authority"] == "advisory_type_level_foundation_drawing_coordination"
        assert "rannsóknar" in row["detail_is"].lower() or "ábending" in row["detail_is"].lower()
    finally:
        db.close()


def test_ambiguous_competing_footprint_is_refused(tmp_path):
    db, cfg, run_id, _mapping = _pair_run(tmp_path, ambiguous_pad=True)
    try:
        detect(db, cfg, run_id)
        result = detect_foundation_pads(db, run_id)
        assert result.occurrences == ()
        assert result.refused.get("competing_pad_footprints") == 1
        assert findings(db, run_id) == []
    finally:
        db.close()


def test_mark_inside_the_footprint_is_refused(tmp_path):
    db, cfg, run_id, _mapping = _pair_run(tmp_path, mark_inside=True)
    try:
        detect(db, cfg, run_id)
        result = detect_foundation_pads(db, run_id)
        assert result.occurrences == ()
        assert result.refused.get("mark_inside_footprint") == 1
        assert findings(db, run_id) == []
    finally:
        db.close()


def test_non_pad_type_is_refused(tmp_path):
    db, cfg, run_id, _mapping = build_run(
        tmp_path,
        {
            "type-strip.pdf": lambda p: foundation_type_pdf(
                p, size_mm=8000, height_mm=1300
            ),
            "plan-strip.pdf": lambda p: foundation_plan_pdf(p, size_mm=8000),
        },
    )
    try:
        detect(db, cfg, run_id)
        result = detect_foundation_pads(db, run_id)
        assert result.types == ()
        assert result.occurrences == ()
        assert result.refused.get("type_footprint_not_pad_shaped", 0) >= 1
        assert findings(db, run_id) == []
    finally:
        db.close()


def test_project_mismatch_is_refused(tmp_path):
    db, cfg, run_id, _mapping = _pair_run(tmp_path, project="99999")
    try:
        detect(db, cfg, run_id)
        result = detect_foundation_pads(db, run_id)
        assert result.types
        assert result.occurrences == ()
        # The plan page is in a project with no admitted U7 type definition;
        # that is a safe refusal, not a cross-project comparison.
        assert result.refused.get("no_admitted_type_definition") == 1
        assert findings(db, run_id) == []
    finally:
        db.close()


def test_no_type_definition_is_not_applicable(tmp_path):
    db, cfg, run_id, _mapping = build_run(
        tmp_path, {"plan-only.pdf": lambda p: foundation_plan_pdf(p, size_mm=2000)}
    )
    try:
        detect(db, cfg, run_id)
        result = detect_foundation_pads(db, run_id)
        assert result.types == ()
        assert result.occurrences == ()
        assert result.completed_checks == 0
        coverage = contract_counts(db, run_id)
        assert coverage["status"] == "not_applicable"
        assert coverage["completed_checks"] == 0
    finally:
        db.close()


def test_repeat_detection_does_not_duplicate_the_finding(tmp_path):
    db, cfg, run_id, _mapping = _pair_run(tmp_path, occurrence_mm=1800)
    try:
        detect(db, cfg, run_id)
        first = findings(db, run_id)
        assert len(first) == 1
        detect(db, cfg, run_id)
        second = findings(db, run_id)
        assert len(second) == 1
        assert second[0]["finding_id"] == first[0]["finding_id"]
    finally:
        db.close()


def test_rule_metadata_is_registered():
    from bim_engine.rules import ALL_RULES, RULES_BY_ID

    assert FOUNDATION_PAD_RULE_ID == "R-J2"
    assert FOUNDATION_PAD_RULE_ID in RULES_BY_ID
    assert any(rule.rule_id == FOUNDATION_PAD_RULE_ID for rule in ALL_RULES)
    rule = RULES_BY_ID[FOUNDATION_PAD_RULE_ID]
    assert rule.category == "foundation_type_consistency"
    assert rule.default_severity == "inquiry"
    assert rule.rule_version == FOUNDATION_PAD_VERSION


def test_adaptive_plan_selects_foundation_pages(tmp_path):
    from bim_engine.adaptive_analysis import latest_adaptive_plan

    db, cfg, run_id, mapping = _pair_run(tmp_path)
    try:
        detect(db, cfg, run_id)
        plan = latest_adaptive_plan(db, run_id)
        assert plan is not None
        type_page = next(
            p for p in plan["pages"] if p["page_uid"] == mapping["type-U7.pdf"]
        )
        plan_page = next(
            p for p in plan["pages"] if p["page_uid"] == mapping["plan-U7.pdf"]
        )
        assert type_page["checks"][FOUNDATION_PAD_RULE_ID] == "selected"
        assert plan_page["checks"][FOUNDATION_PAD_RULE_ID] == "selected"
        assert plan["selection"]["pages_selected_for_foundation_check"] >= 2
    finally:
        db.close()


def test_coverage_and_contract_expose_the_completed_check(tmp_path):
    from bim_engine.analysis_coverage import build_coverage_summary
    from bim_engine.review_contract import CONTRACT_VERSION, build_review_contract

    db, cfg, run_id, _mapping = _pair_run(tmp_path)
    try:
        detect(db, cfg, run_id)
        coverage = build_coverage_summary(db, run_id)
        foundation = coverage.foundation_pad_coverage
        assert foundation["type_definitions"] == 1
        assert foundation["occurrences"] == 1
        assert foundation["completed_checks"] == 1
        assert foundation["consistent"] == 1
        assert foundation["inconsistent"] == 0
        assert foundation["status"] == "completed"
        assert foundation["authority"] == "advisory_type_level_foundation_drawing_coordination"

        contract = build_review_contract(db, run_id)
        assert contract["contract_version"] == CONTRACT_VERSION
        assert (
            contract["analysis_coverage"]["foundation_pad_coverage"]["completed_checks"]
            == 1
        )
    finally:
        db.close()


def test_assistant_reports_foundation_checks(tmp_path):
    from bim_engine import review_assistant as ra
    from bim_engine.review_contract import build_review_contract

    db, cfg, run_id, _mapping = _pair_run(tmp_path)
    try:
        detect(db, cfg, run_id)
        contract = build_review_contract(db, run_id)
        answer = ra.answer_question(
            contract, "Hvað fannst í yfirferðinni?", project_id="prj-test"
        )
        assert answer["status"] == "answered"
        assert "Undirstöðugerð á grunnmynd" in answer["answer_is"]
        assert answer["facts"]["coverage"]["foundation_pad"]["completed_checks"] == 1
    finally:
        db.close()


def test_result_payload_is_json_serializable(tmp_path):
    db, _cfg, run_id, _mapping = _pair_run(tmp_path, occurrence_mm=1800)
    try:
        result = detect_foundation_pads(db, run_id)
        payload = result.to_dict()
        json.dumps(payload, ensure_ascii=False)
        assert payload["completed_checks"] == 1
        assert payload["inconsistent"] == 1
        assert payload["comparisons"][0]["printed_value_used_for_identity"] is False
    finally:
        db.close()

def test_rotated_foundation_sheets_are_refused_without_a_false_claim(tmp_path):
    # A rotated page is currently not admitted as a named plan view by the
    # existing view-heading layer. R-J2 must fail closed: no type definition, no
    # occurrence, no finding. This is a documented limitation, not a silent
    # reinterpretation of rotated coordinates.
    db, cfg, run_id, _mapping = build_run(
        tmp_path,
        {
            "type-rot.pdf": lambda p: foundation_type_pdf(p, size_mm=2000, rotate=90),
            "plan-rot.pdf": lambda p: foundation_plan_pdf(
                p, size_mm=2000, rotate=90
            ),
        },
    )
    try:
        detect(db, cfg, run_id)
        result = detect_foundation_pads(db, run_id)
        assert result.types == ()
        assert result.occurrences == ()
        assert result.completed_checks == 0
        assert findings(db, run_id) == []
    finally:
        db.close()


def test_ambiguous_type_definitions_are_refused(tmp_path):
    db, cfg, run_id, _mapping = build_run(
        tmp_path,
        {
            "type-a.pdf": lambda p: foundation_type_pdf(
                p, size_mm=2000, number="S1-006"
            ),
            "type-b.pdf": lambda p: foundation_type_pdf(
                p, size_mm=1800, number="S1-007"
            ),
            "plan.pdf": lambda p: foundation_plan_pdf(p, size_mm=2000),
        },
    )
    try:
        detect(db, cfg, run_id)
        result = detect_foundation_pads(db, run_id)
        assert result.types == ()
        assert result.occurrences == ()
        assert result.refused.get("ambiguous_type_definition", 0) >= 1
        assert findings(db, run_id) == []
    finally:
        db.close()


def test_wrong_printed_type_dimension_is_not_admitted(tmp_path):
    db, cfg, run_id, _mapping = build_run(
        tmp_path,
        {
            "type-wrong.pdf": lambda p: foundation_type_pdf(
                p, size_mm=2000, printed_override=1000
            ),
            "plan.pdf": lambda p: foundation_plan_pdf(p, size_mm=2000),
        },
    )
    try:
        detect(db, cfg, run_id)
        result = detect_foundation_pads(db, run_id)
        assert result.types == ()
        assert result.completed_checks == 0
        assert result.refused
        assert findings(db, run_id) == []
    finally:
        db.close()


def test_one_mismatch_among_two_occurrences_is_one_finding(tmp_path):
    db, cfg, run_id, _mapping = build_run(
        tmp_path,
        {
            "type.pdf": lambda p: foundation_type_pdf(p, size_mm=2000),
            "plan-good.pdf": lambda p: foundation_plan_pdf(
                p, size_mm=2000, number="B41"
            ),
            "plan-bad.pdf": lambda p: foundation_plan_pdf(
                p, size_mm=1800, number="B42"
            ),
        },
    )
    try:
        detect(db, cfg, run_id)
        result = detect_foundation_pads(db, run_id)
        assert result.completed_checks == 2
        assert result.consistent == 1
        assert result.inconsistent == 1
        rows = findings(db, run_id)
        assert len(rows) == 1
        payload = json.loads(rows[0]["comparison_json"])
        assert payload["occurrence_page_uid"]
    finally:
        db.close()

def test_same_mark_in_two_projects_is_not_merged(tmp_path):
    db, cfg, run_id, _mapping = build_run(
        tmp_path,
        {
            "type-a.pdf": lambda p: foundation_type_pdf(
                p, size_mm=2000, project="21031", number="S1-006"
            ),
            "type-b.pdf": lambda p: foundation_type_pdf(
                p, size_mm=1800, project="99999", number="S1-007"
            ),
            "plan-a.pdf": lambda p: foundation_plan_pdf(
                p, size_mm=2000, project="21031", number="B41"
            ),
            "plan-b.pdf": lambda p: foundation_plan_pdf(
                p, size_mm=1800, project="99999", number="B42"
            ),
        },
    )
    try:
        detect(db, cfg, run_id)
        result = detect_foundation_pads(db, run_id)
        assert len(result.types) == 2
        assert result.completed_checks == 2
        assert result.consistent == 2
        assert result.inconsistent == 0
        assert findings(db, run_id) == []
    finally:
        db.close()

def test_review_contract_and_detailed_report_include_the_finding(tmp_path):
    import fitz
    from bim_engine.report_pdf import ReportOptions, build_review_report_pdf
    from bim_engine.review_contract import build_review_contract

    db, cfg, run_id, _mapping = _pair_run(tmp_path, occurrence_mm=1800)
    try:
        detect(db, cfg, run_id)
        contract = build_review_contract(db, run_id)
        rows = [
            item
            for item in contract["findings"]
            if item.get("category") == "foundation_type_consistency"
        ]
        assert len(rows) == 1
        row = rows[0]
        assert row["severity"] == "inquiry"
        assert row["review_status"] == "unreviewed"
        assert "U7" in row["summary_is"]
        assert "1800" in row["summary_is"]
        assert "2000" in row["summary_is"]
        evidence = row["evidence"]
        assert len(evidence["source_locations"]) >= 2
        assert len(evidence["target_locations"]) >= 3
        assert len(evidence["linked_drawings"]) == 2
        source_rects = [
            item["location"]["rect"]
            for item in evidence["source_locations"]
            if item.get("location", {}).get("rect")
        ]
        target_rects = [
            item["location"]["rect"]
            for item in evidence["target_locations"]
            if item.get("location", {}).get("rect")
        ]
        assert source_rects
        assert target_rects

        out = tmp_path / "detailed.pdf"
        result = build_review_report_pdf(
            db,
            run_id,
            options=ReportOptions(
                scope="all",
                include_evidence=False,
                report_kind="detailed",
                project_name="CR8",
            ),
            output_path=out,
        )
        assert result.to_dict()["report_version"] == "1.5.36"
        doc = fitz.open(out)
        text = "\n".join(page.get_text() for page in doc)
        doc.close()
        assert "Undirstaða" in text
        assert "1800" in text and "2000" in text
    finally:
        db.close()



