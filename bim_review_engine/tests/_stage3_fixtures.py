"""Synthetic Stage 3 PDF fixtures and a deterministic fake OCR engine.

The fake engine proves orchestration, persistence, caching, failure and fusion
plumbing. It is not an OCR accuracy claim: real local inference is exercised by
``test_ocr_stage3_real.py`` in the isolated OCR environment.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import fitz
from PIL import Image, ImageDraw

from bim_engine.extraction import PdfInfo, extract_page
from bim_engine.identity import page_uid
from bim_engine.ocr_engine import (
    OCR_STATUS_COMPLETED,
    OCR_STATUS_EMPTY,
    OcrEngineError,
    OcrLine,
    OcrResult,
    RawOcrLine,
)
from bim_engine.storage import Database
from tests._pdf_save import save_deterministic


def _raster(
    path: Path, *, width: int = 1200, height: int = 800, label: str | None = None
) -> Path:
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle([20, 20, width - 20, height - 20], outline="black", width=3)
    for index in range(8):
        y = 80 + index * 70
        draw.line([60, y, width - 60, y], fill="black", width=2)
    if label:
        draw.rectangle(
            [width - 180, height - 60, width - 40, height - 30], outline="black", width=2
        )
        draw.text((width - 170, height - 55), label, fill="black")
    image.save(path)
    return path


def build_pdf(
    path: Path,
    *,
    width: float = 842.0,
    height: float = 1191.0,
    native_lines: tuple[tuple[str, float, float, float], ...] = (),
    image_rect: tuple[float, float, float, float] | None = None,
    image_pixels: tuple[int, int] = (1200, 800),
    image_label: str | None = None,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=width, height=height)
    for text, x, y, size in native_lines:
        page.insert_text((x, y), text, fontsize=size, fontname="helv")
    if image_rect is not None:
        png = path.with_suffix(".png")
        _raster(
            png,
            width=image_pixels[0],
            height=image_pixels[1],
            label=image_label,
        )
        page.insert_image(fitz.Rect(image_rect), filename=str(png))
    save_deterministic(doc, path)
    doc.close()
    return path


def build_raster_only(
    path: Path,
    *,
    width: float = 842.0,
    height: float = 1191.0,
    label: str | None = None,
) -> Path:
    return build_pdf(
        path,
        width=width,
        height=height,
        image_rect=(0.0, 0.0, width, height),
        image_pixels=(1000, 1400),
        image_label=label,
    )


def build_native_titleblock(
    path: Path,
    *,
    number: str = "A-101",
    width: float = 842.0,
    height: float = 1191.0,
    body_image: tuple[float, float, float, float] | None = None,
    body_lines: tuple[tuple[str, float, float, float], ...] = (),
) -> Path:
    x = width * 0.62
    y = height * 0.64
    lines = (
        ("Drawing No.", x, y, 8.0),
        (number, x, y + 14, 11.0),
        ("Revision", x, y + 34, 8.0),
        ("C", x, y + 48, 11.0),
        ("Scale", x, y + 68, 8.0),
        ("1:50", x, y + 82, 11.0),
        *body_lines,
    )
    return build_pdf(
        path,
        width=width,
        height=height,
        native_lines=lines,
        image_rect=body_image,
    )


def title_positions(
    width: float, height: float, number: str = "A-101"
) -> dict[str, tuple[float, float, float, float]]:
    """Absolute PDF boxes matching ``build_native_titleblock``."""

    x = width * 0.62
    y = height * 0.64
    return {
        "Drawing No.": (x, y, x + 60.0, y + 9.0),
        number: (x, y + 14.0, x + 40.0, y + 25.0),
        "Revision": (x, y + 34.0, x + 80.0, y + 43.0),
        "C": (x, y + 48.0, x + 12.0, y + 59.0),
        "Scale": (x, y + 68.0, x + 40.0, y + 77.0),
        "1:50": (x, y + 82.0, x + 35.0, y + 93.0),
    }


def _persist_pdf_page(db: Database, run_id: str, pdf: Path) -> str:
    raw = pdf.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    info = PdfInfo(
        valid=True,
        page_count=1,
        metadata={"format": "PDF 1.7"},
        is_pdf=True,
        is_encrypted=False,
        needs_pass=False,
    )
    db.upsert_source_file(sha, len(raw), info, "valid")
    puid = page_uid(sha, 0)
    db.ensure_page(puid, sha, 0)
    run_file_id = db.add_run_file(
        run_id, pdf.name, sha, len(raw), 0.0, 1, "pending"
    )
    db.add_run_page(run_id, run_file_id, puid, 0, "extracted")

    doc = fitz.open(str(pdf))
    try:
        page = extract_page(doc, 0)
    finally:
        doc.close()
    geometry = {
        "width_pt": page.width_pt,
        "height_pt": page.height_pt,
        "mediabox": page.mediabox,
        "cropbox": page.cropbox,
        "rect": page.rect,
        "rotation": page.rotation,
        "char_count": page.char_count,
        "text_block_count": page.text_block_count,
        "text_line_count": len(page.lines),
        "span_count": len(page.spans),
        "image_block_count": page.image_block_count,
    }
    db.save_page_extraction(
        page_uid=puid,
        geometry=geometry,
        status=page.status,
        requires_alternative=page.requires_alternative,
        warnings=page.warnings,
        blocks=page.blocks,
        lines=page.lines,
        spans=page.spans,
        extraction_ms=1,
        vector_geometry=page.vector_geometry,
    )
    return puid


def seed_pdf_run(
    db: Database,
    pdf: Path,
    *,
    run_id: str = "run-stage3-0001",
) -> tuple[str, str]:
    """Create a run and persist a real extracted page for one synthetic PDF."""

    db.create_run(
        run_id=run_id,
        source_root=str(pdf.parent),
        engine_version="test",
        min_native_text_chars=20,
    )
    return run_id, _persist_pdf_page(db, run_id, pdf)


def append_pdf_run(db: Database, run_id: str, pdf: Path) -> str:
    """Add one more persisted PDF page to an existing synthetic run."""

    return _persist_pdf_page(db, run_id, pdf)


def title_lines(request, *, number: str = "A-101") -> list[tuple[str, tuple[float, float, float, float], float]]:
    clip = request.image.clip
    width = max(1.0, clip[2] - clip[0])
    height = max(1.0, clip[3] - clip[1])
    # EV-15B-8J: compact rows so the three distinct non-revision labels (Drawing No., Date, Scale) sit within the
    # OCR block gate's neighbourhood; the block is a real title block for the gate.
    rows = (
        ("Drawing No.", 0.08, 0.03, 0.90),
        (number, 0.08, 0.11, 0.93),
        ("Date", 0.08, 0.19, 0.90),
        ("Revision", 0.08, 0.27, 0.90),
        ("C", 0.08, 0.35, 0.90),
        ("Scale", 0.08, 0.43, 0.90),
        ("1:50", 0.08, 0.51, 0.90),
    )
    return [
        (
            text,
            (0.08 * width, y0 * height, extent * width, min(height, (y0 + 0.08) * height)),
            0.92,
        )
        for text, _x, y0, extent in rows
    ]


def reference_lines(request) -> list[tuple[str, tuple[float, float, float, float], float]]:
    clip = request.image.clip
    width = max(1.0, clip[2] - clip[0])
    height = max(1.0, clip[3] - clip[1])
    return [
        (
            "Sjá S-202",
            (0.05 * width, 0.45 * height, 0.70 * width, 0.53 * height),
            0.90,
        )
    ]


class FakeOcrEngine:
    """Deterministic local stand-in for the real OCR engine."""

    engine_id = "fake"
    engine_version = "1.0"

    def __init__(
        self,
        *,
        number: str = "A-101",
        body_text: str | None = None,
        empty: bool = False,
        fail: bool = False,
        fill_body: bool = False,
        positions: dict[str, tuple[float, float, float, float]] | None = None,
        absolute_lines: tuple[
            tuple[str, tuple[float, float, float, float], float], ...
        ] = (),
    ) -> None:
        self.number = number
        self.body_text = body_text
        self.empty = empty
        self.fail = fail
        self.fill_body = fill_body
        self.positions = positions or {}
        # Absolute PDF-space lines returned only when the requested region
        # intersects the line's box. Used by Offline Core 1 to place a numeric
        # annotation inside a real raster body region without guessing tile
        # repetition.
        self.absolute_lines = tuple(absolute_lines)
        self.calls: list = []
        self.closed = False

    def _is_title_region(self, request) -> bool:
        clip = request.image.clip
        page_w = float(request.image.page_width_pt or 1.0)
        page_h = float(request.image.page_height_pt or 1.0)
        cx = ((clip[0] + clip[2]) / 2.0) / page_w
        cy = ((clip[1] + clip[3]) / 2.0) / page_h
        return cx >= 0.50 and cy >= 0.42

    def recognize(self, request):
        self.calls.append(request)
        if self.fail:
            raise OcrEngineError("inference_failed", "synthetic OCR failure")
        if self.empty:
            data = []
        elif self._is_title_region(request):
            data = title_lines(request, number=self.number)
        elif self.body_text:
            data = reference_lines(request)
        elif self.fill_body:
            clip = request.image.clip
            width = max(1.0, clip[2] - clip[0])
            height = max(1.0, clip[3] - clip[1])
            data = [
                (
                    "NOTES",
                    (0.05 * width, 0.45 * height, 0.55 * width, 0.53 * height),
                    0.85,
                )
            ]
        else:
            data = []
        clip = request.image.clip
        clip_box = (
            float(clip[0]),
            float(clip[1]),
            float(clip[2]),
            float(clip[3]),
        )
        absolute_positions: dict[str, tuple[float, float, float, float]] = {}
        for text, bbox, confidence in self.absolute_lines:
            if not (
                float(bbox[2]) > clip_box[0]
                and float(bbox[0]) < clip_box[2]
                and float(bbox[3]) > clip_box[1]
                and float(bbox[1]) < clip_box[3]
            ):
                continue
            data = list(data) + [(text, None, confidence)]
            absolute_positions[text] = bbox
        width_pt = float(clip[2]) - float(clip[0])
        height_pt = float(clip[3]) - float(clip[1])
        lines: list[OcrLine] = []
        for index, (text, relative, confidence) in enumerate(data):
            if text in absolute_positions:
                bbox = absolute_positions[text]
            elif text in self.positions:
                bbox = self.positions[text]
            else:
                bbox = (
                    float(clip[0]) + relative[0],
                    float(clip[1]) + relative[1],
                    float(clip[0]) + relative[2],
                    float(clip[1]) + relative[3],
                )
            polygon = (
                (bbox[0], bbox[1]),
                (bbox[2], bbox[1]),
                (bbox[2], bbox[3]),
                (bbox[0], bbox[3]),
            )
            lines.append(
                OcrLine(
                    raw_text=text,
                    normalized_text=" ".join(text.split()),
                    polygon=polygon,
                    bbox=bbox,
                    pixel_polygon=polygon,
                    confidence=confidence,
                    line_index=index,
                    orientation=request.pre_rotation_degrees,
                    region_id=request.region_id,
                )
            )
        return OcrResult(
            region_id=request.region_id,
            page_uid=request.image.page_uid,
            source_file_sha256=request.source_file_sha256,
            render_id=request.image.render_id,
            lines=tuple(lines),
            engine=self.engine_id,
            engine_version=self.engine_version,
            manifest_id="fake",
            model_sha256="0" * 64,
            preprocessing=request.preprocessing,
            preprocessing_version=request.preprocessing_version,
            elapsed_ms=0.1,
            image_width=int(request.image.pixels.shape[1]),
            image_height=int(request.image.pixels.shape[0]),
            rotation=request.pre_rotation_degrees,
            model_id="fake",
            status=OCR_STATUS_COMPLETED if lines else OCR_STATUS_EMPTY,
            warnings=() if lines else ("no text",),
        )

    def close(self) -> None:
        self.closed = True
