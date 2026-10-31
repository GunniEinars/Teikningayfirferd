"""Focused proofs for the WP2B printed-member-profile binding.

The rule under test is deliberately narrow: a printed structural-profile
designation (``HEB160``) that runs parallel to the long side of an already
admitted *elongated* member footprint, touches that side, lies wholly inside the
member's long extent, and labels a dimension that measures the member's
transverse side.

The positive sheets are generated and driven through the production
extract/index/detect path. The negative cases prove that a profile printed
inside a bay, a profile inside the measured member, a length (span) dimension,
and two competing designations are all refused.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import fitz

from bim_engine.config import Config
from bim_engine.detection import DetectionController
from bim_engine.dimension_annotations import (
    _LineCandidate,
    _TextSpan,
    _member_profile_association,
)
from bim_engine.storage import Database
from tests._pdf_fixture import run_pdf_run

MM_PER_PT = 25.4 / 72.0 * 50.0
W, H = 1191.0, 842.0
SCALE = "1:50"


def _insert(page, x: float, baseline: float, text: str, size: float = 10.0, rotate: int = 0) -> None:
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size), rotate=int(rotate))


def _tick(page, x: float, y: float) -> None:
    page.draw_line((x - 4.0, y - 4.0), (x + 4.0, y + 4.0), width=0.8)


def _title_block(page, number: str) -> None:
    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Verknúmer:", 8.0)
    _insert(page, tx, ty + 48.0, "77031", 12.0)
    _insert(page, tx + 150.0, ty + 34.0, "Útgáfa:", 8.0)
    _insert(page, tx + 150.0, ty + 48.0, "A", 12.0)
    _insert(page, tx + 230.0, ty + 34.0, "Mælikvarði@A1:", 8.0)
    _insert(page, tx + 230.0, ty + 48.0, SCALE, 12.0)


def member_sheet(
    path: Path,
    *,
    number: str,
    value: int = 190,
    label: str = "HEB160",
    mode: str = "profile_alongside",
) -> Path:
    """One sheet with a vertical member strip and a transverse dimension.

    ``mode`` selects the positive rule geometry or one negative control.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 160.0, SCALE, 10.0)
    width = float(value) / MM_PER_PT
    length = 2240.0 / MM_PER_PT
    x0, y0 = 200.0, 240.0
    x1, y1 = x0 + width, y0 + length
    page.draw_rect(fitz.Rect(x0, y0, x1, y1), color=(0, 0, 0), width=0.8)
    if mode == "bay":
        # A square bay between members; the printed profile inside names a
        # boundary member, not the measured area.
        bay = 1810.0 / MM_PER_PT
        bx0, by0 = 200.0, 240.0
        page.draw_rect(
            fitz.Rect(bx0, by0, bx0 + bay, by0 + bay), color=(0, 0, 0), width=0.8
        )
        line_y = by0 + bay + 20.0
        page.draw_line((bx0, line_y), (bx0 + bay, line_y), width=0.8)
        for x in (bx0, bx0 + bay):
            _tick(page, x, line_y)
        _insert(page, bx0 + bay / 2.0 - 8.0, line_y - 4.0, "1810", 10.0)
        _insert(page, bx0 + 12.0, by0 + bay / 2.0, label, 10.0)
        _title_block(page, number)
        doc.save(str(path))
        doc.close()
        return path
    if mode == "label_inside":
        _insert(page, x0 + 18.0, y0 + 40.0, label, 10.0, rotate=90)
    elif mode == "ambiguous":
        _insert(page, x0 - 4.0, y0 + length / 2.0 + 20.0, label, 10.0, rotate=90)
        _insert(page, x1 + 15.0, y0 + length / 2.0 + 20.0, "UPN220", 10.0, rotate=90)
    if mode == "span_dimension":
        # A length dimension along the member's long side. It is a real
        # measurement, but not a transverse member property.
        line_x = x0 - 20.0
        page.draw_line((line_x, y0), (line_x, y1), width=0.8)
        for y in (y0, y1):
            _tick(page, line_x, y)
        _insert(page, line_x - 4.0, y0 + length / 2.0 + 20.0, "2240", 10.0, rotate=90)
    else:
        # Transverse dimension across the strip width.
        line_y = y1 + 20.0
        page.draw_line((x0, line_y), (x1, line_y), width=0.8)
        for x in (x0, x1):
            _tick(page, x, line_y)
        _insert(page, x0 + width / 2.0 - 8.0, line_y - 4.0, str(value), 10.0)
    if mode in ("profile_alongside", "span_dimension"):
        _insert(page, x0 - 4.0, y0 + length / 2.0 + 20.0, label, 10.0, rotate=90)
    _title_block(page, number)
    doc.save(str(path))
    doc.close()
    return path


def _run(tmp_path, *, a_mode="profile_alongside", b_mode="profile_alongside",
         a_value=190, b_value=190, a_label="HEB160", b_label="HEB160"):
    return run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: member_sheet(
                path, number="21031-TC-902-20000-1-01", value=a_value,
                label=a_label, mode=a_mode,
            ),
            "b.pdf": lambda path: member_sheet(
                path, number="21031-TC-902-20000-1-02", value=b_value,
                label=b_label, mode=b_mode,
            ),
        },
        edges=(("a.pdf", "b.pdf"),),
    )


def _detect(db: Database, cfg: Config, run_id: str):
    return DetectionController(
        db, replace(cfg, native_dimension_comparison_enabled=True)
    ).detect(run_id)


def _annotations(db: Database, run_id: str, page_uid: str):
    import json

    out = []
    for row in db.conn.execute(
        "SELECT * FROM dimension_annotations WHERE run_id = ? AND page_uid = ?",
        (run_id, page_uid),
    ):
        item = dict(row)
        item["evidence"] = json.loads(row["evidence_json"] or "{}")
        out.append(item)
    return out


def test_profile_alongside_member_is_a_type_level_subject(tmp_path):
    db, cfg, run_id, mapping = _run(tmp_path)
    raw = _annotations(db, run_id, mapping["a.pdf"])
    supported = [item for item in raw if item["status"] == "supported"]
    assert len(supported) == 1
    payload = supported[0]["evidence"]["mark_association"]
    assert payload["kind"] == "member_profile_designation"
    assert payload["mark"] == "HEB160"
    assert payload["property_name"] == "member_transverse_extent"
    assert payload["identity_scope"] == "type_level_member_profile"
    assert payload["long_axis"] == "V"
    assert payload["footprint_aspect"] >= 3.0
    assert payload["perpendicular_offset_pt"] <= 15.0
    assert payload["comparison_eligible"] is False
    db.close()


def test_profile_pair_produces_one_equal_advisory_comparison(tmp_path):
    db, cfg, run_id, mapping = _run(tmp_path)
    outcome = _detect(db, cfg, run_id)
    report = outcome.native_dimension_comparison
    assert report["status"] == "completed"
    assert report["equal_comparisons"] == 1
    assert report["different_comparisons"] == 0
    assert report["findings_inserted"] == 0
    import json

    comparisons = [
        json.loads(row["deterministic_json"])
        for row in db.conn.execute(
            "SELECT deterministic_json FROM visual_comparisons WHERE run_id = ?",
            (run_id,),
        )
    ]
    assert len(comparisons) == 1
    detail = comparisons[0]
    assert detail["element_identifier"] == "TYPELEVEL:HEB160"
    assert detail["property_name"] == "member_transverse_extent"
    assert detail["direction"] == "horizontal"
    assert detail["classification"] == "member_profile_association"
    assert detail["correspondence_basis"] == (
        "member_profile_designation+dimension_line_association"
    )
    assert detail["source"]["matching_basis"] == (
        "member_profile_designation+dimension_line_association"
    )
    assert detail["target"]["element_type"] == "profiled_member"
    assert {
        detail["source"]["page_uid"],
        detail["target"]["page_uid"],
    } == {mapping["a.pdf"], mapping["b.pdf"]}
    db.close()


def test_profile_inside_a_bay_is_not_a_subject(tmp_path):
    db, cfg, run_id, mapping = _run(tmp_path, a_mode="bay")
    annotations = _annotations(db, run_id, mapping["a.pdf"])
    supported = [item for item in annotations if item["status"] == "supported"]
    assert supported
    for item in supported:
        payload = item["evidence"].get("mark_association")
        assert not (
            isinstance(payload, dict)
            and payload.get("kind") == "member_profile_designation"
        )
    db.close()


def test_profile_inside_the_measured_member_is_not_a_subject(tmp_path):
    db, cfg, run_id, mapping = _run(tmp_path, a_mode="label_inside", a_value=400)
    annotations = _annotations(db, run_id, mapping["a.pdf"])
    for item in annotations:
        payload = item["evidence"].get("mark_association")
        assert not (
            isinstance(payload, dict)
            and payload.get("kind") == "member_profile_designation"
        )
    db.close()


def test_length_span_beside_a_member_is_not_a_transverse_property(tmp_path):
    db, cfg, run_id, mapping = _run(tmp_path, a_mode="span_dimension")
    annotations = _annotations(db, run_id, mapping["a.pdf"])
    supported = [item for item in annotations if item["status"] == "supported"]
    assert any(item["printed_value"] == 2240 for item in supported)
    for item in supported:
        payload = item["evidence"].get("mark_association")
        assert not (
            isinstance(payload, dict)
            and payload.get("kind") == "member_profile_designation"
        )
    db.close()


def test_two_competing_profiles_are_an_explicit_refusal(tmp_path):
    db, cfg, run_id, mapping = _run(tmp_path, a_mode="ambiguous")
    annotations = _annotations(db, run_id, mapping["a.pdf"])
    supported = [item for item in annotations if item["status"] == "supported"]
    assert len(supported) == 1
    item = supported[0]
    assert item["evidence"].get("mark_association") is None
    refusal = item["evidence"].get("member_profile_refusal")
    assert isinstance(refusal, dict)
    assert refusal["status"] == "ambiguous"
    assert set(refusal["marks"]) == {"HEB160", "UPN220"}
    db.close()


def test_ocr_only_profile_label_never_becomes_a_subject():
    footprint = (200.0, 240.0, 210.77, 367.0)
    candidate = _LineCandidate(
        orientation="H",
        line=387.0,
        boundary0=200.0,
        boundary1=210.77,
        reconstruction="admitted",
        score=0.0,
        span_pt=10.77,
        scale_error=0.0,
        scale_denominator=50,
        terminators=(None, None),
        line_segments=(),
        termination_radius=0.0,
    )
    dimension_span = _TextSpan(
        text="190", x0=200.0, y0=372.0, x1=216.0, y1=386.0,
        size=10.0, direction_x=1.0, direction_y=0.0,
    )
    ocr_label = _TextSpan(
        text="HEB160", x0=185.2, y0=286.3, x1=199.0, y1=323.5,
        size=10.0, direction_x=0.0, direction_y=1.0, evidence_origin="ocr",
    )
    assert (
        _member_profile_association(
            candidate, dimension_span, [dimension_span, ocr_label],
            footprint=footprint,
        )
        is None
    )
    native_label = _TextSpan(
        text="HEB160", x0=185.2, y0=286.3, x1=199.0, y1=323.5,
        size=10.0, direction_x=0.0, direction_y=1.0,
    )
    payload = _member_profile_association(
        candidate, dimension_span, [dimension_span, native_label],
        footprint=footprint,
    )
    assert isinstance(payload, dict) and payload["status"] == "associated"
