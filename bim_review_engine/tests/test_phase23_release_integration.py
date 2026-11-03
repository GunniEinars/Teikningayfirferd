"""Phase 23 release integration regressions.

These tests guard the two release-critical additions:
* the installed product can project the accepted Phase 22 reference review;
* the two report experiences both render real package evidence;
* the authorized live provider uses task-specific output budgets instead of a
  fixed 4096-token ceiling that truncates dense JSON responses.
"""

from __future__ import annotations

import sys
from pathlib import Path

import fitz

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bim_engine import report_pdf  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.v2_live_consent import (  # noqa: E402
    DEFAULT_LIVE_MAX_OUTPUT_TOKENS,
    V2LiveConsent,
    V2LiveScope,
    build_live_provider,
)
from bim_engine.constants import VTASK_REGION_DISCOVERY, VTASK_TILE  # noqa: E402
from bim_engine.vision import resolve_max_output_tokens  # noqa: E402
from tests.test_phase22_bridge import _seed  # noqa: E402
from tests.test_phase5d_report import _populated_db  # noqa: E402


def _page_texts(path: Path) -> list[str]:
    doc = fitz.open(str(path))
    try:
        return [doc[i].get_text() for i in range(doc.page_count)]
    finally:
        doc.close()


def _text(path: Path) -> str:
    return "\n".join(_page_texts(path))


def test_live_provider_default_defers_to_task_specific_output_budget(monkeypatch):
    assert DEFAULT_LIVE_MAX_OUTPUT_TOKENS is None
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key-not-used")
    consent = V2LiveConsent(
        authorization_id="test-authorization",
        source_sha256=frozenset({"a" * 64}),
        scope=V2LiveScope(),
        max_requests=1,
    )
    session = build_live_provider(consent)
    assert session.vision_config.max_output_tokens is None
    # Dense reads get their documented task budgets, not 4096.
    assert resolve_max_output_tokens("page_overview", None) >= 8192
    assert resolve_max_output_tokens(VTASK_REGION_DISCOVERY, None) >= 8192
    assert resolve_max_output_tokens(VTASK_TILE, None) >= 8192


def test_both_report_kinds_include_package_review_from_same_run(tmp_path):
    data_dir, run_id = _seed(tmp_path)
    db = Database(data_dir / "bim_review.sqlite3")
    try:
        management = report_pdf.build_review_report_pdf(
            db,
            run_id,
            options=report_pdf.ReportOptions(
                scope="all",
                include_evidence=False,
                report_kind=report_pdf.REPORT_KIND_MANAGEMENT,
                template="verkis",
            ),
            output_path=tmp_path / "management.pdf",
        )
        detailed = report_pdf.build_review_report_pdf(
            db,
            run_id,
            options=report_pdf.ReportOptions(
                scope="all",
                include_evidence=False,
                report_kind=report_pdf.REPORT_KIND_DETAILED,
                template="verkis",
            ),
            output_path=tmp_path / "detailed.pdf",
        )
    finally:
        db.close()

    assert management.report_kind == "management"
    assert detailed.report_kind == "detailed"
    management_pages = _page_texts(tmp_path / "management.pdf")
    detailed_pages = _page_texts(tmp_path / "detailed.pdf")
    management_text = "\n".join(management_pages)
    detailed_text = "\n".join(detailed_pages)
    assert "Yfirlit greiningar" in management_text
    assert "Ítarleg greinargerð" in detailed_text
    assert "Teikningasafn og pakkaþekja" in management_text
    assert "Teikningasafn og tilvísanir" in detailed_text
    for pages, expected_pages in (
        (management_pages, management.page_count),
        (detailed_pages, detailed.page_count),
    ):
        assert len(pages) == expected_pages
        for index, page_text in enumerate(pages):
            # Per-page proof: a footer missing from any single page fails.
            assert f"Bls. {index + 1} af {expected_pages}" in page_text
    assert "Allir tilvísunarhópar" in detailed_text
    assert "Allir tilvísunarhópar" not in management_text


def test_management_counts_reconcile_with_selected_scope(tmp_path):
    """The narrative must count the selected findings, not every stored group."""
    db, cfg, src, sheet, puid, ids = _populated_db(tmp_path)
    try:
        confirmed = report_pdf.collect_report_data(
            db, "run-1", report_pdf.ReportOptions(scope="confirmed", include_evidence=False)
        )
        all_scope = report_pdf.collect_report_data(
            db, "run-1", report_pdf.ReportOptions(scope="all", include_evidence=False)
        )
        confirmed_counts = report_pdf._finding_counts(confirmed)
        all_counts = report_pdf._finding_counts(all_scope)
        assert confirmed_counts["total"] == len(confirmed["included"])
        assert all_counts["total"] == len(all_scope["included"])
        assert confirmed_counts["total"] < all_counts["total"]
        confirmed_categories = {row["category"] for row in report_pdf._finding_category_rows(confirmed)}
        all_categories = {row["category"] for row in report_pdf._finding_category_rows(all_scope)}
        def eligible(data):
            return sum(
                1 for item in data["included"]
                if str(item.get("group") or item.get("review_status") or "").lower()
                in ("unreviewed", "investigation", "confirmed")
            )

        assert sum(row["count"] for row in report_pdf._finding_category_rows(confirmed)) == eligible(confirmed)
        assert sum(row["count"] for row in report_pdf._finding_category_rows(all_scope)) == eligible(all_scope)
        assert confirmed_categories <= all_categories
        assert all_categories
        # The rendered narrative must reconcile with the cover, including stale
        # selected findings (not only open/confirmed/rejected).
        rendered = report_pdf.build_review_report_pdf(
            db,
            "run-1",
            options=report_pdf.ReportOptions(
                scope="all", include_evidence=False,
                report_kind=report_pdf.REPORT_KIND_MANAGEMENT,
            ),
            output_path=tmp_path / "management-scope.pdf",
        )
        text = " ".join(_text(tmp_path / "management-scope.pdf").split())
        assert f"{all_counts['total']} niðurstöður eru í þessari skýrslu" in text
        stale_word = "úreltur" if all_counts["stale"] == 1 else "úreltar"
        assert f"{all_counts['stale']} {stale_word}" in text
    finally:
        db.close()
