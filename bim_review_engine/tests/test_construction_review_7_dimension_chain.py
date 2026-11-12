"""CONSTRUCTION REVIEW-7 — production-pipeline tests for R-J1.

The positive fixtures materialise real synthetic PDFs and drive them through the
canonical ``extract -> index`` path; the check therefore consumes the same
dimension evidence the engine actually persists. Adversarial fixtures either
change the real vector geometry or, for one narrow conflict case, alter the
persisted row after indexing so the refusal gate is exercised directly.
"""

from __future__ import annotations

import json

import fitz

from bim_engine.dimension_chain import (
    DIMENSION_CHAIN_RULE_ID,
    DIMENSION_CHAIN_VERSION,
    OUTCOME_CONSISTENT_EXACT,
    OUTCOME_CONSISTENT_ROUNDING,
    OUTCOME_DISAGREEMENT,
    REFUSAL_COMPETING_CHAIN,
    REFUSAL_NO_OVERALL,
    REFUSAL_SAME_EXTENT_CONFLICT,
    candidate_pages,
    detect_dimension_chains,
)
from tests._pdf_fixture import DEFAULT_UNIT_TEXT, run_pdf_run

W, H = 1191.0, 842.0
MM_PER_PT_1_10 = 25.4 / 72.0 * 10.0


def _insert(page, x: float, baseline: float, text: str, size: float = 10.0) -> None:
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size))


def _dimension(page, x0: float, x1: float, y: float, value: str) -> None:
    page.draw_line((x0, y), (x1, y), width=0.5)
    for boundary in (x0, x1):
        page.draw_line((boundary, y - 7.0), (boundary, y + 7.0), width=0.5)
    mid = (x0 + x1) / 2.0
    _insert(page, mid - 14.0, y - 4.0, value, 10.0)


def _title_block(page, number: str) -> None:
    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Tegund teikningar:", 8.0)
    _insert(page, tx, ty + 48.0, "Grunnteikning", 12.0)
    _insert(page, tx + 200.0, ty + 34.0, "Mailikvardi@A1:", 8.0)
    _insert(page, tx + 200.0, ty + 48.0, "1:10", 12.0)


def _chain_geometry(
    values: tuple[int, ...], *, overall: int, gap_pt: float = 0.0
) -> tuple[list[tuple[float, float]], tuple[float, float]]:
    x = 200.0
    xs = [x]
    for value in values:
        x += value / MM_PER_PT_1_10
        xs.append(x)
    segments = [
        (xs[index], xs[index + 1]) for index in range(len(values))
    ]
    overall_bounds = (xs[0], xs[-1] + gap_pt)
    return segments, overall_bounds


def _chain_sheet(
    path,
    *,
    number: str = "CR7-CHAIN-01",
    values: tuple[int, ...] = (300, 200, 300),
    overall: int = 800,
    gap_pt: float = 0.0,
    second_partition: tuple[int, ...] | None = None,
    rotation: int = 0,
) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 120.0, DEFAULT_UNIT_TEXT, 9.0)
    _insert(page, 60.0, 160.0, "1:10", 10.0)
    segments, overall_bounds = _chain_geometry(
        values, overall=overall, gap_pt=gap_pt
    )
    for x0, x1 in segments:
        _dimension(page, x0, x1, 300.0, str(int(round((x1 - x0) * MM_PER_PT_1_10))))
    # The printed segment values are the exact values requested, not the
    # measured point span (the fixture drawing is exact).
    for (x0, x1), value in zip(segments, values):
        # Overwrite the inserted midpoint text is not possible; the line helper
        # already printed the rounded span, which equals the requested value.
        assert abs((x1 - x0) * MM_PER_PT_1_10 - value) < 1e-6
    _dimension(
        page,
        overall_bounds[0],
        overall_bounds[1],
        330.0,
        str(overall),
    )
    if second_partition is not None:
        x = 200.0
        previous = x
        for value in second_partition:
            x += value / MM_PER_PT_1_10
            _dimension(page, previous, x, 360.0, str(value))
            previous = x
    _title_block(page, number)
    if rotation:
        page.set_rotation(rotation)
    doc.save(str(path))
    doc.close()


def _detect(db, cfg, run_id):
    from bim_engine.detection import DetectionController

    return DetectionController(db, cfg).detect(
        run_id, rule_ids=[DIMENSION_CHAIN_RULE_ID]
    )


def _findings(db, run_id):
    return list(
        db.conn.execute(
            "SELECT finding_id, category, severity, review_status, summary_is, detail_is, "
            "comparison_json FROM findings WHERE run_id = ? AND category = ?",
            (run_id, "dimension_chain_integrity"),
        )
    )


# ---------------------------------------------------------------------------
# Positive production-path checks
# ---------------------------------------------------------------------------


def test_exact_chain_is_qualified_and_clean(tmp_path):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"chain.pdf": _chain_sheet}
    )
    try:
        result = detect_dimension_chains(db, run_id)
        assert result.qualified_chains == 1
        assert result.consistent_exact == 1
        assert result.arithmetic_disagreements == 0
        chain = result.chains[0]
        assert chain.outcome == OUTCOME_CONSISTENT_EXACT
        assert [segment.printed_value for segment in chain.segments] == [300.0, 200.0, 300.0]
        assert chain.total_value == 800.0
        assert chain.overall_value == 800.0
        assert chain.difference_mm == 0.0
        assert mapping["chain.pdf"] in candidate_pages(db, run_id)

        outcome = _detect(db, cfg, run_id)
        assert outcome.complete is True
        assert _findings(db, run_id) == []
    finally:
        db.close()


def test_rounding_difference_is_consistent_not_a_finding(tmp_path):
    # 300 + 200 + 300 = 800; 801 is a 1 mm rounding-scale difference inside the
    # integer-millimetre allowance and must not be reported as an error.
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {"rounding.pdf": lambda p: _chain_sheet(p, overall=801)},
    )
    try:
        result = detect_dimension_chains(db, run_id)
        assert result.qualified_chains == 1
        assert result.consistent_within_rounding == 1
        assert result.arithmetic_disagreements == 0
        assert result.chains[0].outcome == OUTCOME_CONSISTENT_ROUNDING
        _detect(db, cfg, run_id)
        assert _findings(db, run_id) == []
    finally:
        db.close()


def test_different_overall_value_reaches_the_check_and_becomes_an_inquiry(tmp_path):
    # The overall dimension is drawn over the exact 800 mm union but printed
    # 810; the 1.25 % scale error is inside the engine's 2 % dimension
    # qualification, so the different value is NOT discarded during admission.
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {"mismatch.pdf": lambda p: _chain_sheet(p, overall=810)},
    )
    try:
        result = detect_dimension_chains(db, run_id)
        assert result.qualified_chains == 1
        assert result.arithmetic_disagreements == 1
        chain = result.chains[0]
        assert chain.outcome == OUTCOME_DISAGREEMENT
        assert chain.total_value == 800.0
        assert chain.overall_value == 810.0
        assert chain.difference_mm == -10.0
        assert chain.rounding_allowance_mm == 2.0

        outcome = _detect(db, cfg, run_id)
        assert outcome.complete is True
        rows = _findings(db, run_id)
        assert len(rows) == 1
        row = rows[0]
        assert row["severity"] == "inquiry"
        assert row["review_status"] == "unreviewed"
        payload = json.loads(row["comparison_json"])
        assert payload["basis"].startswith("same_page_same_view")
        assert payload["printed_value_used_for_chain_identity"] is False
        assert payload["geometry_established_independently_of_values"] is True
        assert payload["sum_mm"] == 800.0
        assert payload["overall_mm"] == 810.0
        assert payload["difference_mm"] == -10.0
        assert mapping["mismatch.pdf"]
    finally:
        db.close()


def test_repeat_detection_does_not_duplicate_the_finding(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {"repeat.pdf": lambda p: _chain_sheet(p, overall=810)},
    )
    try:
        _detect(db, cfg, run_id)
        first = _findings(db, run_id)
        assert len(first) == 1
        _detect(db, cfg, run_id)
        second = _findings(db, run_id)
        assert len(second) == 1
        assert second[0]["finding_id"] == first[0]["finding_id"]
    finally:
        db.close()


# ---------------------------------------------------------------------------


def test_geometric_gap_is_refused_not_reported_as_a_difference(tmp_path):
    # The overall dimension starts at the chain start but extends 3 mm beyond
    # the chain end (0.85 pt at 1:10). It is scale-consistent at 0.375 %, so a
    # loose endpoint tolerance would call it a clean/consistent chain. The
    # strict geometric coverage rule must refuse it instead.
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {"gap.pdf": lambda p: _chain_sheet(p, overall=800, gap_pt=3.0 / MM_PER_PT_1_10)},
    )
    try:
        result = detect_dimension_chains(db, run_id)
        assert result.qualified_chains == 0
        assert result.refused.get(REFUSAL_NO_OVERALL) == 1
        assert result.arithmetic_disagreements == 0
        _detect(db, cfg, run_id)
        assert _findings(db, run_id) == []
    finally:
        db.close()


def test_equal_values_on_unrelated_extents_are_not_a_chain(tmp_path):
    # Two identical 800 mm dimensions at different places on the page: equal
    # values alone never establish a chain or an overall relationship.
    def sheet(path):
        doc = fitz.open()
        page = doc.new_page(width=W, height=H)
        _insert(page, 60.0, 120.0, DEFAULT_UNIT_TEXT, 9.0)
        _insert(page, 60.0, 160.0, "1:10", 10.0)
        span = 800.0 / MM_PER_PT_1_10
        _dimension(page, 200.0, 200.0 + span, 300.0, "800")
        _dimension(page, 600.0, 600.0 + span, 500.0, "800")
        _title_block(page, "CR7-UNRELATED-01")
        doc.save(str(path))
        doc.close()

    db, cfg, run_id, _mapping = run_pdf_run(tmp_path, {"unrelated.pdf": sheet})
    try:
        result = detect_dimension_chains(db, run_id)
        assert result.qualified_chains == 0
        assert result.candidates_examined == 0
        assert result.eligible_readings == 2
        # Equal printed values alone never create a chain or an overall.
        _detect(db, cfg, run_id)
        assert _findings(db, run_id) == []
    finally:
        db.close()


def test_competing_chain_partitions_are_refused(tmp_path):
    # The same 800 mm extent carries two different subdivisions. A different
    # sum can only be reported when exactly one chain partition is qualified.
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "competing.pdf": lambda p: _chain_sheet(
                p, values=(300, 200, 300), overall=800, second_partition=(500, 300)
            )
        },
    )
    try:
        result = detect_dimension_chains(db, run_id)
        assert result.qualified_chains == 0
        assert result.refused.get(REFUSAL_COMPETING_CHAIN, 0) >= 1
        assert result.arithmetic_disagreements == 0
        _detect(db, cfg, run_id)
        assert _findings(db, run_id) == []
    finally:
        db.close()


def test_same_extent_conflicting_values_are_refused(tmp_path):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"dup.pdf": _chain_sheet}
    )
    try:
        page_uid = mapping["dup.pdf"]
        # Alter one persisted segment to a different printed value over exactly
        # the same extent. This is the narrow refusal gate R-J1 must exercise
        # instead of choosing one of the two values.
        row = db.conn.execute(
            "SELECT * FROM dimension_annotations "
            "WHERE run_id = ? AND page_uid = ? AND printed_value = 300 "
            "ORDER BY boundary0 LIMIT 1",
            (run_id, page_uid),
        ).fetchone()
        assert row is not None
        duplicate = dict(row)
        duplicate["annotation_key"] = "cr7-duplicate-" + str(duplicate["annotation_key"])
        duplicate["printed_value"] = 350.0
        duplicate["printed_text"] = "350"
        columns = list(duplicate)
        placeholders = ",".join("?" for _ in columns)
        with db.transaction() as cur:
            cur.execute(
                f"INSERT INTO dimension_annotations ({','.join(columns)}) "
                f"VALUES ({placeholders})",
                tuple(duplicate[column] for column in columns),
            )
        result = detect_dimension_chains(db, run_id)
        assert result.qualified_chains == 0
        assert result.refused.get(REFUSAL_SAME_EXTENT_CONFLICT) == 1
        _detect(db, cfg, run_id)
        assert _findings(db, run_id) == []
    finally:
        db.close()


def test_view_membership_is_part_of_chain_identity(tmp_path):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"views.pdf": _chain_sheet}
    )
    try:
        page_uid = mapping["views.pdf"]
        with db.transaction() as cur:
            cur.execute(
                "UPDATE dimension_annotations SET view_key = 'other-view' "
                "WHERE run_id = ? AND page_uid = ? AND printed_value = 800",
                (run_id, page_uid),
            )
        result = detect_dimension_chains(db, run_id)
        assert result.qualified_chains == 0
        assert result.refused.get(REFUSAL_NO_OVERALL) == 1
        _detect(db, cfg, run_id)
        assert _findings(db, run_id) == []
    finally:
        db.close()


def test_non_millimetre_unit_is_not_eligible(tmp_path):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"units.pdf": _chain_sheet}
    )
    try:
        page_uid = mapping["units.pdf"]
        with db.transaction() as cur:
            cur.execute(
                "UPDATE dimension_annotations SET unit_status = 'unit_unknown' "
                "WHERE run_id = ? AND page_uid = ?",
                (run_id, page_uid),
            )
        result = detect_dimension_chains(db, run_id)
        assert result.eligible_readings == 0
        assert result.qualified_chains == 0
        assert result.excluded_readings.get("unit_not_millimetre", 0) >= 4
    finally:
        db.close()


def test_rotated_page_preserves_a_qualified_chain(tmp_path):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {"rotated.pdf": lambda p: _chain_sheet(p, rotation=90)},
    )
    try:
        result = detect_dimension_chains(db, run_id)
        assert result.qualified_chains == 1
        assert result.chains[0].total_value == 800.0
        assert mapping["rotated.pdf"]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Integration: adaptive plan, coverage, contract, assistant
# ---------------------------------------------------------------------------


def test_rule_metadata_is_registered():
    from bim_engine.rules import ALL_RULES, RULES_BY_ID

    assert DIMENSION_CHAIN_RULE_ID == "R-J1"
    assert DIMENSION_CHAIN_RULE_ID in RULES_BY_ID
    assert any(rule.rule_id == DIMENSION_CHAIN_RULE_ID for rule in ALL_RULES)
    rule = RULES_BY_ID[DIMENSION_CHAIN_RULE_ID]
    assert rule.category == "dimension_chain_integrity"
    assert rule.default_severity == "inquiry"
    assert rule.rule_version == DIMENSION_CHAIN_VERSION


def test_adaptive_plan_selects_the_chain_page(tmp_path):
    from bim_engine.adaptive_analysis import latest_adaptive_plan

    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"select.pdf": _chain_sheet}
    )
    try:
        _detect(db, cfg, run_id)
        plan = latest_adaptive_plan(db, run_id)
        assert plan is not None
        page = next(
            p for p in plan["pages"] if p["page_uid"] == mapping["select.pdf"]
        )
        assert page["checks"][DIMENSION_CHAIN_RULE_ID] == "selected"
        assert plan["selection"]["pages_selected_for_dimension_chain_check"] == 1
    finally:
        db.close()


def test_coverage_and_contract_expose_the_completed_check(tmp_path):
    from bim_engine.analysis_coverage import build_coverage_summary
    from bim_engine.review_contract import CONTRACT_VERSION, build_review_contract

    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path, {"coverage.pdf": _chain_sheet}
    )
    try:
        _detect(db, cfg, run_id)
        coverage = build_coverage_summary(db, run_id)
        chain = coverage.dimension_chain_coverage
        assert chain["qualified_chains"] == 1
        assert chain["consistent_exact"] == 1
        assert chain["arithmetic_disagreements"] == 0
        assert chain["status"] == "completed"

        contract = build_review_contract(db, run_id)
        assert contract["contract_version"] == CONTRACT_VERSION
        assert (
            contract["analysis_coverage"]["dimension_chain_coverage"]["qualified_chains"]
            == 1
        )
    finally:
        db.close()


def test_coverage_keeps_rj1_when_a_later_subset_detection_runs(tmp_path):
    from bim_engine.analysis_coverage import build_coverage_summary
    from bim_engine.detection import DetectionController

    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path, {"subset.pdf": _chain_sheet}
    )
    try:
        _detect(db, cfg, run_id)
        # A later phase-specific detection that does not include R-J1 must not
        # erase the completed R-J1 coverage from the run.
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-A1"])
        coverage = build_coverage_summary(db, run_id)
        assert coverage.dimension_chain_coverage["qualified_chains"] == 1
        assert coverage.dimension_chain_coverage["status"] == "completed"
    finally:
        db.close()


def test_assistant_reports_completed_chain_checks(tmp_path):
    from bim_engine import review_assistant as ra
    from bim_engine.review_contract import build_review_contract

    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path, {"assistant.pdf": _chain_sheet}
    )
    try:
        _detect(db, cfg, run_id)
        contract = build_review_contract(db, run_id)
        answer = ra.answer_question(
            contract, "Hvað fannst í yfirferðinni?", project_id="prj-test"
        )
        assert answer["status"] == "answered"
        assert "Samfelld víddarkeðja" in answer["answer_is"]
        assert answer["facts"]["coverage"]["dimension_chain"]["qualified_chains"] == 1
    finally:
        db.close()


def test_result_payload_is_json_serializable(tmp_path):
    db, _cfg, run_id, _mapping = run_pdf_run(
        tmp_path, {"json.pdf": lambda p: _chain_sheet(p, overall=810)}
    )
    try:
        result = detect_dimension_chains(db, run_id)
        payload = result.to_dict()
        json.dumps(payload, ensure_ascii=False)
        assert payload["arithmetic_disagreements"] == 1
    finally:
        db.close()
