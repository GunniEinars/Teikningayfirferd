"""EV-15B-3a — PDF limitations and execution status in English.

The golden was captured from the un-converted functions; ``locale="is"`` must reproduce
every branch byte for byte. English must render the same claims without Icelandic
letters. No database, drawing or network is used.
"""
from __future__ import annotations

import pytest

from tests._ev15b3a_cases import NAMES, run_case
from tests._msg_golden import ICELANDIC_ONLY, assert_matches_golden

GOLDEN = "ev15b3a_text_is.json"


@pytest.mark.parametrize("name", NAMES)
def test_icelandic_text_is_byte_identical(name):
    assert_matches_golden(GOLDEN, name, run_case(name))


@pytest.mark.parametrize("name", NAMES)
def test_english_text_has_no_icelandic_letters(name):
    produced = run_case(name, "en")
    assert produced
    for key, text in produced.items():
        if not text:
            continue  # an empty optional line / an absent callout
        assert not ICELANDIC_ONLY.search(text), f"{name}.{key}: {text!r}"


def test_english_limitations_keep_the_claims():
    base = "\n".join(run_case("limitations_base", "en").values())
    assert "reflects only what is recorded in the project database" in base
    assert "not an independent review of the drawings" in base
    assert "not equal to finding every possible inconsistency" in base
    assert "“exact” only when it comes from the PDF's text layer" in base
    assert "become confirmed contradictions only after human review" in base

    cross = "\n".join(run_case("limitations_cross_view_failed", "en").values())
    assert "The comparison between views of the same drawing failed" in cross
    assert "Engineering coverage is not complete" in cross
    assert "must be run again" in cross

    native = "\n".join(run_case("limitations_native_completed_refusals", "en").values())
    assert "does not confirm an individual physical element" in native
    assert "A refusal is not an approval" in native
    assert "not as a confirmed design defect" in native
    assert "engineering coverage is incomplete" in native

    provider = "\n".join(run_case("provider_lines_unknown_state", "en").values())
    assert "cannot be confirmed whether external AI was used" in provider
    assert "does not assert that" in provider

    verification = run_case("source_callout_root_unavailable", "en")["callout"]
    assert "SOURCE DATA NOT CONFIRMED" in verification
    assert "not an assertion that the files have changed" in verification


def test_english_execution_status_keeps_partial_coverage():
    failed = run_case("status_v2_failed", "en")
    assert failed["execution_label"] == "Failed - the engineering review did not complete"
    assert failed["coverage"] == "Partial coverage - the V2 run failed"

    partial = run_case("status_v1_failures_pages_failed", "en")
    assert "Completed with errors" in partial["execution_label"]
    assert "1 pages failed" in partial["coverage"]

    complete = run_case("status_plain_completed", "en")
    assert complete["execution_label"] == "Complete"
    assert complete["coverage"] == "Local analysis; engineering coverage not measured"

    gap = run_case("status_cross_view_gap_partial", "en")
    assert gap["coverage"].endswith(
        "Partial coverage - the visual analysis failed; the comparison between views failed"
    )
