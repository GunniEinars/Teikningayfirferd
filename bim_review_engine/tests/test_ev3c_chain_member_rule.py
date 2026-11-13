"""EV-3C — production-pipeline tests for R-J7 (chain-member contradiction).

Every positive fixture materialises a real synthetic PDF and drives it through
the canonical ``extract -> index -> detect`` path. The check therefore consumes
the same persisted dimension evidence the production engine writes. The controls
alter only persisted evidence (a second contradicted member, an unstable
selection, a missing extension-line pair) or the real drawn geometry.
"""

from __future__ import annotations

import json

import fitz

from bim_engine.dimension_chain import DIMENSION_CHAIN_RULE_ID
from bim_engine.dimension_chain_member import (
    CHAIN_MEMBER_AUTHORITY,
    CHAIN_MEMBER_RULE_ID,
    CHAIN_MEMBER_CATEGORY,
    summarise_for_coverage,
)
from bim_engine.findings_store import FindingsStore
from tests._pdf_fixture import DEFAULT_UNIT_TEXT, run_pdf_run

W, H = 1191.0, 842.0
MM_PER_PT_1_10 = 25.4 / 72.0 * 10.0


def _insert(page, x: float, baseline: float, text: str, size: float = 10.0) -> None:
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size))


def _dimension(
    page, x0: float, x1: float, y: float, value: str, *, text_dy: float = -4.0
) -> None:
    page.draw_line((x0, y), (x1, y), width=0.5)
    for boundary in (x0, x1):
        page.draw_line((boundary, y - 7.0), (boundary, y + 7.0), width=0.5)
    mid = (x0 + x1) / 2.0
    _insert(page, mid - 14.0, y + text_dy, value, 10.0)


def _title_block(page, number: str) -> None:
    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Tegund teikningar:", 8.0)
    _insert(page, tx, ty + 48.0, "Grunnteikning", 12.0)
    _insert(page, tx + 200.0, ty + 34.0, "Mailikvardi@A1:", 8.0)
    _insert(page, tx + 200.0, ty + 48.0, "1:10", 12.0)


def _sheet(
    path,
    *,
    drawn: tuple[int, int, int] = (300, 200, 300),
    printed: tuple[int, int, int] = (300, 200, 300),
    overall_drawn: int = 800,
    overall_printed: int = 800,
    rotation: int = 0,
) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 120.0, DEFAULT_UNIT_TEXT, 9.0)
    _insert(page, 60.0, 160.0, "1:10", 10.0)
    x = 200.0
    xs = [x]
    for value in drawn:
        x += value / MM_PER_PT_1_10
        xs.append(x)
    for index, value in enumerate(printed):
        _dimension(page, xs[index], xs[index + 1], 300.0, str(value))
    _dimension(page, xs[0], xs[-1], 330.0, str(overall_printed), text_dy=12.0)
    assert abs((xs[-1] - xs[0]) * MM_PER_PT_1_10 - overall_drawn) < 1e-6
    _title_block(page, "EV3C-CHAIN-01")
    if rotation:
        page.set_rotation(rotation)
    doc.save(str(path))
    doc.close()


def _detect(db, cfg, run_id, *, rule_ids=None):
    from bim_engine.detection import DetectionController

    return DetectionController(db, cfg).detect(
        run_id, rule_ids=rule_ids or [CHAIN_MEMBER_RULE_ID]
    )


def _current(db, run_id, rule_id=CHAIN_MEMBER_RULE_ID):
    row = db.conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id = ? "
        "ORDER BY rowid DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    if row is None:
        return []
    return list(
        db.conn.execute(
            "SELECT finding_id, category, severity, review_status, summary_is, "
            "detail_is, comparison_json FROM findings WHERE run_id = ? "
            "AND rule_id = ? AND last_seen_detection_id = ?",
            (run_id, rule_id, str(row["detection_id"])),
        )
    )


def _annotation(db, run_id, printed_text: str):
    return db.conn.execute(
        "SELECT annotation_key, evidence_json, termination_json, text_bbox_json "
        "FROM dimension_annotations WHERE run_id = ? AND printed_text = ? "
        "ORDER BY annotation_key LIMIT 1",
        (run_id, printed_text),
    ).fetchone()


def _set_selection(db, run_id, printed_text: str, **changes) -> None:
    row = _annotation(db, run_id, printed_text)
    assert row is not None
    evidence = json.loads(row["evidence_json"])
    evidence.setdefault("candidate_selection", {}).update(changes)
    db.conn.execute(
        "UPDATE dimension_annotations SET evidence_json = ? WHERE annotation_key = ?",
        (json.dumps(evidence), row["annotation_key"]),
    )
    db.conn.commit()


def _drop_extension_lines(db, run_id, printed_text: str) -> None:
    row = _annotation(db, run_id, printed_text)
    assert row is not None
    term = json.loads(row["termination_json"])
    for item in term.get("ends") or []:
        item["kind"] = "tick"
    db.conn.execute(
        "UPDATE dimension_annotations SET termination_json = ? WHERE annotation_key = ?",
        (json.dumps(term), row["annotation_key"]),
    )
    db.conn.commit()


# ---------------------------------------------------------------------------
# Positives
# ---------------------------------------------------------------------------


def test_contradicted_member_becomes_one_locatable_inquiry(tmp_path):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {
            "chain.pdf": lambda path: _sheet(
                path,
                drawn=(300, 200, 300),
                printed=(300, 250, 300),
                overall_drawn=800,
                overall_printed=800,
            )
        },
    )
    try:
        outcome = _detect(db, cfg, run_id)
        assert outcome.complete is True
        rows = _current(db, run_id)
        assert len(rows) == 1
        row = rows[0]
        assert row["category"] == CHAIN_MEMBER_CATEGORY
        assert row["severity"] == "inquiry"
        assert row["review_status"] == "unreviewed"
        payload = json.loads(row["comparison_json"])
        assert payload["authority"] == CHAIN_MEMBER_AUTHORITY
        assert payload["member"]["printed_text"] == "250"
        assert payload["member"]["anchor_source"] == "ends"
        assert payload["printed_value_used_for_chain_identity"] is False
        assert payload["confirmed_defect"] is False
        assert payload["states_which_value_is_correct"] is False
        assert payload["overall"]["printed_text"] == "800"
        assert payload["member"]["text_bbox"] is not None
        assert payload["overall"]["text_bbox"] is not None
        # R-J1 must not be affected by the new rule's presence.
        assert payload["segment_count"] == 3
        assert "villa" not in row["summary_is"].lower()
        assert "villa" not in row["detail_is"].lower()

        # The two cited boxes are exactly the persisted text boxes and lie on
        # the mapping page.
        evidence = list(
            db.conn.execute(
                "SELECT role, page_uid, x0, y0, x1, y1, anchor_text FROM "
                "finding_evidence WHERE finding_id = ? ORDER BY ordinal",
                (row["finding_id"],),
            )
        )
        roles = [item["role"] for item in evidence]
        assert roles[0] == "chain_member_text"
        assert roles[1] == "chain_overall_text"
        assert roles.count("chain_member_sibling") == 2
        page_uid = mapping["chain.pdf"]
        for item in evidence:
            if item["role"] in ("chain_member_text", "chain_overall_text"):
                assert item["page_uid"] == page_uid
                assert item["x1"] > item["x0"] and item["y1"] > item["y0"]
                assert item["anchor_text"]
        # Each cited box is exactly the persisted text box of that annotation.
        for role, printed in (
            ("chain_member_text", "250"),
            ("chain_overall_text", "800"),
        ):
            stored = _annotation(db, run_id, printed)
            assert stored is not None
            box = json.loads(stored["text_bbox_json"])
            item = next(item for item in evidence if item["role"] == role)
            assert [item["x0"], item["y0"], item["x1"], item["y1"]] == box
    finally:
        db.close()


def test_review_contract_projects_chain_member_evidence(tmp_path):
    """EV-3D: the persisted R-J7 payload reaches the review contract unchanged."""

    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "surface.pdf": lambda path: _sheet(
                path,
                drawn=(300, 200, 300),
                printed=(300, 250, 300),
                overall_drawn=800,
                overall_printed=800,
            )
        },
    )
    try:
        _detect(db, cfg, run_id)
        from bim_engine.review_contract import build_review_contract

        contract = build_review_contract(db, run_id)
        item = next(
            finding
            for finding in contract["findings"]
            if finding.get("rule_id") == CHAIN_MEMBER_RULE_ID
        )
        block = item["chain_member"]
        assert block is not None
        assert block["rule_id"] == CHAIN_MEMBER_RULE_ID
        assert block["authority"] == CHAIN_MEMBER_AUTHORITY
        assert block["member"]["printed_text"] == "250"
        assert block["overall"]["printed_text"] == "800"
        assert block["member"]["geometric_mm"] is not None
        assert block["overall"]["geometric_sum_mm"] is not None
        assert block["member"]["extension_line_boxes"]
        assert block["confirmed_defect"] is False
        assert block["states_which_value_is_correct"] is False
        assert ".0 mm" not in item["summary_is"]
        roles = [
            side.get("evidence_role")
            for side in item["evidence"]["source_locations"]
        ]
        assert "chain_member_text" in roles
        assert "chain_overall_text" in roles
        assert roles.count("chain_member_sibling") == 2
    finally:
        db.close()


def test_both_pdf_reports_render_chain_member_evidence(tmp_path):
    """EV-3D: management and detailed reports carry the same advisory evidence."""

    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "report.pdf": lambda path: _sheet(
                path,
                drawn=(300, 200, 300),
                printed=(300, 250, 300),
                overall_drawn=800,
                overall_printed=800,
            )
        },
    )
    try:
        _detect(db, cfg, run_id)
        from bim_engine.report_pdf import ReportOptions, build_review_report_pdf

        for kind in ("management", "detailed"):
            out = tmp_path / f"rj7-{kind}.pdf"
            build_review_report_pdf(
                db,
                run_id,
                options=ReportOptions(
                    scope="all",
                    include_evidence=False,
                    report_kind=kind,
                    project_name="R-J7 surface",
                ),
                output_path=out,
            )
            text = "".join(
                page.get_text() for page in fitz.open(out)
            )
            assert "Rúmfræðileg sönnun R-J7" in text
            assert "Teiknuð lengd hlutmáls" in text
            assert "Samtala teiknaðra hlutmála" in text
            assert "ekki staðfest hönnunarvilla" in text
    finally:
        db.close()


def test_repeat_detection_is_idempotent_and_preserves_review(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "repeat.pdf": lambda path: _sheet(
                path, printed=(300, 250, 300)
            )
        },
    )
    try:
        _detect(db, cfg, run_id)
        first = _current(db, run_id)
        assert len(first) == 1
        FindingsStore(db).set_review_status(
            int(first[0]["finding_id"]), "accepted", note="EV-3C lifecycle test"
        )
        assert (
            db.conn.execute(
                "SELECT review_status FROM findings WHERE finding_id = ?",
                (first[0]["finding_id"],),
            ).fetchone()["review_status"]
            == "accepted"
        )
        _detect(db, cfg, run_id)
        second = _current(db, run_id)
        assert len(second) == 1
        assert second[0]["finding_id"] == first[0]["finding_id"]
        assert second[0]["review_status"] == "accepted"

        # A re-index that does not change the claim keeps the same finding and
        # the human decision.
        from bim_engine.indexing import IndexingController

        IndexingController(db, cfg).index_run(run_id)
        _detect(db, cfg, run_id)
        third = _current(db, run_id)
        assert len(third) == 1
        assert third[0]["finding_id"] == first[0]["finding_id"]
        assert third[0]["review_status"] == "accepted"
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Controls (no finding)
# ---------------------------------------------------------------------------


def test_all_members_agree_is_clean(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path, {"ok.pdf": _sheet}
    )
    try:
        _detect(db, cfg, run_id)
        assert _current(db, run_id) == []
        coverage = summarise_for_coverage(db, run_id)
        assert coverage["qualified_chains"] == 1
        assert coverage["advisory_inquiries"] == 0
        assert coverage["gated_out"] == 0
    finally:
        db.close()


def test_two_contradicted_members_are_not_the_signature(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "two.pdf": lambda path: _sheet(
                path, printed=(350, 250, 300)
            )
        },
    )
    try:
        _detect(db, cfg, run_id)
        assert _current(db, run_id) == []
        coverage = summarise_for_coverage(db, run_id)
        assert coverage["advisory_inquiries"] == 0
    finally:
        db.close()


def test_overall_mismatch_is_not_the_signature(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "overall.pdf": lambda path: _sheet(
                path, printed=(300, 250, 300), overall_printed=830
            )
        },
    )
    try:
        _detect(db, cfg, run_id)
        assert _current(db, run_id) == []
    finally:
        db.close()


def test_unstable_selection_is_gated_out(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {"gate.pdf": lambda path: _sheet(path, printed=(300, 250, 300))},
    )
    try:
        _set_selection(
            db,
            run_id,
            "250",
            plausible_geometry_count=2,
            geometry_stable=True,
        )
        _detect(db, cfg, run_id)
        assert _current(db, run_id) == []
        coverage = summarise_for_coverage(db, run_id)
        assert coverage["gated_out"] == 1
        assert coverage["members_skipped_by_gate"] >= 1
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Stored frame and extent provenance
# ---------------------------------------------------------------------------


def test_rotated_sheet_uses_the_stored_frame(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "rotated.pdf": lambda path: _sheet(
                path, printed=(300, 250, 300), rotation=90
            )
        },
    )
    try:
        _detect(db, cfg, run_id)
        rows = _current(db, run_id)
        assert len(rows) == 1
        payload = json.loads(rows[0]["comparison_json"])
        assert payload["member"]["anchor_source"] == "ends"
        assert payload["member"]["extension_line_boxes"]
    finally:
        db.close()


def test_no_extension_line_pair_uses_the_selected_boundaries(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {"fallback.pdf": lambda path: _sheet(path, printed=(300, 250, 300))},
    )
    try:
        _drop_extension_lines(db, run_id, "250")
        _detect(db, cfg, run_id)
        rows = _current(db, run_id)
        assert len(rows) == 1
        payload = json.loads(rows[0]["comparison_json"])
        assert payload["member"]["anchor_source"] == "selected_boundaries"
        coverage = summarise_for_coverage(db, run_id)
        assert coverage["members_without_usable_ends"] >= 1
    finally:
        db.close()


def test_rule_metadata_and_plan_entry_are_registered():
    from bim_engine.adaptive_analysis import CHECK_BY_ID
    from bim_engine.rules import RULES_BY_ID

    rule = RULES_BY_ID[CHAIN_MEMBER_RULE_ID]
    assert rule.category == CHAIN_MEMBER_CATEGORY
    assert rule.default_severity == "inquiry"
    assert CHAIN_MEMBER_RULE_ID in CHECK_BY_ID
    assert CHECK_BY_ID[CHAIN_MEMBER_RULE_ID]["implemented"] is True
    # R-J1 remains registered and unchanged by this slice.
    assert DIMENSION_CHAIN_RULE_ID in RULES_BY_ID
