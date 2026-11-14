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
