"""Catalogue: assistant selected-record context answers (EV-15B-4d).

Icelandic templates are the former f-strings of ``review_assistant._finding_status_sentence``,
``_finding_evidence_text``, ``_finding_context_answer``, ``_comparison_evidence_text``,
``_comparison_context_answer``, ``_by_id_answer`` and the selected-record clarifications of
``answer_question``, byte for byte (the golden test
``tests/test_ev15b4d_assistant_english.py`` proves it). English presents the same facts with
the same hedges; every "does not confirm / not a confirmed ... / requires review" keeps its
force. Comparison state and group labels/notes mirror ``desktop/src/presentation_is.json`` /
``presentation_en.json`` (the same interface vocabulary the contract uses). Optional
fragments carry their own leading space, exactly like the f-strings they replace.
"""
from __future__ import annotations

from .core import MsgFactory, define


def _labels(prefix: str, pairs: dict[str, tuple[str, str]]) -> dict[str, MsgFactory]:
    return {
        code: define(f"{prefix}.{code}", is_=is_text, en=en_text)
        for code, (is_text, en_text) in pairs.items()
    }


# --- severity vocabulary ----------------------------------------------------
SEVERITY = _labels("aictx.severity", {
    "critical": ("alvarleg", "Critical"),
    "warning": ("viðvörun", "Warning"),
    "inquiry": ("fyrirspurn", "Inquiry"),
})
SEVERITY_NOT_RECORDED = define(
    "aictx.severity.not_recorded", is_="ekki skráð", en="not recorded"
)

# --- finding status sentences ----------------------------------------------
STATUS_INQUIRY = define(
    "aictx.status.inquiry",
    is_=(
        "Hún er skráð sem fyrirspurn (inquiry), það er atriði sem krefst "
        "yfirferðar, ekki staðfestur hönnunargalli."
    ),
    en=(
        "It is recorded as an inquiry, that is an item requiring review, not "
        "a confirmed design error."
    ),
)
STATUS_SEVERITY = define(
    "aictx.status.severity",
    is_=(
        "Hún er skráð með alvarleikann {severity}; það er vélræn "
        "skráning, ekki staðfesting á hönnunargalla."
    ),
    en=(
        "It is recorded with the severity {severity}; that is a mechanical "
        "record, not a confirmation of a design error."
    ),
)
STATUS_NONE = define(
    "aictx.status.none",
    is_="Alvarleiki er ekki skráður fyrir þessa athugasemd.",
    en="No severity is recorded for this finding.",
)
STATUS_ACCEPTED = define(
    "aictx.status.accepted",
    is_=(
        " Yfirferðaraðili hefur samþykkt hana; það er mannleg ákvörðun, ekki "
        "sjálfvirk staðfesting á villu."
    ),
    en=(
        " The reviewer has accepted it; that is a human decision, not an "
        "automatic confirmation of an error."
    ),
)
STATUS_REJECTED = define(
    "aictx.status.rejected",
    is_=(
        " Henni hefur verið hafnað í yfirferð; hún er ekki gild staðfest "
        "niðurstaða og á ekki að vera kynnt sem galli."
    ),
    en=(
        " It has been rejected in review; it is not a valid confirmed result "
        "and should not be presented as a defect."
    ),
)
STATUS_PENDING = define(
    "aictx.status.pending",
    is_=" Hún bíður enn yfirferðar og er því ekki staðfest niðurstaða.",
    en=" It still awaits review and is therefore not a confirmed result.",
)
STATUS_RESOLVED = define(
    "aictx.status.resolved",
    is_=" Hún er skráð leyst í yfirferðarsögunni.",
    en=" It is recorded as resolved in the review history.",
)

# --- finding evidence -------------------------------------------------------
EVIDENCE_SIDE = define(
    "aictx.evidence.side",
    is_="{drawing}{page}{location}",
    en="{drawing}{page}{location}",
)
#: Pass a data identifier/list element through ``join`` without treating it as a literal.
AS_TEXT = define("aictx.as_text", is_="{text}", en="{text}")
EVIDENCE_PAGE = define(
    "aictx.evidence.page", is_=" (síða {page})", en=" (page {page})"
)
EVIDENCE_LOCATION = define(
    "aictx.evidence.location",
    is_=", staðsetning: {location}",
    en=", location: {location}",
)
EVIDENCE_SOURCE = define(
    "aictx.evidence.source", is_="Uppruni: {text}.", en="Source: {text}."
)
EVIDENCE_TARGET = define(
    "aictx.evidence.target",
    is_="Samanburðarhlið: {text}.",
    en="Comparison side: {text}.",
)
EVIDENCE_REFERENCES = define(
    "aictx.evidence.references",
    is_="Tilvísanir í aðrar teikningar: {names}.",
    en="References to other drawings: {names}.",
)
EVIDENCE_NONE_LOCATED = define(
    "aictx.evidence.none_located",
    is_=(
        "Engin staðbundin sönnunargögn (uppruni, samanburðarhlið eða "
        "tilvísanir) eru skráð fyrir þessa athugasemd í gildandi samningi."
    ),
    en=(
        "No located evidence (source, comparison side or references) is "
        "recorded for this finding in the current contract."
    ),
)
METADATA_RULE = define("aictx.metadata.rule", is_="regla {rule}", en="rule {rule}")
METADATA_CATEGORY = define(
    "aictx.metadata.category", is_="flokkur {category}", en="category {category}"
)
METADATA_CONFIDENCE = define(
    "aictx.metadata.confidence",
    is_="vissuflokkur {confidence}",
    en="confidence class {confidence}",
)
EVIDENCE_METADATA = define(
    "aictx.evidence.metadata",
    is_="Skráð grunnupplýsing: {parts}.",
    en="Recorded basic information: {parts}.",
)
EVIDENCE_BASIS_NOTE = define(
    "aictx.evidence.basis_note",
    is_=(
        "Þetta eru skráðar tilvísanir; sjálf sönnunargögnin eru vistuð í "
        "yfirferðinni og opnast með athugasemdinni."
    ),
    en=(
        "These are recorded references; the evidence itself is stored in the "
        "review and opens with the finding."
    ),
)
EVIDENCE_UNCERTAINTY = define(
    "aictx.evidence.uncertainty",
    is_="Skráð óvissa: {text}",
    en="Recorded uncertainty: {text}",
)

# --- finding context answers ------------------------------------------------
FINDING_HEADER = define(
    "aictx.finding.header",
    is_="Athugasemd {identifier} ({title}).",
    en="Finding {identifier} ({title}).",
)
EVIDENCE_HEADER = define(
    "aictx.finding.evidence_header",
    is_="Sönnunargögn fyrir athugasemd {identifier} ({title}). ",
    en="Evidence for finding {identifier} ({title}). ",
)
DRAWINGS_SUBJECT = define(
    "aictx.finding.drawings_subject",
    is_="Meginteikningar í skráðri niðurstöðu: {names}. ",
    en="Main drawings in the recorded result: {names}. ",
)
DRAWINGS_NO_SUBJECT = define(
    "aictx.finding.drawings_none",
    is_="Engin meginteikning er skráð fyrir athugasemdina. ",
    en="No main drawing is recorded for the finding. ",
)
DRAWINGS_LINKED = define(
    "aictx.finding.drawings_linked",
    is_="Tengdar teikningar: {names}. ",
    en="Related drawings: {names}. ",
)
DRAWINGS_CLOSING = define(
    "aictx.finding.drawings_closing",
    is_=(
        "Þetta eru skráðar teikningatilvísanir; þær staðfesta ekki að allar "
        "teikningar séu réttar."
    ),
    en=(
        "These are recorded drawing references; they do not confirm that all "
        "drawings are correct."
    ),
)
FINDING_SUMMARY = define(
    "aictx.finding.summary", is_=" Skráð samantekt: {text}", en=" Recorded summary: {text}"
)
PLAIN_TEXT = define(
    "aictx.finding.plain_text", is_=" {text}", en=" {text}"
)
FINDING_UNCERTAINTY = define(
    "aictx.finding.uncertainty", is_=" Óvissa: {text}", en=" Uncertainty: {text}"
)
EXPLAIN_OPEN = define(
    "aictx.finding.open",
    is_=(
        " Opnaðu athugasemdina til að sjá hana með vistuðum sönnunargögnum "
        "í Results."
    ),
    en=(
        " Open the finding to see it with the stored evidence in Results."
    ),
)
EXPLAIN_PENDING = define(
    "aictx.finding.explain_pending",
    is_=" Hún bíður yfirferðar; því er hún ekki staðfest niðurstaða.",
    en=" It awaits review; it is therefore not a confirmed result.",
)
EXPLAIN_REJECTED = define(
    "aictx.finding.explain_rejected",
    is_=" Henni hefur verið hafnað og hún er ekki gild niðurstaða.",
    en=" It has been rejected and is not a valid result.",
)
EXPLAIN_ACCEPTED = define(
    "aictx.finding.explain_accepted",
    is_=" Hún hefur verið samþykkt af yfirferðaraðila.",
    en=" It has been accepted by the reviewer.",
)

# --- findings.by_id ---------------------------------------------------------
BY_ID_NONE = define(
    "aictx.by_id.none",
    is_="Ég finn enga athugasemd númer {identifier} í þessari yfirferð.",
    en="I cannot find a finding number {identifier} in this review.",
)
BY_ID_SUMMARY = define(
    "aictx.by_id.summary", is_=". {text}", en=". {text}"
)

# --- selected-record scope label (facts["scope_applied"]) -------------------
SCOPE_FINDING = define(
    "aictx.scope.finding",
    is_="athugasemd #{identifier}",
    en="finding #{identifier}",
)
SCOPE_COMPARISON = define(
    "aictx.scope.comparison",
    is_="samanburður #{identifier}",
    en="comparison #{identifier}",
)

# --- comparison evidence ----------------------------------------------------
CMP_SOURCE = define("aictx.cmp.source", is_="Uppruni", en="Source")
CMP_TARGET = define(
    "aictx.cmp.target", is_="Samanburðarhlið", en="Comparison side"
)
CMP_SIDE_ENTRY = define(
    "aictx.cmp.side_entry",
    is_="{label}: {drawing}{page}{location}.",
    en="{label}: {drawing}{page}{location}.",
)
CMP_EVIDENCE_TEXT = define(
    "aictx.cmp.evidence_text",
    is_="Skráður sönnunartexti: {text}.",
    en="Recorded evidence text: {text}.",
)
CMP_MATCHING = define(
    "aictx.cmp.matching",
    is_="Skráður samanburðargrunnur: {text}.",
    en="Recorded comparison basis: {text}.",
)
CMP_EVIDENCE_NONE = define(
    "aictx.cmp.evidence_none",
    is_=(
        "Engar staðbundnar hliðar eða staðsetningar eru skráðar fyrir þennan "
        "samanburð í gildandi samningi."
    ),
    en=(
        "No located sides or locations are recorded for this comparison in "
        "the current contract."
    ),
)

# --- comparison context answers --------------------------------------------
CMP_NO_DIRECTION = define(
    "aictx.cmp.no_direction", is_="án stefnu", en="without direction"
)
CMP_UNIT = define("aictx.cmp.unit", is_=" {unit}", en=" {unit}")
CMP_EVIDENCE_HEADER = define(
    "aictx.cmp.evidence_header",
    is_="Sönnunargögn fyrir samanburð {identifier} ({subject} / {property}). ",
    en="Evidence for comparison {identifier} ({subject} / {property}). ",
)
CMP_DRAWINGS = define(
    "aictx.cmp.drawings",
    is_=(
        "Samanburður {identifier} ({subject} / {property}) varðar "
        "teikninguna {source} og teikninguna {target}. Þetta eru skráðar "
        "hliðar samanburðarins; það staðfestir ekki aðrar teikningar."
    ),
    en=(
        "Comparison {identifier} ({subject} / {property}) concerns the drawing "
        "{source} and the drawing {target}. These are the recorded sides of "
        "the comparison; it does not confirm other drawings."
    ),
)
CMP_ADMISSION = define(
    "aictx.cmp.admission",
    is_="Skráð staða samanburðar {identifier} er {outcome}. {note}",
    en="The recorded state of comparison {identifier} is {outcome}. {note}",
)
CMP_REASON = define(
    "aictx.cmp.reason", is_=" Skráð ástæða: {reason}", en=" Recorded reason: {reason}"
)
CMP_NO_REASON = define(
    "aictx.cmp.no_reason",
    is_=" Engin sérstök ástæða er skráð í gildandi samningi.",
    en=" No specific reason is recorded in the current contract.",
)
CMP_NOT_BOTH_SIDES = define(
    "aictx.cmp.not_both_sides",
    is_=" Báðar hliðar voru ekki skoðaðar.",
    en=" Both sides were not examined.",
)
CMP_AUTHORITY = define(
    "aictx.cmp.authority",
    is_=" Heimild sönnunargagna: {authority}.",
    en=" Evidence authority: {authority}.",
)
CMP_DIFFERENT_NOTE = define(
    "aictx.cmp.different_note",
    is_=(
        " Mismunur er vélræn ábending sem krefst yfirferðar, ekki staðfest "
        "hönnunarvilla."
    ),
    en=(
        " A difference is a mechanical advisory note requiring review, not a "
        "confirmed design error."
    ),
)
CMP_EQUAL_NOTE = define(
    "aictx.cmp.equal_note",
    is_=(
        " Jöfn gildi staðfesta samræmi þeirra gilda sem voru borin saman, "
        "ekki hönnunina í heild."
    ),
    en=(
        " Equal values confirm that the compared values correspond, not the "
        "design as a whole."
    ),
)
CMP_EXPLAIN = define(
    "aictx.cmp.explain",
    is_=(
        "Samanburður {identifier}: {subject} / {property} "
        "({direction}). {source}: {source_value}{unit} á móti "
        "{target}: {target_value}{unit}. Skráð niðurstaða: {outcome}. {note}"
    ),
    en=(
        "Comparison {identifier}: {subject} / {property} "
        "({direction}). {source}: {source_value}{unit} versus "
        "{target}: {target_value}{unit}. Recorded result: {outcome}. {note}"
    ),
)
CMP_OPEN = define(
    "aictx.cmp.open",
    is_=(
        " Opnaðu samanburðinn til að sjá hliðarnar hlið við hlið með "
        "vistuðum sönnunargögnum."
    ),
    en=(
        " Open the comparison to see the sides side by side with the stored "
        "evidence."
    ),
)
CMP_EXPLAIN_DIFFERENT = define(
    "aictx.cmp.explain_different",
    is_=" Þetta er vélræn ábending, ekki staðfest hönnunarvilla.",
    en=" This is a mechanical advisory note, not a confirmed design error.",
)
CMP_EXPLAIN_EQUAL = define(
    "aictx.cmp.explain_equal",
    is_=" Þetta staðfestir ekki hönnunina í heild.",
    en=" This does not confirm the design as a whole.",
)

# --- comparison state and group vocabulary (mirrored from the presentation contract) ---
COMPARISON_STATES = _labels("aictx.state", {
    "comparable_equal": (
        "Samanburði lokið — gildi samsvara", "Comparison complete — values correspond",
    ),
    "comparable_different": (
        "Mögulegur munur — krefst yfirferðar", "Possible difference — requires review",
    ),
    "not_comparable": (
        "Ekki sambærilegt — samanburði hafnað", "Not comparable — comparison refused",
    ),
    "insufficient_evidence": (
        "Sönnun ekki næg — mat ekki lokið", "Evidence insufficient — evaluation not complete",
    ),
    "conflicting_source_observations": (
        "Misræmi í upprunagögnum — krefst yfirferðar",
        "Inconsistency in source data — requires review",
    ),
    "model_verdict_conflicts_with_evidence": (
        "Niðurstaða líkans stangast á við sönnun — krefst yfirferðar",
        "Model result conflicts with evidence — requires review",
    ),
    "model_claim_unsupported": (
        "Ekki sambærilegt — fullyrðing líkans studd ekki",
        "Not comparable — model claim not supported",
    ),
    "incomplete_or_failed": (
        "Ófullnægjandi eða mistókst — mat ekki lokið",
        "Insufficient or failed — evaluation not complete",
    ),
    "unknown": ("Niðurstaða óskilgreind", "Result undefined"),
})
COMPARISON_STATE_UNDEFINED = define(
    "aictx.state.undefined_with_code",
    is_="Óskilgreint: {state}",
    en="Undefined: {state}",
)
COMPARISON_GROUPS = {
    "comparable_equal": "equal",
    "comparable_different": "different",
    "not_comparable": "notComparable",
    "insufficient_evidence": "incomplete",
    "conflicting_source_observations": "different",
    "model_verdict_conflicts_with_evidence": "unresolved",
    "model_claim_unsupported": "notComparable",
    "incomplete_or_failed": "incomplete",
    "unknown": "unknown",
}
COMPARISON_GROUP_LABELS = _labels("aictx.group", {
    "equal": (
        "Samanburði lokið — gildi samsvara", "Comparison complete — values correspond",
    ),
    "different": (
        "Mögulegur munur — krefst yfirferðar", "Possible difference — requires review",
    ),
    "notComparable": (
        "Ekki sambærilegt — samanburði hafnað", "Not comparable — comparison refused",
    ),
    "unresolved": ("Óleyst — ekki hægt að meta", "Unresolved — cannot be evaluated"),
    "incomplete": (
        "Ófullnægjandi gögn — mat ekki lokið", "Insufficient data — evaluation not complete",
    ),
    "unknown": ("Niðurstaða óskilgreind", "Result undefined"),
})
COMPARISON_GROUP_NOTES = _labels("aictx.groupnote", {
    "equal": (
        "Samanburði lokið með skráðum gildum sem samsvara samkvæmt staðfestum "
        "samanburðarforsendum. Það staðfestir ekki hönnunina í heild.",
        "Comparison complete with recorded values that correspond under the "
        "confirmed comparison conditions. It does not confirm the design as a "
        "whole.",
    ),
    "different": (
        "Skráð gildi víkja frá hvoru öðru eða upprunagögnin gefa misvísandi "
        "mynd. Þetta er vélræn ábending sem krefst yfirferðar, ekki staðfest "
        "hönnunarvilla.",
        "The recorded values deviate from each other, or the source data gives "
        "a conflicting picture. This is a mechanical advisory note requiring "
        "review, not a confirmed design error.",
    ),
    "notComparable": (
        "Samanburður var ekki heimilaður vegna skilyrða um einingu, viðmið, "
        "auðkenni eða samanburðarsemantík. Það er hvorki samhljómur né staðfest "
        "ósamræmi.",
        "A comparison was not permitted because of conditions on unit, datum, "
        "identity or comparison semantics. This is neither agreement nor "
        "confirmed inconsistency.",
    ),
    "unresolved": (
        "Niðurstaða líkans og vélræn sönnun stangast á eða tenging liggur ekki "
        "fyrir; krefst yfirferðar verkfræðings.",
        "The model result and the mechanical proof conflict, or the "
        "association is not available; requires engineering review.",
    ),
    "incomplete": (
        "Sönnun ekki næg eða vinnsla mistókst; mati er ekki lokið og "
        "niðurstaðan er ekki jákvæð staðfesting.",
        "Evidence insufficient or processing failed; the evaluation is not "
        "complete and the result is not a positive confirmation.",
    ),
    "unknown": (
        "Niðurstaðan er ekki skilgreind í þessari útgáfu. Hún er ekki túlkuð "
        "sem samhljómur eða staðfest ósamræmi.",
        "The result is not defined in this release. It is not interpreted as "
        "agreement or confirmed inconsistency.",
    ),
})

# --- selected-record clarifications in answer_question ----------------------
CONTEXT_NOT_SUPPLIED = define(
    "aictx.clarify.not_supplied",
    is_=(
        "Þú vísaðir í valda færslu, en engin gild athugasemd eða "
        "samanburður er valinn í gildandi niðurstöðu. Veldu færslu í "
        "Results og spurðu aftur; ég giska ekki á hvaða færslu þú átt við."
    ),
    en=(
        "You referred to a selected record, but no valid finding or "
        "comparison is selected in the current result. Select a record in "
        "Results and ask again; I do not guess which record you mean."
    ),
)
FINDING_NOUN_NOM = define(
    "aictx.noun.finding_nom", is_="athugasemd", en="a finding"
)
COMPARISON_NOUN_NOM = define(
    "aictx.noun.comparison_nom", is_="samanburður", en="a comparison"
)
FINDING_NOUN_ACC = define(
    "aictx.noun.finding_acc", is_="athugasemd", en="a finding"
)
COMPARISON_NOUN_ACC = define(
    "aictx.noun.comparison_acc", is_="samanburð", en="a comparison"
)
CONTEXT_KIND_MISMATCH = define(
    "aictx.clarify.kind_mismatch",
    is_=(
        "Valda færslan er {found}, en spurningin vísar í {target}. "
        "Ég svara ekki um aðra færslu en þá sem er valin."
    ),
    en=(
        "The selected record is {found}, but the question refers to {target}. "
        "I do not answer about a different record than the one selected."
    ),
)
CONTEXT_MODE_INVALID = define(
    "aictx.clarify.mode_invalid",
    is_="Spurningin passar ekki við valda færslu. Veldu viðeigandi færslu eða spurðu skýrar.",
    en="The question does not fit the selected record. Select an appropriate record or ask more clearly.",
)
COVERAGE_SCOPED_REFUSAL = define(
    "aictx.clarify.coverage_scoped",
    is_=(
        "Þekja og takmarkanir eru skráð fyrir yfirferðina í heild. "
        "Ekki er hægt að takmarka þá spurningu við eina teikningu eða eitt "
        "auðkenni; spurðu um alla yfirferðina."
    ),
    en=(
        "Coverage and limitations are recorded for the review as a whole. "
        "That question cannot be limited to a single drawing or a single "
        "identifier; ask about the whole review."
    ),
)
BY_ID_MULTI = define(
    "aictx.clarify.by_id_multi",
    is_=(
        "Ég fann {n} athugasemdir númer {identifier}: {items}. "
        "Segðu mér hvora þú átt við."
    ),
    en=(
        "I found {n} findings with number {identifier}: {items}. "
        "Tell me which one you mean."
    ),
)
BY_ID_MULTI_ITEM = define(
    "aictx.clarify.by_id_item",
    is_="{kind} #{identifier} ({title})",
    en="{kind} #{identifier} ({title})",
)
BY_ID_MULTI_UNTITLED = define(
    "aictx.clarify.by_id_untitled", is_="án titils", en="untitled"
)
CLARIFY_BY_ID_QUESTION = define(
    "aictx.clarify.by_id_question",
    is_="Hvað segir athugasemd {kind} {identifier}?",
    en="What does finding {kind} {identifier} say?",
)
