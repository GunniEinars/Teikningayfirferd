"""Tests for deterministic PDF text and geometry extraction."""

from __future__ import annotations

from bim_engine import extraction
from bim_engine.constants import PAGE_ALTERNATIVE_REQUIRED, PAGE_EXTRACTED
from tests._pdfgen import make_corrupt_pdf, make_encrypted_pdf, make_pdf, marker_text


def _open(path):
    return extraction.open_document(str(path))


def test_single_page_text_and_bbox(tmp_path):
    p = make_pdf(tmp_path / "one.pdf", [{"text": marker_text(1), "width": 595, "height": 842}])
    info = extraction.read_document_info(str(p))
    assert info.valid and info.page_count == 1 and info.is_pdf
    doc = _open(p)
    try:
        pe = extraction.extract_page(doc, 0)
    finally:
        doc.close()
    assert pe.char_count > 0
    assert pe.text_block_count >= 1
    assert pe.spans
    span = pe.spans[0]
    assert "77031-TC-902" in "".join(s.text for s in pe.spans)
    # bbox preserved and inside the page rectangle
    assert span.x0 <= span.x1 and span.y0 <= span.y1
    assert 0 <= span.x0 and span.x1 <= pe.rect[2] + 1
    assert span.font is not None and span.size and span.size > 0
    assert pe.status == PAGE_EXTRACTED
    assert pe.requires_alternative is False


def test_multipage_counts(tmp_path):
    p = make_pdf(
        tmp_path / "multi.pdf",
        [{"text": marker_text(1)}, {"text": marker_text(2)}, {"text": marker_text(3)}],
    )
    info = extraction.read_document_info(str(p))
    assert info.page_count == 3
    doc = _open(p)
    try:
        chars = [extraction.extract_page(doc, i).char_count for i in range(3)]
    finally:
        doc.close()
    assert all(c > 0 for c in chars)


def test_rotation_is_recorded_and_swaps_rect(tmp_path):
    p = make_pdf(
        tmp_path / "rot.pdf",
        [{"text": marker_text(1), "width": 841, "height": 594, "rotation": 90}],
    )
    doc = _open(p)
    try:
        pe = extraction.extract_page(doc, 0)
    finally:
        doc.close()
    assert pe.rotation == 90
    # mediabox is unrotated (841x594); the page rect is swapped (594x841)
    assert round(pe.mediabox[2]) == 841 and round(pe.mediabox[3]) == 594
    assert round(pe.rect[2]) == 594 and round(pe.rect[3]) == 841
    assert pe.char_count > 0


def test_cropbox_and_mediabox_distinct(tmp_path):
    p = make_pdf(
        tmp_path / "crop.pdf",
        [{"width": 300, "height": 300, "cropbox": (10, 10, 200, 200)}],
    )
    doc = _open(p)
    try:
        pe = extraction.extract_page(doc, 0)
    finally:
        doc.close()
    assert tuple(round(v) for v in pe.mediabox) == (0, 0, 300, 300)
    assert tuple(round(v) for v in pe.cropbox) == (10, 10, 200, 200)
    assert tuple(round(v) for v in pe.rect) == (0, 0, 190, 190)


def test_empty_page_requires_alternative(tmp_path):
    p = make_pdf(tmp_path / "empty.pdf", [{}])
    doc = _open(p)
    try:
        pe = extraction.extract_page(doc, 0)
    finally:
        doc.close()
    assert pe.char_count == 0
    assert pe.requires_alternative is True
    assert pe.status == PAGE_ALTERNATIVE_REQUIRED
    assert pe.warnings


def test_insufficient_text_threshold(tmp_path):
    p = make_pdf(tmp_path / "tiny.pdf", [{"text": "ab"}])
    doc = _open(p)
    try:
        pe = extraction.extract_page(doc, 0, min_native_text_chars=20)
    finally:
        doc.close()
    assert pe.requires_alternative is True


def test_corrupt_pdf_reported(tmp_path):
    p = tmp_path / "corrupt.pdf"
    make_corrupt_pdf(p)
    info = extraction.read_document_info(str(p))
    assert info.valid is False
    assert info.error_type == "open_failed"
    assert info.error


def test_encrypted_pdf_reported_with_page_count(tmp_path):
    p = tmp_path / "secret.pdf"
    make_encrypted_pdf(p)
    info = extraction.read_document_info(str(p))
    assert info.valid is False
    assert info.error_type == "password_protected"
    assert info.needs_pass is True
    assert info.page_count == 1


def test_span_metadata_fields_present(tmp_path):
    p = make_pdf(tmp_path / "meta.pdf", [{"text": marker_text(4), "fontsize": 18}])
    doc = _open(p)
    try:
        pe = extraction.extract_page(doc, 0)
    finally:
        doc.close()
    span = pe.spans[0]
    assert span.block_no == 0 and span.line_no == 0
    assert span.origin_x is not None and span.origin_y is not None
    assert span.flags is not None
    assert span.color is not None
