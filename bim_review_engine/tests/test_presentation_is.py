"""Icelandic presentation contract: exact wording and evidence preservation."""

from __future__ import annotations

from bim_engine import presentation_is as p
from bim_engine import report_pdf


EQUAL_REASON = (
    "deterministic comparison: the same element/property/direction resolves to "
    "equal values under a compatible unit basis (and datum basis where applicable)"
)


def test_equality_language_distinguishes_measurement_from_design_approval():
    assert p.comparison_state_label("comparable_equal") == "Samanburði lokið — gildi samsvara"
    assert p.human_review_heading() == "Takmarkanir og yfirferð verkfræðings"
    assert p.human_review_statement() == (
        "Niðurstaðan staðfestir samræmi tilgreindra mæligilda milli heimilda, "
        "en ekki réttmæti hönnunarinnar í heild."
    )


def test_engine_identifiers_have_distinct_icelandic_states():
    labels = {
        p.comparison_state_label(state)
        for state in (
            "comparable_equal",
            "comparable_different",
            "not_comparable",
            "model_claim_unsupported",
            "insufficient_evidence",
            "unresolved",
            "incomplete",
            "unknown",
        )
    }
    assert len(labels) == 8
    assert p.comparison_state_label("unresolved") != p.comparison_state_label(
        "comparable_equal"
    )
    assert p.comparison_state_label("insufficient_evidence") != p.comparison_state_label(
        "not_comparable"
    )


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


def test_finding_detail_localizes_only_the_marker_type_token():
    raw = "Á blaðinu X.pdf er merki „2“ (gerð: unknown) notað fyrir eitt mark."
    rendered = p.localize_finding_detail(raw)
    assert "(gerð: óþekkt)" in rendered
    assert "(gerð: unknown)" not in rendered
    assert "X.pdf" in rendered
    assert raw.endswith("eitt mark.")
