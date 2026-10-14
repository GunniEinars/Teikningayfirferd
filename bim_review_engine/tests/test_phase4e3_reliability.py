"""Phase 4E.3 regression tests - extraction, coordinate & comparison reliability.

Covers the specific Phase 4E.2 failures:

* fragmented source observations (element label + value emitted as two rows) are
  deterministically consolidated into one structured observation;
* ambiguous / competing / non-adjacent fragments are never force-associated;
* the provider-normalized PDF coordinate transform reproduces a known PDF point
  for a provider-downscaled render, and does not alter an un-downscaled crop;
* a truncated provider response never counts as coverage but salvages complete
  observations;
* a value-conflict discovery hypothesis without two distinct measured values is
  not promoted to a finding, while a genuine numeric conflict still is.

The numeric comparison itself is exercised through the real production
controller (plan -> run -> observation extraction -> persistence -> deterministic
comparison), not only through unit tests.
"""

from __future__ import annotations

import math

import pytest

from bim_engine.constants import (
    COMPARISON_TYPE_NUMERIC,
    CSTATE_MODEL_CONFLICT,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DCMP_NOT_COMPARABLE,
    DISAGREE_AGREE,
    DISAGREE_MODEL_VS_EVIDENCE,
    VRESP_INCOMPLETE,
    VTASK_FAILED,
)
from bim_engine.vision import (
    ProviderCapabilities,
    VisionResponse,
    VisionUsage,
    VisualModelProvider,
)
from bim_engine.visual_discovery import qualify_potential
from bim_engine.visual_comparison import strip_element_from_measurement
from bim_engine.visual_rendering import RenderedImage
from bim_engine.visual_schema import (
    ValidationContext,
    ValidatedObservation,
    consolidate_fragmented_observations,
    observation_extraction_user_prompt,
    salvage_truncated_objects,
    validate_observation_extraction,
)

from tests.test_phase4d1_crop_comparison import (
    _comparison,
    _edim,
    _extract_payload,
    _run,
    _setup,
    _vcfg,
    _verdict,
)
from bim_engine.config import Config
from bim_engine.storage import Database
from bim_engine.visual_controller import VisualController


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _vobs(**kw) -> ValidatedObservation:
    obs = ValidatedObservation(**kw)
    obs.compute_fingerprint("page-under-test")
    return obs


def _element(text="BITI 7", x=331.0, y=693.0, *, prop=None, otype="structural_member_identifier"):
    return _vobs(
        observation_type=otype, text_seen=text, element_identifier=text,
        property_name=prop, pdf_x=x, pdf_y=y,
        evidence_text=f"mark {text}",
    )


def _value(text="300 mm", unit="mm", x=341.0, y=752.0, *, otype="dimension", datum=None):
    return _vobs(
        observation_type=otype, text_seen=text, unit=unit, datum=datum,
        pdf_x=x, pdf_y=y, evidence_text=f"value {text}",
    )


# ---------------------------------------------------------------------------
# 1. Deterministic fragmented-observation consolidation (§2)
# ---------------------------------------------------------------------------


def test_adjacent_element_and_value_are_consolidated():
    derived = consolidate_fragmented_observations(
        [_element(), _value()], page_uid="page-under-test",
        comparison_group="g", comparison_role="source",
    )
    assert len(derived) == 1
    d = derived[0]
    assert d.element_identifier == "BITI 7"
    assert d.comparison_type == COMPARISON_TYPE_NUMERIC
    assert d.property_name == "dimension"
    assert d.unit == "mm"
    assert d.text_seen == "300 mm"
    assert d.derived is True
    assert d.comparison_group == "g" and d.comparison_role == "source"
    # Raw observations are untouched / preserved by the caller.
    assert _element().comparison_type is None


def test_consolidation_is_deterministic_and_idempotent():
    a = consolidate_fragmented_observations([_element(), _value()], page_uid="p")
    b = consolidate_fragmented_observations([_element(), _value()], page_uid="p")
    assert [o.fingerprint for o in a] == [o.fingerprint for o in b]


def test_derived_fingerprint_differs_from_raw_value_row():
    value = _value()
    derived = consolidate_fragmented_observations([_element(), value], page_uid="p")[0]
    assert derived.fingerprint != value.fingerprint


def test_two_competing_element_labels_are_not_associated():
    # Case F: two plausible element labels almost equally close -> unresolved.
    derived = consolidate_fragmented_observations(
        [_element(x=341.0, y=700.0), _element(text="SOJL A", x=341.0, y=705.0), _value()],
        page_uid="p",
    )
    assert derived == []


def test_two_competing_values_near_one_element_are_not_associated():
    derived = consolidate_fragmented_observations(
        [_element(), _value(text="300 mm", x=341.0, y=752.0),
         _value(text="350 mm", x=341.0, y=756.0)],
        page_uid="p",
    )
    assert derived == []


def test_distant_value_is_not_associated():
    derived = consolidate_fragmented_observations(
        [_element(), _value(x=341.0, y=1100.0)], page_uid="p",
    )
    assert derived == []


def test_bare_section_number_is_not_a_measurement_value():
    # A bare "7" is a section number, not a dimension; no forced association.
    derived = consolidate_fragmented_observations(
        [_element(), _vobs(observation_type="section_detail_marker",
                           text_seen="7", pdf_x=331.0, pdf_y=730.0)],
        page_uid="p",
    )
    assert derived == []


def test_elevation_with_matching_datum_is_elevation_level():
    derived = consolidate_fragmented_observations(
        [_element(text="YFIRBORD", prop="top_level", x=300.0, y=1240.0),
         _value(text="+5200 mm", x=300.0, y=1258.0, otype="elevation_marker", datum="DATUM A")],
        page_uid="p",
    )
    assert len(derived) == 1
    assert derived[0].comparison_type == "elevation_level"
    assert derived[0].datum == "DATUM A"
    assert derived[0].property_name == "top_level"


# ---------------------------------------------------------------------------
# 2. Provider-normalized coordinate transform (§4)
# ---------------------------------------------------------------------------


def _large_render() -> RenderedImage:
    # A1 whole page at the 8 MP render cap: 3366 x 2378 px (as Phase 4E.2 saw),
    # larger than the provider's 1300x1300 budget so it is downscaled.
    return RenderedImage(
        page_uid="p", page_index=0, render_kind="page_overview",
        dpi=101.6, zoom=1.4118, clip=(0.0, 0.0, 2384.0, 1684.0),
        page_rect=(0.0, 0.0, 2384.0, 1684.0), page_width=2384.0, page_height=1684.0,
        rotation=0, cropbox=(0.0, 0.0, 2384.0, 1684.0),
        mediabox=(0.0, 0.0, 2384.0, 1684.0),
        img_width=3366, img_height=2378, image_bytes=b"", image_sha256="x",
    )


def test_provider_scale_matches_measured_phase4e2_factor():
    r = _large_render()
    expected = math.sqrt((1300.0 * 1300.0) / (3366.0 * 2378.0))
    assert r.provider_scale == pytest.approx(expected, rel=1e-6)
    # Phase 4E.2 measured ~0.46-0.48.
    assert 0.45 <= r.provider_scale <= 0.48


def test_provider_transform_reproduces_known_pdf_point():
    r = _large_render()
    for pdf_x, pdf_y in [(300.0, 400.0), (2384.0 - 5.0, 10.0), (1200.0, 900.0)]:
        px, py = r.pdf_to_provider_pixel(pdf_x, pdf_y)
        bx, by = r.provider_pixel_to_pdf(px, py)
        assert bx == pytest.approx(pdf_x, abs=0.5)
        assert by == pytest.approx(pdf_y, abs=0.5)


def test_render_space_mapping_is_the_wrong_transform_for_large_render():
    # The defect: mapping provider pixels with the render zoom alone is under-scaled.
    r = _large_render()
    px, py = r.pdf_to_provider_pixel(300.0, 400.0)
    wrong_x, _ = r.pixel_to_pdf(px, py)
    assert wrong_x < 200.0  # observed ~145 in Phase 4E.2


def test_small_crop_is_not_provider_scaled():
    r = RenderedImage(
        page_uid="p", page_index=0, render_kind="observation_extract",
        dpi=144.0, zoom=2.0, clip=(100.0, 100.0, 620.0, 620.0),
        page_rect=(0.0, 0.0, 2384.0, 1684.0), page_width=2384.0, page_height=1684.0,
        rotation=0, cropbox=(0.0, 0.0, 2384.0, 1684.0),
        mediabox=(0.0, 0.0, 2384.0, 1684.0),
        img_width=1040, img_height=1040, image_bytes=b"", image_sha256="y",
    )
    assert r.provider_scale == 1.0
    assert r.provider_pixel_to_pdf(100.0, 200.0) == (150.0, 200.0)


def test_validate_maps_provider_pixel_to_correct_pdf_point():
    r = _large_render()
    ctx = ValidationContext(page_uid="p", render=r, render_kind="page_overview")
    px, py = r.pdf_to_provider_pixel(300.0, 400.0)
    obj = {"observations": [{
        "observation_type": "visible_text", "text_seen": "BITI 7",
        "image_x": px, "image_y": py, "evidence_text": "label",
        "confidence": "high", "requires_further_inspection": False,
    }]}
    out = validate_observation_extraction(obj, ctx)
    assert len(out.observations) == 1
    obs = out.observations[0]
    assert obs.pdf_x == pytest.approx(300.0, abs=1.0)
    assert obs.pdf_y == pytest.approx(400.0, abs=1.0)
    # The provider-normalized mapping is explicitly approximate.
    assert obs.validation_note and "provider-normalized" in obs.validation_note


# ---------------------------------------------------------------------------
# 3. Truncated-response salvage (§5)
# ---------------------------------------------------------------------------


def test_salvage_extracts_only_complete_objects():
    text = (
        '{"observations": ['
        '{"observation_type": "visible_text", "text_seen": "A"}, '
        '{"observation_type": "visible_text", "text_seen": "B"}, '
        '{"observation_type": "visible_text", "text_seen": "C"'
    )
    got = salvage_truncated_objects(text)
    assert [o["text_seen"] for o in got] == ["A", "B"]


def test_salvage_empty_on_unparseable():
    assert salvage_truncated_objects("not json at all") == []
    assert salvage_truncated_objects("") == []


class _TruncatingProvider(VisualModelProvider):
    """Returns a truncated response for every request (finish_reason=length)."""

    kind = "scripted_fixture"
    name = "truncating"
    is_live = False

    def __init__(self, text: str):
        super().__init__(authorized=True)
        self._text = text

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            vision=True, supports_multiple_images=True, supports_json_schema=True,
            max_context_tokens=128000, max_output_tokens=4096,
            max_images_per_request=8, max_image_pixels=12_000_000,
        )

    def analyze(self, request):  # noqa: ANN001
        return VisionResponse(
            ok=True, transport_status=VRESP_INCOMPLETE, text=self._text,
            provider=self.kind, model="trunc", finish_reason="length",
            usage=VisionUsage(images=len(request.images)),
        )


def test_truncated_response_is_salvaged_but_not_counted_as_coverage(tmp_path):
    db, cfg, run_id, mapping, src = _setup(tmp_path, "run-4e3-trunc")
    truncated = (
        '{"observations": ['
        '{"observation_type": "visible_text", "text_seen": "BITI 7", '
        '"image_x": 300, "image_y": 400, "evidence_text": "mark", '
        '"confidence": "high", "requires_further_inspection": false}'
    )
    vc = VisualController(db, cfg, vision_config=_vcfg(),
                          provider=_TruncatingProvider(truncated))
    outcome = vc.run(run_id, phase="discovery")
    # Truncation is preserved and never claimed as full coverage.
    assert outcome.tasks_failed >= 1
    counts = db.conn.execute(
        "SELECT status, COUNT(*) n FROM visual_tasks WHERE visual_run_id=? GROUP BY status",
        (outcome.visual_run_id,),
    ).fetchall()
    statuses = {r["status"]: r["n"] for r in counts}
    assert statuses.get(VTASK_FAILED, 0) >= 1
    for row in db.conn.execute(
        "SELECT status FROM visual_coverage WHERE visual_run_id=?",
        (outcome.visual_run_id,),
    ):
        assert row["status"] != "full"
    # The complete observation before the truncation point was salvaged.
    salvaged = db.conn.execute(
        "SELECT COUNT(*) n FROM visual_observations WHERE visual_run_id=? "
        "AND validation_note LIKE '%salvaged%'",
        (outcome.visual_run_id,),
    ).fetchone()["n"]
    assert salvaged >= 1
    db.close()


# ---------------------------------------------------------------------------
# 4. Advisory false positive (value-conflict) (§6)
# ---------------------------------------------------------------------------


class _Pot:
    def __init__(self, category, evidence, target=None, requires=False, confidence="high"):
        self.category = category
        self.explanation_is = "x"
        self.evidence_text = evidence
        self.target_identifier = target
        self.requires_further_inspection = requires
        self.confidence = confidence


def test_concatenated_note_without_two_measurements_is_not_promoted():
    # The exact Phase 4E.2 false positive: two unrelated annotations joined with a
    # pipe, no two measured values.
    pot = _Pot(
        "conflicting_note",
        "Aukatexti: steypa C30/37, K20c200  |  K20c200 / K22c200 (klippt vid haegri brun)",
        requires=True,
    )
    q = qualify_potential(pot, has_coordinates=True)
    assert q.materialize is False


def test_genuine_numeric_note_conflict_is_still_promoted():
    pot = _Pot("conflicting_note", "plan shows 300 mm but the note says 350 mm",
               target="99999-TC-902-20000-3-ZZ-001")
    q = qualify_potential(pot, has_coordinates=True)
    assert q.materialize is True


def test_conflicting_dimension_with_two_measurements_is_promoted():
    pot = _Pot("conflicting_dimension", "dimension 2000 mm vs 2.0 m on the same wall")
    q = qualify_potential(pot, has_coordinates=True)
    assert q.materialize is True


def test_marker_conflict_promotion_is_unchanged():
    # The value-conflict gate must not affect identity/marker conflicts.
    pot = _Pot("conflicting_marker_target", "marker 1 vs 2", target="ZZ1", requires=True)
    q = qualify_potential(pot, has_coordinates=True)
    assert q.materialize is True


# ---------------------------------------------------------------------------
# 5. Controller-path numeric comparison from fragmented source observations §3
# ---------------------------------------------------------------------------


_SRC_ELEMENT = {
    "observation_type": "structural_member_identifier", "comparison_type": None,
    "element_identifier": "BITI 7", "property": None, "text_seen": "BITI 7",
    "unit": None, "image_x": 300, "image_y": 400,
    "evidence_text": "member mark BITI 7", "confidence": "high",
    "requires_further_inspection": False,
}
_SRC_VALUE = {
    "observation_type": "dimension", "comparison_type": None,
    "element_identifier": None, "property": None, "text_seen": "300 mm",
    "unit": "mm", "image_x": 300, "image_y": 470,
    "evidence_text": "value 300 mm printed below the mark", "confidence": "high",
    "requires_further_inspection": False,
}


def test_fragmented_source_dimension_is_different_comparable(tmp_path):
    db, vc, run_id, mapping, src, outcome = _run(
        tmp_path, "run-4e3-a1",
        source_obs=[_SRC_ELEMENT, _SRC_VALUE],
        target_obs=[_edim("BITI 7", "dimension", "350")],
        verdict=_verdict("consistent"),  # model wrongly says consistent
    )
    row = _comparison(db, outcome.visual_run_id)
    assert row["comparison_type"] == COMPARISON_TYPE_NUMERIC
    assert row["deterministic_outcome"] == DCMP_DIFFERENT
    assert row["comparison_state"] == CSTATE_MODEL_CONFLICT
    assert row["disagreement_status"] == DISAGREE_MODEL_VS_EVIDENCE
    db.close()


def test_fragmented_source_equivalent_units_is_equal_comparable(tmp_path):
    src_el = dict(_SRC_ELEMENT, element_identifier="SOJL A", text_seen="SOJL A")
    src_val = dict(_SRC_VALUE, text_seen="2000 mm")
    db, vc, run_id, mapping, src, outcome = _run(
        tmp_path, "run-4e3-b1",
        source_obs=[src_el, src_val],
        target_obs=[_edim("SOJL A", "dimension", "2.0", "m")],
        verdict=_verdict("consistent"),
    )
    row = _comparison(db, outcome.visual_run_id)
    assert row["deterministic_outcome"] == DCMP_EQUAL
    assert row["disagreement_status"] == DISAGREE_AGREE
    db.close()


def test_fragmented_source_different_elements_not_comparable(tmp_path):
    db, vc, run_id, mapping, src, outcome = _run(
        tmp_path, "run-4e3-c1",
        source_obs=[_SRC_ELEMENT, _SRC_VALUE],
        target_obs=[_edim("SOJL A", "dimension", "350")],
        verdict=_verdict("consistent"),
    )
    row = _comparison(db, outcome.visual_run_id)
    assert row["deterministic_outcome"] == DCMP_NOT_COMPARABLE
    db.close()


# ---------------------------------------------------------------------------
# 6. Prompt contract (§2)
# ---------------------------------------------------------------------------


def test_extraction_prompt_requires_single_stacked_observation():
    text = observation_extraction_user_prompt({"comparison_role": "source"})
    assert "as ONE observation" in text
    assert "stacked block" in text
    assert "CONCISE" in text


# ---------------------------------------------------------------------------
# 7. Truncation headroom
# ---------------------------------------------------------------------------


def test_output_budgets_include_reasoning_headroom():
    from bim_engine.constants import OUTPUT_TOKENS_BY_TASK, VTASK_OBSERVATION_EXTRACT, VTASK_PAGE_OVERVIEW
    assert OUTPUT_TOKENS_BY_TASK[VTASK_PAGE_OVERVIEW] >= 12288
    assert OUTPUT_TOKENS_BY_TASK[VTASK_OBSERVATION_EXTRACT] >= 8192


# ---------------------------------------------------------------------------
# 8. Element-embedded value normalisation (§3)
# ---------------------------------------------------------------------------


def test_element_literal_is_stripped_from_combined_value():
    assert strip_element_from_measurement("SOJL A 2.0 m", "SOJL A") == "2.0 m"
    assert strip_element_from_measurement("BITI 7 350 mm", "BITI 7") == "350 mm"
    assert strip_element_from_measurement("+5200 mm DATUM B", "YFIRBORD") == "+5200 mm DATUM B"


def test_strip_is_a_noop_when_remainder_is_not_a_measurement():
    # "SNID 1" is not a measurement -> keep the original label untouched.
    assert strip_element_from_measurement("SNID 1:50", "SNID 1") == "SNID 1:50"
    # No element identifier -> unchanged.
    assert strip_element_from_measurement("2.0 m", None) == "2.0 m"
    assert strip_element_from_measurement("2.0 m", "SOJL A") == "2.0 m"


def test_combined_value_still_equal_after_normalisation():
    # The Phase 4E.3 live B1 target form: element mark inside the value string.
    from bim_engine.visual_comparison import compare_observations, observation_from_validated

    src_obs = _vobs(observation_type="dimension", text_seen="2000 mm", unit="mm",
                    element_identifier="SOJL A", property_name="dimension",
                    comparison_type=COMPARISON_TYPE_NUMERIC, pdf_x=10.0, pdf_y=10.0)
    tgt_obs = _vobs(observation_type="structural_member_identifier",
                    text_seen="SOJL A 2.0 m", unit="m", element_identifier="SOJL A",
                    property_name="dimension", comparison_type=COMPARISON_TYPE_NUMERIC,
                    pdf_x=10.0, pdf_y=10.0)
    s = observation_from_validated(src_obs, page_uid="p", render_kind="crop",
                                   comparison_type=COMPARISON_TYPE_NUMERIC,
                                   element_identifier=src_obs.element_identifier,
                                   property_name=src_obs.property_name)
    t = observation_from_validated(tgt_obs, page_uid="p", render_kind="crop",
                                   comparison_type=COMPARISON_TYPE_NUMERIC,
                                   element_identifier=tgt_obs.element_identifier,
                                   property_name=tgt_obs.property_name)
    t.observed_label = strip_element_from_measurement(t.observed_label, t.element_identifier)
    result = compare_observations(s, t, comparison_type=COMPARISON_TYPE_NUMERIC)
    assert result.outcome == DCMP_EQUAL
