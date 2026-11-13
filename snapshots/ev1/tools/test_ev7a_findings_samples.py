"""EV-7A unit tests on synthetic data (no network, no real drawing).

Proof obligations from the phase:

* the census reconciles (every current finding counted once, with/without a
  persisted source box, per signal and per severity);
* sampling is deterministic, takes every finding of a small signal whole, and
  never takes two findings from one page for a large signal;
* the frame guard passes for a known text box and classifies a shifted or
  rotated frame;
* a finding whose evidence spans two pages produces two images;
* a far-apart evidence pair on one page produces separate crops (at most 3);
* the published result passes the privacy scan and reconciles.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import fitz
import pytest

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev2c_recover_drift as ev2c  # noqa: E402
import ev7a_findings_samples as ev7a  # noqa: E402
from bim_engine.extraction import PageCoordinateFrame  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
RESULTS = REPO_ROOT / "snapshots" / "ev1" / "results_7a.json"

SCHEMA = """
CREATE TABLE runs (
    run_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    started_at TEXT,
    completed_at TEXT,
    source_root TEXT NOT NULL,
    status TEXT NOT NULL,
    total_pages INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE detection_runs (
    detection_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE run_files (
    run_file_id INTEGER PRIMARY KEY,
    rel_path TEXT NOT NULL
);
CREATE TABLE pages (
    page_uid TEXT PRIMARY KEY,
    rotation INTEGER NOT NULL DEFAULT 0,
    crop_x0 REAL, crop_y0 REAL, crop_x1 REAL, crop_y1 REAL
);
CREATE TABLE run_pages (
    run_id TEXT NOT NULL,
    page_uid TEXT NOT NULL,
    run_file_id INTEGER NOT NULL,
    page_index INTEGER NOT NULL
);
CREATE TABLE findings (
    finding_id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL,
    last_seen_detection_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    severity TEXT NOT NULL,
    review_status TEXT NOT NULL,
    category TEXT NOT NULL,
    title_is TEXT NOT NULL,
    summary_is TEXT NOT NULL,
    finding_fingerprint TEXT NOT NULL
);
CREATE TABLE finding_evidence (
    evidence_id INTEGER PRIMARY KEY,
    finding_id INTEGER NOT NULL,
    side TEXT NOT NULL,
    role TEXT NOT NULL,
    ordinal INTEGER NOT NULL DEFAULT 0,
    page_uid TEXT,
    x0 REAL, y0 REAL, x1 REAL, y1 REAL,
    block_no INTEGER,
    line_no INTEGER,
    span_no INTEGER,
    anchor_text TEXT
);
CREATE TABLE finding_drawings (
    drawing_link_id INTEGER PRIMARY KEY,
    finding_id INTEGER NOT NULL,
    page_uid TEXT,
    ordinal INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE visual_runs (
    visual_run_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL
);
CREATE TABLE visual_findings (
    visual_finding_id INTEGER PRIMARY KEY,
    visual_run_id TEXT NOT NULL,
    category TEXT NOT NULL,
    severity TEXT NOT NULL,
    review_status TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    title_is TEXT NOT NULL,
    summary_is TEXT NOT NULL,
    source_page_uid TEXT,
    target_page_uids_json TEXT
);
"""


def _pdf(tmp_path: Path, pages: int = 1) -> Path:
    doc = fitz.open()
    for index in range(pages):
        page = doc.new_page(width=400.0, height=300.0)
        page.insert_text(fitz.Point(100.0, 120.0), f"DRAWING {index}", fontsize=12)
    path = tmp_path / "synthetic.pdf"
    doc.save(str(path))
    doc.close()
    return path


def _words(page: "fitz.Page", text: str) -> tuple[float, float, float, float]:
    for word in page.get_text("words"):
        if word[4] == text:
            return (float(word[0]), float(word[1]), float(word[2]), float(word[3]))
    raise AssertionError(f"word not found: {text}")


def _synthetic_family(tmp_path: Path) -> tuple[Path, dict]:
    """One family: 2 findings (one with a box, one without) + 1 visual finding."""

    pdf = _pdf(tmp_path, pages=2)
    data_root = tmp_path / "data"
    data_root.mkdir()
    db = data_root / ev7a.DB_FILENAME
    conn = sqlite3.connect(str(db))
    try:
        conn.executescript(SCHEMA)
        conn.execute(
            "INSERT INTO runs (run_id, created_at, source_root, status, total_pages) "
            "VALUES ('run-1', '2026-01-01', ?, 'completed', 2)",
            (str(tmp_path),),
        )
        conn.execute(
            "INSERT INTO detection_runs (detection_id, run_id, status) "
            "VALUES ('det-1', 'run-1', 'completed')"
        )
        conn.execute("INSERT INTO run_files (run_file_id, rel_path) VALUES (1, 'synthetic.pdf')")
        for page_uid, rotation in (("p1", 0), ("p2", 0)):
            conn.execute(
                "INSERT INTO pages (page_uid, rotation, crop_x0, crop_y0, crop_x1, crop_y1) "
                "VALUES (?, ?, 0, 0, 400, 300)",
                (page_uid, rotation),
            )
            conn.execute(
                "INSERT INTO run_pages (run_id, page_uid, run_file_id, page_index) "
                "VALUES ('run-1', ?, 1, ?)",
                (page_uid, 0 if page_uid == "p1" else 1),
            )
        doc = fitz.open(str(pdf))
        try:
            box = _words(doc[0], "DRAWING")
        finally:
            doc.close()
        conn.execute(
            "INSERT INTO findings VALUES "
            "(1, 'run-1', 'det-1', 'R-D1', 'inquiry', 'unreviewed', "
            "'missing_or_unresolved_target', 'title', 'summary', 'fp-1')"
        )
        conn.execute(
            "INSERT INTO findings VALUES "
            "(2, 'run-1', 'det-1', 'R-E1', 'warning', 'unreviewed', "
            "'unexpected_duplicate_identifier', 'title', 'summary', 'fp-2')"
        )
        conn.execute(
            "INSERT INTO finding_evidence "
            "(evidence_id, finding_id, side, role, ordinal, page_uid, x0, y0, x1, y1, "
            "block_no, line_no, span_no, anchor_text) "
            "VALUES (1, 1, 'source', 'target', 0, 'p1', ?, ?, ?, ?, 1, 1, 1, 'x')",
            box,
        )
        conn.execute(
            "INSERT INTO visual_runs (visual_run_id, run_id) VALUES ('vr-1', 'run-1')"
        )
        conn.execute(
            "INSERT INTO finding_drawings (drawing_link_id, finding_id, page_uid, ordinal) "
            "VALUES (1, 2, 'p2', 0)"
        )
        conn.execute(
            "INSERT INTO visual_findings VALUES "
            "(1, 'vr-1', 'conflicting_project_identity', 'inquiry', 'unreviewed', "
            "'vfp-1', 'title', 'summary', 'p2', '[\"p2\"]')"
        )
        conn.commit()
    finally:
        conn.close()
    return data_root, {"data_root": str(data_root), "family": "synthetic"}


def test_census_reconciles_with_and_without_box(tmp_path: Path) -> None:
    data_root, entry = _synthetic_family(tmp_path)
    data = ev7a.load_family("synthetic", entry)
    assert data.available is True
    assert data.findings_current == 2
    assert data.visual_findings_current == 1
    census = ev7a.build_census([data])
    assert census["totals"]["findings"] == 2
    assert census["totals"]["visual_findings"] == 1
    assert census["totals"]["signals_counted"] == 3
    assert census["totals"]["signals"] == 3
    assert census["totals"]["with_source_box"] == 1
    assert census["totals"]["without_source_box"] == 2
    assert census["signals"]["R-D1"]["with_source_box"] == 1
    assert census["signals"]["R-E1"]["without_source_box"] == 1
    page_only = [record for record in data.signals if record.signal == "R-E1"][0]
    assert page_only.boxes_by_page == {}
    assert page_only.source_pages == ("p2",)
    assert census["signals"]["visual:conflicting_project_identity"]["without_source_box"] == 1
    family = census["families"]["synthetic"]
    assert family["findings"] == 2
    assert family["visual_findings"] == 1
    assert family["with_source_box"] + family["without_source_box"] == 3
    assert sum(
        block["total"] for block in census["signals"].values()
    ) == census["totals"]["signals_counted"]
    for block in census["signals"].values():
        assert sum(block["by_severity"].values()) == block["total"]
        assert sum(block["by_family"].values()) == block["total"]
        assert (
            block["with_source_box"] + block["without_source_box"] == block["total"]
        )


def _record(signal: str, family: str, key: str, page: str) -> ev7a.SignalRecord:
    return ev7a.SignalRecord(
        signal=signal,
        family=family,
        severity="inquiry",
        review_status="unreviewed",
        key=key,
        boxes_by_page={page: [(0.0, 0.0, 1.0, 1.0)]},
    )


def test_sampling_is_deterministic_and_respects_the_phase_limits() -> None:
    records: list[ev7a.SignalRecord] = []
    # A small signal (<= 10) must be taken whole, even with two on one page.
    for index in range(5):
        records.append(
            _record("small", "fam-a", f"s{index:02d}", "shared" if index < 2 else f"ps{index}")
        )
    # A large signal (24) across three families, with a shared page in fam-a.
    for index in range(24):
        family = ("fam-a", "fam-b", "fam-c")[index % 3]
        page = "shared-large" if index < 2 else f"p{index:02d}"
        records.append(_record("large", family, f"l{index:02d}", page))

    first = ev7a.select_sample(records)
    second = ev7a.select_sample(records)
    assert [(r.signal, r.family, r.key) for r in first] == [
        (r.signal, r.family, r.key) for r in second
    ]
    small = [record for record in first if record.signal == "small"]
    assert len(small) == 5
    large = [record for record in first if record.signal == "large"]
    assert len(large) <= ev7a.PER_RULE_CAP
    pages = [next(iter(record.boxes_by_page)) for record in large]
    assert len(pages) == len(set(pages))
    families = [record.family for record in large]
    assert {family: families.count(family) for family in set(families)}[
        "fam-a"
    ] <= ev7a.PER_FAMILY_CAP
    assert set(families) == {"fam-a", "fam-b", "fam-c"}
    assert [record.sample_id for record in first][0] == "F-01"


def test_frame_guard_accepts_known_box_and_classifies_frame_errors(tmp_path: Path) -> None:
    plain = fitz.open()
    page = plain.new_page(width=400.0, height=300.0)
    page.insert_text(fitz.Point(100.0, 120.0), "1200", fontsize=12)
    box = _words(page, "1200")
    plain_path = tmp_path / "plain.pdf"
    plain.save(str(plain_path))
    plain.close()

    doc = fitz.open(str(plain_path))
    try:
        words = doc[0].get_text("words")
    finally:
        doc.close()
    frame = PageCoordinateFrame(width=400.0, height=300.0, rotation=0)
    assert ev7a.box_text_status(words, box, frame) == (ev7a.FRAME_OK, None)
    shifted = (box[0] + 80.0, box[1], box[2] + 80.0, box[3])
    assert ev7a.box_text_status(words, shifted, frame) == (
        ev7a.FRAME_FAILED,
        ev7a.FAIL_NO_TEXT,
    )

    rotated = fitz.open()
    page = rotated.new_page(width=400.0, height=300.0)
    page.insert_text(fitz.Point(100.0, 120.0), "1200", fontsize=12)
    page.set_rotation(90)
    rotated_path = tmp_path / "rotated.pdf"
    rotated.save(str(rotated_path))
    rotated.close()
    doc = fitz.open(str(rotated_path))
    try:
        words = doc[0].get_text("words")
        rotation = int(doc[0].rotation)
    finally:
        doc.close()
    assert rotation == 90
    frame = PageCoordinateFrame(width=400.0, height=300.0, rotation=rotation)
    assert ev7a.box_text_status(words, box, frame) == (ev7a.FRAME_OK, None)
    display = frame.to_display_box(box)
    assert ev7a.box_text_status(words, display, frame) == (
        ev7a.FRAME_FAILED,
        ev7a.FAIL_ROTATION_FRAME,
    )


def test_two_page_evidence_produces_two_images(tmp_path: Path) -> None:
    _data_root, entry = _synthetic_family(tmp_path)
    data = ev7a.load_family("synthetic", entry)
    doc = fitz.open(str(tmp_path / "synthetic.pdf"))
    try:
        box = _words(doc[1], "DRAWING")
    finally:
        doc.close()
    record = ev7a.SignalRecord(
        signal="R-I1",
        family="synthetic",
        severity="inquiry",
        review_status="unreviewed",
        key="fp-two",
        title_is="title",
        summary_is="summary",
        sample_id="F-01",
        boxes_by_page={"p1": [(box[0] - 30.0, box[1] - 30.0, box[2] + 30.0, box[3] + 30.0)],
                       "p2": [box]},
    )
    record.set_page_order(data.page_order)
    images_dir = tmp_path / "images"
    with ev7a.PageOpener(data) as opener:
        status, failure = ev7a.guard_record(opener, record)
        assert status == ev7a.FRAME_OK
        images, status, failure = ev7a.render_record(opener, record, images_dir)
    assert status == ev7a.FRAME_OK
    assert len(images) == 2
    assert sorted(Path(path).name for path in images) == ["F-01-a.png", "F-01-b.png"]
    for path in images:
        image = fitz.open(str(path))
        try:
            assert ev7a.ev6b.ink_fraction(image[0].get_pixmap(alpha=False)) > 0.01
        finally:
            image.close()


def test_far_apart_boxes_split_and_are_capped() -> None:
    boxes = [
        [(0.0, 0.0, 10.0, 10.0)],
        [(500.0, 500.0, 510.0, 510.0)],
        [(1000.0, 1000.0, 1010.0, 1010.0)],
        [(1500.0, 1500.0, 1510.0, 1510.0)],
    ]
    clustered = ev7a.cluster_boxes([box for group in boxes for box in group])
    assert len(clustered) == 4
    plan = ev7a.plan_images({"p1": [box for group in boxes for box in group]})
    assert len(plan) == ev7a.MAX_IMAGES
    crop = ev7a.crop_for_cluster(plan[0][1], 2000.0, 2000.0)
    assert crop[2] - crop[0] <= ev7a.MAX_CROP_PT
    assert crop[3] - crop[1] <= ev7a.MAX_CROP_PT


def test_published_result_privacy_and_reconciliation() -> None:
    if not RESULTS.exists():
        pytest.skip("results_7a.json has not been produced yet")
    payload = json.loads(RESULTS.read_text(encoding="utf-8"))
    scan = ev2c.published_privacy_scan(payload)
    assert scan["suspicious"] == 0
    assert scan["percent_figures"] == 0
    assert payload["phase"] == "EV-7A"
    census = payload["census"]
    assert sum(
        block["total"] for block in census["signals"].values()
    ) == census["totals"]["signals_counted"]
    assert (
        census["totals"]["with_source_box"]
        + census["totals"]["without_source_box"]
        == census["totals"]["signals_counted"]
    )
    for block in census["signals"].values():
        assert sum(block["by_severity"].values()) == block["total"]
        assert sum(block["by_family"].values()) == block["total"]
        assert block["with_source_box"] + block["without_source_box"] == block["total"]
    assert sum(
        block["population"] for block in payload["strata"].values()
    ) == census["totals"]["signals_counted"]
    assert payload["sampled"]["total"] == sum(payload["sampled"]["by_signal"].values())
    assert payload["sampled"]["total"] == sum(
        block["sampled"] for block in payload["frame"].values()
    )
    for signal, block in payload["frame"].items():
        assert (
            block["frame_ok"]
            + block["frame_failed"]
            + block["page_overview"]
            + block["not_renderable"]
            == block["sampled"]
        )
        assert block["sampled"] <= payload["strata"][signal]["population"]

