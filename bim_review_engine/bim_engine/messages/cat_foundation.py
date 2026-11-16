"""Foundation pad type-vs-plan (R-J2) finding text (EV-15B-1c)."""
from __future__ import annotations

from .core import define

FP_TITLE = define(
    "fp.title",
    is_="Undirstaða á grunnmynd passar ekki við gerðarteikningu",
    en="A foundation on the plan does not match the type drawing",
)

FP_SUMMARY = define(
    "fp.summary",
    is_=(
        "Á blaðinu {occurrence_page} er undirstaða {mark} teiknuð "
        "{occurrence_width:.0f} × {occurrence_height:.0f} mm, en gerðarteikningin "
        "{type_page} skilgreinir {type_width:.0f} × {type_height:.0f} mm."
    ),
    en=(
        "On sheet {occurrence_page} foundation {mark} is drawn "
        "{occurrence_width:.0f} × {occurrence_height:.0f} mm, but the type drawing "
        "{type_page} defines {type_width:.0f} × {type_height:.0f} mm."
    ),
)

FP_DETAIL = define(
    "fp.detail",
    is_=(
        "Gerð {mark} er skilgreind í sérstakri gerðarsýn „{heading}“ á blaðinu "
        "{type_page} (auðkenni {type_id}) á mælikvarða 1:{type_scale}. Lokað þversnið "
        "{type_width:.0f} × {type_height:.0f} mm er stutt af skráðum víddum á báðum "
        "ásum. Á blaðinu {occurrence_page} (auðkenni {occurrence_id}) er sama merki "
        "({mark}) næst lokuðu þversniði sem mælist {occurrence_width:.0f} × "
        "{occurrence_height:.0f} mm á mælikvarða 1:{occurrence_scale}. Munur: "
        "{difference_width:+.0f} × {difference_height:+.0f} mm; leyfður námunarmunur "
        "{tolerance:.0f} mm. Pörunin byggir á prentuðu gerðarmerki og rúmfræði, ekki á "
        "því að prentuðu mæligildin séu jöfn. Þetta er vélræn ábending um "
        "stærðarósamræmi milli gerðar og grunnmyndar; ekki er fullyrt að um "
        "hönnunarvillu sé að ræða, hvor stærðin er rétt, eða að um sama líkamlega "
        "undirstöðu sé að ræða."
    ),
    en=(
        "Type {mark} is defined in a dedicated type view “{heading}” on sheet "
        "{type_page} (identifier {type_id}) at scale 1:{type_scale}. The closed cross "
        "section {type_width:.0f} × {type_height:.0f} mm is supported by recorded "
        "dimensions on both axes. On sheet {occurrence_page} (identifier "
        "{occurrence_id}) the same mark ({mark}) is next to a closed cross section "
        "that measures {occurrence_width:.0f} × {occurrence_height:.0f} mm at scale "
        "1:{occurrence_scale}. Difference: {difference_width:+.0f} × "
        "{difference_height:+.0f} mm; allowed tolerance {tolerance:.0f} mm. The "
        "pairing rests on the printed type mark and geometry, not on equal printed "
        "measurements. This is a mechanical indication of a size inconsistency "
        "between the type and the plan; it is not stated that there is a design "
        "defect, which size is correct, or that a single physical foundation is "
        "involved."
    ),
)

FP_ACTION = define(
    "fp.action",
    is_=(
        "Berðu saman stærð undirstöðunnar á grunnmyndinni og gerðarteikninguna og "
        "staðfestu hvort merkið, stærðin eða gerðin er rétt."
    ),
    en=(
        "Compare the size of the foundation on the plan with the type drawing and "
        "confirm whether the mark, the size or the type is correct."
    ),
)

FP_UNCERTAINTY = define(
    "fp.uncertainty",
    is_=(
        "Sama gerð getur verið notuð við ólíkar aðstæður; stærðarósamræmi er "
        "rannsóknaratriði, ekki staðfest villa."
    ),
    en=(
        "The same type can be used in different conditions; a size inconsistency is "
        "an item for investigation, not a confirmed defect."
    ),
)
