"""EV-1A test: one printed number is changed in place and nothing else moves.

Builds a PDF in code, changes one span, then asserts that the changed value is
native text at the same baseline, every other span is unchanged, and pixels
outside the target region are identical.
"""

from __future__ import annotations

import sys
from pathlib import Path

import fitz

TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import mutate_pdf  # noqa: E402


def _build_pdf(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), "1000", fontsize=12)
    page.insert_text((72, 108), "2000", fontsize=12)
    page.insert_text((72, 144), "NORTH ELEVATION", fontsize=10)
    doc.save(str(path))
    doc.close()


def _span(page: "fitz.Page", text: str) -> fitz.Rect:
    for block in page.get_text("dict").get("blocks", []):
        if int(block.get("type", -1)) != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                if (span.get("text") or "").strip() == text:
                    return fitz.Rect(span["bbox"])
    raise AssertionError(f"span not found in synthetic PDF: {text}")


def test_replace_native_text_preserves_position_and_other_pixels(tmp_path: Path) -> None:
    source = tmp_path / "in.pdf"
    target = tmp_path / "out.pdf"
    _build_pdf(source)

    with fitz.open(str(source)) as doc:
        original_bbox = _span(doc[0], "1000")
        original_words = doc[0].get_text("words")

    result = mutate_pdf.replace_native_text(
        source,
        target,
        0,
        list(original_bbox),
        "1000",
        "1001",
        font_dir=tmp_path / "fonts",
    )

    assert result.success is True
    assert result.edit_saved is True
    assert result.font_kept is True
    assert result.native_text_found is True
    assert result.bbox_close is True
    assert result.bbox_after is not None
    for before, after in zip(
        (original_bbox.x0, original_bbox.y0, original_bbox.x1, original_bbox.y1),
        result.bbox_after,
    ):
        assert abs(before - after) <= 2.0
    assert result.pixels_only_in_region is True
    assert result.engine_text_found is True
    assert result.failure_reason is None

    with fitz.open(str(target)) as doc:
        page = doc[0]
        words = page.get_text("words")
        texts = [word[4] for word in words]
        assert "1001" in texts
        assert "1000" not in texts
        assert "2000" in texts
        assert "NORTH" in texts
        assert "ELEVATION" in texts
        # Everything except the changed number keeps the same text and geometry
        # (block/line/word indices may be renumbered by the edit).
        before_words = [word[0:5] for word in original_words if word[4] != "1000"]
        after_words = [word[0:5] for word in words if word[4] != "1001"]
        assert before_words == after_words
        assert _span(page, "1001") is not None


def test_numeric_mutation_keeps_length_and_changes_value() -> None:
    assert mutate_pdf._mutate_numeric("1000") == "1001"
    assert mutate_pdf._mutate_numeric("+41.000") == "+41.001"
    assert mutate_pdf._mutate_numeric("40 mm") == "41 mm"
    assert len(mutate_pdf._mutate_numeric("1250")) == len("1250")
    assert mutate_pdf._mutate_numeric("no digits") is None
