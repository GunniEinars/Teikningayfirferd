"""EV-15B-8D-T: real-OCR fixtures for project-number versus drawing-number cells.

Tests only. These fixtures pin three scanned title-block defects and the five
EV-15B-8A F1 non-title-block shapes end to end:

1. the same value printed in a project cell and a drawing-number cell (the
   EV-15B-8D ``identity_guard`` OCR rule must silence it in the effective view);
2. one drawing-number cell holding two values (the true sheet number plus a
   numeric job number);
3. a project value bound to the drawing-number label by the OCR slot binding;
4. a control block whose project and drawing numbers are distinct;
5. the F1 shapes (notes block, register row, detail mini-title block, foreign
   stamp, keynote legend) on a page whose real title block is legible, or
   absent, and placed in each page half.

Every page is rendered as synthetic text only (no client drawing, no dev data),
indexed with the real local OCR engine under the full-review config, and read
through ``identity_guard.effective_identity``.

Run with the isolated OCR environment:

    .venv-ocr\\Scripts\\python -m pytest tests/test_ev15b8d_ocr_project_cells.py -q

A combination that currently yields the wrong sheet number is a STRICT xfail
asserting the correct behaviour, so a later fix turns it into a strict XPASS and
forces this file to be updated.
"""

from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path

import pytest

pytest.importorskip("rapidocr")
pytest.importorskip("onnxruntime")

from PIL import Image, ImageDraw  # noqa: E402

from _ocr_network import block_python_network  # noqa: E402
from bim_engine import identity_guard  # noqa: E402
from bim_engine.config import Config  # noqa: E402
from bim_engine.indexing import IndexingController  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from tests._pdf_save import save_deterministic  # noqa: E402
from tests._stage3_fixtures import append_pdf_run, seed_pdf_run  # noqa: E402
from tests._stage3_real_fixtures import (  # noqa: E402
    DPI,
    _draw_border,
    _font,
    _rotate_on_canvas,
)

PAGE_W = 842.0
PAGE_H = 1191.0
REAL_BLOCK_PROJECT = "1280863"
REAL_BLOCK_NUMBER = "A-101"

#: The page-image size of the compact stage-3 A3 page at 200 dpi.
PIXELS_W = int(round(PAGE_W / 72.0 * DPI))
PIXELS_H = int(round(PAGE_H / 72.0 * DPI))

#: Synthetic observation record written under %TEMP% (never inside the repository).
_OBSERVATION_DIR = Path(tempfile.gettempdir()) / "kilo" / "ev15b8d-t"


def _config(tmp_path: Path) -> Config:
    cfg = Config(
        data_dir=tmp_path / "data",
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_num_threads=4,
        ocr_inter_op_threads=1,
        ocr_max_image_pixels=16_000_000,
        ocr_region_dpi=DPI,
    )
    cfg.ensure_dirs()
    return cfg


def _record(name: str, **values) -> None:
    """Append one synthetic observation to the temp record (counts/values only)."""

    _OBSERVATION_DIR.mkdir(parents=True, exist_ok=True)
    path = _OBSERVATION_DIR / "observations.json"
    try:
        existing = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        existing = {}
    existing[name] = values
    path.write_text(json.dumps(existing, indent=2, sort_keys=True), encoding="utf-8")


# ---------------------------------------------------------------------------
# Rendering (the same synthetic-text style as the Stage 3 real fixtures)
# ---------------------------------------------------------------------------


def _px(pt: float) -> int:
    return int(round(pt * DPI / 72.0))


def _blank_page() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (PIXELS_W, PIXELS_H), "white")
    draw = ImageDraw.Draw(image)
    _draw_border(draw, PIXELS_W, PIXELS_H)
    return image, draw


def _draw_field_stack(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    fields: list[tuple[str, list[str]]],
) -> int:
    """Draw ``LABEL`` above one or more printed values, like the Stage 3 block."""

    label_font = _font(14.0, DPI)
    value_font = _font(22.0, DPI)
    cursor = y
    for label, values in fields:
        draw.text((x, cursor), label, fill="black", font=label_font)
        cursor += _px(16.0)
        for value in values:
            draw.text((x, cursor), value, fill="black", font=value_font)
            cursor += _px(24.0)
        cursor += _px(8.0)
    return cursor


def _draw_plain_title_block(
    draw: ImageDraw.ImageDraw,
    *,
    project: str | None,
    number: str,
    revision: str = "C",
    scale: str = "1:50",
    x: int | None = None,
    y: int | None = None,
) -> None:
    fields: list[tuple[str, list[str]]] = []
    if project is not None:
        fields.append(("PROJECT NO.", [project]))
    fields.append(("DRAWING NO.", [number]))
    fields.append(("REVISION", [revision]))
    fields.append(("SCALE", [scale]))
    _draw_field_stack(draw, x if x is not None else int(PIXELS_W * 0.62), y if y is not None else int(PIXELS_H * 0.70), fields)


def _draw_shape(
    draw: ImageDraw.ImageDraw, origin_x: int, origin_y: int, shape: tuple[tuple[str, float, float, float], ...]
) -> None:
    for text, dx_pt, dy_pt, size_pt in shape:
        draw.text(
            (origin_x + int(dx_pt * DPI / 72.0), origin_y + int(dy_pt * DPI / 72.0)),
            text,
            fill="black",
            font=_font(size_pt, DPI),
        )


def _image_to_pdf(
    path: Path,
    image: Image.Image,
    *,
    page_w_pt: float = PAGE_W,
    page_h_pt: float = PAGE_H,
    rotation: int = 0,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if rotation:
        image, _w, _h = _rotate_on_canvas(image, float(rotation))
        png = path.with_suffix(f".rot{rotation}.png")
    else:
        png = path.with_suffix(".png")
    image.save(png, format="PNG")
    doc = __import__("fitz").open()
    page = doc.new_page(width=page_w_pt, height=page_h_pt)
    page.insert_image(
        __import__("fitz").Rect(0, 0, page_w_pt, page_h_pt), filename=str(png)
    )
    save_deterministic(doc, path)
    doc.close()
    return path


# ---------------------------------------------------------------------------
# Indexing and reading the identity through the guard
# ---------------------------------------------------------------------------


def _index_group(tmp_path: Path, pdfs: list[Path], run_id: str):
    cfg = _config(tmp_path)
    db = Database(cfg.db_path)
    db.init_schema()
    first_run, first_puid = seed_pdf_run(db, pdfs[0], run_id=run_id)
    page_uids = [first_puid]
    for pdf in pdfs[1:]:
        page_uids.append(append_pdf_run(db, first_run, pdf))
    controller = IndexingController(db, cfg)
    started = time.perf_counter()
    with block_python_network():
        outcome = controller.index_run(first_run)
    elapsed = time.perf_counter() - started
    return db, first_run, page_uids, controller, outcome, elapsed


def _identity_row(db: Database, run_id: str, page_uid: str):
    return db.conn.execute(
        "SELECT * FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
        (run_id, page_uid),
    ).fetchone()


def _project_field(db: Database, run_id: str, page_uid: str):
    row = db.conn.execute(
        "SELECT field_value FROM titleblock_fields WHERE run_id = ? AND page_uid = ? "
        "AND field_key = 'project_number' ORDER BY field_id",
        (run_id, page_uid),
    ).fetchone()
    return row["field_value"] if row is not None else None


def _evidence_value(row, key: str):
    try:
        evidence = json.loads(row["evidence_json"] or "{}")
    except (TypeError, ValueError):
        return None
    return evidence.get(key) if isinstance(evidence, dict) else None


def _observed(db: Database, run_id: str, page_uid: str) -> dict:
    """Stored identity, effective identity, scope, authority and project field."""

    row = _identity_row(db, run_id, page_uid)
    effective = identity_guard.effective_identity(row)
    return {
        "stored": row["full_identifier"],
        "titleblock_identifier": row["titleblock_identifier"],
        "identifier_source": row["identifier_source"],
        "effective": effective["full_identifier"],
        "guard_reason": identity_guard.guard_reason(row),
        "guard_evidence": (
            identity_guard.EVIDENCE_KEY in json.loads(row["evidence_json"] or "{}")
            if row["evidence_json"]
            else False
        ),
        "scope": _evidence_value(row, "identity_text_scope"),
        "authority": _evidence_value(row, "identifier_authority"),
        "project_field": _project_field(db, run_id, page_uid),
    }


def _assert_ocr_executed(controller, outcome) -> None:
    last = controller._last_ocr_outcome
    assert last is not None and last.observations, "real OCR must read the fixture"
    assert outcome.coverage_status in ("fully_analyzed", "partially_analyzed")


# ---------------------------------------------------------------------------
# Cases 1-4: project cell versus drawing-number cell
# ---------------------------------------------------------------------------


@pytest.mark.xfail(
    strict=True,
    reason=(
        "EV-15B-8D-T S1: on this upright render the identical project value reaches the "
        "page identity through the body-tile fallback, whose title-block parse persists no "
        "project_number field, so the 8D OCR project-field rule cannot compare and the "
        "effective identity keeps the project number"
    ),
)
def test_shape1_same_value_in_project_and_drawing_cell_is_rejected(tmp_path):
    image, draw = _blank_page()
    _draw_plain_title_block(draw, project="1280863", number="1280863")
    pdf = _image_to_pdf(tmp_path / "shape1-same.pdf", image)

    db, run_id, page_uids, controller, outcome, elapsed = _index_group(
        tmp_path, [pdf], "run-8dt-shape1"
    )
    row = _identity_row(db, run_id, page_uids[0])
    observed = _observed(db, run_id, page_uids[0])
    _record("shape1_same", elapsed=elapsed, **observed)
    _assert_ocr_executed(controller, outcome)

    # The extractor's column is unchanged (the guard is evidence, not a rewrite) ...
    assert row["full_identifier"] == "1280863"
    # ... and the effective view (what every cross-sheet consumer reads) is blank.
    assert identity_guard.effective_identity(row)["full_identifier"] is None
    assert identity_guard.guard_reason(row) == identity_guard.REASON_OCR_PROJECT_FIELD


def test_shape1_same_value_rotated_quarter_turn_is_rejected(tmp_path):
    image, draw = _blank_page()
    # The Stage 3 rotated fixture draws its block at the left edge and turns it,
    # which the proven rotation search reads.
    _draw_plain_title_block(
        draw,
        project="1280863",
        number="1280863",
        x=int(PIXELS_W * 0.08),
        y=int(PIXELS_H * 0.50),
    )
    pdf = _image_to_pdf(tmp_path / "shape1-rot90.pdf", image, rotation=90)

    db, run_id, page_uids, controller, outcome, elapsed = _index_group(
        tmp_path, [pdf], "run-8dt-shape1-rot90"
    )
    row = _identity_row(db, run_id, page_uids[0])
    observed = _observed(db, run_id, page_uids[0])
    _record("shape1_same_rot90", elapsed=elapsed, **observed)
    _assert_ocr_executed(controller, outcome)

    assert row["full_identifier"] == "1280863"
    assert identity_guard.effective_identity(row)["full_identifier"] is None
    assert identity_guard.guard_reason(row) == identity_guard.REASON_OCR_PROJECT_FIELD


def test_shape1_distinct_values_keep_the_drawing_number(tmp_path):
    image, draw = _blank_page()
    _draw_plain_title_block(draw, project="1280863", number="A-101")
    pdf = _image_to_pdf(tmp_path / "shape1-distinct.pdf", image)

    db, run_id, page_uids, controller, outcome, elapsed = _index_group(
        tmp_path, [pdf], "run-8dt-shape1-distinct"
    )
    row = _identity_row(db, run_id, page_uids[0])
    observed = _observed(db, run_id, page_uids[0])
    _record("shape1_distinct", elapsed=elapsed, **observed)
    _assert_ocr_executed(controller, outcome)

    assert identity_guard.effective_identity(row)["full_identifier"] == "A-101"


@pytest.fixture(scope="module")
def shape2_index(tmp_path_factory):
    """One real-OCR index of the two-values-in-one-cell page, shared by its two tests."""

    base = tmp_path_factory.mktemp("ev15b8d-t-shape2")
    image, draw = _blank_page()
    _draw_field_stack(
        draw,
        int(PIXELS_W * 0.62),
        int(PIXELS_H * 0.70),
        [
            ("PROJECT NO.", ["101481"]),
            ("DRAWING NO.", ["00-2-47-01", "101481"]),
            ("REVISION", ["C"]),
            ("SCALE", ["1:50"]),
        ],
    )
    pdf = _image_to_pdf(base / "shape2-two-values.pdf", image)
    db, run_id, page_uids, controller, outcome, elapsed = _index_group(
        base, [pdf], "run-8dt-shape2"
    )
    observed = _observed(db, run_id, page_uids[0])
    _record("shape2_two_values", elapsed=elapsed, **observed)
    _assert_ocr_executed(controller, outcome)
    return db, run_id, page_uids[0], observed


def test_shape2_two_values_in_the_drawing_number_cell(shape2_index):
    db, run_id, page_uid, _observed_row = shape2_index
    row = _identity_row(db, run_id, page_uid)

    # The numeric job number must never be the effective sheet identity.
    assert identity_guard.effective_identity(row)["full_identifier"] != "101481"


@pytest.mark.xfail(
    strict=True,
    reason="EV-15B-8D-T S2: two values in one cell, job number chosen by the engine",
)
def test_shape2_stored_identity_is_not_the_job_number(shape2_index):
    """Pins the open engine defect that the 8D guard currently masks in the effective view."""

    db, run_id, page_uid, _observed_row = shape2_index
    row = _identity_row(db, run_id, page_uid)
    assert row["full_identifier"] != "101481"


def test_shape3_project_value_left_of_the_drawing_number_label(tmp_path):
    image, draw = _blank_page()
    x = int(PIXELS_W * 0.62)
    y = int(PIXELS_H * 0.70)
    label_font = _font(14.0, DPI)
    value_font = _font(22.0, DPI)
    # The project value sits directly left of the drawing-number label; the true
    # drawing number is below the label.
    draw.text((x, y + _px(16.0)), "1280863", fill="black", font=value_font)
    draw.text((x + _px(130.0), y), "DRAWING NO.", fill="black", font=label_font)
    draw.text((x + _px(130.0), y + _px(55.0)), "A-101", fill="black", font=value_font)
    draw.text((x + _px(130.0), y + _px(150.0)), "REVISION", fill="black", font=label_font)
    draw.text((x + _px(130.0), y + _px(195.0)), "C", fill="black", font=value_font)
    draw.text((x, y + _px(150.0)), "SCALE", fill="black", font=label_font)
    draw.text((x, y + _px(195.0)), "1:50", fill="black", font=value_font)
    pdf = _image_to_pdf(tmp_path / "shape3-label-binding.pdf", image)

    db, run_id, page_uids, controller, outcome, elapsed = _index_group(
        tmp_path, [pdf], "run-8dt-shape3"
    )
    row = _identity_row(db, run_id, page_uids[0])
    observed = _observed(db, run_id, page_uids[0])
    _record("shape3_label_binding", elapsed=elapsed, **observed)
    _assert_ocr_executed(controller, outcome)

    effective = identity_guard.effective_identity(row)["full_identifier"]
    assert effective in (None, "A-101"), f"project value bound as the sheet identity: {observed}"


def test_control_block_keeps_the_drawing_number_without_guard_evidence(tmp_path):
    image, draw = _blank_page()
    _draw_plain_title_block(draw, project="1280863", number="A-101")
    pdf = _image_to_pdf(tmp_path / "control.pdf", image)

    db, run_id, page_uids, controller, outcome, elapsed = _index_group(
        tmp_path, [pdf], "run-8dt-control"
    )
    row = _identity_row(db, run_id, page_uids[0])
    observed = _observed(db, run_id, page_uids[0])
    _record("control", elapsed=elapsed, **observed)
    _assert_ocr_executed(controller, outcome)

    assert identity_guard.effective_identity(row)["full_identifier"] == "A-101"
    assert identity_guard.guard_reason(row) is None
    assert observed["guard_evidence"] is False


# ---------------------------------------------------------------------------
# Case 5: the five EV-15B-8A F1 shapes, both page halves, real block / blank
# ---------------------------------------------------------------------------

#: (text, dx_pt, dy_pt, size_pt) - the exact label texts of the 8A probe shapes.
F1_SHAPES: dict[str, dict] = {
    "notes_block_with_rev": {
        "number": "A-102",
        "lines": (
            ("NOTES", 0.0, 0.0, 14.0),
            ("DRAWING NO.", 0.0, 34.0, 14.0),
            ("A-102", 0.0, 55.0, 22.0),
            ("REV", 0.0, 100.0, 14.0),
            ("C", 0.0, 121.0, 22.0),
        ),
    },
    "single_row_register": {
        "number": "D-301",
        "lines": (
            ("DRAWING NO.", 0.0, 0.0, 14.0),
            ("REV", 150.0, 0.0, 14.0),
            ("D-301", 0.0, 21.0, 22.0),
            ("A", 150.0, 21.0, 22.0),
        ),
    },
    "detail_mini_title_block": {
        "number": "D-201",
        "lines": (
            ("DETAIL A", 0.0, 0.0, 14.0),
            ("DRAWING NO.", 30.0, 34.0, 14.0),
            ("D-201", 30.0, 55.0, 22.0),
            ("REVISION", 30.0, 100.0, 14.0),
            ("B", 30.0, 121.0, 22.0),
            ("SCALE", 30.0, 166.0, 14.0),
            ("1:20", 30.0, 187.0, 22.0),
        ),
    },
    "foreign_discipline_stamp": {
        "number": "V-9001",
        "lines": (
            ("VENDOR LTD", 0.0, 0.0, 14.0),
            ("DRAWING NO.", 0.0, 34.0, 14.0),
            ("V-9001", 0.0, 55.0, 22.0),
            ("REV", 0.0, 100.0, 14.0),
            ("C", 0.0, 121.0, 22.0),
            ("PROJECT NO.", 0.0, 166.0, 14.0),
            ("P-777", 0.0, 187.0, 22.0),
        ),
    },
    "keynote_legend": {
        "number": "K-1",
        "lines": (
            ("KEYNOTE LEGEND", 0.0, 0.0, 14.0),
            ("SHEET NO.", 0.0, 34.0, 14.0),
            ("REV", 150.0, 34.0, 14.0),
            ("K-1", 0.0, 55.0, 22.0),
            ("A", 150.0, 55.0, 22.0),
        ),
    },
}

HALVES = ("left", "right")
REAL_BLOCKS = ("present", "absent")

#: Combinations measured to yield the shape's own number today. Each is a strict
#: xfail asserting the correct behaviour so a fix turns it into a strict XPASS.
#: Measured 2026-11-16: with no legible real title block the shape number is the
#: page identity in both halves for all five shapes. With a legible real block the
#: block's number wins in the left half and the page is silent in the right half.
#: EV-15B-8F: the gate (three distinct non-revision labels near the drawing-number label) refuses all
#: five shapes in the effective view, so no combination is an open defect any more. The stored column
#: is still the OCR reading by design; the effective view is what every consumer reads.
F1_XFAIL: dict[tuple[str, str, str], str] = {}


class _F1Harness:
    """Index each shape's four page variants once with real OCR (one run each)."""

    def __init__(self, factory) -> None:
        self._factory = factory
        self._rows: dict[str, dict[tuple[str, str], dict]] = {}

    def rows(self, shape: str) -> dict[tuple[str, str], dict]:
        if shape not in self._rows:
            self._rows[shape] = self._index_shape(shape)
        return self._rows[shape]

    def _index_shape(self, shape: str) -> dict[tuple[str, str], dict]:
        base = self._factory.mktemp(f"ev15b8d-t-{shape}")
        pdfs: list[Path] = []
        keys: list[tuple[str, str]] = []
        for real_block in REAL_BLOCKS:
            for half in HALVES:
                image, draw = _blank_page()
                if real_block == "present":
                    _draw_plain_title_block(
                        draw, project=REAL_BLOCK_PROJECT, number=REAL_BLOCK_NUMBER
                    )
                origin_x = (
                    int(PIXELS_W * 0.06) if half == "left" else int(PIXELS_W * 0.55)
                )
                origin_y = int(PIXELS_H * 0.06)
                _draw_shape(draw, origin_x, origin_y, F1_SHAPES[shape]["lines"])
                pdfs.append(
                    _image_to_pdf(
                        base / f"{shape}-{real_block}-{half}.pdf",
                        image,
                    )
                )
                keys.append((real_block, half))
        started = time.perf_counter()
        db, run_id, page_uids, controller, outcome, elapsed = _index_group(
            base, pdfs, f"run-8dt-f1-{shape}"
        )
        records: dict[tuple[str, str], dict] = {}
        for key, page_uid in zip(keys, page_uids):
            observed = _observed(db, run_id, page_uid)
            try:
                evidence = json.loads(_identity_row(db, run_id, page_uid)["evidence_json"] or "{}")
            except (TypeError, ValueError):
                evidence = {}
            observed["ocr_executed"] = bool(
                controller._last_ocr_outcome
                and controller._last_ocr_outcome.observations
            )
            observed["coverage_status"] = outcome.coverage_status
            observed["evidence_keys"] = sorted(evidence)[:12]
            records[key] = observed
            _record(f"f1_{shape}_{key[0]}_{key[1]}", elapsed=elapsed, **observed)
        return records


@pytest.fixture(scope="session")
def f1_harness(tmp_path_factory) -> _F1Harness:
    return _F1Harness(tmp_path_factory)


def _f1_params():
    params = []
    for shape in sorted(F1_SHAPES):
        for real_block in REAL_BLOCKS:
            for half in HALVES:
                reason = F1_XFAIL.get((shape, real_block, half))
                marks = (
                    pytest.mark.xfail(
                        strict=True,
                        reason=f"EV-15B-8D-T F1: {shape} adopted ({real_block} block, {half} half)",
                    ),
                ) if reason else ()
                params.append(
                    pytest.param(
                        shape,
                        real_block,
                        half,
                        marks=marks,
                        id=f"{shape}-{real_block}-{half}",
                    )
                )
    return params


@pytest.mark.parametrize("shape,real_block,half", _f1_params())
def test_f1_body_shape_is_never_the_sheet_identity(
    shape, real_block, half, f1_harness
):
    record = f1_harness.rows(shape)[(real_block, half)]
    shape_number = F1_SHAPES[shape]["number"]

    assert record["ocr_executed"], f"real OCR did not execute: {record}"
    assert record["effective"] != shape_number, (
        f"{shape} in the {half} half ({real_block} real block) became the effective identity: {record}"
    )
    if real_block == "present":
        # A legible real title block's own number must win, or the page be silent.
        assert record["effective"] in (None, REAL_BLOCK_NUMBER), (
            f"{shape} won over the legible real block: {record}"
        )
