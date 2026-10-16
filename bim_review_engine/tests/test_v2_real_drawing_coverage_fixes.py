"""Regression tests for the first real five-drawing trial coverage fixes.

The first real-document review (project ``prj-18df1b1ef39605f8``) exposed three
concrete blockers. Each is pinned here with a *synthetic* drawing that drives the
production extract/index/model/plan path — no real client content is used and no
network call is made:

1. **Fabricated grid identities.** A dimension was bound to the ISO drawing-frame
   (sheet-ruler) zone ticks or to a section-marker numeral, producing a false
   ``GRID 3-2``/``GRID 1-4`` element identity. A sheet-ruler tick and a marker
   glyph are now never treated as structural grid axes.
2. **No visual escalation for unresolved dimensions.** ``dimensions_not_comparable``
   was classified native-only, so the whole run produced zero provider work. It is
   now a page-scoped *reading* question that can justify a grounded, bounded
   visual read.
3. **Silent projection truncation on large sheets.** A fixed per-page span cap
   truncated two dense A1 sheets. The canonical projection budget now scales with
   the sheet's own area (bounded, never below the configured bound).
"""

from __future__ import annotations

from bim_engine.drawing_model import build_collection_model
from bim_engine.native_evidence import (
    NATIVE_SPAN_BUDGET_MAX_MULTIPLIER,
    native_span_budget,
)
from bim_engine.skill_dimension import extract_native_dimensions
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.storage import Database
from bim_engine.v2_question_coverage import build_question_coverage_ledger

from tests._pdf_fixture import drawing_pdf, run_pdf_run
from tests._seed import seed_run, span

ID_A = "77031-TC-902-20000-1-00-A41"


# ---------------------------------------------------------------------------
# 3. Sheet-size-aware native projection budget
# ---------------------------------------------------------------------------


def test_native_span_budget_scales_with_area_and_is_capped():
    # A reference-area (A3 landscape) sheet keeps the configured budget exactly.
    assert native_span_budget(500, 1191.0, 842.0) == 500
    # A physically larger sheet gets a proportionally larger budget...
    large = native_span_budget(500, 2384.0, 1684.0)
    assert large is not None and 500 < large <= 500 * NATIVE_SPAN_BUDGET_MAX_MULTIPLIER
    # ...but never becomes unbounded, and never falls below the configured bound.
    assert native_span_budget(500, 100_000.0, 100_000.0) == 500 * NATIVE_SPAN_BUDGET_MAX_MULTIPLIER
    assert native_span_budget(500, 100.0, 100.0) == 500
    # No requested bound, or an unknown page size, is returned unchanged.
    assert native_span_budget(None, 2384.0, 1684.0) is None
    assert native_span_budget(500, 0.0, 0.0) == 500


def test_dense_large_sheet_is_not_truncated_but_a_small_sheet_is(tmp_path):
    dense = tuple((100.0 + i * 1.2, str(1000 + i)) for i in range(600))

    big_db, _cfg, big_run, big_map = run_pdf_run(
        tmp_path / "big",
        {"big.pdf": lambda p: drawing_pdf(
            p, number=ID_A, dimensions=dense, width=2384.0, height=1684.0,
        )},
    )
    big = build_collection_model(big_db, big_run)
    assert big.drawing(big_map["big.pdf"]).native_text_truncated is False

    # The same span count on the reference-area sheet still truncates: the bound
    # is proportional, not removed (a fixed cap is a genuine, preserved signal).
    small_db, _cfg2, small_run, small_map = run_pdf_run(
        tmp_path / "small",
        {"small.pdf": lambda p: drawing_pdf(p, number=ID_A, dimensions=dense)},
    )
    small = build_collection_model(small_db, small_run)
    assert small.drawing(small_map["small.pdf"]).native_text_truncated is True


# ---------------------------------------------------------------------------
# 1. Frame ruler ticks and section-marker glyphs are not grid axes
# ---------------------------------------------------------------------------


def test_drawing_frame_zone_ticks_are_not_treated_as_grid_axes(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        w, h = 1000.0, 1000.0
        # "A"/"B" sit inside the outer 4 % frame band (y0 < 40 pt): the sheet
        # ruler, not structural axes. "7200" is bracketed by them.
        frame = [
            span("A", 100, 10, 110, 30, 11.0, block_no=0, line_no=0),
            span("B", 300, 10, 310, 30, 11.0, block_no=0, line_no=1),
            span("7200", 190, 500, 230, 512, 12.0, block_no=0, line_no=2),
        ]
        run_id, mapping = seed_run(
            db, [{"rel_path": "f.pdf", "width": w, "height": h, "spans": frame}],
            run_id="run-frameband",
        )
        dims = extract_native_dimensions(db, run_id, mapping["f.pdf"], None)
        token = next(d for d in dims if d.raw_value == "7200")
        assert token.element_identifier is None  # no fabricated frame-span identity

        # Control: the same ruler glyphs just *outside* the band are genuine
        # in-drawing axes (the synthetic fixtures' own layout) and still bind.
        control = [
            span("A", 100, 120, 110, 140, 11.0, block_no=0, line_no=0),
            span("B", 300, 120, 310, 140, 11.0, block_no=0, line_no=1),
            span("7200", 190, 500, 230, 512, 12.0, block_no=0, line_no=2),
        ]
        run2, mapping2 = seed_run(
            db, [{"rel_path": "c.pdf", "width": w, "height": h, "spans": control}],
            run_id="run-control",
        )
        dims2 = extract_native_dimensions(db, run2, mapping2["c.pdf"], None)
        token2 = next(d for d in dims2 if d.raw_value == "7200")
        assert token2.element_identifier == "GRID A-B"


def test_section_marker_glyph_is_not_a_grid_axis(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        w, h = 1000.0, 1000.0
        # Two lone digits in the left strip would, by geometry alone, bracket the
        # token as "GRID 1-4" — the exact fabricated identity the real trial hit.
        spans = [
            span("1", 60, 120, 70, 140, 11.0, block_no=0, line_no=0),
            span("4", 60, 400, 70, 420, 11.0, block_no=0, line_no=1),
            span("7200", 120, 250, 160, 262, 12.0, block_no=0, line_no=2),
        ]
        run_id, mapping = seed_run(
            db, [{"rel_path": "m.pdf", "width": w, "height": h, "spans": spans}],
            run_id="run-marker",
        )
        puid = mapping["m.pdf"]
        before = extract_native_dimensions(db, run_id, puid, None)
        assert next(d for d in before if d.raw_value == "7200").element_identifier == "GRID 1-4"

        # Persist "1" as an extracted section-marker glyph: it is a reference
        # marker, so it must no longer count as a grid axis (the pair is broken).
        db.conn.execute(
            "INSERT INTO markers (run_id, page_uid, marker_key, marker_kind, "
            "marker_label, raw_text, x0, y0, x1, y1, method, confidence, rule_version) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, puid, "mk-1", "section", "1", "1",
             58.0, 118.0, 72.0, 142.0, "test", 0.8, "test"),
        )
        db.conn.commit()
        after = extract_native_dimensions(db, run_id, puid, None)
        assert next(d for d in after if d.raw_value == "7200").element_identifier is None


# ---------------------------------------------------------------------------
# 2. An unresolved-dimension question can justify a grounded visual read
# ---------------------------------------------------------------------------


def test_unresolved_dimensions_escalate_to_a_necessary_grounded_visual_read(tmp_path):
    db, _cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {"a.pdf": lambda p: drawing_pdf(
            p, number=ID_A, axes=False, dimensions=((300.0, "7200"),),
        )},
    )
    col = build_collection_model(db, run_id)
    # The page's only dimension is unassociated (no axes) but located: honest
    # uncertainty, not a fabricated element.
    drawing = col.drawing(mapping["a.pdf"])
    assert drawing.comparable_dimensions() == ()
    assert any(d.pdf_x is not None for d in drawing.dimensions)

    plan = plan_specialist_work(db, run_id, collection=col)
    question = next(
        q for q in plan.questions if q["origin"] == "dimensions_not_comparable"
    )
    follow_up = next(
        f for f in plan.follow_up if f.origin == "dimensions_not_comparable"
    )
    assert follow_up.decision is not None and follow_up.decision.necessary is True

    # The question is closed only by corrected/extended *native* dimension
    # evidence: an unrelated trusted visual read can never silently resolve it, so
    # the coverage ledger records it as a mandatory, unresolved, native question
    # (`engineering_complete` therefore stays false while the ambiguity stands).
    ledger = build_question_coverage_ledger(col, plan.questions)
    coverage = next(
        q for q in ledger.questions if q.origin == "dimensions_not_comparable"
    )
    assert coverage.mandatory is True
    assert coverage.required_evidence_kinds == ()
    assert coverage.status == "unresolved"
    assert "native annotation evidence" in coverage.reason
    assert coverage.question_id == question["question_id"]


def test_subject_less_origins_do_not_share_a_follow_up_region():
    """A dimension question must not collide with the other subject-less native
    questions on the same page (their region identity would otherwise suppress or
    mis-route each other's escalation)."""
    from bim_engine.orchestrator import _region_key
    from bim_engine.index_store import stable_hash

    page = "page-x"
    dimension = {
        "page_uid": page, "subject_key": None, "origin": "dimensions_not_comparable",
    }
    projection = {
        "page_uid": page, "subject_key": None, "origin": "native_projection_truncated",
    }
    # The raw helper cannot distinguish the two subject-less questions...
    assert _region_key(dimension) == _region_key(projection)
    # ...which is exactly why the real dimension question carries a page-scoped,
    # non-null subject: its region is then disjoint from every subject-less origin.
    dimension["subject_key"] = stable_hash("v2-dims", "run-x", page)
    assert _region_key(dimension) != _region_key(projection)


def test_genuine_axis_only_partly_overlapping_a_marker_still_binds(make_config):
    """A grid-axis letter merely *near* a marker bubble is not the marker glyph."""
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        w, h = 1000.0, 1000.0
        spans = [
            span("A", 100, 120, 110, 140, 11.0, block_no=0, line_no=0),
            span("B", 300, 120, 310, 140, 11.0, block_no=0, line_no=1),
            span("7200", 190, 500, 230, 512, 12.0, block_no=0, line_no=2),
        ]
        run_id, mapping = seed_run(
            db, [{"rel_path": "p.pdf", "width": w, "height": h, "spans": spans}],
            run_id="run-marker-partial",
        )
        puid = mapping["p.pdf"]
        before = extract_native_dimensions(db, run_id, puid, None)
        token = next(d for d in before if d.raw_value == "7200")
        assert token.element_identifier == "GRID A-B"

        # A marker box that only *partially* overlaps "A" (a bubble drawn adjacent
        # to the axis label) must not remove a genuine axis.
        db.conn.execute(
            "INSERT INTO markers (run_id, page_uid, marker_key, marker_kind, "
            "marker_label, raw_text, x0, y0, x1, y1, method, confidence, rule_version) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, puid, "mk-partial", "section", "#", "#",
             108.0, 122.0, 118.0, 138.0, "test", 0.8, "test"),
        )
        db.conn.commit()
        after = extract_native_dimensions(db, run_id, puid, None)
        token2 = next(d for d in after if d.raw_value == "7200")
        assert token2.element_identifier == "GRID A-B"


def test_dimension_region_descriptor_requires_a_tight_cluster():
    from bim_engine.v2_dev_runtime import _dimension_region_descriptor

    class _Dim:
        def __init__(self, x, y):
            self.pdf_x, self.pdf_y = x, y

    class _Drawing:
        def __init__(self, points):
            self.dimensions = [_Dim(x, y) for x, y in points]

    # A tight cluster yields one bounded crop centre.
    centre = _dimension_region_descriptor(_Drawing([(500.0, 500.0), (560.0, 540.0)]))
    assert centre is not None and 500.0 <= centre[0] <= 560.0
    # An isolated annotation is still a specific, trustworthy crop location.
    lone = _dimension_region_descriptor(_Drawing([(700.0, 700.0)]))
    assert lone == (700.0, 700.0)
    # Annotations that only chain together into a span wider than one bounded crop
    # are not a trustworthy single crop: no descriptor -> whole-page fallback.
    chained = [(0.0, 0.0), (140.0, 0.0), (280.0, 0.0), (420.0, 0.0)]
    assert _dimension_region_descriptor(_Drawing(chained)) is None
    assert _dimension_region_descriptor(_Drawing([])) is None
