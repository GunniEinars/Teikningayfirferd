"""Offline Core 1 twelve-page integrated fixture.

Ground truth (documented here, asserted in the test):

1.  native familiar title block; OCR must not run.
2.  unfamiliar native title-block layout; the page must stay registered even if
    identity remains unresolved.
3.  raster-only title block + numeric annotation; local OCR recovers identity and
    a numeric annotation (advisory).
4.  mixed native title block + raster body numeric annotation; selective OCR
    recovers the numeric annotation without replacing native text.
5.  raster-only body reference; OCR reference enters the existing reference path.
6.  raster-only page with no recognizable text; must be unread/partial.
7.  blank raster page; must be unread, never "fully analyzed".
8.  native sufficient page; OCR must not run.
9.  mixed page with a low-confidence numeric OCR line; it must be refused.
10. raster-only page with no identity and no text; must be partial/unread.
11. native sufficient page; OCR must not run.
12. mixed page with a high-confidence numeric annotation; admitted as advisory.

This fixture deliberately does not claim rotated-skew, ambiguous-digit,
cross-drawing comparison or V2 behaviour; those remain separate evidence gates.
"""

from __future__ import annotations

import json
import time

from bim_engine.config import Config
from bim_engine.indexing import IndexingController
from bim_engine.ocr_integration import OcrRuntime
from bim_engine.ocr_store import OcrStore
from bim_engine.storage import Database
from tests._stage3_fixtures import (
    FakeOcrEngine,
    append_pdf_run,
    build_native_titleblock,
    build_pdf,
    build_raster_only,
    seed_pdf_run,
)

WIDTH, HEIGHT = 842.0, 1191.0
BODY_IMAGE = (30.0, 30.0, 360.0, 280.0)


class PageDispatchEngine:
    """One fake engine per page_uid, selected by the rendered page."""

    engine_id = "fake-dispatch"
    engine_version = "1.0"

    def __init__(self, pages: dict[str, FakeOcrEngine]) -> None:
        self.pages = pages
        self.calls: list = []
        self.closed = False

    def recognize(self, request):
        self.calls.append(request)
        engine = self.pages.get(str(request.image.page_uid))
        if engine is None:
            from bim_engine.ocr_engine import OcrEngineError

            raise OcrEngineError("unknown_page", "no fake OCR configured for page")
        return engine.recognize(request)

    def close(self) -> None:
        self.closed = True


def build_fixture_pdfs(tmp_path) -> dict[str, object]:
    """Build the twelve PDFs. Returns a path map."""

    paths = {}
    paths["01_native_familiar"] = build_native_titleblock(
        tmp_path / "01-native-familiar.pdf", number="A-101", width=WIDTH, height=HEIGHT
    )
    paths["02_native_unfamiliar"] = build_pdf(
        tmp_path / "02-unfamiliar-layout.pdf",
        width=WIDTH,
        height=HEIGHT,
        native_lines=(
            ("VERKNUMER", 60.0, 80.0, 8.0),
            ("B-202", 60.0, 96.0, 11.0),
            ("MALIKVARDI", 60.0, 120.0, 8.0),
            ("1:100", 60.0, 136.0, 11.0),
            ("STEINSTEYPA", 60.0, 200.0, 8.0),
            ("STODLEGAR STENGEIR", 60.0, 220.0, 8.0),
        ),
    )
    paths["03_raster_identity_number"] = build_raster_only(
        tmp_path / "03-raster-identity.pdf", width=WIDTH, height=HEIGHT, label="03"
    )
    paths["04_mixed_number"] = build_native_titleblock(
        tmp_path / "04-mixed-number.pdf",
        number="D-404",
        width=WIDTH,
        height=HEIGHT,
        body_image=BODY_IMAGE,
    )
    paths["05_raster_reference"] = build_raster_only(
        tmp_path / "05-raster-reference.pdf", width=WIDTH, height=HEIGHT, label="05"
    )
    paths["06_raster_missing_identity"] = build_raster_only(
        tmp_path / "06-raster-no-text.pdf", width=WIDTH, height=HEIGHT, label="06"
    )
    paths["07_blank"] = build_raster_only(
        tmp_path / "07-blank.pdf", width=WIDTH, height=HEIGHT, label="07"
    )
    paths["08_native_sufficient"] = build_native_titleblock(
        tmp_path / "08-native-sheet.pdf", number="G-707", width=WIDTH, height=HEIGHT
    )
    paths["09_low_confidence_number"] = build_native_titleblock(
        tmp_path / "09-low-confidence.pdf",
        number="H-808",
        width=WIDTH,
        height=HEIGHT,
        body_image=BODY_IMAGE,
    )
    paths["10_raster_no_identity"] = build_raster_only(
        tmp_path / "10-raster-unidentified.pdf", width=WIDTH, height=HEIGHT, label="10"
    )
    paths["11_native_sufficient"] = build_native_titleblock(
        tmp_path / "11-native-sheet.pdf", number="J-1010", width=WIDTH, height=HEIGHT
    )
    paths["12_mixed_number"] = build_native_titleblock(
        tmp_path / "12-mixed-number.pdf",
        number="K-1111",
        width=WIDTH,
        height=HEIGHT,
        body_image=BODY_IMAGE,
    )
    return paths


def seed_fixture_run(db: Database, paths) -> tuple[str, dict[str, str]]:
    first = paths["01_native_familiar"]
    run_id, first_uid = seed_pdf_run(db, first, run_id="run-offline-core1")
    puids = {"01_native_familiar": first_uid}
    for key, path in paths.items():
        if key == "01_native_familiar":
            continue
        puids[key] = append_pdf_run(db, run_id, path)
    return run_id, puids


def fixture_engines(puids: dict[str, str]) -> dict[str, FakeOcrEngine]:
    return {
        # Page 2 may or may not need OCR depending on the generalized parser's
        # confidence in the unfamiliar native layout. If it does, this fixture
        # supplies the same identifier rather than failing the page.
        puids["02_native_unfamiliar"]: FakeOcrEngine(number="B-202"),
        # Page 3: raster title block + a numeric annotation.
        puids["03_raster_identity_number"]: FakeOcrEngine(
            number="C-303",
            absolute_lines=(("1500", (80.0, 80.0, 140.0, 97.0), 0.93),),
        ),
        # Page 4: mixed; only the raster body should be read.
        puids["04_mixed_number"]: FakeOcrEngine(
            number="D-404",
            absolute_lines=(("2000", (120.0, 120.0, 180.0, 137.0), 0.92),),
        ),
        # Page 5: raster reference into the existing reference pipeline.
        puids["05_raster_reference"]: FakeOcrEngine(
            number="E-505",
            absolute_lines=(("Sjá F-606", (60.0, 60.0, 200.0, 75.0), 0.90),),
        ),
        # Pages 6/7/10: nothing recognizable.
        puids["06_raster_missing_identity"]: FakeOcrEngine(empty=True),
        puids["07_blank"]: FakeOcrEngine(empty=True),
        puids["10_raster_no_identity"]: FakeOcrEngine(empty=True),
        # Page 9: low-confidence number must be refused by the bridge.
        puids["09_low_confidence_number"]: FakeOcrEngine(
            number="H-808",
            absolute_lines=(("1800", (120.0, 120.0, 180.0, 137.0), 0.40),),
        ),
        # Page 12: high-confidence number.
        puids["12_mixed_number"]: FakeOcrEngine(
            number="K-1111",
            absolute_lines=(("2200", (120.0, 120.0, 180.0, 137.0), 0.95),),
        ),
    }


def run_fixture(tmp_path, engine_override=None):
    paths = build_fixture_pdfs(tmp_path)
    cfg = Config(
        data_dir=tmp_path / "data",
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_max_image_pixels=4_000_000,
        ocr_engineering_min_confidence=0.80,
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    run_id, puids = seed_fixture_run(db, paths)
    engines = fixture_engines(puids)
    dispatcher = engine_override or PageDispatchEngine(engines)
    controller = IndexingController(db, cfg)
    controller._ocr_runtime = OcrRuntime(
        db=db, config=cfg, store=OcrStore(db), engine=dispatcher
    )
    started = time.perf_counter()
    outcome = controller.index_run(run_id)
    cold_s = time.perf_counter() - started
    return {
        "cfg": cfg,
        "db": db,
        "run_id": run_id,
        "puids": puids,
        "engines": engines,
        "dispatcher": dispatcher,
        "controller": controller,
        "outcome": outcome,
        "cold_s": cold_s,
        "paths": paths,
    }


def ocr_annotation_rows(db: Database, run_id: str):
    out = []
    for row in db.conn.execute(
        "SELECT * FROM dimension_annotations WHERE run_id = ? ORDER BY page_uid",
        (run_id,),
    ):
        evidence = json.loads(row["evidence_json"] or "{}")
        if evidence.get("evidence_origin") == "ocr":
            out.append((row, evidence))
    return out
