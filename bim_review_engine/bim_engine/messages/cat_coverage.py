"""Coverage limitation sentences (EV-15B-2, EV-15B-8B).

These texts are computed on read from the persisted coverage projection; they are
never stored, so their language follows the ``locale`` of the contract build.
EV-15B-2 converted the sentences that were Icelandic before it. EV-15B-8B
converts the sentences that were still English literals, so an Icelandic run no
longer shows English inside its coverage panel, PDFs or assistant answer. The
English bytes of those sentences are unchanged (the golden captured before the
conversion proves it).

Except where EV-15B-8B says otherwise, the Icelandic templates are copied
character for character from the former f-strings. A coverage sentence is
CLAIM-BEARING: what was and was not examined. Every English template keeps the
same limits, negations and "not a confirmed design defect" statements as its
Icelandic source. The EV-15B-8B Icelandic text is new (it was English before);
it uses "Fjöldi <noun>: {n}" so that the noun form is correct for every count,
never the "1 síða/síður" slash form.
"""
from __future__ import annotations

from .core import define
from .glossary import LIST_AND

# -- OCR was not run in this analysis (EV-15B-6) ----------------------------
# States only what happened: OCR was not run. It never claims why, and never
# calls OCR "disabled" or "not available" (the engine cannot know either here).
OCR_NOT_RUN = define(
    "cov.ocr.not_run",
    is_=(
        "OCR var ekki keyrð í þessari greiningu; blöð án læsilegs texta í "
        "PDF-skránni voru því ekki lesin með OCR."
    ),
    en=(
        "OCR was not run in this analysis; sheets without a readable text layer in "
        "the PDF were therefore not read with OCR."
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

# -- read coverage and indexing (EV-15B-8B) ---------------------------------
# These were English literals before EV-15B-8B. The English templates are the
# former bytes exactly; the Icelandic templates are new and use "Fjöldi
# <noun>: {n}" so the noun form is correct for every count.
EXTRACTION_FAILED = define(
    "cov.extraction.failed_native",
    is_="Fjöldi blaðsíðna þar sem ekki tókst að draga út innbyggðan texta: {n}",
    en="{n} page(s) failed native extraction",
)
EXTRACTION_ALTERNATIVE = define(
    "cov.extraction.alternative_read",
    is_="Fjöldi blaðsíðna sem þurftu annan lestur: {n}",
    en="{n} page(s) required an alternative read",
)
INDEX_NOT_INDEXED = define(
    "cov.index.not_indexed",
    is_="Fjöldi blaðsíðna sem ekki voru skráðar fyrir greiningu: {n}",
    en="{n} page(s) were not indexed",
)
INDEX_FAILED = define(
    "cov.index.failed",
    is_="Fjöldi blaðsíðna þar sem skráning fyrir greiningu mistókst: {n}",
    en="{n} page(s) failed indexing",
)
PASS_NOT_FINAL = define(
    "cov.pass.not_final",
    is_="Núverandi þekjukeyrsla er {status}; þekjan er ekki endanleg",
    en="the current coverage pass is {status}; coverage is not final",
)

# -- stored per-page reasons shown in the limitations (EV-15B-9) ----------------
# The reasons are persisted in English (`reasons_json`, matched by prefix elsewhere), so the stored
# text is never changed; the coverage summary shows these translations of the known sentences when
# the requested locale is Icelandic. The internal region id is not shown to the user.
STORED_NATIVE_COMPLETE = define(
    "cov.stored.native_complete",
    is_="Innbyggð gögn eru fullnægjandi; OCR er ekki nauðsynlegt",
    en="native evidence is complete; OCR not required",
)
STORED_NO_NATIVE_TEXT = define(
    "cov.stored.no_native_text",
    is_="Síðan hefur engan læsilegan innbyggðan texta",
    en="page has no readable native text",
)
STORED_NATIVE_INCOMPLETE = define(
    "cov.stored.native_incomplete",
    is_="Útdráttur innbyggðs texta er ófullnægjandi",
    en="native extraction is incomplete",
)
STORED_REGION_NO_TEXT = define(
    "cov.stored.region_no_text",
    is_="OCR-svæði var skoðað með sýnilegu efni en OCR fann engan texta",
    en="an OCR region was inspected with visible content but OCR recognized no text",
)
STORED_REGION_EMPTY = define(
    "cov.stored.region_empty",
    is_="OCR-svæði var keyrt án þess að finna texta",
    en="an OCR region was completed with no text",
)
STORED_REGION_FAILED = define(
    "cov.stored.region_failed",
    is_="OCR mistókst á svæði{detail}",
    en="OCR failed on a region{detail}",
)

# -- identity provenance (EV-15B-8B) ----------------------------------------
IDENTITY_UNRESOLVED = define(
    "cov.identity.unresolved",
    is_="Fjöldi blaðsíðna án leysts eða skýrt tvíræðs teikningaauðkennis: {n}",
    en=(
        "{n} page(s) have no resolved or explicitly ambiguous drawing identity"
    ),
)
IDENTITY_AMBIGUOUS = define(
    "cov.identity.ambiguous",
    is_="Fjöldi blaðsíðna með skýrt tvírætt teikningaauðkenni: {n}",
    en="{n} page(s) retain an explicitly ambiguous drawing identity",
)
IDENTITY_COMPETING_TITLEBLOCK = define(
    "cov.identity.competing_titleblock",
    is_=(
        "Fjöldi blaðsíðna með fleiri en eitt auðkenni í titilblokk: {n}; valda "
        "auðkenninu er haldið en það er ekki staðfest sjálfstætt"
    ),
    en=(
        "{n} page(s) have competing title-block identifiers; the selected "
        "identity is retained but is not independently confirmed"
    ),
)
IDENTITY_STALE = define(
    "cov.identity.stale",
    is_=(
        "Fjöldi blaðsíðna með sögulegu auðkenni sem núverandi þekjukeyrsla "
        "leysti ekki eða endursannreyndi: {n}"
    ),
    en=(
        "{n} page(s) retain a historical identity that the current coverage "
        "pass did not resolve or revalidate"
    ),
)
IDENTITY_INSUFFICIENT = define(
    "cov.identity.insufficient",
    is_=(
        "Fjöldi blaðsíðna þar sem ekki eru næg gögn til að flokka þær sem "
        "teikningu eða ekki teikningu: {n}"
    ),
    en=(
        "{n} page(s) have insufficient evidence to classify as drawing-like or "
        "non-drawing"
    ),
)

# -- references (EV-15B-8B) -------------------------------------------------
REFERENCE_UNRESOLVED = define(
    "cov.reference.unresolved",
    is_="Fjöldi tilvísana sem eru óleystar eða tvíræðar: {n}",
    en="{n} reference(s) are unresolved or ambiguous",
)
REFERENCE_DOCUMENT_COMPLETENESS = define(
    "cov.reference.document_completeness",
    is_=(
        "Fjöldi tilvísana sem benda á teikningar sem eru ekki í afhenta safninu: "
        "{n}. Það er skráð sem upplýsingar um skjalheild, ekki sem "
        "verkfræðilegur galli og ekki sem sönnun þess að tilvísunin sé röng"
    ),
    en=(
        "{n} reference(s) point to drawings that are not present in the "
        "supplied collection. That is recorded as document completeness "
        "information, not as an engineering defect and not as proof that the "
        "reference is wrong"
    ),
)

# -- measurement subjects (EV-15B-8B) ---------------------------------------
SUBJECT_GRID = define(
    "cov.measurement.grid_subjects",
    is_="Fjöldi innbyggðra grid-ásviðfanga: {n}",
    en="{n} native grid-axis span subject(s)",
)
SUBJECT_FEATURE = define(
    "cov.measurement.feature_subjects",
    is_="Fjöldi innbyggðra eiginleikaviðfanga: {n}",
    en="{n} native feature-line span subject(s)",
)
SUBJECT_GENERIC = define(
    "cov.measurement.subjects",
    is_="Fjöldi innbyggðra viðfangsefna: {n}",
    en="{n} native measurement subject(s)",
)
SUBJECTS_QUALIFIED = define(
    "cov.measurement.subjects_qualified",
    is_=(
        "Viðföng voru metin sem verðmætisóháð viðfangssönnun ({described}; ólík "
        "auðkenni: {identities}). Viðfang er ekki samanburður: grid-viðfang "
        "krefst staðfestrar samsvörunar á grid-kerfi milli síðna, og eiginleikabil "
        "er almennt rúmfræðilegt bil sem fullyrðir enga byggingareiningu og "
        "hefur ekkert auðkenni milli síðna"
    ),
    en=(
        "{described} ({identities} distinct identities) were qualified as "
        "value-independent subject evidence. A subject is not a comparison: a "
        "grid subject requires a confirmed cross-page grid-system "
        "correspondence, and a feature-span subject is a generic geometric "
        "spacing that asserts no building-element class and has no cross-page "
        "identity"
    ),
)
SUBJECTS_WITHHELD = define(
    "cov.measurement.withheld",
    is_=(
        "Fjöldi viðfangsefna mælinga sem haldið var frá samþykki: {n}; nákvæmar "
        "ástæður synjunar eru varðveittar í sönnunargögnum víddarákvarðana"
    ),
    en=(
        "{n} measurement-subject candidate(s) were withheld from admission; "
        "their exact refusal reasons are preserved in the annotation evidence"
    ),
)


def measurement_subjects_description(grid: int, feature: int, total: int):
    """The catalogue message naming which measurement subjects were qualified.

    Keeps the English ``X and Y`` form and gives Icelandic a "Fjöldi ..." label
    so the noun form does not depend on the count.
    """
    if grid and feature:
        return LIST_AND(
            head=SUBJECT_GRID(n=grid), last=SUBJECT_FEATURE(n=feature)
        )
    if grid:
        return SUBJECT_GRID(n=grid)
    if feature:
        return SUBJECT_FEATURE(n=feature)
    return SUBJECT_GENERIC(n=total)


# -- geometry-first and scale (EV-15B-8B) -----------------------------------
GEOMETRY_FIRST_USED = define(
    "cov.geometry_first.used",
    is_=(
        "Fjöldi víddarmerkinga sem byggja á rúmfræðilegri samsvörun: {n}; miðja "
        "prentaða textans og staðsetning hans við mælilínuna festu mælilínuna og "
        "mælda lengd óháð prentuðu gildi. Gildið var aðeins notað til að "
        "staðfesta mælda lengdina"
    ),
    en=(
        "{n} annotation(s) used a geometry-first correspondence: the printed "
        "text centre and reading-side placement fixed the dimension line and "
        "measured extent independently of the printed value. The value was used "
        "only to corroborate the measured span"
    ),
)
SCALE_CONTRADICTED = define(
    "cov.scale.contradicted",
    is_=(
        "Fjöldi prentaðra gilda sem stangast á við óháða mælda lengd á "
        "tilgreindum kvarða: {n}. Misræmið er skráð með báðum gildum og er ekki "
        "staðfestur byggingargalli"
    ),
    en=(
        "{n} printed value(s) disagree with an independently measured extent at "
        "the declared scale. The disagreement is recorded with both values and "
        "is not a confirmed construction defect"
    ),
)

# -- local OCR evidence (EV-15B-8B) -----------------------------------------
OCR_RECOVERED = define(
    "cov.ocr.recovered",
    is_=(
        "Fjöldi prentaðra víddarmerkinga sem fundust með staðbundnu OCR: {n}; "
        "OCR-gildi er ráðgefandi nema sjálfstæð innbyggð vektorrúmfræði og "
        "mælikvarði staðfesti það"
    ),
    en=(
        "{n} printed dimension annotation(s) were recovered by local OCR; an OCR "
        "value is advisory unless independent native vector geometry and scale "
        "corroborate it"
    ),
)
OCR_CORROBORATED = define(
    "cov.ocr.geometry_corroborated",
    is_=(
        "Fjöldi OCR-víddarmerkinga með sjálfstæða innbyggða rúmfræði og "
        "samræmi við mælikvarða: {n}; þær eru áfram efni til mannlegrar "
        "yfirferðar, ekki staðfestir gallar"
    ),
    en=(
        "{n} OCR-derived annotation(s) have independent native geometry and "
        "scale agreement; they remain candidates for human review, not "
        "confirmed defects"
    ),
)
OCR_COMPARISON_ADMITTED = define(
    "cov.ocr.comparison_admitted",
    is_=(
        "Fjöldi OCR-gilda sem einnig voru staðfest með fyrirliggjandi samþykktri "
        "keðju bundinni byggingarhluta og gengu í fyrirliggjandi "
        "ákvörðunarbundinn V1-samanburð á gerðarstigi: {n}; hvert þeirra er "
        "áfram ráðgefandi tillaga, ekki staðfestur lestur innbyggðs texta og "
        "ekki staðfestur galli"
    ),
    en=(
        "{n} OCR-derived value(s) were also corroborated by an existing admitted "
        "element-bound chain and entered the existing deterministic V1 "
        "type-level comparison; each remains an advisory candidate, not a "
        "confirmed native text reading or a confirmed defect"
    ),
)
OCR_STALE = define(
    "cov.ocr.stale",
    is_=(
        "Fjöldi OCR-víddarmerkinga sem bera eldri skilmála um verkfræðilegt "
        "samþykki og eru ekki taldar með í núverandi verkfræðilegri þekju: "
        "{n}; samanburður sem leiddur er af þeim bíður endursannprófunar "
        "blaðsíðunnar. Hráar OCR-athuganir eru áfram endurnýtanlegar og eru ekki "
        "endurleiddar eingöngu vegna þess að þessi túlkun breyttist"
    ),
    en=(
        "{n} OCR-derived annotation(s) carry an older engineering-admission "
        "contract and are excluded from current engineering coverage; their "
        "derived comparison is deferred until the page is revalidated. Raw OCR "
        "observations remain reusable and are not re-inferred merely because "
        "this interpretation changed"
    ),
)
OCR_STALE_COMPARISON_ADMITTED = define(
    "cov.ocr.comparison_admitted_stale",
    is_=(
        "Fjöldi úreltra OCR-gilda sem voru áður samanburðarhæf en eru EKKI "
        "samþykkt í gildan verkfræðilegan samanburð núna: {n}; þau bíða "
        "endursannprófunar og eru ekki núverandi niðurstaða"
    ),
    en=(
        "{n} stale OCR value(s) were historically comparison-eligible but are "
        "NOT currently admitted to a valid engineering comparison; they are "
        "awaiting revalidation, not a current result"
    ),
)
OCR_REGIONS_NO_TEXT = define(
    "cov.ocr.regions_no_text",
    is_=(
        "Fjöldi OCR-svæða sem þurfti að lesa og innihéldu sýnilegt efni en OCR "
        "fann engan texta: {n}; þau eru áfram ólesin (skoðunarstaða "
        "content_no_text), ekki með vissu auð"
    ),
    en=(
        "{n} required OCR region(s) contained visible content but OCR "
        "recognized no text; they remain unread (inspection status "
        "content_no_text), not confidently blank"
    ),
)
OCR_REGIONS_INSPECTED_NO_TEXT = define(
    "cov.ocr.regions_inspected_no_text",
    is_=(
        "Fjöldi OCR-svæða sem þurfti að lesa og voru með vissu auð og skoðuð án "
        "ályktunar (skoðunarstaða inspected_no_text): {n}; það er skoðun sem "
        "gerð er skil, ekki lestur texta"
    ),
    en=(
        "{n} required OCR region(s) were confidently blank and inspected "
        "without inference (inspection status inspected_no_text); that is an "
        "accounted-for inspection, not a text read"
    ),
)

# -- completeness and overall status (EV-15B-8B) ----------------------------
RASTER_COVERAGE_PARTIAL = define(
    "cov.raster.partial",
    is_=(
        "Fjöldi blaðsíðna sem þurftu raster/OCR-lestur án "
        "mælikvarðastaðfestrar víddarmerkingar eða hæfrar rúmfræðilegrar "
        "mælingar: {n}. Rasterverkfræðileg þekja er hlutaþekja og fjarvera "
        "niðurstaðna jafngildir ekki hreinni niðurstöðu"
    ),
    en=(
        "{n} page(s) required a raster/OCR read but no scale-corroborated "
        "dimension annotation or qualified geometric measurement was "
        "established on those pages. Raster engineering coverage is partial and "
        "the absence of findings is not a clean result"
    ),
)
PAGES_MERGED_MISSING = define(
    "cov.pages.merged_missing",
    is_=(
        "Fjöldi blaðsíðna án fullbúinnar lestrarþekju samkvæmt núverandi "
        "skráningarreglum: {n}"
    ),
    en=(
        "{n} page(s) have no completed read-coverage result under the current "
        "index policy"
    ),
)
PAGES_MISSING = define(
    "cov.pages.missing",
    is_="Fjöldi blaðsíðna sem ekki voru metnar í núverandi þekjukeyrslu: {n}",
    en="{n} page(s) were not evaluated in the current coverage pass",
)
PAGES_NONE_RECORDED = define(
    "cov.pages.none_recorded",
    is_="Engin blaðsíða hefur skráða lestrarþekju; þekjan er ekki metin",
    en="no page has a recorded read-coverage result; coverage is not evaluated",
)
OVERALL_INCOMPLETE = define(
    "cov.overall.incomplete",
    is_=(
        "Heildarþekja greiningarinnar er ófullnægjandi; fjarvera niðurstaðna er "
        "ekki sönnun þess að teikningin sé hrein"
    ),
    en=(
        "overall analysis coverage is incomplete; absence of findings is not "
        "evidence of a clean drawing"
    ),
)
OVERALL_NOT_EVALUATED = define(
    "cov.overall.not_evaluated",
    is_=(
        "Lok vinnslu staðfesta ekki að teikningarnar hafi verið lesnar eða "
        "verkfræðilega metnar"
    ),
    en=(
        "task completion does not establish that the drawings were read or "
        "engineering-assessed"
    ),
)
