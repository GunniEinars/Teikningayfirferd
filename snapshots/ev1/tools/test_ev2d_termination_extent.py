"""EV-2D unit tests: the ends anchor and its uniform application (synthetic data)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev2a_chain_contradiction as ev2a  # noqa: E402
import ev2d_termination_extent as ev2d  # noqa: E402

MM_PER_PT_1_100 = 25.4 / 72.0 * 100


def extension_line(boundary: float, line: float, orientation: str) -> dict:
    if orientation == "H":
        x0, y0, x1, y1 = boundary, line - 6.0, boundary, line + 6.0
    else:
        x0, y0, x1, y1 = line - 6.0, boundary, line + 6.0, boundary
    return {
        "kind": "extension_line",
        "segment": {
            "k": "s",
            "x0": x0,
            "y0": y0,
            "x1": x1,
            "y1": y1,
            "style": "solid",
            "w": 0.5,
            "path": 1,
            "item": 1,
            "seqno": 1,
            "layer": "A-DIM",
        },
    }


def dash(boundary: float, line: float, orientation: str, skew: float) -> dict:
    if orientation == "H":
        x0, y0, x1, y1 = boundary, line - 6.0, boundary + skew, line + 6.0
    else:
        x0, y0, x1, y1 = line - 6.0, boundary, line + 6.0, boundary + skew
    return {
        "kind": "extension_line",
        "segment": {
            "k": "s",
            "x0": x0,
            "y0": y0,
            "x1": x1,
            "y1": y1,
            "style": "solid",
            "w": 0.5,
            "path": 1,
            "item": 1,
            "seqno": 1,
            "layer": "A-DIM",
        },
    }


def make_row(
    key: str,
    *,
    orientation: str = "H",
    coordinate_orientation: str | None = None,
    engineering_orientation: str | None = None,
    boundaries: tuple[float, float] = (0.0, 28.0),
    ends: list | None = None,
    line: float = 100.0,
    printed_value: float = 1000.0,
    printed_text: str = "1000",
    span_pt: float | None = None,
    scale: int = 100,
    status: str = "supported",
    corroboration: str = "corroborated",
    relative_error: float = 0.001,
    plausible: int = 1,
    stable: bool = True,
    value_free: bool = True,
    termination_marker: str = "present",
) -> dict:
    low, high = boundaries
    if ends is None:
        ends = [
            extension_line(low, line, orientation),
            extension_line(high, line, orientation),
        ]
    term = (
        {
            "orientation": orientation,
            "coordinate_orientation": coordinate_orientation or orientation,
            "engineering_orientation": engineering_orientation or orientation,
            "dimension_line": line,
            "boundaries": [low, high],
            "ends": ends,
            "reconstruction": "line_terminations",
            "boundary_basis": "dimension_line_stroke",
            "stroke_span_pt": None,
        }
        if termination_marker == "present"
        else {}
    )
    evidence = {
        "evidence_origin": "native",
        "measurement_corroboration": {
            "status": corroboration,
            "relative_error_ratio": relative_error,
        },
        "candidate_selection": {
            "plausible_geometry_count": plausible,
            "geometry_stable": stable,
            "subject_geometry_qualified": value_free,
            "geometry_first_applied": False,
        },
    }
    return {
        "annotation_key": key,
        "page_uid": "page-1",
        "view_key": "view-1",
        "orientation": orientation,
        "declared_scale_denominator": scale,
        "printed_text": printed_text,
        "printed_value": printed_value,
        "boundary0": low,
        "boundary1": high,
        "dimension_line": line,
        "span_pt": span_pt if span_pt is not None else abs(high - low),
        "text_bbox_json": json.dumps([0.0, 0.0, 1.0, 1.0]),
        "view_scale_status": "explicit",
        "view_assignment": "explicit_heading",
        "unit_status": "explicit_drawing_declaration",
        "printed_unit": "",
        "status": status,
        "termination_json": json.dumps(term),
        "evidence_json": json.dumps(evidence),
        "annotation_kind": "linear_dimension",
    }


# ---------------------------------------------------------------------------
# ends_extent
# ---------------------------------------------------------------------------


def test_ends_extent_horizontal_sorted():
    row = make_row(
        "a",
        orientation="H",
        boundaries=(-3.0, 31.0),
        ends=[
            extension_line(40.0, 100.0, "H"),
            extension_line(10.0, 100.0, "H"),
        ],
    )
    assert ev2d.ends_extent(row) == (10.0, 40.0)
    assert ev2d.ends_extent_with_reason(row) == ((10.0, 40.0), ev2d.ENDS_AVAILABLE)


def test_ends_extent_vertical_sorted():
    row = make_row(
        "b",
        orientation="V",
        boundaries=(0.0, 10.0),
        ends=[
            extension_line(12.5, 50.0, "V"),
            extension_line(40.0, 50.0, "V"),
        ],
        line=50.0,
    )
    assert ev2d.ends_extent(row) == (12.5, 40.0)


def test_ends_extent_refuses_tick_terminations():
    row = make_row(
        "c",
        ends=[
            {"kind": "tick", "segment": {"x0": 0, "y0": 0, "x1": 2, "y1": 2}},
            extension_line(28.0, 100.0, "H"),
        ],
    )
    extent, reason = ev2d.ends_extent_with_reason(row)
    assert extent is None
    assert reason == ev2d.ENDS_NOT_TWO_EXTENSION_LINES


def test_ends_extent_refuses_one_missing_termination():
    row = make_row(
        "d",
        ends=[extension_line(0.0, 100.0, "H"), None],
    )
    extent, reason = ev2d.ends_extent_with_reason(row)
    assert extent is None
    assert reason == ev2d.ENDS_NOT_TWO_EXTENSION_LINES


def test_ends_extent_refuses_three_entries_and_absent_block():
    three = make_row(
        "e",
        ends=[
            extension_line(0.0, 100.0, "H"),
            extension_line(14.0, 100.0, "H"),
            extension_line(28.0, 100.0, "H"),
        ],
    )
    assert ev2d.ends_extent_with_reason(three) == (None, ev2d.ENDS_MISSING)
    absent = make_row("f", termination_marker="absent")
    assert ev2d.ends_extent_with_reason(absent) == (None, ev2d.ENDS_MISSING)


def test_ends_extent_refuses_non_perpendicular_extension_line():
    """A diagonal 'extension_line' candidate is not an anchor (production rule)."""

    row = make_row(
        "g",
        ends=[
            dash(0.0, 100.0, "H", 6.0),
            extension_line(28.0, 100.0, "H"),
        ],
    )
    extent, reason = ev2d.ends_extent_with_reason(row)
    assert extent is None
    assert reason == ev2d.ENDS_NOT_PERPENDICULAR


def ends_segment(row: dict, index: int) -> dict:
    return json.loads(row["termination_json"])["ends"][index]["segment"]


def test_ends_extent_reads_the_stored_frame_on_a_rotated_row():
    """EV-2D-F: display H, stored V; the extension lines are horizontal in storage."""

    row = make_row(
        "rotated",
        orientation="H",
        coordinate_orientation="V",
        engineering_orientation="H",
        boundaries=(0.0, 28.0),
        ends=[
            extension_line(0.0, 100.0, "V"),
            extension_line(28.0, 100.0, "V"),
        ],
        line=100.0,
    )
    extent, reason, skew, frame = ev2d.ends_extent_detail(row)
    assert extent == (0.0, 28.0)
    assert reason == ev2d.ENDS_AVAILABLE
    assert skew == ev2d.SKEW_NOT_APPLICABLE
    assert frame == ev2d.FRAME_STORED
    # EV-2D's display-frame test misreads these as diagonal.
    assert ev2d._segment_anchor(ends_segment(row, 0), "H") is None
    assert ev2d._segment_anchor(ends_segment(row, 0), "V") == 0.0


def test_ends_extent_refuses_a_genuinely_diagonal_pair_in_the_stored_frame():
    row = make_row(
        "rotated-diagonal",
        orientation="H",
        coordinate_orientation="V",
        ends=[
            dash(0.0, 100.0, "V", 6.0),
            extension_line(28.0, 100.0, "V"),
        ],
        line=100.0,
    )
    extent, reason, skew, frame = ev2d.ends_extent_detail(row)
    assert extent is None
    assert reason == ev2d.ENDS_NOT_PERPENDICULAR
    assert skew == ev2d.SKEW_OVER_5
    assert frame == ev2d.FRAME_STORED


def test_ends_extent_falls_back_to_the_row_column_without_coordinate_orientation():
    row = make_row(
        "no-stored-frame",
        orientation="V",
        boundaries=(10.0, 40.0),
        ends=[
            extension_line(10.0, 50.0, "V"),
            extension_line(40.0, 50.0, "V"),
        ],
        line=50.0,
    )
    term = json.loads(row["termination_json"])
    term.pop("coordinate_orientation")
    row["termination_json"] = json.dumps(term)
    extent, reason, _skew, frame = ev2d.ends_extent_detail(row)
    assert extent == (10.0, 40.0)
    assert reason == ev2d.ENDS_AVAILABLE
    assert frame == ev2d.FRAME_ROW_FALLBACK
    assert ev2d.frame_orientation(row) == "V"


def test_ends_extent_refuses_a_zero_span_pair_with_its_own_reason():
    row = make_row(
        "zero-span",
        ends=[
            extension_line(5.0, 100.0, "H"),
            extension_line(5.0, 100.0, "H"),
        ],
    )
    extent, reason, _skew, _frame = ev2d.ends_extent_detail(row)
    assert extent is None
    assert reason == ev2d.ENDS_ZERO_SPAN
    assert reason in ev2d.ENDS_REASONS


def test_ends_extent_ignores_the_printed_value():
    """Changing only the printed value/text cannot change the geometry extent."""

    base = make_row("h1", boundaries=(-3.0, 31.0), ends=[
        extension_line(0.0, 100.0, "H"),
        extension_line(28.0, 100.0, "H"),
    ])
    changed = make_row(
        "h2",
        boundaries=(-3.0, 31.0),
        ends=[
            extension_line(0.0, 100.0, "H"),
            extension_line(28.0, 100.0, "H"),
        ],
        printed_value=5000.0,
        printed_text="5000",
        corroboration="contradicted",
        relative_error=0.8,
    )
    assert ev2d.ends_extent(base) == ev2d.ends_extent(changed) == (0.0, 28.0)
    reading = ev2a.reading_from_row(changed)
    assert reading is not None
    applied, anchor = ev2d.reading_with_ends(reading, changed)
    assert anchor == ev2d.ANCHOR_ENDS
    assert (applied.low, applied.high) == (0.0, 28.0)
    assert applied.span_pt == pytest.approx(28.0)
    assert applied.printed_value == 5000.0
    # The same anchors applied to the same geometry keep the same extent even
    # though the printed value (and its corroboration) differ.
    base_reading = ev2a.reading_from_row(base)
    assert base_reading is not None
    base_applied, _ = ev2d.reading_with_ends(base_reading, changed)
    assert (base_applied.low, base_applied.high) == (applied.low, applied.high)


def test_reading_with_ends_falls_back_to_selected_boundaries():
    row = make_row(
        "i",
        boundaries=(-2.0, 30.0),
        ends=[
            {"kind": "tick", "segment": {"x0": 0, "y0": 0, "x1": 2, "y1": 2}},
            {"kind": "tick", "segment": {"x0": 28, "y0": 0, "x1": 30, "y1": 2}},
        ],
    )
    reading = ev2a.reading_from_row(row)
    assert reading is not None
    applied, anchor = ev2d.reading_with_ends(reading, row)
    assert anchor == ev2d.ANCHOR_SELECTED
    assert (applied.low, applied.high) == (-2.0, 30.0)


# ---------------------------------------------------------------------------
# Uniform reconstruction
# ---------------------------------------------------------------------------


def _signature_scene() -> list[dict]:
    """One contradicted member whose stroke overshoots the next member.

    Selected boundaries make the two members overlap (the engine refuses the
    run). The persisted extension lines bound the true extent, so the ends anchor
    reconstructs the chain and the contradicted member restores the overall sum.
    """

    span = 1000.0 / MM_PER_PT_1_100
    return [
        make_row(
            "seg-a",
            boundaries=(-3.0, span + 3.0),
            ends=[
                extension_line(0.0, 100.0, "H"),
                extension_line(span, 100.0, "H"),
            ],
            printed_value=1000.0,
            span_pt=span + 6.0,
            status="ambiguous",
            corroboration="contradicted",
            relative_error=0.21,
        ),
        make_row(
            "seg-b",
            boundaries=(span, 2 * span),
            ends=[
                extension_line(span, 100.0, "H"),
                extension_line(2 * span, 100.0, "H"),
            ],
            printed_value=1000.0,
        ),
        make_row(
            "overall",
            boundaries=(0.0, 2 * span),
            ends=[
                extension_line(0.0, 110.0, "H"),
                extension_line(2 * span, 110.0, "H"),
            ],
            line=110.0,
            printed_value=2000.0,
            printed_text="2000",
            span_pt=2 * span,
        ),
    ]


def test_reconstruction_applies_ends_uniformly_and_recovers_the_chain():
    rows = _signature_scene()
    readings = [ev2a.reading_from_row(row) for row in rows]
    assert all(reading is not None for reading in readings)
    row_by_key = {str(row["annotation_key"]): row for row in rows}

    base_chains, base_refused = ev2a.build_chains(readings)
    assert base_chains == []
    assert sum(base_refused.values()) >= 1

    reconstruction = ev2d.reconstruct_ends(readings, row_by_key)
    assert reconstruction.anchor_stats[ev2d.ANCHOR_ENDS] == 3
    assert reconstruction.anchor_stats[ev2d.ANCHOR_SELECTED] == 0
    assert len(reconstruction.ends_chains) == 1
    chain = reconstruction.ends_chains[0]
    assert sorted(segment.annotation_key for segment in chain.segments) == [
        "seg-a",
        "seg-b",
    ]
    assert ev2d.chain_class(chain) == ev2a.CHAIN_SIGNATURE
    extents = {segment.annotation_key: (segment.low, segment.high) for segment in chain.segments}
    assert extents["seg-a"][0] == pytest.approx(0.0)
    assert extents["seg-a"][1] == pytest.approx(extents["seg-b"][0])


def test_chain_class_transitions_match_by_membership():
    rows = _signature_scene()
    readings = [ev2a.reading_from_row(row) for row in rows]
    row_by_key = {str(row["annotation_key"]): row for row in rows}
    reconstruction = ev2d.reconstruct_ends(readings, row_by_key)
    transitions = ev2d.chain_class_transitions([], reconstruction.ends_chains)
    assert transitions == {"chain_appeared->signature": 1}
    rows_transitions = ev2d.contradicted_row_transitions([], reconstruction.ends_chains)
    assert rows_transitions == {}


# ---------------------------------------------------------------------------
# Published-file privacy
# ---------------------------------------------------------------------------


def test_published_results_file_has_no_drawing_content():
    repo_root = Path(__file__).resolve().parents[3]
    published = repo_root / "snapshots" / "ev1" / "results_2d.json"
    assert published.exists(), "results_2d.json must be produced by the phase"
    payload = json.loads(published.read_text(encoding="utf-8"))
    scan = ev2d.ev2c.published_privacy_scan(payload)
    assert scan["suspicious"] == 0
    assert scan["percent_figures"] == 0
    assert scan["dimension_like"] == 0
    assert scan["file_like"] == 0
    assert scan["numeric_only"] == 0
    assert payload["phase"] == "EV-2D"
