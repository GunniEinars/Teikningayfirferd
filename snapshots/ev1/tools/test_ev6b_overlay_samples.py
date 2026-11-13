"""EV-6B unit tests on synthetic PDFs (no database, no network, no real drawing).

Proof obligations from the phase:

* the frame guard passes for a known text box and fails for a shifted or
  rotated frame (and reports the frame class);
* sampling is deterministic and never takes two samples from one view/page;
* the overlay image is produced and non-blank;
* the published result passes the privacy scan and reconciles.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import fitz
import pytest

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev6b_overlay_samples as overlay  # noqa: E402
import ev2c_recover_drift as ev2c  # noqa: E402
from bim_engine.extraction import PageCoordinateFrame  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
RESULTS = REPO_ROOT / "snapshots" / "ev1" / "results_6b.json"


def _page_pdf(tmp_path: Path, rotation: int = 0) -> tuple[Path, "fitz.Rect"]:
    doc = fitz.open()
    page = doc.new_page(width=400.0, height=300.0)
    page.insert_text(fitz.Point(100.0, 120.0), "1200", fontsize=12)
    box = None
    for word in page.get_text("words"):
        if word[4] == "1200":
            box = fitz.Rect(word[:4])
    assert box is not None
    if rotation:
        page.set_rotation(rotation)
    path = tmp_path / f"page_{rotation}.pdf"
    doc.save(str(path))
    doc.close()
    return path, box


def _candidate() -> overlay.Candidate:
    row = {
        "annotation_key": "a1",
        "page_uid": "p1",
        "view_key": "v1",
        "orientation": "H",
        "declared_scale_denominator": 50,
        "printed_text": "1200",
        "printed_value": 1200.0,
        "boundary0": 100.0,
        "boundary1": 160.0,
        "dimension_line": 130.0,
        "text_bbox_json": [100.0, 110.0, 132.0, 121.0],
        "termination_json": {
            "coordinate_orientation": "H",
            "ends": [
                {"kind": "extension_line", "segment": {"x0": 100.0, "y0": 120.0, "x1": 100.0, "y1": 145.0}},
                {"kind": "extension_line", "segment": {"x0": 160.0, "y0": 120.0, "x1": 160.0, "y1": 145.0}},
            ],
        },
        "evidence_json": {"measurement_corroboration": {"status": "contradicted"}},
    }
    return overlay.Candidate(
        group=overlay.GROUP_B,
        family="synthetic",
        stratum="synthetic|view_mixed",
        page_uid="p1",
        view_key="v1",
        annotation_key="a1",
        row=row,
        view_count=4,
        sample_id="B-01",
    )


def _synthetic_candidates() -> list[overlay.Candidate]:
    out: list[overlay.Candidate] = []
    families = ("fam-a", "fam-b", "fam-c")
    for index in range(30):
        family = families[index % len(families)]
        page = f"p{index}"
        out.append(
            overlay.Candidate(
                group=overlay.GROUP_A,
                family=family,
                stratum=family,
                page_uid=page,
                view_key=f"v{index}",
                annotation_key=f"k{index:02d}",
                row={},
                view_count=0,
            )
        )
    # Two candidates on one page: the selector must take at most one of them.
    out.append(
        overlay.Candidate(
            group=overlay.GROUP_A,
            family="fam-a",
            stratum="fam-a",
            page_uid="p0",
            view_key="v0b",
            annotation_key="k00b",
            row={},
            view_count=0,
        )
    )
    return out


def test_frame_guard_accepts_known_box_and_rejects_shifted_frame(tmp_path: Path) -> None:
    path, box = _page_pdf(tmp_path, rotation=0)
    doc = fitz.open(str(path))
    try:
        words = doc[0].get_text("words")
    finally:
        doc.close()
    frame = PageCoordinateFrame(width=400.0, height=300.0, rotation=0)
    status, failure = overlay.frame_guard(words, tuple(box), "1200", frame)
    assert (status, failure) == (overlay.FRAME_OK, None)
    shifted = (box.x0 + 60.0, box.y0, box.x1 + 60.0, box.y1)
    status, failure = overlay.frame_guard(words, shifted, "1200", frame)
    assert status == overlay.FRAME_FAILED
    assert failure == overlay.FAIL_NO_TEXT


def test_frame_guard_classifies_display_frame_on_rotated_page(tmp_path: Path) -> None:
    path, box = _page_pdf(tmp_path, rotation=90)
    doc = fitz.open(str(path))
    try:
        page = doc[0]
        words = page.get_text("words")
        rotation = int(page.rotation)
    finally:
        doc.close()
    frame = PageCoordinateFrame(width=400.0, height=300.0, rotation=rotation)
    assert rotation == 90
    # The persisted frame is the unrotated CropBox frame that get_text reports.
    status, failure = overlay.frame_guard(words, tuple(box), "1200", frame)
    assert (status, failure) == (overlay.FRAME_OK, None)
    # Handing the renderer a display-frame box must be reported as that class.
    display = frame.to_display_box(tuple(box))
    status, failure = overlay.frame_guard(words, display, "1200", frame)
    assert status == overlay.FRAME_FAILED
    assert failure == overlay.FAIL_ROTATION_FRAME


def test_render_clip_uses_display_frame_on_rotated_page(tmp_path: Path) -> None:
    """PyMuPDF renders in the display frame; the stored frame must be transformed."""

    doc = fitz.open()
    page = doc.new_page(width=400.0, height=300.0)
    page.insert_text(fitz.Point(100.0, 120.0), "1200", fontsize=12)
    page.draw_rect(fitz.Rect(50.0, 50.0, 70.0, 70.0), color=None, fill=(0.0, 0.0, 0.0))
    stored = (40.0, 40.0, 90.0, 90.0)
    page.set_rotation(90)
    path = tmp_path / "rotated.pdf"
    doc.save(str(path))
    doc.close()

    doc = fitz.open(str(path))
    try:
        page = doc[0]
        frame = PageCoordinateFrame(width=400.0, height=300.0, rotation=90)
        display = frame.to_display_box(stored)
        good = page.get_pixmap(clip=fitz.Rect(display), alpha=False)
        wrong = page.get_pixmap(clip=fitz.Rect(stored), alpha=False)
    finally:
        doc.close()
    assert overlay.ink_fraction(good) > 0.05
    assert overlay.ink_fraction(wrong) < 0.01


def test_sampling_is_deterministic_and_one_per_view() -> None:
    first = overlay.select_stratified(_synthetic_candidates(), 12, set(), set())
    second = overlay.select_stratified(_synthetic_candidates(), 12, set(), set())
    assert [item.annotation_key for item in first] == [
        item.annotation_key for item in second
    ]
    views = [(item.page_uid, item.view_key) for item in first]
    assert len(views) == len(set(views))
    pages = [item.page_uid for item in first]
    assert len(pages) == len(set(pages))
    assert {item.family for item in first} == {"fam-a", "fam-b", "fam-c"}


def test_crop_box_contains_text_and_is_capped() -> None:
    box = (100.0, 100.0, 130.0, 110.0)
    crop = overlay.crop_box(box, points=[(10.0, 20.0), (690.0, 580.0)], page_width=700.0, page_height=600.0)
    assert crop[0] <= box[0] and crop[1] <= box[1]
    assert crop[2] >= box[2] and crop[3] >= box[3]
    assert crop[2] - crop[0] <= overlay.MAX_CROP_PT
    assert crop[3] - crop[1] <= overlay.MAX_CROP_PT
    assert crop[0] >= 0.0 and crop[1] >= 0.0
    assert crop[2] <= 700.0 and crop[3] <= 600.0


def test_overlay_image_is_produced_and_non_blank(tmp_path: Path) -> None:
    path, box = _page_pdf(tmp_path, rotation=0)
    candidate = _candidate()
    candidate.row["text_bbox_json"] = list(box)
    doc = fitz.open(str(path))
    try:
        page = doc[0]
        frame = PageCoordinateFrame(width=400.0, height=300.0, rotation=0)
        image_path = tmp_path / "images" / "B-01.png"
        rendered, failure = overlay.render_sample(
            page, frame, candidate, image_path
        )
    finally:
        doc.close()
    assert rendered is True
    assert failure == ""
    assert image_path.exists() and image_path.stat().st_size > 0
    image = fitz.open(str(image_path))
    try:
        assert overlay.ink_fraction(image[0].get_pixmap(alpha=False)) > 0.01
    finally:
        image.close()


def test_frame_guard_accepts_several_digit_groups(tmp_path: Path) -> None:
    """One annotation can persist several groups with separators."""

    doc = fitz.open()
    page = doc.new_page(width=400.0, height=300.0)
    page.insert_text(fitz.Point(80.0, 120.0), "1200+2400", fontsize=12)
    box = None
    for word in page.get_text("words"):
        if "1200" in word[4]:
            box = fitz.Rect(word[:4])
    assert box is not None
    path = tmp_path / "groups.pdf"
    doc.save(str(path))
    doc.close()
    doc = fitz.open(str(path))
    try:
        words = doc[0].get_text("words")
    finally:
        doc.close()
    frame = PageCoordinateFrame(width=400.0, height=300.0, rotation=0)
    status, failure = overlay.frame_guard(words, tuple(box), "12002400", frame)
    assert (status, failure) == (overlay.FRAME_OK, None)


def test_render_group_c_without_geometry(tmp_path: Path) -> None:
    path, box = _page_pdf(tmp_path, rotation=0)
    doc = fitz.open(str(path))
    try:
        page = doc[0]
        candidate = overlay.Candidate(
            group=overlay.GROUP_C,
            family="synthetic",
            stratum="synthetic|ten_or_fewer",
            page_uid="p1",
            view_key="v1",
            annotation_key="c1",
            row={
                "annotation_key": "c1",
                "annotation_kind": "unclassified_numeric_annotation",
                "text_bbox_json": list(box),
                "printed_text": "1200",
                "printed_value": 1200.0,
                "orientation": "",
                "evidence_json": {},
            },
            view_count=3,
            sample_id="C-01",
        )
        image_path = tmp_path / "images" / "C-01.png"
        rendered, failure = overlay.render_sample(
            page, PageCoordinateFrame(width=400.0, height=300.0, rotation=0), candidate, image_path
        )
    finally:
        doc.close()
    assert rendered is True
    assert failure == ""
    assert image_path.exists() and image_path.stat().st_size > 0


def test_published_result_privacy_and_reconciliation() -> None:
    if not RESULTS.exists():
        pytest.skip("results_6b.json has not been produced yet")
    payload = json.loads(RESULTS.read_text(encoding="utf-8"))
    scan = ev2c.published_privacy_scan(payload)
    assert scan["suspicious"] == 0
    assert scan["percent_figures"] == 0
    assert set(payload["groups"]) == {"A", "B", "C"}
    populations = {group: payload["groups"][group]["population"] for group in "ABC"}
    assert populations == {"A": 1753, "B": 310, "C": 2166}
    assert payload["groups"]["C"]["excluded_no_view"] == 127
    totals = payload["totals"]
    assert totals["sampled"] == sum(
        payload["groups"][group]["sampled_total"] for group in "ABC"
    )
    assert totals["sampled"] <= totals["requested"] == 84
    assert totals["images"] == sum(payload["groups"][group]["images"] for group in "ABC")
    assert totals["frame_ok"] + totals["frame_failed"] == totals["sampled"]
    for group in "ABC":
        values = payload["groups"][group]
        assert sum(values["stratum_sizes"].values()) == values["population"]
        assert sum(values["sampled"].values()) == values["sampled_total"]
        assert sum(values["by_family"].values()) == values["sampled_total"]
        assert values["frame_ok"] + values["frame_failed"] == values["sampled_total"]
