"""Consecutive dimension chain (R-J1) finding text (EV-15B-1c)."""
from __future__ import annotations

from .core import define

DC_TITLE = define(
    "dc.title",
    is_="Samfelld víddarkeðja stenst ekki samlagningu",
    en="A consecutive dimension chain does not add up",
)

# {authority} is either an empty message or the raster-authority sentence.
DC_SUMMARY = define(
    "dc.summary",
    is_=(
        "Á teikningunni {drawing} er samfelld víddarkeðja með {count} hlutmálum "
        "({segments}) samtals {total:g} mm, en samsíða heildarmál er {overall:g} mm; "
        "munur {difference:+g} mm. {authority}"
    ),
    en=(
        "On drawing {drawing} a consecutive dimension chain has {count} segments "
        "({segments}) totalling {total:g} mm, but the parallel overall dimension is "
        "{overall:g} mm; difference {difference:+g} mm. {authority}"
    ),
)

DC_DETAIL_HEAD = define(
    "dc.detail.head",
    is_=(
        "Blað {page} (auðkenni {drawing}) ber {count} studdar, samfelldar "
        "víddarmerkingar í sömu sýn, sömu stefnu ({orientation}) og sama skráða "
        "mælikvarða (1:{scale}). Keðjan er skilgreind af raunverulegum víddarlínum og "
        "endamörkum á bilinu [{chain_low:.3f}, {chain_high:.3f}] (PDF-punktar); "
        "heildarmálið liggur á samsíða víddarlínu [{overall_low:.3f}, "
        "{overall_high:.3f}]. Prentuð hlutmál: {segments}. Samtala: {total:g} mm. "
        "Prentað heildarmál: {overall:g} mm. Munur: {difference:+g} mm. Leyfður "
        "námundunarmunur vegna heiltölumillimetra: {rounding:g} mm. Keðjutengslin voru "
        "staðfest án þess að nota prentuðu gildin; aðeins eftir það var summuyfirferðin "
        "gerð."
    ),
    en=(
        "Sheet {page} (identifier {drawing}) carries {count} supported, consecutive "
        "dimension annotations in the same view, the same direction ({orientation}) "
        "and the same recorded scale (1:{scale}). The chain is defined by real "
        "dimension lines and terminations across [{chain_low:.3f}, {chain_high:.3f}] "
        "(PDF points); the overall dimension lies on a parallel dimension line "
        "[{overall_low:.3f}, {overall_high:.3f}]. Printed segments: {segments}. Sum: "
        "{total:g} mm. Printed overall: {overall:g} mm. Difference: {difference:+g} "
        "mm. Allowed rounding difference for whole millimetres: {rounding:g} mm. The "
        "chain links were established without using the printed values; only after "
        "that was the sum check made."
    ),
)

DC_DETAIL_RASTER = define(
    "dc.detail.raster",
    is_=(
        "Rastarheimildin er aðskilin frá native PDF-vektorheimild: hún krefst "
        "staðfestrar víddarlínu, tveggja raunverulegra endamarka, eins skráðs "
        "mælikvarða, skýrrar einingar og að textinn hafi verið tengdur bilinu án þess "
        "að prentað gildi stýri valinu."
    ),
    en=(
        "The raster authority is separate from the native PDF vector authority: it "
        "requires a confirmed dimension line, two real terminations, one recorded "
        "scale and a clear unit, and the text must have been linked to the span "
        "without the printed value steering the choice."
    ),
)

DC_DETAIL_TAIL = define(
    "dc.detail.tail",
    is_=(
        "Þetta er vélræn ábending um innra ósamræmi í víddarmerkingum; ekki er "
        "fullyrt að um hönnunarvillu sé að ræða og ekki er tekið afstöðu til þess "
        "hvort hlutmál eða heildarmál er rétt."
    ),
    en=(
        "This is a mechanical indication of an internal inconsistency in the "
        "dimension annotations; it is not stated that there is a design defect, and "
        "no position is taken on whether the segment or the overall dimension is "
        "correct."
    ),
)

DC_ACTION = define(
    "dc.action",
    is_=(
        "Berðu saman hlutmálin og heildarmálið á blaðinu og staðfestu hvort eitt "
        "þeirra er rangt prentað eða hvort um námundun/dráttarvenju er að ræða."
    ),
    en=(
        "Compare the segment dimensions and the overall dimension on the sheet and "
        "confirm whether one of them is printed incorrectly or whether rounding or "
        "drafting practice explains the difference."
    ),
)

DC_UNCERTAINTY = define(
    "dc.uncertainty",
    is_=(
        "Lítill munur getur stafað af námundun prentaðra millimetratölna; því er "
        "niðurstaðan ábending, ekki staðfest villa."
    ),
    en=(
        "A small difference can come from rounding the printed millimetre values; "
        "the result is therefore an indication, not a confirmed defect."
    ),
)

DC_AUTHORITY_RASTER = define(
    "dc.authority.raster",
    is_=(
        "Greiningin byggir á skönnuðu rastamynd og OCR-texta sem var sérstaklega "
        "hæfður af víddarlínum, endamörkum, skráðum mælikvarða og einingu; hún er ekki "
        "upprunaleg PDF-vektorleg heimild. "
    ),
    en=(
        "The analysis rests on a scanned raster image and OCR text that was "
        "specifically qualified by dimension lines, terminations, recorded scale and "
        "unit; it is not an original PDF vector authority."
    ),
)
