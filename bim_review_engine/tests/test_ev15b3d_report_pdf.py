"""EV-15B-3d — the standard report fixtures in Icelandic and English.

Icelandic: the extracted text of both report kinds is byte-identical to the
golden captured before the conversion. English: the management report, the AI
section and the report chrome render English; the management report states the
same claims as the Icelandic.
"""
from __future__ import annotations

import json

import fitz

from bim_engine import report_pdf as rp
from tests._ev15b3a_capture import _report_cases
from tests._msg_golden import GOLDEN_DIR
from tests.test_phase5d_report import _populated_db

GOLDEN = "ev15b3d_report_is.json"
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


def _render(tmp_path, locale: str, kind: str):
    db, _cfg, _src, _sheet, _puid, _ids = _populated_db(tmp_path / locale)
    try:
        data = rp.collect_report_data(
            db,
            "run-1",
            rp.ReportOptions(
                scope="all", locale=locale, include_evidence=False,
                include_history=True, generated_at=GENERATED_AT,
            ),
        )
    finally:
        db.close()
    options = rp.ReportOptions(
        scope="all", locale=locale, include_evidence=False, include_history=True,
        report_kind=kind, generated_at=GENERATED_AT,
    )
    doc = rp.render_report(data, options, rp.Fonts(), None)
    path = tmp_path / f"{kind}-{locale}.pdf"
    doc.save(str(path))
    doc.close()
    return " ".join(_pdf_text(path).split()), path


def test_english_management_report_is_english(tmp_path):
    text, path = _render(tmp_path, "en", "management")
    for phrase in (
        "TEIKNINGAYFIRFERÐ — ANALYSIS OVERVIEW",
        "Management overview of a local drawing-set analysis",
        "Analysis overview",
        "Zero suggestions is not a clean engineering review",
        "Results of the engineering comparison",
        "What the analysis could not confirm",
        "An engineer must review every finding",
        "Page 1 of",
    ):
        assert phrase in text, phrase
    for icelandic in (
        "Yfirlit greiningar",
        "Niðurstöður verkfræðilegs samanburðar",
        "Það sem greiningin gat ekki staðfesta",
        "Verkfræðingur verður að yfirfara",
        "Bls. 1 af",
    ):
        assert icelandic not in text, icelandic
    doc = fitz.open(path)
    try:
        assert doc.xref_get_key(doc.pdf_catalog(), "Lang")[0] == "null"
    finally:
        doc.close()


def test_english_detailed_report_ai_and_footer(tmp_path):
    text, _path = _render(tmp_path, "en", "detailed")
    assert "Origin of results" in text
    assert "DeepSeek service" in text
    assert "Analysis mode" in text
    assert "Model observations" in text
    assert "Conclusion" in text
    assert "Page 1 of" in text
    assert "Greining: " not in text
    assert "Bls. " not in text


def test_icelandic_detailed_report_keeps_the_ai_and_footer_wording(tmp_path):
    text, _path = _render(tmp_path, "is", "detailed")
    assert "Uppruni niðurstaðna" in text
    assert "Greiningarhamur" in text
    assert "Líkanathuganir" in text
    assert "Ályktun" in text
    assert "Bls. 1 af" in text
