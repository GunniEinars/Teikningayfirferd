"""Chain-member contradiction (R-J7) finding text (EV-15B-1c)."""
from __future__ import annotations

from .core import define

CM_TITLE = define(
    "cm.title",
    is_="Hlutmál í víddarkeðju stemmir ekki við teiknaða lengd sína",
    en="A chain member does not match its drawn length",
)

CM_SUMMARY = define(
    "cm.summary",
    is_=(
        "Á teikningunni {label} stemmir hlutmálið {member} mm ekki við teiknaða lengd "
        "sína ({geometric} mm), en önnur hlutmál keðjunnar og heildarmálið {overall} mm "
        "stemma við teiknaða rúmfræði. Vinsamlegast staðfestið hvort hlutmálið eða "
        "teiknuð lengd er rétt."
    ),
    en=(
        "On drawing {label} the segment dimension {member} mm does not match its "
        "drawn length ({geometric} mm), while the other segments of the chain and the "
        "overall dimension {overall} mm match the drawn geometry. Please confirm "
        "whether the segment dimension or the drawn length is correct."
    ),
)

CM_DETAIL = define(
    "cm.detail",
    is_=(
        "Blað {page} (auðkenni {drawing}) ber samfellda víddarkeðju í sömu sýn, sömu "
        "stefnu ({orientation}) og sama skráða mælikvarða (1:{scale}). Keðjan er "
        "skilgreind af raunverulegum víddarlínum og endamörkum; hlutmálið sem víkur er "
        "prentað {member} mm en teiknuð lengd þess er {geometric} mm. Önnur hlutmál og "
        "heildarmálið ({overall} mm) stemma við teiknaða rúmfræði; samtala teiknaðra "
        "hlutmála er {geometric_sum} mm. Rúmfræði hlutmálsins er tekin úr {anchor}, og "
        "skilyrðin um eitt líklegt rúmfræðilegt val og stöðuga rúmfræði eru uppfyllt. "
        "Þetta er vélræn ábending um innra ósamræmi í víddarmerkingum; ekki er fullyrt "
        "hvor talan er rétt og ekki er tekið afstöðu til þess hvort hlutmálið eða "
        "heildarmálið á að breytast."
    ),
    en=(
        "Sheet {page} (identifier {drawing}) carries a consecutive dimension chain in "
        "the same view, the same direction ({orientation}) and the same recorded scale "
        "(1:{scale}). The chain is defined by real dimension lines and terminations; "
        "the deviating segment is printed {member} mm but its drawn length is "
        "{geometric} mm. The other segments and the overall dimension ({overall} mm) "
        "match the drawn geometry; the sum of the drawn segments is {geometric_sum} "
        "mm. The geometry of the segment is taken from {anchor}, and the conditions "
        "of one plausible geometric choice and stable geometry are met. This is a "
        "mechanical indication of an internal inconsistency in the dimension "
        "annotations; it is not stated which number is correct and no position is "
        "taken on whether the segment or the overall dimension should change."
    ),
)

CM_ANCHOR_ENDS = define(
    "cm.anchor.ends",
    is_="endamörk víddarlínunnar",
    en="the terminations of the dimension line",
)

CM_ANCHOR_SELECTED = define(
    "cm.anchor.selected",
    is_="valin mörk (endamörk ekki tiltæk)",
    en="selected boundaries (terminations unavailable)",
)

CM_ACTION = define(
    "cm.action",
    is_=(
        "Berðu saman hlutmálið og teiknaða lengd þess á blaðinu og staðfestu hvort "
        "hlutmálið, teiknuð lengd eða merking er rétt."
    ),
    en=(
        "Compare the segment dimension with its drawn length on the sheet and confirm "
        "whether the segment dimension, the drawn length or the notation is correct."
    ),
)

CM_UNCERTAINTY = define(
    "cm.uncertainty",
    is_=(
        "Rúmfræðin kemur úr endamörkum víddarlínunnar, ekki úr prentuðu gildi; ef "
        "endamörk vantar er valin mörk notuð og þá getur lengdin verið ónákvæm. "
        "Ábendingin segir ekki til um hvor talan er rétt og er ekki staðfest "
        "hönnunarvilla."
    ),
    en=(
        "The geometry comes from the terminations of the dimension line, not from the "
        "printed value; when terminations are missing, selected boundaries are used "
        "and the length may then be imprecise. The indication does not say which "
        "number is correct and is not a confirmed design defect."
    ),
)
