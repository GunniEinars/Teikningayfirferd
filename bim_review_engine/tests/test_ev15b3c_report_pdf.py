"""EV-15B-3c — the standard report fixtures in Icelandic and English.

Icelandic: the extracted text of both report kinds is byte-identical to the golden
captured before the conversion (clock/run-id tokens normalised). English: the
cover, issue groups, package review and finding/evidence blocks render English
while the AI, accountability and management narrative stay for later slices.
"""
from __future__ import annotations

import json

import fitz

from bim_engine import report_pdf as rp
from tests._ev15b3a_capture import _report_cases
from tests._msg_golden import GOLDEN_DIR
from tests.test_phase5d_report import _populated_db

GOLDEN = "ev15b3c_report_is.json"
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


def _inject_issue_and_package(data: dict) -> None:
    included = list(data.get("included") or [])
    assert len(included) >= 2
    first, second = included[0], included[1]
    first["evidence"] = {
        "source_locations": [
            {
                "location": {"status": "exact", "source_text": "40 mm"},
                "pdf": {"rel_path": "a.pdf", "available": True},
                "drawing_identifier": "A-101",
                "page_index": 0,
                "evidence_role": "evidence",
                "observed_evidence": True,
            }
        ],
        "target_locations": [
            {
                "location": {"status": "sheet_only"},
                "pdf": {"rel_path": "b.pdf", "available": False},
                "drawing_identifier": "A-102",
                "page_index": 1,
                "evidence_role": "target_reference",
                "observed_evidence": False,
                "reference_resolution": {
                    "status": "missing",
                    "label_is": "Verkefnanúmer passar ekki (hugsanleg prentvilla)",
                    "label_en": "Project number does not match (possible printing error)",
                    "pdf_available": False,
                },
            }
        ],
    }
    for item in (first, second):
        item["issue_key"] = "rule:1"
        item["issue_occurrence_count"] = 2
    group = {
        "issue_key": "rule:1",
        "member_keys": [
            f"{first['kind']}:{first['finding_id']}",
            f"{second['kind']}:{second['finding_id']}",
        ],
        "occurrence_count": 2,
        "subject_is": "Efni",
        "subject_en": "Subject",
        "title_is": "Titill",
        "title_en": "Title",
        "category": "conflicting_marker_target",
        "issue_class": "engineering",
        "affected_drawing_count": 1,
        "affected_source_documents": ["a.pdf"],
        "review_state": "unreviewed",
        "current_count": 2,
        "stale_count": 0,
    }
    data["finding_issue_groups"] = [group]
    data["issue_group_by_key"] = {"rule:1": group}
    data["inventory"] = {
        "document_role_summary": {"compiled_or_repeated_candidate": 1}
    }
    data["drawing_set_review"] = {
        "available": True,
        "counts": {
            "supplied_drawings": 1,
            "evaluated_reference_records": 2,
            "review_groups": 1,
            "references_needing_review": 1,
            "distinct_targets_not_supplied": 1,
            "not_supplied_location_count": 1,
            "ambiguous_reference_records": 0,
            "target_view_not_located_records": 0,
            "source_view_unresolved_records": 0,
            "accounted_reference_records": 2,
            "printed_reference_records": 2,
            "callout_reference_records": 1,
            "other_printed_reference_records": 1,
            "references_resolved_total": 1,
            "view_links_admitted": 1,
        },
        "categories": [
            {
                "category": "missing_target",
                "title_is": "Tegund",
                "title_en": "Type",
                "description_is": "Lýsing",
                "description_en": "Description",
                "group_count": 1,
                "occurrence_count": 1,
                "source_drawing_count": 1,
                "distinct_target_count": 1,
            }
        ],
        "groups": [
            {
                "title_is": "Hópur",
                "title_en": "Group",
                "category": "missing_target",
                "category_title_is": "Tegund",
                "category_title_en": "Type",
                "issue_key": "ref:A-101",
                "target_drawing_identifiers": ["A-201"],
                "target_availability": "not_supplied",
                "occurrence_count": 1,
                "source_drawing_count": 1,
                "evidence_state": "open_review_question",
                "review_status": "unreviewed",
                "checked_is": "Athugað",
                "checked_en": "Checked",
                "why_is": "Af hverju",
                "why_en": "Why",
                "resolve_with_is": "Hvað þarf",
                "resolve_with_en": "What is needed",
                "occurrences": [
                    {
                        "reference_id": "r1",
                        "printed_reference": "A-201",
                        "source": {
                            "drawing_identifier": "A-101",
                            "rel_path": "a.pdf",
                            "page_index": 0,
                            "heading": "View",
                        },
                        "target": {"drawing_identifier": "A-201"},
                    }
                ],
            }
        ],
    }


def _render(tmp_path, locale: str, kind: str = "detailed", inject: bool = True):
    db, _cfg, _src, _sheet, _puid, _ids = _populated_db(tmp_path / locale)
    try:
        data = rp.collect_report_data(
            db,
            "run-1",
            rp.ReportOptions(
                scope="all", locale=locale, include_evidence=False,
                include_history=True, generated_at=GENERATED_AT,
            ),
        )
    finally:
        db.close()
    if inject:
        _inject_issue_and_package(data)
    options = rp.ReportOptions(
        scope="all", locale=locale, include_evidence=False, include_history=True,
        report_kind=kind, generated_at=GENERATED_AT,
    )
    doc = rp.render_report(data, options, rp.Fonts(), None)
    path = tmp_path / f"{kind}-{locale}.pdf"
    doc.save(str(path))
    doc.close()
    return " ".join(_pdf_text(path).split()), path


def test_english_cover_and_finding_blocks_are_english(tmp_path):
    text, path = _render(tmp_path, "en")
    for phrase in (
        "Report property",
        "Report revision",
        "Report date",
        "Analysis ID (run)",
        "Reported by",
        "Number of drawing files",
        "Findings in the report",
        "Mechanical result - Phase 3",
        "Category - mechanical",
        "Severity - mechanical",
        "Evidence quality - mechanical",
        "Review status - human",
        "Evidence (locations and references)",
        "Exact location - PDF text layer",
        "no PDF",
        "Review history",
        "Unreviewed",
    ):
        assert phrase in text, phrase
    for icelandic in (
        "Skýrslueiginleiki",
        "Verknúmer:",
        "Flokkur - vélræn",
        "Alvarleiki - vélræn",
        "Yfirferðarstaða - mannleg",
        "Sönnunargögn (staðsetningar og tilvísanir)",
        "Mannleg yfirferð",
        "Söguskrá yfirferðar",
    ):
        assert icelandic not in text, icelandic
    doc = fitz.open(path)
    try:
        assert doc.xref_get_key(doc.pdf_catalog(), "Lang")[0] == "null"
    finally:
        doc.close()


def test_english_issue_groups_and_package_review_are_english(tmp_path):
    text, _path = _render(tmp_path, "en")
    for phrase in (
        "Matters and occurrences",
        "not each an independent design defect",
        "Occurrence index for repeated matters",
        "number of occurrences, not the number of independent matters",
        "Drawing set and references",
        "Drawing-set item",
        "Groups by type",
        "All reference groups",
        "Occurrences / drawings",
        "Technical record",
        "technical: category=missing_target",
        "No target is chosen without evidence",
        "are not excluded automatically",
    ):
        assert phrase in text, phrase
    for icelandic in (
        "Mál og tilvik",
        "Tilvikaskrá fyrir endurtekin mál",
        "Teikningasafn og tilvísanir",
        "Hópar eftir tegund",
        "Allir tilvísunarhópar",
        "Tæknileg skráning",
        "Ekki er valið mark án sönnunar",
    ):
        assert icelandic not in text, icelandic


def test_icelandic_issue_groups_and_package_review_keep_their_wording(tmp_path):
    text, _path = _render(tmp_path, "is")
    for phrase in (
        "Mál og tilvik",
        "Tilvikaskrá fyrir endurtekin mál",
        "Teikningasafn og tilvísanir",
        "Hópar eftir tegund",
        "Allir tilvísunarhópar",
        "Tæknileg skráning",
        "tæknilegt: category=missing_target",
        "Ekki er valið mark án sönnunar",
    ):
        assert phrase in text, phrase


def test_english_management_cover_and_package_summary(tmp_path):
    text, _path = _render(tmp_path, "en", kind="management")
    for phrase in (
        "TEIKNINGAYFIRFERÐ — ANALYSIS OVERVIEW",
        "Management overview of a local drawing-set analysis",
        "Report property",
        "Drawing-set item",
        "Requires review - groups",
        "Target drawing not in the package",
    ):
        assert phrase in text, phrase
    for icelandic in (
        "Skýrslueiginleiki",
        "Þáttur í teikningasafni",
        "Markteikning ekki í pakka",
    ):
        assert icelandic not in text, icelandic
