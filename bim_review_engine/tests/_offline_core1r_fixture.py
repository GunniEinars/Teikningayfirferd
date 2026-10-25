"""Offline Core 1R synthetic OCR-to-engineering fixture.

One sheet carries a fully native tagged column chain. The optional ``raster``
variant removes the printed *middle* width number from the native text layer and
puts it in a real raster image while keeping every other input native:

* explicit element mark ``S2`` (native text);
* closed dashed footprint and separate leader (native vector geometry);
* horizontal/vertical extension ticks and a printed scale (native);
* printed ``5000 mm`` unit declaration and column-class note (native);
* the width number only as raster text (recovered by local OCR).

The existing tagged-chain detector must independently corroborate the OCR value
with the footprint extent, the extension ticks and the declared scale. If it does
not, no chain and no comparison may exist. That is the Offline Core 1R Level C
gate; a high OCR confidence is never part of the decision.

Two controls are built from the same source:

* a matching pair (500 on both sheets) that must produce a completed equal
  comparison and no finding;
* a contradictory pair (500 native vs 550 raster) that must produce one
  OCR-assisted advisory finding for the width property.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import fitz
from PIL import Image, ImageDraw, ImageFont

from bim_engine.config import Config
from bim_engine.controller import ProcessingController
from bim_engine.indexing import IndexingController
from bim_engine.ocr_integration import OcrRuntime
from bim_engine.ocr_store import OcrStore
from bim_engine.storage import Database
from tests._offline_core1_fixture import PageDispatchEngine
from tests._pdf_save import save_deterministic
from tests._stage3_fixtures import FakeOcrEngine  # re-exported

WIDTH, HEIGHT = 1191.0, 842.0
#: Points per millimetre at the declared 1:50 sheet scale.
MM_PER_PT = 25.4 / 72.0 * 50.0
#: y centre of the horizontal dimension-number band in the synthetic chain.
CHAIN_TEXT_CY = 361.1


def _insert(page, x: float, y: float, text: str, size: float, **kwargs) -> None:
    page.insert_text((float(x), float(y)), str(text), fontsize=float(size), **kwargs)


def _number_image(path: Path, text: str) -> Path:
    image = Image.new("RGB", (400, 300), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=40)
    box = draw.textbbox((0, 0), text, font=font)
    width = box[2] - box[0]
    height = box[3] - box[1]
    draw.text(
        ((400 - width) / 2.0 - box[0], (300 - height) / 2.0 - box[1]),
        text,
        fill="black",
        font=font,
    )
    image.save(path)
    return path


def raster_number_bbox(size: int) -> tuple[float, float, float, float]:
    """Exact PDF-space bbox used by the deterministic fixture OCR engine."""

    centre_x = 400.0 + (float(size) / 2.0 / MM_PER_PT)
    return (
        centre_x - 12.0,
        CHAIN_TEXT_CY - 8.0,
        centre_x + 12.0,
        CHAIN_TEXT_CY + 8.0,
    )


def raster_mark_bbox() -> tuple[float, float, float, float]:
    """PDF-space bbox of the explicit S2 mark in the synthetic chain."""

    return (356.0, 330.0, 374.0, 346.0)


def build_tagged_column_pdf(
    path: Path,
    *,
    number: str,
    size: int = 500,
    raster_width: bool = False,
    raster_mark: bool = False,
    include_mark: bool = True,
    include_geometry: bool = True,
    include_mm: bool = True,
    include_note: bool = True,
    project: str = "77031",
    issue: str = "A",
) -> Path:
    """Build one synthetic sheet; see the module docstring."""

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=WIDTH, height=HEIGHT)
    if raster_mark:
        # The mark is present only as raster pixels. The image is inserted first
        # so every native vector stroke and text layer is drawn on top of it.
        mark_rect = fitz.Rect(300.0, 295.0, 420.0, 385.0)
        mark_png = _number_image(path.with_suffix(".mark.png"), "S2")
        page.insert_image(mark_rect, filename=str(mark_png))
    _insert(page, 60.0, 180.0, "Allar viddir i mm nema annad se tekid fram.", 9.0)
    if include_note:
        _insert(
            page,
            60.0,
            194.0,
            "Steyptar súlur S1 til S11 eru sýndar á teikningum.",
            9.0,
        )
    _insert(page, 60.0, 210.0, "Steypuhulur:", 9.0)
    _insert(page, 60.0, 226.0, "Veggir að innanverðu: 30 mm", 9.0)

    _insert(page, 900.0, 560.0, "Nr. teikningar:", 8.0)
    _insert(page, 900.0, 574.0, number, 12.0)
    _insert(page, 900.0, 596.0, "Verknúmer:", 8.0)
    _insert(page, 900.0, 610.0, project, 12.0)
    _insert(page, 1060.0, 596.0, "Útgáfa:", 8.0)
    _insert(page, 1060.0, 610.0, issue, 12.0)
    _insert(page, 900.0, 632.0, "Tegund teikningar:", 8.0)
    _insert(page, 900.0, 646.0, "Grunnmynd", 11.0)
    _insert(page, 1060.0, 632.0, "Mælikvarði@A1:", 8.0)
    _insert(page, 1060.0, 646.0, "1:50", 12.0)
    if include_mm:
        _insert(page, 950.0, 780.0, "5000 mm", 8.0)

    outer = 750.0
    half = float(size) / 2.0 / MM_PER_PT
    x1 = 400.0
    x2 = x1 + 2.0 * half
    y1 = 300.0
    y2 = y1 + 2.0 * half

    if include_mark:
        _insert(page, x1 - 40.0, 340.0, "S2", 7.6)
    if include_geometry:
        for a, b in (
            ((x1, y1), (x2, y1)),
            ((x2, y1), (x2, y2)),
            ((x2, y2), (x1, y2)),
            ((x1, y2), (x1, y1)),
        ):
            page.draw_line(
                a, b, width=0.99, dashes="[5.669 5.669] 0", color=(0, 0, 0)
            )
        page.draw_line(
            (x1 - 20.0, 340.0),
            (x1, y1),
            width=0.99,
            dashes="[5.669 5.669] 0",
            color=(0, 0, 0),
        )

    def chain(axis: str, low: float, high: float, middle: float, fixed: float) -> None:
        boundaries = [
            low - outer / MM_PER_PT,
            low,
            high,
            high + outer / MM_PER_PT,
        ]
        values = (str(int(outer)), str(int(middle)), str(int(outer)))
        for index, (value, lo, hi) in enumerate(
            zip(values, boundaries[:3], boundaries[1:])
        ):
            middle_text = (0, 1, 2)[index] == 1
            mid = (lo + hi) / 2.0
            if axis == "x" and raster_width and middle_text:
                # The raster image is inserted below; the number is not native.
                continue
            if axis == "x":
                _insert(page, mid - 8.0, fixed + 4.0, value, 7.6)
            else:
                _insert(page, fixed + 4.0, mid + 6.0, value, 7.6, rotate=90)
        if include_geometry:
            for boundary in boundaries:
                if axis == "x":
                    page.draw_line(
                        (boundary - 2.0, fixed + 8.0),
                        (boundary + 2.0, fixed + 4.0),
                        width=0.8,
                    )
                else:
                    page.draw_line(
                        (fixed - 6.0, boundary + 2.0),
                        (fixed - 2.0, boundary - 2.0),
                        width=0.8,
                    )

    chain("x", x1, x2, size, 360.0)
    chain("y", y1, y2, size, 380.0)

    if raster_width:
        centre_x = (x1 + x2) / 2.0
        # >= 1 % of the page area so the existing planner inspects it as an
        # image-dominant body region rather than ignoring a tiny image block.
        image_rect = fitz.Rect(
            centre_x - 60.0,
            CHAIN_TEXT_CY - 45.0,
            centre_x + 60.0,
            CHAIN_TEXT_CY + 45.0,
        )
        png = _number_image(path.with_suffix(".png"), str(int(size)))
        page.insert_image(image_rect, filename=str(png))

    save_deterministic(doc, path)
    doc.close()
    return path


def run_ocr_pdf_run(
    tmp_path: Path,
    pdfs: dict[str, Callable[[Path], Path]],
    *,
    engine_for: Callable[[str, Path], FakeOcrEngine],
    detect: bool = True,
):
    """Write PDFs, extract them, run production indexing with a fake local OCR.

    Returns ``(db, cfg, run_id, mapping, dispatcher, outcome, detection)``.
    """

    source = tmp_path / "src"
    source.mkdir(parents=True, exist_ok=True)
    for rel_path, builder in pdfs.items():
        builder(source / rel_path)
    cfg = Config(
        data_dir=tmp_path / "data",
        source_root=source,
        min_native_text_chars=20,
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_engineering_comparison_enabled=True,
        ocr_max_image_pixels=4_000_000,
        ocr_engineering_min_confidence=0.80,
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    extraction = ProcessingController(db, cfg).start_run(source)
    run_id = extraction.run_id
    mapping: dict[str, str] = {}
    for row in db.conn.execute(
        "SELECT rp.page_uid, rf.rel_path FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id WHERE rp.run_id = ?",
        (run_id,),
    ):
        mapping[row["rel_path"]] = str(row["page_uid"])
    engines = {
        mapping[rel_path]: engine_for(rel_path, builder)
        for rel_path, builder in pdfs.items()
        if rel_path in mapping
    }
    dispatcher = PageDispatchEngine(engines)
    controller = IndexingController(db, cfg)
    controller._ocr_runtime = OcrRuntime(
        db=db, config=cfg, store=OcrStore(db), engine=dispatcher
    )
    outcome = controller.index_run(run_id)
    detection = None
    if detect:
        from bim_engine.detection import DetectionController

        detection = DetectionController(db, cfg).detect(run_id)
    return db, cfg, run_id, mapping, dispatcher, outcome, detection


def chain_rows(db: Database, run_id: str, page_uid: str) -> list[dict]:
    import json

    out: list[dict] = []
    for row in db.conn.execute(
        "SELECT * FROM dimension_chains WHERE run_id = ? AND page_uid = ? "
        "ORDER BY property_name",
        (run_id, page_uid),
    ):
        payload = json.loads(row["chain_json"] or "{}")
        out.append({**dict(row), "chain": payload})
    return out


def annotation_rows(db: Database, run_id: str, page_uid: str) -> list[dict]:
    import json

    out: list[dict] = []
    for row in db.conn.execute(
        "SELECT * FROM dimension_annotations WHERE run_id = ? AND page_uid = ? "
        "ORDER BY printed_value",
        (run_id, page_uid),
    ):
        payload = json.loads(row["evidence_json"] or "{}")
        out.append({**dict(row), "evidence": payload})
    return out


__all__ = [
    "CHAIN_TEXT_CY",
    "HEIGHT",
    "MM_PER_PT",
    "PageDispatchEngine",
    "FakeOcrEngine",
    "WIDTH",
    "annotation_rows",
    "build_tagged_column_pdf",
    "chain_rows",
    "raster_mark_bbox",
    "raster_number_bbox",
    "run_ocr_pdf_run",
]
