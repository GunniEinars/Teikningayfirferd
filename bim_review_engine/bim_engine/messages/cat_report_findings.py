"""PDF finding, issue-group and package-review text in English (EV-15B-3c).

Finding blocks, evidence blocks, issue groups, the occurrence index and the
drawing-set/reference section. Claim-bearing wording is preserved: a type-level
indication stays an indication, a reference is not confirmed target evidence,
and a revision difference is not a confirmed design defect.

The Icelandic templates are copied character for character from the former
literals in ``report_pdf``. The English side of category/severity/status labels
lives in ``cat_report_presentation``.
"""
from __future__ import annotations

from .core import define

# -- comparison subject (management summary) --------------------------------
SUBJECT_DUPLICATE = define(
    "rfd.subject.duplicate",
    is_="Tvítekin innsending — sama teikning",
    en="Duplicate submission — same drawing",
)
SUBJECT_UNKNOWN = define(
    "rfd.subject.unknown", is_="óþekkt viðfang", en="unknown subject"
)

# -- issue groups -----------------------------------------------------------
ISSUE_HEADING = define("rfd.issue.heading", is_="Mál og tilvik", en="Matters and occurrences")
ISSUE_INTRO = define(
    "rfd.issue.intro",
    is_="Greiningin greinir {distinct} aðgreind yfirferðarmál sem byggja á "
        "{occurrences} skráðum tilvikum í þessu vali. Mál er endurtekið atriði "
        "sem getur átt sér mörg tilvik í mörgum skrám; tilvikin eru ekki "
        "sjálfstæð hönnunarvilla hvert um sig. Ítarleg skýrsla heldur öllum "
        "tilvikum og sönnunargögnum.",
    en="The analysis identifies {distinct} distinct review matters resting on "
       "{occurrences} recorded occurrences in this selection. A matter is a "
       "repeated item that can have many occurrences across many files; the "
       "occurrences are not each an independent design defect. The detailed "
       "report keeps every occurrence and its evidence.",
)
ISSUE_TABLE_MATTER = define("rfd.issue.table.matter", is_="Mál", en="Matter")
ISSUE_TABLE_CATEGORY = define("rfd.issue.table.category", is_="Flokkur", en="Category")
ISSUE_TABLE_TYPE = define("rfd.issue.table.type", is_="Tegund", en="Type")
ISSUE_TABLE_OCCURRENCES = define(
    "rfd.issue.table.occurrences", is_="Tilvik", en="Occurrences"
)
ISSUE_TABLE_DRAWINGS = define(
    "rfd.issue.table.drawings", is_="Teikn.", en="Drawings"
)
ISSUE_TABLE_STATUS = define("rfd.issue.table.status", is_="Staða", en="Status")
ISSUE_MORE = define(
    "rfd.issue.more",
    is_="{n} mál til viðbótar eru í ítarlegu skýrslunni; hér er aðeins samantekt.",
    en="{n} further matters are in the detailed report; this is only a summary.",
)
ISSUE_COMPILED = define(
    "rfd.issue.compiled",
    is_="{n} upprunaskrá(r) eru líklega samantekt eða endurtekin framsetning "
        "teikninga sem einnig eru til sem einstakar skrár. Þær eru ekki "
        "útilokaðar sjálfkrafa; öll tilvik þeirra eru varðveitt hér og í "
        "niðurstöðum.",
    en="{n} source file(s) are probably a compilation or repeated presentation "
       "of drawings that also exist as individual files. They are not excluded "
       "automatically; all their occurrences are preserved here and in the "
       "results.",
)
ISSUE_STALE = define(
    "rfd.issue.stale",
    is_="{n} tilvik eru úrelt og teljast ekki með í núverandi staðfestingu; "
        "þau eru varðveitt sem saga.",
    en="{n} occurrences are stale and are not counted in the current "
       "confirmation; they are preserved as history.",
)
ISSUE_MATTER_FALLBACK = define(
    "rfd.issue.matter_fallback", is_="Yfirferðaratriði", en="Review matter"
)

OCC_HEADING = define(
    "rfd.occ.heading",
    is_="Tilvikaskrá fyrir endurtekin mál ({n})",
    en="Occurrence index for repeated matters ({n})",
)
OCC_INTRO = define(
    "rfd.occ.intro",
    is_="Hvert tilvik er skráð með auðkenni, uppruna, marki, stöðu og "
        "úreltum formerkjum. Ítarleg frásögn hvers máls er sýnd einu sinni hér "
        "að framan; full sönnunargögn eru aðgengileg í yfirferðarviðmótinu. "
        "Talan er fjöldi tilvika, ekki fjöldi sjálfstæðra mála.",
    en="Every occurrence is recorded with its identifier, origin, target, "
       "status and stale marker. The detailed narrative of each matter is shown "
       "once above; the full evidence is available in the review interface. The "
       "number is the number of occurrences, not the number of independent "
       "matters.",
)
OCC_TABLE_NUMBER = define("rfd.occ.table.number", is_="#", en="#")
OCC_TABLE_MATTER = define("rfd.occ.table.matter", is_="Mál", en="Matter")
OCC_TABLE_ORIGIN = define("rfd.occ.table.origin", is_="Uppruni", en="Origin")
OCC_TABLE_TARGET = define("rfd.occ.table.target", is_="Mark", en="Target")
OCC_TABLE_STATUS = define("rfd.occ.table.status", is_="Staða", en="Status")
OCC_TABLE_STALE = define("rfd.occ.table.stale", is_="Úrelt", en="Stale")
OCC_STALE_YES = define("rfd.occ.stale_yes", is_="Já", en="Yes")
OCC_MATTER_FALLBACK = define("rfd.occ.matter_fallback", is_="Mál", en="Matter")

# -- drawing set / package review -------------------------------------------
PKG_HEADING = define(
    "rfd.pkg.heading", is_="Teikningasafn og tilvísanir", en="Drawing set and references"
)
PKG_UNAVAILABLE = define(
    "rfd.pkg.unavailable",
    is_="Teikningasafnsyfirferð liggur ekki fyrir.",
    en="Drawing-set review is not available.",
)
PKG_INTRO = define(
    "rfd.pkg.intro",
    is_="Þessi hluti sýnir prentaðar tilvísanir í teikningunum og hvort "
        "markteikning finnist í því safni sem var lagt fram. Hann fullyrðir "
        "hvorki að tilvísun sé skilyrt afhending né að hönnun sé röng. "
        "Greiningin les auðkenni og staðsetningar úr PDF-myndinni; hún býr ekki "
        "til verkfræðilegan samanburð.",
    en="This section shows the printed references in the drawings and whether "
       "the target drawing is present in the submitted set. It asserts neither "
       "that a reference is a mandatory delivery nor that a design is wrong. "
       "The analysis reads identifiers and locations from the PDF image; it "
       "does not create an engineering comparison.",
)
PKG_SUMMARY_HEADERS = (
    define("rfd.pkg.summary.item", is_="Þáttur í teikningasafni", en="Drawing-set item"),
    define("rfd.pkg.summary.count", is_="Fjöldi", en="Count"),
    define("rfd.pkg.summary.note", is_="Athugasemd", en="Note"),
)
PKG_SUMMARY_ROWS = (
    (
        define("rfd.pkg.summary.supplied", is_="Skráðar teikningar í safni", en="Recorded drawings in the set"),
        define("rfd.pkg.summary.supplied_note", is_="Grunnur yfirferðar", en="Basis of the review"),
    ),
    (
        define("rfd.pkg.summary.evaluated", is_="Metin tilvísanaskrá", en="Reference records evaluated"),
        define("rfd.pkg.summary.evaluated_note", is_="Prentuð auðkenni og sýnir", en="Printed identifiers and views"),
    ),
    (
        define("rfd.pkg.summary.groups", is_="Þarf að skoða - hópar", en="Requires review - groups"),
        define("rfd.pkg.summary.groups_note", is_="Einn hópur á hvert auðkenni/vandamál", en="One group per identifier/matter"),
    ),
    (
        define("rfd.pkg.summary.occurrences", is_="Þarf að skoða - tilvik", en="Requires review - occurrences"),
        define("rfd.pkg.summary.occurrences_note", is_="Staðsetningar í upprunateikningum", en="Locations in the source drawings"),
    ),
    (
        define("rfd.pkg.summary.not_supplied", is_="Markteikning ekki í pakka", en="Target drawing not in the package"),
        define("rfd.pkg.summary.not_supplied_note", is_="Auðkenni, ekki staðfest skilyrt skjal", en="Identifier, not a confirmed mandatory document"),
    ),
    (
        define("rfd.pkg.summary.unlisted", is_="Tilvísanir í óskráð auðkenni", en="References to unregistered identifiers"),
        define("rfd.pkg.summary.unlisted_note", is_="Staðsetningar í upprunateikningum", en="Locations in the source drawings"),
    ),
    (
        define("rfd.pkg.summary.variants", is_="Þar af auðkennisafbrigði", en="Of which identifier variants"),
        define("rfd.pkg.summary.variants_note", is_="Mögulegt sama skjal - krefst staðfestingar", en="Possibly the same document - requires confirmation"),
    ),
    (
        define("rfd.pkg.summary.ambiguous", is_="Ófullnægjandi auðkenni", en="Insufficient identifiers"),
        define("rfd.pkg.summary.ambiguous_note", is_="Ekki er valið mark án sönnunar", en="No target is chosen without evidence"),
    ),
    (
        define("rfd.pkg.summary.view_missing", is_="Marksýn fannst ekki", en="Target view not found"),
        define("rfd.pkg.summary.view_missing_note", is_="Markteikning er til; sýn óstaðfest", en="Target drawing exists; view not confirmed"),
    ),
    (
        define("rfd.pkg.summary.source_unresolved", is_="Upprunasýn óstaðfest", en="Source view not confirmed"),
        define("rfd.pkg.summary.source_unresolved_note", is_="Ekki hægt að staðsetja upprunasýn", en="The source view cannot be located"),
    ),
    (
        define("rfd.pkg.summary.accounted", is_="Samtals geymd tilvik", en="Total accounted occurrences"),
        define("rfd.pkg.summary.accounted_note", is_="Reikningsskil án taps", en="Accounting with no loss"),
    ),
)
PKG_PRINTED_RECORDS = define("rfd.pkg.printed_records", is_="Prentuð tilvísunarskrá", en="Printed reference records")
PKG_CALLOUTS = define("rfd.pkg.callouts", is_="Þar af kallmerki", en="Of which callouts")
PKG_OTHER_TEXTS = define("rfd.pkg.other_texts", is_="Aðrir prentaðir textar", en="Other printed texts")
PKG_RESOLVED = define("rfd.pkg.resolved", is_="Tilvísanir leystar í safni", en="References resolved in the set")
PKG_VIEW_LINKS = define("rfd.pkg.view_links", is_="Aðgangsheimild sýna", en="Admitted view links")
PKG_OTHER_DISCIPLINES = define("rfd.pkg.other_disciplines", is_="Aðrar faggreinar", en="Other disciplines")
PKG_OTHER_DISCIPLINES_VALUE = define(
    "rfd.pkg.other_disciplines_value",
    is_="Óstaðfestar í þessum pakka",
    en="Not confirmed in this package",
)
PKG_CATEGORY_HEADING = define("rfd.pkg.category_heading", is_="Hópar eftir tegund", en="Groups by type")
PKG_CATEGORY_TABLE = (
    define("rfd.pkg.category.table.type", is_="Tegund", en="Type"),
    define("rfd.pkg.category.table.groups", is_="Hópar", en="Groups"),
    define("rfd.pkg.category.table.occurrences", is_="Tilvik", en="Occurrences"),
    define("rfd.pkg.category.table.sources", is_="Upprunateikningar", en="Source drawings"),
    define("rfd.pkg.category.table.targets", is_="Markauðkenni", en="Target identifiers"),
)
PKG_UNKNOWN_CATEGORY = define("rfd.pkg.unknown_category", is_="Óþekktur flokkur", en="Unknown category")
PKG_NO_GROUPS = define(
    "rfd.pkg.no_groups",
    is_="Engir tilvísunarhópar þurfa skoðun í þessu safni.",
    en="No reference groups need review in this set.",
)
PKG_ALL_GROUPS_HEADING = define(
    "rfd.pkg.all_groups", is_="Allir tilvísunarhópar", en="All reference groups"
)
PKG_ALL_GROUPS_INTRO = define(
    "rfd.pkg.all_groups_intro",
    is_="Hver hópur er auðkenndur með stöðugu, útgáfubundnu lykli. Staðsetningar "
        "eru sýndar með upprunateikningu, skrá og blaðsíðu; markteikning er "
        "aðeins opnuð þegar hún er til í safninu.",
    en="Every group is identified by a stable, revision-bound key. Locations are "
       "shown with the source drawing, file and page; the target drawing is "
       "opened only when it is present in the set.",
)
PKG_UNKNOWN_GROUP = define("rfd.pkg.unknown_group", is_="Óþekktur hópur", en="Unknown group")
PKG_GROUP_TYPE = define("rfd.pkg.group.type", is_="Tegund", en="Type")
PKG_GROUP_REFERENCE = define("rfd.pkg.group.reference", is_="Auðkenni tilvísunar", en="Reference identifier")
PKG_GROUP_TARGET = define("rfd.pkg.group.target", is_="Markteikning", en="Target drawing")
PKG_GROUP_TARGET_STATUS = define("rfd.pkg.group.target_status", is_="Staða marks", en="Target status")
PKG_GROUP_OCCURRENCES = define("rfd.pkg.group.occurrences", is_="Tilvik / teikningar", en="Occurrences / drawings")
PKG_GROUP_EVIDENCE = define("rfd.pkg.group.evidence", is_="Sönnunargögn", en="Evidence")
PKG_GROUP_REVIEW = define("rfd.pkg.group.review", is_="Rýnistaða", en="Review status")
PKG_GROUP_CHECKED = define("rfd.pkg.group.checked", is_="Hvað var athugað", en="What was checked")
PKG_GROUP_WHY = define("rfd.pkg.group.why", is_="Af hverju", en="Why")
PKG_GROUP_RESOLVE = define("rfd.pkg.group.resolve", is_="Hvað þarf til", en="What is needed")
PKG_TECHNICAL_CATEGORY = define(
    "rfd.pkg.technical.category",
    is_="tæknilegt: category={value}",
    en="technical: category={value}",
)
PKG_TECHNICAL_AVAILABILITY = define(
    "rfd.pkg.technical.availability",
    is_="tæknilegt: target_availability={value}",
    en="technical: target_availability={value}",
)
PKG_TECHNICAL_EVIDENCE = define(
    "rfd.pkg.technical.evidence",
    is_="tæknilegt: evidence_state={value}",
    en="technical: evidence_state={value}",
)
PKG_TECHNICAL_REVIEW = define(
    "rfd.pkg.technical.review",
    is_="tæknilegt: review_status={value}",
    en="technical: review_status={value}",
)
PKG_OCC_TABLE = (
    define("rfd.pkg.occ.table.ref", is_="Tilv.", en="Ref."),
    define("rfd.pkg.occ.table.printed", is_="Prentað", en="Printed"),
    define("rfd.pkg.occ.table.source", is_="Upprunateikning", en="Source drawing"),
    define("rfd.pkg.occ.table.file", is_="Skrá", en="File"),
    define("rfd.pkg.occ.table.page", is_="Síða", en="Page"),
    define("rfd.pkg.occ.table.view", is_="Sýn", en="View"),
    define("rfd.pkg.occ.table.target", is_="Markteikning", en="Target drawing"),
)
PKG_SAMPLE_HEADING = define(
    "rfd.pkg.sample_heading",
    is_="Dæmi um tilvísanir sem þarfnast skoðunar",
    en="Examples of references requiring review",
)
PKG_SAMPLE_TABLE = (
    define("rfd.pkg.sample.table.type", is_="Tegund", en="Type"),
    define("rfd.pkg.sample.table.target", is_="Markteikning", en="Target drawing"),
    define("rfd.pkg.sample.table.occurrences", is_="Tilvik", en="Occurrences"),
    define("rfd.pkg.sample.table.sources", is_="Upprunateikningar", en="Source drawings"),
)
PKG_MORE_GROUPS = define(
    "rfd.pkg.more_groups",
    is_="{n} hópar til viðbótar eru í ítarlegu skýrslunni.",
    en="{n} further groups are in the detailed report.",
)
PKG_CAPTION = define(
    "rfd.pkg.caption",
    is_="Uppruni: {drawing} · blaðsíða {page} · {group}",
    en="Source: {drawing} · page {page} · {group}",
)
PKG_NO_IMAGE = define(
    "rfd.pkg.no_image",
    is_="Engin myndræn úrklippa var tiltæk fyrir þennan hluta.",
    en="No visual excerpt was available for this section.",
)

# -- finding block ----------------------------------------------------------
FIND_KIND_V1_OCR = define(
    "rfd.find.kind.v1_ocr",
    is_="Vélræn samanburður - V1 skilgreind gerð (OCR-studningur)",
    en="Mechanical comparison - V1 defined type (OCR support)",
)
FIND_KIND_V1 = define(
    "rfd.find.kind.v1",
    is_="Vélræn samanburður - V1 skilgreind gerð",
    en="Mechanical comparison - V1 defined type",
)
FIND_KIND_V2 = define(
    "rfd.find.kind.v2",
    is_="Vélræn samanburður - V2 skilgreind gerð",
    en="Mechanical comparison - V2 defined type",
)
FIND_KIND_PHASE3 = define(
    "rfd.find.kind.phase3",
    is_="Vélræn niðurstaða - Phase 3",
    en="Mechanical result - Phase 3",
)
FIND_KIND_PHASE4 = define(
    "rfd.find.kind.phase4",
    is_="Sjónræn niðurstaða - Phase 4",
    en="Visual result - Phase 4",
)
FIND_ORIGIN_MECHANICAL = define(
    "rfd.find.origin.mechanical", is_="vélræn", en="mechanical"
)
FIND_ORIGIN_AI = define(
    "rfd.find.origin.ai", is_="gervigreind", en="artificial intelligence"
)
FIND_HEADER = define(
    "rfd.find.header", is_="#{id} · {kind} · {rule}", en="#{id} · {kind} · {rule}"
)
FIND_CATEGORY_LABEL = define(
    "rfd.find.category", is_="Flokkur - {origin}", en="Category - {origin}"
)
FIND_SEVERITY_LABEL = define(
    "rfd.find.severity", is_="Alvarleiki - {origin}", en="Severity - {origin}"
)
FIND_CONFIDENCE_LABEL = define(
    "rfd.find.confidence",
    is_="Gæði sönnunargagna - {origin}",
    en="Evidence quality - {origin}",
)
FIND_STATUS_LABEL = define(
    "rfd.find.status", is_="Yfirferðarstaða - mannleg", en="Review status - human"
)
FIND_UNCERTAINTY = define(
    "rfd.find.uncertainty", is_="Óvissa: {text}", en="Uncertainty: {text}"
)
FIND_DUPLICATE_CLAIMS = define(
    "rfd.find.duplicate_claims",
    is_="Sama vélræna niðurstaða barst einnig frá V2 á sömu síðum og með "
        "sömu gildum. Hún er varðveitt í gagnasögunni en er ekki talin sem "
        "sjálfstæð villa eða tvöföld niðurstaða.",
    en="The same mechanical result was also reported by V2 on the same pages "
       "with the same values. It is preserved in the data history but is not "
       "counted as an independent defect or a duplicate finding.",
)
FIND_HUMAN_HEADING = define("rfd.find.human", is_="Mannleg yfirferð", en="Human review")
FIND_REVIEWER = define("rfd.find.reviewer", is_="Yfirferðarmaður", en="Reviewer")
FIND_REVIEW_TIME = define(
    "rfd.find.review_time", is_="Tími síðustu yfirferðar", en="Time of last review"
)
FIND_NOTE = define("rfd.find.note", is_="Skýring: {note}", en="Note: {note}")
FIND_HISTORY_HEADING = define(
    "rfd.find.history_heading", is_="Söguskrá yfirferðar", en="Review history"
)
FIND_HISTORY_UNAVAILABLE = define(
    "rfd.find.history_unavailable",
    is_="Söguskrá er ekki tiltæk í þessum (eldri) gagnagrunni.",
    en="Review history is not available in this (older) database.",
)
FIND_HISTORY_NONE = define(
    "rfd.find.history_none", is_="Engir atburðir skráðir.", en="No events recorded."
)
FIND_HISTORY_TABLE = (
    define("rfd.find.history.time", is_="Tími", en="Time"),
    define("rfd.find.history.status", is_="Ný staða", en="New status"),
    define("rfd.find.history.person", is_="Aðili", en="Person"),
    define("rfd.find.history.note", is_="Skýring", en="Note"),
)

# -- evidence ---------------------------------------------------------------
EV_HEADING = define(
    "rfd.ev.heading",
    is_="Sönnunargögn (staðsetningar og tilvísanir)",
    en="Evidence (locations and references)",
)
EV_TABLE = (
    define("rfd.ev.table.role", is_="Hlutverk", en="Role"),
    define("rfd.ev.table.kind", is_="Tegund", en="Type"),
    define("rfd.ev.table.drawing", is_="Teikning", en="Drawing"),
    define("rfd.ev.table.file", is_="Skrá", en="File"),
    define("rfd.ev.table.page", is_="Síða", en="Page"),
    define("rfd.ev.table.status", is_="Staða", en="Status"),
    define("rfd.ev.table.text", is_="Texti", en="Text"),
)
EV_NO_PDF = define(
    "rfd.ev.no_pdf", is_="{location} · ekkert PDF", en="{location} · no PDF"
)
EV_NOTE = define(
    "rfd.ev.note",
    is_="Athugið: „Tilvísun“ er auðkenning markteikningar sem vísað er til. "
        "Hún er ekki staðfest sönnunargagn á markteikningunni; PDF-ið er opnað "
        "sem samhengi og engar hnit eru fundnar upp. Ef PDF vantar er það "
        "sérstaklega tekið fram.",
    en="Note: “Reference” identifies a target drawing that is referred to. It "
       "is not confirmed evidence on the target drawing; the PDF is opened as "
       "context and no coordinates are invented. If the PDF is missing, that is "
       "stated explicitly.",
)
EV_IMAGE_CAPTION = define(
    "rfd.ev.image_caption",
    is_="{label}: {drawing} · blaðsíða {page} · {status} · skrá {file}",
    en="{label}: {drawing} · page {page} · {status} · file {file}",
)

# -- R-J7 chain member ------------------------------------------------------
CM_HEADING = define(
    "rfd.cm.heading",
    is_="Rúmfræðileg sönnun R-J7 (hlutmál í víddarkeðju)",
    en="Geometric evidence R-J7 (dimension chain member)",
)
CM_MEMBER = define("rfd.cm.member", is_="Prentað hlutmál", en="Printed member dimension")
CM_MEMBER_DRAWN = define(
    "rfd.cm.member_drawn", is_="Teiknuð lengd hlutmáls", en="Drawn length of the member"
)
CM_OVERALL = define("rfd.cm.overall", is_="Prentað heildarmál", en="Printed overall dimension")
CM_SUM = define(
    "rfd.cm.sum", is_="Samtala teiknaðra hlutmála", en="Sum of drawn member dimensions"
)
CM_MM = define("rfd.cm.mm", is_="{value} mm", en="{value} mm")
CM_NOTE = define(
    "rfd.cm.note",
    is_="Gildin koma úr skráðum greiningargögnum. Ábendingin segir ekki til um "
        "hvort hlutmálið eða teiknuð lengd er rétt og er ekki staðfest "
        "hönnunarvilla.",
    en="The values come from the recorded analysis data. The indication does not "
       "state whether the member dimension or the drawn length is correct and "
       "is not a confirmed design defect.",
)

# -- cross-view evidence ----------------------------------------------------
CV_HEADING = define(
    "rfd.cv.heading",
    is_="Samanburður milli sjónarhorna á sömu teikningu (gerðarstig)",
    en="Comparison between views on the same drawing (type level)",
)
CV_SUBJECT = define(
    "rfd.cv.subject",
    is_="Viðfang: {element} · eiginleiki: {property} · stefna: {direction}",
    en="Subject: {element} · property: {property} · direction: {direction}",
)
CV_DRAWING = define(
    "rfd.cv.drawing",
    is_="Teikning: {drawing} · blaðsíða {page}",
    en="Drawing: {drawing} · page {page}",
)
CV_FILE = define("rfd.cv.file", is_=" · skrá {path}", en=" · file {path}")
CV_SIDE_1 = define("rfd.cv.side1", is_="Sjónarhorn 1", en="View 1")
CV_SIDE_2 = define("rfd.cv.side2", is_="Sjónarhorn 2", en="View 2")
CV_SIDE_FALLBACK_1 = define("rfd.cv.side_fallback1", is_="sjónarhorn 1", en="view 1")
CV_SIDE_FALLBACK_2 = define("rfd.cv.side_fallback2", is_="sjónarhorn 2", en="view 2")
CV_SIDE_TEXT = define(
    "rfd.cv.side_text",
    is_="{label} „{heading}“: {reading}{coordinates}",
    en="{label} “{heading}”: {reading}{coordinates}",
)
CV_COORDS = define(
    "rfd.cv.coords",
    is_=" · staðsetning {x:.1f}, {y:.1f} pt",
    en=" · location {x:.1f}, {y:.1f} pt",
)
CV_CHAIN = define("rfd.cv.chain", is_=" · keðja {chain}", en=" · chain {chain}")
CV_CONSISTENT = define(
    "rfd.cv.consistent",
    is_="Samræmi sjónarhorna og keðja var staðfest í vistuðum samanburði.",
    en="The agreement of views and chains was confirmed in the stored comparison.",
)
CV_WARNING = define(
    "rfd.cv.warning",
    is_="VIÐVÖRUN: uppruni sjónarhorna/keðja í þessari niðurstöðu er ekki "
        "staðfestur; berið gildin saman við teikninguna.",
    en="WARNING: the origin of the views/chains in this finding is not "
       "confirmed; compare the values with the drawing.",
)
CV_NOTE = define(
    "rfd.cv.note",
    is_=" Þetta er aðeins vísbending á gerðarstigi sem krefst mannlegrar "
        "yfirferðar; það staðfestir ekki hönnunarvillu.",
    en=" This is only a type-level indication requiring human review; it does "
       "not confirm a design defect.",
)
CV_PROPERTY = {
    "cross_section_width": define("rfd.cv.property.width", is_="breidd", en="width"),
    "cross_section_depth": define("rfd.cv.property.depth", is_="dýpt", en="depth"),
    "cross_section_area": define("rfd.cv.property.area", is_="flatarmál", en="area"),
}

# -- cross-revision evidence ------------------------------------------------
RP_HEADING = define(
    "rfd.rp.heading",
    is_="Breyting milli teikningaútgáfa (gerðarstig)",
    en="Change between drawing revisions (type level)",
)
RP_BASE = define("rfd.rp.base", is_="Grunnteikning: {base}", en="Base drawing: {base}")
RP_IDENTITY = define(
    "rfd.rp.identity",
    is_="Prentað auðkenni í titilblokk: útgáfa 1 {left} · útgáfa 2 {right} · "
        "samþykki {a}/{b} · {note}.",
    en="Printed identifier in the title block: revision 1 {left} · revision 2 "
       "{right} · agreement {a}/{b} · {note}.",
)
RP_IDENTITY_OK = define(
    "rfd.rp.identity_ok",
    is_="engin tvíræðni í vistuðum auðkennisgögnum",
    en="no ambiguity in the stored identity data",
)
RP_IDENTITY_AMBIGUOUS = define(
    "rfd.rp.identity_ambiguous",
    is_="tvíræðni eða ófullnægjandi auðkennisgögn",
    en="ambiguity or insufficient identity data",
)
RP_SIDE_1 = define("rfd.rp.side1", is_="Útgáfa 1", en="Revision 1")
RP_SIDE_2 = define("rfd.rp.side2", is_="Útgáfa 2", en="Revision 2")
RP_SIDE_TEXT = define(
    "rfd.rp.side_text",
    is_="{label} {revision}: {reading} · blaðsíða {page}",
    en="{label} {revision}: {reading} · page {page}",
)
RP_DELTA = define(
    "rfd.rp.delta",
    is_="Mismunur að stærð: {n} {unit} (formerki er ekki túlkað sem tímaröð).",
    en="Difference in magnitude: {n} {unit} (the sign is not interpreted as a "
       "time order).",
)
RP_ORDER_UNKNOWN = define(
    "rfd.rp.order_unknown",
    is_="Röð útgáfa er ekki staðfest af heimildum; hvorki er fullyrt að önnur "
        "útgáfan sé nýrri né að breytingin sé leiðrétting.",
    en="The revision order is not confirmed by the sources; it is not asserted "
       "that either revision is newer or that the change is a correction.",
)
RP_ORDER_KNOWN = define(
    "rfd.rp.order_known",
    is_="Röð útgáfa er studd af skráðum heimildum.",
    en="The revision order is supported by recorded sources.",
)
RP_ATTR_CONSISTENT = define(
    "rfd.rp.attr_consistent",
    is_="Staðsetning gilda og útgáfuauðkenna var staðfest í vistuðum samanburði.",
    en="The location of values and revision identifiers was confirmed in the "
       "stored comparison.",
)
RP_ATTR_WARNING = define(
    "rfd.rp.attr_warning",
    is_="VIÐVÖRUN: uppruni útgáfu, gildis eða keðju í þessari niðurstöðu er "
        "ekki staðfestur; berið gildin beint saman við teikningarnar.",
    en="WARNING: the origin of the revision, value or chain in this finding is "
       "not confirmed; compare the values directly with the drawings.",
)
RP_NOTE = define(
    "rfd.rp.note",
    is_=" Þetta er breyting milli útgáfa, ekki staðfest hönnunarvilla, og "
        "krefst mannlegrar verkfræðilegrar yfirferðar.",
    en=" This is a change between revisions, not a confirmed design defect, and "
       "requires human engineering review.",
)
