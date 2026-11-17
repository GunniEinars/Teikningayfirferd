"""Catalogue: assistant coverage answers (EV-15B-4b).

Icelandic templates are the former f-strings of ``review_assistant._coverage_answer`` and
its helpers, byte for byte (the golden test ``tests/test_ev15b4b_assistant_english.py``
proves it). English presents the same facts with the same hedges; it never adds, removes or
strengthens a limitation. Coverage limitation sentences that arrive as finished contract
text are embedded with ``known()`` (they follow the contract's locale and are a declared
gap when the contract was built in Icelandic).
"""
from __future__ import annotations

from .core import define

# --- coverage status labels ------------------------------------------------
LABEL_FULLY_ANALYZED = define(
    "acov.label.fully_analyzed", is_="full greining", en="full analysis"
)
LABEL_ANALYZED_WITH_FINDINGS = define(
    "acov.label.analyzed_with_findings",
    is_="greining lokið með athugasemdum",
    en="analysis complete with findings",
)
LABEL_ANALYZED_WITH_NO_REPORTABLE_FINDINGS = define(
    "acov.label.analyzed_with_no_reportable_findings",
    is_="greining lokið án skýrsluhæfra athugasemda",
    en="analysis complete with no reportable findings",
)
LABEL_PARTIALLY_ANALYZED = define(
    "acov.label.partially_analyzed",
    is_="hlutaþekja — verkfræðilegri yfirferð er ekki lokið",
    en="partial coverage — the engineering review is not complete",
)
LABEL_NOT_ANALYZED = define(
    "acov.label.not_analyzed", is_="ógreint", en="not analysed"
)
LABEL_NOT_EVALUATED = define(
    "acov.label.not_evaluated", is_="þekja ekki metin", en="coverage not evaluated"
)
LABEL_NOT_RUN = define(
    "acov.label.not_run", is_="greining ekki keyrð", en="analysis not run"
)
LABEL_FAILED = define(
    "acov.label.failed", is_="greining mistókst", en="analysis failed"
)
LABEL_COMPLETED = define("acov.label.completed", is_="lokið", en="completed")
LABEL_PAUSED = define("acov.label.paused", is_="í bið", en="paused")
LABEL_STOPPED = define("acov.label.stopped", is_="stöðvuð", en="stopped")
LABEL_INTERRUPTED = define("acov.label.interrupted", is_="rofinn", en="interrupted")

COVERAGE_STATUS_LABELS = {
    "fully_analyzed": LABEL_FULLY_ANALYZED,
    "analyzed_with_findings": LABEL_ANALYZED_WITH_FINDINGS,
    "analyzed_with_no_reportable_findings": LABEL_ANALYZED_WITH_NO_REPORTABLE_FINDINGS,
    "partially_analyzed": LABEL_PARTIALLY_ANALYZED,
    "not_analyzed": LABEL_NOT_ANALYZED,
    "not_evaluated": LABEL_NOT_EVALUATED,
    "not_run": LABEL_NOT_RUN,
    "failed": LABEL_FAILED,
    "completed": LABEL_COMPLETED,
    "paused": LABEL_PAUSED,
    "stopped": LABEL_STOPPED,
    "interrupted": LABEL_INTERRUPTED,
}

# --- local VLM status labels ----------------------------------------------
VLM_LABEL_NOT_CONFIGURED = define(
    "acov.vlm_status.not_configured", is_="ekki stillt", en="not configured"
)
VLM_LABEL_NOT_REQUESTED = define(
    "acov.vlm_status.not_requested", is_="ekki beðið um", en="not requested"
)
VLM_LABEL_NOT_APPLICABLE = define(
    "acov.vlm_status.not_applicable", is_="ekki viðeigandi", en="not applicable"
)
VLM_LABEL_NOT_RUN = define(
    "acov.vlm_status.not_run", is_="ekki keyrt", en="not run"
)
VLM_LABEL_AVAILABLE_UNUSED = define(
    "acov.vlm_status.available_unused",
    is_="tiltækt en notað ekki",
    en="available but not used",
)
VLM_LABEL_COMPLETED = define(
    "acov.vlm_status.completed", is_="lokið", en="completed"
)
VLM_LABEL_PAUSED = define("acov.vlm_status.paused", is_="í bið", en="paused")
VLM_LABEL_STOPPED = define(
    "acov.vlm_status.stopped", is_="stöðvuð", en="stopped"
)
VLM_LABEL_INTERRUPTED = define(
    "acov.vlm_status.interrupted", is_="rofinn", en="interrupted"
)
VLM_LABEL_FAILED = define(
    "acov.vlm_status.failed", is_="mistókst", en="failed"
)

VLM_STATUS_LABELS = {
    "not_configured": VLM_LABEL_NOT_CONFIGURED,
    "not_requested": VLM_LABEL_NOT_REQUESTED,
    "not_applicable": VLM_LABEL_NOT_APPLICABLE,
    "not_run": VLM_LABEL_NOT_RUN,
    "available_unused": VLM_LABEL_AVAILABLE_UNUSED,
    "completed": VLM_LABEL_COMPLETED,
    "paused": VLM_LABEL_PAUSED,
    "stopped": VLM_LABEL_STOPPED,
    "interrupted": VLM_LABEL_INTERRUPTED,
    "failed": VLM_LABEL_FAILED,
}

# --- page coverage phrase --------------------------------------------------
PAGES_LEGACY = define(
    "acov.pages.legacy",
    is_="{total} síður skráðar; lestrarþekja þessarar keyrslu er ekki metin",
    en=(
        "{total} pages recorded; reading coverage of this run is not evaluated"
    ),
)
PAGES_COUNT = define(
    "acov.pages.count",
    is_="{evaluated} af {total} síðum metnar",
    en="{evaluated} of {total} pages evaluated",
)

# --- coverage.ocr ----------------------------------------------------------
OCR_NONE = define(
    "acov.ocr.none",
    is_=(
        "Nei, staðbundið OCR var ekki notað í þessari yfirferð (engar síður "
        "þurftu aðra lestur og engir OCR-textar eru skráðir). Vektorgögn "
        "PDF-skrárnar voru notuð þar sem þau voru til staðar."
    ),
    en=(
        "No, local OCR was not used in this review (no pages needed another "
        "reading and no OCR texts are recorded). The PDF's vector data was used "
        "where it was available."
    ),
)
OCR_PRIOR = define(
    "acov.ocr.prior",
    is_="Engin síða þurfti OCR í þessari keyrslu, en OCR-textar eru skráðir frá fyrri vinnslu.",
    en=(
        "No page needed OCR in this run, but OCR texts are recorded from earlier "
        "processing."
    ),
)
OCR_NONE_COMPLETED = define(
    "acov.ocr.none_completed",
    is_=(
        "OCR var nauðsynlegt á {required} síðum en engin síða var OCR-uð. Því er "
        "ekki hægt að fullyrða að OCR hafi skilað texta."
    ),
    en=(
        "OCR was needed on {required} pages but no page was OCR-processed. It "
        "therefore cannot be stated that OCR produced text."
    ),
)
OCR_PARTIAL = define(
    "acov.ocr.partial",
    is_=(
        "OCR var keyrð á síðum sem þurftu hana (fjöldi síðna: {required}). Á þeim "
        "voru {regions_completed} af {regions_total} svæðum lesin. Á hinum svæðunum "
        "fann OCR engan texta (til dæmis línur eða tákn) eða las hann ekki, svo "
        "síðurnar teljast aðeins lesnar að hluta með OCR."
    ),
    en=(
        "OCR was run on {required} page(s) that needed it. On them, "
        "{regions_completed} of {regions_total} regions were read. In the other regions "
        "OCR found no text (for example lines or symbols) or did not read it, so the "
        "pages count as only partly read with OCR."
    ),
)
OCR_ONE = define(
    "acov.ocr.one",
    is_=(
        "Já, staðbundið OCR var notað: 1 síða þurfti aðra lestur og var OCR-uð."
    ),
    en=(
        "Yes, local OCR was used: 1 page needed another reading and was "
        "OCR-processed."
    ),
)
OCR_MANY = define(
    "acov.ocr.many",
    is_=(
        "Já, staðbundið OCR var notað: {completed} af {required} síðum sem þurftu "
        "aðra lestur voru OCR-aðar."
    ),
    en=(
        "Yes, local OCR was used: {completed} of {required} pages that needed "
        "another reading were OCR-processed."
    ),
)
OCR_REGIONS = define(
    "acov.ocr.regions",
    is_="OCR var unnið á {completed} af {total} svæðum.",
    en="OCR was performed on {completed} of {total} regions.",
)
OCR_ANNOTATIONS_NONE = define(
    "acov.ocr.annotations_none",
    is_="Engir málsetningartextar fundust með OCR.",
    en="No dimension texts were found by OCR.",
)
OCR_ANNOTATIONS_ONE = define(
    "acov.ocr.annotations_one",
    is_="1 málsetningartexti fannst með OCR.",
    en="1 dimension text was found by OCR.",
)
OCR_ANNOTATIONS_MANY = define(
    "acov.ocr.annotations_many",
    is_="{n} málsetningartextar fundust með OCR.",
    en="{n} dimension texts were found by OCR.",
)
OCR_CORROBORATED_ONE = define(
    "acov.ocr.corroborated_one",
    is_="1 þeirra fékk óháða sannreyningu",
    en="1 of them received independent confirmation",
)
OCR_CORROBORATED_MANY = define(
    "acov.ocr.corroborated_many",
    is_="{n} þeirra fengu óháða sannreyningu",
    en="{n} of them received independent confirmation",
)
OCR_ADMITTED_ONE = define(
    "acov.ocr.admitted_one", is_="1 var notaður", en="1 was used"
)
OCR_ADMITTED_MANY = define(
    "acov.ocr.admitted_many", is_="{n} voru notaðir", en="{n} were used"
)
OCR_SUMMARY = define(
    "acov.ocr.summary",
    is_=(
        "{corroborated} úr vektorrúmfræði og mælikvarða og {admitted} í "
        "verkfræðilegan samanburð. OCR-texti einn og sér er ekki verkfræðileg "
        "sönnun."
    ),
    en=(
        "{corroborated} from vector geometry and scale and {admitted} into an "
        "engineering comparison. OCR text alone is not engineering proof."
    ),
)
OCR_DOCUMENTARY_QUALIFIED = define(
    "acov.ocr.documentary_qualified",
    is_=(
        "Auk þess uppfylla {n} OCR-tilvísun(ir) endurtekna athugun á a.m.k. "
        "tveimur ólíkum skönnuðum blaðsíðum og eru lagðar fyrir yfirferð (R-D2); "
        "þær staðfesta hvorki villu né vantaða teikningu."
    ),
    en=(
        "In addition, {n} OCR reference(s) satisfy the repeated examination on "
        "at least two different scanned pages and are put forward for review "
        "(R-D2); they confirm neither an error nor a missing drawing."
    ),
)

# --- coverage.vlm ----------------------------------------------------------
VLM_UNAVAILABLE = define(
    "acov.vlm.unavailable",
    is_="Staðbundin myndgervigreind (VLM) var ekki keyrð í þessari yfirferð.",
    en="Local visual language model (VLM) analysis was not run in this review.",
)
VLM_NOT_APPLICABLE = define(
    "acov.vlm.not_applicable",
    is_="Staðbundið VLM var ekki viðeigandi (staða: {label}).",
    en="The local VLM was not applicable (status: {label}).",
)
VLM_FAILED = define(
    "acov.vlm.failed",
    is_=(
        "Staðbundið VLM var reynt en mistókst áður en líkan var kallað (staða: "
        "{label})."
    ),
    en=(
        "The local VLM was attempted but failed before a model was called "
        "(status: {label})."
    ),
)
VLM_NOT_USED = define(
    "acov.vlm.not_used",
    is_="Staðbundið VLM var ekki notað (staða: {label}).",
    en="The local VLM was not used (status: {label}).",
)
VLM_CANDIDATES_ADVISORY = define(
    "acov.vlm.candidates_advisory",
    is_="{n} tillögur eru skráðar sem ráðgefandi.",
    en="{n} proposals are recorded as advisory.",
)
VLM_USED = define(
    "acov.vlm.used",
    is_=(
        "Já, staðbundið VLM var notað: {calls} af {planned} fyrirspurnum keyrðar "
        "(staða: {label})."
    ),
    en=(
        "Yes, the local VLM was used: {calls} of {planned} queries were run "
        "(status: {label})."
    ),
)
VLM_NOT_COMPLETED = define(
    "acov.vlm.not_completed", is_="Passinu lauk ekki.", en="The pass did not complete."
)
VLM_CANDIDATES_WERE = define(
    "acov.vlm.candidates_were",
    is_="{n} tillögur voru skráðar sem ráðgefandi.",
    en="{n} proposals were recorded as advisory.",
)
VLM_ADMITTED = define(
    "acov.vlm.admitted",
    is_=(
        "{admitted} tillögur voru samþykktar inn í verkfræðilega greiningu og "
        "leiddu til {comparisons} samanburða og {findings} athugasemda."
    ),
    en=(
        "{admitted} proposals were admitted into the engineering analysis and "
        "led to {comparisons} comparisons and {findings} findings."
    ),
)
VLM_NONE_ADMITTED = define(
    "acov.vlm.none_admitted",
    is_=(
        "Engin tillaga var samþykkt og VLM bætti engu við verkfræðilegar "
        "niðurstöður. Það er ráðgefandi og hefur enga verkfræðilega heimild."
    ),
    en=(
        "No proposal was admitted and the VLM added nothing to the engineering "
        "results. It is advisory and has no engineering authority."
    ),
)

# --- coverage.why_not_compared --------------------------------------------
WNC_INTRO = define(
    "acov.wnc.intro",
    is_=(
        "Ástæður þess að samanburður var ekki gerður koma úr skráðri þekju, ekki "
        "úr ágiskun."
    ),
    en=(
        "The reasons a comparison was not made come from recorded coverage, not "
        "from guesswork."
    ),
)
WNC_NO_STATUS = define(
    "acov.wnc.no_status",
    is_=(
        "V1 samanburðarstaða er ekki skráð; því er ekki hægt að fullyrða að leit "
        "hafi farið fram."
    ),
    en=(
        "The V1 comparison status is not recorded; it therefore cannot be stated "
        "that a search took place."
    ),
)
WNC_NOT_COMPLETED = define(
    "acov.wnc.not_completed",
    is_=(
        "V1 samanburði lauk ekki (staða: {status}); því er ekki hægt að fullyrða "
        "að enginn samanburðarhæfur þáttur hafi fundist."
    ),
    en=(
        "The V1 comparison did not complete (status: {status}); it therefore "
        "cannot be stated that no comparable item was found."
    ),
)
WNC_NONE_FOUND = define(
    "acov.wnc.none_found",
    is_=(
        "V1 samanburður lauk og fann engan samanburðarhæfan þátt (engar "
        "samanburðarhæfar málsetningar með sama auðkenni)."
    ),
    en=(
        "The V1 comparison completed and found no comparable item (no comparable "
        "dimensions with the same identifier)."
    ),
)
WNC_PAIRS = define(
    "acov.wnc.pairs",
    is_="V1 skoðaði {pairs} möguleg pör og hafnaði {refused}.",
    en="V1 examined {pairs} possible pairs and refused {refused}.",
)
WNC_CROSS_VIEW = define(
    "acov.wnc.cross_view",
    is_="Fjölteikningssamanburður (sama blað, ólíkar séðar) samþykkti {n} pör.",
    en="The multi-drawing comparison (same sheet, different views) admitted {n} pairs.",
)
WNC_CROSS_REVISION = define(
    "acov.wnc.cross_revision",
    is_="Útgáfusamanburður samþykkti {n} pör.",
    en="The revision comparison admitted {n} pairs.",
)
WNC_GRID_QUAL_INDEPENDENT = define(
    "acov.wnc.grid_qual_independent",
    is_="{n} gildisfrjálsra hnitnetssamsvarana",
    en="{n} value-independent grid-system correspondences",
)
WNC_GRID_QUAL_CONFIRMED = define(
    "acov.wnc.grid_qual_confirmed",
    is_="{n} staðfestra hnitnetssamsvarana",
    en="{n} confirmed grid-system correspondences",
)
WNC_GRID_DIFFERENT = define(
    "acov.wnc.grid_different",
    is_=" {n} þeirra sýndu frábrugðið skráð gildi; það er rannsóknarathugun, ekki staðfestur galli.",
    en=(
        " {n} of them showed a different recorded value; that is an investigative "
        "observation, not a confirmed defect."
    ),
)
WNC_GRID_ADMITTED = define(
    "acov.wnc.grid_admitted",
    is_=(
        "{subjects} grid-ásviðföng eru skráð sem viðföng; {admitted} þeirra voru "
        "borin saman innan {qualification}. Samsvörunin byggist á óháðum "
        "hnitnetssönnunargögnum, ekki á því að gildin séu jöfn; gildin eru borin "
        "saman eftir á.{different} Önnur eru ekki borin saman því milli-síðna "
        "grid-auðkenning er ekki staðfest; jöfn gildi eða sama ásmerking ein sér "
        "er ekki sama ás."
    ),
    en=(
        "{subjects} grid-axis subjects are recorded as subjects; {admitted} of "
        "them were compared within {qualification}. The correspondence rests on "
        "independent grid evidence, not on the values being equal; the values "
        "are compared afterwards.{different} Others are not compared because "
        "the cross-page grid identification is not confirmed; equal values or "
        "the same axis label alone are not the same axis."
    ),
)
WNC_GRID_NONE = define(
    "acov.wnc.grid_none",
    is_=(
        "{subjects} grid-ásviðföng eru skráð sem viðföng, en milli-síðna "
        "grid-auðkenning er ekki staðfest og því voru þau ekki borin saman; jöfn "
        "gildi eða sama ásmerking ein sér er ekki sama ás."
    ),
    en=(
        "{subjects} grid-axis subjects are recorded as subjects, but the "
        "cross-page grid identification is not confirmed and they were therefore "
        "not compared; equal values or the same axis label alone are not the "
        "same axis."
    ),
)
WNC_NOT_ELIGIBLE = define(
    "acov.wnc.not_eligible",
    is_="{n} pör voru ekki gjaldgeng í samanburð.",
    en="{n} pairs were not eligible for comparison.",
)
WNC_OCR = define(
    "acov.wnc.ocr",
    is_=(
        "{total} OCR-textar fundust en aðeins {admitted} þeirra voru notaðir í "
        "samanburð; OCR-texti einn og sér er ráðgefandi."
    ),
    en=(
        "{total} OCR texts were found but only {admitted} of them were used in a "
        "comparison; OCR text alone is advisory."
    ),
)
WNC_REFUSALS = define(
    "acov.wnc.refusals",
    is_="Skráðar höfnunarástæður: {items}.",
    en="Recorded refusal reasons: {items}.",
)
WNC_ALTERNATIVE = define(
    "acov.wnc.alternative",
    is_=(
        "{n} síður þurftu aðra lestur og höfðu ekki fulla vektorrúmfræði og "
        "mælikvarða."
    ),
    en=(
        "{n} pages needed another reading and did not have complete vector "
        "geometry and scale."
    ),
)
WNC_GAP = define(
    "acov.wnc.gap",
    is_="Verkfræðileg þekja er ekki full: {gap}.",
    en="Engineering coverage is not complete: {gap}.",
)

# --- coverage.limitations --------------------------------------------------
LIM_ALTERNATIVE_ONE = define(
    "acov.lim.alternative_one",
    is_=(
        "1 síða þurfti aðra lestur (t.d. OCR) og var ekki lesin úr vektorgögnum "
        "PDF-skrárinnar."
    ),
    en=(
        "1 page needed another reading (e.g. OCR) and was not read from the PDF's "
        "vector data."
    ),
)
LIM_ALTERNATIVE_MANY = define(
    "acov.lim.alternative_many",
    is_=(
        "{n} síður þurftu aðra lestur (t.d. OCR) og voru ekki lesnar úr "
        "vektorgögnum PDF-skrárinnar."
    ),
    en=(
        "{n} pages needed another reading (e.g. OCR) and were not read from the "
        "PDF's vector data."
    ),
)
LIM_FAILED_ONE = define(
    "acov.lim.failed_one", is_="1 síða mistókst í lestri.", en="1 page failed in reading."
)
LIM_FAILED_MANY = define(
    "acov.lim.failed_many",
    is_="{n} síður mistókust í lestri.",
    en="{n} pages failed in reading.",
)
LIM_AMBIGUOUS_ONE = define(
    "acov.lim.ambiguous_one",
    is_="1 síða hefur tvíræða auðkenningu.",
    en="1 page has an ambiguous identification.",
)
LIM_AMBIGUOUS_MANY = define(
    "acov.lim.ambiguous_many",
    is_="{n} síður hafa tvíræða auðkenningu.",
    en="{n} pages have an ambiguous identification.",
)
LIM_UNRESOLVED_ONE = define(
    "acov.lim.unresolved_one",
    is_="1 síða hefur óleyst auðkenni.",
    en="1 page has an unresolved identifier.",
)
LIM_UNRESOLVED_MANY = define(
    "acov.lim.unresolved_many",
    is_="{n} síður hafa óleyst auðkenni.",
    en="{n} pages have an unresolved identifier.",
)
LIM_OCR_PARTIAL = define(
    "acov.lim.ocr_partial",
    is_=(
        "OCR: síður sem þurftu OCR voru lesnar að hluta (fjöldi síðna: {required}; "
        "svæði lesin: {regions_completed} af {regions_total})."
    ),
    en=(
        "OCR: {required} page(s) needing OCR were read partially (regions read: "
        "{regions_completed} of {regions_total})."
    ),
)
LIM_OCR_PAGES = define(
    "acov.lim.ocr_pages",
    is_="OCR: {completed} af {required} síðum voru OCR-aðar.",
    en="OCR: {completed} of {required} pages were OCR-processed.",
)
LIM_OCR_ANN_ONE = define(
    "acov.lim.ocr_ann_one",
    is_="1 málsetningartexti fannst;",
    en="1 dimension text was found;",
)
LIM_OCR_ANN_MANY = define(
    "acov.lim.ocr_ann_many",
    is_="{n} málsetningartextar fundust;",
    en="{n} dimension texts were found;",
)
LIM_OCR_CORR_ONE = define(
    "acov.lim.ocr_corr_one",
    is_="1 fékk staðfesta rúmfræði og mælikvarða",
    en="1 received confirmed geometry and scale",
)
LIM_OCR_CORR_MANY = define(
    "acov.lim.ocr_corr_many",
    is_="{n} fengu staðfesta rúmfræði og mælikvarða",
    en="{n} received confirmed geometry and scale",
)
LIM_OCR_ADMIT_ONE = define(
    "acov.lim.ocr_admit_one",
    is_="og 1 var notaður í samanburð.",
    en="and 1 was used in a comparison.",
)
LIM_OCR_ADMIT_MANY = define(
    "acov.lim.ocr_admit_many",
    is_="og {n} voru notaðir í samanburð.",
    en="and {n} were used in a comparison.",
)
LIM_DOCUMENTARY = define(
    "acov.lim.documentary",
    is_=(
        "{candidates} OCR-ráðgefandi tilvísanir fundust á {pages} síðum; "
        "{corroborated} passa við þekkt auðkenni í safninu og {not_present} passa "
        "ekki við innflutt auðkenni. Þær eru ráðgefandi og búa ekki til "
        "niðurstöður eða staðfesta vöntun."
    ),
    en=(
        "{candidates} advisory OCR references were found on {pages} pages; "
        "{corroborated} match known identifiers in the set and {not_present} do "
        "not match imported identifiers. They are advisory and create no results "
        "and confirm no absence."
    ),
)
LIM_DOCUMENTARY_QUALIFIED = define(
    "acov.lim.documentary_qualified",
    is_=(
        "{n} OCR-tilvísun(ir) uppfylla endurtekna athugun á að minnsta kosti "
        "tveimur ólíkum skönnuðum blaðsíðum og eru lagðar fyrir yfirferð (R-D2). "
        "Þær staðfesta hvorki villu né vantaða teikningu."
    ),
    en=(
        "{n} OCR reference(s) satisfy the repeated examination on at least two "
        "different scanned pages and are put forward for review (R-D2). They "
        "confirm neither an error nor a missing drawing."
    ),
)
LIM_NATIVE_NOT_COMPLETED = define(
    "acov.lim.native_not_completed",
    is_="V1 samanburður lauk ekki (staða: {status}).",
    en="The V1 comparison did not complete (status: {status}).",
)
LIM_NATIVE_NONE = define(
    "acov.lim.native_none",
    is_=(
        "V1 samanburður fann engan samanburðarhæfan þátt; það er ekki "
        "staðfesting á því að teikningarnar stemmi."
    ),
    en=(
        "The V1 comparison found no comparable item; that is not confirmation "
        "that the drawings agree."
    ),
)
LIM_REFUSED_ONE = define(
    "acov.lim.refused_one",
    is_="Hafnað var 1 mögulegum samanburði.",
    en="1 possible comparison was refused.",
)
LIM_REFUSED_MANY = define(
    "acov.lim.refused_many",
    is_="Hafnað var {n} mögulegum samanburðum.",
    en="{n} possible comparisons were refused.",
)
LIM_OPENING_PROPERTY = define(
    "acov.lim.opening_property",
    is_=(
        "Hurða- og gluggaeiginleikar: {checked} samanburðir á sama mæligrunni "
        "({claims} ólík tegund/eiginleiki; {consistent} samræmast, {inconsistent} "
        "víkja frá)."
    ),
    en=(
        "Door and window properties: {checked} comparisons on the same "
        "measurement basis ({claims} distinct type/property; {consistent} agree, "
        "{inconsistent} deviate)."
    ),
)
LIM_QUESTIONS_ONE = define(
    "acov.lim.questions_one",
    is_="1 opin greiningarspurning er skráð.",
    en="1 open analysis question is recorded.",
)
LIM_QUESTIONS_MANY = define(
    "acov.lim.questions_many",
    is_="{n} opnar greiningarspurningar eru skráðar.",
    en="{n} open analysis questions are recorded.",
)
LIM_VLM_USED = define(
    "acov.lim.vlm_used",
    is_=(
        "Staðbundið VLM var notað ({calls} líkanköll) en samþykkti {admitted} "
        "verkfræðileg atriði."
    ),
    en=(
        "The local VLM was used ({calls} model calls) but admitted {admitted} "
        "engineering items."
    ),
)
LIM_VLM_NOT_USED = define(
    "acov.lim.vlm_not_used",
    is_="Staðbundið VLM var ekki notað.",
    en="The local VLM was not used.",
)
LIM_GAP = define(
    "acov.lim.gap",
    is_="Verkfræðileg þekja er ekki full: {gap}.",
    en="Engineering coverage is not complete: {gap}.",
)
LIM_CLOSING_WITH_FINDINGS = define(
    "acov.lim.closing_with_findings",
    is_=(
        "Niðurstöður ná aðeins til þeirra samanburða sem voru gerðir; þær "
        "staðfesta ekki hönnunina í heild."
    ),
    en=(
        "The results cover only the comparisons that were made; they do not "
        "confirm the design as a whole."
    ),
)
LIM_CLOSING_NONE = define(
    "acov.lim.closing_none",
    is_="Fjarvera athugasemda er ekki sönnun þess að teikningasafnið sé gallalaust.",
    en="The absence of findings is not proof that the drawing set is defect-free.",
)

# --- engineering gap fragments and source freshness ------------------------
GAP_ALTERNATIVE_READ = define(
    "acov.gap.alternative_read_required",
    is_="sumar síður voru ekki lesnar úr vektorgögnum",
    en="some pages were not read from vector data",
)
GAP_OCR_ADVISORY = define(
    "acov.gap.ocr_evidence_advisory",
    is_="OCR-gögn eru ráðgefandi",
    en="OCR evidence is advisory",
)
GAP_NATIVE_FAILED = define(
    "acov.gap.native_failed",
    is_="V1 samanburður mistókst",
    en="V1 comparison failed",
)
GAP_NATIVE_STOPPED = define(
    "acov.gap.native_stopped",
    is_="V1 samanburður stöðvaðist",
    en="V1 comparison stopped",
)
GAP_NATIVE_INTERRUPTED = define(
    "acov.gap.native_interrupted",
    is_="V1 samanburður rofnaði",
    en="V1 comparison was interrupted",
)
GAP_NATIVE_PAUSED = define(
    "acov.gap.native_paused",
    is_="V1 samanburður er í bið",
    en="V1 comparison is paused",
)
GAP_NATIVE_INCOMPLETE = define(
    "acov.gap.native_incomplete",
    is_="V1 samanburður er ófullnægjandi",
    en="V1 comparison is incomplete",
)
GAP_CROSS_COMPARISON = define(
    "acov.gap.cross_comparison_limited",
    is_="fjölteikningssamanburður er takmarkaður",
    en="cross-drawing comparison is limited",
)
GAP_PROJECT_PROPERTY = define(
    "acov.gap.project_property_limited",
    is_="verkefnaskýrður eiginleikasamanburður er takmarkaður",
    en="project-explicit property comparison is limited",
)
GAP_V2_PARTIAL = define(
    "acov.gap.v2_partial_coverage",
    is_="V2 þekja er hlutlæg",
    en="V2 coverage is partial",
)
GAP_NATIVE_OTHER = define(
    "acov.gap.native_other",
    is_="V1 staða: {status}",
    en="V1 status: {status}",
)
GAP_ENGINEERING_RULES = define(
    "acov.gap.engineering_rules",
    is_="verkfræðireglur lauk ekki",
    en="engineering rules did not complete",
)
GAP_OTHER = define(
    "acov.gap.other",
    is_="{text}",
    en="{text}",
)

GAP_LABELS = {
    "alternative_read_required": GAP_ALTERNATIVE_READ,
    "ocr_evidence_advisory": GAP_OCR_ADVISORY,
    "native_failed": GAP_NATIVE_FAILED,
    "native_stopped": GAP_NATIVE_STOPPED,
    "native_interrupted": GAP_NATIVE_INTERRUPTED,
    "native_paused": GAP_NATIVE_PAUSED,
    "native_incomplete": GAP_NATIVE_INCOMPLETE,
    "cross_comparison_limited": GAP_CROSS_COMPARISON,
    "project_property_limited": GAP_PROJECT_PROPERTY,
    "v2_partial_coverage": GAP_V2_PARTIAL,
}

FRESH_STALE = define(
    "acov.fresh.stale",
    is_=(
        " Upprunateikningar hafa breyst eftir greininguna; niðurstöðurnar "
        "staðfesta ekki núverandi skrár."
    ),
    en=(
        " The source drawings have changed after the analysis; the results do "
        "not confirm the current files."
    ),
)
FRESH_LIMITED = define(
    "acov.fresh.limited",
    is_=(
        " Ekki tókst að sannreyna óbreyttar upprunateikningar; vélræn staðfesting "
        "er felld niður."
    ),
    en=(
        " It could not be verified that the source drawings are unchanged; "
        "mechanical confirmation is withdrawn."
    ),
)
