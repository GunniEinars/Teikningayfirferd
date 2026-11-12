"""CONSTRUCTION REVIEW-1 cross-page grid-axis-span correspondence tests.

These tests exercise the production adapter
(:mod:`bim_engine.grid_subject_comparison`) and the production comparison pass.
The unit cases use a minimal read model to prove the value-independent identity,
the confirmed-only gate and the refusal behaviour. The integration case is
opt-in against a preserved real database because the 44-sheet collection is not
committed to the repository.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
from pathlib import Path

import pytest

from bim_engine import grid_subject_comparison as gsc
from bim_engine.native_dimension_comparison import (
    NATIVE_DIMENSION_COMPARISON_VERSION,
    grid_correspondence_engineering_gap,
    run_native_dimension_comparison,
)
from bim_engine.storage import Database

P1 = "page-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
P2 = "page-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
RUN = "run-construction-review-1"


class _Cursor:
    def __init__(self, rows):
        self._rows = list(rows)

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._rows[0] if self._rows else None


class _Conn:
    def __init__(self, annotations, identifiers=None):
        self.annotations = annotations
        self.identifiers = identifiers or {}

    def execute(self, sql, params=()):
        text = " ".join(str(sql).split())
        if "FROM dimension_annotations" in text:
            return _Cursor(
                [
                    (page_uid, json.dumps(evidence))
                    for page_uid, evidence in self.annotations
                ]
            )
        if "FROM drawing_identities" in text:
            page_uid = params[1] if len(params) > 1 else ""
            return _Cursor([(self.identifiers.get(page_uid),)])
        return _Cursor([])


class _DB:
    def __init__(self, annotations, identifiers=None):
        self.conn = _Conn(annotations, identifiers)


def _subject(
    page_uid: str,
    left: str,
    right: str,
    value: float,
    *,
    direction: str = "H",
    scale: int = 50,
    measured: float | None = None,
    unit: str = "mm",
    native_value: bool = True,
    scale_agreement: bool = True,
    identifier: str | None = None,
    grid_system_id: str = "sys-1",
):
    identifier = identifier or f"GRID:{direction}:{max(left, right)}-{min(left, right)}"
    return {
        "geometric_subject": {
            "measurement_subject": {
                "admission": "admitted",
                "subject_class": "grid_axis_span",
                "identifier": identifier,
                "orientation": "horizontal" if direction == "H" else "vertical",
                "direction": "horizontal" if direction == "H" else "vertical",
                "grid_system_id": grid_system_id,
                "evidence": {
                    "axis_pair": [left, right],
                    "printed_value_documentary": value,
                    "printed_text_documentary": f"{value:g}",
                    "grid_line_span_mm": value if measured is None else measured,
                    "scale_denominator": scale,
                    "scale_agreement": scale_agreement,
                    "unit": unit,
                    "native_value": native_value,
                    "page_uid": page_uid,
                    "view_key": None,
                    "text_bbox": [10.0, 20.0, 30.0, 24.0],
                },
            }
        }
    }


def _projection(classification: str = "CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE"):
    return {
        "summary": {
            "confirmed_systems": 1
            if classification == "CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE"
            else 0,
            "confirmed_page_pairs": 1
            if classification == "CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE"
            else 0,
        },
        "systems": [
            {
                "classification": classification,
                "page_pair": [P1, P2],
                "shared_axis_labels": ["A9", "A10", "A11"],
                "system": {"orientation": "H", "system_id": "sys-1"},
            }
        ],
    }


def test_confirmed_correspondence_matches_value_independent_axis_pair():
    db = _DB(
        [
            (P1, _subject(P1, "A9", "A10", 5820.0)),
            (P1, _subject(P1, "A10", "A11", 7400.0)),
            (P2, _subject(P2, "A9", "A10", 5820.0)),
            (P2, _subject(P2, "A10", "A11", 7400.0)),
        ],
        identifiers={P1: "C50.010", P2: "C50.012"},
    )
    result = gsc.find_grid_subject_correspondences(
        db, RUN, projection=_projection()
    )
    assert result.status == gsc.GRID_SUBJECT_STATUS_COMPLETED
    assert result.systems_confirmed == 1
    assert result.page_pairs_confirmed == 1
    assert result.pairs_considered == 2
    assert result.pairs_admitted == 2
    assert result.pairs_refused == 0
    assert result.distinct_axis_pairs == 2
    pairs = {item.axis_pair for item in result.confirmations}
    assert pairs == {("A10", "A9"), ("A10", "A11")}
    for item in result.confirmations:
        assert item.pair == frozenset({P1, P2})
        assert item.direction == "H"
        assert len(item.observations) == 2
        assert {obs.unit for obs in item.observations} == {"mm"}
        proof = item.proof
        assert proof["value_independent_identity"] is True
        assert proof["printed_value_used_for_identity"] is False
        assert proof["same_physical_grid_line_claimed"] is False
        assert proof["physical_instance_identity"] is False


def test_identical_values_are_not_the_identity_and_a_difference_is_not_refused():
    """The adapter selects by axis pair, never by the printed value.

    Value equality is the comparator's business. A confirmed correspondence with
    two different printed values must still be admitted so the existing
    comparator can report the difference; it must never be selected by equality.
    """

    db = _DB(
        [
            (P1, _subject(P1, "A9", "A10", 5820.0)),
            (P2, _subject(P2, "A9", "A10", 6000.0)),
        ]
    )
    result = gsc.find_grid_subject_correspondences(
        db, RUN, projection=_projection()
    )
    assert result.status == gsc.GRID_SUBJECT_STATUS_COMPLETED
    assert result.pairs_admitted == 1
    assert result.pairs_refused == 0
    values = sorted(obs.value for obs in result.confirmations[0].observations)
    assert values == [5820.0, 6000.0]


def test_two_different_readings_on_one_page_are_refused():
    # Two chain-level readings of one axis pair disagree on the same page: the
    # adapter must refuse rather than pick one.
    db = _DB(
        [
            (P1, _subject(P1, "A9", "A10", 5820.0)),
            (P2, _subject(P2, "A9", "A10", 5820.0)),
            (P2, _subject(P2, "A9", "A10", 5830.0)),
        ]
    )
    result = gsc.find_grid_subject_correspondences(
        db, RUN, projection=_projection()
    )
    assert result.pairs_admitted == 0
    assert result.pairs_refused == 1
    assert result.refusal_counts == {
        gsc.REFUSAL_VALUE_CONFLICT: 1,
    }
    assert result.confirmations == ()
    assert gsc.grid_subject_engineering_gap(result.to_report()) is not None


def test_duplicate_chain_readings_with_same_value_are_collapsed():
    db = _DB(
        [
            (P1, _subject(P1, "A9", "A10", 5820.0)),
            (P1, _subject(P1, "A9", "A10", 5820.0)),
            (P2, _subject(P2, "A9", "A10", 5820.0)),
        ]
    )
    result = gsc.find_grid_subject_correspondences(
        db, RUN, projection=_projection()
    )
    assert result.pairs_admitted == 1
    assert result.pairs_refused == 0
    assert len(result.confirmations) == 1


def test_non_confirmed_correspondence_admits_nothing():
    db = _DB(
        [
            (P1, _subject(P1, "A9", "A10", 5820.0)),
            (P2, _subject(P2, "A9", "A10", 5820.0)),
        ]
    )
    result = gsc.find_grid_subject_correspondences(
        db,
        RUN,
        projection=_projection("CORRESPONDENCE_CANDIDATE_REQUIRES_REVIEW"),
    )
    assert result.status == gsc.GRID_SUBJECT_STATUS_NOT_APPLICABLE
    assert result.confirmations == ()
    assert gsc.grid_subject_engineering_gap(result.to_report()) is None


def test_axis_pair_outside_the_shared_interval_is_not_admitted():
    db = _DB(
        [
            (P1, _subject(P1, "A9", "A10", 5820.0)),
            (P1, _subject(P1, "Z1", "Z2", 1000.0)),
            (P2, _subject(P2, "A9", "A10", 5820.0)),
            (P2, _subject(P2, "Z1", "Z2", 1000.0)),
        ]
    )
    result = gsc.find_grid_subject_correspondences(
        db, RUN, projection=_projection()
    )
    assert result.pairs_admitted == 1
    assert {item.axis_pair for item in result.confirmations} == {("A10", "A9")}


def test_non_millimetre_or_non_native_values_are_refused():
    for kwargs, reason in (
        ({"unit": "m"}, gsc.REFUSAL_UNIT),
        ({"native_value": False}, gsc.REFUSAL_NATIVE_VALUE),
        ({"scale_agreement": False}, gsc.REFUSAL_SCALE),
    ):
        db = _DB(
            [
                (P1, _subject(P1, "A9", "A10", 5820.0)),
                (P2, _subject(P2, "A9", "A10", 5820.0, **kwargs)),
            ]
        )
        result = gsc.find_grid_subject_correspondences(
            db, RUN, projection=_projection()
        )
        assert result.pairs_admitted == 0, kwargs
        assert result.pairs_refused == 1, kwargs
        assert result.refusal_counts == {reason: 1}, kwargs


def test_no_admitted_subjects_is_neutral_and_does_not_build_correspondence():
    db = _DB([], identifiers={})
    result = gsc.find_grid_subject_correspondences(db, RUN)
    assert result.status == gsc.GRID_SUBJECT_STATUS_NOT_APPLICABLE
    assert result.reason == "no_admitted_grid_axis_span_subjects"
    assert gsc.grid_subject_engineering_gap(result.to_report()) is None


def test_engineering_gap_is_truthful():
    assert gsc.grid_subject_engineering_gap({}) is None
    assert (
        gsc.grid_subject_engineering_gap(
            {"grid_correspondence_status": "not_applicable"}
        )
        is None
    )
    assert (
        gsc.grid_subject_engineering_gap(
            {"grid_correspondence_status": "failed"}
        )
        == "grid_correspondence_failed"
    )
    assert (
        gsc.grid_subject_engineering_gap(
            {
                "grid_correspondence_status": "completed",
                "grid_correspondence_pairs_refused": 1,
            }
        )
        == "grid_correspondence_candidate_refused"
    )


# ---------------------------------------------------------------------------
# Real-database integration (opt-in): production full comparison path.
# ---------------------------------------------------------------------------

_REAL_DB = os.environ.get("BIM_CR1_REAL_DB")


@pytest.mark.skipif(
    not _REAL_DB or not Path(_REAL_DB).is_file(),
    reason="set BIM_CR1_REAL_DB to a preserved 44-sheet database",
)
def test_real_44_sheet_grid_correspondence_through_production_comparison(tmp_path):
    source = Path(_REAL_DB)
    work = tmp_path / "cr1-real"
    work.mkdir()
    db_path = work / "bim_review.sqlite3"
    shutil.copy2(source, db_path)
    db = Database(str(db_path))
    try:
        run_id = db.conn.execute("SELECT run_id FROM runs LIMIT 1").fetchone()[0]
        from bim_engine.config import Config

        cfg = Config(data_dir=str(work), source_root=str(work))
        cfg.native_dimension_comparison_enabled = True
        report = run_native_dimension_comparison(db, run_id, config=cfg)
        data = report.to_dict()
        assert data["status"] == "completed"
        assert data["version"] == NATIVE_DIMENSION_COMPARISON_VERSION
        assert data["grid_correspondence_status"] == "completed"
        assert data["grid_correspondence_systems_confirmed"] == 2
        assert data["grid_correspondence_pairs_admitted"] == 5
        assert data["grid_correspondence_equal_comparisons"] == 5
        assert data["grid_correspondence_different_comparisons"] == 0
        assert data["grid_correspondence_pairs_refused"] == 0
        assert grid_correspondence_engineering_gap(data) is None
        rows = db.conn.execute(
            "SELECT deterministic_json, visual_run_id FROM visual_comparisons"
        ).fetchall()
        grid_rows = []
        for raw, visual_run_id in rows:
            payload = json.loads(raw or "{}")
            if payload.get("comparison_pipeline") != "v1_grid_correspondence":
                continue
            if visual_run_id != data.get("visual_run_id"):
                continue
            grid_rows.append(payload)
        assert len(grid_rows) == 5
        for payload in grid_rows:
            assert payload["scope"] == "cross_page_grid_system"
            assert (
                payload["correspondence_basis"]
                == "confirmed_cross_page_grid_system+value_independent_axis_pair"
            )
            grid = payload["grid_correspondence"]
            assert grid["attribution_consistent"] is True
            assert grid["value_independent_identity"] is True
            assert grid["physical_instance_identity"] is False
            assert grid["source"]["value"] == grid["target"]["value"]
    finally:
        db.close()

# ---------------------------------------------------------------------------
# CR13: first-pass execution-order regression.
# ---------------------------------------------------------------------------


def test_merge_independent_shared_section_adds_confirming_basis():
    """The graph-derived relationship is merged without inventing values."""

    pair = frozenset((P1, P2))
    relationships: dict[frozenset[str], dict] = {}
    merged = gsc._merge_independent_shared_section(
        relationships,
        {
            pair: {
                "edge_basis": "shared_section_reference_context",
                "shared_target_page_uids": ["target-page"],
                "shared_target_identifiers": ["SNID-1"],
                "project": "77031",
                "discipline": "BURDARVIRKI",
            }
        },
    )
    record = merged[pair]
    assert "shared_section_reference_context" in record["bases"]
    assert record["shared_target_page_uids"] == ["target-page"]
    assert record["shared_target_identifiers"] == ["SNID-1"]
    assert record["project_values"] == ["77031"]
    assert record["discipline_values"] == ["BURDARVIRKI"]


@pytest.mark.skipif(
    not _REAL_DB or not Path(_REAL_DB).is_file(),
    reason="set BIM_CR1_REAL_DB to a preserved 44-sheet database",
)
def test_real_44_sheet_first_pass_admits_grid_without_prior_comparison_rows(tmp_path):
    """A fresh full-review comparison must not depend on an earlier pass.

    Reproduces the CR13 execution-order defect: with no persisted comparison
    rows, the grid pass previously saw no confirming shared-section relationship
    and admitted nothing. The current pass derives that relationship from the
    admitted annotation subjects and graph, so the first pass matches the
    accepted CR1 baseline (2 systems, 5 grid comparisons).
    """

    source = Path(_REAL_DB)
    work = tmp_path / "cr13-first-pass"
    work.mkdir()
    db_path = work / "bim_review.sqlite3"
    shutil.copy2(source, db_path)
    db = Database(str(db_path))
    try:
        run_id = db.conn.execute("SELECT run_id FROM runs LIMIT 1").fetchone()[0]
        # Simulate a first comparison pass: no comparison or comparison-finding
        # rows may influence the grid correspondence input.
        db.conn.execute("DELETE FROM visual_comparisons")
        db.conn.execute("DELETE FROM visual_findings")
        db.conn.commit()
        from bim_engine.config import Config

        cfg = Config(data_dir=str(work), source_root=str(work))
        cfg.native_dimension_comparison_enabled = True
        report = run_native_dimension_comparison(db, run_id, config=cfg)
        data = report.to_dict()
        assert data["status"] == "completed"
        assert data["grid_correspondence_status"] == "completed"
        assert data["grid_correspondence_systems_confirmed"] == 2
        assert data["grid_correspondence_page_pairs_confirmed"] == 2
        assert data["grid_correspondence_pairs_admitted"] == 5
        assert data["grid_correspondence_equal_comparisons"] == 5
        assert data["grid_correspondence_pairs_refused"] == 0
        # 13 type-level + 5 grid, exactly the accepted CR1/CR2 baseline.
        assert int(data["comparisons_inserted"]) == 18
    finally:
        db.close()
