"""Catalogue: persisted dimension-conflict finding text (EV-15B-1b).

Icelandic templates are the former f-strings of
``bim_engine/skill_dimension.build_dimension_candidate`` byte for byte (the
golden test ``tests/test_ev15b1b_finding_text.py`` proves it). English is a
presentation of the same facts: never stronger, weaker or more certain. Every
model/OCR/annotation authority limitation is kept, and the tail states explicitly
that a numerical difference is not a confirmed defect and does not say which
value is right.
"""
from __future__ import annotations

from .core import define

SK_TITLE = define(
    "sk.title",
    is_="Sjónrænt: mögulega misvísandi málsetning milli teikninga",
    en="Visual: possibly conflicting dimension between drawings",
)

SK_SUMMARY = define(
    "sk.summary",
    is_=(
        "Mögulegt ósamræmi í málsetningu ({property}): {element} er {source_value} "
        "á {drawing} en {target_value} á {other}."
    ),
    en=(
        "Possible inconsistency in dimension ({property}): {element} is "
        "{source_value} on {drawing} but {target_value} on {other}."
    ),
)

# ---------------------------------------------------------------------------
# Detail: "what was found" differs for a specification note (a scalar element
# class) and for a measured span; the remaining paragraphs are shared.
# ---------------------------------------------------------------------------
SK_DETAIL_SPECIFICATION = define(
    "sk.detail.specification",
    is_=(
        "Hvað fannst: skilgreiningin „{element}“ ({property}) er {source_value} á "
        "{drawing} en {target_value} á {other}. Munur: {delta:g} mm."
    ),
    en=(
        "What was found: the specification “{element}” ({property}) is "
        "{source_value} on {drawing} but {target_value} on {other}. Difference: "
        "{delta:g} mm."
    ),
)
SK_DETAIL_MEASURED = define(
    "sk.detail.measured",
    is_=(
        "Hvað fannst: stærðin „{element}“ ({property}) mælist {source_value} á "
        "{drawing} en {target_value} á {other} ({direction}). Munur: {delta:g} mm."
    ),
    en=(
        "What was found: the size “{element}” ({property}) measures {source_value} "
        "on {drawing} but {target_value} on {other} ({direction}). Difference: "
        "{delta:g} mm."
    ),
)
SK_DETAIL_DRAWINGS = define(
    "sk.detail.drawings",
    is_="Hvaða teikningar eiga í hlut: {drawings}.",
    en="Drawings involved: {drawings}.",
)
SK_DETAIL_LOCATION = define(
    "sk.detail.location",
    is_="Hvar upplýsingarnar eru staðsettar: ({source_evidence}; {target_evidence}).",
    en="Where the information is located: ({source_evidence}; {target_evidence}).",
)

# ---------------------------------------------------------------------------
# Evidence authority of the comparison (one paragraph, four variants)
# ---------------------------------------------------------------------------
SK_EVIDENCE_MODEL = define(
    "sk.evidence.model",
    is_=(
        "Heimild: annar hvor gildisins er lesinn sjónrænt úr staðbundnu útskoti "
        "(AI-studdir lesning; ekki óháð staðfest frumtextalesning). Staðfesta þarf "
        "lesninguna sjónrænt."
    ),
    en=(
        "Source: one of the values was read visually from a local crop (an "
        "AI-supported reading; not an independently verified source-text reading). "
        "The reading must be confirmed visually."
    ),
)
SK_EVIDENCE_OCR = define(
    "sk.evidence.ocr",
    is_=(
        "Heimild: annar hvor talnanna var lesinn með staðbundnu OCR og studdur "
        "óháðri frumtextarúmfræði, endum málsetningarlína og mælikvarða; þetta er "
        "samt aðeins vísbending sem krefst yfirferðar, ekki staðfest "
        "frumtextalesning."
    ),
    en=(
        "Source: one of the numbers was read with local OCR and supported by "
        "independent source-text geometry, dimension-line ends and scale; this is "
        "still only an indication that requires review, not a confirmed "
        "source-text reading."
    ),
)
SK_EVIDENCE_ANNOTATION = define(
    "sk.evidence.annotation",
    is_=(
        "Heimild: annar eða báðir hlutar eru almenn málsetningarskráning sem var "
        "tengd prentuðu gerðarmerki með rúmfræði málsetningarlínunnar. Tengingin er "
        "ályktuð og aðeins vísbending; staðfesta þarf hvort merkið eigi við sama "
        "byggingarhluta."
    ),
    en=(
        "Source: one or both parts are general dimension recording that was linked "
        "to a printed type mark by the geometry of the dimension line. The link is "
        "inferred and only an indication; it must be confirmed whether the mark "
        "applies to the same building element."
    ),
)
SK_EVIDENCE_NATIVE = define(
    "sk.evidence.native",
    is_=(
        "Heimild: deterministic samanburður á frumtexta teikninganna (enga túlkun "
        "þarf til að lesa tölurnar)."
    ),
    en=(
        "Source: deterministic comparison of the drawings' source text (no "
        "interpretation is needed to read the numbers)."
    ),
)

# ---------------------------------------------------------------------------
# Reviewer action: base sentence plus the authority-specific check
# ---------------------------------------------------------------------------
SK_ACTION_SPECIFICATION = define(
    "sk.action.specification",
    is_=(
        "Opnaðu báðar teikningarnar, staðfestu hvort skilgreiningin eigi við sama "
        "byggingarhlutaflokk og ákvarðaðu hvort gildin eigi að vera þau sömu."
    ),
    en=(
        "Open both drawings, confirm whether the specification applies to the same "
        "building-element class and determine whether the values should be the "
        "same."
    ),
)
SK_ACTION_MEASURED = define(
    "sk.action.measured",
    is_=(
        "Opnaðu báðar teikningarnar, staðfestu ása-/stærðarmerkinguna á við sama "
        "byggingarhluta og ákvarðaðu hvort tölurnar eigi að vera þær sömu."
    ),
    en=(
        "Open both drawings, confirm that the axis/size annotation applies to the "
        "same building element and determine whether the numbers should be the "
        "same."
    ),
)
SK_SUFFIX_MODEL = define(
    "sk.action.suffix.model",
    is_=" Athugaðu sérstaklega hina sjónrænu lesninguna (staðbundið útskot).",
    en=" In particular, check the visual reading (local crop).",
)
SK_SUFFIX_OCR = define(
    "sk.action.suffix.ocr",
    is_=(
        " Athugaðu sérstaklega OCR-lesnu töluna á móti prentaðri tölu og rúmfræði "
        "hennar."
    ),
    en=(
        " In particular, check the OCR-read number against the printed number and "
        "its geometry."
    ),
)
SK_SUFFIX_ANNOTATION = define(
    "sk.action.suffix.annotation",
    is_=(
        " Staðfestu að prentaða gerðarmerkið við málsetningarlínuna eigi við sama "
        "byggingarhlutaflokk og að málsetningin sé eiginleiki hans."
    ),
    en=(
        " Confirm that the printed type mark at the dimension line applies to the "
        "same building-element class and that the dimension is a property of it."
    ),
)

# ---------------------------------------------------------------------------
# Uncertainty: authority prefix plus the shared denial of a defect claim
# ---------------------------------------------------------------------------
SK_UNCERTAINTY_MODEL = define(
    "sk.uncertainty.model",
    is_=(
        "Önnur hlið samanburðarins er sjónræn lesning líkans úr staðbundnu útskoti "
        "(AI-studdir möguleiki, ekki staðfest staðreynd) og hún krefst sjónrænnar "
        "staðfestingar áður en hún telst staðfest."
    ),
    en=(
        "One side of the comparison is a visual model reading from a local crop (an "
        "AI-supported possibility, not a confirmed fact), and it requires visual "
        "confirmation before it counts as confirmed."
    ),
)
SK_UNCERTAINTY_OCR = define(
    "sk.uncertainty.ocr",
    is_=(
        "Önnur hlið samanburðarins er tala sem staðbundið OCR las úr hnitbundinni "
        "mynd og óháð frumtextarúmfræði, endar málsetningarlína og mælikvarði "
        "studdu; OCR-lesning er samt vélræn og krefst yfirferðar."
    ),
    en=(
        "One side of the comparison is a number that local OCR read from a "
        "coordinate-bound image, supported by independent source-text geometry, "
        "dimension-line ends and scale; the OCR reading is nevertheless "
        "machine-derived and requires review."
    ),
)
SK_UNCERTAINTY_ANNOTATION = define(
    "sk.uncertainty.annotation",
    is_=(
        "Annar eða báðir hlutar eru almenn málsetningarskráning sem var tengd "
        "prentuðu gerðarmerki með rúmfræði málsetningarlínunnar; tengingin er "
        "ályktuð og krefst yfirferðar."
    ),
    en=(
        "One or both parts are general dimension recording that was linked to a "
        "printed type mark by the geometry of the dimension line; the link is "
        "inferred and requires review."
    ),
)
SK_UNCERTAINTY_NATIVE = define(
    "sk.uncertainty.native",
    is_="Tölugildin eru lesin úr prentuðum texta og samanburðurinn er vélrænn.",
    en="The numerical values are read from printed text and the comparison is machine-derived.",
)
SK_UNCERTAINTY_TAIL = define(
    "sk.uncertainty.tail",
    is_=(
        "Efnislegur munur er ekki staðfesting á villu og segir ekki til um hvort "
        "gildið er rétt; staðfesta þarf hvort um sama byggingarhluta er að ræða."
    ),
    en=(
        "A substantive difference is not confirmation of an error and does not say "
        "whether the value is correct; it must be confirmed whether the same "
        "building element is involved."
    ),
)
