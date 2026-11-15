"""Catalogue: persisted opening-property finding text, R-J4 (EV-15B-1b).

Icelandic templates are the former f-strings of
``bim_engine/opening_property_consistency.OpeningPropertyConsistency._candidate``
byte for byte (the golden test ``tests/test_ev15b1b_finding_text.py`` proves it).
English is a presentation of the same facts: the finding is a machine indication
in one measurement basis, never a confirmed design error, and it never claims
that the two openings are the same physical instance.
"""
from __future__ import annotations

from .core import define

OP_TITLE = define(
    "op.title",
    is_="Hurða- eða gluggategund ber ekki sama eiginleika í tveimur sýnum",
    en="A door or window type does not carry the same property in two views",
)
OP_SUMMARY = define(
    "op.summary",
    is_=(
        "Tegund {mark} ({property}) er {source_value} mm á {source_drawing} en "
        "{target_value} mm á {target_drawing}; báðar mælingar eru {basis}."
    ),
    en=(
        "Type {mark} ({property}) is {source_value} mm on {source_drawing} but "
        "{target_value} mm on {target_drawing}; both measurements are {basis}."
    ),
)
OP_DETAIL = define(
    "op.detail",
    is_=(
        "Sama prentaða tegundarmerkið ({mark}) er tengt tveimur sjálfstæðum "
        "opnunarferningum með frumtexta, raunverulegri teikningsgeometríu og skýrri "
        "mælikvarða. Annars vegar {basis} {source_value} mm á {source_rel} "
        "(1:{source_scale}, mælikvarðaskekkja {source_error:.2f}%) og hins vegar "
        "{target_value} mm á {target_rel} (1:{target_scale}, mælikvarðaskekkja "
        "{target_error:.2f}%). Munur: {delta:g} mm. Sambandið byggir á prentuðu "
        "tegundarmerki og rúmfræði opnunarferningsins, ekki á því að prentuðu gildin "
        "séu jöfn. Þetta er vélræn ábending um ósamræmi í sama mæligrunni; ekki er "
        "fullyrt að um hönnunarvillu sé að ræða, hvor mælingin er rétt, að um eina "
        "líkamlega opnun sé að ræða eða að tegundin sé staðfest í byggingunni."
    ),
    en=(
        "The same printed type mark ({mark}) is linked to two independent opening "
        "rectangles by source text, actual drawing geometry and an explicit scale. "
        "On the one hand {basis} {source_value} mm on {source_rel} "
        "(1:{source_scale}, scale deviation {source_error:.2f}%) and on the other "
        "hand {target_value} mm on {target_rel} (1:{target_scale}, scale deviation "
        "{target_error:.2f}%). Difference: {delta:g} mm. The link rests on the "
        "printed type mark and the geometry of the opening rectangle, not on the "
        "printed values being equal. This is a machine indication of a discrepancy "
        "in the same measurement basis; it is not claimed that a design error "
        "exists, which measurement is correct, that a single physical opening is "
        "involved, or that the type is confirmed in the building."
    ),
)
OP_ACTION = define(
    "op.action",
    is_=(
        "Berðu saman opnunarferningana, málsetningartölurnar og mælikvarðana á "
        "báðum blöðum og staðfestu hvort sama tegundarmerki eigi við sama mæligrunn "
        "og sömu stærð."
    ),
    en=(
        "Compare the opening rectangles, the dimension numbers and the scales on "
        "both sheets and confirm whether the same type mark applies to the same "
        "measurement basis and the same size."
    ),
)
OP_UNCERTAINTY = define(
    "op.uncertainty",
    is_=(
        "Sama tegund getur verið notuð við ólíkar aðstæður; málsetningarmunur er "
        "rannsóknaratriði, ekki staðfest villa. Smíðamál og gatmál eru ekki borin "
        "saman."
    ),
    en=(
        "The same type may be used in different conditions; a dimension difference "
        "is an item to investigate, not a confirmed defect. Fabrication dimensions "
        "and hole dimensions are not compared with each other."
    ),
)
