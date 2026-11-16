"""Catalogue: native dimension comparison finding text (EV-15B-0, pattern slice).

Icelandic templates are the former f-strings of
``native_dimension_comparison._enrich_candidate`` byte for byte (the golden test
``tests/test_ev15b0_native_comparison_text.py`` proves it). English is a
presentation of the same facts: never stronger, weaker or more certain.
"""
from __future__ import annotations

from .core import define

# --- uncertainty -----------------------------------------------------------
UNC_OCR = define(
    "nc.unc.ocr",
    is_=(
        "Annar samanburðarhliðanna er tala sem staðbundið OCR las; hún var studd "
        "óháðri frumtextarúmfræði, endum málsetningarlína, mælikvarða og skýrri "
        "einingu, en OCR-lesningin sjálf er vélræn og krefst yfirferðar."
    ),
    en=(
        "One of the compared sides is a number read by local OCR; it was supported by "
        "independent source-text geometry, the ends of the dimension lines, the scale "
        "and an explicit unit, but the OCR reading itself is machine-derived and "
        "requires review."
    ),
)
UNC_TAIL = define(
    "nc.unc.tail",
    is_=(
        "Samanburðurinn er á skilgreindri gerð, ekki einstakri einingu; hann "
        "staðfestir ekki hönnunarvillu og er aðeins vísbending sem þarf "
        "verkfræðilega yfirferð."
    ),
    en=(
        "The comparison is of a defined type, not of an individual element; it does "
        "not confirm a design error and is only an indication that needs engineering "
        "review."
    ),
)
UNC_ANNOTATION = define(
    "nc.unc.annotation",
    is_=(
        "Annar eða báðir hlutar koma úr almennri málsetningarskráningu sem var tengd "
        "prentuðu gerðarmerki með rúmfræði málsetningarlínunnar; tengingin er "
        "ályktun, ekki staðfest eign tengingar, og verður að vera yfirfarin af "
        "verkfræðingi."
    ),
    en=(
        "One or both parts come from general dimension recording that was linked to a "
        "printed type mark using the geometry of the dimension line; the link is an "
        "inference, not a confirmed property of the connection, and must be reviewed "
        "by an engineer."
    ),
)
UNC_CROSS_VIEW = define(
    "nc.unc.cross_view",
    is_=(
        "Samanburðurinn er innan sömu teikningar milli tveggja sjónarhorna sem voru "
        "hvort um sig staðfest með prentuðu fyrirsögn, skýrum mælikvarða og lokuðum "
        "ramma; hann er samt sem áður aðeins vísbending um gerðarstig og staðfestir "
        "ekki hönnunarvillu."
    ),
    en=(
        "The comparison is within the same drawing between two views, each of which "
        "was established by a printed heading, an explicit scale and a closed frame; "
        "it is nevertheless only a type-level indication and does not confirm a "
        "design error."
    ),
)

# --- shared fragments --------------------------------------------------------
TAIL_TYPE_LEVEL = define(
    "nc.tail.type_level",
    is_="Þetta er gerðarstigssamanburður, ekki staðfesting á einstakri steypu eða súlu.",
    en=(
        "This is a type-level comparison, not confirmation of an individual cast "
        "element or column."
    ),
)
DELTA_NOT_COMPUTED = define(
    "nc.delta.not_computed",
    is_="Munur að stærð er ekki reiknaður í þessari niðurstöðu.",
    en="The difference in size is not calculated in this result.",
)
OCR_CROSS_VIEW = define(
    "nc.ocr.cross_view",
    is_=(
        "Annar eða báðir hlutar byggja á staðbundinni OCR-greiningu sem hefur verið "
        "studd af óháðum native rúmfræðigögnum; OCR-confidence eitt sér veitir ekki "
        "aðgang."
    ),
    en=(
        "One or both parts are based on local OCR analysis that has been supported by "
        "independent native geometry data; OCR confidence alone does not grant "
        "access."
    ),
)

# --- titles -------------------------------------------------------------------
TITLE_PREFIX = define(
    "nc.title.prefix",
    is_="Mögulegt ósamræmi í málsetningu",
    en="Possible inconsistency in dimension",
)
TITLE_PREFIX_PROP = define(
    "nc.title.prefix_prop",
    is_="Mögulegt ósamræmi í málsetningu ({label})",
    en="Possible inconsistency in dimension ({label})",
)
TITLE_BETWEEN_DRAWINGS = define(
    "nc.title.between_drawings",
    is_="{prefix} milli teikninga (gerðarstig)",
    en="{prefix} between drawings (type level)",
)
TITLE_BETWEEN_DRAWINGS_OCR = define(
    "nc.title.between_drawings_ocr",
    is_="{prefix} milli teikninga (gerðarstig, OCR-studningur)",
    en="{prefix} between drawings (type level, OCR support)",
)
TITLE_BETWEEN_DRAWINGS_MARK = define(
    "nc.title.between_drawings_mark",
    is_="{prefix} milli teikninga (gerðarstig, prentað gerðarmerki)",
    en="{prefix} between drawings (type level, printed type mark)",
)
SUMMARY_ANNOTATION_TAIL = define(
    "nc.summary.annotation_tail",
    is_=(
        "Tengt prentuðu gerðarmerki með rúmfræðilegri nálægð við málsetningarlínuna; "
        "tengingin er vísbending og krefst yfirferðar."
    ),
    en=(
        "Linked to a printed type mark by geometric proximity to the dimension line; "
        "the link is an indication and requires review."
    ),
)

# --- cross revision -------------------------------------------------------------
REV_TITLE = define(
    "nc.rev.title",
    is_="Breyting á málsetningu milli teikningaútgáfa — gerðarstig",
    en="Change in dimensioning between drawing revisions — type level",
)
REV_TITLE_PROP = define(
    "nc.rev.title_prop",
    is_="Breyting á málsetningu milli teikningaútgáfa ({label}) — gerðarstig",
    en="Change in dimensioning between drawing revisions ({label}) — type level",
)
REV_SUMMARY = define(
    "nc.rev.summary",
    is_=(
        "Breyting á málsetningu milli teikningaútgáfa: {element} ({label}) er "
        "{source_reading} í útgáfu {source_revision} en {target_reading} í útgáfu "
        "{target_revision} af sama grunnteikningi ({base}). Þetta er breyting milli "
        "útgáfa, ekki staðfest hönnunarvilla, og krefst mannlegrar yfirferðar."
    ),
    en=(
        "Change in dimensioning between drawing revisions: {element} ({label}) is "
        "{source_reading} in revision {source_revision} but {target_reading} in "
        "revision {target_revision} of the same base drawing ({base}). This is a "
        "change between revisions, not a confirmed design error, and requires human "
        "review."
    ),
)
REV_FOUND = define(
    "nc.rev.found",
    is_=(
        "Hvað fannst: málsetning {element} ({label}) er {source_reading} í útgáfu "
        "{source_revision} en {target_reading} í útgáfu {target_revision}."
    ),
    en=(
        "What was found: dimension {element} ({label}) is {source_reading} in "
        "revision {source_revision} but {target_reading} in revision "
        "{target_revision}."
    ),
)
REV_DELTA = define(
    "nc.rev.delta",
    is_=(
        "Munur að stærð: {delta:g} {unit}. Formerkið er reikningslegt og segir ekki "
        "til um röð útgáfa."
    ),
    en=(
        "Difference in size: {delta:g} {unit}. The sign is arithmetic and says "
        "nothing about the order of revisions."
    ),
)
REV_BASE = define(
    "nc.rev.base",
    is_=(
        "Grunnteikning: {base}. Báðar hliðar bera sama prentaða teikningarnúmer; "
        "útgáfuauðkennin eru skýr og aðgreind."
    ),
    en=(
        "Base drawing: {base}. Both sides carry the same printed drawing number; the "
        "revision identifiers are clear and distinct."
    ),
)
REV_WHERE = define(
    "nc.rev.where",
    is_=(
        "Hvar upplýsingarnar eru staðsettar: útgáfa {source_revision}, "
        "{source_location}; útgáfa {target_revision}, {target_location}."
    ),
    en=(
        "Where the information is located: revision {source_revision}, "
        "{source_location}; revision {target_revision}, {target_location}."
    ),
)
REV_ORDER = define(
    "nc.rev.order",
    is_=(
        "Röð útgáfa er ekki staðfest af heimildum; hvorki er fullyrt að önnur "
        "útgáfan sé nýrri né að breytingin sé leiðrétting."
    ),
    en=(
        "The order of the revisions is not established by the sources; it is not "
        "claimed that either revision is newer or that the change is a correction."
    ),
)
REV_SOURCE = define(
    "nc.rev.source",
    is_=(
        "Heimild: deterministic samanburður á frumtexta og skráðri S-keðju beggja "
        "útgáfa; bæði gildin eru native og engin gervigreindar- eða OCR-lesning er "
        "notuð í þessari niðurstöðu."
    ),
    en=(
        "Source: deterministic comparison of the source text and the recorded "
        "S-chain of both revisions; both values are native and no AI or OCR reading "
        "is used in this result."
    ),
)
REV_NOTE = define(
    "nc.rev.note",
    is_=(
        "Breyting milli útgáfa getur verið viljandi hönnunarbreyting eða óviljandi "
        "misræmi; þetta er ekki hönnunarvilla."
    ),
    en=(
        "A change between revisions may be an intentional design change or an "
        "unintended discrepancy; this is not a design error."
    ),
)
REV_ACTION = define(
    "nc.rev.action",
    is_=(
        "Opnaðu báðar útgáfurnar, staðfestu að S-merkingin vísi til sömu skilgreindu "
        "gerðar og berðu málsetninguna saman við breytingaskrá, hönnunargögn og "
        "aðrar viðeigandi teikningar. Ákvarðaðu hvort breytingin er viljandi "
        "hönnunarbreyting eða óviljandi misræmi."
    ),
    en=(
        "Open both revisions, confirm that the S marking refers to the same defined "
        "type, and compare the dimension with the change log, design documents and "
        "other relevant drawings. Determine whether the change is an intentional "
        "design change or an unintended discrepancy."
    ),
)
REV_UNCERTAINTY = define(
    "nc.rev.uncertainty",
    is_=(
        "Greind breyting milli tveggja skýrt aðgreindra útgáfa er vélræn niðurstaða "
        "úr native málsetningargögnum; hún staðfestir ekki hönnunarvillu og segir "
        "ekki til um hvor útgáfan er nýrri eða rétt. Samanburðurinn er á skilgreindri "
        "gerð, ekki einstakri einingu, og krefst mannlegrar verkfræðilegrar "
        "yfirferðar."
    ),
    en=(
        "A change detected between two clearly distinct revisions is a machine "
        "result from native dimension data; it does not confirm a design error and "
        "does not say which revision is newer or correct. The comparison is of a "
        "defined type, not of an individual element, and requires human engineering "
        "review."
    ),
)
REV_LOC_COORDS = define(
    "nc.rev.loc.coords",
    is_=", staðsetning {x:.1f}, {y:.1f} pt",
    en=", position {x:.1f}, {y:.1f} pt",
)
REV_LOC_CHAIN = define("nc.rev.loc.chain", is_=", keðja {chain}", en=", chain {chain}")

# --- cross view ---------------------------------------------------------------
CV_TITLE = define(
    "nc.cv.title",
    is_="{prefix} milli sjónarhorna á sömu teikningu (gerðarstig)",
    en="{prefix} between views on the same drawing (type level)",
)
CV_TITLE_OCR = define(
    "nc.cv.title_ocr",
    is_="{prefix} milli sjónarhorna á sömu teikningu (gerðarstig, OCR-studningur)",
    en="{prefix} between views on the same drawing (type level, OCR support)",
)
CV_SUMMARY = define(
    "nc.cv.summary",
    is_=(
        "Mögulegt ósamræmi í {label} fyrir {element} milli sjónarhorna "
        "„{source_heading}“ og „{target_heading}“ á sömu teikningu: {source_value} "
        "{unit} á móti {target_value} {unit}."
    ),
    en=(
        "Possible inconsistency in {label} for {element} between views "
        "“{source_heading}” and “{target_heading}” on the same drawing: "
        "{source_value} {unit} versus {target_value} {unit}."
    ),
)
CV_DETAIL = define(
    "nc.cv.detail",
    is_=(
        "Í sjónarhorninu „{source_heading}“ á sömu teikningu var {element} {label} "
        "mæld {source_value} {unit}. Í sjónarhorninu „{target_heading}“ var sama "
        "skýra S-merkingin mæld {target_value} {unit}. Bæði sjónarhornin eru "
        "afmörkuð með lokuðum ramma, prentaðri fyrirsögn og sama skýra mælikvarða; "
        "sömu einingar og sama málsetningargrunnur gilda."
    ),
    en=(
        "In the view “{source_heading}” on the same drawing, {element} {label} was "
        "measured as {source_value} {unit}. In the view “{target_heading}”, the same "
        "explicit S marking was measured as {target_value} {unit}. Both views are "
        "delimited by a closed frame, a printed heading and the same explicit scale; "
        "the same units and the same dimensioning basis apply."
    ),
)
CV_ACTION = define(
    "nc.cv.action",
    is_=(
        "Opnaðu teikninguna, staðfestu að sjónarhornin tvö séu óháð og að S-merkingin "
        "vísi til sömu skilgreindu gerðar. Berðu síðan málsetninguna saman við "
        "hönnunargögn og aðrar viðeigandi teikningar."
    ),
    en=(
        "Open the drawing, confirm that the two views are independent and that the S "
        "marking refers to the same defined type. Then compare the dimension with the "
        "design documents and other relevant drawings."
    ),
)

# --- duplicate submission -------------------------------------------------------
DS_TITLE = define(
    "nc.ds.title",
    is_="Mögulegur munur milli tvítekinna innsendinga ({label}) — gerðarstig",
    en="Possible difference between duplicate submissions ({label}) — type level",
)
DS_DELTA = define(
    "nc.ds.delta",
    is_="Munur að stærð: {delta:g} {unit}.",
    en="Difference in size: {delta:g} {unit}.",
)
DS_JACCARD = define(
    "nc.ds.jaccard",
    is_="Blaðbyggingarlíking: {jaccard:.4f} (viðmið {floor:.2f}).",
    en="Page-structure similarity: {jaccard:.4f} (threshold {floor:.2f}).",
)
DS_JACCARD_MISSING = define(
    "nc.ds.jaccard_missing",
    is_="Blaðbyggingarlíking er ekki skráð.",
    en="Page-structure similarity is not recorded.",
)
DS_SUMMARY = define(
    "nc.ds.summary",
    is_=(
        "Mögulegur munur milli tvítekinna innsendinga sömu teikningar: sama "
        "málsetningin við sama rúmfræðilega stað er {source_value} {unit} í "
        "{source_label} en {target_value} {unit} í {target_label}. Þetta er ekki "
        "staðfest hönnunarvilla."
    ),
    en=(
        "Possible difference between duplicate submissions of the same drawing: the "
        "same dimension at the same geometric location is {source_value} {unit} in "
        "{source_label} but {target_value} {unit} in {target_label}. This is not a "
        "confirmed design error."
    ),
)
DS_FOUND = define(
    "nc.ds.found",
    is_=(
        "Hvað fannst: málsetning ({label}) við rúmfræðilega staðsetningu {element} "
        "er {source_value} {unit} í annarri innsendingunni og {target_value} {unit} "
        "í hinni. {delta_text}"
    ),
    en=(
        "What was found: dimension ({label}) at geometric location {element} is "
        "{source_value} {unit} in one submission and {target_value} {unit} in the "
        "other. {delta_text}"
    ),
)
DS_DOCUMENTS = define(
    "nc.ds.documents",
    is_=(
        "Hvaða skjöl eiga í hlut: {source_label} og {target_label}. Bæði eru frá "
        "sama verkefni, bera sama prentaða teikningaheiti og sama mælikvarða, en "
        "hafa ólíka innsendingardagsetningu og ólíka upprunaskrá. Annað eða bæði "
        "skjölin bera ekki auðkenni prentaðs teikninganúmers; þessi samsvörun er "
        "því skráð sem tvítekin innsending, ekki sem staðfest teikninganúmer."
    ),
    en=(
        "Documents involved: {source_label} and {target_label}. Both are from the "
        "same project, carry the same printed drawing title and the same scale, but "
        "have different submission dates and different source files. One or both "
        "documents do not carry a printed drawing-number identifier; this match is "
        "therefore recorded as a duplicate submission, not as a confirmed drawing "
        "number."
    ),
)
DS_BASIS = define(
    "nc.ds.basis",
    is_=(
        "Samsvörunin byggir á native verkfræðigögnum: sama verkefni, sama "
        "teikningaheiti, sami mælikvarði, ólíkar innsendingar og nákvæmlega sama "
        "málsetningarlína og sama afmörkun á báðum blaðsíðum. Prentaða tölugildið "
        "var ekki notað til að velja parið; það er aðeins borið saman eftir að "
        "samsvörunin er staðfest."
    ),
    en=(
        "The match is based on native engineering data: the same project, the same "
        "drawing title, the same scale, different submissions, and exactly the same "
        "dimension line and the same extent on both pages. The printed numeric value "
        "was not used to select the pair; it is only compared after the match is "
        "established."
    ),
)
DS_SCOPE = define(
    "nc.ds.scope",
    is_=(
        "Þetta er gerðarstigssamanburður á tveimur innsendingum sama teikningshluta, "
        "ekki staðfesting á einstakri byggingareiningu. Þetta er ekki staðfest "
        "hönnunarvilla og segir ekki til um hvor innsendingin er rétt."
    ),
    en=(
        "This is a type-level comparison of two submissions of the same drawing part, "
        "not confirmation of an individual building element. This is not a confirmed "
        "design error and does not say which submission is correct."
    ),
)
DS_ACTION = define(
    "nc.ds.action",
    is_=(
        "Opnaðu báðar innsendingarnar, staðfestu að um sama teikningshluta sé að "
        "ræða og ákvarðaðu hvor innsendingin er gild eða hvort málsetningin á að "
        "vera sú sama. Ekki líta á muninn sem staðfesta hönnunarvillu fyrr en hann "
        "hefur verið yfirfarinn."
    ),
    en=(
        "Open both submissions, confirm that they concern the same drawing part, and "
        "determine which submission is valid or whether the dimension should be the "
        "same. Do not treat the difference as a confirmed design error until it has "
        "been reviewed."
    ),
)
DS_UNCERTAINTY = define(
    "nc.ds.uncertainty",
    is_=(
        "Samsvörunin er vélræn niðurstaða úr native teikningagögnum tveggja ólíkra "
        "upprunaskráa. Hún staðfestir ekki hönnunarvillu, segir ekki til um hvort "
        "innsendingin er nýrri eða rétt og krefst mannlegrar verkfræðilegrar "
        "yfirferðar."
    ),
    en=(
        "The match is a machine result from native drawing data of two different "
        "source files. It does not confirm a design error, does not say which "
        "submission is newer or correct, and requires human engineering review."
    ),
)
DS_LABEL = define(
    "nc.ds.label",
    is_="{file_name} ({page}{date_text})",
    en="{file_name} ({page}{date_text})",
)
DS_LABEL_DATE = define(
    "nc.ds.label_date",
    is_=", innsending {date}",
    en=", submission {date}",
)

# --- stored type-level scope note (comparison_json, EV-15B-1c) -----------------
SCOPE_NOTE_CROSS_DRAWING = define(
    "nc.scope_note.cross_drawing",
    is_=(
        "Samanburður á skilgreindri gerð (t.d. S2) milli teikninga, ekki einstakri "
        "steypu, súlu eða öðrum líkamlegum eintaki."
    ),
    en=(
        "A comparison of a defined type (for example S2) between drawings, not of an "
        "individual concrete pour, column or other physical instance."
    ),
)
SCOPE_NOTE_CROSS_VIEW = define(
    "nc.scope_note.cross_view",
    is_=(
        "Samanburður á skilgreindri gerð (t.d. S2) milli tveggja sjónarhorna á sömu "
        "teikningu, ekki einstakri steypu, súlu eða öðrum líkamlegum eintaki."
    ),
    en=(
        "A comparison of a defined type (for example S2) between two views on the same "
        "drawing, not of an individual concrete pour, column or other physical "
        "instance."
    ),
)
SCOPE_NOTE_CROSS_REVISION = define(
    "nc.scope_note.cross_revision",
    is_=(
        "Samanburður á skilgreindri gerð (t.d. S2) milli tveggja skýrt aðgreindra "
        "útgáfa sömu grunnteikningar, ekki einstakri steypu, súlu eða öðrum líkamlegum "
        "eintaki. Breyting milli útgáfa getur verið viljandi hönnunarbreyting."
    ),
    en=(
        "A comparison of a defined type (for example S2) between two clearly distinct "
        "revisions of the same base drawing, not of an individual concrete pour, "
        "column or other physical instance. A change between revisions can be an "
        "intentional design change."
    ),
)
