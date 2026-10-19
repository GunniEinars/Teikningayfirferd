"""Icelandic presentation contract: exact wording and evidence preservation."""

from __future__ import annotations

from bim_engine import presentation_is as p
from bim_engine import report_pdf
from bim_engine.constants import (
    COMPARISON_OUTCOMES,
    COMPARISON_STATES,
    COMPARISON_TYPES,
    DETERMINISTIC_COMPARISON_OUTCOMES,
    MARKER_KINDS,
    RESOLUTION_STATES,
)


EQUAL_REASON = (
    "deterministic comparison: the same element/property/direction resolves to "
    "equal values under a compatible unit basis (and datum basis where applicable)"
)


def test_equality_language_distinguishes_measurement_from_design_approval():
    assert p.comparison_state_label("comparable_equal") == "Samanburði lokið — gildi samsvara"
    assert p.human_review_heading() == "Takmarkanir og yfirferð verkfræðings"
    assert p.human_review_statement() == (
        "Niðurstaðan staðfestir samræmi tilgreindra skráðra gilda milli heimilda, "
        "en ekki réttmæti hönnunarinnar í heild."
    )


def test_every_real_engine_state_has_a_distinct_icelandic_label():
    labels = {p.comparison_state_label(state) for state in COMPARISON_STATES}
    assert len(labels) == len(COMPARISON_STATES) == 8
    for state in COMPARISON_STATES:
        label = p.comparison_state_label(state)
        assert not label.startswith("Óskilgreint"), state
    assert p.comparison_state_label("insufficient_evidence") != p.comparison_state_label(
        "not_comparable"
    )
    assert p.comparison_state_label(
        "conflicting_source_observations"
    ) != p.comparison_state_label("model_verdict_conflicts_with_evidence")
    assert p.comparison_state_label("incomplete_or_failed") != p.comparison_state_label(
        "comparable_equal"
    )
    assert p.comparison_group_key("conflicting_source_observations") == "different"
    assert p.comparison_group_key(
        "model_verdict_conflicts_with_evidence"
    ) == "unresolved"
    assert p.comparison_group_key("incomplete_or_failed") == "incomplete"


def test_every_real_marker_kind_is_mapped_without_losing_the_kind():
    expected = {
        "section": "snið",
        "detail": "deili",
        "elevation": "hæð",
        "view": "sýn",
        "unknown": "óþekkt",
    }
    for kind in MARKER_KINDS:
        raw = f"Á blaðinu X.pdf er merki „2“ (gerð: {kind}) notað."
        rendered = p.localize_finding_detail(raw)
        assert f"(gerð: {expected[kind]})" in rendered, kind


def test_real_basis_outcome_and_property_identifiers_are_mapped():
    assert p.comparison_value_label("native_text_axis_span") == "staðbundið bil á ás"
    assert p.comparison_value_label("native_tagged_dimension_chain") == (
        "merkt víddarkeðja úr upprunatexta"
    )
    assert p.comparison_outcome_label("contradiction") == "Mögulegt misræmi"
    assert p.comparison_outcome_label("consistent") == "Samhljóða"
    assert p.comparison_type_label("drawing_view_identifier") == (
        "Auðkenni teikningasýnar"
    )
    assert p.property_label("measurement") == "Mæling"
    assert p.property_label("measured_extent_along_annotation_axis") == (
        "Mælt bil með merkingu"
    )


def test_mixed_english_with_an_icelandic_token_does_not_pass_as_localized():
    mixed = "The measured value on Þak plan differs from the target"
    assert p.is_likely_english(mixed)
    assert p.localize_reason(mixed) == p._data()["fallbacks"]["reason"]
    assert p.localize_reason_or_none(mixed) is None


def test_deterministic_reason_is_rendered_in_icelandic_without_mutating_source():
    original = EQUAL_REASON
    rendered = p.localize_reason(original)
    assert "deterministic comparison" not in rendered.lower()
    assert "Vélrænn samanburður" in rendered
    assert original == EQUAL_REASON


def test_unknown_english_reason_uses_truthful_icelandic_fallback():
    raw = "the readings share an element/property slot but the rule refused them"
    rendered = p.localize_reason(raw)
    assert "the readings" not in rendered.lower()
    assert "tæknilegri skráningu" in rendered
    assert p.localize_reason_or_none(raw) is None


def test_icelandic_legacy_reason_is_preserved_verbatim():
    legacy = "Vélræn skýring sem var skráð í eldri útgáfu."
    assert p.localize_reason(legacy) == legacy


def test_dimension_reasons_are_composed_from_controlled_clauses():
    raw = (
        "the assigned local view declaration 1:10 is used for this annotation; "
        "printed value is centred on a real dimension line with termination geometry "
        "at both boundaries and the drawn span agrees with a scale declared on the "
        "same sheet; the printed value is the value source"
    )
    rendered = p.localize_dimension_reason(raw)
    assert rendered is not None
    assert "local view declaration" not in rendered
    assert "Staðbundin sýnaryfirlýsing 1:10" in rendered
    assert "víddarlínu" in rendered
    assert "gildisheimildin" in rendered


def test_unmapped_dimension_clause_returns_none_for_explicit_technical_detail():
    raw = "the assigned local view declaration 1:10 is used for this annotation; an unmapped new clause"
    assert p.localize_dimension_reason(raw) is None


def test_report_comparison_detail_uses_localized_status_and_reason():
    item = {
        "comparison_state": "comparable_equal",
        "outcome": "equal_comparable",
        "evidence_authority": "verified_native",
        "element_identifier": "Botnplötur að neðan",
        "property_name": "concrete_cover",
        "direction": "not_applicable",
        "reason": EQUAL_REASON,
        "source_value_raw": "40 mm",
        "target_value_raw": "40 mm",
        "source_value_normalized": 40.0,
        "target_value_normalized": 40.0,
        "source_evidence": {"raw_value": "40 mm", "value": 40.0, "unit": "mm"},
        "target_evidence": {"raw_value": "40 mm", "value": 40.0, "unit": "mm"},
        "source_side": {"location": {"status": "exact", "point": {"x": 1, "y": 2}}},
        "target_side": {"location": {"status": "exact", "point": {"x": 3, "y": 4}}},
    }
    rows = dict(report_pdf._cmp_detail_pairs(item))
    assert "Samanburði lokið — gildi samsvara" in rows["Niðurstaða og heimild"]
    assert "deterministic comparison" not in rows["Skráð skýring"].lower()
    assert "Vélrænn samanburður" in rows["Skráð skýring"]
    assert "Takmarkanir og yfirferð verkfræðings" in rows
    assert "réttmæti hönnunarinnar" in rows["Takmarkanir og yfirferð verkfræðings"]
    technical = rows["Tæknileg skráning"]
    assert "property_name=concrete_cover" in technical
    assert "comparison_state=comparable_equal" in technical
    assert "concrete_cover" not in rows["Eining / þáttur"]


def test_pdf_technical_record_retains_an_unmapped_raw_reason():
    raw = "a future engine explanation about source and target values"
    item = {
        "comparison_state": "comparable_equal",
        "comparison_type": "numeric_measurement",
        "outcome": "equal_comparable",
        "evidence_authority": "verified_native",
        "element_identifier": "Súla",
        "property_name": "concrete_cover",
        "reason": raw,
        "source_side": {},
        "target_side": {},
    }
    rows = dict(report_pdf._cmp_detail_pairs(item))
    assert f"reason={raw}" in rows["Tæknileg skráning"]


def test_finding_detail_localizes_only_the_marker_type_token():
    raw = "Á blaðinu X.pdf er merki „2“ (gerð: unknown) notað fyrir eitt mark."
    rendered = p.localize_finding_detail(raw)
    assert "(gerð: óþekkt)" in rendered
    assert "(gerð: unknown)" not in rendered
    assert "X.pdf" in rendered
    assert raw.endswith("eitt mark.")


def test_management_subject_rows_do_not_collapse_unresolved_into_not_comparable():
    def item(state, element):
        return {
            "comparison_state": state,
            "element_identifier": element,
            "property_name": "concrete_cover",
            "source_side": {},
            "target_side": {},
        }

    rows = report_pdf._comparison_subject_rows(
        {
            "items": [
                item("comparable_equal", "Súla"),
                item("not_comparable", "Súla"),
                item("model_verdict_conflicts_with_evidence", "Súla"),
                item("incomplete_or_failed", "Súla"),
                item("insufficient_evidence", "Súla"),
            ]
        }
    )
    row = rows[0]
    assert row["equal"] == 1
    assert row["not_comparable"] == 1
    assert row["unresolved"] == 1
    assert row["incomplete"] == 2
    assert row["not_comparable"] + row["unresolved"] + row["incomplete"] == 4


def test_identifier_equality_uses_identifier_wording_not_measurement_wording():
    item = {
        "comparison_state": "comparable_equal",
        "comparison_type": "drawing_view_identifier",
        "outcome": "equal_comparable",
        "evidence_authority": "verified_native",
        "element_identifier": "Sýn A",
        "property_name": "referenced_target",
        "reason": EQUAL_REASON,
        "source_side": {},
        "target_side": {},
    }
    rows = dict(report_pdf._cmp_detail_pairs(item))
    assert "Mæligildi" not in rows["Takmarkanir og yfirferð verkfræðings"]
    assert "auðkenni" in rows["Takmarkanir og yfirferð verkfræðings"].lower()


def test_every_engine_vocabulary_value_has_an_explicit_icelandic_mapping():
    for state in COMPARISON_STATES:
        assert not p.comparison_state_label(state).startswith("Óskilgreint")
    for kind in MARKER_KINDS:
        assert "(gerð: %s)" % p._data()["marker_types"][kind]
        assert p._data()["marker_types"][kind] != "óþekkt" or kind == "unknown"
    for comparison_type in COMPARISON_TYPES:
        assert p.comparison_type_label(comparison_type) != comparison_type
    for outcome in COMPARISON_OUTCOMES + DETERMINISTIC_COMPARISON_OUTCOMES:
        assert p.comparison_outcome_label(outcome) != outcome
    for state in RESOLUTION_STATES:
        assert p.reference_status_label(state) != state


def test_real_dimension_property_statuses_are_mapped():
    for value in (
        "none",
        "geometric_extent_only",
        "ambiguous_geometry",
        "type_level_note_binding",
        "supported",
        "observed",
    ):
        assert p.property_status_label(value) != value


def test_real_reference_refusal_reasons_are_localized():
    assert p.localize_reason(
        "no printed target view heading equals callout label '2'"
    ) == "Engin prentuð marksýnarheiti samsvarar kallmerkinu „2“."
    assert p.localize_reason(
        "the printed target drawing is not present in this collection"
    ) == "Prentuð markteikning er ekki í þessu safni."


def test_identifier_difference_uses_identifier_wording_not_measurement_wording():
    item = {
        "comparison_state": "comparable_different",
        "comparison_type": "drawing_view_identifier",
        "outcome": "different_comparable",
        "evidence_authority": "verified_native",
        "element_identifier": "Sýn A",
        "property_name": "referenced_target",
        "reason": "the readings share an element/property slot but the rule refused them",
        "source_side": {},
        "target_side": {},
    }
    rows = dict(report_pdf._cmp_detail_pairs(item))
    note = rows["Takmarkanir og yfirferð verkfræðings"].lower()
    assert "auðkenni" in note
    assert "mæligildin" not in note


def test_icelandic_of_is_not_mistaken_for_english():
    text = "Steypuhulan er of þunn miðað við kröfur"
    assert not p.is_likely_english(text)
    assert p.localize_reason(text) == text


def test_source_conflict_is_a_difference_not_a_refusal():
    assert p.comparison_group_key("conflicting_source_observations") == "different"
    item = {
        "comparison_state": "conflicting_source_observations",
        "element_identifier": "Súla",
        "property_name": "concrete_cover",
        "source_side": {},
        "target_side": {},
    }
    row = report_pdf._comparison_subject_rows({"items": [item]})[0]
    assert row["different"] == 1
    assert row["not_comparable"] == 0


def test_remaining_dimension_reference_vocabulary_is_mapped():
    assert p.scale_authority_label("drawing_identity") != "drawing_identity"
    assert p.element_type_label("unclassified") == "Óflokkuð eining"
    assert p.direction_label("unknown") == "Óþekkt stefna"
    assert p.scope_kind_label("general") == "Almennt"
    assert p.property_status_label("geometric_extent_only") == "Aðeins rúmfræðilegt bil"


def test_aggregate_group_notes_are_not_measurement_only():
    equal = p.comparison_group_note("equal")
    assert "mæligildi" not in equal.lower()
    assert "skráðum gildum" in equal.lower()
    assert "upprunagögn" in p.comparison_group_note("different").lower()
    assert "sönnun" in p.comparison_group_note("unresolved").lower()
    assert "mistókst" in p.comparison_group_note("incomplete").lower()


def test_legacy_normalized_states_and_v1_properties_are_mapped():
    assert p.comparison_state_label("source_conflict") != "Óskilgreint: source_conflict"
    assert p.comparison_group_key("source_conflict") == "different"
    assert p.comparison_group_key("evaluation_error") == "incomplete"
    assert "upprunagögn" in p.comparison_note("source_conflict").lower()
    assert "mistókst" in p.comparison_note("evaluation_error").lower()
    for prop, expected in (
        ("depth", "Dýpt"),
        ("top_level", "Efsta hæð"),
        ("drawing_number", "Teikninganúmer"),
    ):
        assert p.property_label(prop) == expected


def test_plan_scope_kind_is_localized():
    assert p.scope_kind_label("plan") == "Grunnmynd"


def test_identifier_difference_note_uses_identifier_wording():
    note = p.comparison_note("comparable_different", measurement=False).lower()
    assert "auðkenni" in note
    assert "mæligildin" not in note
