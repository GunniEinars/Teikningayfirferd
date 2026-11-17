"""EV-15B-3a — the standard report fixtures in Icelandic and English.

Icelandic: the extracted text of both report kinds is byte-identical to the golden
captured before the conversion (clock/run-id tokens normalised). English: the converted
finding text, limitations and execution status render English; findings without a stored
message stay Icelandic and are counted once in a notice.
"""
from __future__ import annotations

import json

import fitz

from bim_engine import report_pdf as rp
from bim_engine.messages import cat_rules as RL, flush_pending
from tests._ev15b3a_capture import _report_cases
from tests._msg_golden import GOLDEN_DIR
from tests.test_phase5d_report import _detection, _finding, _make_env, _populated_db

GOLDEN = "ev15b3a_report_is.json"
GENERATED_AT = "2026-01-01T00:00:00+00:00"


def _pdf_text(path) -> str:
    doc = fitz.open(path)
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def test_icelandic_report_text_is_unchanged(tmp_path):
    expected = json.loads((GOLDEN_DIR / GOLDEN).read_text(encoding="utf-8"))
    produced = _report_cases(tmp_path)
    assert set(produced) == set(expected)
    for name, pages in expected.items():
        assert produced[name], name
        assert produced[name] == pages, f"Icelandic report text changed: {name}"


def _mixed_text_db(tmp_path):
    """One finding with stored English messages, one analysed without them."""
    db, cfg, src, sheet, puid = _make_env(tmp_path)
    _detection(db, "det-1")
    title = RL.A1_TITLE().icelandic()
    summary = RL.A1_SUMMARY(drawing="A41", filename="a.pdf", titleblock="b.pdf").icelandic()
    detail = RL.A1_DETAIL(
        path="a.pdf", drawing="A41", filename="a.pdf", titleblock="b.pdf"
    ).icelandic()
    with db.transaction() as cur:
        flush_pending(cur, db)
    _finding(
        db,
        "translated",
        "det-1",
        review_status="accepted",
        title=title,
        summary=summary,
        detail=detail,
    )
    _finding(db, "plain", "det-1", review_status="accepted")
    return db, cfg, src, sheet, puid


def test_english_report_uses_english_finding_text_and_limitations(tmp_path):
    db, _cfg, _src, _sheet, _puid = _mixed_text_db(tmp_path)
    out = tmp_path / "en.pdf"
    try:
        data = rp.collect_report_data(
            db,
            "run-1",
            rp.ReportOptions(scope="all", locale="en", generated_at=GENERATED_AT),
        )
        assert data["scope"]["locale"] == "en"
        assert data["english_text_included"] == {
            "findings": 2,
            "english_complete": 1,
            "english_partial": 0,
            "icelandic_only": 1,
        }
        # The contract's own English block is carried beside the report-scope counts.
        assert data["english_text"]["findings"] == 2
        assert data["english_text"]["english_complete"] == 1
        assert data["english_text"]["icelandic_only"] == 1
        by_seed = {item["title_is"]: item for item in data["included"]}
        translated = next(
            item
            for title, item in by_seed.items()
            if title == RL.A1_TITLE().render("is")
        )
        assert translated["title_en"] == RL.A1_TITLE().render("en")
        assert translated["summary_en"].startswith("The drawing identity")
        plain = next(item for item in data["included"] if item["title_en"] is None)
        assert plain["title_is"] == "Titill"

        rp.build_review_report_pdf(
            db,
            "run-1",
            options=rp.ReportOptions(
                scope="all",
                locale="en",
                include_evidence=False,
                generated_at=GENERATED_AT,
            ),
            output_path=out,
        )
    finally:
        db.close()

    text = _pdf_text(out)
    # Converted finding text.
    assert "Inconsistent drawing identity (file name versus title block)" in text
    assert "The drawing identity A41 is inconsistent" in text
    # The finding with no stored message is shown in Icelandic and counted once.
    assert "Titill" in text
    assert "English text is available for 1 of 2 findings in this report" in text
    assert "the remaining 1 finding(s) are shown wholly or partly in Icelandic" in text
    # Converted limitations: English present, the Icelandic originals absent.
    assert "The report reflects only what is recorded in the project database" in text
    assert "The analysis engine's findings are proposals built from local" in text
    assert "Skýrslan endurspeglar eingöngu" not in text
    assert "Niðurstöður greiningarvélarinnar eru tillögur" not in text
    assert rp.REPORT_VERSION == "1.5.43"


def test_english_management_labels_are_localised(tmp_path):
    db, _cfg, _src, _sheet, _puid, _ids = _populated_db(tmp_path)
    out = tmp_path / "en-management.pdf"
    try:
        rp.build_review_report_pdf(
            db,
            "run-1",
            options=rp.ReportOptions(
                report_kind="management",
                scope="all",
                locale="en",
                include_evidence=False,
                generated_at=GENERATED_AT,
            ),
            output_path=out,
        )
        doc = fitz.open(out)
        try:
            # EV-15B-3a does not add a PDF /Lang marker: the module never set metadata.
            assert doc.xref_get_key(doc.pdf_catalog(), "Lang")[0] == "null"
        finally:
            doc.close()
    finally:
        db.close()
    text = _pdf_text(out)
    assert "Incomplete or partial" in text
    assert "Coverage not assessed" in text
    assert "Local analysis; no visual AI run recorded" in text
    assert "Ólokið eða hluta" not in text
    assert "Þekja ekki metin" not in text
    assert "Staðbundin greining; engin sjónræn AI-keyrsla skráð" not in text


def test_icelandic_collection_adds_no_english_output(tmp_path):
    """The default locale keeps the Icelandic PDF text; English fields are data only."""
    db, _cfg, _src, _sheet, _puid, _ids = _populated_db(tmp_path)
    try:
        data = rp.collect_report_data(db, "run-1", rp.ReportOptions(scope="all"))
    finally:
        db.close()
    assert data["scope"]["locale"] == "is"
    assert all(item["title_en"] is None for item in data["included"])
    assert data["english_text_included"]["icelandic_only"] == len(data["included"])


