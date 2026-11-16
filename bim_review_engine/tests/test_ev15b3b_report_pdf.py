"""EV-15B-3b — the standard report fixtures in Icelandic and English.

Icelandic: the extracted text of both report kinds is byte-identical to the golden
captured before the conversion (clock/run-id tokens normalised). English: the
technical body, comparison tables and finding-group headings render English while
the sections owned by later slices stay as they are.
"""
from __future__ import annotations

import json

import fitz

from bim_engine import report_pdf as rp
from tests._ev15b3b_capture import _report_cases
from tests._msg_golden import GOLDEN_DIR
from tests.test_phase5d_report import _populated_db

GOLDEN = "ev15b3b_report_is.json"
GENERATED_AT = "2026-01-01T00:00:00+00:00"


def _pdf_text(path) -> str:
    doc = fitz.open(path)
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def test_icelandic_report_text_is_unchanged(tmp_path):
    expected = json.loads((GOLDEN_DIR / GOLDEN).read_text(encoding="utf-8"))
    produced = _report_cases(tmp_path)
    assert set(produced) == set(expected)
    for name, pages in expected.items():
        assert produced[name], name
        assert produced[name] == pages, f"Icelandic report text changed: {name}"


def _comparison_item(**over) -> dict:
    item = {
        "comparison_id": 1,
        "comparison_state": "comparable_equal",
        "outcome": "equal_comparable",
        "evidence_authority": "verified_native",
        "comparison_type": "numeric_measurement",
        "element_identifier": "E-1",
        "property_name": "concrete_cover",
        "direction": "horizontal",
        "reason": (
            "deterministic comparison: the same element/property/direction resolves to "
            "equal values under a compatible unit basis (and datum basis where applicable)"
        ),
        "source_value_raw": "40 mm",
        "target_value_raw": "40 mm",
        "source_value_normalized": 40.0,
        "target_value_normalized": 40.0,
        "source_evidence": {"raw_value": "40 mm", "value": 40.0, "unit": "mm"},
        "target_evidence": {"raw_value": "40 mm", "value": 40.0, "unit": "mm"},
        "source_side": {"location": {"status": "exact", "point": {"x": 1.5, "y": 2.5}}},
        "target_side": {"location": {"status": "exact", "point": {"x": 3.5, "y": 4.5}}},
    }
    item.update(over)
    return item


def _comparison_report(tmp_path, locale: str):
    db, _cfg, _src, _sheet, _puid, _ids = _populated_db(tmp_path)
    try:
        data = rp.collect_report_data(
            db,
            "run-1",
            rp.ReportOptions(
                scope="all", locale=locale, include_evidence=False,
                generated_at=GENERATED_AT,
            ),
        )
    finally:
        db.close()
    current = _comparison_item()
    different = _comparison_item(
        comparison_id=2,
        comparison_state="comparable_different",
        outcome="different_comparable",
        target_value_raw="50 mm",
        target_value_normalized=50.0,
        target_evidence={"raw_value": "50 mm", "value": 50.0, "unit": "mm"},
    )
    stale = _comparison_item(
        comparison_id=3,
        comparison_state="comparable_different",
        outcome="different_comparable",
        machine_stale=True,
        machine_stale_reason="source_content_changed",
    )
    data["comparisons"] = {
        "count": 3,
        "items": [current, different, stale],
        "stale_count": 1,
        "distinct_current_claims": 2,
        "by_current_scope": {"type_level": 2},
        "by_current_state": {"comparable_equal": 1, "comparable_different": 1},
        "pair_coverage": {},
    }
    data["observations"] = {"count": 0, "requires_further_inspection": 0}
    options = rp.ReportOptions(
        scope="all", locale=locale, include_evidence=False, generated_at=GENERATED_AT
    )
    doc = rp.render_report(data, options, rp.Fonts(), None)
    path = tmp_path / f"comparison-{locale}.pdf"
    doc.save(str(path))
    doc.close()
    return " ".join(_pdf_text(path).split())


def test_english_comparison_body_is_english(tmp_path):
    text = _comparison_report(tmp_path, "en")
    assert "Comparisons and visual evidence" in text
    assert "Comparison complete — values correspond (1)" in text
    assert "Possible difference — requires review (1)" in text
    assert "Result and authority" in text
    assert "Limitations and engineering review" in text
    assert "STALE — not confirmed in the current analysis" in text
    assert "Stale comparisons — not confirmed in the current analysis (1)" in text
    assert "No findings fell within the selected scope" not in text
    # The Icelandic counterparts are gone from the converted sections.
    for icelandic in (
        "Samanburðir og sjónræn sönnunargögn",
        "Niðurstaða og heimild",
        "Staða gagnanna",
        "Úreltir samanburðir",
        "Takmarkanir og yfirferð verkfræðings",
    ):
        assert icelandic not in text, icelandic


def test_icelandic_comparison_body_is_unchanged_wording(tmp_path):
    text = _comparison_report(tmp_path, "is")
    assert "Samanburðir og sjónræn sönnunargögn" in text
    assert "Samanburði lokið — gildi samsvarar (1)" not in text
    assert "Samanburði lokið — gildi samsvara (1)" in text
    assert "Mögulegur munur — krefst yfirferðar (1)" in text
    assert "Niðurstaða og heimild" in text
    assert "ÚRELDT — ekki staðfest í núverandi greiningu" in text
    assert "Allir 3 vistaðir samanburðir eru hluti af gagnagrunninum." in text
    assert " 1 þeirra er úreltur og er aðeins sýndur í sérstökum sögukafla" in text


def _coverage_report(tmp_path, locale: str) -> str:
    db, _cfg, _src, _sheet, _puid, _ids = _populated_db(tmp_path)
    try:
        data = rp.collect_report_data(
            db,
            "run-1",
            rp.ReportOptions(
                scope="all", locale=locale, include_evidence=False,
                generated_at=GENERATED_AT,
            ),
        )
    finally:
        db.close()
    data["analysis_coverage"] = {
        "pages_total": 2,
        "pages_evaluated": 2,
        "overall_status": "completed",
        "extraction": {"extracted": 2, "alternative_required": 1},
        "identity_coverage": {
            "resolved_pages": 2, "ambiguous_pages": 0, "unresolved_pages": 0,
        },
        "engineering_evidence": {
            "annotations_total": 3, "annotations_supported": 2,
            "annotations_ambiguous": 1, "annotations_observed": 0,
            "annotations_refused": 0, "annotations_partial": 0,
            "qualified_geometric_spans": 2,
            "pages_with_qualified_geometric_span": 1,
            "qualified_semantic_subjects": 1,
            "annotations_geometry_first_applied": 2,
            "annotations_scale_contradicted": 1,
        },
        "measurement_subject_coverage": {
            "subject_class_counts": {"grid_axis_span": 1, "feature_span": 2},
            "withheld_observations": 1,
            "withheld_by_reason": {
                "annotation_geometry_selection_value_dependent": 1
            },
        },
        "ocr_documentary_coverage": {
            "candidates_total": 2, "pages_with_candidates": 1,
            "corroborated_total": 1, "not_present_total": 1,
        },
        "ocr_documentary_qualification": {
            "qualified_total": 2, "qualified_observations": 1,
        },
        "dimension_chain_coverage": {
            "qualified_chains": 2, "pages_applicable": 1, "consistent_exact": 1,
            "consistent_within_rounding": 0, "arithmetic_disagreements": 1,
            "raster_qualified_chains": 1,
        },
        "foundation_pad_coverage": {
            "completed_checks": 1, "type_definitions": 1, "occurrences": 1,
            "consistent": 0, "inconsistent": 1,
        },
        "opening_schedule_coverage": {
            "completed_checks": 1, "schedule_pages": 1, "types_defined": 1,
            "consistent": 1, "inconsistent": 0,
        },
        "opening_property_coverage": {
            "completed_checks": 1, "observations": 2, "schedule_pages": 1,
            "hole_pages": 1, "distinct_claims": 1, "consistent": 1,
            "inconsistent": 0, "incompatible_basis_pairs": 1,
            "incompatible_basis_claims": 1,
        },
        "level_consistency_coverage": {
            "completed_checks": 1, "pages_with_level_sets": 1,
            "consistent": 1, "inconsistent": 0,
        },
        "limitations": [
            "fyrsta takmörkun", "önnur", "þriðja", "fjórða", "fimmta", "sjötta",
        ],
    }
    options = rp.ReportOptions(
        scope="all", locale=locale, include_evidence=False, generated_at=GENERATED_AT
    )
    doc = rp.render_report(data, options, rp.Fonts(), None)
    path = tmp_path / f"coverage-{locale}.pdf"
    doc.save(str(path))
    doc.close()
    return " ".join(_pdf_text(path).split())


def test_coverage_branch_sentences_in_both_languages(tmp_path):
    is_dir = tmp_path / "is"
    en_dir = tmp_path / "en"
    is_dir.mkdir()
    en_dir.mkdir()
    icelandic = _coverage_report(is_dir, "is")
    for phrase in (
        "Metnar síður: 2 af 2 blaðsíðum metnar.",
        "Víddarákvarðanir: 3 skráðar; 2 studdar, 1 tvíræðar",
        "Þar af grid-ásviðföng: 1; samanburðir úr þeim eru ekki skráðir",
        "Eiginleikaviðföng (mæld bil án einingarákvörðunar): 2.",
        "viðfangsefnum var haldið eftir; þar af 1 vegna þess að prentað gildi stýrði vali á rúmfræði",
        "2 viðfangsefni byggja á rúmfræðilegri samsvörun",
        "1 prentuð gildi stangast á við óháð mælda lengd",
        "Núll tillögur er ekki hrein verkfræðileg yfirferð.",
        "OCR-ráðgefandi tilvísanir í teikningatexta: 2 á 1 síðum",
        "OCR-tilvísanir sem uppfylla endurtekna athugun: 2 á 1 athugunum.",
        "Samfelld víddarkeðja: 2 keðja athuguð á 1 blaðsíðum",
        "1 keðjur rasterhæfðar úr skönnuðum teikningum",
        "Undirstöðugerð á grunnmynd: 1 gerðir og 1 staðsetningar skilgreindar",
        "Hurða- og gluggategundir: 1 skráningarsíða og 1 skráðar tegundir",
        "Hurða- og gluggaeiginleikar: 2 mælingar á 1 skráningarsíðu og 1 gatmálsblaði",
        "GK-hæðarsamræmi milli teikninga: 1 blaðsíður með GK-hæðarsett",
        "Takmarkanir greiningar: fyrsta takmörkun; önnur; þriðja; fjórða; fimmta og 1 til viðbótar.",
    ):
        assert phrase in icelandic, phrase

    english = _coverage_report(en_dir, "en")
    for phrase in (
        "Pages evaluated: 2 of 2 pages evaluated.",
        "Dimension readings: 3 recorded; 2 supported, 1 ambiguous",
        "Of these, grid-axis subjects: 1; comparisons from them are not recorded",
        "Feature subjects (measured spans without element determination): 2.",
        "Zero suggestions is not a clean engineering review.",
        "OCR advisory references in drawing text: 2 on 1 pages",
        "OCR references that meet the repeated observation test: 2 across 1 observations.",
        "Continuous dimension chain: 2 chains examined on 1 pages",
        "raster-qualified from scanned drawings",
        "Foundation type on the plan: 1 types and 1 locations defined",
        "Door and window types: 1 schedule pages and 1 defined types",
        "Door and window properties: 2 measurements on 1 schedule pages and 1 hole-dimension pages",
        "GK level agreement between drawings: 1 pages with GK level sets",
        "Analysis limitations: fyrsta takmörkun; önnur; þriðja; fjórða; fimmta and 1 more.",
    ):
        assert phrase in english, phrase
    for icelandic_phrase in (
        "Metnar síður:",
        "Víddarákvarðanir:",
        "Núll tillögur er ekki hrein verkfræðileg yfirferð.",
        "Undirstöðugerð á grunnmynd:",
        "GK-hæðarsamræmi milli teikninga:",
    ):
        assert icelandic_phrase not in english, icelandic_phrase
