"""CORE-Q4 footprint-side recovery ground truth.

Two layers of proof:

* the production ``rectangles_with_axis_bounds`` is exercised directly with the
  exact storage-order condition (a real side behind more than 12 hatch strokes);
* every scene is a real synthetic PDF ingested by the production extraction and
  indexing path, so the persisted annotation, geometry association and subject
  are earned by the pipeline rather than asserted into it.

No expected footprint, subject or comparison is written to the database.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.dimension_annotations import DIMENSION_ANNOTATION_VERSION
from bim_engine.spatial_geometry import SpatialIndex
from bim_engine.constants import INDEX_RULE_VERSION
from tests._core_q4_fixture import BUILDERS, SCENES
from tests._pdf_fixture import run_pdf_run


# ---------------------------------------------------------------------------
# Direct production-function proof
# ---------------------------------------------------------------------------


def _primitive(kind, x0, y0, x1, y1, *, style="solid", width=0.5, seqno=0):
    return {
        "k": kind,
        "x0": float(x0),
        "y0": float(y0),
        "x1": float(x1),
        "y1": float(y1),
        "style": style,
        "w": width,
        "path": seqno,
        "item": 0,
        "seqno": seqno,
        "layer": "",
    }


def _hidden_footprint_primitives(*, hatch_first: bool):
    x0, x1 = 200.0, 285.0
    top, bottom = 255.0, 292.0
    sides = [
        _primitive("s", x0, top, x1, top, seqno=0),
        _primitive("s", x0, bottom, x1, bottom, seqno=1),
        _primitive("s", x0, top, x0, bottom, seqno=2),
        _primitive("s", x1, top, x1, bottom, seqno=4),
    ]
    hatch = [
        _primitive("s", x1, 257.0 + 2.0 * index, x1, 262.0 + 2.0 * index, seqno=3)
        for index in range(16)
    ]
    if hatch_first:
        return sides[:3] + hatch + [sides[3]]
    return [sides[3]] + sides[:3] + hatch


def test_candidate_window_no_longer_drops_a_real_side():
    """A real side behind 16 hatch strokes still closes the footprint."""

    index = SpatialIndex(_hidden_footprint_primitives(hatch_first=True))
    rectangles = index.rectangles_with_axis_bounds(
        orientation="H", boundary0=200.0, boundary1=285.0, line=300.0
    )
    assert [r.bbox for r in rectangles] == [(200.0, 255.0, 285.0, 292.0)]


def test_candidate_selection_is_independent_of_storage_order():
    """The same geometry in either storage order yields the same rectangle."""

    first = SpatialIndex(_hidden_footprint_primitives(hatch_first=True))
    second = SpatialIndex(_hidden_footprint_primitives(hatch_first=False))
    a = first.rectangles_with_axis_bounds(
        orientation="H", boundary0=200.0, boundary1=285.0, line=300.0
    )
    b = second.rectangles_with_axis_bounds(
        orientation="H", boundary0=200.0, boundary1=285.0, line=300.0
    )
    assert [r.bbox for r in a] == [r.bbox for r in b] == [(200.0, 255.0, 285.0, 292.0)]


def test_open_geometry_with_hatch_is_still_not_a_footprint():
    """Three sides plus 16 hatch strokes must not be closed by the new rule."""

    x0, x1 = 200.0, 285.0
    top, bottom = 255.0, 292.0
    primitives = [
        _primitive("s", x0, top, x1, top, seqno=0),
        _primitive("s", x0, top, x0, bottom, seqno=1),
        _primitive("s", x1, top, x1, bottom, seqno=4),
    ]
    primitives += [
        _primitive("s", x1, 257.0 + 2.0 * index, x1, 262.0 + 2.0 * index, seqno=3)
        for index in range(16)
    ]
    index = SpatialIndex(primitives)
    assert (
        index.rectangles_with_axis_bounds(
            orientation="H", boundary0=200.0, boundary1=285.0, line=300.0
        )
        == []
    )


# ---------------------------------------------------------------------------
# Production-pipeline ground truth
# ---------------------------------------------------------------------------


def _rows(db, run_id: str, page_uid: str) -> list[dict]:
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ? AND page_uid = ? "
            "ORDER BY printed_value",
            (run_id, page_uid),
        )
    ]


def _supported(rows: list[dict], value: float) -> list[dict]:
    return [
        row
        for row in rows
        if float(row["printed_value"]) == float(value) and row["status"] == "supported"
    ]


def _association(row: dict) -> dict | None:
    raw = row.get("association_json")
    if not raw:
        return None
    payload = json.loads(raw)
    return payload or None


def _cross_axis_bounds(row: dict) -> tuple[float, float]:
    termination = json.loads(row["termination_json"] or "{}")
    orientation = termination.get("coordinate_orientation") or row["orientation"]
    low = min(float(row["boundary0"]), float(row["boundary1"]))
    high = max(float(row["boundary0"]), float(row["boundary1"]))
    return orientation, (low, high)


@pytest.mark.parametrize("scene", list(SCENES))
def test_scene_matches_its_engineering_ground_truth(tmp_path, scene):
    builder = BUILDERS[scene]
    truth = SCENES[scene]
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path, {"sheet.pdf": builder}, edges=()
    )
    try:
        page_uid = mapping["sheet.pdf"]
        rows = _rows(db, run_id, page_uid)
        assert rows, "the production pipeline produced no annotation at all"
        for value, expected in truth["expect"].items():
            candidates = _supported(rows, value)
            assert candidates, (
                f"{scene}: the {value} mm annotation must be supported by real "
                f"geometry before its footprint can be judged; rows were "
                f"{[(r['printed_value'], r['status'], r['reason']) for r in rows]}"
            )
            for row in candidates:
                assert row["property_status"] == expected["property_status"], (
                    f"{scene}: {value} mm expected geometric state "
                    f"{expected['property_status']}, got {row['property_status']} "
                    f"({row['association_json']})"
                )
                association = _association(row)
                if expected["property_status"] in (
                    "geometric_extent_only",
                    "ambiguous_geometry",
                ):
                    assert association is not None, (
                        f"{scene}: {value} mm reports a closed footprint but "
                        "persisted no geometry association"
                    )
                    expected_association_status = (
                        "associated"
                        if expected["property_status"] == "geometric_extent_only"
                        else expected["property_status"]
                    )
                    assert association["status"] == expected_association_status
                    orientation, (low, high) = _cross_axis_bounds(row)
                    fx0, fy0, fx1, fy1 = association["footprint"]
                    if orientation == "H":
                        measured = (fx0, fx1)
                    else:
                        measured = (fy0, fy1)
                    assert abs(measured[0] - low) <= 1.5 and abs(measured[1] - high) <= 1.5, (
                        f"{scene}: {value} mm footprint {association['footprint']} "
                        f"does not coincide with measured boundaries {low, high}"
                    )
                else:
                    assert association is None

                if expected["subject"] is None:
                    # No printed-mark/element subject may be claimed. CONSTRUCTION
                    # REVIEW-17 adds a *generic geometric* feature-span subject (the
                    # two measured boundaries coincide with real native lines); it
                    # is not an element identity and must never be a printed-mark
                    # subject. Accept only that explicit class here.
                    assert row["identity_scope"] in (None, "page_feature_pair"), (
                        f"{scene}: {value} mm must not claim an element subject, got "
                        f"{row['identity_scope']} via "
                        f"{json.loads(row['evidence_json'] or '{}').get('mark_association')}"
                    )
                    if row["identity_scope"] == "page_feature_pair":
                        measurement = (
                            json.loads(row["evidence_json"] or "{}")
                            .get("geometric_subject", {})
                            .get("measurement_subject")
                        )
                        assert isinstance(measurement, dict)
                        assert measurement.get("subject_class") == "feature_span"
                        assert measurement.get("value_independent") is True
                        assert measurement.get("value_used_for_identity") is False
                    assert row["property_name"] in (
                        None,
                        "measured_extent_along_annotation_axis",
                        "feature_to_feature_spacing",
                    ), row["property_name"]
                    continue
                evidence = json.loads(row["evidence_json"] or "{}")
                mark = evidence.get("mark_association") or {}
                assert row["identity_scope"] == expected["scope"], (
                    f"{scene}: {value} mm expected scope {expected['scope']}, "
                    f"got {row['identity_scope']} ({mark})"
                )
                assert mark.get("status") == "associated"
                assert mark.get("subject_identifier") == expected["subject"]
                assert row["property_name"] == expected["property"]
    finally:
        db.close()


def test_annotation_and_index_versions_record_the_recovery_rule():
    """The candidate-selection rule is versioned evidence."""

    assert DIMENSION_ANNOTATION_VERSION >= "2.10.0"
    assert INDEX_RULE_VERSION >= "2.7.4"
