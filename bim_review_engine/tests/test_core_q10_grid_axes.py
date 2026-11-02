"""CORE-Q10 — canonical grid-axis geometry and grid-span classification.

Every classification test writes real PDFs and drives the production
extraction/indexing path; the classifier then reads the persisted run. No
classification result is injected directly.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.grid_axes import (
    AXIS_AMBIGUOUS_GEOMETRY,
    AXIS_AMBIGUOUS_IDENTITY,
    AXIS_LABEL_WITHOUT_LINE,
    GRID_AXIS_AUTHORITY,
    GRID_AXIS_CLASSIFICATION_VERSION,
    GRID_SPAN_VALUE_TOLERANCE,
    STATUS_AMBIGUOUS_AXIS_IDENTITY,
    STATUS_AMBIGUOUS_GEOMETRY,
    STATUS_GRID_AXIS_SPAN_CONFIRMED,
    STATUS_INSET_OR_FACE,
    STATUS_INSUFFICIENT_SCOPE,
    STATUS_NON_GRID,
    canonical_axis_label,
)
from bim_engine.v2_element_binding import (
    DECL_NOT_GRID,
    DIM_DIRECTION_HORIZONTAL,
    axis_token,
    grid_span_declaration_state,
    parse_grid_span,
)
from tests._core_q10_fixture import (
    MM_PER_PT,
    confirmed,
    grid_sheet,
    page_projection,
    run_and_classify,
    statuses,
)
from tests._pdf_fixture import run_pdf_run


def _axis(label: str, coord: float, edge: str = "top", **kwargs) -> dict:
    return {"label": label, "coord": float(coord), "edge": edge, **kwargs}


def _top_pair(labels=("A8", "A9"), value: float = 7380.0, start: float = 150.0):
    span = value / MM_PER_PT
    return (_axis(labels[0], start), _axis(labels[1], start + span))


def _supported(db, run_id: str, page_uid: str) -> list[dict]:
    rows = []
    for row in db.conn.execute(
        "SELECT printed_text, printed_value, orientation, status "
        "FROM dimension_annotations WHERE run_id=? AND page_uid=? "
        "ORDER BY printed_value, orientation",
        (run_id, page_uid),
    ):
        rows.append(dict(row))
    return rows


def _counts(db, run_id: str) -> tuple[int, int, int]:
    comparisons = db.conn.execute(
        "SELECT COUNT(*) FROM visual_comparisons WHERE run_id=?", (run_id,)
    ).fetchone()[0]
    findings = db.conn.execute(
        "SELECT COUNT(*) FROM visual_findings WHERE run_id=?", (run_id,)
    ).fetchone()[0]
    annotations = db.conn.execute(
        "SELECT COUNT(*) FROM dimension_annotations WHERE run_id=?", (run_id,)
    ).fetchone()[0]
    return int(comparisons), int(findings), int(annotations)


# ---------------------------------------------------------------------------
# Canonical vocabulary
# ---------------------------------------------------------------------------


def test_canonical_multi_character_axis_vocabulary() -> None:
    a8 = canonical_axis_label("A8")
    assert a8 is not None
    assert (a8.label, a8.family, a8.ordinal, a8.shape) == (
        "A8",
        "A",
        8,
        "letter_digits",
    )
    a10 = canonical_axis_label(" a 10 ")
    assert a10 is not None
    assert a10.label == "A10"
    assert a10.printed == "a 10"
    a15 = canonical_axis_label("A15")
    assert a15 is not None and a15.ordinal == 15
    ab12 = canonical_axis_label("ab12")
    assert ab12 is not None and ab12.family == "AB"
    single_letter = canonical_axis_label("A")
    assert single_letter is not None
    assert single_letter.shape == "letter" and single_letter.ordinal is None
    single_digit = canonical_axis_label("7")
    assert single_digit is not None
    assert single_digit.shape == "digit" and single_digit.ordinal == 7
    for refused in ("HEB160", "A-8", "A8-A9", "GRID A8-A9", "0", "A0", ""):
        assert canonical_axis_label(refused) is None, refused


def test_v2_declared_span_parser_is_unchanged() -> None:
    """CORE-Q10 adds identity parsing without widening V2 admission."""
    assert parse_grid_span("GRID A8-A9") is None
    assert grid_span_declaration_state("GRID A8-A9") == DECL_NOT_GRID
    assert axis_token("A8") is None
    # Existing single-character behavior is preserved.
    span = parse_grid_span("GRID A-B")
    assert span is not None
    assert span.direction == DIM_DIRECTION_HORIZONTAL
    assert span.endpoints == ("A", "B")


# ---------------------------------------------------------------------------
# Positive spans
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("labels", "value"),
    [
        (("A8", "A9"), 7380.0),
        (("A9", "A10"), 5820.0),
        (("A10", "A11"), 7400.0),
        (("A11", "A12"), 7580.0),
    ],
)
def test_verified_positive_spans_are_confirmed(tmp_path, labels, value) -> None:
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=_top_pair(labels, value),
            dimension={"value": value, "x0": 150.0, "y": 250.0},
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    page_uid = mapping["a.pdf"]
    supported = _supported(db, run_id, page_uid)
    assert any(item["status"] == "supported" for item in supported)

    records = confirmed(projection, page_uid)
    assert len(records) == 1
    record = records[0]
    assert record["status"] == STATUS_GRID_AXIS_SPAN_CONFIRMED
    assert record["role"] == "primary"
    assert tuple(record["axis_pair"]) == tuple(sorted(labels))
    assert record["orientation"] == "H"
    assert abs(record["grid_line_span_mm"] - value) < 1.0
    assert record["grid_relative_error"] <= GRID_SPAN_VALUE_TOLERANCE
    assert record["authority"] == GRID_AXIS_AUTHORITY
    assert record["axis_a"]["grid_line"] is not None
    assert record["axis_b"]["grid_line"] is not None
    assert _counts(db, run_id)[:2] == (0, 0)
    db.close()


# ---------------------------------------------------------------------------
# Inset / face exclusion
# ---------------------------------------------------------------------------


def test_a9_a10_inset_and_nested_chain_are_not_promoted(tmp_path) -> None:
    grid_value = 5820.0
    grid_span = grid_value / MM_PER_PT
    start = 150.0
    axes = (_axis("A9", start), _axis("A10", start + grid_span))

    def inset(value: float, y: float) -> dict:
        # Keep the drawn span equal to the printed value (so the annotation is
        # scale-supported) while shifting both endpoints inside the two axes.
        inset_span = value / MM_PER_PT
        delta = grid_span - inset_span
        return {
            "value": value,
            "endpoints": (
                start + delta * 0.6,
                start + grid_span - delta * 0.4,
            ),
            "y": y,
        }

    first = inset(5670.0, 300.0)
    second = inset(5520.0, 380.0)

    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=axes,
            dimension={"value": grid_value, "x0": start, "y": 220.0},
            extra_dimensions=(first, second),
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    page_uid = mapping["a.pdf"]
    records = statuses(projection, page_uid)
    by_value = {round(item["printed_value"]): item for item in records}

    assert by_value[5820]["status"] == STATUS_GRID_AXIS_SPAN_CONFIRMED
    assert by_value[5820]["role"] == "primary"
    for value in (5670, 5520):
        assert by_value[value]["status"] == STATUS_INSET_OR_FACE
        assert by_value[value]["role"] == "shorter_than_grid"
        assert by_value[value]["axis_pair"] == ["A10", "A9"]
        # Value-independent axis identity: all three readings name one pair.
        assert (
            by_value[value]["axis_pair_identity"]
            == by_value[5820]["axis_pair_identity"]
        )
    assert _counts(db, run_id)[:2] == (0, 0)
    db.close()


def test_a14_a15_face_inset_is_not_promoted(tmp_path) -> None:
    grid_value = 8549.0
    grid_span = grid_value / MM_PER_PT
    start = 150.0
    inset_value = 8520.0
    # One face/inset reading, shifted inward from both axes.
    inset_span = inset_value / MM_PER_PT
    delta = grid_span - inset_span
    inset = {
        "value": inset_value,
        "endpoints": (start + delta * 0.55, start + grid_span - delta * 0.45),
        "y": 320.0,
    }
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(_axis("A14", start), _axis("A15", start + grid_span)),
            dimension={"value": grid_value, "x0": start, "y": 230.0},
            extra_dimensions=(inset,),
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    page_uid = mapping["a.pdf"]
    by_value = {round(item["printed_value"]): item for item in statuses(projection, page_uid)}
    assert by_value[8549]["status"] == STATUS_GRID_AXIS_SPAN_CONFIRMED
    assert by_value[8520]["status"] == STATUS_INSET_OR_FACE
    assert by_value[8520]["grid_relative_error"] > GRID_SPAN_VALUE_TOLERANCE
    db.close()


# ---------------------------------------------------------------------------
# Refusals and ambiguity
# ---------------------------------------------------------------------------


def test_two_grid_systems_with_identical_labels_are_refused(tmp_path) -> None:
    value = 4000.0
    span = value / MM_PER_PT
    axes = (
        _axis("A8", 150.0),
        _axis("A9", 150.0 + span),
        _axis("A8", 650.0),
        _axis("A9", 650.0 + span),
    )
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=axes,
            dimension={"value": value, "x0": 150.0, "y": 250.0},
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    page = page_projection(projection, mapping["a.pdf"])
    a_axes = [axis for axis in page["axes"] if axis["family"] == "A"]
    assert a_axes
    assert all(axis["status"] == AXIS_AMBIGUOUS_IDENTITY for axis in a_axes)
    assert not confirmed(projection, mapping["a.pdf"])
    assert any(
        item["status"] == STATUS_AMBIGUOUS_AXIS_IDENTITY
        for item in page["classifications"]
    )
    db.close()


def test_reversed_axis_order_the_axis_pair_is_canonical(tmp_path) -> None:
    value = 7380.0
    span = value / MM_PER_PT
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(_axis("A8", 150.0), _axis("A9", 150.0 + span)),
            # Draw the dimension from the second axis back to the first.
            dimension={
                "value": value,
                "endpoints": (150.0 + span, 150.0),
                "y": 250.0,
            },
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    records = confirmed(projection, mapping["a.pdf"])
    assert len(records) == 1
    assert records[0]["axis_pair"] == ["A8", "A9"]
    db.close()


def test_multiple_candidate_grid_lines_are_refused(tmp_path) -> None:
    value = 7380.0
    span = value / MM_PER_PT
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(_axis("A8", 150.0), _axis("A9", 150.0 + span)),
            extra_lines=({"edge": "top", "coord": 150.0 + span + 3.0},),
            dimension={"value": value, "x0": 150.0, "y": 250.0},
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    page = page_projection(projection, mapping["a.pdf"])
    a9 = [axis for axis in page["axes"] if axis["label"] == "A9"]
    assert a9 and a9[0]["status"] == AXIS_AMBIGUOUS_GEOMETRY
    assert not confirmed(projection, mapping["a.pdf"])
    db.close()


def test_missing_axis_label_is_non_grid(tmp_path) -> None:
    value = 7380.0
    span = value / MM_PER_PT
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(_axis("A8", 150.0),),
            extra_lines=({"edge": "top", "coord": 150.0 + span},),
            dimension={"value": value, "x0": 150.0, "y": 250.0},
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    assert not confirmed(projection, mapping["a.pdf"])
    assert any(
        item["status"] == STATUS_NON_GRID
        for item in statuses(projection, mapping["a.pdf"])
    )
    db.close()


def test_label_without_native_grid_line_is_insufficient_scope(tmp_path) -> None:
    value = 7380.0
    span = value / MM_PER_PT
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(
                _axis("A8", 150.0),
                _axis("A9", 150.0 + span, line=False),
            ),
            dimension={"value": value, "x0": 150.0, "y": 250.0},
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    page = page_projection(projection, mapping["a.pdf"])
    a9 = [axis for axis in page["axes"] if axis["label"] == "A9"]
    assert a9 and a9[0]["status"] == AXIS_LABEL_WITHOUT_LINE
    assert not confirmed(projection, mapping["a.pdf"])
    assert any(
        item["status"] == STATUS_INSUFFICIENT_SCOPE
        for item in page["classifications"]
    )
    db.close()


def test_native_grid_line_without_label_is_non_grid(tmp_path) -> None:
    value = 7380.0
    span = value / MM_PER_PT
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(_axis("A8", 150.0),),
            extra_lines=({"edge": "top", "coord": 150.0 + span},),
            dimension={"value": value, "x0": 150.0, "y": 250.0},
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    assert not confirmed(projection, mapping["a.pdf"])
    db.close()


def test_fragmented_grid_lines_are_recovered(tmp_path) -> None:
    value = 7380.0
    span = value / MM_PER_PT
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(
                _axis("A8", 150.0, fragments=8),
                _axis("A9", 150.0 + span, fragments=8),
            ),
            dimension={"value": value, "x0": 150.0, "y": 250.0},
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    records = confirmed(projection, mapping["a.pdf"])
    assert len(records) == 1
    assert records[0]["axis_a"]["grid_line"]["segment_count"] >= 1
    db.close()


# ---------------------------------------------------------------------------
# Rotation, scale, OCR
# ---------------------------------------------------------------------------


def test_rotated_page_uses_the_display_frame_or_refuses_truthfully(tmp_path) -> None:
    value = 7380.0
    span = value / MM_PER_PT
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(_axis("A8", 150.0), _axis("A9", 150.0 + span)),
            dimension={"value": value, "x0": 150.0, "y": 250.0},
            rotation=90,
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    page = page_projection(projection, mapping["a.pdf"])
    if page["status"] == "unsupported_rotation":
        pytest.skip("the production extractor refused this rotated frame")
    records = confirmed(projection, mapping["a.pdf"])
    assert len(records) == 1
    record = records[0]
    assert tuple(record["axis_pair"]) == ("A8", "A9")
    assert record["grid_relative_error"] <= GRID_SPAN_VALUE_TOLERANCE
    assert record["axis_a"]["edge"] == "right"
    assert record["axis_a"]["line_orientation"] == "vertical"
    db.close()


def test_invalid_declared_scale_is_not_confirmed(tmp_path) -> None:
    value = 7380.0
    span = value / MM_PER_PT
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(_axis("A8", 150.0), _axis("A9", 150.0 + span)),
            dimension={"value": value, "x0": 150.0, "y": 250.0},
            scale_mismatch_ratio=1.10,
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    assert not confirmed(projection, mapping["a.pdf"])
    assert _counts(db, run_id)[:2] == (0, 0)
    db.close()


def test_ocr_only_axis_labels_are_refused(tmp_path) -> None:
    value = 7380.0
    span = value / MM_PER_PT
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(_axis("A8", 150.0), _axis("A9", 150.0 + span)),
            dimension={"value": value, "x0": 150.0, "y": 250.0},
            raster_axes=True,
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    assert not confirmed(projection, mapping["a.pdf"])
    page = page_projection(projection, mapping["a.pdf"])
    assert page["axes"] == []
    db.close()


# ---------------------------------------------------------------------------
# Existing vocabulary, member coexistence, value-independence
# ---------------------------------------------------------------------------


def test_single_letter_and_numeric_grids_are_supported(tmp_path) -> None:
    value = 4000.0
    span = value / MM_PER_PT
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(
                _axis("A", 150.0),
                _axis("B", 150.0 + span),
                _axis("1", 200.0, edge="left"),
                _axis("2", 200.0 + span, edge="left"),
            ),
            dimension={"value": value, "x0": 150.0, "y": 250.0},
            extra_dimensions=(
                {
                    "value": value,
                    "endpoints": (200.0, 200.0 + span),
                    "y": 300.0,
                    "vertical": True,
                },
            ),
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    records = confirmed(projection, mapping["a.pdf"])
    pairs = {tuple(record["axis_pair"]) for record in records}
    assert ("A", "B") in pairs
    assert ("1", "2") in pairs
    vertical = [record for record in records if record["orientation"] == "V"]
    assert len(vertical) == 1
    assert set(vertical[0]["axis_pair"]) == {"1", "2"}
    db.close()


def test_member_dimension_is_not_reclassified_as_grid(tmp_path) -> None:
    value = 7380.0
    span = value / MM_PER_PT
    member_value = 2000.0
    member_span = member_value / MM_PER_PT
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(_axis("A8", 150.0), _axis("A9", 150.0 + span)),
            dimension={"value": value, "x0": 150.0, "y": 250.0},
            footprint=(200.0, 420.0, 200.0 + member_span, 480.0),
            mark="Z1",
            extra_dimensions=(
                {
                    "value": member_value,
                    "endpoints": (200.0, 200.0 + member_span),
                    "y": 520.0,
                },
            ),
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    records = statuses(projection, mapping["a.pdf"])
    by_value = {round(item["printed_value"]): item for item in records}
    assert by_value[7380]["status"] == STATUS_GRID_AXIS_SPAN_CONFIRMED
    assert by_value[2000]["status"] == STATUS_NON_GRID
    assert _counts(db, run_id)[:2] == (0, 0)
    db.close()


def test_equal_values_on_different_axis_pairs_have_distinct_identities(tmp_path) -> None:
    value = 4000.0
    span = value / MM_PER_PT
    axes = (
        _axis("A8", 150.0),
        _axis("A9", 150.0 + span),
        _axis("A10", 650.0),
        _axis("A11", 650.0 + span),
    )
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=axes,
            dimension={"value": value, "x0": 150.0, "y": 250.0},
            extra_dimensions=(
                {"value": value, "x0": 650.0, "y": 250.0},
            ),
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    records = confirmed(projection, mapping["a.pdf"])
    assert len(records) == 2
    identities = {record["axis_pair_identity"] for record in records}
    assert len(identities) == 2
    assert {tuple(record["axis_pair"]) for record in records} == {
        ("A10", "A11"),
        ("A8", "A9"),
    }
    db.close()


def test_same_pair_different_values_keep_one_axis_identity(tmp_path) -> None:
    grid_value = 5820.0
    grid_span = grid_value / MM_PER_PT
    inset_value = 5670.0
    delta = grid_span - inset_value / MM_PER_PT
    start = 150.0
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(_axis("A9", start), _axis("A10", start + grid_span)),
            dimension={"value": grid_value, "x0": start, "y": 220.0},
            extra_dimensions=(
                {
                    "value": inset_value,
                    "endpoints": (
                        start + delta * 0.6,
                        start + grid_span - delta * 0.4,
                    ),
                    "y": 320.0,
                },
            ),
        )
    }
    db, cfg, run_id, mapping, projection = run_and_classify(tmp_path, pdfs)
    by_value = {
        round(item["printed_value"]): item
        for item in statuses(projection, mapping["a.pdf"])
    }
    assert by_value[5820]["status"] == STATUS_GRID_AXIS_SPAN_CONFIRMED
    assert by_value[5670]["status"] == STATUS_INSET_OR_FACE
    assert by_value[5820]["axis_pair_identity"] == by_value[5670]["axis_pair_identity"]
    db.close()


# ---------------------------------------------------------------------------
# Read-only and deterministic
# ---------------------------------------------------------------------------


def test_classification_never_writes_comparisons_or_findings(tmp_path) -> None:
    value = 7380.0
    span = value / MM_PER_PT
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(_axis("A8", 150.0), _axis("A9", 150.0 + span)),
            dimension={"value": value, "x0": 150.0, "y": 250.0},
        )
    }
    db, cfg, run_id, mapping = run_pdf_run(tmp_path, pdfs)
    from bim_engine.grid_axes import classify_run_grid_axes

    before = _counts(db, run_id)
    projection = classify_run_grid_axes(db, run_id)
    after = _counts(db, run_id)
    assert before == after
    assert projection["read_only"] is True
    assert projection["authority"] == GRID_AXIS_AUTHORITY
    assert projection["summary"]["visual_comparisons_created"] == 0
    assert projection["summary"]["visual_findings_created"] == 0
    assert projection["version"] == GRID_AXIS_CLASSIFICATION_VERSION
    db.close()


def test_classification_is_deterministic_across_repeated_and_shuffled_storage(
    tmp_path,
) -> None:
    value = 7380.0
    span = value / MM_PER_PT
    pdfs = {
        "a.pdf": lambda path: grid_sheet(
            path,
            axes=(_axis("A8", 150.0), _axis("A9", 150.0 + span)),
            dimension={"value": value, "x0": 150.0, "y": 250.0},
        )
    }
    db, cfg, run_id, mapping = run_pdf_run(tmp_path, pdfs)
    from bim_engine.grid_axes import classify_run_grid_axes

    first = classify_run_grid_axes(db, run_id)
    second = classify_run_grid_axes(db, run_id)
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)

    page_uid = mapping["a.pdf"]
    # Reverse native text-span storage order.
    spans = list(
        db.conn.execute(
            "SELECT * FROM text_spans WHERE page_uid=? ORDER BY span_id", (page_uid,)
        )
    )
    columns = [description[0] for description in db.conn.execute(
        "SELECT * FROM text_spans LIMIT 1"
    ).description]
    db.conn.execute("DELETE FROM text_spans WHERE page_uid=?", (page_uid,))
    for row in reversed(spans):
        placeholders = ", ".join("?" for _ in columns)
        db.conn.execute(
            f"INSERT INTO text_spans ({', '.join(columns)}) VALUES ({placeholders})",
            tuple(row[column] for column in columns),
        )
    # Reverse the compact geometry primitive order.
    import zlib

    geometry_row = db.conn.execute(
        "SELECT geometry_blob FROM page_geometry WHERE page_uid=?", (page_uid,)
    ).fetchone()
    if geometry_row is not None and geometry_row[0]:
        primitives = json.loads(zlib.decompress(geometry_row[0]).decode("utf-8"))
        primitives.reverse()
        db.conn.execute(
            "UPDATE page_geometry SET geometry_blob=? WHERE page_uid=?",
            (zlib.compress(json.dumps(primitives).encode("utf-8"), 6), page_uid),
        )
    db.conn.commit()

    third = classify_run_grid_axes(db, run_id)
    assert json.dumps(first, sort_keys=True) == json.dumps(third, sort_keys=True)
    db.close()
