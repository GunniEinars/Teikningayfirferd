"""CORE-REPORTS-1: Results/report truth regressions.

These tests cover the bounded corrections made while verifying the existing PDF
reporting system:

* an explicitly empty ``by_current_state`` must never fall back to the legacy
  all-history bucket and present stale comparisons as current;
* the management subject table and evidence examples are current-only;
* a stale comparison is visibly marked in the detailed appendix;
* source-freshness notes and limitations are valid Icelandic (no double-encoded
  UTF-8) in the review contract and in both PDF kinds;
* an unavailable source never produces an empty "examples" heading.
"""

from __future__ import annotations

from pathlib import Path

import fitz

from bim_engine.report_pdf import (
    EVIDENCE_STATUS_IS,
    REPORT_VERSION,
    ReportOptions,
    _cmp_detail_pairs,
    _comparison_state_counts,
    _comparison_subject_rows,
    build_review_report_pdf,
)
from bim_engine.review_contract import build_review_contract
from tests.test_phase5d_report import RUN, _detection, _finding, _make_env


def _pdf_text(path: Path) -> str:
    doc = fitz.open(str(path))
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def _assert_no_mojibake(text: str) -> None:
    for marker in ("Ã", "Â", "â€"):
        assert marker not in text, f"double-encoded text survived: {marker!r}"


def test_current_state_counts_do_not_fall_back_when_current_is_empty():
    comparisons = {
        "by_current_state": {},
        "by_state": {"comparable_different": 2},
        "current_count": 0,
        "stale_count": 2,
    }
    assert _comparison_state_counts(comparisons) == {}
    # A legacy contract without the current projection keeps the old fallback.
    assert _comparison_state_counts(
        {"by_state": {"comparable_different": 2}}
    ) == {"comparable_different": 2}


def test_subject_rows_exclude_stale_comparisons():
    comparisons = {
        "items": [
            {
                "comparison_id": 1,
                "comparison_state": "comparable_different",
                "element_identifier": "U1",
                "direction": "horizontal",
                "machine_stale": True,
            },
            {
                "comparison_id": 2,
                "comparison_state": "comparable_equal",
                "element_identifier": "U2",
                "direction": "horizontal",
                "machine_stale": False,
            },
        ]
    }
    rows = _comparison_subject_rows(comparisons)
    assert [row["subject"] for row in rows] == ["U2 (lárétt)"]
    assert rows[0]["comparisons"] == 1
    assert rows[0]["equal"] == 1


def test_stale_comparison_detail_is_explicitly_marked():
    item = {
        "comparison_id": 1,
        "comparison_state": "comparable_different",
        "outcome": "different_comparable",
        "evidence_authority": "native_mark_association_candidate",
        "comparison_type": "numeric_measurement",
        "property_name": "marked_element_extent",
        "element_identifier": "U1",
        "direction": "horizontal",
        "source_evidence": {"element_identifier": "U1"},
        "machine_stale": True,
        "machine_stale_reason": "source_content_changed",
        "reason": "source content changed",
    }
    rows = dict(_cmp_detail_pairs(item))
    assert rows["Staða gagnanna"].startswith("ÚRELDT")
    assert "source_content_changed" in rows["Staða gagnanna"]
    assert "Mögulegur munur" in rows["Niðurstaða og heimild"]


def test_changed_source_report_text_is_valid_icelandic(tmp_path):
    db, cfg, src, sheet, _puid = _make_env(tmp_path)
    try:
        _detection(db, "det-1")
        _finding(db, "seed-1", "det-1")
        with open(sheet, "ab") as handle:
            handle.write(b"\n% CORE-REPORTS-1 changed source\n")
        contract = build_review_contract(db, RUN)
        assert contract["source_freshness"]["stale"] is True
        notes = "\n".join(contract.get("notes") or [])
        assert "Upprunateikningar hafa breyst" in notes
        _assert_no_mojibake(notes)

        for kind in ("management", "detailed"):
            out = tmp_path / f"changed-{kind}.pdf"
            result = build_review_report_pdf(
                db,
                RUN,
                options=ReportOptions(
                    scope="all",
                    include_evidence=False,
                    report_kind=kind,
                    project_name="Changed",
                ),
                output_path=out,
            )
            text = _pdf_text(out)
            assert result.to_dict()["report_version"] == REPORT_VERSION == "1.5.38"
            assert "Upprunateikningar hafa breyst" in text
            if kind == "detailed":
                assert "Úreltar niðurstöður" in text
            else:
                assert "úreltar" in text.lower()
            _assert_no_mojibake(text)
    finally:
        db.close()


def test_unavailable_source_is_truthful_and_shows_no_empty_examples(tmp_path):
    db, cfg, src, _sheet, _puid = _make_env(tmp_path)
    try:
        _detection(db, "det-1")
        _finding(db, "seed-1", "det-1")
        src.rename(src.with_name("src-moved"))
        contract = build_review_contract(db, RUN)
        assert contract["source_freshness"]["source_root_available"] is False
        assert contract["source_freshness"]["verification_limited"] is True

        out = tmp_path / "missing-management.pdf"
        result = build_review_report_pdf(
            db,
            RUN,
            options=ReportOptions(
                scope="all",
                include_evidence=True,
                report_kind="management",
                project_name="Missing",
            ),
            output_path=out,
        )
        text = _pdf_text(out)
        assert result.evidence_images == 0
        assert "Dæmi með upprunasönnunargögnum" not in text
        assert "Ekki tókst að sannreyna" in text
        _assert_no_mojibake(text)
    finally:
        db.close()


def test_approximate_evidence_is_not_called_a_model_assessment():
    """Results says "Áætluð staðsetning"; a native point anchor is not AI."""
    label = EVIDENCE_STATUS_IS["approximate"]
    assert label.startswith("Áætluð staðsetning")
    assert "líkanmat" not in label


def test_single_finding_summary_uses_singular_icelandic(tmp_path):
    db, _cfg, _src, _sheet, _puid = _make_env(tmp_path)
    try:
        _detection(db, "det-1")
        _finding(db, "seed-1", "det-1")
        out = tmp_path / "single-management.pdf"
        build_review_report_pdf(
            db,
            RUN,
            options=ReportOptions(
                scope="all",
                include_evidence=False,
                report_kind="management",
                project_name="Ein",
            ),
            output_path=out,
        )
        text = _pdf_text(out)
        assert "1 niðurstaða er í þessari skýrslu" in text
        assert "1 niðurstöður eru" not in text
        assert "1 bíður mannlegrar yfirferðar" in text
    finally:
        db.close()




