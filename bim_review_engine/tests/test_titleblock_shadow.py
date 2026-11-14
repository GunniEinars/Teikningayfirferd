"""Synthetic tests for the inert shadow title-block reader (EV-9C).

Every fixture here is generated in the test: no real drawing, project number,
title, family or file name is used. The tests exercise the production module
(``bim_engine.titleblock_shadow``) and the DEV wrapper, never a copy of the
logic.
"""

from __future__ import annotations

import ast
import csv
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path

import pytest

from bim_engine import titleblock_shadow as shadow
from bim_engine.extraction import PageCoordinateFrame
from bim_engine.profiles import _GRAMMAR_PRIORITY
from bim_engine.textgroups import SpanRef

ENGINE_ROOT = Path(__file__).resolve().parents[1]
TOOLS = ENGINE_ROOT / "tools"


# ---------------------------------------------------------------------------
# Fixture builders
# ---------------------------------------------------------------------------


def span(
    text: str,
    x: float,
    y: float,
    *,
    size: float = 10.0,
    width: float | None = None,
    block: int = 0,
    line: int = 0,
    index: int = 0,
    direction: tuple[float, float] = (1.0, 0.0),
) -> SpanRef:
    """One synthetic stored span at `(x, y)` in the visual frame."""
    box_width = width if width is not None else max(6.0 * len(text), 12.0)
    return SpanRef(
        block_no=block,
        line_no=line,
        span_no=index,
        text=text,
        x0=x,
        y0=y,
        x1=x + box_width,
        y1=y + size * 1.2,
        size=size,
        direction_x=direction[0],
        direction_y=direction[1],
    )


def page(
    spans: list[SpanRef],
    *,
    width: float = 1190.0,
    height: float = 842.0,
    rotation: int = 0,
    page_uid: str = "page-1",
    file_key: str = "file-1",
    engine: dict[str, str] | None = None,
) -> shadow.PageInput:
    """Wrap synthetic spans as a page input (optionally with engine values)."""
    return shadow.PageInput(
        page_uid=page_uid,
        file_key=file_key,
        width=width,
        height=height,
        rotation=rotation,
        spans=tuple(spans),
        engine_values=engine or {},
    )


def block_labels(
    *,
    x: float = 100.0,
    y: float = 480.0,
    number_label: str = "TEIKNINGANÚMER:",
    extra: tuple[str, ...] = ("VERKNÚMER:",),
) -> list[SpanRef]:
    """Two recognised labels, spatially close: a title-block cluster."""
    spans = [span(number_label, x, y, block=0, line=0)]
    for offset, text in enumerate(extra, start=1):
        spans.append(span(text, x, y + 30.0 * offset, block=0, line=offset))
    return spans


def to_stored(
    spans: list[SpanRef],
    *,
    width: float,
    height: float,
    rotation: int,
) -> list[SpanRef]:
    """Inverse of the reader's visual transform: lay text out visually."""
    frame = PageCoordinateFrame(width=width, height=height, rotation=rotation)
    out: list[SpanRef] = []
    for item in spans:
        box = frame.to_stored_box((item.x0, item.y0, item.x1, item.y1))
        dx, dy = frame.to_stored_direction(item.direction_x, item.direction_y)
        out.append(
            SpanRef(
                block_no=item.block_no,
                line_no=item.line_no,
                span_no=item.span_no,
                text=item.text,
                x0=box[0],
                y0=box[1],
                x1=box[2],
                y1=box[3],
                size=item.size,
                direction_x=dx,
                direction_y=dy,
            )
        )
    return out


# ---------------------------------------------------------------------------
# Label slots and split values
# ---------------------------------------------------------------------------


def test_value_right_of_label():
    spans = block_labels()
    spans.append(span("Q-1001", 320.0, 480.0, block=0, line=0, index=1))
    spans.append(span("99001", 320.0, 510.0, block=0, line=1, index=1))
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.number == "Q-1001"


def test_value_below_label():
    spans = [
        span("TEIKNINGANÚMER:", 100.0, 480.0, block=0, line=0),
        span("Q-2002", 100.0, 512.0, block=0, line=1),
        span("VERKNÚMER:", 400.0, 480.0, block=0, line=0, index=1),
        span("99002", 400.0, 512.0, block=0, line=1, index=1),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.number == "Q-2002"
    assert reading.project == "99002"


def test_value_above_label():
    spans = [
        span("Q-3003", 100.0, 440.0, block=0, line=0),
        span("TEIKNINGANÚMER:", 100.0, 480.0, block=0, line=1),
        span("VERKNÚMER:", 400.0, 480.0, block=0, line=1, index=1),
        span("99003", 400.0, 440.0, block=0, line=0, index=1),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.number == "Q-3003"
    assert reading.project == "99003"


def test_number_split_across_two_spans():
    spans = block_labels()
    spans.append(span("Q-40", 320.0, 480.0, block=0, line=0, index=1, width=24.0))
    spans.append(span("04", 345.0, 480.0, block=0, line=0, index=2, width=12.0))
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.number == "Q-4004"


def test_letter_spaced_number_is_joined():
    spans = block_labels()
    spans.append(span("Q", 320.0, 480.0, block=0, line=0, index=1, width=6.0))
    spans.append(span("-", 327.5, 480.0, block=0, line=0, index=2, width=3.0))
    spans.append(span("5005", 331.5, 480.0, block=0, line=0, index=3, width=24.0))
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.number == "Q-5005"


@pytest.mark.parametrize("rotation", [90, 270])
def test_rotated_page_reads_in_the_visual_frame(rotation):
    visual = block_labels()
    visual.append(span("Q-6006", 320.0, 480.0, block=0, line=0, index=1))
    visual.append(span("99006", 320.0, 510.0, block=0, line=1, index=1))
    stored = to_stored(visual, width=1190.0, height=842.0, rotation=rotation)
    reading = shadow.read_document(
        [page(stored, rotation=rotation)]
    )["page-1"]
    assert reading.number == "Q-6006"


# ---------------------------------------------------------------------------
# File-level constant guard
# ---------------------------------------------------------------------------


def _sheet_spans(
    number: str,
    *,
    job_label: str | None = "VERKNÚMER:",
    job: str = "99001",
    x: float = 100.0,
    y: float = 480.0,
) -> list[SpanRef]:
    """A minimal labelled sheet: number, date cell and job number."""
    spans = [
        span("TEIKNINGANÚMER:", x, y, block=0, line=0),
        span(number, x + 220.0, y, block=0, line=0, index=1),
        span("DAGS:", x, y + 30.0, block=0, line=1),
        span("05.06.2024", x + 220.0, y + 30.0, block=0, line=1, index=1),
    ]
    if job_label is not None:
        spans.append(span(job_label, x, y + 60.0, block=0, line=2))
        spans.append(span(job, x + 220.0, y + 60.0, block=0, line=2, index=1))
    else:
        spans.append(span(job, x, y + 60.0, block=0, line=2))
    return spans


def test_job_number_repeated_on_every_page_is_not_the_sheet_number():
    pages = [
        page(
            _sheet_spans(f"Q-70{index:02d}"),
            page_uid=f"p{index}",
            file_key="file-A",
        )
        for index in range(5)
    ]
    readings = shadow.read_document(pages)
    assert [readings[f"p{i}"].number for i in range(5)] == [
        f"Q-70{i:02d}" for i in range(5)
    ]
    assert all(readings[f"p{i}"].project == "99001" for i in range(5))


def test_unlabelled_job_number_constant_is_reported_as_project():
    pages = [
        page(
            _sheet_spans(f"Q-80{index:02d}", job_label=None),
            page_uid=f"p{index}",
            file_key="file-B",
        )
        for index in range(5)
    ]
    readings = shadow.read_document(pages)
    for index in range(5):
        assert readings[f"p{index}"].number == f"Q-80{index:02d}"
        assert readings[f"p{index}"].project == "99001"


def test_single_page_file_with_a_job_number_is_unaffected():
    reading = shadow.read_document(
        [page(_sheet_spans("Q-9001"), page_uid="only", file_key="file-C")]
    )["only"]
    assert reading.number == "Q-9001"
    assert reading.project == "99001"


def test_two_pages_of_one_file_may_share_a_sheet_number():
    numbers = ["Q-1100", "Q-1101", "Q-1102", "Q-1102", "Q-1104", "Q-1105"]
    pages = [
        page(_sheet_spans(number), page_uid=f"p{i}", file_key="file-D")
        for i, number in enumerate(numbers)
    ]
    readings = shadow.read_document(pages)
    assert readings["p2"].number == "Q-1102"
    assert readings["p3"].number == "Q-1102"


# ---------------------------------------------------------------------------
# Non-identifiers
# ---------------------------------------------------------------------------


def test_date_next_to_a_label_is_not_a_number():
    spans = [
        span("TEIKNINGANÚMER:", 100.0, 480.0, block=0, line=0),
        span("DAGS:", 100.0, 510.0, block=0, line=1),
        span("2024-05-06", 320.0, 510.0, block=0, line=1, index=1),
        span("VERKNÚMER:", 100.0, 540.0, block=0, line=2),
        span("99004", 320.0, 540.0, block=0, line=2, index=1),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.number == ""


def test_page_count_is_never_the_sheet_number():
    spans = [
        span("TEIKNINGANÚMER:", 100.0, 480.0, block=0, line=0),
        span("7 OF 35 SHEETS", 320.0, 480.0, block=0, line=0, index=1),
        span("VERKNÚMER:", 100.0, 540.0, block=0, line=2),
        span("99005", 320.0, 540.0, block=0, line=2, index=1),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.number == ""


def test_revision_dash_is_silent():
    spans = [
        span("TEIKNINGANÚMER:", 100.0, 480.0, block=0, line=0),
        span("Q-1200", 320.0, 480.0, block=0, line=0, index=1),
        span("ÚTGÁFA:", 100.0, 540.0, block=0, line=2),
        span("-", 320.0, 540.0, block=0, line=2, index=1),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.revision == ""


def test_a_date_cell_is_not_a_revision():
    spans = [
        span("TEIKNINGANÚMER:", 100.0, 480.0, block=0, line=0),
        span("Q-1300", 320.0, 480.0, block=0, line=0, index=1),
        span("ÚTGÁFA:", 100.0, 540.0, block=0, line=2),
        span("2024-05-06", 100.0, 560.0, block=0, line=3),
        span("BREYTING Á STAÐSETNINGU", 260.0, 560.0, block=0, line=3, index=1),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.revision == ""


def test_revision_history_cell_in_the_label_column_is_read():
    spans = [
        span("TEIKNINGANÚMER:", 100.0, 480.0, block=0, line=0),
        span("Q-1350", 320.0, 480.0, block=0, line=0, index=1),
        span("ÚTGÁFA:", 100.0, 540.0, block=0, line=2),
        span("A", 100.0, 560.0, block=0, line=3),
        span("2024-05-06", 140.0, 560.0, block=0, line=3, index=1),
        span("FIRST ISSUE", 260.0, 560.0, block=0, line=3, index=2),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.revision == "A"


def test_labelled_revision_cell_is_read():
    spans = [
        span("TEIKNINGANÚMER:", 100.0, 480.0, block=0, line=0),
        span("Q-1400", 320.0, 480.0, block=0, line=0, index=1),
        span("ÚTGÁFA:", 100.0, 540.0, block=0, line=2),
        span("B", 320.0, 540.0, block=0, line=2, index=1),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.revision == "B"


def test_register_page_stays_silent():
    # A table heading with no title-block vocabulary and no sheet identity.
    spans = [
        span("SKRÁ", 100.0, 100.0, block=0, line=0),
        span("Q-1501", 100.0, 140.0, block=0, line=1),
        span("Q-1502", 100.0, 170.0, block=0, line=2),
        span("Q-1503", 100.0, 200.0, block=0, line=3),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.number == "" and reading.title == ""


def test_missing_native_text_stays_silent():
    reading = shadow.read_document([page([])])["page-1"]
    assert reading.number == "" and reading.title == ""


def test_unknown_rotation_fails_closed():
    spans = block_labels()
    spans.append(span("Q-1600", 320.0, 480.0, block=0, line=0, index=1))
    reading = shadow.read_document([page(spans, rotation=45)])["page-1"]
    assert reading.number == ""
    assert reading.trace["page"] == "frame_unknown"


# ---------------------------------------------------------------------------
# Titles
# ---------------------------------------------------------------------------


WORDS = (
    "DISTINCT RADIATOR LAYOUT ONE",
    "DISTINCT RADIATOR LAYOUT TWO",
    "DISTINCT RADIATOR LAYOUT THREE",
)


def test_title_excludes_the_project_caption():
    pages = []
    for index in range(3):
        spans = [
            span("SYNTHETIC CAPTION LINE", 100.0, 455.0, block=0, line=0),
            span(WORDS[index], 100.0, 472.0, block=0, line=1),
            span("TEIKNINGANÚMER:", 100.0, 490.0, block=0, line=2),
            span(f"Q-17{index:02d}", 320.0, 490.0, block=0, line=2, index=1),
            span("VERKNÚMER:", 100.0, 515.0, block=0, line=3),
        ]
        pages.append(page(spans, page_uid=f"p{index}", file_key="file-E"))
    readings = shadow.read_document(pages)
    assert readings["p0"].title == WORDS[0]
    assert readings["p1"].title == WORDS[1]


def test_ambiguous_title_rows_stay_silent():
    spans = [
        span("TEIKNINGANÚMER:", 100.0, 490.0, block=0, line=2),
        span("Q-1800", 320.0, 490.0, block=0, line=2, index=1),
        span("VERKNÚMER:", 100.0, 515.0, block=0, line=3),
        span("FIRST POSSIBLE TEXT LINE", 100.0, 455.0, block=0, line=0),
        span("SECOND POSSIBLE TEXT LINE", 100.0, 472.0, block=0, line=1),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.title == ""


# ---------------------------------------------------------------------------
# Determinism, imports and literals
# ---------------------------------------------------------------------------


def test_determinism_is_byte_identical():
    spans = _sheet_spans("Q-1900")
    pages = [page(spans, page_uid="p0", file_key="file-F")]
    first = shadow.read_document(pages)["p0"].to_row()
    second = shadow.read_document(pages)["p0"].to_row()
    assert first == second


ALLOWED_MODULES = {
    "__future__",
    "re",
    "dataclasses",
    "typing",
    "extraction",
    "profiles",
    "textgroups",
}


def test_module_imports_nothing_from_rule_bridge_or_persistence():
    tree = ast.parse((ENGINE_ROOT / "bim_engine" / "titleblock_shadow.py").read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                imported.add(node.module or "")
            else:
                imported.add((node.module or "").split(".")[0])
    assert imported <= ALLOWED_MODULES, imported


def test_grammar_order_matches_the_owner_in_profiles():
    assert shadow.GRAMMAR_ORDER == dict(_GRAMMAR_PRIORITY)


def test_module_contains_no_identifier_shaped_literal():
    import re

    tree = ast.parse((ENGINE_ROOT / "bim_engine" / "titleblock_shadow.py").read_text(encoding="utf-8"))
    pattern = re.compile(r"^[A-Za-z]{1,4}-\d{2,5}$")
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            assert not pattern.match(node.value), node.value


# ---------------------------------------------------------------------------
# DEV wrapper: read-only access, map guard, byte determinism
# ---------------------------------------------------------------------------


def _make_database(directory: Path) -> str:
    """Create a throw-away run database with one labelled page; returns its path."""
    database = directory / "bim_review.sqlite3"
    connection = sqlite3.connect(database)
    connection.executescript(
        """
        CREATE TABLE pages (
            page_uid TEXT PRIMARY KEY, sha256 TEXT, page_index INTEGER,
            width_pt REAL, height_pt REAL,
            crop_x0 REAL, crop_y0 REAL, crop_x1 REAL, crop_y1 REAL,
            rect_x0 REAL, rect_y0 REAL, rect_x1 REAL, rect_y1 REAL,
            rotation INTEGER
        );
        CREATE TABLE text_spans (
            page_uid TEXT, block_no INTEGER, line_no INTEGER, span_no INTEGER,
            text TEXT, x0 REAL, y0 REAL, x1 REAL, y1 REAL,
            font TEXT, size REAL, direction_x REAL, direction_y REAL
        );
        """
    )
    connection.execute(
        "INSERT INTO pages VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ("uid-1", "sha-1", 0, 1190.0, 842.0, 0.0, 0.0, 1190.0, 842.0,
         0.0, 0.0, 1190.0, 842.0, 0),
    )
    rows = [
        ("TEIKNINGANÚMER:", 100.0, 480.0, 240.0, 492.0),
        ("Q-2001", 320.0, 480.0, 380.0, 492.0),
        ("VERKNÚMER:", 100.0, 510.0, 220.0, 522.0),
    ]
    for index, (text, x0, y0, x1, y1) in enumerate(rows):
        connection.execute(
            "INSERT INTO text_spans VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("uid-1", 0, index, 0, text, x0, y0, x1, y1, "F1", 10.0, 1.0, 0.0),
        )
    connection.commit()
    connection.close()
    return str(database)


def _write_map(path: Path, data_dir: Path) -> None:
    """Write a one-page map that names `data_dir`."""
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(("sample_id", "family", "data_dir", "page_uid", "file_index", "page_index"))
        writer.writerow(("S-1", "synth", str(data_dir), "uid-1", 0, 0))


def test_wrapper_reads_read_only_and_is_byte_deterministic(tmp_path):
    database = _make_database(tmp_path)
    before = hashlib.sha256(Path(database).read_bytes()).hexdigest()
    mapping = tmp_path / "map.tsv"
    _write_map(mapping, tmp_path)
    sys.path.insert(0, str(TOOLS.parent))
    import tools.titleblock_shadow as wrapper  # noqa: WPS433

    out_a = tmp_path / "a.tsv"
    out_b = tmp_path / "b.tsv"
    assert wrapper.main(["--map", str(mapping), "--out", str(out_a)]) == 0
    assert wrapper.main(["--map", str(mapping), "--out", str(out_b)]) == 0
    assert out_a.read_bytes() == out_b.read_bytes()
    assert hashlib.sha256(Path(database).read_bytes()).hexdigest() == before
    with open(out_a, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    assert rows[0]["number"] == "Q-2001"


def test_wrapper_refuses_a_directory_it_was_not_given(tmp_path):
    database = _make_database(tmp_path)
    mapping = tmp_path / "map.tsv"
    _write_map(mapping, tmp_path)
    sys.path.insert(0, str(TOOLS.parent))
    import tools.titleblock_shadow as wrapper  # noqa: WPS433

    allowed = wrapper.allowed_dirs(
        [{"data_dir": str(tmp_path)}]
    )
    with pytest.raises(SystemExit):
        wrapper.checked_dir(str(tmp_path / "other"), allowed)
    assert wrapper.checked_dir(str(tmp_path), allowed)

    other = tmp_path / "elsewhere"
    other.mkdir()
    os.replace(database, other / "bim_review.sqlite3")
    with pytest.raises(SystemExit):
        wrapper.main(["--map", str(mapping), "--out", str(tmp_path / "c.tsv")])


# ---------------------------------------------------------------------------
# EV-9C-F: label slots, the declared number cell, revision cues, composed mode
# ---------------------------------------------------------------------------


def test_a_trailing_caption_after_a_label_is_not_the_number():
    spans = [
        span("TEIKNINGANÚMER: SYNTHETIC NOTE", 100.0, 480.0, block=0, line=0),
        span("Q-3003", 100.0, 448.0, block=0, line=0, index=1),
        span("VERKNÚMER:", 400.0, 480.0, block=0, line=0, index=2),
        span("99003", 400.0, 512.0, block=0, line=1, index=2),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.number == "Q-3003"


def test_two_different_values_next_to_the_number_label_stay_silent():
    spans = [
        span("TEIKNINGANÚMER:", 100.0, 480.0, block=0, line=0),
        span("Q-4004", 100.0, 448.0, block=0, line=0, index=1),
        span("Q-9999", 100.0, 512.0, block=0, line=1, index=1),
        span("VERKNÚMER:", 400.0, 480.0, block=0, line=0, index=2),
        span("99004", 400.0, 512.0, block=0, line=1, index=2),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.number == ""


def test_a_labelled_dotted_number_is_read():
    spans = [
        span("TEIKNINGANÚMER:", 100.0, 480.0, block=0, line=0),
        span("99.99.99", 320.0, 480.0, block=0, line=0, index=1),
        span("VERKNÚMER:", 100.0, 540.0, block=0, line=2),
        span("99005", 320.0, 540.0, block=0, line=2, index=1),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.number == "99.99.99"


def test_a_date_in_the_declared_number_cell_is_silent():
    spans = [
        span("TEIKNINGANÚMER:", 100.0, 480.0, block=0, line=0),
        span("2024-05-06", 320.0, 480.0, block=0, line=0, index=1),
        span("VERKNÚMER:", 100.0, 540.0, block=0, line=2),
        span("99006", 320.0, 540.0, block=0, line=2, index=1),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.number == ""


def test_a_band_that_joins_two_columns_is_not_a_title():
    spans = [
        span("TEIKNINGANÚMER:", 100.0, 490.0, block=0, line=0),
        span("Q-5005", 320.0, 490.0, block=0, line=0, index=1),
        span("VERKNÚMER:", 100.0, 515.0, block=0, line=1, index=1),
        span("FIRST CELL WORDS", 100.0, 455.0, block=0, line=0, index=2),
        span("SECOND CELL WORDS", 600.0, 455.0, block=0, line=0, index=3),
    ]
    reading = shadow.read_document([page(spans)])["page-1"]
    assert reading.title == ""


def _composed_pages():
    """Two files: one page with engine values, one page without."""
    engine_spans = _sheet_spans("Q-7007")
    shadow_spans = _sheet_spans("Q-7008")
    return [
        page(
            engine_spans,
            page_uid="engine",
            file_key="file-1",
            engine={
                "number": "Q-8008",
                "title": "ENGINE TITLE",
                "revision": "D",
                "project": "99008",
            },
        ),
        page(shadow_spans, page_uid="shadow", file_key="file-2"),
    ]


def test_composed_keeps_the_engine_value_unless_a_guard_rejects_it():
    readings = shadow.read_document(_composed_pages(), mode="composed")
    assert readings["engine"].number == "Q-8008"
    assert readings["engine"].title == "ENGINE TITLE"
    assert readings["engine"].revision == "D"
    assert readings["engine"].project == "99008"


def test_composed_falls_back_to_shadow_when_the_engine_is_empty():
    readings = shadow.read_document(_composed_pages(), mode="composed")
    assert readings["shadow"].number == "Q-7008"
    assert readings["shadow"].project == "99001"


def test_composed_rejects_a_per_file_number_constant():
    pages = [
        page(
            _sheet_spans(f"Q-91{index:02d}"),
            page_uid=f"p{index}",
            file_key="file-C",
            engine={
                "number": "99001",
                "project": "99001",
                "title": "",
                "revision": "",
            },
        )
        for index in range(5)
    ]
    readings = shadow.read_document(pages, mode="composed")
    assert [readings[f"p{i}"].number for i in range(5)] == [
        f"Q-91{i:02d}" for i in range(5)
    ]
    assert all(readings[f"p{i}"].project == "99001" for i in range(5))


def test_composed_rejects_a_project_number_used_as_the_sheet_number():
    pages = [
        page(
            _sheet_spans("Q-9201"),
            engine={
                "number": "990001",
                "project": "990001",
                "title": "",
                "revision": "",
            },
        )
    ]
    reading = shadow.read_document(pages, mode="composed")["page-1"]
    assert reading.number != "990001"
    assert reading.project == "990001"


def test_composed_rejects_a_prose_project_value():
    spans = [
        span("TEIKNINGANÚMER:", 100.0, 480.0, block=0, line=0),
        span("Q-9301", 320.0, 480.0, block=0, line=0, index=1),
        span("VERKNÚMER:", 100.0, 540.0, block=0, line=2),
        span("99031", 320.0, 540.0, block=0, line=2, index=1),
    ]
    reading = shadow.read_document(
        [
            page(
                spans,
                engine={
                    "number": "",
                    "project": "Firm: Example | Studio: Example",
                    "title": "",
                    "revision": "",
                },
            )
        ],
        mode="composed",
    )["page-1"]
    assert reading.project == "99031"


def test_composed_non_drawing_page_emits_nothing():
    spans = [
        span("HEITI", 100.0, 100.0, block=0, line=0),
        span("A SYNTHETIC TABLE ROW", 100.0, 130.0, block=0, line=1),
        span("ANOTHER SYNTHETIC ROW", 100.0, 160.0, block=0, line=2),
    ]
    reading = shadow.read_document(
        [
            page(
                spans,
                engine={
                    "number": "",
                    "title": "ENGINE TITLE",
                    "revision": "E",
                    "project": "99041",
                },
            )
        ],
        mode="composed",
    )["page-1"]
    assert reading.number == ""
    assert reading.title == ""
    assert reading.revision == ""
    assert reading.project == ""


def test_composed_mode_is_deterministic():
    first = shadow.read_document(_composed_pages(), mode="composed")
    second = shadow.read_document(_composed_pages(), mode="composed")
    assert {k: v.to_row() for k, v in first.items()} == {
        k: v.to_row() for k, v in second.items()
    }

# ---------------------------------------------------------------------------
# EV-9C-G: guard mode, whole-file context and the frozen ablation
# ---------------------------------------------------------------------------


def _guard_page(
    spans: list[SpanRef],
    *,
    uid: str = "g-1",
    file_key: str = "file-G",
    engine: dict[str, str] | None = None,
) -> shadow.PageInput:
    """One guard-mode page input with engine values."""
    return page(spans, page_uid=uid, file_key=file_key, engine=engine)


def test_guard_keeps_the_engine_number_and_has_no_shadow_fallback():
    # The shadow reads a number; the engine persisted none. Guard stays silent.
    reading = shadow.read_document(
        [_guard_page(_sheet_spans("Q-7501"), engine={"number": ""})],
        mode="guard",
    )["g-1"]
    assert reading.number == ""


def test_guard_copies_the_engine_title_and_revision_byte_for_byte():
    engine_title = "SYNTHETIC  TITLE WITH  DOUBLE  SPACES"
    reading = shadow.read_document(
        [
            _guard_page(
                _sheet_spans("Q-7502"),
                engine={
                    "number": "Q-7502",
                    "title": engine_title,
                    "revision": "B2",
                    "project": "77002",
                },
            )
        ],
        mode="guard",
    )["g-1"]
    assert reading.title == engine_title
    assert reading.revision == "B2"
    assert reading.number == "Q-7502"


def test_guard_recovers_the_project_from_the_shadow_reader():
    reading = shadow.read_document(
        [
            _guard_page(
                _sheet_spans("Q-7503", job="99073"),
                engine={"number": "Q-7503", "project": ""},
            )
        ],
        mode="guard",
    )["g-1"]
    assert reading.project == "99073"


def test_guard_rejects_a_number_that_is_the_pages_project():
    reading = shadow.read_document(
        [
            _guard_page(
                _sheet_spans("Q-7504"),
                engine={"number": "990001", "project": "990001"},
            )
        ],
        mode="guard",
    )["g-1"]
    assert reading.number == ""
    assert reading.project == "990001"


def test_guard_rejects_a_per_file_engine_number_constant():
    pages = [
        _guard_page(
            _sheet_spans(f"Q-75{index:02d}"),
            uid=f"g{index}",
            file_key="file-H",
            engine={
                "number": "880031",
                "project": "77003",
                "title": "",
                "revision": "",
            },
        )
        for index in range(4)
    ]
    readings = shadow.read_document(pages, mode="guard")
    assert [readings[f"g{i}"].number for i in range(4)] == [""] * 4


def test_guard_options_ablate_the_project_role():
    pages = [
        _guard_page(
            _sheet_spans("Q-7505"),
            engine={"number": "990002", "project": "990002"},
        )
    ]
    full = shadow.read_document(pages, mode="guard")
    ablated = shadow.read_document(
        pages, mode="guard", options=shadow.GuardOptions(project_role=False)
    )
    assert full["g-1"].number == ""
    assert ablated["g-1"].number == "990002"


def test_guard_options_ablate_the_digit_overlap_rule():
    numbers = ["9900127", "990012", "990012", "990012"]
    pages = [
        _guard_page(
            _sheet_spans(f"Q-76{index:02d}"),
            uid=f"d{index}",
            file_key="file-I",
            engine={
                "number": number,
                "project": "77004",
                "title": "",
                "revision": "",
            },
        )
        for index, number in enumerate(numbers)
    ]
    # EV-9C-G-G: digit containment is off by default; only the explicit
    # variant treats a constant plus a suffix as that constant.
    default = shadow.read_document(pages, mode="guard")
    overlap = shadow.read_document(
        pages, mode="guard", options=shadow.GuardOptions(digit_overlap=True)
    )
    assert default["d0"].number == "9900127"
    assert overlap["d0"].number == ""
    # The exact repeats are rejected either way.
    assert [default[f"d{i}"].number for i in (1, 2, 3)] == [""] * 3


def test_guard_options_ablate_the_shadow_constant_set():
    # Every page prints the job number 99001; the engine numbers are distinct,
    # so only the shadow's own constant set can reject page 0's 99001.
    numbers = ["99001", "Q-7801", "Q-7802"]
    spans_pages = []
    for index, number in enumerate(numbers):
        spans_pages.append(
            _guard_page(
                _sheet_spans(f"Q-77{index:02d}"),
                uid=f"s{index}",
                file_key="file-J",
                engine={
                    "number": number,
                    "project": "77005",
                    "title": "",
                    "revision": "",
                },
            )
        )
    with_shadow = shadow.read_document(
        spans_pages,
        mode="guard",
        options=shadow.GuardOptions(shadow_constants=True),
    )
    frozen_default = shadow.read_document(spans_pages, mode="guard")
    assert with_shadow["s0"].number == ""
    assert frozen_default["s0"].number == "99001"


def test_guard_non_drawing_page_emits_no_number_or_project_but_keeps_title():
    spans = [
        span("HEITI", 100.0, 100.0, block=0, line=0),
        span("A SYNTHETIC TABLE ROW", 100.0, 130.0, block=0, line=1),
    ]
    reading = shadow.read_document(
        [
            _guard_page(
                spans,
                engine={
                    "number": "",
                    "title": "ENGINE TITLE",
                    "revision": "E",
                    "project": "99041",
                },
            )
        ],
        mode="guard",
    )["g-1"]
    assert reading.number == ""
    assert reading.project == ""
    assert reading.title == "ENGINE TITLE"
    assert reading.revision == "E"


def test_guard_mode_is_deterministic():
    pages = [_guard_page(_sheet_spans("Q-7506"), engine={"number": "Q-7506"})]
    first = shadow.read_document(pages, mode="guard")
    second = shadow.read_document(pages, mode="guard")
    assert {k: v.trace for k, v in first.items()} == {
        k: v.trace for k, v in second.items()
    }
    assert {k: v.to_row() for k, v in first.items()} == {
        k: v.to_row() for k, v in second.items()
    }


# -- EV-9C-G-F: the project gate, one frozen default, never worse -------------


def _unreadable_number_sheet(job: str = "99071") -> list[SpanRef]:
    """A sheet whose declared number cell holds a date (no admitted number)."""
    return [
        span("TEIKNINGANÚMER:", 100.0, 480.0, block=0, line=0),
        span("2024-05-06", 320.0, 480.0, block=0, line=0, index=1),
        span("VERKNÚMER:", 100.0, 540.0, block=0, line=2),
        span(job, 320.0, 540.0, block=0, line=2, index=1),
    ]


def test_module_default_is_the_tool_variant():
    sys.path.insert(0, str(TOOLS.parent))
    import tools.titleblock_shadow as wrapper  # noqa: WPS433

    assert wrapper.GUARD_DEFAULT_VARIANT == "engine_constants_only"
    assert wrapper._guard_options(wrapper.GUARD_DEFAULT_VARIANT) == shadow.GuardOptions()
    assert wrapper.GUARD_VARIANTS[wrapper.GUARD_DEFAULT_VARIANT] == shadow.GuardOptions()
    assert shadow.GuardOptions() == shadow.GuardOptions(shadow_constants=False)
    # The other variants stay reachable only by explicit options.
    assert wrapper.GUARD_VARIANTS["full"] == shadow.GuardOptions(shadow_constants=True)


def test_guard_project_survives_with_shadow_number_evidence():
    reading = shadow.read_document(
        [
            _guard_page(
                _sheet_spans("Q-7508", job="99081"),
                engine={"number": "", "project": "77011"},
            )
        ],
        mode="guard",
    )["g-1"]
    assert reading.number == ""  # no shadow number fallback
    assert reading.project == "77011"
    assert reading.trace["page_role"] == "drawing"


def test_guard_project_survives_with_a_number_label_and_no_readable_number():
    reading = shadow.read_document(
        [
            _guard_page(
                _unreadable_number_sheet(),
                engine={"number": "", "project": "77021"},
            )
        ],
        mode="guard",
    )["g-1"]
    assert reading.number == ""
    assert reading.project == "77021"
    assert reading.trace["page_role"] == "drawing"


def test_guard_project_survives_when_the_engine_number_is_rejected():
    pages = [
        _guard_page(
            _sheet_spans(f"Q-79{index:02d}"),
            uid=f"k{index}",
            file_key="file-K",
            engine={
                "number": "880091",
                "project": "77041",
                "title": "",
                "revision": "",
            },
        )
        for index in range(4)
    ]
    readings = shadow.read_document(pages, mode="guard")
    for index in range(4):
        assert readings[f"k{index}"].number == ""
        assert readings[f"k{index}"].project == "77041"


def test_guard_is_never_worse_than_the_engine_on_any_field():
    pages = [
        _guard_page(
            _sheet_spans("Q-9001"),
            uid="ok",
            file_key="file-N1",
            engine={
                "number": "Q-9001",
                "project": "77031",
                "title": "ENGINE TITLE",
                "revision": "C",
            },
        ),
        _guard_page(
            _sheet_spans("Q-9002"),
            uid="shadow-number",
            file_key="file-N2",
            engine={"number": "", "project": "77032", "title": "", "revision": ""},
        ),
        _guard_page(
            _unreadable_number_sheet("99073"),
            uid="label-only",
            file_key="file-N3",
            engine={"number": "", "project": "77033", "title": "", "revision": ""},
        ),
        _guard_page(
            [
                span("HEITI", 100.0, 100.0, block=0, line=0),
                span("A SYNTHETIC TABLE ROW", 100.0, 130.0, block=0, line=1),
            ],
            uid="non-drawing",
            file_key="file-N4",
            engine={
                "number": "",
                "project": "99074",
                "title": "ENGINE TITLE",
                "revision": "E",
            },
        ),
        _guard_page(
            _sheet_spans("Q-9003"),
            uid="prose-project",
            file_key="file-N5",
            engine={
                "number": "Q-9003",
                "project": "Firm: Example | Studio: Example",
                "title": "",
                "revision": "",
            },
        ),
    ]
    pages.extend(
        _guard_page(
            _sheet_spans(f"Q-90{index:02d}"),
            uid=f"constant-{index}",
            file_key="file-N6",
            engine={
                "number": "880101",
                "project": "77035",
                "title": "",
                "revision": "",
            },
        )
        for index in range(3)
    )
    shadow_readings = shadow.read_document(pages, mode="shadow")
    guard_readings = shadow.read_document(pages, mode="guard")
    for input_page in pages:
        engine = input_page.engine_values
        guard = guard_readings[input_page.page_uid]
        shadow_reading = shadow_readings[input_page.page_uid]
        # Title and revision are the engine's exact bytes, never the shadow's.
        assert guard.title == engine.get("title", "")
        assert guard.revision == engine.get("revision", "")
        # A number is the engine's persisted value, or silent; never invented.
        assert guard.number in {engine.get("number", ""), ""}
        # A project is the engine's value, silent, or a shadow recovery.
        assert guard.project in {
            engine.get("project", ""),
            "",
            shadow_reading.project,
        }
    assert guard_readings["shadow-number"].project == "77032"
    assert guard_readings["label-only"].project == "77033"
    assert guard_readings["non-drawing"].project == ""


# -- DEV wrapper: whole-file context ----------------------------------------


def _guard_spec(
    uid: str,
    sha: str,
    index: int,
    *,
    number: str,
    project: str = "77006",
    title: str = "SYNTHETIC TITLE",
    revision: str = "A",
) -> dict[str, object]:
    """One synthetic persisted page for the guard wrapper tests."""
    return {
        "uid": uid,
        "sha": sha,
        "index": index,
        "number": number,
        "project": project,
        "title": title,
        "revision": revision,
    }


def _make_guard_database(directory: Path, specs: list[dict[str, object]]) -> str:
    """Create a throw-away run database with engine identities; returns its path."""
    database = directory / "bim_review.sqlite3"
    connection = sqlite3.connect(database)
    connection.executescript(
        """
        CREATE TABLE pages (
            page_uid TEXT PRIMARY KEY, sha256 TEXT, page_index INTEGER,
            width_pt REAL, height_pt REAL,
            crop_x0 REAL, crop_y0 REAL, crop_x1 REAL, crop_y1 REAL,
            rect_x0 REAL, rect_y0 REAL, rect_x1 REAL, rect_y1 REAL,
            rotation INTEGER
        );
        CREATE TABLE text_spans (
            page_uid TEXT, block_no INTEGER, line_no INTEGER, span_no INTEGER,
            text TEXT, x0 REAL, y0 REAL, x1 REAL, y1 REAL,
            font TEXT, size REAL, direction_x REAL, direction_y REAL
        );
        CREATE TABLE runs (run_id TEXT PRIMARY KEY, created_at TEXT);
        CREATE TABLE drawing_identities (
            identity_id INTEGER PRIMARY KEY, run_id TEXT, page_uid TEXT,
            full_identifier TEXT, drawing_title TEXT, revision_issue TEXT
        );
        CREATE TABLE titleblock_fields (
            field_id INTEGER PRIMARY KEY, run_id TEXT, page_uid TEXT,
            field_key TEXT, field_value TEXT
        );
        """
    )
    connection.execute("INSERT INTO runs VALUES ('run-1', '2026-01-01T00:00:00Z')")
    for spec in specs:
        uid = str(spec["uid"])
        connection.execute(
            "INSERT INTO pages VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (uid, spec["sha"], spec["index"], 1190.0, 842.0, 0.0, 0.0, 1190.0,
             842.0, 0.0, 0.0, 1190.0, 842.0, 0),
        )
        for item in _sheet_spans(f"Q-9{str(spec['index']).zfill(3)}"):
            connection.execute(
                "INSERT INTO text_spans VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (uid, item.block_no, item.line_no, item.span_no, item.text,
                 item.x0, item.y0, item.x1, item.y1, "F1", item.size,
                 item.direction_x, item.direction_y),
            )
        connection.execute(
            "INSERT INTO drawing_identities "
            "(run_id, page_uid, full_identifier, drawing_title, revision_issue) "
            "VALUES (?,?,?,?,?)",
            ("run-1", uid, spec["number"], spec["title"], spec["revision"]),
        )
        connection.execute(
            "INSERT INTO titleblock_fields "
            "(run_id, page_uid, field_key, field_value) VALUES (?,?,?,?)",
            ("run-1", uid, "project_number", spec["project"]),
        )
    connection.commit()
    connection.close()
    return str(database)


def _write_rows_map(path: Path, data_dir: Path, rows: list[tuple[str, str, str]]) -> None:
    """Write a map with the given ``(sample_id, family, page_uid)`` rows."""
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(
            ("sample_id", "family", "data_dir", "page_uid", "file_index", "page_index")
        )
        for sample_id, family, uid in rows:
            writer.writerow((sample_id, family, str(data_dir), uid, 0, 0))


def _read_predictions(path: Path) -> dict[str, dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as handle:
        return {row["sample_id"]: row for row in csv.DictReader(handle, delimiter="\t")}


def _six_page_number_file():
    """A six-page file whose engine number repeats on five pages."""
    return [
        _guard_spec(f"a{i}", "sha-A", i, number="880041")
        for i in range(5)
    ] + [_guard_spec("a5", "sha-A", 5, number="Q-6616")]


def test_whole_file_context_rejects_a_constant_the_map_alone_cannot_see(tmp_path):
    _make_guard_database(
        tmp_path,
        _six_page_number_file()
        + [
            _guard_spec("b0", "sha-B", 0, number="880051"),
            _guard_spec("b1", "sha-B", 1, number="880051"),
        ],
    )
    mapping = tmp_path / "map.tsv"
    _write_rows_map(
        mapping, tmp_path, [("S-0", "synth", "a0"), ("S-1", "synth", "a1")]
    )
    sys.path.insert(0, str(TOOLS.parent))
    import tools.titleblock_shadow as wrapper  # noqa: WPS433

    with_file = tmp_path / "file.tsv"
    map_only = tmp_path / "map.tsv.out"
    assert wrapper.main(
        ["--map", str(mapping), "--out", str(with_file), "--mode", "guard"]
    ) == 0
    assert wrapper.main(
        [
            "--map",
            str(mapping),
            "--out",
            str(map_only),
            "--mode",
            "guard",
            "--context",
            "map",
        ]
    ) == 0
    rows = _read_predictions(with_file)
    assert [rows[f"S-{i}"]["number"] for i in range(2)] == ["", ""]
    alone = _read_predictions(map_only)
    assert [alone[f"S-{i}"]["number"] for i in range(2)] == ["880041", "880041"]


def test_two_page_file_is_unaffected_by_the_whole_file_constant():
    # Separate database: a two-page file never reaches CONSTANT_MIN_PAGES.
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        _make_guard_database(
            root,
            [
                _guard_spec("b0", "sha-B", 0, number="880061"),
                _guard_spec("b1", "sha-B", 1, number="880061"),
            ],
        )
        mapping = root / "map.tsv"
        _write_rows_map(
            mapping, root, [("S-0", "synth", "b0"), ("S-1", "synth", "b1")]
        )
        sys.path.insert(0, str(TOOLS.parent))
        import tools.titleblock_shadow as wrapper  # noqa: WPS433

        out = root / "out.tsv"
        assert wrapper.main(
            ["--map", str(mapping), "--out", str(out), "--mode", "guard"]
        ) == 0
        rows = _read_predictions(out)
        assert [rows[f"S-{i}"]["number"] for i in range(2)] == ["880061", "880061"]


def test_two_genuine_repeats_in_a_six_page_file_are_kept(tmp_path):
    numbers = ["Q-5001", "Q-5001", "Q-5003", "Q-5004", "Q-5005", "Q-5006"]
    _make_guard_database(
        tmp_path,
        [_guard_spec(f"c{i}", "sha-C", i, number=number) for i, number in enumerate(numbers)],
    )
    mapping = tmp_path / "map.tsv"
    _write_rows_map(
        mapping, tmp_path, [("S-0", "synth", "c0"), ("S-1", "synth", "c1")]
    )
    sys.path.insert(0, str(TOOLS.parent))
    import tools.titleblock_shadow as wrapper  # noqa: WPS433

    out = tmp_path / "out.tsv"
    assert wrapper.main(
        ["--map", str(mapping), "--out", str(out), "--mode", "guard"]
    ) == 0
    rows = _read_predictions(out)
    assert [rows[f"S-{i}"]["number"] for i in range(2)] == ["Q-5001", "Q-5001"]


def test_whole_file_and_map_only_agree_on_a_fully_mapped_file(tmp_path):
    _make_guard_database(
        tmp_path,
        [
            _guard_spec("b0", "sha-B", 0, number="880071", title="T  X"),
            _guard_spec("b1", "sha-B", 1, number="880072"),
        ],
    )
    mapping = tmp_path / "map.tsv"
    _write_rows_map(
        mapping, tmp_path, [("S-0", "synth", "b0"), ("S-1", "synth", "b1")]
    )
    sys.path.insert(0, str(TOOLS.parent))
    import tools.titleblock_shadow as wrapper  # noqa: WPS433

    with_file = tmp_path / "file.tsv"
    map_only = tmp_path / "map_only.tsv"
    assert wrapper.main(
        ["--map", str(mapping), "--out", str(with_file), "--mode", "guard"]
    ) == 0
    assert wrapper.main(
        ["--map", str(mapping), "--out", str(map_only), "--mode", "guard", "--context", "map"]
    ) == 0
    assert with_file.read_bytes() == map_only.read_bytes()
    # The engine's title leaves the tool verbatim (double space preserved).
    assert _read_predictions(with_file)["S-0"]["title"] == "T  X"


def test_guard_wrapper_is_byte_deterministic_with_context(tmp_path):
    _make_guard_database(tmp_path, _six_page_number_file())
    mapping = tmp_path / "map.tsv"
    _write_rows_map(mapping, tmp_path, [("S-0", "synth", "a0")])
    sys.path.insert(0, str(TOOLS.parent))
    import tools.titleblock_shadow as wrapper  # noqa: WPS433

    first = tmp_path / "first.tsv"
    second = tmp_path / "second.tsv"
    assert wrapper.main(
        ["--map", str(mapping), "--out", str(first), "--mode", "guard"]
    ) == 0
    assert wrapper.main(
        ["--map", str(mapping), "--out", str(second), "--mode", "guard"]
    ) == 0
    assert first.read_bytes() == second.read_bytes()


def test_census_reports_counts_for_a_synthetic_root(tmp_path, capsys):
    _make_guard_database(tmp_path, _six_page_number_file())
    mapping = tmp_path / "map.tsv"
    _write_rows_map(mapping, tmp_path, [("S-0", "synth", "a0")])
    sys.path.insert(0, str(TOOLS.parent))
    import tools.titleblock_shadow as wrapper  # noqa: WPS433

    assert wrapper.main(["--map", str(mapping), "--census"]) == 0
    report = json.loads(capsys.readouterr().out)
    pooled = report["census"]["pooled"]
    assert pooled["pages"] == 6
    assert pooled["pages_with_engine_number"] == 6
    assert pooled["rejected_by_default"] == 5
    assert pooled["files_with_3_or_more_number_pages"] == 1


# -- EV-9C-G-G: exact project-role shapes, no digit containment, label keep ---


def _role_reading(number: str, project: str = "9900017", **options) -> str:
    """Guard number for one single-page file with the given engine values."""
    return shadow.read_document(
        [
            _guard_page(
                _sheet_spans("Q-7901"),
                engine={"number": number, "project": project},
            )
        ],
        mode="guard",
        options=shadow.GuardOptions(**options) if options else None,
    )["g-1"].number


def test_project_role_rejects_the_exact_shape_with_any_separators():
    assert _role_reading("9900017") == ""
    assert _role_reading("9.900.017") == ""
    assert _role_reading("99-00017") == ""


def test_project_role_rejects_the_stray_trailing_digit_shape():
    assert _role_reading("9.900.017 4") == ""
    assert _role_reading("9900017 4 2") == ""


def test_project_role_keeps_job_sequence_sheet_numbers():
    for number in (
        "9900017-1",
        "9900017/01",
        "9900017A",
        "99000171",
        "9900017 12",
        "9900017 A",
        "19900017",
    ):
        assert _role_reading(number) == number, number
    # The 1.2.1 containment match is still reachable for the ablation and
    # rejected the purely numeric ones.
    assert _role_reading("9900017-1", project_role_exact=False) == ""
    assert _role_reading("9900017A", project_role_exact=False) == "9900017A"


def test_project_role_needs_six_project_digits():
    assert _role_reading("99001", project="99001") == "99001"


def _repeating_file(cell_numbers: list[str], engine_number: str) -> list:
    return [
        _guard_page(
            _sheet_spans(cell),
            uid=f"r{index}",
            file_key="file-R",
            engine={"number": engine_number, "project": "77021"},
        )
        for index, cell in enumerate(cell_numbers)
    ]


def test_label_confirmed_repeat_is_kept_as_the_sheet_number():
    # A four-page drawing prints one number in its labelled cell on every page
    # and the engine read exactly that: a genuine repeat, not a job constant.
    pages = _repeating_file(["Q-8100"] * 4, "Q-8100")
    readings = shadow.read_document(pages, mode="guard")
    assert [readings[f"r{i}"].number for i in range(4)] == ["Q-8100"] * 4
    assert readings["r0"].trace["number"] == "guard_engine_label_confirmed"
    off = shadow.read_document(
        pages, mode="guard", options=shadow.GuardOptions(label_agreement_keeps=False)
    )
    assert [off[f"r{i}"].number for i in range(4)] == [""] * 4


def test_unconfirmed_repeat_is_still_rejected():
    # The labelled cell reads a different number on each page: the repeated
    # engine value is the per-file constant the guard exists to remove.
    pages = _repeating_file(["Q-8200", "Q-8201", "Q-8202", "Q-8203"], "Q-8100")
    readings = shadow.read_document(pages, mode="guard")
    assert [readings[f"r{i}"].number for i in range(4)] == [""] * 4


def test_label_confirmation_never_protects_a_project_reading():
    # Review finding: a job number printed in the labelled number cell is still
    # a job number. The engine project decides; the project field is untouched.
    legacy = shadow.GuardOptions(
        digit_overlap=True, project_role_exact=False, label_agreement_keeps=False
    )
    page_input = _guard_page(
        _sheet_spans("9900017"),
        engine={"number": "9900017", "project": "9900017"},
    )
    new = shadow.read_document([page_input], mode="guard")["g-1"]
    old = shadow.read_document([page_input], mode="guard", options=legacy)["g-1"]
    assert (new.number, new.project) == (old.number, old.project) == ("", "9900017")

    # A short repeated value that is also the engine project is not protected.
    pages = [
        _guard_page(
            _sheet_spans("Q-8100"),
            uid=f"p{index}",
            file_key="file-P",
            engine={"number": "Q-8100", "project": "Q-8100"},
        )
        for index in range(4)
    ]
    new_file = shadow.read_document(pages, mode="guard")
    old_file = shadow.read_document(pages, mode="guard", options=legacy)
    for index in range(4):
        assert new_file[f"p{index}"].to_row() == old_file[f"p{index}"].to_row()

    # The shadow's own project reading equal to the number cell blocks it too.
    pages = [
        _guard_page(
            _sheet_spans("99000", job="99000"),
            uid=f"s{index}",
            file_key="file-S",
            engine={"number": "99000", "project": ""},
        )
        for index in range(4)
    ]
    new_file = shadow.read_document(pages, mode="guard")
    old_file = shadow.read_document(pages, mode="guard", options=legacy)
    for index in range(4):
        assert new_file[f"s{index}"].to_row() == old_file[f"s{index}"].to_row()


def test_narrowed_default_rejects_a_subset_of_the_1_2_1_rules():
    # Monotonicity carries the dev and holdout no-harm evidence forward: every
    # number 1.2.2 silences, 1.2.1 silenced too, and the project field is
    # decided identically.
    import random

    rng = random.Random(9022)
    legacy = shadow.GuardOptions(
        digit_overlap=True, project_role_exact=False, label_agreement_keeps=False
    )
    job = "9900031"
    role_shapes = [job, "9.900.031", job + " 3", job + "-1", job + "/02", job + "7"]
    cells = ["Q-8300", "Q-8301", "Q-8302"]
    rejected = {"guard_constant_rejected": 0, "guard_project_role_rejected": 0}
    newly_kept = {"role": 0, "label": 0, "overlap": 0}
    for trial in range(300):
        size = rng.randint(1, 7)
        kind = rng.choice(["role", "constant", "confirmed", "overlap", "mixed"])
        pages = []
        for index in range(size):
            cell = rng.choice(cells + [f"Q-84{index:02d}", job])
            if kind == "role":
                number = rng.choice(role_shapes)
            elif kind == "constant":
                number = "880041" if rng.random() < 0.8 else f"Q-85{index:02d}"
            elif kind == "confirmed":
                cell = "Q-8300" if rng.random() < 0.85 else cell
                number = "Q-8300"
            elif kind == "overlap":
                number = "880041" if index else "8800412"
            else:
                number = rng.choice(role_shapes + cells + ["880041", "8800412", ""])
            pages.append(
                _guard_page(
                    _sheet_spans(cell, job=rng.choice([job, "77031"])),
                    uid=f"m{trial}-{index}",
                    file_key=f"file-M{trial}",
                    engine={
                        "number": number,
                        "project": rng.choice([job, "", "77031", "Q-8300"]),
                    },
                )
            )
        new = shadow.read_document(pages, mode="guard")
        old = shadow.read_document(pages, mode="guard", options=legacy)
        engine_numbers = {p.page_uid: p.engine_values["number"] for p in pages}
        for uid, reading in new.items():
            engine_number = engine_numbers[uid]
            assert reading.number in ("", engine_number)
            assert reading.project == old[uid].project, (uid, kind)
            if engine_number and not reading.number:
                rejected[reading.trace["number"]] += 1
                assert old[uid].number == "", (uid, engine_number)
            elif engine_number and not old[uid].number:
                if reading.trace["number"] == "guard_engine_label_confirmed":
                    newly_kept["label"] += 1
                elif old[uid].trace["number"] == "guard_project_role_rejected":
                    newly_kept["role"] += 1
                else:
                    newly_kept["overlap"] += 1
    # Every rule and every narrowing is exercised, not vacuous.
    assert min(rejected.values()) > 30, rejected
    assert min(newly_kept.values()) > 5, newly_kept


def test_tool_variants_cover_the_narrowing():
    sys.path.insert(0, str(TOOLS.parent))
    import tools.titleblock_shadow as wrapper  # noqa: WPS433

    default = shadow.GuardOptions()
    assert default.digit_overlap is False
    assert default.project_role_exact is True
    assert default.label_agreement_keeps is True
    assert wrapper.GUARD_VARIANTS[wrapper.GUARD_DEFAULT_VARIANT] == default
    assert wrapper.GUARD_VARIANTS["digit_overlap_on"] == shadow.GuardOptions(
        digit_overlap=True
    )
    assert wrapper.GUARD_VARIANTS["legacy_1_2_1"] == shadow.GuardOptions(
        digit_overlap=True, project_role_exact=False, label_agreement_keeps=False
    )
    assert "no_digit_overlap" not in wrapper.GUARD_VARIANTS
