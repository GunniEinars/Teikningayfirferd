"""PDF management report and report chrome in English (EV-15B-3d).

The management report is the document handed to management. Its sentences are
claim-bearing: the comparison summary, the coverage limits, the package-review
non-assertion, the "zero suggestions is not a clean review" line and the final
limitations paragraph must keep exactly the strength of the Icelandic. The
Icelandic templates are copied character for character from the former literals
in ``report_pdf`` (the management body, the input-accountability section and the
report headers/footers); Icelandic output stays byte-identical.

Icelandic labels that the detailed body already owns (project fields, the
coverage blocks, the type-level and distinct-subject notes, the disclaimer and
the stale warning) are reused from ``cat_report_body`` rather than duplicated.
"""
from __future__ import annotations

from .core import define


# -- report chrome (cover-adjacent header/footer) ---------------------------
META_REPORT_NO = define("rpm.meta.report_no", is_="Skýrsla nr.", en="Report no.")
META_PROJECT_NO = define("rpm.meta.project_no", is_="Verkefni nr.", en="Project no.")
META_DATE = define("rpm.meta.date", is_="Dagsetning", en="Date")
VERKIS_FOOTER_RIGHT = define(
    "rpm.footer.verkis_right",
    is_="{number} · Útgáfa {revision} · {date}",
    en="{number} · Revision {revision} · {date}",
)
BANNER = define(
    "rpm.footer.banner",
    is_="{title} · {name} · Verknr. {number}",
    en="{title} · {name} · Project no. {number}",
)
FOOTER_LEFT = define(
    "rpm.footer.left",
    is_="Greining: {run} · Útgáfa {revision}",
    en="Analysis: {run} · Revision {revision}",
)
PAGE_MARKER = define(
    "rpm.footer.page_marker", is_="Bls. {page} af {total}", en="Page {page} of {total}"
)
DEFAULT_TITLE = define(
    "rpm.footer.default_title", is_="Yfirferðarskýrsla", en="Review report"
)

# -- file-level warnings and failure reasons --------------------------------
WARN_STALE = define(
    "rpm.warn.stale",
    is_=(
        "Upprunateikningar hafa breyst eða horfið; niðurstöður eru sögulegar "
        "og ekki staðfestar fyrir núverandi skrár."
    ),
    en=(
        "The source drawings have changed or disappeared; the results are "
        "historical and not confirmed for the current files."
    ),
)
WARN_VERIFICATION_LIMITED = define(
    "rpm.warn.verification_limited",
    is_=(
        "Ekki tókst að sannreyna upprunateikningar (t.d. upprunamappa er ekki "
        "aðgengileg). Núverandi vélræn staðfesting er felld niður; þetta er "
        "ekki fullyrðing um að skrárnar hafi breyst."
    ),
    en=(
        "The source drawings could not be verified (for example the source "
        "folder is unavailable). The current machine confirmation is withheld; "
        "this is not an assertion that the files have changed."
    ),
)
DRAWING_SET_FAILED = define(
    "rpm.drawing_set.failed",
    is_=(
        "Teikningasafnsyfirferð tókst ekki úr þeim gögnum sem eru "
        "vistuð í þessum gagnagrunni ({exc_class}: {exc})."
    ),
    en=(
        "The drawing-set review could not be completed from the data stored "
        "in this database ({exc_class}: {exc})."
    ),
)

# -- management: overview table ---------------------------------------------
HEADING_OVERVIEW = define(
    "rpm.heading.overview", is_="Yfirlit greiningar", en="Analysis overview"
)
TH_ITEM = define("rpm.th.item", is_="Þáttur", en="Item")
TH_RESULT = define("rpm.th.result", is_="Niðurstaða", en="Result")
ROW_DRAWINGS_LABEL = define(
    "rpm.row.drawings_label", is_="Teikningar", en="Drawings"
)
ROW_DRAWINGS = define(
    "rpm.row.drawings",
    is_="{files} PDF · {pages} blaðsíður",
    en="{files} PDF · {pages} pages",
)
ROW_RUN = define("rpm.row.run", is_="Greiningarauðkenni", en="Analysis ID")
ROW_DATE = define("rpm.row.date", is_="Greiningardagur", en="Analysis date")
ROW_MODE = define("rpm.row.mode", is_="Greiningarhamur", en="Analysis mode")
ROW_EXECUTION = define(
    "rpm.row.execution", is_="Framkvæmdarstaða", en="Execution status"
)

# -- management: V2 execution line ------------------------------------------
V2_STATE_COMPLETED = define("rpm.v2.state.completed", is_="lokið", en="completed")
V2_STATE_FAILED = define("rpm.v2.state.failed", is_="mistókst", en="failed")
V2_STATE_INTERRUPTED = define(
    "rpm.v2.state.interrupted", is_="rofnaði", en="interrupted"
)
V2_STATE_STOPPED = define("rpm.v2.state.stopped", is_="stöðvað", en="stopped")
V2_STATE_PAUSED = define("rpm.v2.state.paused", is_="í bið", en="paused")
V2_STATE_PAUSE_REQUESTED = define(
    "rpm.v2.state.pause_requested", is_="bið yfirvofandi", en="pause pending"
)
V2_STATE_RUNNING = define("rpm.v2.state.running", is_="í vinnslu", en="running")
V2_STATE_INSUFFICIENT = define(
    "rpm.v2.state.insufficient", is_="ófullnægjandi gögn", en="insufficient data"
)
V2_STATE_UNKNOWN = define("rpm.v2.state.unknown", is_="óþekkt", en="unknown")
V2_STATE_RAW = define("rpm.v2.state.raw", is_="{value}", en="{value}")
V2_STATE_COMPLETED_UNRESOLVED = define(
    "rpm.v2.state.completed_unresolved",
    is_="tölvuvinnslu lokið með óleystum atriðum",
    en="processing complete with unresolved items",
)
V2_REASON = define("rpm.v2.reason", is_=". Ástæða: {reason}", en=". Reason: {reason}")
V2_LINE = define(
    "rpm.v2.line",
    is_=(
        "V2 verkfræðileg keyrsla: {label}{reason}. Opin skilyrðisatriði: "
        "{mandatory}; virk verk: {running}; biðverk: {pending}; "
        "mistókst: {failed}. Tölvuvinnsluþrep er ekki sama og staðfest "
        "verkfræðileg þekja."
    ),
    en=(
        "V2 engineering run: {label}{reason}. Open mandatory items: "
        "{mandatory}; active tasks: {running}; pending tasks: {pending}; "
        "failed: {failed}. Computer processing is not the same as confirmed "
        "engineering coverage."
    ),
)

# -- management: coverage summary -------------------------------------------
COV_PARAGRAPH = define(
    "rpm.cov.paragraph",
    is_=(
        "Lesþekja: {text}. Innbyggður native-texti: {native} síður; aðra lestur "
        "þurftu {alt} síður. Auðkenning: {resolved} leyst, {ambiguous} tvíræð, "
        "{unresolved} óleyst. Staðbundin OCR: {ocr_required} síður þurftu OCR og "
        "{ocr_completed} luku OCR með nothæfum texta. Víddarákvarðanir: {total} "
        "skráðar; {supported} studdar, {ambiguous_ann} tvíræðar, {observed} "
        "áhorfsgögn, {refused} hafnaðar og {partial} að hluta. Rúmfræðileg "
        "viðföng stigs D eða hærra: {geometry} á {geometry_pages} síðum; "
        "merkingarleg viðföng stigs E: {semantic}. Þar af grid-ásviðföng: "
        "{grid}; samanburðir úr þeim eru ekki skráðir þar sem milli-síðna "
        "grid-auðkenning er ekki staðfest. {subject_note} Núll tillögur er ekki "
        "hrein verkfræðileg yfirferð. Mæligögn úr staðbundnu OCR: {ocr_total} "
        "skráð, þar af {ocr_current} með gildandi inntökuskilyrði og {ocr_stale} "
        "úrelt. {ocr_geo} gildra gagna eru studd af staðbundinni rúmfræði og "
        "mælikvarða. {ocr_admitted} gildra gagna voru einnig studd skýrri einingu "
        "og skráðri gerðartengingu og gengu í deterministic V1 samanburð sem "
        "ráðgefandi vísbending. OCR-gildi eru ráðgefandi þar til sjálfstæð "
        "rúmfræði staðfestir þau; þau eru ekki staðfestir gallar. {ocr_stale2} "
        "úrelt OCR-gögn eru ekki talin með í gildum verkfræðigögnum og bíða "
        "endurvakningar; þau gengu ekki í gildan núverandi samanburð."
    ),
    en=(
        "Reading coverage: {text}. Built-in native text: {native} pages; "
        "{alt} pages needed another reading. Identity: {resolved} resolved, "
        "{ambiguous} ambiguous, {unresolved} unresolved. Local OCR: "
        "{ocr_required} pages needed OCR and {ocr_completed} completed OCR with "
        "usable text. Dimension readings: {total} recorded; {supported} "
        "supported, {ambiguous_ann} ambiguous, {observed} observations, "
        "{refused} refused and {partial} partial. Geometric subjects at stage D "
        "or higher: {geometry} on {geometry_pages} pages; semantic subjects at "
        "stage E: {semantic}. Of these, grid-axis subjects: {grid}; comparisons "
        "from them are not recorded because cross-page grid identity is not "
        "confirmed. {subject_note} Zero suggestions is not a clean engineering "
        "review. Measurement data from local OCR: {ocr_total} recorded, of "
        "which {ocr_current} carry current admission conditions and {ocr_stale} "
        "are stale. {ocr_geo} valid readings are supported by local geometry and "
        "scale. {ocr_admitted} valid readings were also supported by an explicit "
        "unit and a recorded type link and entered deterministic V1 comparison "
        "as an advisory indication. OCR values are advisory until independent "
        "geometry confirms them; they are not confirmed defects. {ocr_stale2} "
        "stale OCR readings are not counted in the valid engineering data and "
        "await revival; they entered no valid current comparison."
    ),
)

# -- management: comparison results -----------------------------------------
HEADING_COMPARISON_RESULTS = define(
    "rpm.heading.comparison_results",
    is_="Niðurstöður verkfræðilegs samanburðar",
    en="Results of the engineering comparison",
)
CMP_INTRO = define(
    "rpm.cmp.intro",
    is_=(
        "Greiningin framkvæmdi {n} núverandi samanburði á {subjects} ólíkum "
        "verkfræðilegum viðföngum. Þar af lauk {equal} samanburði með "
        "samsvarandi skráðum gildum og {different} sýndi mögulegan mun sem "
        "krefst yfirferðar verkfræðings."
    ),
    en=(
        "The analysis performed {n} current comparisons on {subjects} distinct "
        "engineering subjects. Of these, {equal} completed with corresponding "
        "recorded values and {different} showed a possible difference that "
        "requires engineering review."
    ),
)
CMP_REVISION_NOTE = define(
    "rpm.cmp.revision_note",
    is_=(
        " {n} samanburður var flokkaður sem breyting milli skýrt aðgreindra "
        "teikningaútgáfa, ekki sem mögulegur galli; hann krefst samt mannlegrar "
        "yfirferðar."
    ),
    en=(
        " {n} comparison was classified as a change between clearly separated "
        "drawing revisions, not as a possible defect; it still requires human "
        "review."
    ),
)
CMP_STALE_NOTE = define(
    "rpm.cmp.stale_note",
    is_=(
        " {n} eldri samanburður er varðveittur sem saga og er ekki talinn með "
        "í núverandi tölum."
    ),
    en=(
        " {n} older comparison is preserved as history and is not counted in "
        "the current totals."
    ),
)
CMP_TAIL = define(
    "rpm.cmp.tail",
    is_=(
        " Niðurstaðan er samanburður á skráðum gögnum, ekki staðfesting á hönnun; "
        "fjöldi samanburða er ekki fjöldi staðfestra galla."
    ),
    en=(
        " The result is a comparison of recorded data, not a confirmation of the "
        "design; the number of comparisons is not the number of confirmed defects."
    ),
)
CMP_DISTINCT = define(
    "rpm.cmp.distinct",
    is_=(
        "{rows} samanburðarfærslur byggja á {claims} ólíkum gildisviðföngum. Sama "
        "gerð, eiginleiki, stefna og gildi geta endurtekið sig milli blaða og "
        "telst þá ekki sjálfstæð verkfræðileg niðurstaða; færslurnar eru "
        "varðveittar sem aðskilin sönnunargögn."
    ),
    en=(
        "{rows} comparison records rest on {claims} distinct value subjects. The "
        "same type, property, direction and value can repeat across sheets and is "
        "then not an independent engineering result; the records are preserved as "
        "separate evidence."
    ),
)
CMP_OTHER = define(
    "rpm.cmp.other",
    is_=(
        "{n} samanburðir eru ekki í flokki samsvarandi eða mögulegs munar; þeir "
        "eru óleystir, ófullnægjandi eða ekki sambærilegir og eru ekki jákvæð "
        "staðfesting."
    ),
    en=(
        "{n} comparisons are not in the corresponding or possible-difference "
        "class; they are unresolved, incomplete or not comparable and are not a "
        "positive confirmation."
    ),
)
CMP_NONE_EQUAL = define(
    "rpm.cmp.none_equal",
    is_=(
        "Enginn núverandi samanburður leiddi til samsvarandi skráðra gilda; "
        "skýrslan staðfestir ekki samræmi í núverandi gögnum."
    ),
    en=(
        "No current comparison resulted in corresponding recorded values; the "
        "report does not confirm agreement in the current data."
    ),
)
CMP_NONE_STALE = define(
    "rpm.cmp.none_stale",
    is_=(
        "Enginn núverandi samanburður er til; {n} eldri samanburður er aðeins "
        "varðveitt saga og staðfestir ekkert í núverandi gögnum."
    ),
    en=(
        "No current comparison exists; {n} older comparison is only preserved "
        "history and confirms nothing in the current data."
    ),
)
CMP_NONE = define(
    "rpm.cmp.none",
    is_=(
        "Enginn samanburður var framkvæmdur; skýrslan staðfestir ekkert samræmi "
        "skráðra gilda."
    ),
    en=(
        "No comparison was performed; the report confirms no agreement of "
        "recorded values."
    ),
)
HUMAN_REVIEW_STATEMENT = define(
    "rpm.cmp.human_review_statement",
    is_=(
        "Niðurstaðan staðfestir samræmi tilgreindra skráðra gilda milli "
        "heimilda, en ekki réttmæti hönnunarinnar í heild."
    ),
    en=(
        "The result confirms agreement of the specified recorded values between "
        "sources, but not the validity of the design as a whole."
    ),
)

# -- management: grid and project-property sentences ------------------------
GRID_VALUE_INDEPENDENT = define(
    "rpm.grid.value_independent",
    is_=(
        "{admitted} hnitnetsbil voru borin saman innan {systems} gildisfrjálsra "
        "hnitnetssamsvarana milli blaða. Samsvörunin byggðist á óháðum "
        "hnitnetssönnunargögnum en ekki á því að mældu gildin væru jöfn. "
    ),
    en=(
        "{admitted} grid intervals were compared within {systems} "
        "value-independent grid correspondences between sheets. The "
        "correspondence rested on independent grid evidence, not on the measured "
        "values being equal. "
    ),
)
GRID_PLAIN = define(
    "rpm.grid.plain",
    is_=(
        "{admitted} hnitnetsbil voru borin saman innan {systems} staðfestra "
        "hnitnetssamsvarana milli blaða. "
    ),
    en=(
        "{admitted} grid intervals were compared within {systems} confirmed grid "
        "correspondences between sheets. "
    ),
)
GRID_DIFFERENT = define(
    "rpm.grid.different",
    is_=(
        "{n} þeirra sýndu frábrugðið skráð gildi og eru rannsóknarathuganir, ekki "
        "staðfestir gallar. "
    ),
    en=(
        "{n} of them showed a different recorded value and are investigative "
        "observations, not confirmed defects. "
    ),
)
GRID_TAIL = define(
    "rpm.grid.tail",
    is_=(
        "Þetta er tegundarlegt samræmi í staðfestu hnitneti, ekki staðfest "
        "líkamleg hnitlína og ekki verkfræðilegt samþykki."
    ),
    en=(
        "This is type-level agreement within a confirmed grid, not a confirmed "
        "physical grid line and not an engineering approval."
    ),
)
PP_BASE = define(
    "rpm.pp.base",
    is_=(
        "{admitted} skýrðir eiginleikar voru bornir saman innan skýrts "
        "verkefnisviðs (hæðarmerki og steypuhulu-fyrirmæli). Samsvörunin byggist "
        "á prentuðu eiginleikamerki og sama verkefnisviði, en ekki á því að "
        "gildin séu jöfn. "
    ),
    en=(
        "{admitted} explicit properties were compared within an explicit project "
        "scope (level marks and concrete-cover instructions). The correspondence "
        "rests on the printed property mark and the same project scope, not on "
        "the values being equal. "
    ),
)
PP_DIFFERENT = define(
    "rpm.pp.different",
    is_=(
        "{n} þeirra sýndu frábrugðið skráð gildi og eru rannsóknarathuganir, ekki "
        "staðfestir gallar. "
    ),
    en=(
        "{n} of them showed a different recorded value and are investigative "
        "observations, not confirmed defects. "
    ),
)
PP_IDENTITY = define(
    "rpm.pp.identity",
    is_=(
        "{n} blað/plötur bera annað prentað verkefnisnúmer en meirihluti "
        "raðarinnar og voru ekki blönduð í samanburðinn; þau krefjast skjallegrar "
        "staðfestingar. "
    ),
    en=(
        "{n} sheet(s)/panel(s) carry a different printed project number than the "
        "majority of the series and were not mixed into the comparison; they "
        "require documentary confirmation. "
    ),
)
PP_TAIL = define(
    "rpm.pp.tail",
    is_=(
        "Þetta er tegundarlegt verkefnissamræmi, ekki staðfest líkamleg eining "
        "og ekki verkfræðilegt samþykki."
    ),
    en=(
        "This is type-level project agreement, not a confirmed physical element "
        "and not an engineering approval."
    ),
)

# -- management: package and findings ---------------------------------------
PKG_SENTENCE = define(
    "rpm.pkg.sentence",
    is_=(
        "Í teikningasafninu voru metin {records} tilvísanatilvik og myndaðir "
        "{groups} hópar sem þarfnast skoðunar ({needing} tilvik). {targets} "
        "markauðkenni fundust ekki í pakkanum og bera {locations} tilvísanir í "
        "{sources} upprunateikningum; það er pakkaathugun, ekki staðfesting á að "
        "skjali vanti."
    ),
    en=(
        "In the drawing set, {records} reference occurrences were assessed and "
        "{groups} groups requiring inspection were formed ({needing} "
        "occurrences). {targets} target identifiers were not found in the "
        "package and carry {locations} references in {sources} source drawings; "
        "that is a package check, not a confirmation that a document is missing."
    ),
)
FINDINGS_HEAD_SINGLE = define(
    "rpm.findings.head_single", is_="{n} niðurstaða er", en="{n} finding is"
)
FINDINGS_HEAD_PLURAL = define(
    "rpm.findings.head_plural", is_="{n} niðurstöður eru", en="{n} findings are"
)
FINDINGS_MIDDLE = define(
    "rpm.findings.middle", is_=" í þessari skýrslu: ", en=" in this report: "
)
FINDINGS_OPEN_SINGLE = define(
    "rpm.findings.open_single",
    is_="{n} bíður mannlegrar yfirferðar, ",
    en="{n} awaits human review, ",
)
FINDINGS_OPEN_PLURAL = define(
    "rpm.findings.open_plural",
    is_="{n} bíða mannlegrar yfirferðar, ",
    en="{n} await human review, ",
)
FINDINGS_CONFIRMED_SINGLE = define(
    "rpm.findings.confirmed_single",
    is_="{n} er staðfest af manni, ",
    en="{n} is confirmed by a person, ",
)
FINDINGS_CONFIRMED_PLURAL = define(
    "rpm.findings.confirmed_plural",
    is_="{n} eru staðfestar af manni, ",
    en="{n} are confirmed by a person, ",
)
FINDINGS_REJECTED_SINGLE = define(
    "rpm.findings.rejected_single",
    is_="{n} hafnað eða leyst og ",
    en="{n} rejected or resolved and ",
)
FINDINGS_REJECTED_PLURAL = define(
    "rpm.findings.rejected_plural",
    is_="{n} hafnað eða leystar og ",
    en="{n} rejected or resolved and ",
)
FINDINGS_STALE_SINGLE = define(
    "rpm.findings.stale_single", is_="{n} úreltur.", en="{n} stale."
)
FINDINGS_STALE_PLURAL = define(
    "rpm.findings.stale_plural", is_="{n} úreltar.", en="{n} stale."
)

# -- management: tables ------------------------------------------------------
HEADING_BY_SUBJECT = define(
    "rpm.heading.by_subject",
    is_="Samanburðir eftir viðfangi",
    en="Comparisons by subject",
)
TH_SUBJECT = define("rpm.th.subject", is_="Viðfang", en="Subject")
TH_COMPARISONS = define("rpm.th.comparisons", is_="Samanburðir", en="Comparisons")
TH_PAIRS = define("rpm.th.pairs", is_="Pör", en="Pairs")
TH_EQUAL = define("rpm.th.equal", is_="Gildi samsvara", en="Values correspond")
TH_DIFFERENT = define("rpm.th.different", is_="Mögulegur munur", en="Possible difference")
TH_NOT_COMPARABLE = define(
    "rpm.th.not_comparable", is_="Ekki sambærilegt", en="Not comparable"
)
TH_UNRESOLVED = define(
    "rpm.th.unresolved", is_="Óleyst/vantar gögn", en="Unresolved/missing data"
)
SUBJECT_OTHER = define(
    "rpm.subject.other",
    is_=(
        "{n} samanburðir hafa óskilgreinda stöðu og eru taldir með óleystum eða "
        "ófullnægjandi samanburði; þeir eru ekki jákvæð staðfesting."
    ),
    en=(
        "{n} comparisons have an undefined status and are counted as unresolved "
        "or incomplete comparisons; they are not a positive confirmation."
    ),
)
SUBJECT_MORE = define(
    "rpm.subject.more",
    is_="{n} viðföng til viðbótar eru í ítarlegu skýrslunni.",
    en="{n} additional subjects are in the detailed report.",
)
HEADING_QUESTIONS = define(
    "rpm.heading.questions",
    is_="Fyrirspurnir sem þarfnast skoðunar",
    en="Questions requiring inspection",
)
TH_CATEGORY = define("rpm.th.category", is_="Flokkur", en="Category")
TH_FINDINGS = define("rpm.th.findings", is_="Niðurstöður", en="Findings")
TH_UNREVIEWED = define("rpm.th.unreviewed", is_="Óyfirfarnar", en="Unreviewed")
TH_INVESTIGATION = define(
    "rpm.th.investigation", is_="Til rannsóknar", en="For investigation"
)
TH_EXAMPLE = define("rpm.th.example", is_="Dæmi", en="Example")

# -- management: advisory sections ------------------------------------------
HEADING_CHAIN = define(
    "rpm.heading.chain",
    is_="Hlutmál í víddarkeðju (R-J7)",
    en="Member dimensions in a dimension chain (R-J7)",
)
CHAIN_NOTE = define(
    "rpm.chain.note",
    is_=(
        "Athugunin nær aðeins til víddarmerkja sem mynda samfellda keðju "
        "með samsíða heildarmáli; hlutmál utan slíkrar keðju eru ekki "
        "metin. Ábending er vélræn og er ekki staðfest hönnunarvilla."
    ),
    en=(
        "The check covers only dimension marks that form a continuous chain "
        "with a parallel overall dimension; member dimensions outside such a "
        "chain are not assessed. The indication is mechanical and is not a "
        "confirmed design defect."
    ),
)
CHAIN_MORE = define(
    "rpm.chain.more",
    is_="{n} frekari R-J7 ábendingar eru í ítarlegu skýrslunni.",
    en="{n} further R-J7 indications are in the detailed report.",
)
HEADING_CROSS_VIEW = define(
    "rpm.heading.cross_view",
    is_="Sömu teikning — mismunandi sjónarhorn",
    en="Same drawing — different views",
)
CROSS_VIEW_NOTE = define(
    "rpm.cross_view.note",
    is_=(
        "Eftirfarandi niðurstöður bera saman sama skýra S-merki í tveimur "
        "aðskildum sjónarhornum á sömu teikningu. Þær eru vísbendingar á "
        "gerðarstigi, ekki staðfesting á einstakri steypu eða súlu."
    ),
    en=(
        "The following findings compare the same explicit S-mark in two separate "
        "views of the same drawing. They are type-level indications, not a "
        "confirmation about an individual concrete element or column."
    ),
)
CROSS_VIEW_MORE = define(
    "rpm.cross_view.more",
    is_="{n} frekari samanburður milli sjónarhorna er í ítarlegu skýrslunni.",
    en="{n} further cross-view comparison is in the detailed report.",
)
HEADING_PACKAGE = define(
    "rpm.heading.package",
    is_="Teikningasafn og pakkaþekja",
    en="Drawing set and package coverage",
)
TH_TYPE = define("rpm.th.type", is_="Tegund", en="Type")
TH_GROUPS = define("rpm.th.groups", is_="Hópar", en="Groups")
TH_OCCURRENCES = define("rpm.th.occurrences", is_="Tilvik", en="Occurrences")
TH_SOURCE_DRAWINGS = define(
    "rpm.th.source_drawings", is_="Upprunateikningar", en="Source drawings"
)
UNKNOWN_CATEGORY = define(
    "rpm.package.unknown_category", is_="Óþekktur flokkur", en="Unknown category"
)
HEADING_EXAMPLES = define(
    "rpm.heading.examples",
    is_="Dæmi með upprunasönnunargögnum",
    en="Examples with source evidence",
)
SIDE_SOURCE = define("rpm.side.source", is_="Uppruni", en="Source")
SIDE_TARGET = define("rpm.side.target", is_="Viðmið", en="Target")
SIDE_REFERENCE = define("rpm.side.reference", is_="Tilvísun", en="Reference")
CAPTION_SIDE = define(
    "rpm.caption.side",
    is_="{label}: {side} · blaðsíða {page}",
    en="{label}: {side} · page {page}",
)
CAPTION_REFERENCE = define(
    "rpm.caption.reference",
    is_="Tilvísun: {identifier} · blaðsíða {page}",
    en="Reference: {identifier} · page {page}",
)
HEADING_LIMITATIONS = define(
    "rpm.heading.limitations",
    is_="Það sem greiningin gat ekki staðfest",
    en="What the analysis could not confirm",
)
LIMITATIONS_FOOTER = define(
    "rpm.limitations.footer",
    is_=(
        "Verkfræðingur verður að yfirfara hverja niðurstöðu sem er merkt "
        "óyfirfarin, opin eða til rannsóknar. Skýrslan er vinnugagn, ekki "
        "samþykki, vottun eða hönnunaryfirlýsing."
    ),
    en=(
        "An engineer must review every finding marked unreviewed, open or for "
        "investigation. The report is a working document, not an approval, "
        "certification or design declaration."
    ),
)

# -- input accountability ----------------------------------------------------
ACC_HEADING = define("rpm.acc.heading", is_="Inntök og ábyrgð", en="Inputs and accountability")
ACC_INTRO = define(
    "rpm.acc.intro",
    is_=(
        "Talning hér aðskilur valin inntök, skráðar síður og einstakar "
        "sönnunarsíður. Endurtekið efni getur búið til fleiri inntök en eina "
        "einstaka sönnunarsíðu; það er ekki villa í talningunni."
    ),
    en=(
        "The counting here separates selected inputs, registered pages and "
        "individual evidence pages. Repeated material can produce more inputs "
        "than one individual evidence page; that is not an error in the count."
    ),
)
ACC_TH_ITEM = define("rpm.acc.th.item", is_="Þáttur", en="Item")
ACC_TH_COUNT = define("rpm.acc.th.count", is_="Fjöldi", en="Count")
ACC_SELECTED = define("rpm.acc.selected", is_="Valin inntök", en="Selected inputs")
ACC_PDF = define("rpm.acc.pdf", is_="PDF-inntök", en="PDF inputs")
ACC_UNSUPPORTED = define(
    "rpm.acc.unsupported", is_="Óstudd inntök", en="Unsupported inputs"
)
ACC_PROCESSED = define(
    "rpm.acc.processed", is_="Fullunnin inntök", en="Fully processed inputs"
)
ACC_FAILED = define(
    "rpm.acc.failed", is_="Inntök sem mistókust", en="Inputs that failed"
)
ACC_CORRUPT = define(
    "rpm.acc.corrupt",
    is_="Gölluð, ólæsileg eða dulrituð",
    en="Corrupt, unreadable or redacted",
)
ACC_PENDING = define(
    "rpm.acc.pending", is_="Í bið eða frestað", en="Pending or deferred"
)
ACC_DISCOVERED = define(
    "rpm.acc.discovered",
    is_="Fundnar PDF-síður (tilvik)",
    en="PDF pages discovered (occurrences)",
)
ACC_REGISTERED = define(
    "rpm.acc.registered",
    is_="Skráðar síður (tilvik)",
    en="Registered pages (occurrences)",
)
ACC_UNIQUE = define(
    "rpm.acc.unique", is_="Einstakar sönnunarsíður", en="Unique evidence pages"
)
ACC_REUSED = define(
    "rpm.acc.reused",
    is_="Endurnýtt sönnun (síðutilvik)",
    en="Reused evidence (page occurrences)",
)
ACC_DUPLICATE = define(
    "rpm.acc.duplicate",
    is_="Endurtekið efni (inntök)",
    en="Duplicate content (inputs)",
)
ACC_LIMITED = define(
    "rpm.acc.limited",
    is_="Einstakar takmarkaðar síður",
    en="Unique limited pages",
)
ACC_LIMITATION_EVENTS = define(
    "rpm.acc.limitation_events", is_="Takmörkunartilvik", en="Limitation events"
)
ACC_RUNNABLE = define(
    "rpm.acc.runnable",
    is_="Verk í bið sem má keyra",
    en="Pending work that can run",
)
ACC_ACTIVE = define("rpm.acc.active", is_="Verk í vinnslu", en="Work in progress")
ACC_TERMINAL = define(
    "rpm.acc.terminal",
    is_="Verk sem mistókust (endanlegt)",
    en="Work that failed (final)",
)
ACC_UNCERTAIN = define(
    "rpm.acc.uncertain",
    is_="Óviss utanaðkomandi beiðni",
    en="Uncertain external request",
)
ACC_MANDATORY = define(
    "rpm.acc.mandatory", is_="Opin skilyrðisatriði", en="Open mandatory items"
)
ACC_ADVISORY = define(
    "rpm.acc.advisory", is_="Opin ráðgefandi atriði", en="Open advisory items"
)
ACC_EXCEPTIONS = define(
    "rpm.acc.exceptions",
    is_="Frávik og skýringar ({n})",
    en="Deviations and explanations ({n})",
)
ACC_TH_FILE = define("rpm.acc.th.file", is_="Skrá", en="File")
ACC_TH_STATUS = define("rpm.acc.th.status", is_="Staða", en="Status")
ACC_TH_DISPOSITION = define("rpm.acc.th.disposition", is_="Vinnsla", en="Disposition")
ACC_TH_PAGES = define("rpm.acc.th.pages", is_="Síður", en="Pages")
ACC_TH_REASON = define("rpm.acc.th.reason", is_="Ástæða", en="Reason")
ACC_MORE = define(
    "rpm.acc.more",
    is_=(
        "{n} frekari frávik eru ekki listuð hér; "
        "heildarfjöldinn er í töflunni hér að ofan."
    ),
    en=(
        "{n} further deviations are not listed here; "
        "the total is in the table above."
    ),
)
