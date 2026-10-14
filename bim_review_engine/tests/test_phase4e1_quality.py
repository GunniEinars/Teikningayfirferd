"""Phase 4E.1 regression tests: comparison semantics, compatibility, discovery
evidence gating and consolidation.

These exercise the *production* cross-drawing comparison path
(``VisualController._deterministic_comparison`` / ``_store_comparison``) and the
production discovery qualification, not standalone helpers.

Offline only: no live API call is made and no real drawing is used.
"""

from __future__ import annotations

from bim_engine.config import Config
from bim_engine.constants import (
    CMP_CONSISTENT,
    CMP_CONTRADICTION,
    COMPARISON_TYPE_DRAWING_VIEW,
    COMPARISON_TYPE_ELEVATION,
    COMPARISON_TYPE_NUMERIC,
    COMPARISON_TYPE_REFERENCE_TARGET,
    COMPARISON_TYPE_SECTION_DETAIL,
    COMPAT_COMPATIBLE,
    COMPAT_INCOMPATIBLE,
    COMPAT_INSUFFICIENT_METADATA,
    COMPAT_INVALID,
    DCMP_EQUAL,
    DCMP_NOT_COMPARABLE,
    DISAGREE_AGREE,
    DISAGREE_UNSUPPORTED,
    OBS_EVIDENCE_LOCALIZED,
    SEV_INQUIRY,
    SEV_WARNING,
    VTASK_CROSS_COMPARE,
)
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database, utcnow
from bim_engine.vision import ScriptedVisionProvider, VisionConfig
from bim_engine.visual_comparison import (
    StructuredObservation,
    assess_compatibility,
    cross_check_verdict,
    derive_comparison_state,
)
from bim_engine.visual_controller import VisualController
from bim_engine.visual_discovery import consolidate_key, qualify_potential
from bim_engine.visual_planning import PlannedTask
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "77031-TC-902-20000-1-10-A41"
ZZ1 = "77031-TC-902-20000-3-ZZ-001"


# ---------------------------------------------------------------------------
# Semantic compatibility decision (separate from value comparison)
# ---------------------------------------------------------------------------


def _obs(**kw) -> StructuredObservation:
    base = dict(comparison_type=COMPARISON_TYPE_NUMERIC, observed_label="",
                evidence_level=OBS_EVIDENCE_LOCALIZED)
    base.update(kw)
    return StructuredObservation(**base)


def test_same_element_property_units_is_compatible():
    a = _obs(observed_label="300", element_identifier="beam:B12", property_name="depth")
    b = _obs(observed_label="250", element_identifier="beam:B12", property_name="depth")
    d = assess_compatibility(a, b)
    assert d.outcome == COMPAT_COMPATIBLE and d.compatible


def test_different_elements_is_incompatible():
    a = _obs(observed_label="300", element_identifier="beam:B12", property_name="depth")
    b = _obs(observed_label="250", element_identifier="beam:B13", property_name="depth")
    assert assess_compatibility(a, b).outcome == COMPAT_INCOMPATIBLE


def test_missing_element_is_insufficient_metadata_not_incompatible():
    a = _obs(observed_label="300", property_name="depth")
    b = _obs(observed_label="250", element_identifier="beam:B12", property_name="depth")
    assert assess_compatibility(a, b).outcome == COMPAT_INSUFFICIENT_METADATA


def test_identifier_without_shared_subject_is_insufficient_metadata():
    a = _obs(comparison_type=COMPARISON_TYPE_REFERENCE_TARGET, observed_label=A41)
    b = _obs(comparison_type=COMPARISON_TYPE_REFERENCE_TARGET, observed_label=ZZ1)
    assert assess_compatibility(a, b).outcome == COMPAT_INSUFFICIENT_METADATA


def test_identifier_property_only_is_insufficient_metadata():
    # A shared property name alone does not identify the same logical slot.
    a = _obs(comparison_type=COMPARISON_TYPE_REFERENCE_TARGET, observed_label=A41,
             property_name="referenced_target")
    b = _obs(comparison_type=COMPARISON_TYPE_REFERENCE_TARGET, observed_label=ZZ1,
             property_name="referenced_target")
    assert assess_compatibility(a, b).outcome == COMPAT_INSUFFICIENT_METADATA


def test_identifier_with_shared_element_is_compatible():
    a = _obs(comparison_type=COMPARISON_TYPE_REFERENCE_TARGET, observed_label=A41,
             element_identifier="ref:x", property_name="referenced_target")
    b = _obs(comparison_type=COMPARISON_TYPE_REFERENCE_TARGET, observed_label=ZZ1,
             element_identifier="ref:x", property_name="referenced_target")
    assert assess_compatibility(a, b).outcome == COMPAT_COMPATIBLE


def test_self_reference_target_is_invalid():
    a = _obs(comparison_type=COMPARISON_TYPE_REFERENCE_TARGET, observed_label=A41,
             property_name="drawing_number", source_identifier=A41,
             extra={"target_identifier": A41})
    b = _obs(comparison_type=COMPARISON_TYPE_REFERENCE_TARGET, observed_label=A41,
             property_name="drawing_number", source_identifier=A41,
             extra={"target_identifier": A41})
    assert assess_compatibility(a, b).outcome == COMPAT_INVALID


def test_quarantined_observation_is_invalid():
    from bim_engine.constants import OBS_EVIDENCE_QUARANTINED
    a = _obs(observed_label="300", element_identifier="d", property_name="length",
             evidence_level=OBS_EVIDENCE_QUARANTINED)
    b = _obs(observed_label="300", element_identifier="d", property_name="length")
    assert assess_compatibility(a, b).outcome == COMPAT_INVALID


# ---------------------------------------------------------------------------
# Controller pairing: heterogeneous fragments fall back to the graph, not a
# spurious "conflict"
# ---------------------------------------------------------------------------


def _setup(tmp_path, run_id):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [
        {"rel_path": "plan.pdf",
         "spans": title_block_spans(A41)
         + callout_spans(ZZ1, "1", marker_x=900, marker_y=500, block_no=3)},
        {"rel_path": "elev.pdf", "spans": title_block_spans(ZZ1)},
    ]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    uid, uid2 = mapping["plan.pdf"], mapping["elev.pdf"]
    with db.transaction() as cur:
        cur.execute(
            'INSERT INTO "references"(run_id, page_uid, reference_key, reference_type, '
            "raw_identifier, normalized_identifier, method, rule_version, created_at, "
            "resolution_status, is_self_reference) VALUES(?,?,?,?,?,?,?,?,?,?,0)",
            (run_id, uid, "pilot-ref", "callout_target", ZZ1, ZZ1, "manual", "test",
             utcnow(), "resolved_unique"),
        )
        ref_id = int(cur.lastrowid)
    return db, cfg, run_id, mapping, ref_id


def _pairs(observations):
    return [(o, {"observation_id": i + 1}) for i, o in enumerate(observations)]


def _pilot_fragments():
    """The heterogeneous per-side observations the Phase 4E pilot produced."""
    source = [
        StructuredObservation(comparison_type=COMPARISON_TYPE_DRAWING_VIEW,
                              observed_label="SNID 1:50", property_name="view_label_and_scale",
                              source_identifier=A41, evidence_level=OBS_EVIDENCE_LOCALIZED),
        StructuredObservation(comparison_type=COMPARISON_TYPE_SECTION_DETAIL,
                              observed_label="1", property_name="section_number",
                              source_identifier=A41, evidence_level=OBS_EVIDENCE_LOCALIZED),
        StructuredObservation(comparison_type=COMPARISON_TYPE_REFERENCE_TARGET,
                              observed_label=A41, property_name="drawing_number",
                              source_identifier=A41, extra={"target_identifier": A41},
                              evidence_level=OBS_EVIDENCE_LOCALIZED),
    ]
    target = [
        StructuredObservation(comparison_type=COMPARISON_TYPE_DRAWING_VIEW,
                              observed_label="SNID", property_name="view_label",
                              source_identifier=ZZ1, evidence_level=OBS_EVIDENCE_LOCALIZED),
        StructuredObservation(comparison_type=COMPARISON_TYPE_SECTION_DETAIL,
                              observed_label="1", property_name="section_or_detail_number",
                              source_identifier=ZZ1, evidence_level=OBS_EVIDENCE_LOCALIZED),
        StructuredObservation(comparison_type=COMPARISON_TYPE_REFERENCE_TARGET,
                              observed_label=ZZ1, property_name="drawing_number",
                              source_identifier=ZZ1, extra={"target_identifier": ZZ1},
                              evidence_level=OBS_EVIDENCE_LOCALIZED),
    ]
    return _pairs(source), _pairs(target)


def test_fragmentary_identifier_observations_use_graph_not_false_conflict(tmp_path):
    db, cfg, run_id, mapping, ref_id = _setup(tmp_path, "run-e1-frag")
    uid, uid2 = mapping["plan.pdf"], mapping["elev.pdf"]
    vc = VisualController(db, cfg, vision_config=VisionConfig(provider="scripted_fixture"),
                          provider=ScriptedVisionProvider(responses={"page_overview": {}}))
    task = PlannedTask(
        task_kind=VTASK_CROSS_COMPARE, page_uid=uid, target_page_uid=uid2,
        context={"source_drawing": A41, "target_drawing": ZZ1, "reference_id": ref_id},
    )
    source_pairs, target_pairs = _pilot_fragments()
    result = vc._deterministic_comparison(
        run_id, task, cmp=None, source_pairs=source_pairs, target_pairs=target_pairs,
    )
    # The fragmentary identifiers do not form a compatible pair; the authoritative
    # relationship graph resolves the reciprocal reference to an equal comparison.
    assert result.outcome == DCMP_EQUAL
    assert result.comparison_type == COMPARISON_TYPE_REFERENCE_TARGET
    cross = cross_check_verdict(CMP_CONSISTENT, result, both_sides_examined=True)
    assert cross.status == DISAGREE_AGREE and not cross.conflicting and not cross.unsupported
    assert derive_comparison_state(result, cross) == "comparable_equal"
    db.close()


def test_declared_numeric_vs_elevation_still_fails_closed(tmp_path):
    db, cfg, run_id, mapping, ref_id = _setup(tmp_path, "run-e1-failclose")
    uid, uid2 = mapping["plan.pdf"], mapping["elev.pdf"]
    vc = VisualController(db, cfg, vision_config=VisionConfig(provider="scripted_fixture"),
                          provider=ScriptedVisionProvider(responses={"page_overview": {}}))
    task = PlannedTask(
        task_kind=VTASK_CROSS_COMPARE, page_uid=uid, target_page_uid=uid2,
        context={"source_drawing": A41, "target_drawing": ZZ1, "reference_id": ref_id},
    )
    source = _pairs([StructuredObservation(
        comparison_type=COMPARISON_TYPE_NUMERIC, observed_label="300", unit="mm",
        element_identifier="beam:B12", property_name="depth",
        source_identifier=A41, evidence_level=OBS_EVIDENCE_LOCALIZED)])
    target = _pairs([StructuredObservation(
        comparison_type=COMPARISON_TYPE_ELEVATION, observed_label="+5200", unit="mm",
        datum="A", element_identifier="beam:B12", property_name="depth",
        source_identifier=ZZ1, evidence_level=OBS_EVIDENCE_LOCALIZED)])
    result = vc._deterministic_comparison(
        run_id, task, cmp=None, source_pairs=source, target_pairs=target,
    )
    assert result.outcome == DCMP_NOT_COMPARABLE
    assert result.comparison_type == "incompatible_semantics"
    db.close()


def test_compatible_numeric_pair_still_compares(tmp_path):
    db, cfg, run_id, mapping, ref_id = _setup(tmp_path, "run-e1-numeric")
    uid, uid2 = mapping["plan.pdf"], mapping["elev.pdf"]
    vc = VisualController(db, cfg, vision_config=VisionConfig(provider="scripted_fixture"),
                          provider=ScriptedVisionProvider(responses={"page_overview": {}}))
    task = PlannedTask(
        task_kind=VTASK_CROSS_COMPARE, page_uid=uid, target_page_uid=uid2,
        context={"source_drawing": A41, "target_drawing": ZZ1, "reference_id": ref_id},
    )
    source = _pairs([StructuredObservation(
        comparison_type=COMPARISON_TYPE_NUMERIC, observed_label="300", unit="mm",
        element_identifier="beam:B12", property_name="depth",
        source_identifier=A41, evidence_level=OBS_EVIDENCE_LOCALIZED)])
    target = _pairs([StructuredObservation(
        comparison_type=COMPARISON_TYPE_NUMERIC, observed_label="250", unit="mm",
        element_identifier="beam:B12", property_name="depth",
        source_identifier=ZZ1, evidence_level=OBS_EVIDENCE_LOCALIZED)])
    result = vc._deterministic_comparison(
        run_id, task, cmp=None, source_pairs=source, target_pairs=target,
    )
    assert result.outcome != DCMP_EQUAL
    cross = cross_check_verdict(CMP_CONTRADICTION, result, both_sides_examined=True)
    assert cross.status == DISAGREE_AGREE
    db.close()


# ---------------------------------------------------------------------------
# Discovery evidence gating + consolidation
# ---------------------------------------------------------------------------


class _Pot:
    def __init__(self, category, evidence, target=None, requires=False, confidence="high"):
        self.category = category
        self.explanation_is = "x"
        self.evidence_text = evidence
        self.target_identifier = target
        self.requires_further_inspection = requires
        self.confidence = confidence


def test_vague_category_is_not_promoted():
    q = qualify_potential(_Pot("other", "something looks odd here"),
                          has_coordinates=True)
    assert q.materialize is False


def test_requires_further_inspection_is_promoted_as_inquiry_only():
    # A concrete, attributed hypothesis flagged for a closer look is still a
    # candidate, but it must never be a warning or critical.
    q = qualify_potential(_Pot("conflicting_marker_target", "marker 1 vs 2",
                               target=ZZ1, requires=True), has_coordinates=True)
    assert q.materialize is True
    assert q.severity == SEV_INQUIRY


def test_short_evidence_is_not_promoted():
    q = qualify_potential(_Pot("conflicting_marker_target", "x", target=ZZ1),
                          has_coordinates=True)
    assert q.materialize is False


def test_concrete_attributed_hypothesis_is_promoted_as_inquiry():
    q = qualify_potential(_Pot("conflicting_marker_target",
                               "marker 1 points to both ZZ1 and ZZ2", target=ZZ1),
                          has_coordinates=True)
    assert q.materialize is True
    # AI-only: never elevated to a warning by the model's own wording.
    assert q.severity == SEV_INQUIRY


def test_native_text_corroboration_can_raise_to_warning():
    q = qualify_potential(_Pot("conflicting_marker_target",
                               "marker 1 points to both ZZ1 and ZZ2", target=ZZ1),
                          has_coordinates=True, source_corroborated=True)
    assert q.materialize is True and q.severity == SEV_WARNING


def test_consolidation_key_groups_same_target_across_pages():
    a = consolidate_key("conflicting_marker_target", "A41", ZZ1, "x")
    b = consolidate_key("conflicting_marker_target", "A43", ZZ1, "different wording")
    c = consolidate_key("conflicting_marker_target", "A43", "77031-TC-902-20000-3-ZZ-002", "x")
    assert a == b
    assert a != c
