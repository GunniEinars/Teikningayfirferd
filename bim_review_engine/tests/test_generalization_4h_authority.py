"""GENERALIZATION-4H authority/coverage unit tests (no real corpus data)."""

from __future__ import annotations

from bim_engine.review_assistant import _comparison_claim_qualifier
from bim_engine.review_contract import _comparison_value_claim_signature


def _item(**overrides):
    item = {
        "element_identifier": "TYPELEVEL:U1",
        "property_name": "marked_element_extent",
        "direction": "horizontal",
        "comparison_state": "comparable_equal",
        "source_value_normalized": 2000.0,
        "target_value_normalized": 2000.0,
        "source_unit": "mm",
        "target_unit": "mm",
        "source_page_uid": "page-a",
        "target_page_uid": "page-b",
    }
    item.update(overrides)
    return item


def test_claim_signature_is_page_independent():
    first = _comparison_value_claim_signature(_item())
    second = _comparison_value_claim_signature(
        _item(source_page_uid="page-c", target_page_uid="page-d")
    )
    assert first == second


def test_claim_signature_separates_direction_and_value():
    base = _comparison_value_claim_signature(_item())
    vertical = _comparison_value_claim_signature(_item(direction="vertical"))
    changed = _comparison_value_claim_signature(
        _item(source_value_normalized=1900.0)
    )
    assert base != vertical
    assert base != changed


def test_claim_signature_fails_closed_without_identity():
    assert _comparison_value_claim_signature(_item(element_identifier=None)) is None
    assert _comparison_value_claim_signature(_item(property_name=None)) is None


def test_claim_qualifier_names_distinct_claims_and_type_level_scope():
    text = _comparison_claim_qualifier(
        {
            "current": 13,
            "distinct_claims": 5,
            "by_scope": {"type_level": 13},
        }
    )
    assert "5 ólíkum gildisviðföngum" in text
    assert "type_level" in text
    assert "sama líkamlega einingu" in text


def test_claim_qualifier_does_not_invent_a_distinct_count():
    assert (
        _comparison_claim_qualifier(
            {"current": 13, "distinct_claims": 13, "by_scope": {"type_level": 13}}
        )
        == " Allir eru á gerðarstigi (type_level) og staðfesta ekki að um sama "
        "líkamlega einingu sé að ræða."
    )
