"""Native element-class specification comparison (concrete cover).

The real SLN21 structural sheets print explicit concrete-cover declarations such
as ``Undirstöður: 40 mm`` and ``Veggir að utanverðu: 40 mm``. This module proves
the deterministic rules:

* the printed element-class label and the explicit millimetre unit provide a
  defensible element/property identity without inventing a nearby element;
* only the whitelisted cover declarations are admitted — rebar designations,
  section/detail numbers, frame ticks, arbitrary measurements and prose notes are
  never cover evidence;
* equal values across related drawings are completed comparisons, not findings;
* a genuine value difference is a supported candidate;
* unrelated, one-sided, malformed and contradictory declarations are refused or
  preserved as explicitly incomparable readings with a real reason.
"""

from __future__ import annotations

from bim_engine import skill_dimension
from bim_engine import report_pdf
from bim_engine.config import Config
from bim_engine.constants import (
    CSTATE_COMPARABLE_DIFFERENT,
    CSTATE_COMPARABLE_EQUAL,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DIM_BASIS_NATIVE_SPECIFICATION,
    DIM_DIRECTION_NOT_APPLICABLE,
    SKILL_DIMENSION_CONSISTENCY,
    VALID_OK,
    VALID_QUARANTINED,
)
from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestrator import build_evidence_snapshot, run_from_plan
from bim_engine.review_contract import build_review_contract
from bim_engine.specialist_planning import build_skill_contexts, plan_specialist_work
from bim_engine.v2_qualification import _v1_contexts
from bim_engine.storage import Database
from bim_engine.v2_comparison import (
    comparison_records_from_execution,
    persist_dimension_comparisons,
)
from bim_engine.v2_engineering_policy import native_corroboration_for_basis
from bim_engine.visual_controller import VisualController
from tests._seed import seed_run, span

W, H = 2384.0, 1684.0


def _cover(text: str, x: float = 1794.0, y: float = 195.0, *, line: int = 0) -> dict:
    return span(text, x, y, x + 210, y + 12, 7.0, block_no=3, line_no=line, span_no=0)


def _heading(x: float = 1794.0, y: float = 170.0, *, line: int = 0) -> dict:
    return span(
        "Steypuhulur:", x, y, x + 110, y + 12, 9.0,
        block_no=1, line_no=line, span_no=0,
    )


class _Graph:
    """Minimal relationship graph with the production projection surface."""

    def __init__(self, pairs):
        self._pairs = tuple(sorted(tuple(sorted(p)) for p in pairs))
        self.relationships = tuple(
            type("R", (), {"source_page_uid": a, "target_page_uid": b})()
            for a, b in self._pairs
        )

    def candidate_pairs(self):
        return self._pairs

    def resolved_page_pairs(self):
        return frozenset(frozenset(p) for p in self._pairs)


def _seed(tmp_path, *, a_spans, b_spans, related=True):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "a.pdf", "width": W, "height": H, "spans": a_spans},
        {"rel_path": "b.pdf", "width": W, "height": H, "spans": b_spans},
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-cover")
    pair = tuple(mapping.values())
    return db, run_id, mapping, _Graph([pair] if related else [])


def _extract(db, run_id, mapping):
    out = []
    for rel, puid in mapping.items():
        out.extend(
            skill_dimension.extract_native_dimensions(
                db, run_id, puid, rel.rsplit(".pdf", 1)[0]
            )
        )
    return out


def _execute(db, run_id, graph):
    collection = build_collection_model(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=collection, graph=graph)
    snapshot = build_evidence_snapshot(
        db, run_id, collection=collection, graph=graph
    )
    execution = run_from_plan(
        db, plan, collection=collection, graph=graph, snapshot=snapshot,
        max_workers=1,
    )
    return collection, plan, execution


def test_cover_declaration_is_element_bound_with_explicit_unit(tmp_path):
    db, run_id, mapping, _ = _seed(
        tmp_path,
        a_spans=[
            _heading(),
            _cover("Undirstöður:                     40 mm", line=0),
            _cover("Veggir að utanverðu:       40 mm", y=222.0, line=1),
            _cover("Veggir að innanverðu:     30 mm", y=232.0, line=2),
            _cover("Súlur:                               40 mm", y=241.0, line=3),
        ],
        b_spans=[],
    )
    obs = [
        o
        for o in skill_dimension.extract_native_dimensions(
            db, run_id, mapping["a.pdf"], "a"
        )
        if o.property_name == "concrete_cover"
    ]
    assert len(obs) == 4
    assert {o.element_identifier for o in obs} == {
        "Undirstöður",
        "Veggir að utanverðu",
        "Veggir að innanverðu",
        "Súlur",
    }
    assert all(o.unit == "mm" for o in obs)
    assert all(o.family == "length" for o in obs)
    assert all(o.basis == DIM_BASIS_NATIVE_SPECIFICATION for o in obs)
    assert all(o.direction == DIM_DIRECTION_NOT_APPLICABLE for o in obs)
    assert all(o.validation_status == VALID_OK and o.comparable() for o in obs)
    assert all(o.source_identifier == "a" for o in obs)
    assert all(o.pdf_x and o.pdf_y for o in obs)
    assert {o.element_identifier: o.value for o in obs}["Undirstöður"] == 40.0
    assert {o.element_identifier: o.value for o in obs}["Veggir að innanverðu"] == 30.0
    assert all("explicit mm" in o.evidence_text for o in obs)


def test_arbitrary_numbers_and_non_cover_notes_are_never_cover_evidence(tmp_path):
    db, run_id, mapping, _ = _seed(
        tmp_path,
        a_spans=[
            _heading(500.0, 170.0),
            _cover("Undirstöður: 40 mm", 700.0, 240.0, line=0),
            _cover("Undirstöður:                     40 mm", 700.0, 260.0, line=1),
            _cover("Undirstöður: 140 mm", 500.0, 280.0, line=2),
            _cover("Veggir að utanverðu: 40", 500.0, 300.0, line=3),
            _cover("9600", 500.0, 300.0, line=4),
            _cover("350", 500.0, 320.0, line=5),
            # These two are layer thicknesses, not concrete cover, even when
            # printed in the colon form inside the note block.
            _cover("Slitplata að ofan: 60 mm", 500.0, 330.0, line=6),
            _cover("Ásteypulag á stálplötur: 30 mm", 500.0, 338.0, line=7),
            _cover("K16c150 - P0000", 500.0, 340.0, line=8),
            _cover("2K16", 500.0, 360.0, line=9),
            _cover("1 SNIÐ 1:20", 500.0, 380.0, line=10),
            _cover("A", 500.0, 400.0, line=11),
            _cover("Saga skal 25 mm djúpar þenslufúgur í botnplötur", 500.0, 420.0, line=12),
            _cover("Þvermál borhola: 40 mm", 500.0, 440.0, line=13),
            _cover("Undirstöður: 40 mm", 0.8 * W, 0.8 * H, line=14),
            # A colon-less cover line outside the note block is not admitted.
            _cover("Berandi plötur inni           30 mm", 500.0, 540.0, line=15),
        ],
        b_spans=[
            _heading(900.0, 880.0),
            _cover("Undirstöður: 40 mm", 900.0, 900.0, line=0),
        ],
    )
    obs = [
        o
        for o in skill_dimension.extract_native_dimensions(
            db, run_id, mapping["a.pdf"], "a"
        )
        if o.property_name == "concrete_cover"
    ]
    # Only the two in-drawing, whitelisted declarations are preserved; the
    # repeated identical declaration is deduplicated. The out-of-range and
    # unit-less declarations are preserved as explicitly incomparable readings.
    by_label = {}
    for o in obs:
        by_label.setdefault(o.element_identifier, []).append(o)
    assert set(by_label) == {"Undirstöður", "Veggir að utanverðu"}
    # A page that declares both 40 mm and 140 mm for the same element class is
    # undecidable: every declaration for that label is quarantined (fail closed).
    assert len(by_label["Undirstöður"]) == 2
    assert all(
        o.validation_status == VALID_QUARANTINED for o in by_label["Undirstöður"]
    )
    reasons = " ".join(o.validation_note or "" for o in by_label["Undirstöður"])
    assert "outside the defensible" in reasons
    assert not any(o.comparable() for o in by_label["Undirstöður"])
    unitless = by_label["Veggir að utanverðu"][0]
    assert unitless.validation_status == VALID_QUARANTINED
    assert "explicit millimetre unit" in (unitless.validation_note or "")
    # A clean page is still admitted.
    clean = [
        o
        for o in skill_dimension.extract_native_dimensions(
            db, run_id, mapping["b.pdf"], "b"
        )
        if o.property_name == "concrete_cover"
    ]
    assert len(clean) == 1
    assert clean[0].validation_status == VALID_OK
    assert clean[0].value == 40.0 and clean[0].comparable()
    # No arbitrary token was reinterpreted as a specification note.
    assert all(o.raw_value not in ("9600", "350", "2K16", "A") for o in obs)
    # A colon-less label/value line is not guessed into a cover declaration,
    # even when the label is whitelisted.
    assert not [
        o for o in obs
        if (o.raw_value or "").startswith(("Slitplata", "Ásteypulag", "Berandi"))
    ]
    # The title-block declaration is not read.
    assert not [o for o in obs if o.pdf_x and o.pdf_x > 0.7 * W and o.pdf_y > 0.7 * H]


def test_conflicting_declarations_on_one_page_are_quarantined(tmp_path):
    db, run_id, mapping, _ = _seed(
        tmp_path,
        a_spans=[
            _heading(500.0, 170.0),
            _cover("Undirstöður: 40 mm", 500.0, 300.0, line=0),
            _cover("Undirstöður: 45 mm", 500.0, 320.0, line=1),
        ],
        b_spans=[],
    )
    obs = [
        o
        for o in skill_dimension.extract_native_dimensions(
            db, run_id, mapping["a.pdf"], "a"
        )
        if o.property_name == "concrete_cover"
    ]
    assert len(obs) == 2
    assert all(o.validation_status == VALID_QUARANTINED for o in obs)
    assert all("conflicting cover declarations" in (o.validation_note or "") for o in obs)
    assert not any(o.comparable() for o in obs)


def test_cover_comparison_equal_conflict_and_persistence(tmp_path):
    db, run_id, mapping, graph = _seed(
        tmp_path,
        a_spans=[
            _heading(500.0, 170.0),
            _cover("Undirstöður: 40 mm", 500.0, 300.0, line=0),
            _cover("Veggir að utanverðu: 40 mm", 500.0, 320.0, line=1),
        ],
        b_spans=[
            _heading(900.0, 880.0),
            _cover("Undirstöður: 40 mm", 900.0, 900.0, line=0),
            _cover("Veggir að utanverðu: 45 mm", 900.0, 920.0, line=1),
        ],
    )
    collection, plan, execution = _execute(db, run_id, graph)
    records = comparison_records_from_execution(execution)
    outcomes = {(r["element_identifier"], r["outcome"]) for r in records}
    assert ("Undirstöður", DCMP_EQUAL) in outcomes
    assert ("Veggir að utanverðu", DCMP_DIFFERENT) in outcomes
    equal = [r for r in records if r["element_identifier"] == "Undirstöður"]
    assert equal and all(r["comparison_state"] == CSTATE_COMPARABLE_EQUAL for r in equal)
    assert all(r["source"]["basis"] == DIM_BASIS_NATIVE_SPECIFICATION for r in equal)
    assert all(r["target"]["basis"] == DIM_BASIS_NATIVE_SPECIFICATION for r in equal)
    # The located scalar-specification provenance survives the canonical
    # projection; it is never re-described as an axis span.
    assert "concrete cover" in equal[0]["source"]["evidence_text"]
    assert "between axes" not in equal[0]["source"]["evidence_text"]
    assert "between axes" not in equal[0]["target"]["evidence_text"]
    conflict = [r for r in records if r["element_identifier"] == "Veggir að utanverðu"]
    assert conflict and all(
        r["comparison_state"] == CSTATE_COMPARABLE_DIFFERENT for r in conflict
    )
    assert conflict[0]["delta"] == 5.0
    assert {conflict[0]["source_page_uid"], conflict[0]["target_page_uid"]} == {
        mapping["a.pdf"], mapping["b.pdf"]
    }
    # A specification conflict is described as a specification, never as a
    # measured axis/size dimension line.
    candidate = execution.synthesis.candidates[0].payload
    assert "skilgreiningin" in candidate["detail_is"]
    assert "mælist" not in candidate["detail_is"]
    assert "ása-" not in candidate["reviewer_action_is"]
    # Both sides are native text: the new basis is native corroboration.
    assert native_corroboration_for_basis(DIM_BASIS_NATIVE_SPECIFICATION) is True

    persisted = persist_dimension_comparisons(db, run_id, execution)
    assert persisted["inserted"] == len(records)
    assert persisted["summary"]["by_state"][CSTATE_COMPARABLE_EQUAL] >= 1
    assert persisted["summary"]["by_state"][CSTATE_COMPARABLE_DIFFERENT] == 1
    replay = persist_dimension_comparisons(db, run_id, execution)
    assert replay["inserted"] == 0
    assert replay["deduplicated"] == len(records)
    contract = build_review_contract(db, run_id)
    assert contract["counts"]["comparisons"] == len(records)
    assert contract["comparisons"]["by_state"]["comparable_equal"] >= 1
    assert contract["comparisons"]["by_state"]["comparable_different"] == 1


def test_unrelated_cover_readings_are_refused_not_compared(tmp_path):
    db, run_id, mapping, _ = _seed(
        tmp_path,
        a_spans=[
            _heading(500.0, 170.0),
            _cover("Undirstöður: 40 mm", 500.0, 300.0, line=0),
        ],
        b_spans=[
            _heading(900.0, 880.0),
            _cover("Undirstöður: 40 mm", 900.0, 900.0, line=0),
        ],
        related=False,
    )
    obs = _extract(db, run_id, mapping)
    analysis = skill_dimension.compare_dimension_pairs(
        obs, connected_pairs=frozenset()
    )
    assert not analysis.equal_pairs
    assert len(analysis.refused_unrelated) == 1
    assert analysis.refused_unrelated[0][0].element_identifier == "Undirstöður"


def test_one_sided_cover_reading_is_unpaired(tmp_path):
    db, run_id, mapping, _ = _seed(
        tmp_path,
        a_spans=[
            _heading(500.0, 170.0),
            _cover("Undirstöður: 40 mm", 500.0, 300.0, line=0),
        ],
        b_spans=[],
        related=True,
    )
    obs = _extract(db, run_id, mapping)
    analysis = skill_dimension.compare_dimension_pairs(
        obs, connected_pairs=frozenset({frozenset(mapping.values())})
    )
    assert not analysis.equal_pairs and not analysis.conflicts
    assert [o.element_identifier for o in analysis.unpaired] == ["Undirstöður"]


def test_cover_only_page_is_not_reported_as_an_axis_grid(tmp_path):
    db, run_id, mapping, graph = _seed(
        tmp_path,
        a_spans=[
            _heading(500.0, 170.0),
            _cover("Undirstöður: 40 mm", 500.0, 300.0, line=0),
        ],
        b_spans=[],
        related=False,
    )
    collection = build_collection_model(db, run_id)
    contexts = build_skill_contexts(collection, graph=graph)
    ctx = next(c for c in contexts if c.page_uid == mapping["a.pdf"])
    assert ctx.comparable_dimension_count == 1
    assert ctx.has_axis_grid is False
    v1_ctx = next(c for c in _v1_contexts(collection, graph) if c.page_uid == mapping["a.pdf"])
    assert v1_ctx.has_axis_grid is False


def test_cover_label_without_steypuhulur_heading_is_not_admitted(tmp_path):
    db, run_id, mapping, _ = _seed(
        tmp_path,
        a_spans=[_cover("Undirstöður: 40 mm", 500.0, 300.0, line=0)],
        b_spans=[],
    )
    obs = [
        o
        for o in skill_dimension.extract_native_dimensions(
            db, run_id, mapping["a.pdf"], "a"
        )
        if o.property_name == "concrete_cover"
    ]
    assert not obs


def test_cover_heading_in_far_right_metadata_column_is_not_admitted(tmp_path):
    db, run_id, mapping, _ = _seed(
        tmp_path,
        a_spans=[
            _heading(0.85 * W, 300.0),
            _cover("Undirstöður: 40 mm", 0.85 * W, 320.0, line=0),
        ],
        b_spans=[],
    )
    obs = [
        o
        for o in skill_dimension.extract_native_dimensions(
            db, run_id, mapping["a.pdf"], "a"
        )
        if o.property_name == "concrete_cover"
    ]
    assert not obs


def test_cover_block_does_not_consume_unrelated_left_readings(tmp_path):
    db, run_id, mapping, _ = _seed(
        tmp_path,
        a_spans=[
            _heading(1777.0, 167.0),
            _cover("Undirstöður:                     40 mm", 1777.0, 176.0, line=0),
            _cover("200", 1732.0, 278.0, line=1),
            _cover("+35.10", 1629.0, 331.0, line=2),
        ],
        b_spans=[],
    )
    obs = skill_dimension.extract_native_dimensions(
        db, run_id, mapping["a.pdf"], "a"
    )
    cover = [o for o in obs if o.property_name == "concrete_cover"]
    assert len(cover) == 1 and cover[0].value == 40.0
    # The left-hand measurement and untagged level are outside the note column;
    # they remain honest, non-comparable readings instead of being consumed.
    assert any((o.raw_value or "").strip() == "200" for o in obs)
    assert any((o.raw_value or "").strip() == "+35.10" for o in obs)


def test_cover_declaration_in_metadata_column_is_not_admitted(tmp_path):
    db, run_id, mapping, _ = _seed(
        tmp_path,
        a_spans=[
            _heading(1814.0, 173.0),
            _cover("Undirstöður: 40 mm", 2044.0, 262.0, line=0),
        ],
        b_spans=[],
    )
    obs = [
        o
        for o in skill_dimension.extract_native_dimensions(
            db, run_id, mapping["a.pdf"], "a"
        )
        if o.property_name == "concrete_cover"
    ]
    assert not obs


def test_colonless_berandi_inside_cover_block_is_admitted(tmp_path):
    db, run_id, mapping, _ = _seed(
        tmp_path,
        a_spans=[
            _heading(500.0, 170.0),
            _cover("Berandi plötur inni           30 mm", 500.0, 300.0, line=0),
        ],
        b_spans=[],
    )
    obs = [
        o
        for o in skill_dimension.extract_native_dimensions(
            db, run_id, mapping["a.pdf"], "a"
        )
        if o.property_name == "concrete_cover"
    ]
    assert len(obs) == 1
    assert obs[0].element_identifier == "Berandi plötur inni"
    assert obs[0].value == 30.0 and obs[0].unit == "mm"
    assert obs[0].validation_status == VALID_OK and obs[0].comparable()


def test_malformed_cover_declaration_is_quarantined_with_reason(tmp_path):
    db, run_id, mapping, _ = _seed(
        tmp_path,
        a_spans=[
            _heading(500.0, 170.0),
            _cover("Undirstöður: 40 mm.", 500.0, 300.0, line=0),
        ],
        b_spans=[],
    )
    obs = [
        o
        for o in skill_dimension.extract_native_dimensions(
            db, run_id, mapping["a.pdf"], "a"
        )
        if o.property_name == "concrete_cover"
    ]
    assert len(obs) == 1
    assert obs[0].validation_status == VALID_QUARANTINED
    assert "not a single numeric value" in (obs[0].validation_note or "")
    assert not obs[0].comparable()


def test_split_cover_value_is_consumed_not_re_read(tmp_path):
    db, run_id, mapping, _ = _seed(
        tmp_path,
        a_spans=[
            _heading(500.0, 170.0),
            span("Undirstöður:", 500.0, 300.0, 620.0, 312.0, 7.0,
                 block_no=3, line_no=0),
            span("40 mm", 500.0, 320.0, 550.0, 332.0, 7.0,
                 block_no=3, line_no=1),
            span("A", 500.0, 600.0, 508.0, 614.0, 13.0,
                 block_no=1, line_no=0),
            span("B", 900.0, 600.0, 908.0, 614.0, 13.0,
                 block_no=1, line_no=1),
        ],
        b_spans=[],
    )
    obs = skill_dimension.extract_native_dimensions(
        db, run_id, mapping["a.pdf"], "a"
    )
    assert not [o for o in obs if o.property_name == "concrete_cover"]
    # The split value is inside the cover block and is consumed; it never
    # becomes a standalone measurement or a fabricated grid span.
    assert not [o for o in obs if (o.raw_value or "").strip() == "40 mm"]
    assert not [o for o in obs if (o.element_identifier or "").startswith("GRID")]


def test_report_shows_element_and_scalar_property_without_axis_language():
    item = {
        "element_identifier": "Undirstöður",
        "property_name": "concrete_cover",
        "direction": DIM_DIRECTION_NOT_APPLICABLE,
        "comparison_state": "comparable_equal",
        "outcome": DCMP_EQUAL,
        "evidence_authority": "verified_native",
        "source_evidence": {
            "element_identifier": "Undirstöður",
            "property_name": "concrete_cover",
            "basis": DIM_BASIS_NATIVE_SPECIFICATION,
        },
        "target_evidence": {
            "element_identifier": "Undirstöður",
            "property_name": "concrete_cover",
            "basis": DIM_BASIS_NATIVE_SPECIFICATION,
        },
        "source_value_raw": "Undirstöður: 40 mm",
        "target_value_raw": "Undirstöður: 40 mm",
        "reason": "deterministic comparison",
    }
    pairs = dict(report_pdf._cmp_detail_pairs(item))
    assert pairs["Eining / þáttur"] == "Undirstöður / Steypuhula"
    assert "not_applicable" not in pairs["Eining / þáttur"]
    assert "concrete_cover" not in pairs["Eining / þáttur"]
    assert "between axes" not in pairs["Eining / þáttur"]


def test_section_marker_numerals_never_become_grid_axes(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {
            "rel_path": "detail.pdf", "width": W, "height": H,
            "spans": [
                span("1", 200.0, 300.0, 208.0, 314.0, 13.0, block_no=1, line_no=0),
                span("-", 202.0, 318.0, 208.0, 322.0, 9.0, block_no=1, line_no=1),
                span("4", 200.0, 700.0, 208.0, 714.0, 13.0, block_no=1, line_no=2),
                span("-", 202.0, 718.0, 208.0, 722.0, 9.0, block_no=1, line_no=3),
                span("7", 200.0, 1100.0, 208.0, 1114.0, 13.0, block_no=1, line_no=4),
                span("-", 202.0, 1118.0, 208.0, 1122.0, 9.0, block_no=1, line_no=5),
                span("150", 500.0, 400.0, 522.0, 412.0, 9.0, block_no=2, line_no=0),
            ],
        },
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-marker-guard")
    obs = skill_dimension.extract_native_dimensions(
        db, run_id, mapping["detail.pdf"], "detail"
    )
    assert not [o for o in obs if (o.element_identifier or "").startswith("GRID")]
    assert any(o.raw_value == "150" and o.element_identifier is None for o in obs)


def test_non_collinear_numerals_do_not_form_a_grid_axis(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {
            "rel_path": "detail.pdf", "width": W, "height": H,
            "spans": [
                span("1", 200.0, 300.0, 208.0, 314.0, 13.0, block_no=1, line_no=0),
                span("4", 280.0, 700.0, 288.0, 714.0, 13.0, block_no=1, line_no=1),
                span("150", 500.0, 400.0, 522.0, 412.0, 9.0, block_no=2, line_no=0),
            ],
        },
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-noncollinear")
    obs = skill_dimension.extract_native_dimensions(
        db, run_id, mapping["detail.pdf"], "detail"
    )
    assert not [o for o in obs if (o.element_identifier or "").startswith("GRID")]


def test_near_collinear_genuine_axes_still_bind(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {
            "rel_path": "plan.pdf", "width": W, "height": H,
            "spans": [
                span("1", 200.0, 300.0, 208.0, 314.0, 13.0, block_no=1, line_no=0),
                span("4", 240.0, 700.0, 248.0, 714.0, 13.0, block_no=1, line_no=1),
                span("150", 500.0, 400.0, 522.0, 412.0, 9.0, block_no=2, line_no=0),
            ],
        },
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-near-collinear")
    obs = skill_dimension.extract_native_dimensions(
        db, run_id, mapping["plan.pdf"], "plan"
    )
    grid = [o for o in obs if o.raw_value == "150"]
    assert grid and grid[0].element_identifier == "GRID 1-4"


def test_section_number_beside_a_drawing_reference_is_not_an_axis(tmp_path):
    db = Database(tmp_path / "data2" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {
            "rel_path": "detail.pdf", "width": W, "height": H,
            "spans": [
                span("5", 150.6, 116.4, 158.0, 130.0, 13.2, block_no=1, line_no=0),
                span("99999-XX-999-00000-1-ZZ-017", 120.2, 61.0, 330.0, 71.0, 9.4,
                     block_no=1, line_no=1),
                span("6", 130.7, 203.0, 138.0, 217.0, 13.2, block_no=1, line_no=2),
                span("99999-XX-999-00000-1-ZZ-017", 76.4, 209.3, 286.0, 219.0, 9.4,
                     block_no=1, line_no=3),
                span("900", 700.0, 160.0, 722.0, 172.0, 9.0, block_no=2, line_no=0),
            ],
        },
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-ref-marker")
    obs = skill_dimension.extract_native_dimensions(
        db, run_id, mapping["detail.pdf"], "detail"
    )
    assert not [o for o in obs if (o.element_identifier or "").startswith("GRID")]
    assert any(o.raw_value == "900" and o.element_identifier is None for o in obs)


def test_genuine_collinear_axes_still_bind(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {
            "rel_path": "plan.pdf", "width": W, "height": H,
            "spans": [
                span("A", 300.0, 100.0, 308.0, 114.0, 13.0, block_no=0, line_no=0),
                span("B", 900.0, 100.0, 908.0, 114.0, 13.0, block_no=0, line_no=1),
                span("1", 100.0, 400.0, 108.0, 414.0, 13.0, block_no=0, line_no=2),
                span("2", 100.0, 900.0, 108.0, 914.0, 13.0, block_no=0, line_no=3),
                span("7200", 500.0, 700.0, 540.0, 714.0, 9.0, block_no=3, line_no=0),
            ],
        },
    ]
    run_id, mapping = seed_run(db, pages, run_id="run-axis-positive")
    obs = skill_dimension.extract_native_dimensions(
        db, run_id, mapping["plan.pdf"], "plan"
    )
    grid = [o for o in obs if o.raw_value == "7200"]
    assert grid and grid[0].element_identifier == "GRID A-B"


def test_cover_note_does_not_suppress_unresolved_dimension_question(tmp_path):
    """A cover declaration is a specification note, not a resolution of the
    page's ordinary dimension annotations."""
    db, run_id, mapping, graph = _seed(
        tmp_path,
        a_spans=[
            _heading(),
            _cover("Undirst\u00f6\u00f0ur:                     40 mm", line=0),
            span("1200", 500.0, 500.0, 540.0, 514.0, 9.0, block_no=3, line_no=1),
        ],
        b_spans=[],
        related=False,
    )
    collection = build_collection_model(db, run_id)
    drawing = collection.drawing(mapping["a.pdf"])
    assert drawing is not None
    # The cover reading is comparable for its own family ...
    assert any(
        d.property_name == "concrete_cover" and d.comparable
        for d in drawing.dimensions
    )
    # ... but it does not resolve the page's ordinary dimension annotations.
    assert drawing.comparable_annotation_dimensions() == ()

    plan = plan_specialist_work(db, run_id, collection=collection, graph=graph)
    questions = [
        q for q in plan.questions
        if q["origin"] == "dimensions_not_comparable"
        and q["page_uid"] == mapping["a.pdf"]
    ]
    assert len(questions) == 1
    coverage = next(
        c for c in plan.coverage
        if c.scope_kind == "page" and c.scope_key == mapping["a.pdf"]
    )
    assert coverage.completeness != "complete"
    db.close()


def test_cover_note_does_not_remove_page_from_v1_model_fallback(tmp_path):
    """V1 fallback reads genuinely unreadable dimensions; a cover note must not
    make the page look resolved to the V1 router."""
    db, run_id, mapping, _ = _seed(
        tmp_path,
        a_spans=[
            _heading(),
            _cover("Undirst\u00f6\u00f0ur:                     40 mm", line=0),
            span("1200", 500.0, 500.0, 540.0, 514.0, 9.0, block_no=3, line_no=1),
        ],
        b_spans=[],
        related=False,
    )
    controller = VisualController(db, Config(data_dir=tmp_path / "data"))
    assert mapping["a.pdf"] in controller._skill_model_fallback_pages(run_id)
    db.close()
