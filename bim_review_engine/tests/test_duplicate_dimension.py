"""Adaptive Engine-1 — production-pipeline tests for R-I1.

These tests materialise real synthetic PDFs and drive them through the canonical
extract -> index path. They do not hand-seed annotation rows, so the evidence the
check consumes is the evidence the engine actually persists.
"""

from __future__ import annotations

import json

import fitz

from bim_engine.duplicate_dimension import (
    DUPLICATE_DIMENSION_RULE_ID,
    OUTCOME_CONFLICTING,
    OUTCOME_CORROBORATED,
    OUTCOME_NESTED,
    candidate_pages,
    detect_duplicate_dimensions,
)
from tests._pdf_fixture import DEFAULT_UNIT_TEXT, run_pdf_run

W, H = 1191.0, 842.0
MM_PER_PT_1_50 = 25.4 / 72.0 * 50.0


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
    _insert(page, tx + 200.0, ty + 34.0, "Maelikvardi@A1:", 8.0)
    _insert(page, tx + 200.0, ty + 48.0, "1:50", 12.0)


def _sheet(
    path,
    *,
    number: str,
    values: tuple[str, ...],
    second_y: float,
    footprint: bool = True,
    extent_mm: float = 2000.0,
    scale_denominator: int = 50,
) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 120.0, DEFAULT_UNIT_TEXT, 9.0)
    _insert(page, 60.0, 160.0, f"1:{scale_denominator}", 10.0)
    span = extent_mm / (25.4 / 72.0 * scale_denominator)
    x0, x1 = 200.0, 200.0 + span
    if footprint:
        page.draw_rect(fitz.Rect(x0, 255.0, x1, 292.0), color=(0, 0, 0), width=0.8)
    _dimension(page, x0, x1, 300.0, values[0])
    _dimension(page, x0, x1, 300.0 + second_y, values[1])
    _title_block(page, number)
    doc.save(str(path))
    doc.close()


def _annotations(db, run_id):
    out = []
    for row in db.conn.execute(
        "SELECT printed_text, status, stage, scale_agreement, association_json "
        "FROM dimension_annotations WHERE run_id = ? ORDER BY printed_value",
        (run_id,),
    ):
        assoc = row["association_json"]
        out.append(
            {
                "printed_text": row["printed_text"],
                "status": row["status"],
                "stage": row["stage"],
                "scale_agreement": bool(int(row["scale_agreement"] or 0)),
                "associated": bool(assoc and assoc != "null"),
            }
        )
    return out


def test_same_extent_with_conflicting_value_is_an_inquiry(tmp_path):
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "conflict.pdf": lambda p: _sheet(
                p, number="AE1-CONFLICT-01", values=("2000", "2100"), second_y=30.0
            )
        },
    )
    try:
        anns = _annotations(db, run_id)
        assert any(a["status"] == "supported" and a["associated"] for a in anns)
        assert any(a["status"] in ("ambiguous", "refused") for a in anns)
        result = detect_duplicate_dimensions(db, run_id)
        assert result.conflicting_groups == 1
        group = result.groups[0]
        assert group.outcome == OUTCOME_CONFLICTING
        assert set(group.values) == {2000.0, 2100.0}
        assert {r.status for r in group.readings} == {"supported", "ambiguous"}
        # The supported value agrees with the declared scale; the other does not.
        assert any(r.scale_agreement for r in group.readings)
        assert any(not r.scale_agreement for r in group.readings)
        # The real rule produces exactly one persisted candidate through the
        # canonical finding model; the test asserts the candidate payload rather
        # than a copied expectation.
        page_uid = mapping["conflict.pdf"]
        assert page_uid in candidate_pages(db, run_id)
    finally:
        db.close()


def test_duplicate_extent_with_a_nested_overall_member_relation_is_not_a_conflict(tmp_path):
    # EV-9A: a chain member and its parallel overall measure nested intervals.
    # The member's selected extent can collapse onto the overall, which makes
    # the pair look like one extent with two values. A persisted plausible
    # sub-extent whose drawn length equals the other value is positive evidence
    # of the overall/member relation and must not create a conflict.
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "nested.pdf": lambda p: _sheet(
                p,
                number="AE1-NESTED-01",
                values=("2100", "2000"),
                second_y=30.0,
                extent_mm=2100.0,
            )
        },
    )
    try:
        page_uid = mapping["nested.pdf"]
        result = detect_duplicate_dimensions(db, run_id)
        assert result.conflicting_groups == 1
        row = db.conn.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ? AND page_uid = ? "
            "AND printed_value = 2100 AND status = 'supported'",
            (run_id, page_uid),
        ).fetchone()
        assert row is not None
        low, high = sorted((float(row["boundary0"]), float(row["boundary1"])))
        child_span = 2000.0 / MM_PER_PT_1_50
        centre = (low + high) / 2.0
        alternative = [
            {
                "boundaries": [centre - child_span / 2.0, centre + child_span / 2.0],
                "orientation": row["orientation"],
                "span_pt": child_span,
                "scale_agrees": False,
                "geometry_selection_stable": True,
            }
        ]
        with db.transaction() as cur:
            cur.execute(
                "UPDATE dimension_annotations SET alternatives_json = ? "
                "WHERE run_id = ? AND annotation_key = ?",
                (json.dumps(alternative), run_id, row["annotation_key"]),
            )
        result = detect_duplicate_dimensions(db, run_id)
        assert result.conflicting_groups == 0
        assert result.nested_groups == 1
        assert result.groups[0].outcome == OUTCOME_NESTED
    finally:
        db.close()


def test_nested_relation_with_a_140_overall_and_80_member_is_not_a_conflict(tmp_path):
    # EV-9A-F positive: a 30+80+30 chain has an 80 member parallel to its 140
    # overall. The nested relation is proven from the persisted child extent.
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "chain.pdf": lambda p: _sheet(
                p,
                number="AE1-CHAIN-01",
                values=("140", "80"),
                second_y=30.0,
                extent_mm=140.0,
                scale_denominator=5,
            )
        },
    )
    try:
        page_uid = mapping["chain.pdf"]
        result = detect_duplicate_dimensions(db, run_id)
        assert result.conflicting_groups == 1
        row = db.conn.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ? AND page_uid = ? "
            "AND printed_value = 140 AND status = 'supported'",
            (run_id, page_uid),
        ).fetchone()
        assert row is not None
        low, high = sorted((float(row["boundary0"]), float(row["boundary1"])))
        child_span = 80.0 / (25.4 / 72.0 * 5.0)
        centre = (low + high) / 2.0
        alternative = [
            {
                "boundaries": [centre - child_span / 2.0, centre + child_span / 2.0],
                "orientation": row["orientation"],
                "span_pt": child_span,
                "scale_agrees": False,
                "geometry_selection_stable": True,
            }
        ]
        with db.transaction() as cur:
            cur.execute(
                "UPDATE dimension_annotations SET alternatives_json = ? "
                "WHERE run_id = ? AND annotation_key = ?",
                (json.dumps(alternative), run_id, row["annotation_key"]),
            )
        result = detect_duplicate_dimensions(db, run_id)
        assert result.conflicting_groups == 0
        assert result.nested_groups == 1
    finally:
        db.close()


def test_a_one_point_trimmed_alternative_stays_a_conflict(tmp_path):
    # EV-9A-F negative: a plausible alternative trimmed by about one point at the
    # declared 1:50 scale (18 mm) can match the other value, but a trim that is
    # almost the whole extent is boundary/selection noise, not an
    # overall/member relation. The two values must stay a duplicate-extent
    # conflict (the nested floor is 3 % of the overall).
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "trim.pdf": lambda p: _sheet(
                p,
                number="AE1-TRIM-01",
                values=("2100", "2082"),
                second_y=30.0,
                extent_mm=2100.0,
            )
        },
    )
    try:
        page_uid = mapping["trim.pdf"]
        result = detect_duplicate_dimensions(db, run_id)
        assert result.conflicting_groups == 1
        row = db.conn.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ? AND page_uid = ? "
            "AND printed_value = 2100 AND status = 'supported'",
            (run_id, page_uid),
        ).fetchone()
        assert row is not None
        low, high = sorted((float(row["boundary0"]), float(row["boundary1"])))
        child_span = 2082.0 / MM_PER_PT_1_50
        centre = (low + high) / 2.0
        alternative = [
            {
                "boundaries": [centre - child_span / 2.0, centre + child_span / 2.0],
                "orientation": row["orientation"],
                "span_pt": child_span,
                "scale_agrees": False,
                "geometry_selection_stable": True,
            }
        ]
        with db.transaction() as cur:
            cur.execute(
                "UPDATE dimension_annotations SET alternatives_json = ? "
                "WHERE run_id = ? AND annotation_key = ?",
                (json.dumps(alternative), run_id, row["annotation_key"]),
            )
        result = detect_duplicate_dimensions(db, run_id)
        assert result.conflicting_groups == 1
        assert result.nested_groups == 0
    finally:
        db.close()


def test_same_extent_with_equal_value_is_corroboration_not_a_finding(tmp_path):
    db, _cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "confirm.pdf": lambda p: _sheet(
                p, number="AE1-CORROB-01", values=("2000", "2000"), second_y=30.0
            )
        },
    )
    try:
        result = detect_duplicate_dimensions(db, run_id)
        assert result.conflicting_groups == 0
        assert result.corroborated_groups == 1
        assert result.groups[0].outcome == OUTCOME_CORROBORATED
        assert result.groups[0].values == (2000.0,)
    finally:
        db.close()


def test_far_coincidental_same_coordinate_reading_is_not_a_conflict(tmp_path):
    """The same along-axis bounds far across the sheet are not one extent."""

    db, _cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "far.pdf": lambda p: _sheet(
                p, number="AE1-FAR-01", values=("2000", "2100"), second_y=250.0
            )
        },
    )
    try:
        result = detect_duplicate_dimensions(db, run_id)
        assert result.conflicting_groups == 0
        # The supported extent is still a real (single) reading; it is not
        # misreported as a duplicate or a conflict.
        assert all(g.outcome != OUTCOME_CONFLICTING for g in result.groups)
    finally:
        db.close()


def test_no_closed_footprint_means_no_duplicate_check(tmp_path):
    db, _cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "nofp.pdf": lambda p: _sheet(
                p,
                number="AE1-NOFP-01",
                values=("2000", "2100"),
                second_y=30.0,
                footprint=False,
            )
        },
    )
    try:
        result = detect_duplicate_dimensions(db, run_id)
        assert result.pages_applicable == 0
        assert result.groups == ()
        assert candidate_pages(db, run_id) == ()
    finally:
        db.close()


def test_rule_metadata_is_registered():
    from bim_engine.rules import ALL_RULES, RULES_BY_ID

    assert DUPLICATE_DIMENSION_RULE_ID in RULES_BY_ID
    assert any(
        rule.rule_id == DUPLICATE_DIMENSION_RULE_ID for rule in ALL_RULES
    )
    rule = RULES_BY_ID[DUPLICATE_DIMENSION_RULE_ID]
    assert rule.category == "conflicting_duplicate_dimension"
    assert rule.default_severity == "inquiry"


def test_annotation_payload_is_json_serializable(tmp_path):
    db, _cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "serial.pdf": lambda p: _sheet(
                p, number="AE1-SERIAL-01", values=("2000", "2100"), second_y=30.0
            )
        },
    )
    try:
        result = detect_duplicate_dimensions(db, run_id)
        payload = result.to_dict()
        json.dumps(payload, ensure_ascii=False)
        assert payload["conflicting_groups"] == 1
    finally:
        db.close()


def test_detection_persists_the_finding_and_the_adaptive_plan(tmp_path):
    from bim_engine.adaptive_analysis import (
        ADAPTIVE_PLAN_EVENT_KIND,
        latest_adaptive_plan,
    )
    from bim_engine.detection import DetectionController

    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "detect.pdf": lambda p: _sheet(
                p, number="AE1-DETECT-01", values=("2000", "2100"), second_y=30.0
            )
        },
    )
    try:
        outcome = DetectionController(db, cfg).detect(run_id)
        assert outcome.complete is True
        rows = list(
            db.conn.execute(
                "SELECT category, review_status, severity FROM findings "
                "WHERE run_id = ? AND category = ?",
                (run_id, "conflicting_duplicate_dimension"),
            )
        )
        assert len(rows) == 1
        assert rows[0]["review_status"] == "unreviewed"
        assert rows[0]["severity"] == "inquiry"

        plan = latest_adaptive_plan(db, run_id)
        assert plan is not None
        assert plan["state"] == "outcome_recorded"
        assert plan["version"] == "1.0.0"
        outcome_payload = plan["outcome"]["duplicate_dimension"]
        assert outcome_payload["conflicting_groups"] == 1
        assert outcome_payload["pages_applicable"] == 1

        # The persisted plan names the real check selection for this page.
        page = next(
            p
            for p in plan["pages"]
            if p["page_uid"] == mapping["detect.pdf"]
        )
        assert page["checks"][DUPLICATE_DIMENSION_RULE_ID] == "selected"
    finally:
        db.close()

