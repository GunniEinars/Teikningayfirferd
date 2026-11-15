"""Catalogue: persisted finding text of the core Phase 3 rules (EV-15B-1a).

Icelandic templates are the former f-strings of ``bim_engine/rules.py`` byte for
byte (the golden test ``tests/test_ev15b1a_rule_text.py`` proves it). English is
a presentation of the same facts: never stronger, weaker or more certain. Every
negation ("not a confirmed ...", "does not confirm", "requires review") is kept.
"""
from __future__ import annotations

from .core import define

# ---------------------------------------------------------------------------
# R-A1 — conflicting drawing identity (filename vs title block)
# ---------------------------------------------------------------------------
A1_TITLE = define(
    "r.a1.title",
    is_="Ósamræmi í auðkenni teikningar (skráarnafn á móti titilblokkar)",
    en="Inconsistent drawing identity (file name versus title block)",
)
A1_SUMMARY = define(
    "r.a1.summary",
    is_=(
        "Auðkenni teikningar {drawing} er ósamræmi: skráarnafn segir „{filename}“ "
        "en titilblokkur segir „{titleblock}“."
    ),
    en=(
        "The drawing identity {drawing} is inconsistent: the file name says "
        "“{filename}” but the title block says “{titleblock}”."
    ),
)
A1_DETAIL = define(
    "r.a1.detail",
    is_=(
        "Á blaðinu {path} (auðkenni {drawing}) les skráarnafn auðkennið "
        "„{filename}“ og titilblokkarreitur „Nr. teikningar“ auðkennið "
        "„{titleblock}“. Tvær óháðar auðkennslindir stangast á; hvorug er "
        "sjálfkrafa látin ráða."
    ),
    en=(
        "On the sheet {path} (identity {drawing}) the file name reads the "
        "identity “{filename}” and the title-block field “Nr. teikningar” reads "
        "the identity “{titleblock}”. Two independent identity sources "
        "disagree; neither is automatically treated as authoritative."
    ),
)
A1_ACTION = define(
    "r.a1.action",
    is_=(
        "Berðu saman skráarnafn og reitinn „Nr. teikningar“ í titilblokk og "
        "staðfestu hvort auðkennið á að vera."
    ),
    en=(
        "Compare the file name with the title-block field “Nr. teikningar” and "
        "confirm what the identity should be."
    ),
)
A1_UNCERTAINTY = define(
    "r.a1.uncertainty",
    is_="Staðfesting krefst mannlegrar yfirferðar.",
    en="Confirmation requires human review.",
)

# ---------------------------------------------------------------------------
# R-B1 — one marker points at more than one target drawing
# ---------------------------------------------------------------------------
B1_TITLE = define(
    "r.b1.title",
    is_="Sama merki vísar á fleiri en eina markteikningu",
    en="The same marker points to more than one target drawing",
)
B1_SUMMARY = define(
    "r.b1.summary",
    is_=(
        "Á teikningunni {drawing} vísar merki „{label}“ á {targets} mismunandi "
        "markteikningar."
    ),
    en=(
        "On the drawing {drawing} the marker “{label}” points to {targets} "
        "different target drawings."
    ),
)
B1_DETAIL = define(
    "r.b1.detail",
    is_=(
        "Á blaðinu {path} er merki „{label}“ (gerð: {kind}) notað fyrir "
        "eftirfarandi markteikningar: {targets}. Staðsetningar merkja á blaðinu: "
        "{locations} (PDF-punktar, upphaf efst til vinstri). Merki með sama "
        "númeri ætti að vísa á eina og sömu teikningu innan sama samhengis."
    ),
    en=(
        "On the sheet {path} the marker “{label}” (kind: {kind}) is used for the "
        "following target drawings: {targets}. Marker positions on the sheet: "
        "{locations} (PDF points, origin at top left). A marker with one number "
        "should point to one and the same drawing within the same context."
    ),
)
B1_ACTION = define(
    "r.b1.action",
    is_=(
        "Opnaðu blaðið, finndu merkin og berðu saman hvaða snið/séð hvert merki "
        "vísar á. Athugaðu hvort endurnúmera þurfi merkin."
    ),
    en=(
        "Open the sheet, find the markers and compare which section/view each "
        "marker points to. Check whether the markers need renumbering."
    ),
)

# ---------------------------------------------------------------------------
# R-D1 — missing / malformed / foreign-typo references
# ---------------------------------------------------------------------------
D1_TITLE_MISSING = define(
    "r.d1.title.missing",
    is_="Tilvísun í teikningu sem er ekki í afhentu safninu",
    en="Reference to a drawing that is not in the supplied set",
)
D1_TITLE_MALFORMED = define(
    "r.d1.title.malformed",
    is_="Stytt eða ógilt auðkenni í tilvísun",
    en="Truncated or invalid identifier in a reference",
)
D1_TITLE_FOREIGN_TYPO = define(
    "r.d1.title.foreign_typo",
    is_="Tilvísun með verkefnanúmeri sem passar ekki (hugsanleg prentvilla)",
    en="Reference with a project number that does not match (possible typo)",
)
D1_SUMMARY_MISSING = define(
    "r.d1.summary.missing",
    is_=(
        "Tilvísun „{identifier}“ passar við verkefnið en teikningin er ekki í "
        "afhenta teikningasafninu. Þetta er skjalleg lokaupplýsing, ekki "
        "staðfest hönnunarvilla."
    ),
    en=(
        "The reference “{identifier}” matches the project but the drawing is not "
        "in the supplied drawing set. This is document-completeness information, "
        "not a confirmed design error."
    ),
)
D1_SUMMARY_MALFORMED = define(
    "r.d1.summary.malformed",
    is_=(
        "Auðkennið „{identifier}“ er stytt/ógilt og er ekki hægt að leysa með "
        "öruggum hætti."
    ),
    en=(
        "The identifier “{identifier}” is truncated/invalid and cannot be "
        "resolved reliably."
    ),
)
D1_SUMMARY_FOREIGN_TYPO = define(
    "r.d1.summary.foreign_typo",
    is_="Auðkennið „{identifier}“ ber verkefnanúmer sem passar ekki við safnið.",
    en="The identifier “{identifier}” carries a project number that does not match the set.",
)
D1_REASON_MISSING = define(
    "r.d1.reason.missing",
    is_="Auðkennið passar við verkefnið en engin slík teikning er í safninu.",
    en="The identifier matches the project but no such drawing is in the set.",
)
D1_REASON_MALFORMED = define(
    "r.d1.reason.malformed",
    is_=(
        "Auðkennið hefur {parts} hluta en væntanlegt er {arity}; líklega stytt "
        "eða ógilt."
    ),
    en=(
        "The identifier has {parts} components but {arity} are expected; "
        "probably truncated or invalid."
    ),
)
D1_REASON_FOREIGN_TYPO = define(
    "r.d1.reason.foreign_typo",
    is_=(
        "Forliður „{prefix}“ líkist verkefnanúmeri safnsins „{near}“ en passar "
        "ekki; hugsanleg prentvilla eða tilvísun í annað verk."
    ),
    en=(
        "The prefix “{prefix}” resembles the set's project number “{near}” but "
        "does not match; a possible typo or a reference to another project."
    ),
)
D1_COUNT_ONCE = define("r.d1.count.once", is_="einu sinni", en="once")
D1_COUNT_N = define("r.d1.count.n", is_="{n} sinnum", en="{n} times")
D1_DETAIL_COMPLETENESS = define(
    "r.d1.detail.completeness",
    is_=(
        "{reason} Tilvísunin kemur fyrir {count} í safninu, á eftirfarandi "
        "blaði/blöðum: {pages}. Afhent teikningasafn er hluti af stærra "
        "verkefni; teikning sem vantar í afhendingu er ekki sjálfkrafa röng "
        "tilvísun og ekki hönnunarvilla. Hún er skráð sem skjalleg "
        "lokaupplýsing svo hana sé ekki hægt að gleyma."
    ),
    en=(
        "{reason} The reference occurs {count} in the set, on the following "
        "sheet(s): {pages}. The supplied drawing set is part of a larger "
        "project; a drawing missing from the delivery is not automatically a "
        "wrong reference and not a design error. It is recorded as "
        "document-completeness information so that it cannot be forgotten."
    ),
)
D1_DETAIL_QUALITY = define(
    "r.d1.detail.quality",
    is_=(
        "{reason} Tilvísunin kemur fyrir {count} í safninu, á eftirfarandi "
        "blaði/blöðum: {pages}. Túlkun er ekki staðfest; hvorki er fullyrt að "
        "teikningunni sé ábótavant né að um raunverulega villu sé að ræða."
    ),
    en=(
        "{reason} The reference occurs {count} in the set, on the following "
        "sheet(s): {pages}. The interpretation is not confirmed; it is not "
        "claimed either that the drawing is deficient or that there is a real "
        "error."
    ),
)
D1_ACTION_COMPLETENESS = define(
    "r.d1.action.completeness",
    is_=(
        "Staðfestu hvort teikningin er í öðrum hluta verkefnisins eða öðrum "
        "faggreinapakka. Ekki breyta tilvísuninni nema auðkennið sé sannanlega "
        "rangt."
    ),
    en=(
        "Confirm whether the drawing is in another part of the project or "
        "another discipline package. Do not change the reference unless the "
        "identifier is demonstrably wrong."
    ),
)
D1_ACTION_QUALITY = define(
    "r.d1.action.quality",
    is_=(
        "Athugaðu hvort teikningin er í öðru verkhönnunarsafni eða öðrum "
        "faggreinapakka, eða hvort auðkennið er rangt/stytt í "
        "heimildateikningunni."
    ),
    en=(
        "Check whether the drawing is in another design set or another "
        "discipline package, or whether the identifier is wrong/truncated in "
        "the source drawing."
    ),
)
D1_UNCERTAINTY = define(
    "r.d1.uncertainty",
    is_=(
        "Vantandi markteikning er ekki sjálfkrafa villa; tilvísun getur átt rétt "
        "á sér utan afhenta safnsins."
    ),
    en=(
        "A missing target drawing is not automatically an error; a reference may "
        "legitimately point outside the supplied set."
    ),
)

# ---------------------------------------------------------------------------
# R-E1 — duplicate drawing identity
# ---------------------------------------------------------------------------
E1_TITLE_DUPLICATE = define(
    "r.e1.title.duplicate",
    is_="Tvö blöð bera sama auðkenni teikningar",
    en="Two sheets carry the same drawing identity",
)
E1_SUMMARY_DUPLICATE = define(
    "r.e1.summary.duplicate",
    is_="{sheets} blöð bera auðkennið „{identifier}“.",
    en="{sheets} sheets carry the identifier “{identifier}”.",
)
E1_DETAIL_DUPLICATE = define(
    "r.e1.detail.duplicate",
    is_=(
        "Eftirfarandi blöð bera öll staðfærða auðkennið „{identifier}“: {pages}. "
        "Ef um er að ræða endurtekin blöð er það réttmætt, en bæði margin séu "
        "skoðuð."
    ),
    en=(
        "The following sheets all carry the normalized identifier "
        "“{identifier}”: {pages}. If these are repeated sheets that is "
        "legitimate, but both margins should be checked."
    ),
)
E1_DETAIL_UNKNOWN_PROJECTS = define(
    "r.e1.detail.unknown_projects",
    is_=(
        "Á {n} blöðum var verkefni ekki lesið; þau gætu tilheyrt öðru verkefni."
    ),
    en=(
        "On {n} sheets the project was not read; they could belong to another "
        "project."
    ),
)
E1_ACTION_DUPLICATE = define(
    "r.e1.action.duplicate",
    is_="Staðfestu hvort um endurtekningu eða auðkennisárekstur er að ræða.",
    en="Confirm whether this is a repetition or an identity conflict.",
)
E1_TITLE_SUBMISSION = define(
    "r.e1.title.submission",
    is_="Sama auðkenni í endurtekinni framsetningu sama skjals",
    en="The same identifier in a repeated presentation of one document",
)
E1_SUMMARY_SUBMISSION = define(
    "r.e1.summary.submission",
    is_=(
        "Auðkennið „{identifier}“ kemur fyrir á {sheets} blöðum sem líklega "
        "tilheyra sömu afhendingu (samantekt og/eða einstök blöð)."
    ),
    en=(
        "The identifier “{identifier}” appears on {sheets} sheets that probably "
        "belong to the same delivery (a compilation and/or individual sheets)."
    ),
)
E1_DETAIL_SUBMISSION = define(
    "r.e1.detail.submission",
    is_=(
        "Eftirfarandi blöð bera auðkennið „{identifier}“: {pages}. Þau koma úr "
        "{documents} aðskildum upprunaskrám með sama prentaða titil/mælikvarða"
    ),
    en=(
        "The following sheets carry the identifier “{identifier}”: {pages}. They "
        "come from {documents} separate source files with the same printed "
        "title/scale"
    ),
)
E1_DETAIL_SUBMISSION_REVISION = define(
    "r.e1.detail.submission_revision",
    is_="og sömu útgáfu ({revision})",
    en="and the same revision ({revision})",
)
E1_DETAIL_SUBMISSION_TAIL = define(
    "r.e1.detail.submission_tail",
    is_=(
        ". Þetta er skjalseining vegna endurtekinnar framsetningar, ekki "
        "sjálfstætt verkfræðilegt atvik og ekki staðfest auðkennisárekstur."
    ),
    en=(
        ". This is a document unit because of the repeated presentation, not an "
        "independent engineering incident and not a confirmed identity conflict."
    ),
)
E1_ACTION_SUBMISSION = define(
    "r.e1.action.submission",
    is_=(
        "Staðfestu að um samantekt og/eða endurtekin einstök blöð úr sama "
        "afhendingarsafni sé að ræða. Ef útgáfa eða titill er í raun ólíkur skal "
        "atvikið meðhöndlað sem venjulegan auðkennisárekstur."
    ),
    en=(
        "Confirm that this concerns a compilation and/or repeated individual "
        "sheets from the same delivery set. If the revision or title is in fact "
        "different, the case must be treated as an ordinary identity conflict."
    ),
)
E1_UNCERTAINTY_SUBMISSION = define(
    "r.e1.uncertainty.submission",
    is_=(
        "Flokkunin byggir á sama auðkenni, aðskildum upprunaskrám og samræmdum "
        "prentuðum titil/mælikvarða/útgáfu; hún útilokar enga skrá og breytir "
        "engri niðurstöðu."
    ),
    en=(
        "The classification rests on the same identifier, separate source files "
        "and consistent printed title/scale/revision; it excludes no file and "
        "changes no result."
    ),
)

# ---------------------------------------------------------------------------
# R-E2 — a reference resolves to more than one exact target drawing
# ---------------------------------------------------------------------------
E2_TITLE = define(
    "r.e2.title",
    is_="Tilvísun leysist í fleiri en eina nákvæma markteikningu",
    en="A reference resolves to more than one exact target drawing",
)
E2_SUMMARY = define(
    "r.e2.summary",
    is_="Tilvísun „{identifier}“ passar nákvæmlega við {sheets} blöð.",
    en="The reference “{identifier}” matches exactly {sheets} sheets.",
)
E2_DETAIL = define(
    "r.e2.detail",
    is_=(
        "Á blaðinu {path} leysist tilvísunin „{identifier}“ í {sheets} nákvæm "
        "markteikningsblöð: {targets}. Auðkennið er því ekki einkvæmt."
    ),
    en=(
        "On the sheet {path} the reference “{identifier}” resolves to {sheets} "
        "exact target drawings: {targets}. The identifier is therefore not "
        "unique."
    ),
)
E2_ACTION = define(
    "r.e2.action",
    is_="Staðfestu hvaða blað er rétta markteikningin.",
    en="Confirm which sheet is the correct target drawing.",
)

# ---------------------------------------------------------------------------
# R-F1 — a reciprocal section marker points back at another drawing
# ---------------------------------------------------------------------------
F1_TITLE = define(
    "r.f1.title",
    is_="Gagnkvæmt sniðmerki vísar á aðra teikningu",
    en="A reciprocal section marker points to another drawing",
)
F1_SUMMARY = define(
    "r.f1.summary",
    is_=(
        "Sniðmerki „{label}“ á {source} vísar á {target}, en ásýndin vísar sama "
        "merki til {back}."
    ),
    en=(
        "The section marker “{label}” on {source} points to {target}, but the "
        "elevation points the same marker to {back}."
    ),
)
F1_DETAIL = define(
    "r.f1.detail",
    is_=(
        "Grindarteikningin {source} vísar með sniðmerki „{label}“ á ásýndina "
        "{target}. Sú ásýnd ber hins vegar sama sniðmerki „{label}“ og vísar til "
        "{back} en ekki til baka á {source}. Athuga þarf hvort merkið á "
        "grindarteikningunni eða ásýndinni er rétt."
    ),
    en=(
        "The plan drawing {source} points with the section marker “{label}” to "
        "the elevation {target}. That elevation, however, carries the same "
        "section marker “{label}” and points to {back} and does not point back "
        "to {source}. It must be checked whether the marker on the plan drawing "
        "or on the elevation is correct."
    ),
)
F1_ACTION = define(
    "r.f1.action",
    is_=(
        "Berðu saman sniðmerkið á báðum teikningum og staðfestu hvort gagnkvæm "
        "merking er rétt."
    ),
    en=(
        "Compare the section marker on both drawings and confirm whether the "
        "reciprocal marking is correct."
    ),
)
F1_UNCERTAINTY = define(
    "r.f1.uncertainty",
    is_="Skortur á gagnkvæmu merki er ekki eitt sér sönnun um villu.",
    en="The absence of a reciprocal marker is not by itself proof of an error.",
)

# ---------------------------------------------------------------------------
# R-H1 — drawing-set identity convention
# ---------------------------------------------------------------------------
H1_TITLE = define(
    "r.h1.title",
    is_="Ósamræmi í auðkennavenju innan safns",
    en="Inconsistent identity convention within the set",
)
H1_SUMMARY = define(
    "r.h1.summary",
    is_="Auðkenni teikningar {identifier} fylgir ekki verkefna-/sniðvenju safnsins.",
    en="The drawing identity {identifier} does not follow the set's project/numbering convention.",
)
H1_DETAIL_STRUCTURE = define(
    "r.h1.detail.structure",
    is_=(
        "Blaðið {path} ber auðkennið {identifier}, sem hefur aðra uppbyggingu "
        "({parts} hlutar: {signature}) en meirihluti safnsins ({dominant_parts} "
        "hlutir: {dominant_signature})."
    ),
    en=(
        "The sheet {path} carries the identifier {identifier}, which has a "
        "different structure ({parts} components: {signature}) from the "
        "majority of the set ({dominant_parts} components: "
        "{dominant_signature})."
    ),
)
H1_DETAIL_PREFIX = define(
    "r.h1.detail.prefix",
    is_=(
        "Blaðið {path} ber auðkennið {identifier}, sem passar ekki við ríkjandi "
        "verkefnaforskeyti safnsins ({prefix}), þótt uppbyggingin sé sú sama og "
        "meirihlutans."
    ),
    en=(
        "The sheet {path} carries the identifier {identifier}, which does not "
        "match the set's dominant project prefix ({prefix}), although the "
        "structure is the same as the majority's."
    ),
)
H1_ACTION = define(
    "r.h1.action",
    is_="Staðfestu hvort auðkennið á blaðinu er rétt.",
    en="Confirm whether the identity on the sheet is correct.",
)

# ---------------------------------------------------------------------------
# R-D2 — OCR documentary reference needing reviewer confirmation
# ---------------------------------------------------------------------------
D2_TITLE = define(
    "r.d2.title",
    is_="Staðfesta þarf OCR-tilvísun úr skönnuðu blaði",
    en="An OCR reference from a scanned sheet needs confirmation",
)
D2_SUMMARY = define(
    "r.d2.summary",
    is_=(
        "OCR-athuganir á {pages} skönnuðum blaðsíðum vísa í prentaða tilvísun "
        "„{code}“; markteikningin er í safninu ({target})."
    ),
    en=(
        "OCR observations on {pages} scanned pages point to the printed "
        "reference “{code}”; the target drawing is in the set ({target})."
    ),
)
D2_DETAIL = define(
    "r.d2.detail",
    is_=(
        "Tilvísunin „{code}“ fannst {observations} sinnum með skýrri "
        "tilvísunarorðsmerkingu á {pages} ólíkum blaðsíðum: {source_list}. Hún "
        "passar við eina innflutta teikningu ({target}), en auðkenni "
        "markteikningarinnar er {authority}-heimild, ekki native-heimild. Þetta "
        "er beiðni um yfirferð á prentuðu tilvísuninni; hvorki er fullyrt að "
        "hún sé röng né að um vantar teikningu sé að ræða."
    ),
    en=(
        "The reference “{code}” was found {observations} times with an explicit "
        "reference cue on {pages} distinct pages: {source_list}. It matches one "
        "imported drawing ({target}), but the target drawing's identity is "
        "{authority} authority, not native authority. This is a request to "
        "review the printed reference; it is not claimed either that it is "
        "wrong or that a drawing is missing."
    ),
)
D2_ACTION = define(
    "r.d2.action",
    is_=(
        "Opnaðu blaðsíðurnar, berðu saman prentaða tilvísunina við "
        "markteikninguna og staðfestu hvort hún er rétt túlkuð. Ef tilvísunin er "
        "ekki rétt er hún ekki notuð sem samskiptagagn."
    ),
    en=(
        "Open the pages, compare the printed reference with the target drawing "
        "and confirm whether it is interpreted correctly. If the reference is "
        "not correct it is not used as correspondence data."
    ),
)
D2_UNCERTAINTY = define(
    "r.d2.uncertainty",
    is_=(
        "OCR-texti er ekki sjálfstæð vottuð heimild; auðkenni "
        "markteikningarinnar getur einnig verið OCR-stutt. Þetta er "
        "yfirferðarbeiðni, ekki staðfest villa eða vantar teikning."
    ),
    en=(
        "OCR text is not an independently certified source; the target "
        "drawing's identity may also be OCR-derived. This is a review request, "
        "not a confirmed error or a missing drawing."
    ),
)
