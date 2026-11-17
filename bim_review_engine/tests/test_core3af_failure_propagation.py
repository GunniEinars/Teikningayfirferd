"""CORE 3A-F -- a failed cross-view pass is never complete engineering coverage.

Focused regression proof obligations for the independently confirmed Core 3A
acceptance blocker B-1:

* the persisted cross-view status is authoritative;
* detection and the review contract agree that complete native engineering
  coverage cannot be claimed after a failed/stopped/interrupted cross-view pass;
* Results copy and both PDF reports show the failure and limitation;
* a completed pass (including equal values, a supported discrepancy and
  quarantined evidence) keeps its existing truth;
* an inapplicable or legacy pass without cross-view metadata stays neutral.

Fixtures are synthetic. No installed or production data is touched.
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz
import pytest

from bim_engine import native_dimension_comparison as ndc
from bim_engine.detection import DetectionController
from bim_engine.report_pdf import ReportOptions, build_review_report_pdf
from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database
from bim_engine.native_dimension_comparison import (
    NATIVE_DIMENSION_COMPARISON_EVENT_KIND,
    cross_view_engineering_gap,
    latest_native_dimension_comparison,
)

from tests._core3a_cross_view_fixture import build_cross_view_column_pdf
from tests._offline_core1r_fixture import (
    FakeOcrEngine,
    build_tagged_column_pdf,
    run_ocr_pdf_run,
)
from tests.test_offline_core2_full_review import _pipeline, _tagged_pair


def _run_cross(tmp_path: Path, *, tag: str = "case", **kwargs):
    case = tmp_path / tag
    case.mkdir(parents=True, exist_ok=True)
    return run_ocr_pdf_run(
        case,
        {"cross.pdf": lambda path: build_cross_view_column_pdf(path, **kwargs)},
        engine_for=lambda _rel, _builder: FakeOcrEngine(
            number="", absolute_lines=()
        ),
        detect=True,
    )


def _rerun_detection(db: Database, cfg, run_id: str):
    return DetectionController(db, cfg).detect(run_id, force=True)


def _inject_failure(monkeypatch):
    def boom(*_args, **_kwargs):
        raise RuntimeError("CORE 3A-F injected cross-view adapter failure")

    monkeypatch.setattr(ndc, "build_cross_view_inputs", boom)


def _stopped_cross_view(status: str):
    def fake(*_args, **_kwargs):
        return {
            "status": status,
            "reason": f"CORE 3A-F synthetic {status} lifecycle",
            "pages_considered": 0,
            "pairs_considered": 0,
            "pairs_admitted": 0,
            "pairs_refused": 0,
            "refusal_events": 0,
            "refusal_counts": {},
            "refusal_examples": (),
            "equal": 0,
            "different": 0,
            "incompatible": 0,
            "comparisons_inserted": 0,
            "comparisons_deduplicated": 0,
            "findings_inserted": 0,
            "findings_refreshed": 0,
            "distinct_views": 0,
            "view_pairs_considered": 0,
            "view_pairs_admitted": 0,
            "quarantined_candidates": 0,
        }

    return fake


def _pdf_text(path: Path) -> str:
    doc = fitz.open(str(path))
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def _normalise(text: str) -> str:
    return " ".join(text.replace("\u00ad", "").split())


def _build_pdf(tmp_path: Path, db: Database, run_id: str, kind: str) -> str:
    out = tmp_path / f"core3af-{kind}.pdf"
    build_review_report_pdf(
        db,
        run_id,
        options=ReportOptions(scope="all", report_kind=kind, include_evidence=False),
        output_path=out,
    )
    return _normalise(_pdf_text(out))


def _assert_coverage(
    *,
    contract: dict,
    status: str,
    overall_status: str,
    engineering_rules: str,
) -> dict:
    native = contract["native_dimension_comparison"]
    coverage = contract["analysis_coverage"]
    assert native["status"] == status
    assert coverage["overall_status"] == overall_status
    assert coverage["engineering_rules"] == engineering_rules
    if overall_status == "partially_analyzed":
        assert any(
            "Heildarþekja greiningarinnar er ófullnægjandi" in text
            or "coverage cannot be claimed" in text
            or "engineering coverage is partial" in text
            for text in coverage["limitations"]
        )
    return native


CROSS_VIEW_FAILED_IS = (
    "Samanburður milli sjónarhorna á sömu teikningu mistókst"
)


def _assert_pdf_partial(tmp_path: Path, db: Database, run_id: str, marker: str) -> None:
    for kind in ("management", "detailed"):
        text = _build_pdf(tmp_path, db, run_id, kind)
        assert marker.lower() in text.lower(), (kind, marker)
        if kind == "management":
            assert "Hlutaþekja" in text, kind
            assert "Full verkfræðileg þekja" not in text, kind


def _assert_pdf_full(tmp_path: Path, db: Database, run_id: str) -> None:
    for kind in ("management", "detailed"):
        text = _build_pdf(tmp_path, db, run_id, kind)
        assert "Hluta" not in text, kind
        if kind == "management":
            # CR22: a completed rule pass is reported as "engineering rules ran",
            # not as full engineering coverage. The PDF extractor loses some
            # Icelandic glyphs in this label, so match the stable ASCII core.
            assert "reglur keyr" in text, kind
            assert "Full verkfr" not in text, kind



# ---------------------------------------------------------------------------
# 1-3: successful passes keep their existing truth
# ---------------------------------------------------------------------------


def test_completed_cross_view_equal_values_stay_complete(tmp_path):
    db, _cfg, run_id, *_rest = _run_cross(
        tmp_path, size_a=500, size_b=500
    )
    try:
        report = latest_native_dimension_comparison(db, run_id)
        assert report["status"] == "completed"
        assert report["cross_view_status"] == "completed"
        assert report["cross_view_equal_comparisons"] == 2
        assert report["engineering_complete"] is True
        assert cross_view_engineering_gap(report) is None

        contract = build_review_contract(db, run_id)
        native = _assert_coverage(
            contract=contract,
            status="completed",
            overall_status="analyzed_with_no_reportable_findings",
            engineering_rules="complete",
        )
        assert native["engineering_complete"] is True
        assert native["cross_view_engineering_gap"] is None
        assert native["cross_view_limited"] is False

        status = DetectionController(db, _cfg).status(run_id)
        assert status["analysis_coverage"]["engineering_rules"] == "complete"
        assert status["analysis_coverage"]["overall_status"] == (
            "analyzed_with_no_reportable_findings"
        )
        _assert_pdf_full(tmp_path, db, run_id)
    finally:
        db.close()


def test_completed_cross_view_supported_discrepancy_stays_complete(tmp_path):
    db, _cfg, run_id, *_rest = _run_cross(
        tmp_path, size_a=550, size_b=500
    )
    try:
        report = latest_native_dimension_comparison(db, run_id)
        assert report["cross_view_status"] == "completed"
        assert report["cross_view_different_comparisons"] == 2
        assert report["cross_view_findings_inserted"] == 2
        assert report["engineering_complete"] is True

        contract = build_review_contract(db, run_id)
        native = _assert_coverage(
            contract=contract,
            status="completed",
            overall_status="analyzed_with_findings",
            engineering_rules="complete",
        )
        assert native["cross_view_different_comparisons"] == 2
        assert contract["counts"]["total"] == 2
        _assert_pdf_full(tmp_path, db, run_id)
    finally:
        db.close()


def test_completed_cross_view_quarantine_stays_partial_but_not_failed(tmp_path):
    db, _cfg, run_id, *_rest = _run_cross(
        tmp_path, size_a=500, size_b=550, include_note=False
    )
    try:
        report = latest_native_dimension_comparison(db, run_id)
        assert report["status"] == "completed"
        assert report["cross_view_status"] == "completed"
        assert report["cross_view_quarantined_candidates"] == 2
        assert report["engineering_complete"] is False
        assert cross_view_engineering_gap(report) is None

        contract = build_review_contract(db, run_id)
        native = _assert_coverage(
            contract=contract,
            status="completed",
            overall_status="partially_analyzed",
            engineering_rules="partial",
        )
        assert native["cross_view_engineering_gap"] is None
        assert native["cross_view_limited"] is True
        limits = " ".join(contract["analysis_coverage"]["limitations"])
        assert "quarantined" in limits
        _assert_pdf_partial(tmp_path, db, run_id, "einangruð")
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 4-6: failed / stopped / interrupted passes cannot claim complete coverage
# ---------------------------------------------------------------------------


def test_failed_cross_view_with_no_findings_cannot_claim_complete_coverage(
    tmp_path, monkeypatch
):
    db, cfg, run_id, *_rest = _run_cross(tmp_path, size_a=500, size_b=500)
    try:
        _inject_failure(monkeypatch)
        _rerun_detection(db, cfg, run_id)

        report = latest_native_dimension_comparison(db, run_id)
        assert report["status"] == "completed"
        assert report["cross_view_status"] == "failed"
        assert report["engineering_complete"] is False
        assert report["cross_view_limited"] is True
        assert cross_view_engineering_gap(report) == "failed"
        assert "injected cross-view adapter failure" in report["cross_view_reason"]

        contract = build_review_contract(db, run_id)
        native = _assert_coverage(
            contract=contract,
            status="completed",
            overall_status="partially_analyzed",
            engineering_rules="partial",
        )
        assert native["engineering_complete"] is False
        assert native["cross_view_engineering_gap"] == "failed"
        assert native["cross_view_limited"] is True
        assert contract["counts"]["total"] == 0
        limits = " ".join(contract["analysis_coverage"]["limitations"])
        assert "cross-view comparison pass failed" in limits
        assert "injected cross-view adapter failure" in limits
        notes = " ".join(contract["notes"])
        assert "cross-view comparison FAILED" in notes

        status = DetectionController(db, cfg).status(run_id)
        assert status["analysis_coverage"]["overall_status"] == (
            "partially_analyzed"
        )
        assert status["analysis_coverage"]["engineering_rules"] == "partial"
        assert any(
            "cross-view comparison pass failed" in text
            for text in status["analysis_coverage"]["limitations"]
        )

        _assert_pdf_partial(
            tmp_path,
            db,
            run_id,
            CROSS_VIEW_FAILED_IS,
        )
    finally:
        db.close()


def test_failed_cross_view_preserves_persisted_comparisons_and_findings(
    tmp_path, monkeypatch
):
    db, cfg, run_id, *_rest = _run_cross(tmp_path, size_a=550, size_b=500)
    try:
        before = latest_native_dimension_comparison(db, run_id)
        assert before["cross_view_findings_inserted"] == 2

        _inject_failure(monkeypatch)
        _rerun_detection(db, cfg, run_id)

        report = latest_native_dimension_comparison(db, run_id)
        assert report["cross_view_status"] == "failed"
        assert report["engineering_complete"] is False

        # The failed pass does not delete the persisted finding rows or the
        # human-review surface, and it does not fabricate a new finding.
        rows = db.conn.execute(
            "SELECT COUNT(*) n FROM visual_findings WHERE run_id = ?", (run_id,)
        ).fetchone()["n"]
        assert rows == 2

        contract = build_review_contract(db, run_id)
        native = _assert_coverage(
            contract=contract,
            status="completed",
            overall_status="partially_analyzed",
            engineering_rules="partial",
        )
        assert native["engineering_complete"] is False
        assert contract["counts"]["total"] == 2
        assert len(contract["findings"]) == 2
        # The failure is a coverage limitation, not a fabricated finding.
        assert any(
            "cross-view comparison FAILED" in note for note in contract["notes"]
        )

        # A failed cross-view pass does not turn the whole execution into a
        # failed run; it withholds the complete-coverage claim.
        assert contract["run"]["status"] == "completed"
        _assert_pdf_partial(
            tmp_path,
            db,
            run_id,
            CROSS_VIEW_FAILED_IS,
        )
    finally:
        db.close()


@pytest.mark.parametrize("lifecycle", ["stopped", "interrupted"])
def test_stopped_or_interrupted_cross_view_preserves_lifecycle(
    tmp_path, monkeypatch, lifecycle
):
    db, cfg, run_id, *_rest = _run_cross(tmp_path, size_a=550, size_b=500)
    try:
        monkeypatch.setattr(ndc, "_run_cross_view_pass", _stopped_cross_view(lifecycle))
        _rerun_detection(db, cfg, run_id)

        report = latest_native_dimension_comparison(db, run_id)
        assert report["status"] == "completed"
        assert report["cross_view_status"] == lifecycle
        assert report["engineering_complete"] is False
        assert report["cross_view_limited"] is True
        assert cross_view_engineering_gap(report) == lifecycle
        assert lifecycle in report["cross_view_reason"].lower()


        contract = build_review_contract(db, run_id)
        native = _assert_coverage(
            contract=contract,
            status="completed",
            overall_status="partially_analyzed",
            engineering_rules="partial",
        )
        assert native["cross_view_status"] == lifecycle
        assert native["cross_view_engineering_gap"] == lifecycle
        limits = " ".join(contract["analysis_coverage"]["limitations"])
        assert f"was {lifecycle}" in limits

        marker = {
            "stopped": "stöðvaðist",
            "interrupted": "rofnaði",
        }[lifecycle]
        _assert_pdf_partial(
            tmp_path,
            db,
            run_id,
            f"Samanburður milli sjónarhorna á sömu teikningu {marker}",
        )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 7-9: inapplicable, legacy and mixed V1/V2 runs
# ---------------------------------------------------------------------------


def test_inapplicable_cross_view_does_not_fail_the_review(tmp_path):
    case = tmp_path / "single-view"
    case.mkdir()
    db, _cfg, run_id, *_rest = run_ocr_pdf_run(
        case,
        {
            "single.pdf": lambda path: build_tagged_column_pdf(
                path, number="21031-TC-902-20000-1-00-A41", size=500
            )
        },
        engine_for=lambda _rel, _builder: FakeOcrEngine(
            number="", absolute_lines=()
        ),
        detect=True,
    )
    try:
        report = latest_native_dimension_comparison(db, run_id)
        assert report["status"] == "completed"
        assert report["cross_view_status"] == "not_applicable"
        # There is no related page pair at all, so there is nothing to compare;
        # absence of a comparison is not an engineering gap here.
        assert report["engineering_complete"] is True
        assert cross_view_engineering_gap(report) is None

        contract = build_review_contract(db, run_id)
        native = _assert_coverage(
            contract=contract,
            status="completed",
            overall_status="analyzed_with_no_reportable_findings",
            engineering_rules="complete",
        )
        assert native["cross_view_engineering_gap"] is None
        assert native["cross_view_limited"] is False
        limits = " ".join(contract["analysis_coverage"]["limitations"])
        assert "cross-view comparison pass failed" not in limits
        _assert_pdf_full(tmp_path, db, run_id)
    finally:
        db.close()


def test_legacy_completed_run_without_cross_view_metadata_stays_complete(tmp_path):
    # A genuine pre-Core-3A report has page-level V1 comparisons/findings but no
    # cross_view_* keys at all. It must stay neutral, not be read as a failure.
    db, cfg, run_id, *_rest = _tagged_pair(tmp_path)
    db.close()
    db = Database(cfg.db_path)
    try:
        report = dict(latest_native_dimension_comparison(db, run_id))
        assert report["status"] == "completed"
        assert report["different_comparisons"] == 2
        legacy = {
            key: value
            for key, value in report.items()
            if not key.startswith("cross_view")
        }
        assert "cross_view_status" not in legacy
        db.add_event(
            run_id,
            NATIVE_DIMENSION_COMPARISON_EVENT_KIND,
            json.dumps(legacy, sort_keys=True, ensure_ascii=False),
        )

        latest = latest_native_dimension_comparison(db, run_id)
        assert latest is not None
        assert "cross_view_status" not in latest
        assert cross_view_engineering_gap(latest) is None

        contract = build_review_contract(db, run_id)
        native = _assert_coverage(
            contract=contract,
            status="completed",
            overall_status="analyzed_with_findings",
            engineering_rules="complete",
        )
        assert native.get("cross_view_status") is None
        assert native["cross_view_engineering_gap"] is None
        assert native["engineering_complete"] is True
        assert contract["counts"]["current"] == 2
        notes = " ".join(contract["notes"])
        assert "cross-view comparison FAILED" not in notes
        _assert_pdf_full(tmp_path, db, run_id)
    finally:
        db.close()


def test_failed_cross_view_alongside_completed_v1_and_v2_work(tmp_path, monkeypatch):
    db, cfg, run_id, *_rest = _tagged_pair(tmp_path)
    db.close()
    db = Database(cfg.db_path)
    try:
        # Complete V1 page-level work is already persisted (two findings).
        before = latest_native_dimension_comparison(db, run_id)
        assert before["status"] == "completed"
        assert before["different_comparisons"] == 2

        _inject_failure(monkeypatch)
        _rerun_detection(db, cfg, run_id)

        contract = build_review_contract(db, run_id)
        native = _assert_coverage(
            contract=contract,
            status="completed",
            overall_status="partially_analyzed",
            engineering_rules="partial",
        )
        assert native["cross_view_engineering_gap"] == "failed"
        # The completed page-level V1 findings remain part of the review.
        assert contract["counts"]["total"] == 2
        assert contract["counts"]["current"] == 2
        _assert_pdf_partial(
            tmp_path,
            db,
            run_id,
            CROSS_VIEW_FAILED_IS,
        )
    finally:
        db.close()

    # A successfully completed V2 pass must not repair the cross-view gap in the
    # coverage projection or the PDF label.
    _pipeline(
        cfg.data_dir,
        run_id,
        "visual",
        "--analysis-mode",
        "v2_engineering",
        "--phase",
        "full",
        "--v2-localized-escalation",
    )
    db = Database(cfg.db_path)
    try:
        contract = build_review_contract(db, run_id)
        assert contract["analysis_mode"]["mode"] == "v2_engineering"
        assert contract["analysis_coverage"]["overall_status"] == "partially_analyzed"
        assert contract["analysis_coverage"]["engineering_rules"] == "partial"
        assert (
            contract["native_dimension_comparison"]["cross_view_engineering_gap"]
            == "failed"
        )
        _assert_pdf_partial(
            tmp_path,
            db,
            run_id,
            CROSS_VIEW_FAILED_IS,
        )
    finally:
        db.close()

