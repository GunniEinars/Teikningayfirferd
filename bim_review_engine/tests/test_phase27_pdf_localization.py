"""Phase 27 — drawing-set reference report localization regression.

The Phase 26 defect was not a missing translation: the shared contract already
contained the Icelandic wording used by the GUI. The detailed PDF rendered two
persisted enum values directly. These tests exercise the production report
layout and the shared presentation contract so that the leak cannot return.
"""

from __future__ import annotations

import fitz

from bim_engine import presentation_is
from bim_engine.drawing_set_review import (
    CATEGORY_EVIDENCE_STATE,
    CATEGORY_ORDER,
    CATEGORY_TITLES_IS,
)
from bim_engine.report_pdf import (
    Fonts,
    ReportOptions,
    _Writer,
    _drawing_set_group_pairs,
    build_review_report_pdf,
)
from bim_engine.storage import Database
from tests.test_phase22_bridge import _seed

RAW_TOKENS = (
    "not_supplied",
    "supplied_exact",
    "supplied_variant_only",
    "ambiguous_multiple_supplied",
    "confirmed_package_observation",
    "confirmed_printed_observation_review_question",
    "ambiguous_identifier",
    "ambiguous_evidence",
    "open_review_question",
    "referenced_target_not_supplied",
    "referenced_identifier_variant_supplied",
    "target_resolution_incomplete",
)

AVAILABILITIES = (
    "supplied_exact",
    "supplied_variant_only",
    "ambiguous_multiple_supplied",
    "mixed",
    "unresolved",
    "not_supplied",
)


def _group(category: str, availability: str) -> dict:
    return {
        "category": category,
        "category_title_is": CATEGORY_TITLES_IS[category],
        "title_is": CATEGORY_TITLES_IS[category],
        "issue_key": "issue-stable-key",
        "target_drawing_identifiers": ["21031-TC-902-20200-3-20-002"],
        "target_availability": availability,
        "evidence_state": CATEGORY_EVIDENCE_STATE[category],
        "review_status": "unreviewed",
        "occurrence_count": 2,
        "source_drawing_count": 1,
        "checked_is": "Borið saman við skráð auðkenni allra teikninga í pakkanum.",
        "why_is": "Prentað auðkenni fannst ekki meðal skráðra teikninga.",
        "resolve_with_is": "Skilaskrá eða staðfesting á auðkenni þarf til.",
        "occurrences": [],
    }


def test_every_real_reference_enum_is_localized_in_user_fields():
    for category in CATEGORY_ORDER:
        for availability in AVAILABILITIES:
            pairs = dict(_drawing_set_group_pairs(_group(category, availability)))
            assert pairs["Staða marks"] == presentation_is.drawing_set_availability_label(
                availability
            )
            assert pairs["Sönnunargögn"] == presentation_is.drawing_set_evidence_label(
                CATEGORY_EVIDENCE_STATE[category]
            )
            assert pairs["Rýnistaða"] == "Órýnt"
            for label, value in pairs.items():
                assert not any(token in value for token in RAW_TOKENS), (label, value)
            assert pairs["Staða marks"] != availability
            assert pairs["Sönnunargögn"] != CATEGORY_EVIDENCE_STATE[category]


def test_unknown_reference_values_use_truthful_icelandic_fallbacks():
    assert presentation_is.drawing_set_availability_label("future_status") == (
        "Óþekkt staða marks"
    )
    assert presentation_is.drawing_set_evidence_label("future_evidence") == (
        "Óþekkt sönnunarstaða"
    )
    assert presentation_is.drawing_set_review_status_label("future_review") == (
        "Óþekkt rýnistaða"
    )


def test_technical_provenance_retains_the_raw_reference_values():
    """Raw enums may remain only in the explicitly labelled technical line."""
    pairs = dict(_drawing_set_group_pairs(_group("referenced_target_not_supplied", "not_supplied")))
    assert "not_supplied" not in pairs["Staða marks"]
    # The report's technical record is composed separately from the user fields.
    assert "confirmed_package_observation" not in " ".join(pairs.values())
    assert presentation_is.technical_label() == "Tæknileg skráning"


def test_pdf_reference_section_never_leaks_raw_enums(tmp_path):
    data_dir, run_id = _seed(tmp_path)
    out = tmp_path / "phase27-detailed.pdf"
    db = Database(data_dir / "bim_review.sqlite3")
    try:
        result = build_review_report_pdf(
            db,
            run_id,
            options=ReportOptions(
                scope="all",
                report_kind="detailed",
                template="verkis",
            ),
            output_path=out,
        )
    finally:
        db.close()

    assert result.page_count >= 1
    doc = fitz.open(out)
    try:
        pages = [doc[i].get_text() for i in range(doc.page_count)]
    finally:
        doc.close()
    full = "\n".join(pages)

    # The fixture creates a real not-supplied reference group.
    assert "Ekki í pakkanum" in full
    assert "Staðfest pakkaathugun" in full
    assert "Tæknileg skráning" in full
    assert "not_supplied" in full  # only inside the technical record
    assert "tæknilegt: category=referenced_target_not_supplied" in full
    assert "tæknilegt: target_availability=not_supplied" in full
    assert "tæknilegt: evidence_state=confirmed_package_observation" in full
    assert "tæknilegt: review_status=unreviewed" in full

    # Remove explicitly labelled technical record lines, then reject every raw
    # enum token in the remaining user-facing report text.
    user_facing_lines = [
        line
        for line in full.splitlines()
        if "tæknileg skráning" not in line.lower()
        and "tæknilegt:" not in line.lower()
        and "technical" not in line.lower()
    ]
    user_facing = "\n".join(user_facing_lines)
    for token in RAW_TOKENS:
        assert token not in user_facing, (token, user_facing[:500])


def test_original_source_identifiers_are_preserved_verbatim(tmp_path):
    data_dir, run_id = _seed(tmp_path)
    out = tmp_path / "phase27-identifiers.pdf"
    db = Database(data_dir / "bim_review.sqlite3")
    try:
        build_review_report_pdf(
            db,
            run_id,
            options=ReportOptions(scope="all", report_kind="detailed"),
            output_path=out,
        )
    finally:
        db.close()
    doc = fitz.open(out)
    try:
        full = "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()
    assert "77031-TC-902-20200-3-20-002" in full
    assert "77031-TC-902-20000-1-00-A41" in full


def test_pdf_preserves_approved_typography(monkeypatch):
    monkeypatch.delenv("BIM_REPORT_FONT", raising=False)
    writer = _Writer(Fonts())
    writer.new_page()
    line = "Samanburði lokið — gildi samsvara · → ≤ ≥ „próf“ …"
    writer.text(line, size=10)
    writer.heading("Takmarkanir og yfirferð verkfræðings", size=11)
    text = writer.doc[0].get_text()
    assert line in text
    assert "Takmarkanir og yfirferð verkfræðings" in text
    writer.doc.close()
