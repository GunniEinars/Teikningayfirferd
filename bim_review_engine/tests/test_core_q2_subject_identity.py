"""CORE-Q2 adversarial subject-identity ground truth.

Every case is a real synthetic PDF ingested by the production extraction and
indexing path (``ProcessingController`` -> ``IndexingController``). No expected
subject identity or association is written to the database: the assertions read
the persisted ``dimension_annotations`` rows the pipeline produced.

The set is deliberately balanced. Positive cases prove that a safe association is
still admitted; negative cases prove that proximity, nesting, a second mark,
rotation, a symbol enclosure and a non-native mark never become a subject.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.dimension_annotations import (
    DIMENSION_ANNOTATION_VERSION,
    detect_dimension_annotations,
)
from tests._core_q1_fixture import MM_PER_PT
from tests._core_q2_fixture import BUILDERS, SCENES
from tests._pdf_fixture import run_pdf_run

SCALE_TEXT = "1:50"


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
                f"geometry before its subject can be judged; rows were "
                f"{[(r['printed_value'], r['status'], r['reason']) for r in rows]}"
            )
            for row in candidates:
                evidence = json.loads(row["evidence_json"] or "{}")
                mark = evidence.get("mark_association") or {}
                if expected["subject"] is None:
                    assert row["identity_scope"] is None, (
                        f"{scene}: {value} mm must not claim a subject, got "
                        f"{row['identity_scope']} via {mark}"
                    )
                    # A closed-footprint association may still project the
                    # geometric extent property; it must never project a
                    # subject-bearing property.
                    assert row["property_name"] in (
                        None,
                        "measured_extent_along_annotation_axis",
                    ), row["property_name"]
                    continue
                assert row["identity_scope"] == expected["scope"], (
                    f"{scene}: {value} mm expected scope {expected['scope']}, "
                    f"got {row['identity_scope']} ({mark})"
                )
                assert mark.get("status") == "associated"
                assert mark.get("subject_identifier") == expected["subject"]
                assert row["property_name"] == expected["property"]
    finally:
        db.close()


def test_annotation_version_is_recorded_for_core_q2():
    """The subject-association rule set is versioned evidence."""

    # GENERALIZATION-4F advanced the additive evidence layer (2.14.0); the
    # CORE-Q2 competing-mark refusal is unchanged. CONSTRUCTION REVIEW-18
    # advanced it again (2.19.0) with candidate-selection evidence; the refusal
    # is unchanged. CONSTRUCTION REVIEW-19 advances it (2.20.0) with the additive
    # geometry-first correspondence record; the refusal is unchanged.
    # CONSTRUCTION REVIEW-21 advances it (2.21.0) only for scale-cue recognition;
    # the refusal is unchanged.
    assert DIMENSION_ANNOTATION_VERSION == "2.21.0"


# ---------------------------------------------------------------------------
# Rule-level regression: two different printed marks in one footprint
# ---------------------------------------------------------------------------


def _spans_and_geometry(value: int, marks: list[tuple[float, str]]):
    length = float(value) / MM_PER_PT
    x0, x1 = 200.0, 200.0 + length
    y = 300.0
    geometry = [
        {
            "k": "s",
            "x0": x0,
            "y0": y,
            "x1": x1,
            "y1": y,
            "style": "solid",
            "w": 0.5,
            "path": 1,
            "item": 0,
            "seqno": 1,
            "layer": "",
        }
    ]
    for seqno, boundary in enumerate((x0, x1), start=2):
        geometry.append(
            {
                "k": "s",
                "x0": boundary,
                "y0": y - 7.0,
                "x1": boundary,
                "y1": y + 7.0,
                "style": "solid",
                "w": 0.5,
                "path": 1,
                "item": 0,
                "seqno": seqno,
                "layer": "",
            }
        )
    for seqno, (bx0, by0, bx1, by1) in enumerate(
        ((x0, y - 45.0, x1, y - 8.0),), start=10
    ):
        segment_specs = (
            (bx0, by0, bx1, by0),
            (bx1, by0, bx1, by1),
            (bx1, by1, bx0, by1),
            (bx0, by1, bx0, by0),
        )
        for offset, (sx0, sy0, sx1, sy1) in enumerate(segment_specs):
            geometry.append(
                {
                    "k": "s",
                    "x0": sx0,
                    "y0": sy0,
                    "x1": sx1,
                    "y1": sy1,
                    "style": "solid",
                    "w": 0.8,
                    "path": 2,
                    "item": 0,
                    "seqno": seqno + offset,
                    "layer": "",
                }
            )
    mid = (x0 + x1) / 2.0
    spans = [
        {
            "text": str(value),
            "x0": mid - 14.0,
            "y0": y - 14.0,
            "x1": mid + 14.0,
            "y1": y - 4.0,
            "size": 10.0,
            "direction_x": 1.0,
            "direction_y": 0.0,
            "evidence_origin": "native",
        },
        {
            "text": SCALE_TEXT,
            "x0": 60.0,
            "y0": 150.0,
            "x1": 85.0,
            "y1": 162.0,
            "size": 10.0,
            "direction_x": 1.0,
            "direction_y": 0.0,
            "evidence_origin": "native",
        },
    ]
    for baseline, text in marks:
        spans.append(
            {
                "text": text,
                "x0": x0 + 10.0,
                "y0": baseline - 9.0,
                "x1": x0 + 25.0,
                "y1": baseline + 1.0,
                "size": 10.0,
                "direction_x": 1.0,
                "direction_y": 0.0,
                "evidence_origin": "native",
            }
        )
    return spans, geometry


def _detect(spans, geometry):
    return detect_dimension_annotations(
        page_uid="page-q2",
        spans=spans,
        geometry=geometry,
        page_width=1191.0,
        page_height=842.0,
        scale=SCALE_TEXT,
        geometry_version="2.2.0",
    )


def test_two_different_marks_in_one_footprint_do_not_become_a_subject():
    spans, geometry = _spans_and_geometry(1500, [(286, "U1"), (282, "U2")])
    detection = _detect(spans, geometry)
    rows = [row for row in detection.annotations if row.printed_text == "1500"]
    assert len(rows) == 1
    assert rows[0].status == "supported"
    assert rows[0].identity_scope is None
    assert rows[0].property_name == "measured_extent_along_annotation_axis"
    refusal = rows[0].evidence["mark_refusal"]
    assert refusal["status"] == "ambiguous"
    assert refusal["marks"] == ["U1", "U2"]
    assert rows[0].evidence["mark_association"] is None


def test_one_mark_inside_the_footprint_is_still_admitted():
    spans, geometry = _spans_and_geometry(1500, [(286, "U1")])
    detection = _detect(spans, geometry)
    rows = [row for row in detection.annotations if row.printed_text == "1500"]
    assert len(rows) == 1
    assert rows[0].status == "supported"
    assert rows[0].identity_scope == "type_level_printed_mark"
    payload = rows[0].evidence["mark_association"]
    assert payload["subject_identifier"] == "TYPELEVEL:U1"
