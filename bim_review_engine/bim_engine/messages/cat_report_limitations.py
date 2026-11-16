"""PDF report limitations (EV-15B-3a).

Computed on read from the same data the PDF already uses; never stored. The
Icelandic templates are copied character for character from the former literal
strings in ``report_pdf``. These sentences are CLAIM-BEARING: what was and was
not examined, what a refusal does not establish, and that an absence of findings
is not a clean review. Every English template keeps the same limits, negations
and "not a confirmed ... defect" statements as its Icelandic source.
"""
from __future__ import annotations

from .core import define

# -- base report statements ---------------------------------------------------
BASE_RECORD_ONLY = define(
    "rpl.base.record_only",
    is_=(
        "Skýrslan endurspeglar eingöngu það sem skráð er í gagnagrunni verkefnisins; hún er "
        "ekki óháð endurskoðun teikninganna."
    ),
    en=(
        "The report reflects only what is recorded in the project database; it is not an "
        "independent review of the drawings."
    ),
)
BASE_ORIGIN_PROVIDER = define(
    "rpl.base.origin_provider",
    is_=(
        "Niðurstöður greiningarvélarinnar eru tillögur byggðar á staðbundnum "
        "málsetningargögnum, skráðum samböndum og skráðum líkantillögum þar "
        "sem utanaðkomandi þjónusta var notuð; uppruni hverrar niðurstöðu "
        "kemur fram í upprunahluta skýrslunnar. Þær verða aðeins staðfestar "
        "mótsagnir eftir mannlega yfirferð."
    ),
    en=(
        "The analysis engine's findings are proposals built from local "
        "dimension data, recorded relationships and recorded model suggestions "
        "where an external service was used; the origin of each finding appears "
        "in the origin section of the report. They become confirmed "
        "contradictions only after human review."
    ),
)
BASE_ORIGIN_LOCAL = define(
    "rpl.base.origin_local",
    is_=(
        "Niðurstöður greiningarvélarinnar eru tillögur byggðar á staðbundnum "
        "málsetningargögnum og skráðum samböndum; þær verða aðeins staðfestar "
        "mótsagnir eftir mannlega yfirferð."
    ),
    en=(
        "The analysis engine's findings are proposals built from local "
        "dimension data and recorded relationships; they become confirmed "
        "contradictions only after human review."
    ),
)
BASE_COVERAGE_NOT_EXHAUSTIVE = define(
    "rpl.base.coverage_not_exhaustive",
    is_="Þekja greiningarinnar er ekki jöfn því að finna allar mögulegar mótsagnir.",
    en="The analysis coverage is not equal to finding every possible inconsistency.",
)
BASE_EVIDENCE_LOCATIONS = define(
    "rpl.base.evidence_locations",
    is_=(
        "Staðsetning sönnunargagna er „nákvæm“ aðeins þegar hún kemur úr textalagi PDF; "
        "aðrar staðsetningar eru merktar „áætlaðar“ og eru ekki nákvæmar."
    ),
    en=(
        "An evidence location is “exact” only when it comes from the PDF's text layer; "
        "other locations are marked “estimated” and are not exact."
    ),
)

# -- same-sheet cross-view and native comparison ----------------------------
CROSS_VIEW_FAILED = define(
    "rpl.cross_view.failed",
    is_=(
        "VIÐVÖRUN: Samanburður milli sjónarhorna á sömu teikningu "
        "mistókst{reason}"
        ". Verkfræðileg þekja er ekki full; samanburðir og "
        "niðurstöður sem vistaðar voru fyrir mistökin haldast sýnilegar "
        "en krefjast mannlegrar yfirferðar. Keyra þarf greininguna að "
        "nýju til að ljúka samanburðinum milli sjónarhorna."
    ),
    en=(
        "WARNING: The comparison between views of the same drawing "
        "failed{reason}"
        ". Engineering coverage is not complete; comparisons and "
        "findings recorded before the failure remain visible but "
        "require human review. The analysis must be run again to "
        "complete the comparison between views."
    ),
)
CROSS_VIEW_NOT_COMPLETED = define(
    "rpl.cross_view.not_completed",
    is_=(
        "VIÐVÖRUN: Samanburður milli sjónarhorna á sömu teikningu "
        "{label}{reason}"
        ". Verkfræðileg þekja er að hluta; halda þarf áfram eða "
        "endurkeyra greininguna áður en samanburðurinn telst lokinn."
    ),
    en=(
        "WARNING: The comparison between views of the same drawing "
        "{label}{reason}"
        ". Engineering coverage is partial; the analysis must be resumed or "
        "run again before the comparison can be considered complete."
    ),
)
CROSS_VIEW_LABEL_STOPPED = define(
    "rpl.cross_view.label.stopped", is_="stöðvaðist", en="was stopped"
)
CROSS_VIEW_LABEL_INTERRUPTED = define(
    "rpl.cross_view.label.interrupted", is_="rofnaði", en="was interrupted"
)
CROSS_VIEW_LABEL_OTHER = define(
    "rpl.cross_view.label.other",
    is_="lauk ekki (staða {status})",
    en="did not complete (status {status})",
)
NATIVE_MECHANICAL = define(
    "rpl.native.mechanical",
    is_=(
        "V1 samanburður á skilgreindri gerð er vélrænn og byggir á "
        "prentuðum texta og skráðum samböndum; hann staðfestir ekki "
        "einstaka líkamlega einingu og munur er aðeins vísbending."
    ),
    en=(
        "The V1 comparison of the specified type is mechanical and rests on "
        "printed text and recorded relationships; it does not confirm an "
        "individual physical element and a difference is only an indication."
    ),
)
NATIVE_REFUSED = define(
    "rpl.native.refused",
    is_=(
        "{n} möguleg samanburðarpör á skilgreindri gerð voru "
        "hafnað (vantar, óskýrt eða misræmi í útgáfu, verkefni eða "
        "gildandi uppruna). Hafnun er ekki samþykki og skilur "
        "verkfræðilega þekju óklára."
    ),
    en=(
        "{n} possible comparison pairs of the specified type were "
        "refused (missing, ambiguous or inconsistent revision, project or "
        "valid origin). A refusal is not an approval and leaves "
        "engineering coverage incomplete."
    ),
)
NATIVE_CROSS_VIEW_QUARANTINED = define(
    "rpl.native.cross_view_quarantined",
    is_=(
        "{n} möguleg samanburðarpör milli sjónarhorna á "
        "sömu teikningu voru varðveitt en einangruð af keðjulesaranum "
        "(t.d. vantar prentaða flokksathugasemd eða skýra "
        "millimetratilkynningu). Einangruð gögn eru ekki borin saman "
        "og búa ekki til niðurstöðu; þau eru samt ekki fjarvera gagna "
        "og verkfræðileg þekja er ófull."
    ),
    en=(
        "{n} possible comparison pairs between views of the "
        "same drawing were retained but quarantined by the chain reader "
        "(for example a missing printed class annotation or a clear "
        "millimetre declaration). Quarantined data are not compared "
        "and produce no finding; they are still not an absence of data "
        "and engineering coverage is incomplete."
    ),
)
NATIVE_CROSS_VIEW_REFUSALS = define(
    "rpl.native.cross_view_refusals",
    is_=(
        "{n} "
        "samanburðartilvik milli sjónarhorna á sömu teikningu gátu "
        "ekki verið staðfest (sjónarhorn, mælikvarði eða lestur "
        "vantaði eða var óskýr). Þau búa ekki til niðurstöðu og "
        "skilja verkfræðilega þekju óklára."
    ),
    en=(
        "{n} "
        "comparison cases between views of the same drawing could not "
        "be confirmed (view, scale or reading was missing or ambiguous). "
        "They produce no finding and leave engineering coverage "
        "incomplete."
    ),
)
NATIVE_SUBJECT_ANCHOR_SUPPRESSED = define(
    "rpl.native.subject_anchor_suppressed",
    is_=(
        "Samanburður á skilgreindri gerð notar eitt ákvarðað "
        "viðmiðunarblað fyrir hvert viðfang til að koma í veg fyrir "
        "endurteknar spurningar; {n} óbeinum pörum var "
        "sleppt en öll greinanleg gildi viðfangsins eru varðveitt."
    ),
    en=(
        "The comparison of the specified type uses one determined "
        "reference sheet per subject to avoid repeated "
        "questions; {n} indirect pairs were skipped but all detectable "
        "values of the subject are retained."
    ),
)
NATIVE_CROSS_REVISION_GAP = define(
    "rpl.native.cross_revision_gap",
    is_=(
        "VIÐVÖRUN: Samanburður milli teikningaútgáfa lauk ekki "
        "(staða: {gap}). Verkfræðileg þekja er ekki "
        "full; ekki er hægt að fullyrða að allar skýrt aðgreindar "
        "útgáfur hafi verið bornar saman."
    ),
    en=(
        "WARNING: The comparison between drawing revisions did not complete "
        "(status: {gap}). Engineering coverage is not "
        "complete; it cannot be asserted that every clearly distinct "
        "revision was compared."
    ),
)
NATIVE_CROSS_REVISION_ADMITTED = define(
    "rpl.native.cross_revision_admitted",
    is_=(
        "{n} samanburðarpör milli skýrt "
        "aðgreindra útgáfa sömu grunnteikningar voru metin. "
        "Mismunandi gildi er flokkað sem breyting milli útgáfa, "
        "ekki sem staðfest hönnunarvilla; "
        "{tail}"
    ),
    en=(
        "{n} comparison pairs between clearly "
        "distinct revisions of the same base drawing were assessed. "
        "A different value is classified as a change between revisions, "
        "not as a confirmed design defect; "
        "{tail}"
    ),
)
NATIVE_CROSS_REVISION_CHANGES = define(
    "rpl.native.cross_revision_changes",
    is_="{n} breyting(ar) krefjast mannlegrar yfirferðar.",
    en="{n} change(s) require human review.",
)
NATIVE_CROSS_REVISION_NO_CHANGE = define(
    "rpl.native.cross_revision_no_change",
    is_="ekki fannst breyting í viðurkenndum pörum.",
    en="no change was found in the admitted pairs.",
)
NATIVE_CROSS_REVISION_REFUSED = define(
    "rpl.native.cross_revision_refused",
    is_=(
        "{n} möguleg samanburðarpör milli "
        "teikningaútgáfa voru hafnað vegna óstaðfestrar grunnteikningar,"
        " útgáfuauðkennis, verkefnis, teikningarsamhengis eða "
        "gildandi uppruna. Hafnun er ekki samþykki og skilur "
        "verkfræðilega þekju óklára."
    ),
    en=(
        "{n} possible comparison pairs between "
        "drawing revisions were refused because of an unconfirmed base drawing, "
        "revision identity, project, drawing context or "
        "valid origin. A refusal is not an approval and leaves "
        "engineering coverage incomplete."
    ),
)
NATIVE_SUBJECT_LOCAL_UNPROVEN = define(
    "rpl.native.subject_local_unproven",
    is_=(
        "Þar af voru {n} möguleg "
        "samanburðarpör hafnað vegna þess að aðeins lá fyrir "
        "síðutengd prentuð tilvísun milli teikninga, en ekki "
        "staðbundin prentuð kallmerking sem bendir á eina "
        "skilgreinda skoðun og sannar að sama merkingaratriðið "
        "sé í báðum skoðunum. Síðutilvísun ein og sér er ekki "
        "auðkenni verkfræðilegs viðfangs og getur ekki heimilað "
        "samanburð; verkfræðileg þekja er ófull."
    ),
    en=(
        "Of these, {n} possible "
        "comparison pairs were refused because only a page-linked printed "
        "cross-reference between drawings was available, not a "
        "local printed callout that points to one "
        "specified view and proves that the same annotation item is "
        "present in both views. A page reference alone is not an "
        "identifier of an engineering subject and cannot authorize "
        "a comparison; engineering coverage is incomplete."
    ),
)
NATIVE_OCR_OR_UNPROVEN = define(
    "rpl.native.ocr_or_unproven",
    is_=(
        "Þar af voru {n} möguleg samanburðarpör "
        "milli teikningaútgáfa hafnað vegna þess að prentað "
        "teikningarauðkenni var aðeins lesið með OCR, uppruni "
        "auðkennis var ekki staðfestur sem native/fused, eða "
        "nauðsynlegt útgáfu-/verkefnasvið var ekki staðfest sem "
        "native. Skráarnafn er ekki sönnun og OCR-eingöngu "
        "auðkenni getur ekki heimilað útgáfubreytingu; "
        "verkfræðileg þekja er ófull."
    ),
    en=(
        "Of these, {n} possible comparison pairs "
        "between drawing revisions were refused because the printed "
        "drawing identifier was read only by OCR, the identity "
        "origin was not confirmed as native/fused, or the required "
        "revision/project scope was not confirmed as "
        "native. A file name is not proof and an OCR-only "
        "identifier cannot authorize a revision change; "
        "engineering coverage is incomplete."
    ),
)
NATIVE_CROSS_REVISION_QUARANTINED = define(
    "rpl.native.cross_revision_quarantined",
    is_=(
        "{n} möguleg samanburðarpör milli "
        "teikningaútgáfa voru varðveitt en einangruð af "
        "keðjulesaranum. Þau voru ekki borin saman og búa ekki til "
        "niðurstöðu, en eru ekki fjarvera gagna; verkfræðileg þekja "
        "er ófull."
    ),
    en=(
        "{n} possible comparison pairs between "
        "drawing revisions were retained but quarantined by the "
        "chain reader. They were not compared and produce no "
        "finding, but they are not an absence of data; engineering coverage "
        "is incomplete."
    ),
)
NATIVE_NOT_COMPLETED = define(
    "rpl.native.not_completed",
    is_=(
        "V1 samanburður á skilgreindri gerð lauk ekki fyrir þessa "
        "greiningu (staða: {status}"
        "{reason}"
        "); þekja verkfræðilegrar yfirferðar er því ekki full."
    ),
    en=(
        "The V1 comparison of the specified type did not complete for this "
        "analysis (status: {status}"
        "{reason}"
        "); the coverage of the engineering review is therefore not complete."
    ),
)
NATIVE_NOT_COMPLETED_REASON = define(
    "rpl.native.not_completed.reason",
    is_=", ástæða: {reason}",
    en=", reason: {reason}",
)

# -- overall coverage and history --------------------------------------------
OVERALL_PARTIAL = define(
    "rpl.overall.partial",
    is_=(
        "Heildarþekja greiningarinnar er ekki full eftir þessa lotu; "
        "fjarvera niðurstaðna er ekki sönnun um hreina teikningu."
    ),
    en=(
        "The overall analysis coverage is not complete after this run; "
        "an absence of findings is not proof that the drawing is clean."
    ),
)
LEGACY_HISTORY = define(
    "rpl.legacy.history",
    is_=(
        "Gagnagrunnurinn er eldri en v8 og var opnaður án uppfærslu; söguskrá yfirferðar "
        "liggur ekki fyrir og engri sögulegri ákvörðun er búin til. Núverandi yfirferðarstaða "
        "og skýring eru þó varðveitt."
    ),
    en=(
        "The database is older than v8 and was opened without an upgrade; the review history "
        "is unavailable and no historical decision is invented. The current review status "
        "and note are nevertheless retained."
    ),
)

# -- source freshness ---------------------------------------------------------
FRESHNESS_STALE = define(
    "rpl.freshness.stale",
    is_=(
        "VIÐVÖRUN: Upprunateikningar hafa breyst eftir greiningu "
        "({changed} breyttar, {missing} horfnar, {unreadable} ólæsilegar). "
        "Niðurstöður sem byggja á þeim eru ekki staðfestar fyrir núverandi "
        "skrár og eru sýndar sem úreltar. Mannleg yfirferð er varðveitt sem "
        "söguleg ákvörðun; ný greining þarf að staðfesta núverandi gildi."
    ),
    en=(
        "WARNING: The source drawings have changed after the analysis "
        "({changed} changed, {missing} missing, {unreadable} unreadable). "
        "Findings that rest on them are not confirmed for the current "
        "files and are shown as stale. The human review is retained as a "
        "historical decision; a new analysis must confirm the current values."
    ),
)
FRESHNESS_VERIFICATION_LIMITED = define(
    "rpl.freshness.verification_limited",
    is_=(
        "VIÐVÖRUN: Ekki tókst að sannreyna að upprunateikningar séu óbreyttar "
        "(t.d. vegna þess að upprunamappa er ekki aðgengileg). Núverandi "
        "vélræn staðfesting er felld niður þar til sannreyning tekst; þetta "
        "er ekki fullyrðing um að skrárnar hafi breyst. Mannleg yfirferð er "
        "varðveitt."
    ),
    en=(
        "WARNING: It could not be verified that the source drawings are unchanged "
        "(for example because the source folder is unavailable). The current "
        "machine confirmation is withheld until verification succeeds; this "
        "is not an assertion that the files have changed. The human review is "
        "retained."
    ),
)

# -- V2 engineering completeness ---------------------------------------------
V2_INCOMPLETE = define(
    "rpl.v2.incomplete",
    is_=(
        "Greiningin er ÓLOKIN verkfræðileg yfirferð: nauðsynleg sönnunargögn eða "
        "samanburðir lágu ekki fyrir ({n} óleyst atriði). Niðurstöður "
        "endurspegla ekki heildstæða yfirferð."
    ),
    en=(
        "The analysis is an INCOMPLETE engineering review: required evidence or "
        "comparisons were unavailable ({n} unresolved items). The findings "
        "do not reflect a complete review."
    ),
)
V2_NO_COMPARISON = define(
    "rpl.v2.no_comparison",
    is_=(
        "Enginn sambærilegur samanburður milli teikninga var vistaður. Það er "
        "skortsstaða í yfirferðinni, ekki staðfesting á því að teikningarnar séu "
        "samhljóða."
    ),
    en=(
        "No comparable comparison between drawings was recorded. That is "
        "a coverage gap in the review, not a confirmation that the drawings are "
        "consistent."
    ),
)

# -- inventory / extraction ---------------------------------------------------
INVENTORY_EXTRACTION_PARTIAL = define(
    "rpl.inventory.extraction_partial",
    is_=(
        "Útdráttur: {processed} af {total} blaðsíðum náðu tölfræðilegu "
        "lokastigi; {incomplete} eru ókláraðar eða í bið "
        "(þar af {failed} mistókust). Niðurstöður og pakkaathuganir ber að "
        "lesa með þeim fyrirvara."
    ),
    en=(
        "Extraction: {processed} of {total} pages reached the statistical "
        "final stage; {incomplete} are incomplete or pending "
        "(of which {failed} failed). The findings and package checks should be "
        "read with that caveat."
    ),
)
INVENTORY_ALTERNATIVE_PAGES = define(
    "rpl.inventory.alternative_pages",
    is_=(
        "{n} blaðsíður bera ekkert textalag og krefjast sjónræns "
        "lestrar. Þær eru skráðar sem útdráttur lokið í tölfræðinni en eru ekki "
        "fullgreindar fyrr en sjónræna lestrinum er lokið."
    ),
    en=(
        "{n} pages carry no text layer and require visual "
        "reading. They are recorded as extraction complete in the statistics but are not "
        "fully analysed until the visual reading is complete."
    ),
)
INVENTORY_UNACCOUNTED = define(
    "rpl.inventory.unaccounted",
    is_=(
        "{n} af {m} skráðum inntökum luku ekki "
        "fullri vinnslu, bera ekkert skráð teikningarauðkenni, eru óstudd eða "
        "krefjast sjónræns lestrar; pakkaathuganir ber að lesa í því ljósi."
    ),
    en=(
        "{n} of {m} recorded inputs did not complete "
        "full processing, carry no recorded drawing identifier, are unsupported or "
        "require visual reading; package checks should be read in that light."
    ),
)
INVENTORY_UNSUPPORTED = define(
    "rpl.inventory.unsupported_inputs",
    is_=(
        "{n} valin inntök eru ekki studdar PDF-teikningar og voru "
        "ekki greind. Þau eru skráð með skýrri stöðu en ekki sem unnar teikningar."
    ),
    en=(
        "{n} selected inputs are not supported PDF drawings and were "
        "not analysed. They are recorded with an explicit status but not as processed drawings."
    ),
)
INVENTORY_CORRUPT = define(
    "rpl.inventory.corrupt_inputs",
    is_=(
        "{n} valin PDF-inntök eru gölluð, ólæsileg, dulrituð eða án síðna. "
        "Þau dragast ekki úr upptalningunni og eru ekki talin greind."
    ),
    en=(
        "{n} selected PDF inputs are corrupt, unreadable, encrypted or have no pages. "
        "They are not deducted from the list and are not counted as analysed."
    ),
)
INVENTORY_DUPLICATES = define(
    "rpl.inventory.duplicate_inputs",
    is_=(
        "{n} valin inntök endurnýta sama efnissönnun og annað inntak. "
        "Hvert tilvik heldur eigin auðkenni og stöðu; sönnunin er sameiginleg."
    ),
    en=(
        "{n} selected inputs reuse the same content proof as another input. "
        "Each case keeps its own identity and status; the proof is shared."
    ),
)

# -- package review -----------------------------------------------------------
REVIEW_AVAILABLE = define(
    "rpl.review.available",
    is_=(
        "Teikningasafnsyfirferð sýnir prentaðar tilvísanir og hvort markteikning "
        "finnist í því safni sem var lagt fram. Hún fullyrðir ekki að tilvísun "
        "sé skilyrt afhending, hönnunarvilla eða að útdráttur hafi mistekist."
    ),
    en=(
        "The drawing-set review shows printed references and whether the target drawing "
        "is found in the submitted set. It does not assert that a reference "
        "is a required deliverable, a design defect, or that extraction failed."
    ),
)
REVIEW_MISSING_TARGET = define(
    "rpl.review.missing_target",
    is_=(
        "Þegar markteikning finnst ekki í safninu er það skráð sem "
        "pakkaathugun; teikningalisti eða skilaskrá þarf til að staðfesta "
        "hvort henni eigi að fylgja."
    ),
    en=(
        "When the target drawing is not found in the set it is recorded as a "
        "package check; a drawing list or submittal register is needed to confirm "
        "whether it should accompany the set."
    ),
)

# -- V1 visual execution limitation lines ------------------------------------
V1_COMPLETED_WITH_FAILURES = define(
    "rpl.v1.completed_with_failures",
    is_=(
        "VIÐVÖRUN: Sjónræn greining lauk með villum: "
        "{detail}"
        ". Verkfræðileg þekja er ekki full fyrir það umfang; fyrirliggjandi "
        "V1 samanburðarniðurstöður haldast sýnilegar en krefjast mannlegrar "
        "yfirferðar."
    ),
    en=(
        "WARNING: The visual analysis completed with errors: "
        "{detail}"
        ". Engineering coverage is not complete for that scope; the existing "
        "V1 comparison findings remain visible but require human "
        "review."
    ),
)
V1_FAILED = define(
    "rpl.v1.failed",
    is_=(
        "VIÐVÖRUN: Sjónræn greining mistókst. Verkfræðileg þekja er ekki full; "
        "fyrirliggjandi V1 samanburðarniðurstöður haldast sýnilegar en krefjast "
        "mannlegrar yfirferðar."
    ),
    en=(
        "WARNING: The visual analysis failed. Engineering coverage is not complete; "
        "the existing V1 comparison findings remain visible but require "
        "human review."
    ),
)
V1_STOPPED = define(
    "rpl.v1.stopped",
    is_=(
        "VIÐVÖRUN: Sjónræn greining stöðvaðist og er ekki full. Verkfræðileg "
        "þekja er ekki full; hægt er að halda áfram og ljúka henni."
    ),
    en=(
        "WARNING: The visual analysis was stopped and is not complete. Engineering "
        "coverage is not complete; it can be resumed and finished."
    ),
)
V1_INTERRUPTED = define(
    "rpl.v1.interrupted",
    is_=(
        "VIÐVÖRUN: Sjónræn greining rofnaði og er ekki full. Verkfræðileg "
        "þekja er ekki full; hægt er að halda áfram og ljúka henni."
    ),
    en=(
        "WARNING: The visual analysis was interrupted and is not complete. Engineering "
        "coverage is not complete; it can be resumed and finished."
    ),
)
V1_PAUSED = define(
    "rpl.v1.paused",
    is_=(
        "VIÐVÖRUN: Sjónræn greining er í bið og er ekki full. Verkfræðileg "
        "þekja er ekki full fyrr en henni er haldið áfram og henni lokið."
    ),
    en=(
        "WARNING: The visual analysis is paused and is not complete. Engineering "
        "coverage is not complete until it is resumed and finished."
    ),
)
V1_RUNNING = define(
    "rpl.v1.running",
    is_=(
        "VIÐVÖRUN: Sjónræn greining er enn í vinnslu. Verkfræðileg þekja er "
        "ekki full fyrr en henni lýkur."
    ),
    en=(
        "WARNING: The visual analysis is still running. Engineering coverage is "
        "not complete until it finishes."
    ),
)
V1_COMPLETED_WITH_LIMITS = define(
    "rpl.v1.completed_with_limits",
    is_=(
        "VIÐVÖRUN: Sjónræn greining kláraði ekki allar blaðsíður "
        "({n} af {m} eru ekki fullgreindar). "
        "Verkfræðileg þekja er ekki full fyrir það umfang."
    ),
    en=(
        "WARNING: The visual analysis did not finish all pages "
        "({n} of {m} are not fully analysed). "
        "Engineering coverage is not complete for that scope."
    ),
)
V1_UNKNOWN = define(
    "rpl.v1.unknown",
    is_=(
        "VIÐVÖRUN: Staða sjónrænnar greiningar er ekki staðfest í vistuðum "
        "gögnum; ekki er hægt að fullyrða fulla verkfræðilega þekju."
    ),
    en=(
        "WARNING: The status of the visual analysis is not confirmed in the recorded "
        "data; full engineering coverage cannot be asserted."
    ),
)
V1_DETAIL_TASKS = define(
    "rpl.v1.detail.tasks",
    is_="{n} af {m} sjónrænum verkum mistókust",
    en="{n} of {m} visual tasks failed",
)
V1_DETAIL_PAGES_FAILED = define(
    "rpl.v1.detail.pages_failed",
    is_=" og {n} af {m} blaðsíðum mistókust",
    en=" and {n} of {m} pages failed",
)
V1_DETAIL_PAGES_NOT_FULL = define(
    "rpl.v1.detail.pages_not_full",
    is_=" og {n} af {m} blaðsíðum eru ekki fullgreindar",
    en=" and {n} of {m} pages are not fully analysed",
)

# -- provider usage limitation lines -----------------------------------------
PROVIDER_EXTERNAL_REQUESTS = define(
    "rpl.provider.external.requests",
    is_=(
        "Staðfest utanaðkomandi gervigreindarnotkun: "
        "{n} lifandi beiðni/beiðnir eru skráðar. Ekki er fullyrt að "
        "hver beiðni hafi skilað nothæfri verkfræðiniðurstöðu."
    ),
    en=(
        "Confirmed external AI usage: "
        "{n} live request(s) are recorded. It is not asserted that "
        "each request produced a usable engineering result."
    ),
)
PROVIDER_EXTERNAL_RESPONSES = define(
    "rpl.provider.external.responses",
    is_=(
        "Staðfest utanaðkomandi gervigreindarnotkun: "
        "{n} svar/svör bárust frá "
        "{provider}"
        ". Það staðfestir samskipti; ekki er fullyrt að hvert svar hafi "
        "skilað nothæfri verkfræðiniðurstöðu."
    ),
    en=(
        "Confirmed external AI usage: "
        "{n} response(s) were received from "
        "{provider}"
        ". That confirms communication; it is not asserted that each response "
        "produced a usable engineering result."
    ),
)
PROVIDER_MODEL_EXTERNAL = define(
    "rpl.provider.model.external",
    is_="Líkan: {model} (utanaðkomandi sjónræn greining).",
    en="Model: {model} (external visual analysis).",
)
PROVIDER_ATTEMPTED_REFUSED = define(
    "rpl.provider.attempted_refused",
    is_=(
        "Tilraun var gerð að utanaðkomandi gervigreind en henni var hafnað "
        "staðbundið ({n} tilraun(ir)); ekkert utanaðkomandi svar barst."
    ),
    en=(
        "An external AI attempt was made but was refused "
        "locally ({n} attempt(s)); no external response was received."
    ),
)
PROVIDER_MODEL_CONFIGURED = define(
    "rpl.provider.model.configured",
    is_="Uppsett líkan: {model} (notkun ekki staðfest).",
    en="Configured model: {model} (usage not confirmed).",
)
PROVIDER_SCRIPTED = define(
    "rpl.provider.scripted",
    is_=(
        "Þessi keyrsla notaði prófunarsvör (offline fixture); engin "
        "raunveruleg sending átti sér stað og ekki er um líkan í beinni "
        "notkun að ræða."
    ),
    en=(
        "This run used test responses (offline fixture); no "
        "real transmission took place and this is not a model in live "
        "use."
    ),
)
PROVIDER_OFFLINE = define(
    "rpl.provider.offline",
    is_=(
        "Engin utanaðkomandi gervigreindargreining var keyrð í þessari lotu; "
        "allar niðurstöður koma úr staðbundinni greiningu eða eru óstuddar "
        "tillögur sem skráðar eru sem slíkar."
    ),
    en=(
        "No external AI analysis was run in this run; "
        "all findings come from local analysis or are unsupported "
        "suggestions recorded as such."
    ),
)
PROVIDER_MODEL_INSTALLED_NOT_USED = define(
    "rpl.provider.model.installed_not_used",
    is_="Líkan: {model} (uppsett en ekki notað).",
    en="Model: {model} (configured but not used).",
)
PROVIDER_CONFIGURED_NOT_INVOKED = define(
    "rpl.provider.configured_not_invoked",
    is_=(
        "Uppsett gervigreindarþjónusta var ekki kölluð: engin beiðni og ekkert "
        "svar er skráð. Ekki er hægt að staðfesta að greiningin hafi verið "
        "alfarið staðbundin."
    ),
    en=(
        "The configured AI service was not called: no request and no "
        "response is recorded. It cannot be confirmed that the analysis was "
        "entirely local."
    ),
)
PROVIDER_NO_VISUAL_PASS = define(
    "rpl.provider.no_visual_pass",
    is_=(
        "Engin sjónræn gervigreindarkeyrsla er skráð í þessari lotu; skýrslan "
        "fullyrðir hvorki notkun né útilokun utanaðkomandi þjónustu."
    ),
    en=(
        "No visual AI run is recorded for this run; the report "
        "asserts neither the use nor the exclusion of an external service."
    ),
)
PROVIDER_UNKNOWN = define(
    "rpl.provider.unknown",
    is_=(
        "Ekki er hægt að staðfesta hvort utanaðkomandi gervigreind var notuð; "
        "bókhald um beiðnir/svör vantar eða er óljóst. Skýrslan fullyrðir ekki að "
        "greiningin sé staðbundin."
    ),
    en=(
        "It cannot be confirmed whether external AI was used; "
        "the request/response accounting is missing or unclear. The report does not assert that "
        "the analysis is local."
    ),
)

# A provider name list can be empty; the Icelandic and English noun is a message.
EXTERNAL_SERVICE = define(
    "rpl.provider.external_service",
    is_="utanaðkomandi þjónustu",
    en="an external service",
)
