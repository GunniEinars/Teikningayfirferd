"""Catalogue: persisted finding text of R-I1 duplicate dimension (EV-15B-1a).

Icelandic is the former f-string of ``bim_review_engine/duplicate_dimension.py``
byte for byte. English keeps the advisory wording: a machine indication of an
internal inconsistency, never a confirmed design error, and it never says which
value is right.
"""
from __future__ import annotations

from .core import define

DD_TITLE = define(
    "dd.title",
    is_="Sama mælda bil er víddarmerkt með ólíkum gildum",
    en="The same measured extent is dimensioned with different values",
)
DD_SUMMARY = define(
    "dd.summary",
    is_=(
        "Á teikningunni {drawing} er sama mælda bilið ({orientation}) "
        "víddarmerkt með {values} ólíkum gildum: {value_list}."
    ),
    en=(
        "On the drawing {drawing} the same measured extent ({orientation}) is "
        "dimensioned with {values} different values: {value_list}."
    ),
)
DD_DETAIL = define(
    "dd.detail",
    is_=(
        "Blað {page} (auðkenni {drawing}) ber {readings} studdar "
        "víddarmerkingar yfir sama lokaða rúmfræðilega viðfang í sömu sýn, sömu "
        "stefnu og sama skráða mælikvarða (1:{scale}). Viðfang: [{footprint}] "
        "(PDF-punktar). Prentuð gildi: {value_list}."
    ),
    en=(
        "Sheet {page} (identity {drawing}) carries {readings} supported "
        "dimension annotations over the same closed geometric extent in the "
        "same view, the same direction and the same recorded scale (1:{scale}). "
        "Extent: [{footprint}] (PDF points). Printed values: {value_list}."
    ),
)
DD_CONSISTENT = define(
    "dd.consistent",
    is_="Gildið/gildin sem stenst skráðan mælikvarða: {values}.",
    en="The value(s) that agree(s) with the recorded scale: {values}.",
)
DD_NONE_CONSISTENT = define(
    "dd.none_consistent",
    is_="Ekkert þeirra stenst skráðan mælikvarða sjálfstætt.",
    en="None of them agrees with the recorded scale independently.",
)
DD_TAIL = define(
    "dd.tail",
    is_=(
        "Þetta er vélræn ábending um innra ósamræmi í víddarmerkingum; hvort "
        "gildið er rétt eða hvort merkingarnar eiga við ólíka eiginleika krefst "
        "yfirferðar verkfræðings. Ekki er fullyrt að um hönnunarvillu sé að ræða."
    ),
    en=(
        "This is a machine indication of an internal inconsistency in the "
        "dimension annotations; whether the value is correct, or whether the "
        "annotations concern different properties, requires an engineer's "
        "review. It is not claimed that a design error exists."
    ),
)
DD_ACTION = define(
    "dd.action",
    is_=(
        "Berðu saman víddarmerkingarnar á blaðinu og staðfestu hvort sama lengd "
        "er málsett tvisvar með misvísandi gildi og hvor merkingin eigi við."
    ),
    en=(
        "Compare the dimension annotations on the sheet and confirm whether the "
        "same length is dimensioned twice with conflicting values and which "
        "annotation applies."
    ),
)
DD_UNCERTAINTY = define(
    "dd.uncertainty",
    is_=(
        "Sama rúmfræðilega bil getur í undantekningartilvikum tengjast tveimur "
        "ólíkum eiginleikum; því er niðurstaðan ábending, ekki staðfest villa."
    ),
    en=(
        "The same geometric extent may in exceptional cases be linked to two "
        "different properties; the result is therefore an indication, not a "
        "confirmed error."
    ),
)
