"""EV-9B unit tests: deterministic sampling, sealed exclusion, stored frame,
region words, privacy. Every PDF is synthetic, in ``tmp_path`` only.
"""

from __future__ import annotations

import csv
import json
import sqlite3
import sys
from pathlib import Path

import fitz
import pytest

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev9b_truth_sheet as ev9b  # noqa: E402

from bim_engine.extraction import extract_page, open_document  # noqa: E402


# ---------------------------------------------------------------------------
# Synthetic page records
# ---------------------------------------------------------------------------


def _record(
    family: str,
    page_uid: str,
    file_index: int,
    page_index: int,
    *,
    titleblock: str | None = None,
    normalized: str | None = None,
    revision: str | None = None,
    title: str | None = None,
    project: str | None = None,
    full: str | None = None,
    source: str = "titleblock",
) -> ev9b.PageRecord:
    return ev9b.PageRecord(
        family=family,
        cohort="known" if family in {code for code, _ in ev9b.KNOWN_FAMILIES} else "blind",
        page_uid=page_uid,
        file_index=file_index,
        page_index=page_index,
        page_w=1000.0,
        page_h=1000.0,
        rotation=0,
        full_identifier=full if full is not None else titleblock,
        titleblock_identifier=titleblock,
        normalized_identifier=normalized if normalized is not None else titleblock,
        drawing_title=title,
        revision=revision,
        project_number=project,
        identifier_source=source,
    )


def _corpus() -> list[ev9b.PageRecord]:
    """A deterministic synthetic universe with enough pages per stratum."""
    records: list[ev9b.PageRecord] = []
    counter = 0

    def add(family: str, count: int, **kwargs) -> None:
        nonlocal counter
        for index in range(count):
            counter += 1
            records.append(
                _record(
                    family,
                    f"uid-{counter:04d}",
                    file_index=index // 10,
                    page_index=index % 10,
                    **kwargs,
                )
            )

    # Text-document families: no title-block number (S1 and text quota).
    add("i1-f01", 30)
    add("i1-f16", 10)
    add("i1-f03", 1)
    # Plain no-number families.
    for family in (
        "case-USK23050295",
        "case-USK23070155",
        "case-USK23100364",
        "case-USK24020089",
        "case-USK24030047",
        "case-USK24100226",
        "i1-f12",
        "i1-f13",
    ):
        add(family, 15)
    # Has-number families (S2), some with revisions (S4).
    add("set-a", 30, titleblock=None, revision="R1")
    for index in range(15):
        counter += 1
        records.append(
            _record(
                "case-USK23020107",
                f"usk-{index:04d}",
                file_index=0,
                page_index=index,
                titleblock=f"U-{index:03d}",
                revision="R1",
            )
        )
    for index in range(30):
        counter += 1
        records.append(
            _record(
                "set-a",
                f"seta-{index:04d}",
                file_index=0,
                page_index=index,
                titleblock=f"A-{index:03d}",
                revision="R1",
            )
        )
    for index in range(30):
        counter += 1
        records.append(
            _record(
                "set-b",
                f"setb-{index:04d}",
                file_index=0,
                page_index=index,
                titleblock=f"B-{index:03d}",
            )
        )
    for index in range(20):
        counter += 1
        records.append(
            _record(
                "bench-wcu",
                f"wcu-{index:04d}",
                file_index=0,
                page_index=index,
                titleblock="WCU-1",
            )
        )
    for index in range(10):
        counter += 1
        records.append(
            _record(
                "i1-f08",
                f"f08-{index:04d}",
                file_index=0,
                page_index=index,
                titleblock="F08-1",
            )
        )
    for index in range(10):
        counter += 1
        records.append(
            _record(
                "i1-f08",
                f"f08b-{index:04d}",
                file_index=0,
                page_index=10 + index,
                titleblock=f"F08-{index + 2:03d}",
            )
        )
    for index in range(20):
        counter += 1
        records.append(
            _record(
                "i1-f07",
                f"f07-{index:04d}",
                file_index=0,
                page_index=index,
                titleblock=f"F07-{index:03d}",
                revision="R1",
            )
        )
    for index in range(10):
        counter += 1
        records.append(
            _record(
                "i1-f10",
                f"f10-{index:04d}",
                file_index=0,
                page_index=index,
                titleblock=f"F10-{index:03d}",
            )
        )
    return records


# ---------------------------------------------------------------------------
# Registry and sealed families
# ---------------------------------------------------------------------------


def test_sealed_blind_families_are_rejected() -> None:
    for code in ("i1-f02", "i1-f04", "i1-f05", "i1-f06"):
        with pytest.raises(ValueError):
            ev9b.resolve_family(code)
        with pytest.raises(ValueError):
            ev9b.build_registry([code])


def test_held_out_and_unknown_families_are_rejected() -> None:
    with pytest.raises(ValueError):
        ev9b.resolve_family("case-USK23080234")
    with pytest.raises(ValueError):
        ev9b.resolve_family("some-other-set")


def test_select_sample_refuses_a_sealed_record() -> None:
    record = _record("i1-f04", "sealed-1", 0, 0)
    with pytest.raises(ValueError):
        ev9b.select_sample([record])


def test_registry_has_exactly_the_eighteen_allowed_families() -> None:
    registry = ev9b.build_registry()
    codes = [code for code, _cohort, _root in registry]
    assert len(codes) == 18
    assert not set(codes) & ev9b.SEALED_BLIND_FAMILIES
    assert "case-USK23080234" not in codes


# ---------------------------------------------------------------------------
# Region geometry and buckets
# ---------------------------------------------------------------------------


def test_region_membership_uses_stored_fractions() -> None:
    width = height = 1000.0
    assert ev9b.in_region(ev9b.REGION_LOWER_RIGHT, 660, 660, width, height)
    assert not ev9b.in_region(ev9b.REGION_LOWER_RIGHT, 640, 660, width, height)
    assert ev9b.in_region(ev9b.REGION_RIGHT_STRIP, 760, 10, width, height)
    assert not ev9b.in_region(ev9b.REGION_RIGHT_STRIP, 740, 10, width, height)
    assert not ev9b.in_region(ev9b.REGION_LOWER_RIGHT, 660, 660, 0.0, 0.0)


def test_coarse_bucket_clamps_to_the_page_grid() -> None:
    assert ev9b.bucket(0.0, 1000.0) == 0
    assert ev9b.bucket(999.0, 1000.0) == 9
    assert ev9b.bucket(-5.0, 1000.0) == 0
    assert ev9b.bucket(5000.0, 1000.0) == 9


def test_spans_to_words_preserves_reading_order_and_text() -> None:
    spans = [
        ev9b.SpanRecord("p", 0, 0, 0, "Teikninganúmer:", 800, 790, 900, 805),
        ev9b.SpanRecord("p", 0, 1, 0, "A-101  REV", 800, 810, 900, 825),
    ]
    words = ev9b.spans_to_words(spans)
    assert [word.text for word in words] == ["Teikninganúmer:", "A-101", "REV"]
    rendered = ev9b.render_words(words, 1000.0, 1000.0)
    assert "Teikninganúmer:" in rendered
    assert rendered.count(";") == 2


def test_label_hits_use_fixed_is_en_vocabulary() -> None:
    spans = [
        ev9b.SpanRecord("p", 0, 0, 0, "Nr. teikningar:", 700, 700, 800, 715),
        ev9b.SpanRecord("p", 0, 1, 0, "Project Number", 700, 720, 800, 735),
        ev9b.SpanRecord("p", 0, 2, 0, "VERKFANG", 700, 740, 800, 755),
        ev9b.SpanRecord("p", 0, 3, 0, "ÚTGÁFA", 700, 760, 800, 775),
        ev9b.SpanRecord("p", 0, 4, 0, "almennar skýringar", 700, 780, 800, 795),
    ]
    hits = ev9b.label_hits(spans, ev9b.REGION_LOWER_RIGHT, 1000.0, 1000.0)
    keys = {key for key, _text in hits}
    assert "drawing_number" in keys
    assert "project_number" in keys
    assert "issue" in keys
    signature = ev9b.layout_signature(spans, 1000.0, 1000.0)
    assert signature == ev9b.layout_signature(list(reversed(spans)), 1000.0, 1000.0)
    assert "drawing_number" in signature


# ---------------------------------------------------------------------------
# Real synthetic PDF -> production extraction -> persisted-frame words
# ---------------------------------------------------------------------------


def test_region_words_come_from_the_extraction_frame(tmp_path: Path) -> None:
    path = tmp_path / "titleblock.pdf"
    document = fitz.open()
    try:
        page = document.new_page(width=1000, height=1000)
        page.insert_text((800, 800), "Teikninganúmer:", fontsize=12)
        page.insert_text((800, 850), "A-101", fontsize=12)
        page.insert_text((80, 80), "BODY NOTE", fontsize=12)
        document.save(str(path))
    finally:
        document.close()
    handle = open_document(str(path))
    try:
        extraction = extract_page(handle, 0)
    finally:
        handle.close()
    spans = [
        ev9b.SpanRecord(
            "p",
            span.block_no,
            span.line_no,
            span.span_no,
            span.text,
            span.x0,
            span.y0,
            span.x1,
            span.y1,
        )
        for span in extraction.spans
    ]
    words = ev9b.spans_to_words(spans)
    lower = ev9b.region_words(words, ev9b.REGION_LOWER_RIGHT, 1000.0, 1000.0)
    strip = ev9b.region_words(words, ev9b.REGION_RIGHT_STRIP, 1000.0, 1000.0)
    lower_text = ev9b.render_words(lower, 1000.0, 1000.0)
    assert "Teikninganúmer:" in lower_text
    assert "BODY" not in lower_text
    assert "A-101" in ev9b.render_words(strip, 1000.0, 1000.0)
    assert "drawing_number" in {
        key for key, _text in ev9b.label_hits(spans, ev9b.REGION_LOWER_RIGHT, 1000.0, 1000.0)
    }


def test_stored_frame_uses_cropbox_not_display_size() -> None:
    row = {
        "width_pt": 500.0,
        "height_pt": 1000.0,
        "crop_x0": 0.0,
        "crop_y0": 0.0,
        "crop_x1": 1000.0,
        "crop_y1": 500.0,
    }
    assert ev9b._stored_frame(row) == (1000.0, 500.0)
    fallback = {"width_pt": 842.0, "height_pt": 595.0}
    assert ev9b._stored_frame(fallback) == (842.0, 595.0)


# ---------------------------------------------------------------------------
# Sampling
# ---------------------------------------------------------------------------


def test_sampling_is_deterministic_and_hits_every_quota() -> None:
    corpus = _corpus()
    first = ev9b.select_sample(corpus)
    second = ev9b.select_sample(list(corpus))
    assert [item.record.page_uid for item in first.pages] == [
        item.record.page_uid for item in second.pages
    ]
    assert len(first.pages) == 120
    assert len({item.record.page_uid for item in first.pages}) == 120
    assert first.stratum_selected == {
        "no_titleblock_number": 40,
        "has_titleblock_number": 40,
        "shared_identifier": 20,
        "revision_nonempty": 20,
    }
    assert first.shortfalls == []


def test_sampling_respects_the_family_cap_and_text_minimum() -> None:
    selection = ev9b.select_sample(_corpus())
    counts: dict[str, int] = {}
    for item in selection.pages:
        counts[item.record.family] = counts.get(item.record.family, 0) + 1
    assert max(counts.values()) <= ev9b.FAMILY_CAP
    text_pages = sum(
        count
        for family, count in counts.items()
        if family in ev9b.TEXT_DOCUMENT_FAMILIES
    )
    assert text_pages >= ev9b.TEXT_DOCUMENT_MIN


def test_sampling_interleaves_strata_in_row_order() -> None:
    selection = ev9b.select_sample(_corpus())
    strata = [item.stratum for item in selection.pages]
    first_ten = strata[:10]
    assert len(set(first_ten)) > 1


def test_sampling_covers_every_distinguishable_layout() -> None:
    corpus = _corpus()
    signatures = {
        page.page_uid: f"layout-{index % 6}"
        for index, page in enumerate(corpus)
    }
    selection = ev9b.select_sample(corpus, signatures)
    covered = {
        signatures[item.record.page_uid] for item in selection.pages
    }
    assert covered == set(signatures.values())
    assert selection.uncovered_layouts == []
    assert len(selection.pages) == 120
    assert selection.stratum_selected == {
        "no_titleblock_number": 40,
        "has_titleblock_number": 40,
        "shared_identifier": 20,
        "revision_nonempty": 20,
    }


# ---------------------------------------------------------------------------
# Database loader
# ---------------------------------------------------------------------------


def _synthetic_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    try:
        conn.executescript(
            """
            CREATE TABLE runs (run_id TEXT PRIMARY KEY, created_at TEXT);
            CREATE TABLE run_files (
                run_file_id INTEGER PRIMARY KEY, run_id TEXT, rel_path TEXT
            );
            CREATE TABLE run_pages (
                run_id TEXT, run_file_id INTEGER, page_uid TEXT, page_index INTEGER
            );
            CREATE TABLE pages (
                page_uid TEXT PRIMARY KEY, width_pt REAL, height_pt REAL,
                crop_x0 REAL, crop_y0 REAL, crop_x1 REAL, crop_y1 REAL,
                rotation INTEGER
            );
            CREATE TABLE drawing_identities (
                run_id TEXT, page_uid TEXT, full_identifier TEXT,
                titleblock_identifier TEXT, normalized_identifier TEXT,
                drawing_title TEXT, revision_issue TEXT, identifier_source TEXT
            );
            CREATE TABLE titleblock_fields (
                field_id INTEGER PRIMARY KEY, run_id TEXT, page_uid TEXT,
                field_key TEXT, field_value TEXT
            );
            CREATE TABLE text_spans (
                page_uid TEXT, block_no INTEGER, line_no INTEGER,
                span_no INTEGER, text TEXT, x0 REAL, y0 REAL, x1 REAL, y1 REAL
            );
            """
        )
        conn.execute("INSERT INTO runs VALUES ('run-1', '2026-11-13T00:00:00Z')")
        conn.execute("INSERT INTO run_files VALUES (7, 'run-1', 'b.pdf')")
        conn.execute("INSERT INTO run_files VALUES (3, 'run-1', 'a.pdf')")
        conn.execute("INSERT INTO run_pages VALUES ('run-1', 7, 'pg-b', 0)")
        conn.execute("INSERT INTO run_pages VALUES ('run-1', 3, 'pg-a', 0)")
        conn.execute(
            "INSERT INTO pages VALUES ('pg-a', 400.0, 900.0, 0, 0, 900.0, 400.0, 90)"
        )
        conn.execute(
            "INSERT INTO pages VALUES ('pg-b', 500.0, 500.0, 0, 0, 500.0, 500.0, 0)"
        )
        conn.execute(
            "INSERT INTO drawing_identities VALUES "
            "('run-1', 'pg-a', 'A-101', 'A-101', 'A101', 'Title', 'R1', 'titleblock')"
        )
        conn.execute(
            "INSERT INTO titleblock_fields VALUES (1, 'run-1', 'pg-a', 'project_number', 'P-1')"
        )
        conn.execute(
            "INSERT INTO text_spans VALUES ('pg-a', 0, 0, 0, 'Teikninganúmer:', 700, 300, 850, 320)"
        )
        conn.commit()
    finally:
        conn.close()


def test_load_pages_reads_current_fields_and_stored_frame(tmp_path: Path) -> None:
    db_path = tmp_path / "bim_review.sqlite3"
    _synthetic_db(db_path)
    conn = ev9b._connect_ro(db_path)
    try:
        run_id = ev9b._latest_run(conn)
        pages = ev9b.load_pages(conn, run_id, "set-a", "known")
        spans = list(ev9b.load_spans(conn, run_id))
    finally:
        conn.close()
    assert [page.page_uid for page in pages] == ["pg-a", "pg-b"]
    page = pages[0]
    assert page.file_index == 0  # rel_path order: a.pdf before b.pdf
    assert pages[1].file_index == 1
    assert (page.page_w, page.page_h) == (900.0, 400.0)
    assert page.rotation == 90
    assert page.titleblock_identifier == "A-101"
    assert page.drawing_title == "Title"
    assert page.revision == "R1"
    assert page.project_number == "P-1"
    assert page.identifier_source == "titleblock"
    assert [span.text for span in spans] == ["Teikninganúmer:"]


# ---------------------------------------------------------------------------
# Private sheet and public privacy
# ---------------------------------------------------------------------------


def test_truth_sheet_has_empty_truth_columns(tmp_path: Path) -> None:
    record = _record("set-a", "p-1", 0, 0, titleblock="A-101", revision="R0")
    selection = ev9b.Selection(
        pages=[ev9b.SelectedPage(record=record, stratum="has_titleblock_number")],
        stratum_selected={"no_titleblock_number": 0, "has_titleblock_number": 1,
                          "shared_identifier": 0, "revision_nonempty": 0},
        stratum_eligible={"no_titleblock_number": 0, "has_titleblock_number": 1,
                          "shared_identifier": 0, "revision_nonempty": 1},
        shortfalls=[],
    )
    spans = {
        "p-1": [
            ev9b.SpanRecord("p-1", 0, 0, 0, "Teikninganúmer:", 800, 790, 900, 805),
            ev9b.SpanRecord("p-1", 0, 1, 0, "A-101", 800, 810, 900, 825),
        ]
    }
    path = tmp_path / "truth_sheet.tsv"
    ev9b.write_truth_sheet(path, ev9b.build_truth_rows(selection, spans))
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    assert len(rows) == 1
    row = rows[0]
    assert tuple(row.keys()) == ev9b.SHEET_COLUMNS
    for column in ("truth_number", "truth_title", "truth_revision", "truth_project", "truth_is_drawing"):
        assert row[column] == ""
    assert row["current_titleblock_number"] == "A-101"
    assert "Teikninganúmer:" in row["words_lower_right"]
    assert "drawing_number" in row["labels_lower_right"]


def test_public_result_has_no_identifiers(tmp_path: Path) -> None:
    record = _record("set-a", "p-1", 0, 0, titleblock="A-101")
    selection = ev9b.Selection(
        pages=[ev9b.SelectedPage(record=record, stratum="has_titleblock_number")],
        stratum_selected={"no_titleblock_number": 0, "has_titleblock_number": 1,
                          "shared_identifier": 0, "revision_nonempty": 0},
        stratum_eligible={"no_titleblock_number": 0, "has_titleblock_number": 1,
                          "shared_identifier": 0, "revision_nonempty": 0},
        shortfalls=[],
    )
    payload = ev9b.build_public_result(
        selection,
        [record],
        {"p-1": "drawing_number+project_number"},
        {"lower_right": set(), "right_strip": set()},
    )
    assert payload["privacy_scan"] == {}
    encoded = json.dumps(payload, ensure_ascii=False)
    assert "A-101" not in encoded
    out = tmp_path / "results_9b.json"
    out.write_text(encoded, encoding="utf-8")
    assert ev9b.privacy_scan(json.loads(out.read_text(encoding="utf-8"))) == {}


def test_privacy_scan_flags_paths_urls_and_long_numbers() -> None:
    assert ev9b.privacy_scan("set-a") == {}
    assert ev9b.privacy_scan("C:\\drawings\\sheet.pdf")
    assert ev9b.privacy_scan("https://example.invalid/x")
    assert ev9b.privacy_scan("12345")


def test_published_results_are_privacy_clean() -> None:
    path = TOOL_DIR.parent / "results_9b.json"
    assert path.exists()
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["phase"] == "EV-9B"
    assert ev9b.privacy_scan(payload) == {}
    assert payload["totals"]["selected_pages"] == 120
    assert payload["layout_coverage"]["uncovered"] == []

