"""Tests for drawing identity extraction (filename + title block + disagreement)."""

from __future__ import annotations

from bim_engine.drawing_identity import build_identity, filename_identifier
from bim_engine.profiles import TEKLA_IS
from bim_engine.textgroups import SpanRef, group_text_runs
from tests._seed import span, title_block_spans

W, H = 2384.0, 1684.0


def _runs(spans):
    refs = [
        SpanRef(
            block_no=s["block_no"], line_no=s["line_no"], span_no=s["span_no"],
            text=s["text"], x0=s["x0"], y0=s["y0"], x1=s["x1"], y1=s["y1"],
            font=s["font"], size=s["size"], direction_x=1.0, direction_y=0.0,
        )
        for s in spans
    ]
    return group_text_runs(refs, TEKLA_IS)


def test_filename_identifier():
    assert filename_identifier("77031-TC-902-20000-1-00-A41.pdf", TEKLA_IS) == "77031-TC-902-20000-1-00-A41"
    assert filename_identifier("some/other/path/77031-TC-902-20000-3-ZZ-020.PDF", TEKLA_IS) == "77031-TC-902-20000-3-ZZ-020"
    assert filename_identifier("random_name.pdf", TEKLA_IS) is None


def test_identity_agree():
    tb = title_block_spans("77031-TC-902-20000-1-00-A41", title="TC00 - Svæði A41", dtype="Burðarvirki", category="Grunnmynd")
    ident = build_identity("p" * 64, "77031-TC-902-20000-1-00-A41.pdf", _runs(tb), TEKLA_IS, W, H)
    assert ident.agreement == "agree"
    assert ident.full_identifier == "77031-TC-902-20000-1-00-A41"
    assert ident.drawing_type == "Burðarvirki"
    assert ident.drawing_title == "TC00 - Svæði A41"
    assert ident.drawing_category == "Grunnmynd"
    assert ident.scale == "1:50"
    assert ident.discipline == "90200"
    assert ident.revision_issue == "T01"


def test_identity_disagreement_preserves_both():
    # Filename says ...-1-00-A41, title block says ...-1-00-A42
    tb = title_block_spans("77031-TC-902-20000-1-00-A42")
    ident = build_identity("p" * 64, "77031-TC-902-20000-1-00-A41.pdf", _runs(tb), TEKLA_IS, W, H)
    assert ident.agreement == "disagree"
    assert ident.filename_identifier == "77031-TC-902-20000-1-00-A41"
    assert ident.titleblock_identifier == "77031-TC-902-20000-1-00-A42"
    assert ident.evidence["agreement"] == "disagree"


def test_identity_filename_only_when_no_titleblock():
    runs = _runs([span("notes", 100, 100, 140, 112, 10)])
    ident = build_identity("p" * 64, "77031-TC-902-20000-1-00-A41.pdf", runs, TEKLA_IS, W, H)
    assert ident.agreement == "filename_only"
    assert ident.full_identifier == "77031-TC-902-20000-1-00-A41"
    assert ident.titleblock_identifier is None


def test_identity_titleblock_only_when_filename_has_no_id():
    tb = title_block_spans("77031-TC-902-20000-3-ZZ-020")
    ident = build_identity("p" * 64, "random.pdf", _runs(tb), TEKLA_IS, W, H)
    assert ident.agreement == "titleblock_only"
    assert ident.full_identifier == "77031-TC-902-20000-3-ZZ-020"


def test_identity_none_when_neither_source_has_an_id():
    runs = _runs([span("nothing here", 100, 100, 200, 112, 10)])
    ident = build_identity("p" * 64, "random.pdf", runs, TEKLA_IS, W, H)
    assert ident.agreement == "none"
    assert ident.full_identifier is None
