"""Opening-schedule (R-J3) finding text (EV-15B-1c)."""
from __future__ import annotations

from .core import define

OS_TITLE = define(
    "os.title",
    is_="Opnunartákn vísar í tegund sem hurða- og gluggateikning skilgreinir ekki",
    en="An opening mark refers to a type the door and window drawing does not define",
)

OS_SUMMARY = define(
    "os.summary",
    is_=(
        "Á blaðinu {page} er opnunartáknið {mark} notað, en hurða- og "
        "gluggateikningin {schedule} skilgreinir það ekki."
    ),
    en=(
        "On sheet {page} the opening mark {mark} is used, but the door and window "
        "drawing {schedule} does not define it."
    ),
)

OS_DETAIL = define(
    "os.detail",
    is_=(
        "Merkið {mark} ({family}) er prentað á arkitektúrteikningu í teikningaseríunni "
        "{series}. Sérstök hurða- og gluggateikning ({schedule}) skráir þær "
        "opnunartegundir sem verkefnið notar; merkið fannst ekki meðal þeirra. "
        "Samsvörunin byggir á prentuðu merki og teikningsnúmeri, ekki á jöfnum mældum "
        "gildum. Þetta er ábending um að merkið eða skráningu þess vanti; ekki er "
        "fullyrt að um hönnunarvillu sé að ræða, að merkið hafi aðra merkingu á þessari "
        "teikningu eða að um eina líkamlega hurð eða glugga sé að ræða."
    ),
    en=(
        "The mark {mark} ({family}) is printed on an architectural drawing in drawing "
        "series {series}. A dedicated door and window drawing ({schedule}) records the "
        "opening types the project uses; the mark was not found among them. The match "
        "rests on the printed mark and the drawing number, not on equal measured "
        "values. This is an indication that the mark or its registration is missing; "
        "it is not stated that there is a design defect, that the mark has another "
        "meaning on this drawing, or that a single physical door or window is involved."
    ),
)

OS_ACTION = define(
    "os.action",
    is_=(
        "Berðu saman merkið á teikningunni og skráningu þess í hurða- og "
        "gluggateikningunni og staðfestu hvort merkið eða skráningin vantar."
    ),
    en=(
        "Compare the mark on the drawing with its registration in the door and window "
        "drawing and confirm whether the mark or the registration is missing."
    ),
)

OS_UNCERTAINTY = define(
    "os.uncertainty",
    is_=(
        "Merkið er túlkað sem opnunartegund út frá skráningarsíðunni. Ef merkið hefur "
        "aðra merkingu á þessari teikningu á athugunin ekki við."
    ),
    en=(
        "The mark is interpreted as an opening type from the schedule page. If the "
        "mark has another meaning on this drawing, the observation does not apply."
    ),
)
