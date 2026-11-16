"""Deterministic branch cases for the EV-15B-1c conversion (goldens captured first).

Every case calls the real producer with synthetic, value-free inputs and returns the
Icelandic texts it produces. The golden file is captured BEFORE the producers are
converted to catalogue messages, so the golden test proves the Icelandic output stayed
byte-identical on every branch.

Branches covered:

* ``opening_schedule`` — a matching door/window schedule, and a page where no schedule
  row exists (the ``óþekkt`` fallback in both summary and detail).
* ``foundation_pads`` — a native type-vs-plan comparison, and one where the type and
  occurrence identifiers are missing (the ``óþekkt`` fallbacks).
* ``dimension_chain`` — a native chain and a narrow raster-qualified chain (the
  conditional raster authority paragraphs).
* ``dimension_chain_member`` — an ends anchor and a selected-boundaries anchor.
* ``native_scope_note`` — the three stored ``type_level_scope_note_is`` variants.
* ``v2_materialization`` — the generic title fallback, the deterministic native title
  and the appended deterministic scope sentence (with and without a base uncertainty).
* ``bulk_review`` — the group fallback title and the four structured subject summaries.
* ``drawing_set_review`` — every category title/summary plus the checked/why/resolve
  sentence families.
"""

from __future__ import annotations

from types import SimpleNamespace

from bim_engine import drawing_set_review as DSR
from bim_engine.bulk_review import build_issue_groups
from bim_engine.dimension_chain import (
    AUTHORITY_NATIVE,
    AUTHORITY_RASTER,
    OUTCOME_DISAGREEMENT,
    ChainReading,
    DimensionChain,
    DimensionChainClosure,
)
from bim_engine.dimension_chain_member import (
    ANCHOR_ENDS,
    ANCHOR_SELECTED,
    ChainMemberContradiction,
    ChainMemberRecord,
)
from bim_engine.findings import FindingCandidate, RuleContext
from bim_engine.findings_store import FindingsStore
from bim_engine.foundation_pads import (
    OUTCOME_DIFFERENT,
    FoundationComparison,
    FoundationOccurrence,
    FoundationPadTypeConsistency,
    FoundationType,
)
from bim_engine.messages import cat_native_comparison as NC
from bim_engine.native_dimension_comparison import _enrich_candidate
from bim_engine.opening_schedule import (
    MarkToken,
    OpeningScheduleCoverage,
    OpeningScheduleResult,
    SchedulePage,
)
from bim_engine.storage import Database
from bim_engine.v2_finding_materialization import materialize_candidate_findings
from tests._ev15b0_enrich_cases import Cand, cases as _enrich_cases

FIELDS = ("title_is", "summary_is", "detail_is", "reviewer_action_is", "uncertainty_is")


def _ctx(
    *,
    identities: dict[str, dict] | None = None,
    rel_paths: dict[str, str] | None = None,
) -> RuleContext:
    identities = identities or {}
    return RuleContext(
        db=None,
        store=None,
        run_id="run-ev15b1c",
        detection_id="det-ev15b1c",
        rule_set_version="synthetic",
        identities=[],
        refs=[],
        markers=[],
        run_pages=[],
        rel_path_by_page=rel_paths or {},
        page_index_by_page={uid: index for index, uid in enumerate(identities)},
        identity_by_page=identities,
        ref_by_id={},
        marker_by_id={},
        collection_prefixes=set(),
        canonical_arity=6,
    )


# ---------------------------------------------------------------------------
# opening_schedule
# ---------------------------------------------------------------------------


def _mark_token(**overrides) -> MarkToken:
    values = dict(
        mark="H7",
        family="door",
        page_uid="page-a",
        rel_path="north.pdf",
        page_index=0,
        drawing_identifier="A-101",
        series="17184-A",
        text="H7",
        x0=10.0,
        y0=20.0,
        x1=30.0,
        y1=40.0,
    )
    values.update(overrides)
    return MarkToken(**values)


def _schedule_page(**overrides) -> SchedulePage:
    values = dict(
        page_uid="page-s",
        rel_path="doors.pdf",
        page_index=1,
        drawing_identifier="A-201",
        series="17184-A",
        title="Hurðir og gluggar",
        defined_marks=("H1", "H2"),
        families=("hurð",),
        marks=(),
        project_number="17184",
    )
    values.update(overrides)
    return SchedulePage(**values)


def _os_case(*, with_schedule: bool) -> dict[str, str]:
    token = _mark_token()
    detection = OpeningScheduleResult(
        schedule_pages=[_schedule_page()] if with_schedule else [],
        occurrences=[token],
        pages_examined=1,
        pages_applicable=1,
        project_by_page={"page-a": "17184"},
    )
    ctx = _ctx(
        identities={
            "page-a": {"full_identifier": "A-101", "drawing_category": "Grunnmynd"},
            "page-s": {"full_identifier": "A-201", "drawing_category": "Skrá"},
        },
        rel_paths={"page-a": "north.pdf", "page-s": "doors.pdf"},
    )
    candidate = OpeningScheduleCoverage()._candidate(ctx, token, detection)
    out = {field: getattr(candidate, field) for field in FIELDS}
    # The rule definition title must stay the catalogue title.
    out["rule_title_is"] = OpeningScheduleCoverage.title_is
    return out


def case_os_with_schedule():
    return _os_case(with_schedule=True)


def case_os_no_schedule():
    return _os_case(with_schedule=False)


# ---------------------------------------------------------------------------
# foundation_pads
# ---------------------------------------------------------------------------


def _foundation_type(**overrides) -> FoundationType:
    values = dict(
        mark="F1",
        view_key="view-type",
        page_uid="page-t",
        scale_denominator=50,
        heading="Grunnsteypa F1",
        footprint=(0.0, 0.0, 100.0, 80.0),
        width_mm=1200.0,
        height_mm=900.0,
        project_number="17184",
    )
    values.update(overrides)
    return FoundationType(**values)


def _foundation_occurrence(**overrides) -> FoundationOccurrence:
    values = dict(
        mark="F1",
        page_uid="page-a",
        view_key="view-plan",
        scale_denominator=100,
        mark_bbox=(10.0, 10.0, 20.0, 20.0),
        footprint=(0.0, 0.0, 100.0, 80.0),
        width_mm=1300.0,
        height_mm=1000.0,
        gap_pt=2.0,
        project_number="17184",
        geometry_version="synthetic",
    )
    values.update(overrides)
    return FoundationOccurrence(**values)


def _fp_case(*, with_identifiers: bool) -> dict[str, str]:
    comparison = FoundationComparison(
        type_definition=_foundation_type(),
        occurrence=_foundation_occurrence(),
        outcome=OUTCOME_DIFFERENT,
        difference_width_mm=100.0,
        difference_height_mm=100.0,
        tolerance_mm=10.0,
    )
    identities = (
        {
            "page-t": {"full_identifier": "A-301", "drawing_category": "Gerð"},
            "page-a": {"full_identifier": "A-101", "drawing_category": "Grunnmynd"},
        }
        if with_identifiers
        else {}
    )
    ctx = _ctx(
        identities=identities,
        rel_paths={"page-t": "types.pdf", "page-a": "plan.pdf"},
    )
    candidate = FoundationPadTypeConsistency()._candidate(ctx, comparison)
    out = {field: getattr(candidate, field) for field in FIELDS}
    out["rule_title_is"] = FoundationPadTypeConsistency.title_is
    return out


def case_fp_with_identifiers():
    return _fp_case(with_identifiers=True)


def case_fp_missing_identifiers():
    return _fp_case(with_identifiers=False)


# ---------------------------------------------------------------------------
# dimension_chain
# ---------------------------------------------------------------------------


def _reading(
    *,
    key: str,
    printed: str,
    value: float,
    low: float,
    high: float,
    line: float,
) -> ChainReading:
    return ChainReading(
        annotation_key=key,
        page_uid="page-a",
        view_key="view-1",
        orientation="horizontal",
        scale_denominator=50,
        printed_text=printed,
        printed_value=value,
        boundary_low=low,
        boundary_high=high,
        dimension_line=line,
        span_pt=high - low,
        text_bbox=(low, line, high, line + 5.0),
        scale_agreement=True,
    )


def _chain(*, raster: bool) -> DimensionChain:
    segments = (
        _reading(key="s1", printed="300", value=300.0, low=0.0, high=100.0, line=500.0),
        _reading(key="s2", printed="200", value=200.0, low=100.0, high=166.0, line=500.0),
    )
    overall = _reading(
        key="o1", printed="600", value=600.0, low=0.0, high=200.0, line=480.0
    )
    return DimensionChain(
        page_uid="page-a",
        view_key="view-1",
        orientation="horizontal",
        scale_denominator=50,
        chain_line=500.0,
        chain_low=0.0,
        chain_high=166.0,
        segments=segments,
        overall=overall,
        total_value=500.0,
        overall_value=600.0,
        difference_mm=100.0,
        rounding_allowance_mm=2.0,
        outcome=OUTCOME_DISAGREEMENT,
        evidence_authority=AUTHORITY_RASTER if raster else AUTHORITY_NATIVE,
    )


def _dc_case(*, raster: bool) -> dict[str, str]:
    ctx = _ctx(
        identities={"page-a": {"full_identifier": "A-101", "drawing_category": "Grunnmynd"}},
        rel_paths={"page-a": "plan.pdf"},
    )
    candidate = DimensionChainClosure()._candidate(ctx, _chain(raster=raster))
    out = {field: getattr(candidate, field) for field in FIELDS}
    out["rule_title_is"] = DimensionChainClosure.title_is
    return out


def case_dc_native():
    return _dc_case(raster=False)


def case_dc_raster():
    return _dc_case(raster=True)


# ---------------------------------------------------------------------------
# dimension_chain_member (R-J7)
# ---------------------------------------------------------------------------


def _member_record(*, anchor: str) -> ChainMemberRecord:
    return ChainMemberRecord(
        page_uid="page-a",
        view_key="view-1",
        orientation="horizontal",
        scale_denominator=50,
        member_annotation_key="m1",
        overall_annotation_key="o1",
        member_printed_mm=300.0,
        member_geometric_mm=320.0,
        overall_printed_mm=900.0,
        geometric_sum_mm=900.0,
        plausible_geometry_count=1,
        geometry_stable=True,
        member_anchor_source=anchor,
        segment_anchor_sources=(anchor,),
        member_printed_text="300",
        overall_printed_text="900",
        sibling_printed_texts=("600",),
        member_text_bbox=(10.0, 10.0, 20.0, 15.0),
        overall_text_bbox=(10.0, 20.0, 20.0, 25.0),
        sibling_text_bboxes=((30.0, 10.0, 40.0, 15.0),),
        member_boundary_low=0.0,
        member_boundary_high=106.666,
        member_dimension_line=500.0,
        overall_boundary_low=0.0,
        overall_boundary_high=300.0,
        overall_dimension_line=480.0,
        chain_start=0.0,
        chain_end=300.0,
        member_extension_line_boxes=((0.0, 480.0, 0.0, 520.0),),
    )


def _cm_case(*, anchor: str) -> dict[str, str]:
    ctx = _ctx(
        identities={"page-a": {"full_identifier": "A-101", "drawing_category": "Grunnmynd"}},
        rel_paths={"page-a": "plan.pdf"},
    )
    candidate = ChainMemberContradiction()._candidate(ctx, _member_record(anchor=anchor))
    out = {field: getattr(candidate, field) for field in FIELDS}
    out["rule_title_is"] = ChainMemberContradiction.title_is
    return out


def case_cm_ends():
    return _cm_case(anchor=ANCHOR_ENDS)


def case_cm_selected():
    return _cm_case(anchor=ANCHOR_SELECTED)


# ---------------------------------------------------------------------------
# native comparison type-level scope note (stored in comparison_json)
# ---------------------------------------------------------------------------


def _scope_note(case_name: str) -> dict[str, str]:
    candidate = _enrich_candidate(Cand(), _enrich_cases()[case_name])
    return {
        "type_level_scope_note_is": candidate.comparison["type_level_scope_note_is"]
    }


def case_scope_cross_drawing():
    return _scope_note("default")


def case_scope_cross_view():
    return _scope_note("cross_view")


def case_scope_cross_revision():
    return _scope_note("revision")


# ---------------------------------------------------------------------------
# v2 finding materialisation
# ---------------------------------------------------------------------------


def _v2_payload(*, deterministic: bool = True, **overrides) -> dict:
    payload = {
        "kind": "candidate",
        "fingerprint": "fp-ev15b1c",
        "source_page_uid": "page-a",
        "category": "conflicting_dimension",
        "summary_is": "Samantekt.",
        "detail_is": "Upplýsingar.",
        "reviewer_action_is": "Aðgerð.",
        "skill_id": "dimension_consistency",
        "comparison": (
            {
                "origin": "skill:dimension_consistency",
                "evidence_authority": "verified_native",
            }
            if deterministic
            else {"origin": "provider_synthesis"}
        ),
    }
    payload.update(overrides)
    return payload


def _v2_case(
    tmp_path, name: str, payload: dict, *, evidence_class: str = "verified"
) -> dict[str, str]:
    db = Database(tmp_path / f"{name}.db")
    db.init_schema()
    db.create_run("run-v2", "C:/src", "test", 10)
    try:
        report = materialize_candidate_findings(
            db,
            "run-v2",
            [SimpleNamespace(payload=payload, evidence_class=evidence_class)],
            provider=None,
            model=None,
            prompt_version="synthetic",
            response_schema_version="synthetic",
        )
        assert report.inserted == 1
        row = db.conn.execute(
            "SELECT title_is, summary_is, detail_is, reviewer_action_is, uncertainty_is "
            "FROM visual_findings WHERE run_id = ?",
            ("run-v2",),
        ).fetchone()
        return {
            "title_is": row["title_is"] or "",
            "summary_is": row["summary_is"] or "",
            "detail_is": row["detail_is"] or "",
            "reviewer_action_is": row["reviewer_action_is"] or "",
            "uncertainty_is": row["uncertainty_is"] or "",
        }
    finally:
        db.close()


# ---------------------------------------------------------------------------
# bulk review issue groups
# ---------------------------------------------------------------------------


def _bulk_candidate(
    *,
    rule_id: str,
    category: str,
    group_key: str | None,
    comparison: dict,
    title: str = "Titill",
    summary: str = "Samantekt.",
    seed: str,
) -> FindingCandidate:
    return FindingCandidate(
        rule_id=rule_id,
        rule_version="3.0.0",
        category=category,
        confidence="possible_inconsistency",
        severity="inquiry",
        title_is=title,
        summary_is=summary,
        detail_is="Upplýsingar.",
        reviewer_action_is="Aðgerð.",
        uncertainty_is="Óvissa.",
        fingerprint_seed=(seed,),
        group_key=group_key,
        drawings=[],
        evidence=[],
        comparison=comparison,
    )


def _bulk_cases(tmp_path) -> dict[str, dict[str, str]]:
    db = Database(tmp_path / "bulk.db")
    db.init_schema()
    db.create_run("run-bulk", "C:/src", "test", 20)
    store = FindingsStore(db)
    store.create_detection("d1", "run-bulk", "3.0.0", "test", 3, "mf", "dg")
    specs = {
        "ambiguous": dict(
            rule_id="R-E2",
            category="conflicting_marker_target",
            group_key=None,
            comparison={"identifier": "X1", "exact_targets": ["A-1", "A-2"]},
        ),
        "duplicate_identifier": dict(
            rule_id="R-E1",
            category="duplicate_identifier",
            group_key=None,
            comparison={"normalized_identifier": "X2", "pages": ["p1", "p2"]},
        ),
        "duplicate_submission": dict(
            rule_id="R-E1",
            category="duplicate_identifier",
            group_key=None,
            comparison={
                "duplicate_submission_context": True,
                "source_hashes": ["h1", "h2"],
            },
        ),
        "document_completeness": dict(
            rule_id="R-D1",
            category="conflicting_reference",
            group_key="g-doc",
            comparison={"disposition": "document_completeness"},
        ),
        "fallback_title": dict(
            rule_id="R-X1",
            category="synthetic",
            group_key="g-plain",
            comparison={},
            title="",
        ),
    }
    ids = {}
    try:
        for name, spec in specs.items():
            spec = dict(spec)
            title = spec.pop("title", "Titill")
            finding_id, _ = store.upsert_finding(
                "run-bulk",
                "d1",
                "3.0.0",
                _bulk_candidate(
                    title=title,
                    seed=name,
                    summary=_bulk_summary(name),
                    **spec,
                ),
            )
            ids[name] = finding_id
        findings = [
            {
                "kind": "phase3_finding",
                "finding_id": finding_id,
                "rule_id": db.conn.execute(
                    "SELECT rule_id FROM findings WHERE finding_id = ?", (finding_id,)
                ).fetchone()[0],
                "category": db.conn.execute(
                    "SELECT category FROM findings WHERE finding_id = ?", (finding_id,)
                ).fetchone()[0],
                "title_is": db.conn.execute(
                    "SELECT title_is FROM findings WHERE finding_id = ?", (finding_id,)
                ).fetchone()[0],
                "summary_is": db.conn.execute(
                    "SELECT summary_is FROM findings WHERE finding_id = ?", (finding_id,)
                ).fetchone()[0],
            }
            for finding_id in ids.values()
        ]
        result = build_issue_groups(db, "run-bulk", findings, document_roles={})
        out = {}
        for name, finding_id in ids.items():
            group = next(
                item for item in result["groups"] if str(finding_id) in map(str, item["member_finding_ids"])
            )
            out[name] = {
                "title_is": group["title_is"],
                "summary_is": group["summary_is"],
            }
        return out
    finally:
        db.close()


def _bulk_summary(name: str) -> str:
    return {
        "ambiguous": "Samantekt A.",
        "duplicate_identifier": "Samantekt B.",
        "duplicate_submission": "Samantekt C.",
        "document_completeness": "Samantekt D.",
        "fallback_title": "Samantekt E.",
    }[name]


# ---------------------------------------------------------------------------
# drawing set review (read-time group text)
# ---------------------------------------------------------------------------

_DSR_CATEGORIES = (
    DSR.CATEGORY_NOT_SUPPLIED,
    DSR.CATEGORY_IDENTIFIER_VARIANT,
    DSR.CATEGORY_OUTSIDE_PROJECT,
    DSR.CATEGORY_INCOMPLETE_IDENTIFIER,
    DSR.CATEGORY_AMBIGUOUS_TARGET,
    DSR.CATEGORY_TARGET_RESOLUTION_INCOMPLETE,
    DSR.CATEGORY_TARGET_VIEW_NOT_LOCATED,
    DSR.CATEGORY_SOURCE_VIEW_NOT_GROUNDED,
    DSR.CATEGORY_REVISION_UNRESOLVED,
    DSR.CATEGORY_AMBIGUOUS_VIEW,
    DSR.CATEGORY_UNRESOLVED_VIEW,
)

_DSR_LINK = {
    "normalized_identifier": "17184-A-101",
    "raw_identifier": "17184-A-101",
    "source_drawing_identifier": "17184-A-100",
}
_DSR_VARIANTS = ({"identifier": "17184-A-102", "different_part_index": 0},)


def _dsr_case() -> dict[str, str]:
    out: dict[str, str] = {}
    for category in _DSR_CATEGORIES:
        out[f"title::{category}"] = DSR._group_title_is(
            category, _DSR_LINK, variants=_DSR_VARIANTS, labels=("1", "2")
        )
        out[f"summary::{category}"] = DSR._summary_is(
            category,
            _DSR_LINK,
            occurrence_count=2,
            source_count=1,
            labels=("1", "2"),
            variants=_DSR_VARIANTS,
            target_count=2,
        )
        out[f"checked::{category}"] = DSR._checked_is(
            category, _DSR_LINK, _DSR_VARIANTS
        )
        out[f"resolve::{category}"] = DSR._resolve_with_is(
            category, _DSR_LINK, _DSR_VARIANTS
        )
    for key in (
        "target_drawing_absent",
        "target_drawing_ambiguous",
        "target_drawing_unresolved",
        "no_printed_view_label_match",
        "target_heading_bbox_missing",
        "bare_target_marker_bubble",
        "source_view_unresolved",
        "source_target_revision_mismatch",
        "target_view_unresolved",
        "target_view_ambiguous",
        "not_a_printed_callout",
    ):
        out[f"reason::{key}"] = DSR._reason_is(key)
    out["reason::empty"] = DSR._reason_is(None)
    out["reason::unknown"] = DSR._reason_is("some.other.technical.reason")
    return out


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

CASES = {
    "os_with_schedule": case_os_with_schedule,
    "os_no_schedule": case_os_no_schedule,
    "fp_with_identifiers": case_fp_with_identifiers,
    "fp_missing_identifiers": case_fp_missing_identifiers,
    "dc_native": case_dc_native,
    "dc_raster": case_dc_raster,
    "cm_ends": case_cm_ends,
    "cm_selected": case_cm_selected,
    "scope_cross_drawing": case_scope_cross_drawing,
    "scope_cross_view": case_scope_cross_view,
    "scope_cross_revision": case_scope_cross_revision,
    "dsr_all": _dsr_case,
}


def run_case(name: str, tmp_path=None) -> dict[str, str]:
    if name == "v2_generic_fallback":
        return _v2_case(
            tmp_path,
            name,
            _v2_payload(deterministic=False),
            evidence_class="interpreted",
        )
    if name == "v2_deterministic_title":
        return _v2_case(
            tmp_path,
            name,
            _v2_payload(uncertainty_is="Grunnóvissa."),
        )
    if name == "v2_append_missing_base":
        return _v2_case(tmp_path, name, _v2_payload(uncertainty_is=None))
    if name == "v2_append_known_base":
        return _v2_case(
            tmp_path,
            name,
            _v2_payload(
                uncertainty_is=NC.REV_UNCERTAINTY().render("is"),
            ),
        )
    if name == "bulk_all":
        return _bulk_cases(tmp_path)
    return CASES[name]()


ALL_CASES = tuple(CASES) + (
    "v2_generic_fallback",
    "v2_deterministic_title",
    "v2_append_missing_base",
    "v2_append_known_base",
    "bulk_all",
)
