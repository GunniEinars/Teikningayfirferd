"""Catalogue: assistant findings and drawings answers (EV-15B-4c).

Icelandic templates are the former f-strings of ``review_assistant._findings_answer``,
``_pending_answer``, ``_review_status_answer``, ``_drawing_findings_answer``,
``_unresolved_answer``, ``_finding_line``, ``_review_status_is`` and the drawing item
fallback of ``_items_for_intent``, byte for byte (the golden test
``tests/test_ev15b4c_assistant_english.py`` proves it). English presents the same facts
with the same hedges; every "does not confirm / not a confirmed ... / requires review"
keeps its force. Optional fragments carry their own leading space, exactly like the
f-strings they replace. Review-status words use the interface vocabulary of
``desktop/src/presentation_en.json`` (``drawing_set_review_statuses``).
"""
from __future__ import annotations

from .core import define

# --- review-status vocabulary ----------------------------------------------

STATUS_UNREVIEWED = define(
    "aif.status.unreviewed", is_="óyfirfarið", en="unreviewed"
)
STATUS_OPEN = define("aif.status.open", is_="opin", en="open")
STATUS_ACCEPTED = define("aif.status.accepted", is_="samþykkt", en="accepted")
STATUS_REJECTED = define("aif.status.rejected", is_="hafnað", en="rejected")
STATUS_RESOLVED = define("aif.status.resolved", is_="leyst", en="resolved")
STATUS_DEFERRED = define("aif.status.deferred", is_="frestað", en="deferred")

STATUS_LABELS = {
    "unreviewed": STATUS_UNREVIEWED,
    "open": STATUS_OPEN,
    "accepted": STATUS_ACCEPTED,
    "rejected": STATUS_REJECTED,
    "resolved": STATUS_RESOLVED,
    "deferred": STATUS_DEFERRED,
}

# --- finding line -----------------------------------------------------------

FINDING_LINE = define(
    "aif.finding_line",
    is_="{identifier} {title} ({drawings}; {status})",
    en="{identifier} {title} ({drawings}; {status})",
)
FINDING_LINE_STALE = define(
    "aif.finding_line.stale",
    is_="{identifier} {title} ({drawings}; {status} · eldri niðurstaða)",
    en="{identifier} {title} ({drawings}; {status} · older result)",
)
FINDING_FALLBACK_TITLE = define(
    "aif.finding.fallback_title", is_="Athugasemd", en="Finding"
)
UNKNOWN_DRAWING = define(
    "aif.unknown_drawing", is_="óþekkt teikning", en="unknown drawing"
)

# --- findings answer --------------------------------------------------------

FINDINGS_NONE = define(
    "aif.findings.none",
    is_="Engar athugasemdir eru skráðar.",
    en="No findings are recorded.",
)
FINDINGS_DISTINCT = define(
    "aif.findings.distinct",
    is_=(
        "Samtals eru {distinct} aðgreind yfirferðarmál sem byggja á "
        "{total} skráðum tilvikum. Endurtekin tilvik eru sama atriði í "
        "mörgum skrám, ekki sjálfstæð hönnunarvilla hvert um sig."
    ),
    en=(
        "In total there are {distinct} distinct review issues resting on "
        "{total} recorded occurrences. Repeated occurrences are the same item "
        "in several files, not an independent design error each."
    ),
)
FINDINGS_ONE = define(
    "aif.findings.one",
    is_="Samtals er 1 athugasemd skráð.",
    en="In total 1 finding is recorded.",
)
FINDINGS_MANY = define(
    "aif.findings.many",
    is_="Samtals eru {total} athugasemdir skráðar.",
    en="In total {total} findings are recorded.",
)
FINDINGS_CURRENT_STALE = define(
    "aif.findings.current_stale",
    is_=" Í gildandi niðurstöðu: {current}. Eldri/úreltar: {stale}.",
    en=" In the current result: {current}. Older/stale: {stale}.",
)
FINDINGS_COMPILED = define(
    "aif.findings.compiled",
    is_=(
        " Að minnsta kosti ein upprunaskrá er líklega samantekt eða "
        "endurtekin framsetning; hún er ekki útilokuð og öll tilvik hennar "
        "eru varðveitt."
    ),
    en=(
        " At least one source file is probably a compilation or a repeated "
        "presentation; it is not excluded and all its occurrences are "
        "preserved."
    ),
)
FINDINGS_STATUS_BREAKDOWN = define(
    "aif.findings.status_breakdown",
    is_=" Staða í gildandi niðurstöðu: {parts}.",
    en=" Status in the current result: {parts}.",
)
STATUS_ITEM = define(
    "aif.findings.status_item", is_="{status}: {n}", en="{status}: {n}"
)
#: Number-neutral Icelandic "atriði" (invariant) with the English singular/plural.
ITEM_ONE = define("aif.item.one", is_="atriði", en="item")
ITEM_MANY = define("aif.item.many", is_="atriði", en="items")

# --- pending answer ---------------------------------------------------------

PENDING_NONE = define(
    "aif.pending.none",
    is_="Engar athugasemdir í gildandi niðurstöðu bíða yfirferðar.",
    en="No findings in the current result await review.",
)
PENDING_ONE = define(
    "aif.pending.one",
    is_="1 athugasemd í gildandi niðurstöðu bíður yfirferðar.",
    en="1 finding in the current result awaits review.",
)
PENDING_MANY = define(
    "aif.pending.many",
    is_="{n} athugasemdir í gildandi niðurstöðu bíða yfirferðar.",
    en="{n} findings in the current result await review.",
)
PENDING_STALE = define(
    "aif.pending.stale",
    is_=(
        " Auk þess eru {n} eldri athugasemdir óyfirfarnar; "
        "þær eru varðveittar sem saga en teljast ekki með í gildandi niðurstöðu."
    ),
    en=(
        " In addition, {n} older findings are unreviewed; they are preserved as "
        "history but are not counted in the current result."
    ),
)
PENDING_STALE_ONE = define(
    "aif.pending.stale.one",
    is_=(
        " Auk þess eru 1 eldri athugasemdir óyfirfarnar; "
        "þær eru varðveittar sem saga en teljast ekki með í gildandi niðurstöðu."
    ),
    en=(
        " In addition, 1 older finding is unreviewed; it is preserved as "
        "history but is not counted in the current result."
    ),
)

# --- accepted/rejected answer ----------------------------------------------

REVIEW_REJECTED_ONE = define(
    "aif.review.rejected.one",
    is_=(
        "1 athugasemd hefur verið hafnað. Hafnaðar athugasemdir "
        "eru varðveittar í yfirferðarsögunni og eru ekki taldar með í "
        "sjálfgefna virka listanum."
    ),
    en=(
        "1 finding has been rejected. Rejected findings are preserved in the "
        "review history and are not counted in the default active list."
    ),
)
REVIEW_REJECTED_MANY = define(
    "aif.review.rejected.many",
    is_=(
        "{n} athugasemdum hefur verið hafnað. Hafnaðar athugasemdir "
        "eru varðveittar í yfirferðarsögunni og eru ekki taldar með í "
        "sjálfgefna virka listanum."
    ),
    en=(
        "{n} findings have been rejected. Rejected findings are preserved in "
        "the review history and are not counted in the default active list."
    ),
)
REVIEW_ACCEPTED_ONE = define(
    "aif.review.accepted.one",
    is_=(
        "1 athugasemd hefur verið samþykkt. Samþykkt er "
        "mannleg ákvörðun og er aðskilin frá upprunalegri alvarleikaflokkun "
        "vélarinnar."
    ),
    en=(
        "1 finding has been accepted. Acceptance is a human decision and is "
        "separate from the machine's original severity classification."
    ),
)
REVIEW_ACCEPTED_MANY = define(
    "aif.review.accepted.many",
    is_=(
        "{n} athugasemdir hafa verið samþykktar. Samþykkt er "
        "mannleg ákvörðun og er aðskilin frá upprunalegri alvarleikaflokkun "
        "vélarinnar."
    ),
    en=(
        "{n} findings have been accepted. Acceptance is a human decision and "
        "is separate from the machine's original severity classification."
    ),
)
REVIEW_CURRENT_SPLIT = define(
    "aif.review.current_split",
    is_=(
        " Þar af eru {current} í gildandi niðurstöðu; "
        "{older} eru eldri eða úreltar."
    ),
    en=(
        " Of these, {current} are in the current result; {older} are older or "
        "stale."
    ),
)

# --- drawing-scoped findings answer -----------------------------------------

DRAWING_SUBJECT_MARK = define(
    "aif.drawing.subject.mark", is_="auðkennið {label}", en="identifier {label}"
)
DRAWING_SUBJECT_DRAWING = define(
    "aif.drawing.subject.drawing", is_="teikningu {label}", en="drawing {label}"
)
DRAWING_NONE = define(
    "aif.drawing.none",
    is_=(
        "Engar athugasemdir eru skráðar fyrir {subject}. "
        "Það staðfestir ekki að hún sé rétt."
    ),
    en=(
        "No findings are recorded for {subject}. "
        "That does not confirm that it is correct."
    ),
)
DRAWING_ONE = define(
    "aif.drawing.one",
    is_=(
        "Fyrir {subject} er 1 athugasemd skráð; "
        "{current} í gildandi niðurstöðu."
    ),
    en=(
        "For {subject}, 1 finding is recorded; "
        "{current} in the current result."
    ),
)
DRAWING_MANY = define(
    "aif.drawing.many",
    is_=(
        "Fyrir {subject} eru {total} athugasemdir skráðar; "
        "{current} þeirra eru í gildandi niðurstöðu."
    ),
    en=(
        "For {subject}, {total} findings are recorded; "
        "{current} of them are in the current result."
    ),
)
DRAWING_COMPARISONS_ONE = define(
    "aif.drawing.comparisons.one",
    is_=" Auk þess er 1 samanburður skráður fyrir hana.",
    en=" In addition, 1 comparison is recorded for it.",
)
DRAWING_COMPARISONS_MANY = define(
    "aif.drawing.comparisons.many",
    is_=" Auk þess eru {n} samanburðir skráðir fyrir hana.",
    en=" In addition, {n} comparisons are recorded for it.",
)

# --- unresolved drawings answer --------------------------------------------

UNRESOLVED_NONE = define(
    "aif.unresolved.none",
    is_="Engar teikningar hafa opin eða óyfirfarin atriði í gildandi niðurstöðu.",
    en="No drawings have open or unreviewed items in the current result.",
)
UNRESOLVED_ONE = define(
    "aif.unresolved.one",
    is_=(
        "1 teikning er með opin eða óyfirfarin atriði "
        "({n} {unit} samtals)."
    ),
    en=(
        "1 drawing has open or unreviewed items "
        "({n} {unit} in total)."
    ),
)
UNRESOLVED_MANY = define(
    "aif.unresolved.many",
    is_=(
        "{drawings} teikningar eru með opin eða óyfirfarin atriði "
        "({n} {unit} samtals)."
    ),
    en=(
        "{drawings} drawings have open or unreviewed items "
        "({n} {unit} in total)."
    ),
)
UNRESOLVED_QUESTIONS = define(
    "aif.unresolved.questions",
    is_=(
        " Auk þess eru {n} opin greiningarspurningar skráðar; "
        "þær eru ekki athugasemdir og eru ekki staðfesting á villu."
    ),
    en=(
        " In addition, {n} open analysis questions are recorded; they are not "
        "findings and are not a confirmation of an error."
    ),
)
UNRESOLVED_QUESTIONS_ONE = define(
    "aif.unresolved.questions.one",
    is_=(
        " Auk þess eru 1 opin greiningarspurningar skráðar; "
        "þær eru ekki athugasemdir og eru ekki staðfesting á villu."
    ),
    en=(
        " In addition, 1 open analysis question is recorded; it is not a "
        "finding and is not a confirmation of an error."
    ),
)
UNRESOLVED_DOCUMENT = define(
    "aif.unresolved.document",
    is_=(
        " {n} atriði eru skjalleg lok: tilvísun í "
        "teikningu sem er ekki í afhenta teikningasafninu. Það er ekki "
        "staðfest hönnunarvilla og ekki merki um að tilvísunin sé röng."
    ),
    en=(
        " {n} items are documentary closures: a reference to a drawing that is "
        "not in the delivered drawing set. That is not a confirmed design "
        "error and not a sign that the reference is wrong."
    ),
)
UNRESOLVED_DOCUMENT_ONE = define(
    "aif.unresolved.document.one",
    is_=(
        " 1 atriði eru skjalleg lok: tilvísun í "
        "teikningu sem er ekki í afhenta teikningasafninu. Það er ekki "
        "staðfest hönnunarvilla og ekki merki um að tilvísunin sé röng."
    ),
    en=(
        " 1 item is a documentary closure: a reference to a drawing that is "
        "not in the delivered drawing set. That is not a confirmed design "
        "error and not a sign that the reference is wrong."
    ),
)
UNRESOLVED_REFERENCE = define(
    "aif.unresolved.reference",
    is_=(
        " {n} atriði eru skjallegar gæðaspurningar "
        "(stytt/ógilt auðkenni eða tilvísun í annað verkefni)."
    ),
    en=(
        " {n} items are documentary quality questions (truncated/invalid "
        "identifier or a reference to another project)."
    ),
)
UNRESOLVED_REFERENCE_ONE = define(
    "aif.unresolved.reference.one",
    is_=(
        " 1 atriði eru skjallegar gæðaspurningar "
        "(stytt/ógilt auðkenni eða tilvísun í annað verkefni)."
    ),
    en=(
        " 1 item is a documentary quality question (truncated/invalid "
        "identifier or a reference to another project)."
    ),
)

# --- R-J7 chain-member answer ----------------------------------------------

CHAIN_INTRO = define(
    "aicm.intro",
    is_=(
        "R-J7 ber hvert hlutmál í samfelldri víddarkeðju saman við teiknaða "
        "lengd sína úr endamörkum víddarlínunnar. Keðjan, sýnin, stefnan og "
        "mælikvarðinn eru skilgreind án þess að nota prentuðu gildin. Ef "
        "nákvæmlega eitt hlutmál víkur á meðan önnur hlutmál og heildarmálið "
        "stemma er búin til vélræn ábending fyrir yfirferðarmann; hún er ekki "
        "staðfest hönnunarvilla og segir ekki til um hvort talan eða teiknuð "
        "lengd er rétt."
    ),
    en=(
        "R-J7 compares each segment dimension in a continuous dimension chain "
        "with its drawn length from the ends of the dimension line. The chain, "
        "the view, the direction and the scale are defined without using the "
        "printed values. If exactly one segment dimension deviates while the "
        "other segment dimensions and the overall dimension agree, a mechanical "
        "observation is created for the reviewer; it is not a confirmed design "
        "error and does not say whether the number or the drawn length is "
        "correct."
    ),
)
CHAIN_NO_CHAIN = define(
    "aicm.no_chain",
    is_=(
        " Engin hæf samfelld víddarkeðja með samsíða heildarmáli fannst í "
        "þessari yfirferð, svo athugunin var ekki beitt. Það er ekki "
        "staðfesting á að víddir séu réttar."
    ),
    en=(
        " No eligible continuous dimension chain with a parallel overall "
        "dimension was found in this review, so the check was not applied. "
        "That is not a confirmation that the dimensions are correct."
    ),
)
CHAIN_QUALIFIED = define(
    "aicm.qualified",
    is_=" Athuguð voru {n} víddarkeðja; {inquiry}",
    en=" {n} dimension chains were examined; {inquiry}",
)
CHAIN_QUALIFIED_ONE = define(
    "aicm.qualified.one",
    is_=" Athuguð voru 1 víddarkeðja; {inquiry}",
    en=" 1 dimension chain was examined; {inquiry}",
)
CHAIN_INQUIRY_ONE = define(
    "aicm.inquiry.one",
    is_="1 ábending R-J7 er skráð í gildandi niðurstöðu.",
    en="1 R-J7 observation is recorded in the current result.",
)
CHAIN_INQUIRY_MANY = define(
    "aicm.inquiry.many",
    is_="{n} ábendingar R-J7 eru skráðar í gildandi niðurstöðu.",
    en="{n} R-J7 observations are recorded in the current result.",
)
CHAIN_NONE_QUALIFIED = define(
    "aicm.none_qualified",
    is_=(
        " Athugunin fann enga hæfa víddarkeðju í þessari keyrslu; það er "
        "ekki staðfesting á að víddir séu réttar."
    ),
    en=(
        " The check found no eligible dimension chain in this run; that is "
        "not a confirmation that the dimensions are correct."
    ),
)
CHAIN_SKIPPED = define(
    "aicm.skipped",
    is_=(
        " {n} hlutmál eða keðja var ekki metin vegna "
        "valskilyrða, ófullnægjandi endamarka eða einingar; núll ábendingar "
        "þýða því ekki hreina niðurstöðu fyrir þau."
    ),
    en=(
        " {n} segment dimensions or chains were not evaluated because of "
        "selection conditions, insufficient ends or unit; zero observations "
        "therefore do not mean a clean result for them."
    ),
)
CHAIN_SKIPPED_ONE = define(
    "aicm.skipped.one",
    is_=(
        " 1 hlutmál eða keðja var ekki metin vegna "
        "valskilyrða, ófullnægjandi endamarka eða einingar; núll ábendingar "
        "þýða því ekki hreina niðurstöðu fyrir þau."
    ),
    en=(
        " 1 segment dimension or chain was not evaluated because of "
        "selection conditions, insufficient ends or unit; zero observations "
        "therefore do not mean a clean result for it."
    ),
)
CHAIN_STALE = define(
    "aicm.stale",
    is_=(
        " {n} eldri R-J7 ábending(ar) eru varðveittar en "
        "teljast ekki með í gildandi niðurstöðu."
    ),
    en=(
        " {n} older R-J7 observation(s) are preserved but are not counted in "
        "the current result."
    ),
)
CHAIN_LIST_HEADER = define(
    "aicm.list_header",
    is_=" Eftirfarandi hlutmál stangast á við heildarmál keðjunnar:",
    en=" The following segment dimensions conflict with the overall dimension "
    "of the chain:",
)
CHAIN_LIST_ITEM = define(
    "aicm.list_item", is_=" #{identifier} {text}", en=" #{identifier} {text}"
)
CHAIN_NONE_CURRENT = define(
    "aicm.none_current",
    is_=(
        " Engin R-J7 ábending er í gildandi niðurstöðu. Það þýðir að ekki "
        "fannst eitt hlutmál sem víkur á meðan önnur hlutmál og "
        "heildarmálið stemma, ekki að allar víddir hafi verið bornar saman."
    ),
    en=(
        " No R-J7 observation is in the current result. That means that no "
        "single segment dimension was found that deviates while the other "
        "segment dimensions and the overall dimension agree; it does not mean "
        "that all dimensions were compared."
    ),
)
#: English-only note (the Icelandic side is empty by design: ``is`` must stay byte-identical).
CHAIN_MISSING_ENGLISH = define(
    "aicm.missing_english",
    is_=(
        " {n} athugasemdartextar hafa ekki enska útgáfu í þessari yfirferð og "
        "eru sýndir á íslensku."
    ),
    en=(
        " Finding texts without an English rendering are shown in Icelandic; "
        "the count is {n}."
    ),
)
