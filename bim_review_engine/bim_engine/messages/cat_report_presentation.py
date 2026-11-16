"""Report presentation vocabulary in English (EV-15B-3c).

Category, severity, confidence, review-status, evidence and drawing-set labels
the PDF prints. The Icelandic templates are the report's own constants,
character for character (``report_pdf`` keeps reading those constants for
``locale="is"``); the English values are the interface's own vocabulary from
``desktop/src/i18n_en.ts`` (severity/confidence/category/review status/issue
class) and ``desktop/src/presentation_en.json`` (drawing-set labels). Category
labels are presentation only: the persisted category code remains the source of
truth.
"""
from __future__ import annotations

from .core import MsgFactory, define


def _labels(prefix: str, pairs: dict[str, tuple[str, str]]) -> dict[str, MsgFactory]:
    return {
        code: define(f"{prefix}.{code}", is_=is_text, en=en_text)
        for code, (is_text, en_text) in pairs.items()
    }


# -- finding vocabulary -----------------------------------------------------
SEVERITY = _labels("rpc.severity", {
    "critical": ("Alvarlegt", "Critical"),
    "warning": ("Viðvörun", "Warning"),
    "inquiry": ("Fyrirspurn", "Inquiry"),
})
SEVERITY_UNKNOWN = define(
    "rpc.severity.unknown", is_="Óþekkt alvarleiki", en="Unknown severity"
)

CONFIDENCE = _labels("rpc.confidence", {
    "verified_contradiction": ("Staðfest mótsögn", "Confirmed contradiction"),
    "strong_candidate": ("Sterkt tilfelli", "Strong case"),
    "possible_inconsistency": ("Mögulegt ósamræmi", "Possible inconsistency"),
    "insufficient_evidence": ("Ófullnægjandi gögn", "Insufficient data"),
    "requires_visual_review": ("Þarf myndræna yfirferð", "Needs review"),
    "revision_change": (
        "Greind breyting milli útgáfa",
        "Detected change between revisions",
    ),
})
CONFIDENCE_UNKNOWN = define(
    "rpc.confidence.unknown", is_="Óþekkt gæðastig", en="Unknown evidence quality"
)

REVIEW_STATUS = _labels("rpc.reviewstatus", {
    "unreviewed": ("Óyfirfarin", "Unreviewed"),
    "open": ("Opin", "Open"),
    "accepted": ("Staðfest", "Accepted"),
    "rejected": ("Hafnað", "Rejected"),
    "resolved": ("Leyst", "Resolved"),
    "deferred": ("Frestað", "Deferred"),
})
REVIEW_STATUS_UNKNOWN = define(
    "rpc.reviewstatus.unknown",
    is_="Óþekkt yfirferðarstaða",
    en="Unknown review status",
)
REVIEW_STATUS_ROW = define(
    "rpc.reviewstatus.row", is_="Óyfirfarið", en="Unreviewed"
)
REVIEW_STATUS_MIXED = define("rpc.reviewstatus.mixed", is_="Blandað", en="Mixed")

# -- category vocabulary ----------------------------------------------------
#: ``CATEGORY_IS`` in report_pdf (the category code the finding carries).
CATEGORY = _labels("rpc.category", {
    "conflicting_drawing_identity": (
        "Ósamræmi í auðkenni teikningar", "Drawing identity inconsistency"),
    "conflicting_marker_target": (
        "Ósamræmi í merki/vísum", "Marker points to a conflicting drawing"),
    "inconsistent_section_detail_identity": (
        "Ósamræmi í snið- eða deili-auðkenni", "Section identity inconsistency"),
    "missing_or_unresolved_target": (
        "Vantar eða óleysta vísum", "Reference to a drawing not found"),
    "unexpected_duplicate_identifier": (
        "Óvænt tvítekning auðkennis", "Unexpected duplicate identifier"),
    "broken_or_conflicting_relationship": (
        "Rofin eða ósamræmd tengsl", "Broken or conflicting relationship"),
    "numbering_reference_consistency": (
        "Samræmi númera og vísana", "Consistency of numbers and references"),
    "drawing_set_consistency": (
        "Samræmi teikningasafns", "Drawing set consistency"),
    "ocr_documentary_coordination": (
        "OCR-tilvísun úr skönnuðu blaði", "OCR reference from a scanned sheet"),
    "conflicting_dimension": ("Misræmi í vídd", "Dimension inconsistency"),
    "conflicting_explicit_property": (
        "Mismunandi gildi fyrir sama skýrta eiginleika",
        "Different values for the same declared property"),
    "conflicting_project_identity": (
        "Prentað verkefnisnúmer víkur frá safninu",
        "Printed project number deviates from the set"),
    "conflicting_technical_note": (
        "Misræmi í tækniskýringu", "Technical note inconsistency"),
    "revision_dimension_change": (
        "Breyting á málsetningu milli teikningaútgáfa",
        "Change in dimension between drawing revisions"),
    "inconsistent_representation": (
        "Ósamræmd framsetning", "Inconsistent representation"),
    "visual_other": ("Önnur sjónræn athugun", "Other visual observation"),
    "foundation_type_consistency": (
        "Undirstaða á grunnmynd passar ekki við gerðarteikningu",
        "Foundation on plan does not match the type drawing"),
    "opening_property_consistency": (
        "Hurða-/gluggategund ber ekki sama eiginleika í tveimur sýnum",
        "Door/window type does not carry the same property in two views"),
    "level_elevation_consistency": (
        "GK-hæðarsamræmi milli teikninga", "Level consistency between drawings"),
    "dimension_chain_member_contradiction": (
        "Hlutmál í víddarkeðju stemmir ekki við teiknaða lengd",
        "Dimension chain member does not match the drawn length"),
})
CATEGORY_OTHER = define(
    "rpc.category.other", is_="Annar flokkur", en="Other category"
)
CATEGORY_UNKNOWN = define(
    "rpc.category.unknown_code", is_="óþekktur flokkur", en="unknown category"
)

#: ``_FINDING_CATEGORY_LABELS_IS`` in report_pdf (the management summary rows).
FINDING_CATEGORY = _labels("rpc.findingcategory", {
    "unexpected_duplicate_identifier": (
        "Vænt tvötekning auðkennis", "Unexpected duplicate identifier"),
    "drawing_set_consistency": (
        "Samræmi teikningasafns", "Drawing set consistency"),
    "broken_or_conflicting_relationship": (
        "Rofin eða ósamræmd tengsl", "Broken or conflicting relationship"),
    "conflicting_drawing_identity": (
        "Ósamræmi í auðkenni teikningar", "Drawing identity inconsistency"),
    "inconsistent_section_detail_identity": (
        "Ósamræmi í snið- eða deili-auðkenni", "Section identity inconsistency"),
    "numbering_reference_consistency": (
        "Samræmi númera og vísana", "Consistency of numbers and references"),
    "dimension_chain_integrity": (
        "Samfelld víddarkeðja stenst ekki samlagningu",
        "Continuous dimension chain fails summation"),
    "conflicting_explicit_property": (
        "Mismunandi gildi fyrir sama skýrta eiginleika",
        "Different values for the same declared property"),
    "conflicting_project_identity": (
        "Prentað verkefnisnúmer víkur frá safninu",
        "Printed project number deviates from the set"),
    "conflicting_marker_target": (
        "Sama merki vísar á fleiri en eina markteikningu",
        "Marker points to more than one target drawing"),
    "missing_or_unresolved_target": (
        "Tilvísun á óskráða eða óleysta markteikningu",
        "Reference to an unregistered or unresolved target drawing"),
    "ocr_documentary_coordination": (
        "OCR-tilvísun úr skönnuðu blaði", "OCR reference from a scanned sheet"),
    "possible_discrepancy": (
        "Mögulegt misræmi milli teikninga",
        "Possible discrepancy between drawings"),
    "ambiguous_reference": ("Tvíræð tilvísun", "Ambiguous reference"),
    "revision_dimension_change": (
        "Breyting á málsetningu milli teikningaútgáfa",
        "Change in dimension between drawing revisions"),
    "foundation_type_consistency": (
        "Undirstaða á grunnmynd passar ekki við gerðarteikningu",
        "Foundation on plan does not match the type drawing"),
    "opening_property_consistency": (
        "Hurða-/gluggategund ber ekki sama eiginleika í tveimur sýnum",
        "Door/window type does not carry the same property in two views"),
    "level_elevation_consistency": (
        "GK-hæðarsamræmi milli teikninga", "Level consistency between drawings"),
    "dimension_chain_member_contradiction": (
        "Hlutmál í víddarkeðju stemmir ekki við teiknaða lengd",
        "Dimension chain member does not match the drawn length"),
})

#: ``_ISSUE_CATEGORY_SHORT_IS`` in report_pdf (the issue-group table).
ISSUE_CATEGORY_SHORT = _labels("rpc.issueshort", {
    "unexpected_duplicate_identifier": (
        "Tvítekið auðkenni", "Duplicate identifier"),
    "foundation_type_consistency": ("Undirstöðugerð", "Foundation type"),
    "opening_property_consistency": ("Opnunareiginleiki", "Opening property"),
    "level_elevation_consistency": ("GK-hæðarsamræmi", "Level consistency"),
    "dimension_chain_integrity": ("Víddarkeðja", "Dimension chain"),
    "drawing_set_consistency": ("Teikningasafn", "Drawing set"),
    "missing_or_unresolved_target": ("Óleyst tilvísun", "Unresolved reference"),
    "broken_or_conflicting_relationship": ("Tengsl", "Relationships"),
    "conflicting_drawing_identity": ("Auðkenni", "Identity"),
    "inconsistent_section_detail_identity": ("Snið/deili", "Section/detail"),
    "numbering_reference_consistency": ("Númer/vísanir", "Numbers/references"),
    "conflicting_explicit_property": ("Eiginleiki", "Property"),
    "conflicting_project_identity": ("Verkefni", "Project"),
})

ISSUE_CLASS = _labels("rpc.issueclass", {
    "engineering": ("Verkfræðilegt", "Engineering"),
    "documentary": ("Skjallegt", "Documentary"),
    "model_observation": ("Líkansathugun", "Model observation"),
    "document_completeness": (
        "Skjalleg lok", "Document completeness (delivery)"),
})
ISSUE_CLASS_UNCLASSIFIED = define(
    "rpc.issueclass.unclassified", is_="Óflokkað", en="Unclassified"
)

# -- evidence vocabulary ----------------------------------------------------
EVIDENCE_STATUS = _labels("rpc.evidence.status", {
    "exact": (
        "Nákvæm staðsetning - textalag PDF",
        "Exact location - PDF text layer"),
    "approximate": (
        "Áætluð staðsetning - ekki nákvæm",
        "Approximate location - not exact"),
    "sheet_only": (
        "Aðeins teikningin - engin staðsetning skráð",
        "Drawing only - no location recorded"),
})
EVIDENCE_KIND = _labels("rpc.evidence.kind", {
    "marker": ("merki", "marker"),
    "reference": ("tilvísun", "reference"),
    "target_reference": ("tilvísun (samhengi)", "reference (context)"),
    "comparison_anchor": ("samanburður", "comparison"),
    "comparison_region": ("samanburður", "comparison"),
    "visual_observation": ("sjónræn athugun", "visual observation"),
    "evidence": ("staðsetning", "location"),
    "chain_member_text": ("hlutmál í víddarkeðju", "dimension chain member"),
    "chain_overall_text": ("heildarmál víddarkeðju", "dimension chain overall"),
    "chain_member_sibling": (
        "annað hlutmál í keðjunni", "another member in the chain"),
    "chain_member_extent": (
        "teiknuð lengd hlutmáls", "drawn length of the member"),
})
EVIDENCE_KIND_CONTEXT = define(
    "rpc.evidence.kind.context_only",
    is_="tilvísun (aðeins samhengi)",
    en="reference (context only)",
)
EVIDENCE_ROLE_SOURCE = define("rpc.evidence.role.source", is_="Heimild", en="Source")
EVIDENCE_ROLE_TARGET = define("rpc.evidence.role.target", is_="Viðmið", en="Reference")
EVIDENCE_ROLE_REFERENCE = define(
    "rpc.evidence.role.reference", is_="Tilvísun", en="Reference"
)

# -- drawing-set vocabulary (mirrored from presentation_en.json) -------------
DRAWING_SET_AVAILABILITY = _labels("rpc.ds.availability", {
    "supplied_exact": (
        "Markteikning í pakkanum", "Target drawing in the package"),
    "supplied_variant_only": (
        "Aðeins mögulegt eintak", "Only a possible copy"),
    "ambiguous_multiple_supplied": ("Tvírætt mark", "Ambiguous target"),
    "mixed": ("Blönduð staða marks", "Mixed target status"),
    "unresolved": ("Upplausn ófullnægjandi", "Resolution insufficient"),
    "not_supplied": ("Ekki í pakkanum", "Not in the package"),
    "unknown": ("Óþekkt staða marks", "Unknown target status"),
})
DRAWING_SET_EVIDENCE = _labels("rpc.ds.evidence", {
    "confirmed_package_observation": (
        "Staðfest pakkaathugun", "Confirmed package observation"),
    "confirmed_printed_observation_review_question": (
        "Opin rýnispurning", "Open review question"),
    "ambiguous_identifier": ("Tvíræð sönnun", "Ambiguous evidence"),
    "ambiguous_evidence": ("Tvíræð sönnun", "Ambiguous evidence"),
    "open_review_question": ("Opin rýnispurning", "Open review question"),
    "unknown": ("Óþekkt sönnunarstaða", "Unknown evidence status"),
})
DRAWING_SET_REVIEW = _labels("rpc.ds.review", {
    "unreviewed": ("Órýnt", "Unreviewed"),
    "reviewed": ("Yfirfarið", "Reviewed"),
    "open": ("Opin", "Open"),
    "accepted": ("Samþykkt", "Accepted"),
    "rejected": ("Hafnað", "Rejected"),
    "resolved": ("Leyst", "Resolved"),
    "deferred": ("Frestað", "Deferred"),
    "unknown": ("Óþekkt rýnistaða", "Unknown review status"),
})

TECHNICAL_LABEL = define(
    "rpc.technical", is_="Tæknileg skráning", en="Technical record"
)
