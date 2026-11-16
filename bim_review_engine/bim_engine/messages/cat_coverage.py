"""Coverage limitation sentences (EV-15B-2).

These texts are computed on read from the persisted coverage projection; they are
never stored, so their language follows the ``locale`` of the contract build.
Only the limitations that were Icelandic before this slice live here: the
limitations that were already produced in English keep their exact bytes and are
deliberately left unconverted (see ``docs/deepseek/reports/EV-15B-2.md``).

The Icelandic templates are copied character for character from the former
f-strings. A coverage sentence is CLAIM-BEARING: what was and was not examined.
Every English template keeps the same limits, negations and "not a confirmed
design defect" statements as its Icelandic source.
"""
from __future__ import annotations

from .core import define

# -- OCR was not part of this analysis (EV-15B-6) ----------------------------
# Never "disabled" / "not available": local OCR is part of the application and
# is started by the full drawing review on the pages that need it. This sentence
# only states that this particular analysis did not run it.
OCR_NOT_RUN = define(
    "cov.ocr.not_run",
    is_=(
        "OCR var ekki keyrð í þessari greiningu (grunngreining). Staðbundin OCR er "
        "tiltæk og full yfirferð ræsir hana sjálfkrafa á þeim blöðum sem þurfa "
        "hana; blöð án læsilegs texta í PDF-skránni voru því ekki lesin með OCR hér."
    ),
    en=(
        "OCR was not run in this analysis (Basic analysis). Local OCR is available "
        "and the full drawing review starts it automatically on the sheets that need "
        "it; sheets without a readable text layer in the PDF were therefore not read "
        "with OCR here."
    ),
)

# -- identity coverage (EV-11A / EV-9F) --------------------------------------
IDENTITY_LOW_WITH_GUARD = define(
    "cov.identity.low_with_guard",
    is_=(
        "Á {without_number} af {drawing_pages} blöðum "
        "er ekkert nothæft teikninganúmer (þar af "
        "{guard_rejected} þar sem lesið númer "
        "endurtekur sig á blöðum skrárinnar eða er verknúmerið), því "
        "var ekki hægt að meta afrit, auðkennavenju og tilvísanir "
        "milli blaða."
    ),
    en=(
        "On {without_number} of {drawing_pages} sheets there is no usable drawing "
        "number (of which {guard_rejected} are sheets where the read number "
        "repeats across the set or is the project number), so duplicates, the "
        "identity convention and cross-sheet references could not be assessed."
    ),
)
IDENTITY_LOW = define(
    "cov.identity.low",
    is_=(
        "Á {without_number} af {drawing_pages} blöðum "
        "fannst ekkert teikninganúmer, því var ekki hægt að meta afrit, "
        "auðkennavenju og tilvísanir milli blaða."
    ),
    en=(
        "On {without_number} of {drawing_pages} sheets no drawing number was "
        "found, so duplicates, the identity convention and cross-sheet "
        "references could not be assessed."
    ),
)
IDENTITY_GUARD_REJECTED = define(
    "cov.identity.guard_rejected",
    is_=(
        "Á {n} blöðum var lesið númer ekki notað "
        "sem teikninganúmer því það endurtekur sig á blöðum skrárinnar eða er "
        "verknúmerið; þau blöð eru ekki metin í afritum, auðkennavenju og "
        "tilvísunum milli blaða."
    ),
    en=(
        "On {n} sheets a read number was not used as a drawing number because it "
        "repeats across the set or is the project number; those sheets are not "
        "assessed for duplicates, the identity convention or cross-sheet "
        "references."
    ),
)

# -- dimension chain (R-J1) --------------------------------------------------
DIMENSION_CHAIN_EXAMINED = define(
    "cov.dimension_chain.examined",
    is_=(
        "{n} samfelld "
        "víddarkeðja var athuguð með tilliti til samlagningar við samsíða "
        "heildarmál; þetta staðfestir ekki stærðir einstakra byggingarhluta, "
        "opnunarskrá eða samsvörun milli teikninga"
    ),
    en=(
        "{n} consecutive dimension chain(s) were examined for addition against "
        "parallel overall dimensions; this does not confirm the size of "
        "individual building components, an opening schedule or correspondence "
        "between drawings"
    ),
)
DIMENSION_CHAIN_DISAGREEMENT = define(
    "cov.dimension_chain.disagreement",
    is_=(
        "{n} "
        "samfelld víddarkeðja ber samlagningarmun sem er vélræn ábending, "
        "ekki staðfest hönnunarvilla"
    ),
    en=(
        "{n} consecutive dimension chain(s) carry an addition difference that is "
        "a mechanical indication, not a confirmed design defect"
    ),
)
DIMENSION_CHAIN_REFUSED = define(
    "cov.dimension_chain.refused",
    is_=(
        "{n} hugsanleg víddarkeðja var ekki samþykkt vegna "
        "ófullnægjandi eða misvísandi rúmfræðilegra sannana"
    ),
    en=(
        "{n} possible dimension chain(s) were not admitted because of "
        "insufficient or contradictory geometric evidence"
    ),
)

# -- foundation pads (R-J2) --------------------------------------------------
FOUNDATION_EXAMINED = define(
    "cov.foundation.examined",
    is_=(
        "{n} "
        "undirstöðugerð var borin saman við grunnmynd; samanburðurinn er "
        "gerðarstigs-rúmfræði, staðfestir ekki hönnun og fullyrðir ekki að um "
        "sama líkamlega undirstöðu sé að ræða"
    ),
    en=(
        "{n} foundation type(s) were compared with the plan drawing; the "
        "comparison is type-level geometry, does not confirm the design and does "
        "not assert that the same physical foundation is involved"
    ),
)
FOUNDATION_INCONSISTENT = define(
    "cov.foundation.inconsistent",
    is_=(
        "{n} undirstaða á "
        "grunnmynd passar ekki við gerðarteikningu; það er vélræn ábending, "
        "ekki staðfest hönnunarvilla"
    ),
    en=(
        "{n} foundation(s) on the plan drawing do not match the type drawing; "
        "that is a mechanical indication, not a confirmed design defect"
    ),
)
FOUNDATION_REFUSED = define(
    "cov.foundation.refused",
    is_=(
        "{n} hugsanleg undirstöðugerð var ekki samþykkt vegna "
        "ófullnægjandi eða misvísandi rúmfræðilegra sannana"
    ),
    en=(
        "{n} possible foundation type(s) were not admitted because of "
        "insufficient or contradictory geometric evidence"
    ),
)

# -- opening schedule (R-J3) -------------------------------------------------
OPENING_SCHEDULE_EXAMINED = define(
    "cov.opening_schedule.examined",
    is_=(
        "{n} "
        "prentuð opnunartákn voru borin saman við hurða- og "
        "gluggateikningu; samanburðurinn er gerðarstigs-skráningarvottun, "
        "staðfestir ekki hönnun og fullyrðir ekki að um eina líkamlega hurð "
        "eða glugga sé að ræða"
    ),
    en=(
        "{n} printed opening marks were compared with the door and window "
        "drawing; the comparison is type-level schedule attestation, does not "
        "confirm the design and does not assert that a single physical door or "
        "window is involved"
    ),
)
OPENING_SCHEDULE_INCONSISTENT = define(
    "cov.opening_schedule.inconsistent",
    is_=(
        "{n} opnunartákn á "
        "arkitektúrteikningu passar ekki við skráðar tegundir í hurða- og "
        "gluggateikningu; það er vélræn ábending um skráningarvöntun, ekki "
        "staðfest hönnunarvilla"
    ),
    en=(
        "{n} opening mark(s) on the architecture drawing do not match the "
        "recorded types in the door and window drawing; that is a mechanical "
        "indication of a schedule deficit, not a confirmed design defect"
    ),
)
OPENING_SCHEDULE_EXCLUDED = define(
    "cov.opening_schedule.excluded",
    is_=(
        "{n} blaðsíða með "
        "H/G-merkjum var ekki metin í opnunarskráningu vegna hlutverks, "
        "teikningaseríu eða fags (til dæmis lagna-/raflagnateikningar)"
    ),
    en=(
        "{n} page(s) with door/window marks were not assessed in the opening "
        "schedule because of page role, drawing series or discipline (for "
        "example plumbing/electrical drawings)"
    ),
)

# -- opening property consistency (CR11) ------------------------------------
OPENING_PROPERTY_EXAMINED = define(
    "cov.opening_property.examined",
    is_=(
        "{n} "
        "hurða-/gluggaeiginleikar voru bornir saman á sama mæligrunni "
        "({claims} ólík "
        "tegund/eiginleiki; "
        "{consistent} samræmast, "
        "{inconsistent} víkja frá); "
        "samanburðurinn er gerðarstigs-rúmfræði og vélræn ábending, ekki "
        "staðfest hönnunarvilla og ekki fullyrðing um eina líkamlega opnun"
    ),
    en=(
        "{n} door/window properties were compared on the same measurement basis "
        "({claims} distinct type/property; {consistent} agree, {inconsistent} "
        "differ); the comparison is type-level geometry and a mechanical "
        "indication, not a confirmed design defect and not an assertion about a "
        "single physical opening"
    ),
)
OPENING_PROPERTY_INCOMPATIBLE = define(
    "cov.opening_property.incompatible",
    is_=(
        "{pairs} pör "
        "smíðamála og gatmála voru ekki borin saman "
        "({claims} "
        "ólík tegund/eiginleiki) vegna þess að um ólíkan "
        "mæligrunn er að ræða; engin skjalfest umreikningsheimild fannst og "
        "tölulegur munur (til dæmis 20 mm) er ekki túlkaður sem leyfilegur "
        "munur eða staðfest ósamræmi"
    ),
    en=(
        "{pairs} fabrication/hole dimension pair(s) were not compared ({claims} "
        "distinct type/property) because a different measurement basis is "
        "involved; no documented conversion authority was found and a numerical "
        "difference (for example 20 mm) is not interpreted as an allowable "
        "difference or a confirmed inconsistency"
    ),
)
OPENING_PROPERTY_REFUSED = define(
    "cov.opening_property.refused",
    is_=(
        "Sumar hurða-/gluggaopnanir voru ekki metnar vegna ófullnægjandi "
        "eða misvísandi rúmfræði, mælikvarða eða mæligrunns; það er hlutlæg "
        "þekjutakmörkun, ekki hrein niðurstaða"
    ),
    en=(
        "Some door/window openings were not assessed because of insufficient or "
        "contradictory geometry, scale or measurement basis; that is an "
        "objective coverage limitation, not a clean result"
    ),
)

# -- storey-level consistency (CR30) -----------------------------------------
LEVEL_CONSISTENCY_EXAMINED = define(
    "cov.level_consistency.examined",
    is_=(
        "{n} "
        "GK-hæðarsett var borin saman milli teikninga í sama staðfesta "
        "verkefni og sömu teikningaseríu "
        "({consistent} samræmast, "
        "{inconsistent} víkja frá); "
        "hæðirnar eru paraðar eftir hækkandi röð innan hæðarsettsins, þannig "
        "að samanburðurinn er töluleg röðunartenging en ekki sjálfstætt "
        "auðkennd hæð. Hann er gerðarstigs-hæðarsamræmi milli teikninga og "
        "vélræn ábending, ekki staðfest hönnunarvilla, ekki útgáfuröð og ekki "
        "fullyrðing um sama líkamlega ástand"
    ),
    en=(
        "{n} GK level set(s) were compared across drawings in the same "
        "confirmed project and the same drawing series ({consistent} agree, "
        "{inconsistent} differ); the levels are paired in ascending order "
        "within the level set, so the comparison is a numerical ordering link, "
        "not an independently identified level. It is type-level level "
        "correspondence between drawings and a mechanical indication, not a "
        "confirmed design defect, not a revision chronology and not an "
        "assertion about the same physical state"
    ),
)
LEVEL_CONSISTENCY_REFUSED = define(
    "cov.level_consistency.refused",
    is_=(
        "{n} hugsanlegt GK-hæðarsett var ekki borið saman vegna "
        "ófullnægjandi eða misvísandi röðunar, fjölda hæða eða "
        "teikningasafns; það er hlutlæg þekjutakmörkun, ekki hrein "
        "niðurstaða"
    ),
    en=(
        "{n} possible GK level set(s) were not compared because of insufficient "
        "or contradictory ordering, number of levels or drawing set; that is an "
        "objective coverage limitation, not a clean result"
    ),
)

# -- chain-member contradiction (R-J7) --------------------------------------
CHAIN_MEMBER_EXAMINED = define(
    "cov.chain_member.examined",
    is_=(
        "{n} "
        "endurbyggð víddarkeðja var athuguð með tilliti til eins hlutmáls "
        "sem stemmir ekki við teiknaða lengd sína; niðurstaðan er vélræn "
        "ábending fyrir yfirferðarmann, ekki staðfest hönnunarvilla og ekki "
        "fullyrðing um hvort gildið er rétt"
    ),
    en=(
        "{n} reconstructed dimension chain(s) were examined for a single segment "
        "dimension that does not agree with its drawn length; the result is a "
        "mechanical indication for the reviewer, not a confirmed design defect "
        "and not an assertion about whether the value is correct"
    ),
)
CHAIN_MEMBER_ADVISORY = define(
    "cov.chain_member.advisory",
    is_=(
        "{n} "
        "hlutmál í víddarkeðju víkur frá teiknaðri lengd sinni á meðan önnur "
        "hlutmál og heildarmálið stemma; það er ábending, ekki staðfest "
        "hönnunarvilla"
    ),
    en=(
        "{n} segment dimension(s) in a dimension chain deviate from their drawn "
        "length while the other segment dimensions and the overall dimension "
        "agree; that is an indication, not a confirmed design defect"
    ),
)
CHAIN_MEMBER_SKIPPED = define(
    "cov.chain_member.skipped",
    is_=(
        "{n} víddarmerking eða keðja var ekki metin í "
        "keðjuathuguninni vegna ófullnægjandi endamarka, valskilyrða eða "
        "einingar; núll ábendingar þýða því ekki hreina niðurstöðu fyrir þau"
    ),
    en=(
        "{n} dimension annotation(s) or chain(s) were not assessed in the chain "
        "check because of insufficient end marks, selection conditions or unit; "
        "zero indications therefore do not mean a clean result for them"
    ),
)
