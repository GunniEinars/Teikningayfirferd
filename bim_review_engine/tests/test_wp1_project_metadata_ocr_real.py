"""WP1 real local-OCR proof for project-metadata title blocks.

Run with the isolated OCR environment:

    .venv-ocr\\Scripts\\python -m pytest tests\\test_wp1_project_metadata_ocr_real.py -q

The fixtures are synthetic, local-only PDFs. The Python socket is blocked for
the primary proof, so no model download, provider request or DNS lookup can
occur. The tests are skipped when the pinned OCR stack is not installed.
"""

from __future__ import annotations

import time
from pathlib import Path

import fitz
import pytest

pytest.importorskip("rapidocr")
pytest.importorskip("onnxruntime")

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from _ocr_network import block_python_network  # noqa: E402
from bim_engine.project_metadata import OCR_FIELD_CONFIDENCE_CEILING, build_project_draft  # noqa: E402

PAGE_W = 2384.0
PAGE_H = 1684.0

ROWS = (
    ("PROJECT", "SCAN DEMO"),
    ("PROJECT NO.", "88001"),
    ("DISCIPLINE", "BURDARVIRKI"),
    ("DRAWING NO.", "A-101"),
)


def _font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", size)
    except OSError:  # pragma: no cover - Windows test environment has Arial
        return ImageFont.load_default()


def _draw_rows(
    draw: ImageDraw.ImageDraw,
    rows,
    *,
    x: int,
    y: int,
    label_size: int = 22,
    value_size: int = 28,
    spacing: int = 110,
) -> None:
    label_font = _font(label_size)
    value_font = _font(value_size)
    for label, value in rows:
        draw.text((x, y), label, fill="black", font=label_font)
        draw.text((x, y + int(label_size * 1.5)), value, fill="black", font=value_font)
        y += spacing


def _image_only_pdf(
    path: Path,
    rows=ROWS,
    *,
    rotation: int = 0,
    x: int = 1960,
    y: int = 1080,
    label_size: int = 22,
    value_size: int = 28,
    spacing: int = 110,
) -> None:
    image = Image.new("RGB", (int(PAGE_W), int(PAGE_H)), "white")
    _draw_rows(
        ImageDraw.Draw(image),
        rows,
        x=x,
        y=y,
        label_size=label_size,
        value_size=value_size,
        spacing=spacing,
    )
    image_path = path.with_suffix(".png")
    image.save(image_path)

    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    page.insert_image(fitz.Rect(0, 0, PAGE_W, PAGE_H), filename=str(image_path))
    if rotation:
        page.set_rotation(rotation)
    doc.save(str(path))
    doc.close()


def _mixed_pdf(path: Path, rows=ROWS) -> None:
    image = Image.new("RGB", (620, 520), "white")
    _draw_rows(
        ImageDraw.Draw(image),
        rows,
        x=40,
        y=40,
        label_size=22,
        value_size=28,
        spacing=105,
    )
    image_path = path.with_suffix(".png")
    image.save(image_path)

    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    page.insert_text((60, 80), "GENERAL NOTES", fontsize=14)
    page.insert_text((60, 110), "ALL DIMENSIONS IN MILLIMETRES", fontsize=12)
    page.insert_image(
        fitz.Rect(PAGE_W * 0.80, PAGE_H * 0.60, PAGE_W * 0.995, PAGE_H * 0.995),
        filename=str(image_path),
    )
    doc.save(str(path))
    doc.close()


def _native_pdf(path: Path, *, project: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    x = PAGE_W * 0.82
    y = PAGE_H * 0.64
    for label, value in (
        ("PROJECT", project),
        ("PROJECT NO.", "22222"),
        ("DISCIPLINE", "BURDARVIRKI"),
        ("DRAWING NO.", "N-2"),
    ):
        page.insert_text((x, y), label, fontsize=11)
        page.insert_text((x, y + 24), value, fontsize=14)
        y += 80
    doc.save(str(path))
    doc.close()


def _assert_ocr_fields(draft) -> None:
    fields = draft.field_map()
    assert fields["project"], "project name must be read from the scanned title block"
    assert fields["project_number"], "project number must be read"
    assert fields["discipline"], "discipline must be read"
    assert draft.drawing_numbers, "printed drawing number must be read"
    assert draft.drawing_numbers[0]["identifier"] == "A-101"
    by_key = {field.key: field for field in draft.fields}
    for key in ("project", "project_number", "discipline"):
        field = by_key[key]
        assert field.source_kind == "ocr"
        assert 0.0 < field.confidence <= OCR_FIELD_CONFIDENCE_CEILING
        assert field.sources and field.sources[0].source_kind == "ocr"
        assert field.sources[0].verification == "ocr_text"
    assert draft.ocr["requested"] is True
    assert draft.ocr["available"] is True
    assert draft.ocr["pages_with_fields"] >= 1
    assert draft.ocr["inferences"] >= 1
    assert draft.ai_used is False
    assert not hasattr(draft, "refinement")


def test_real_ocr_image_only_title_block_without_network(tmp_path):
    src = tmp_path / "scan-only"
    src.mkdir()
    _image_only_pdf(src / "scan.pdf")

    started = time.perf_counter()
    with block_python_network():
        draft = build_project_draft(src, ocr=True)
    elapsed = time.perf_counter() - started

    _assert_ocr_fields(draft)
    assert draft.field_map()["project_number"] == "88001"
    assert draft.ocr["pages_attempted"] == 1
    assert draft.ocr["pages_completed"] == 1
    print(
        f"\nWP1 image-only OCR: {elapsed:.2f}s total, "
        f"{draft.ocr['elapsed_ms']:.0f}ms OCR, "
        f"{draft.ocr['inferences']} inference(s)"
    )
    assert elapsed < 60.0


def test_real_ocr_mixed_native_and_scanned_title_block(tmp_path):
    src = tmp_path / "mixed"
    src.mkdir()
    _mixed_pdf(src / "mixed.pdf")

    with block_python_network():
        draft = build_project_draft(src, ocr=True)

    _assert_ocr_fields(draft)
    assert draft.field_map()["project"] == "SCAN DEMO"
    assert draft.ocr["pages_attempted"] == 1


def test_real_ocr_rotated_270_title_block(tmp_path):
    src = tmp_path / "rotated"
    src.mkdir()
    _image_only_pdf(src / "scan-rot.pdf", rotation=270)

    with block_python_network():
        draft = build_project_draft(src, ocr=True)

    _assert_ocr_fields(draft)
    assert draft.field_map()["project"] == "SCAN DEMO"


def test_real_ocr_rotated_display_frame_fallback(tmp_path):
    src = tmp_path / "rotated-display"
    src.mkdir()
    # With /Rotate 270 the visible bottom-right is the stored bottom-left. The
    # unrotated title-block fallback must miss; the display-frame candidate is
    # the only crop that contains the block.
    _image_only_pdf(
        src / "scan-display.pdf",
        rows=(
            ("PROJECT", "ROT B DEMO"),
            ("PROJECT NO.", "66006"),
            ("DISCIPLINE", "BURDARVIRKI"),
            ("DRAWING NO.", "R-9"),
        ),
        rotation=270,
        x=30,
        y=1360,
        label_size=18,
        value_size=24,
        spacing=74,
    )

    with block_python_network():
        draft = build_project_draft(src, ocr=True)

    fields = draft.field_map()
    assert fields["project"] == "ROT B DEMO"
    assert fields["project_number"] == "66006"
    assert fields["discipline"] == "BURDARVIRKI"
    assert draft.drawing_numbers[0]["identifier"] == "R-9"
    regions = draft.ocr["regions"]
    assert any(
        region.get("region") == "titleblock-display-frame"
        and (region.get("fields") or 0) >= 2
        for region in regions
    )
    assert all(
        (region.get("fields") or 0) == 0
        for region in regions
        if region.get("region") == "titleblock-unrotated"
    )


def test_real_ocr_does_not_invent_missing_fields(tmp_path):
    src = tmp_path / "partial"
    src.mkdir()
    _image_only_pdf(
        src / "partial.pdf",
        rows=(("PROJECT", "PARTIAL DEMO"), ("PROJECT NO.", "99009")),
    )

    with block_python_network():
        draft = build_project_draft(src, ocr=True)

    fields = draft.field_map()
    assert fields["project"] == "PARTIAL DEMO"
    assert fields["project_number"] == "99009"
    assert fields["discipline"] is None
    assert fields["project_stage"] is None
    assert fields["company"] is None
    by_key = {field.key: field for field in draft.fields}
    assert by_key["discipline"].sources == []
    assert by_key["company"].sources == []


def test_real_ocr_conflict_keeps_native_identity(tmp_path):
    src = tmp_path / "conflict"
    src.mkdir()
    _image_only_pdf(
        src / "a-scan.pdf",
        rows=(
            ("PROJECT", "OCR NAME"),
            ("PROJECT NO.", "11111"),
            ("DISCIPLINE", "BURDARVIRKI"),
            ("DRAWING NO.", "X-1"),
        ),
    )
    _native_pdf(src / "b-native.pdf", project="NATIVE NAME")

    with block_python_network():
        draft = build_project_draft(src, ocr=True)

    project = next(field for field in draft.fields if field.key == "project")
    assert project.value == "NATIVE NAME"
    assert project.source_kind == "pdf_text"
    assert "OCR NAME" in project.conflicts
    # The conflict is explicit and cannot be silently auto-confirmed.
    assert project.complete is False
