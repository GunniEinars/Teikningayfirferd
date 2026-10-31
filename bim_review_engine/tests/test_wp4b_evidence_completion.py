"""WP4B — focused proofs for the footprint-relative element-mark binding.

The reference 17184 set prints a type mark (``U2``) in the corner of a 1500 mm
concrete pad. On some sheets the 1500 dimension line is drafted 24-25 pt away
from the pad, and the former fixed 30 pt distance-to-line bound discarded the
mark even though it was the only mark inside the closed, scale-verified
footprint and inside the measured span. These tests pin the corrected rule and
its negatives:

* a mark in the near-edge band of the closed footprint binds even when the line
  is farther away;
* a mark at the far side of the footprint, or floating in the middle of a large
  bay, is refused;
* the admitted association is still a type-level advisory subject and produces
  an equal comparison against an identical pad on another sheet.
"""

from __future__ import annotations

import json

import fitz

from bim_engine.dimension_annotations import (
    _LineCandidate,
    _TextSpan,
    _footprint_near_edge,
    _mark_association,
)

MM_PER_PT = 25.4 / 72.0 * 50.0
W, H = 1191.0, 842.0
SCALE = "1:50"


def _insert(page, x: float, baseline: float, text: str, size: float = 10.0) -> None:
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size))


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


def pad_sheet(
    path,
    *,
    number: str,
    value: int = 1500,
    label: str = "U2",
    mark: str = "corner",
    line_gap: float = 40.0,
):
    """A square pad with one dimension and one printed type mark.

    ``mark`` is ``corner`` (real drafting), ``far`` (far side of the pad) or
    ``middle`` (floating in the centre); the last two are negatives.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 160.0, SCALE, 10.0)
    side = float(value) / MM_PER_PT
    x0, y0 = 200.0, 240.0
    x1, y1 = x0 + side, y0 + side
    page.draw_rect(fitz.Rect(x0, y0, x1, y1), color=(0, 0, 0), width=0.8)
    line_y = y0 - float(line_gap)
    page.draw_line((x0, line_y), (x1, line_y), width=0.8)
    for x in (x0, x1):
        _tick(page, x, line_y)
    _insert(page, x0 + side / 2.0 - 12.0, line_y - 4.0, str(value), 10.0)
    if mark == "corner":
        _insert(page, x0 + 3.0, y0 + 13.0, label, 10.0)
    elif mark == "far":
        _insert(page, x0 + 3.0, y1 - 3.0, label, 10.0)
    elif mark == "middle":
        _insert(page, x0 + side / 2.0 - 6.0, y0 + side / 2.0 + 3.0, label, 10.0)
    else:  # pragma: no cover - guards a typo in a test
        raise ValueError(mark)
    _title_block(page, number)
    doc.save(str(path))
    doc.close()
    return path


def _run(tmp_path, *, a_mark="corner", b_mark="corner", line_gap=40.0):
    from tests._pdf_fixture import run_pdf_run

    return run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: pad_sheet(
                path, number="21031-TC-902-20000-1-01", mark=a_mark,
                line_gap=line_gap,
            ),
            "b.pdf": lambda path: pad_sheet(
                path, number="21031-TC-902-20000-1-02", mark=b_mark,
                line_gap=line_gap,
            ),
        },
        edges=(("a.pdf", "b.pdf"),),
    )


def _annotations(db, run_id, page_uid):
    out = []
    for row in db.conn.execute(
        "SELECT * FROM dimension_annotations WHERE run_id = ? AND page_uid = ?",
        (run_id, page_uid),
    ):
        item = dict(row)
        item["evidence"] = json.loads(row["evidence_json"] or "{}")
        out.append(item)
    return out


def _mark(payload):
    return payload.get("mark") if isinstance(payload, dict) else None


def test_near_edge_helper_uses_the_side_facing_the_line():
    # Footprint cross-axis 1415.3..1500.3; line above the footprint.
    assert abs(_footprint_near_edge(1423.3, 1415.3, 1500.3, 1390.55) - 8.0) < 0.01
    # A label at the far side is far from the side facing the line.
    assert abs(_footprint_near_edge(1492.0, 1415.3, 1500.3, 1390.55) - 76.7) < 0.01
    # A line crossing the footprint falls back to the nearer side.
    assert abs(_footprint_near_edge(1423.3, 1415.3, 1500.3, 1450.0) - 8.0) < 0.01


def test_mark_in_the_corner_of_a_pad_binds_with_a_far_dimension_line():
    candidate = _LineCandidate(
        orientation="H",
        line=1390.552,
        boundary0=1020.625,
        boundary1=1105.674,
        reconstruction="line_segment",
        score=0.0,
        span_pt=85.049,
        scale_error=0.001,
        scale_denominator=50,
        terminators=(None, None),
        line_segments=(),
        termination_radius=4.0,
    )
    span = _TextSpan(
        text="1500", x0=1052.2, y0=1376.6, x1=1074.5, y1=1390.3, size=10.0,
        direction_x=1.0, direction_y=0.0,
    )
    label = _TextSpan(
        text="U2", x0=1023.2, y0=1416.5, x1=1036.0, y1=1430.1, size=10.0,
        direction_x=1.0, direction_y=0.0,
    )

    payload = _mark_association(
        candidate, span, [label], footprint=(1020.625, 1415.3, 1105.674, 1500.3)
    )
    assert payload is not None
    assert payload["mark"] == "U2"
    assert payload["kind"] == "printed_element_mark"
    assert payload["near_edge_pt"] <= payload["near_edge_limit_pt"]
    # The former rule measured ~32.8 pt from the line and refused this mark.
    assert payload["distance_pt"] > 30.0


def test_mark_at_the_far_side_of_the_same_pad_is_refused():
    candidate = _LineCandidate(
        orientation="H",
        line=1390.552,
        boundary0=1020.625,
        boundary1=1105.674,
        reconstruction="line_segment",
        score=0.0,
        span_pt=85.049,
        scale_error=0.001,
        scale_denominator=50,
        terminators=(None, None),
        line_segments=(),
        termination_radius=4.0,
    )
    span = _TextSpan(
        text="1500", x0=1052.2, y0=1376.6, x1=1074.5, y1=1390.3, size=10.0,
        direction_x=1.0, direction_y=0.0,
    )
    far = _TextSpan(
        text="U2", x0=1023.2, y0=1490.0, x1=1036.0, y1=1500.0, size=10.0,
        direction_x=1.0, direction_y=0.0,
    )
    assert _mark_association(
        candidate, span, [far], footprint=(1020.625, 1415.3, 1105.674, 1500.3)
    ) is None


def test_mark_in_the_middle_of_a_large_bay_is_refused():
    candidate = _LineCandidate(
        orientation="H",
        line=300.0,
        boundary0=200.0,
        boundary1=400.0,
        reconstruction="line_segment",
        score=0.0,
        span_pt=200.0,
        scale_error=0.001,
        scale_denominator=50,
        terminators=(None, None),
        line_segments=(),
        termination_radius=4.0,
    )
    span = _TextSpan(
        text="3528", x0=280.0, y0=288.0, x1=300.0, y1=298.0, size=10.0,
        direction_x=1.0, direction_y=0.0,
    )
    middle = _TextSpan(
        text="U1", x0=295.0, y0=390.0, x1=307.0, y1=400.0, size=10.0,
        direction_x=1.0, direction_y=0.0,
    )
    assert _mark_association(
        candidate, span, [middle], footprint=(200.0, 320.0, 400.0, 520.0)
    ) is None


def test_pad_type_mark_binds_through_the_production_pipeline(tmp_path):
    db, cfg, run_id, mapping = _run(tmp_path)
    annotations = _annotations(db, run_id, mapping["a.pdf"])
    supported = [item for item in annotations if item["status"] == "supported"]
    assert supported
    bound = [
        item["evidence"]["mark_association"]
        for item in supported
        if _mark(item["evidence"].get("mark_association")) == "U2"
    ]
    assert bound
    payload = bound[0]
    assert payload["kind"] == "printed_element_mark"
    assert payload["property_name"] == "marked_element_extent"
    assert payload["identity_scope"] == "type_level_printed_mark"
    assert payload["comparison_eligible"] is False
    assert payload["distance_pt"] > 30.0
    db.close()


def test_far_and_middle_marks_are_not_bound_in_the_pipeline(tmp_path):
    for mode in ("far", "middle"):
        sub = tmp_path / mode
        sub.mkdir()
        db, cfg, run_id, mapping = _run(sub, a_mark=mode)
        annotations = _annotations(db, run_id, mapping["a.pdf"])
        assert not any(
            _mark(item["evidence"].get("mark_association")) == "U2"
            for item in annotations
        ), mode
        db.close()


def test_identical_pads_produce_one_equal_comparison(tmp_path):
    from dataclasses import replace

    from bim_engine.detection import DetectionController

    db, cfg, run_id, mapping = _run(tmp_path)
    outcome = DetectionController(
        db, replace(cfg, native_dimension_comparison_enabled=True)
    ).detect(run_id)
    report = outcome.native_dimension_comparison
    assert report["status"] == "completed"
    assert report["equal_comparisons"] == 1
    assert report["different_comparisons"] == 0
    assert report["findings_inserted"] == 0
    rows = [
        json.loads(row["deterministic_json"])
        for row in db.conn.execute(
            "SELECT deterministic_json FROM visual_comparisons WHERE run_id = ?",
            (run_id,),
        )
    ]
    assert len(rows) == 1
    assert rows[0]["element_identifier"] == "TYPELEVEL:U2"
    assert rows[0]["property_name"] == "marked_element_extent"
    db.close()
