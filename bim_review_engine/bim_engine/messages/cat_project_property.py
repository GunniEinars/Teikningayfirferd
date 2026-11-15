"""Catalogue: persisted project-property finding text (EV-15B-1b).

Icelandic templates are the former f-strings of
``bim_engine/project_property_consistency.py`` byte for byte (the golden test
``tests/test_ev15b1b_finding_text.py`` proves it). English is a presentation of
the same facts: a value difference is an advisory inquiry, never a confirmed
defect, and the text never says which value is right.
"""
from __future__ import annotations

from .core import define

# ---------------------------------------------------------------------------
# A printed property with two different values on two sheets
# ---------------------------------------------------------------------------
PP_TITLE = define(
    "pp.title",
    is_="Mismunandi gildi fyrir sama skýrta eiginleika",
    en="Different values for the same explicit property",
)
PP_SUMMARY = define(
    "pp.summary",
    is_=(
        "Mögulegt ósamræmi í skýrðum eiginleika ({property}): „{element}“ er "
        "{source_value} á {source_drawing} en {target_value} á {target_drawing}."
    ),
    en=(
        "Possible inconsistency in an explicit property ({property}): “{element}” "
        "is {source_value} on {source_drawing} but {target_value} on "
        "{target_drawing}."
    ),
)
PP_FOUND = define(
    "pp.found",
    is_=(
        "Hvað fannst: skýrt prentað eiginleikamerki „{element}“ ({property}) er "
        "lesið sem {source_value} á {source_drawing} og {target_value} á "
        "{target_drawing}. Munur: {delta}."
    ),
    en=(
        "What was found: the explicit printed property mark “{element}” "
        "({property}) reads as {source_value} on {source_drawing} and "
        "{target_value} on {target_drawing}. Difference: {delta}."
    ),
)
PP_DRAWINGS = define(
    "pp.drawings",
    is_="Hvaða teikningar eiga í hlut: {drawings}.",
    en="Drawings involved: {drawings}.",
)
PP_WHERE_SOURCE = define(
    "pp.where.source",
    is_="Hvar upplýsingarnar eru staðsettar: ({source_evidence}",
    en="Where the information is located: ({source_evidence}",
)
PP_WHERE_TARGET = define(
    "pp.where.target",
    is_="; {target_evidence}",
    en="; {target_evidence}",
)
PP_EVIDENCE = define(
    "pp.evidence",
    is_=(
        "Heimild: bæði gildin eru lesin úr prentuðum frumtexta og bera sama skýrta "
        "eiginleikamerkið innan sama verkefnis. Þetta er tillaga að athugun, ekki "
        "staðfest villa; staðfesta þarf hvort merkið eigi við sama byggingarhluta "
        "og hvort annað gildið sé rétt."
    ),
    en=(
        "Source: both values are read from printed source text and carry the same "
        "explicit property mark within the same project. This is a proposal for "
        "investigation, not a confirmed defect; it must be confirmed whether the "
        "mark applies to the same building element and whether the other value is "
        "correct."
    ),
)
PP_ACTION = define(
    "pp.action",
    is_=(
        "Opnaðu báðar teikningarnar, staðfestu að „{element}“ sé sami eiginleiki og "
        "ákvarðaðu rétt gildi."
    ),
    en=(
        "Open both drawings, confirm that “{element}” is the same property and "
        "determine the correct value."
    ),
)
PP_UNCERTAINTY = define(
    "pp.uncertainty",
    is_=(
        "Merkið er sjálfstætt auðkenni eiginleikans, en munur á tölum er ekki "
        "staðfesting á villu. Gildin gætu átt við mismunandi byggingarhluta eða "
        "mismunandi útgáfu; verkfræðingur þarf að staðfesta hvort þau eigi að vera "
        "þau sömu."
    ),
    en=(
        "The mark is an independent identity of the property, but a difference "
        "between numbers is not confirmation of an error. The values could concern "
        "different building elements or different revisions; an engineer must "
        "confirm whether they should be the same."
    ),
)

# ---------------------------------------------------------------------------
# One explicit property mark printed with more than one value on one sheet
# ---------------------------------------------------------------------------
PP_SAME_PAGE_TITLE = define(
    "pp.same_page.title",
    is_="Sama skýrta eiginleikamerkið er prentað með ólíkum gildum",
    en="The same explicit property mark is printed with different values",
)
PP_SAME_PAGE_SUMMARY = define(
    "pp.same_page.summary",
    is_="Á {drawing} er „{element}“ ({property}) prentað með {values} á sama blaði.",
    en="On {drawing} “{element}” ({property}) is printed with {values} on the same sheet.",
)
PP_SAME_PAGE_FOUND = define(
    "pp.same_page.found",
    is_=(
        "Hvað fannst: skýrt prentað eiginleikamerki „{element}“ ({property}) kemur "
        "fyrir með fleiri en eitt gildi á sama blaði: {values}."
    ),
    en=(
        "What was found: the explicit printed property mark “{element}” "
        "({property}) occurs with more than one value on the same sheet: {values}."
    ),
)
PP_SAME_PAGE_DRAWING = define(
    "pp.same_page.drawing",
    is_="Hvaða teikning á í hlut: {drawing}.",
    en="Drawing involved: {drawing}.",
)
PP_SAME_PAGE_EVIDENCE = define(
    "pp.same_page.evidence",
    is_=(
        "Heimild: gildin eru lesin úr prentuðum frumtexta. Þetta er tillaga að "
        "athugun, ekki staðfest villa; staðfesta þarf hvort merkið eigi við sama "
        "byggingarhluta og hvaða gildi á við."
    ),
    en=(
        "Source: the values are read from printed source text. This is a proposal "
        "for investigation, not a confirmed defect; it must be confirmed whether "
        "the mark applies to the same building element and which value applies."
    ),
)
PP_SAME_PAGE_ACTION = define(
    "pp.same_page.action",
    is_=(
        "Opnaðu teikninguna, staðfestu hvaða gildi á við „{element}“ og hvort hitt "
        "gildið sé úrelt eða ranglega merkt."
    ),
    en=(
        "Open the drawing, confirm which value applies to “{element}” and whether "
        "the other value is outdated or wrongly marked."
    ),
)
PP_SAME_PAGE_UNCERTAINTY = define(
    "pp.same_page.uncertainty",
    is_=(
        "Bæði gildin eru prentuð á sömu teikningu; ekki er hægt að ákvarða hvort "
        "þau eiga við mismunandi byggingarhluta eða hvort annað sé úrelt án "
        "yfirferðar."
    ),
    en=(
        "Both values are printed on the same drawing; it cannot be determined "
        "without review whether they concern different building elements or "
        "whether one of them is outdated."
    ),
)

# ---------------------------------------------------------------------------
# A minority printed project number inside one drawing series
# ---------------------------------------------------------------------------
PP_IDENTITY_TITLE = define(
    "pp.identity.title",
    is_="Prentað verkefnisnúmer er frábrugðið öðrum teikningum í sama safni",
    en="A printed project number differs from the other drawings in the same set",
)
PP_IDENTITY_SUMMARY = define(
    "pp.identity.summary",
    is_=(
        "„{drawing}“ ber verkefnisnúmerið {project_number} en meirihluti teikninga "
        "í sömu teikningaröð ({series}) ber {dominant_project} ({dominant_pages} af "
        "{series_pages} blaða)."
    ),
    en=(
        "“{drawing}” carries the project number {project_number} but the majority "
        "of drawings in the same drawing series ({series}) carry "
        "{dominant_project} ({dominant_pages} of {series_pages} sheets)."
    ),
)
PP_IDENTITY_FOUND = define(
    "pp.identity.found",
    is_=(
        "Hvað fannst: prentað verkefnisnúmer á „{drawing}“ er {project_number}, en "
        "{dominant_pages} af {series_pages} blaða í sömu röð bera "
        "{dominant_project}."
    ),
    en=(
        "What was found: the printed project number on “{drawing}” is "
        "{project_number}, but {dominant_pages} of {series_pages} sheets in the "
        "same series carry {dominant_project}."
    ),
)
PP_IDENTITY_DRAWINGS = define(
    "pp.identity.drawings",
    is_=(
        "Hvaða teikningar eiga í hlut: {drawing} og dæmigerð teikning í röðinni, "
        "{dominant_drawing}."
    ),
    en=(
        "Drawings involved: {drawing} and a representative drawing in the series, "
        "{dominant_drawing}."
    ),
)
PP_IDENTITY_WHERE = define(
    "pp.identity.where",
    is_=(
        "Hvar upplýsingarnar eru staðsettar: í prentuðu titilblokki "
        "(„{label}“ á báðum blöðum)."
    ),
    en=(
        "Where the information is located: in the printed title block "
        "(“{label}” on both sheets)."
    ),
)
PP_IDENTITY_EVIDENCE = define(
    "pp.identity.evidence",
    is_=(
        "Heimild: verkefnisnúmerið er lesið úr prentuðum titilblokk; þetta er "
        "skjalleg athugun, ekki staðfest villa. Blaðið gæti verið endurnýtt úr öðru "
        "verkefni eða númerið gæti verið rangt."
    ),
    en=(
        "Source: the project number is read from the printed title block; this is a "
        "documentary check, not a confirmed defect. The sheet could be reused from "
        "another project or the number could be wrong."
    ),
)
PP_IDENTITY_ACTION = define(
    "pp.identity.action",
    is_=(
        "Opnaðu „{drawing}“ og berðu verkefnisnúmer þess saman við aðrar teikningar "
        "sömu raðar; staðfestu hvort blaðið tilheyri verkefninu eða hvort númerið sé "
        "rangt."
    ),
    en=(
        "Open “{drawing}” and compare its project number with other drawings in the "
        "same series; confirm whether the sheet belongs to the project or whether "
        "the number is wrong."
    ),
)
PP_IDENTITY_UNCERTAINTY = define(
    "pp.identity.uncertainty",
    is_=(
        "Annað verkefnisnúmer er prentuð staðreynd, en það er ekki sjálfkrafa villa: "
        "blaðið getur verið meðvituð endurnotkun eða hluti af öðru undirverkefni. "
        "Staðfesta þarf hvort það eigi heima í safninu."
    ),
    en=(
        "A different project number is a printed fact, but it is not automatically "
        "an error: the sheet could be a deliberate reuse or part of another "
        "sub-project. It must be confirmed whether it belongs in the set."
    ),
)
