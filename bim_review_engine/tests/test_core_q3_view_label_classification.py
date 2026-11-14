"""CORE-Q3 adversarial view-label / element-mark ground truth.

Every scene is a real synthetic PDF ingested by the production extraction and
indexing path (``ProcessingController`` -> ``IndexingController``). No expected
role, identity or association is written to the database: the assertions read
the persisted ``dimension_annotations`` rows the pipeline produced.

The set is balanced. Positive controls prove that a V-family element mark and
the existing U/K element marks still associate. Negative and adversarial cases
prove that a V identifier belonging to a printed view heading is refused, that
the same literal elsewhere keeps its role, and that an unresolved heading
attachment fails closed.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.dimension_annotations import (
    DIMENSION_ANNOTATION_VERSION,
    _LineCandidate,
    _TextSpan,
    _classify_view_label_roles,
    _mark_association,
    _view_heading_contexts,
    _view_heading_mark,
    _VIEW_LABEL_WORD_RE,
    _VIEW_WORD_RE,
)
from bim_engine.constants import INDEX_RULE_VERSION
from tests._core_q3_fixture import BUILDERS, SCENES
from tests._pdf_fixture import run_pdf_run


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
def test_scene_matches_its_evidenced_role_ground_truth(tmp_path, scene):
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
                f"geometry before its role can be judged; rows were "
                f"{[(r['printed_value'], r['status'], r['reason']) for r in rows]}"
            )
            for row in candidates:
                evidence = json.loads(row["evidence_json"] or "{}")
                mark = evidence.get("mark_association") or {}
                refusal = evidence.get("mark_refusal") or {}
                if expected["subject"] is None:
                    assert row["identity_scope"] is None, (
                        f"{scene}: {value} mm must not claim a subject, got "
                        f"{row['identity_scope']} via {mark}"
                    )
                    assert row["property_name"] in (
                        None,
                        "measured_extent_along_annotation_axis",
                    ), row["property_name"]
                    assert refusal.get("kind") == expected["refusal"], (
                        f"{scene}: expected an explicit {expected['refusal']} "
                        f"refusal, got {refusal}"
                    )
                    labels = refusal.get("view_labels") or []
                    assert labels, refusal
                    roles = {item.get("role") for item in labels}
                    assert expected["role"] in roles, labels
                    label = next(
                        item for item in labels if item.get("role") == expected["role"]
                    )
                    if isinstance(expected["basis"], tuple):
                        assert label.get("basis") in expected["basis"], label
                    else:
                        assert label.get("basis") == expected["basis"], label
                    assert label.get("scale_evidence") == expected["scale_evidence"], label
                    assert label.get("heading_text"), label
                    continue
                assert row["identity_scope"] == expected["scope"], (
                    f"{scene}: {value} mm expected scope {expected['scope']}, "
                    f"got {row['identity_scope']} ({mark})"
                )
                assert mark.get("status") == "associated"
                assert mark.get("subject_identifier") == expected["subject"]
                assert row["property_name"] == expected["property"]
                if "excluded_marks" in expected:
                    excluded = mark.get("excluded_view_labels") or []
                    assert sorted(item.get("mark") for item in excluded) == expected[
                        "excluded_marks"
                    ], excluded
    finally:
        db.close()


def test_versions_record_the_core_q3_rule_set():
    # GENERALIZATION-4F advanced the annotation evidence layer; the CORE-Q3
    # view-label rule is unchanged. CONSTRUCTION REVIEW-4 re-queued indexes for
    # native body-text references (2.9.12); annotation geometry is unchanged.
    # CONSTRUCTION REVIEW-18 advances both (2.19.0 / 2.9.16) with independent
    # candidate-selection evidence; the view-label rule is unchanged.
    # CONSTRUCTION REVIEW-19 advances both (2.20.0 / 2.9.17) with the additive
    # geometry-first correspondence record; the view-label rule is unchanged.
    # CONSTRUCTION REVIEW-21 advances both (2.21.0 / 2.9.18) only so a scale
    # label with an explicit printed cue is recognised; the view-label rule is
    # unchanged.
    assert DIMENSION_ANNOTATION_VERSION == "2.21.0"
    assert INDEX_RULE_VERSION == "2.9.22"


# ---------------------------------------------------------------------------
# Rule-level proofs (no pipeline)
# ---------------------------------------------------------------------------


def _span(
    text: str,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    size: float = 10.0,
    direction: tuple[float, float] = (1.0, 0.0),
) -> _TextSpan:
    return _TextSpan(
        text=text,
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        size=size,
        direction_x=direction[0],
        direction_y=direction[1],
    )


def _candidate() -> _LineCandidate:
    return _LineCandidate(
        orientation="H",
        line=300.0,
        boundary0=200.0,
        boundary1=300.0,
        reconstruction="line_segment",
        score=0.0,
        span_pt=100.0,
        scale_error=0.001,
        scale_denominator=50,
        terminators=(None, None),
        line_segments=(),
        termination_radius=4.0,
    )


def test_view_label_role_is_decided_by_the_printed_title_cluster():
    v1 = _span("V1", 212.0, 269.0, 224.0, 283.0)
    heading = _span("ASYND 1:50", 242.0, 269.0, 297.0, 283.0)
    roles = _classify_view_label_roles([v1], [v1, heading])
    assert roles[v1]["role"] == "view_heading"
    assert roles[v1]["basis"] == "same_line"
    assert roles[v1]["scale_evidence"] == "inline"


def test_view_label_role_joins_a_stacked_title():
    v1 = _span("V1", 212.0, 269.0, 224.0, 283.0)
    heading = _span("ASYND", 210.0, 235.0, 244.0, 249.0)
    scale = _span("1:50", 246.0, 235.0, 266.0, 249.0)
    roles = _classify_view_label_roles([v1], [v1, heading, scale])
    assert roles[v1]["role"] == "view_heading"
    assert roles[v1]["basis"] == "stacked"
    assert roles[v1]["scale_evidence"] == "adjacent"


def test_view_label_near_but_unattached_keeps_element_eligibility():
    v3 = _span("V3", 212.0, 269.0, 224.0, 283.0)
    heading = _span("ASYND 1:50", 280.0, 269.0, 335.0, 283.0)
    assert _classify_view_label_roles([v3], [v3, heading]) == {}


def test_view_label_without_local_scale_is_unresolved_not_proven():
    v1 = _span("V1", 212.0, 269.0, 224.0, 283.0)
    heading = _span("ASYND", 242.0, 269.0, 276.0, 283.0)
    roles = _classify_view_label_roles([v1], [v1, heading])
    assert roles[v1]["role"] == "possible_view_heading"
    assert roles[v1]["scale_evidence"] is None


def test_non_v_marks_never_enter_the_view_label_classifier():
    u1 = _span("U1", 212.0, 269.0, 224.0, 283.0)
    heading = _span("ASYND 1:50", 242.0, 269.0, 297.0, 283.0)
    assert _classify_view_label_roles([u1], [u1, heading]) == {}


def test_label_vocabulary_is_a_superset_of_the_subject_heading_vocabulary():
    # The label-role vocabulary recognises the Icelandic elevation word ...
    assert _VIEW_WORD_RE.search("ÁSYND") is None
    assert _VIEW_LABEL_WORD_RE.search("ÁSYND") is not None
    assert _VIEW_LABEL_WORD_RE.search("ÁSÝND") is not None
    assert _VIEW_LABEL_WORD_RE.search("UTSYN") is not None
    # ... while the narrower subject-heading vocabulary is unchanged, so no new
    # view-overall-extent comparison subject is created by this correction.
    class _View:
        heading = "U1 ÁSÝND 1:50"
        scope_kind = "view"
        heading_bbox = (0.0, 0.0, 100.0, 20.0)
        view_key = "v"
        applicable_scales = (50,)
        references = ()

    assert _view_heading_contexts([_View()]) == {}
    assert _view_heading_mark("V1") is None


def test_mark_association_refuses_a_view_label_and_keeps_a_real_mark():
    span = _span("2000", 240.0, 288.0, 260.0, 298.0)
    v1 = _span("V1", 212.0, 269.0, 224.0, 283.0)
    u1 = _span("U1", 212.0, 273.0, 224.0, 287.0)
    heading = _span("ASYND 1:50", 242.0, 269.0, 297.0, 283.0)
    roles = _classify_view_label_roles([v1, u1], [v1, u1, heading])
    payload = _mark_association(
        _candidate(),
        span,
        [v1, u1],
        footprint=(200.0, 255.0, 300.0, 292.0),
        view_label_roles=roles,
    )
    assert payload is not None
    assert payload["status"] == "associated"
    assert payload["mark"] == "U1"
    assert [item["mark"] for item in payload["excluded_view_labels"]] == ["V1"]

    refused = _mark_association(
        _candidate(),
        span,
        [v1],
        footprint=(200.0, 255.0, 300.0, 292.0),
        view_label_roles=roles,
    )
    assert refused is not None
    assert refused["status"] == "refused"
    assert refused["kind"] == "printed_view_label"
    assert refused["view_labels"][0]["role"] == "view_heading"


def test_view_label_outside_the_footprint_does_not_affect_the_real_mark():
    span = _span("2000", 240.0, 288.0, 260.0, 298.0)
    v1 = _span("V1", 400.0, 100.0, 412.0, 114.0)
    u1 = _span("U1", 212.0, 269.0, 224.0, 283.0)
    heading = _span("ASYND 1:50", 430.0, 100.0, 485.0, 114.0)
    roles = _classify_view_label_roles([v1, u1], [v1, u1, heading])
    payload = _mark_association(
        _candidate(),
        span,
        [v1, u1],
        footprint=(200.0, 255.0, 300.0, 292.0),
        view_label_roles=roles,
    )
    assert payload is not None
    assert payload["mark"] == "U1"
    assert "excluded_view_labels" not in payload
