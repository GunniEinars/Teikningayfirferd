"""Deterministic-first terminology regression for the PDF reports.

An explicitly enabled external provider may still be disclosed, but a normal
deterministic run must not describe its findings as AI proposals or make AI
reading look like part of the analysis path.
"""
from __future__ import annotations

from pathlib import Path

from bim_engine.report_pdf import GROUP_NOTE_IS


def test_unreviewed_group_note_is_origin_neutral() -> None:
    note = GROUP_NOTE_IS["unreviewed"]
    assert "gervigreind" not in note.lower()
    assert "EKKI staðfestar" in note
    assert "Uppruni einstakra" in note
    assert "vélrænar reglur" not in note


def test_limitations_do_not_flatten_provider_findings_into_local_origin() -> None:
    from bim_engine.report_pdf import _limitations

    local = _limitations({"ai": {"provider_used": False}, "review_history": {}})
    provider = _limitations(
        {
            "ai": {"provider_used": True, "visual_findings": 2},
            "review_history": {},
        }
    )
    local_line = next(line for line in local if line.startswith("Niðurstöður greiningarvélarinnar"))
    provider_line = next(
        line for line in provider if line.startswith("Niðurstöður greiningarvélarinnar")
    )
    assert "líkantillögum" not in local_line
    assert "líkantillögum" in provider_line
    assert "upprunahluta" in provider_line


def test_origin_section_heading_is_neutral() -> None:
    from bim_engine.messages import cat_report_ai as RAI

    source = (
        Path(__file__).resolve().parents[1] / "bim_engine" / "report_pdf.py"
    ).read_text(encoding="utf-8")
    # EV-15B-3d: the heading now comes from the catalogue; its Icelandic value is
    # still the neutral "Uppruni niðurstaðna".
    assert "w.heading(_msg(RAI.HEADING))" in source
    assert 'w.heading("Gervigreind og uppruni niðurstaðna")' not in source
    assert RAI.HEADING().render("is") == "Uppruni niðurstaðna"
    assert RAI.HEADING().render("en") == "Origin of results"
