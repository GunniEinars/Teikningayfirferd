"""Drawing-set package review group text (EV-15B-1c, computed on read)."""
from __future__ import annotations

from .core import define

DSR_TITLE_INCOMPLETE = define(
    "dsr.title.incomplete",
    is_="Ófullnægjandi auðkenni: {target}",
    en="Incomplete identifier: {target}",
)
DSR_TITLE_AMBIGUOUS = define(
    "dsr.title.ambiguous",
    is_="Tvírætt mark: {target}",
    en="Ambiguous target: {target}",
)
DSR_TITLE_TARGET_RESOLUTION = define(
    "dsr.title.target_resolution",
    is_="Markaupplausn ófullnægjandi: {target}",
    en="Target resolution insufficient: {target}",
)
DSR_TITLE_TARGET_VIEW = define(
    "dsr.title.target_view",
    is_="{target} · hringmerki {labels}",
    en="{target} · marker {labels}",
)
DSR_TITLE_SOURCE = define(
    "dsr.title.source",
    is_="Uppruni: {source}",
    en="Source: {source}",
)
DSR_TITLE_REVISION = define(
    "dsr.title.revision", is_="{target} · útgáfa", en="{target} · revision"
)
DSR_TITLE_AMBIGUOUS_VIEW = define(
    "dsr.title.ambiguous_view", is_="{target} · tvíræð sýn", en="{target} · ambiguous view"
)
DSR_TITLE_UNRESOLVED = define(
    "dsr.title.unresolved", is_="{target} · óleyst", en="{target} · unresolved"
)
DSR_TITLE_PLAIN = define(
    "dsr.title.plain", is_="{target}", en="{target}"
)
DSR_TITLE_VARIANT = define(
    "dsr.title.variant", is_="{target} -> {variant}", en="{target} -> {variant}"
)

# -- summaries ---------------------------------------------------------------
DSR_SUMMARY_NOT_SUPPLIED = define(
    "dsr.summary.not_supplied",
    is_=(
        "Prentuð tilvísun bendir á {target}. Engin skráð teikning í pakkanum ber "
        "þetta auðkenni. {occurrences} tilvísun(ar) frá {sources} "
        "upprunateikningu(m). Þetta er pakkaathugun, ekki fullyrðing um að skjalið "
        "vanti eða að hönnun sé röng."
    ),
    en=(
        "The printed reference points to {target}. No recorded drawing in the package "
        "carries this identifier. {occurrences} reference(s) from {sources} source "
        "drawing(s). This is a package observation, not a claim that the document is "
        "missing or that the design is wrong."
    ),
)
DSR_SUMMARY_VARIANT = define(
    "dsr.summary.variant",
    is_=(
        "Prentuð tilvísun bendir á {target}. Þetta nákvæma auðkenni er ekki í "
        "pakkanum, en {multiple} til; {variant} er að öllu leyti eins nema einn "
        "hluti. Staðfesta þarf hvort um sama skjal er að ræða."
    ),
    en=(
        "The printed reference points to {target}. This exact identifier is not in the "
        "package, but {multiple} exists; {variant} is identical in every respect "
        "except one part. It must be confirmed whether this is the same document."
    ),
)
DSR_SUMMARY_OUTSIDE = define(
    "dsr.summary.outside",
    is_=(
        "Prentuð tilvísun bendir á {target}, sem ber annað verk- eða lotuauðkenni en "
        "aðalteikningar pakkans. {variant} er til með sama endingarhluta, en ekki er "
        "hægt að fullyrða að um sama skjal eða skylt fylgiskjal sé að ræða."
    ),
    en=(
        "The printed reference points to {target}, which carries another project or "
        "batch identifier than the package's main drawings. {variant} exists with the "
        "same ending, but it cannot be stated that this is the same document or a "
        "related attachment."
    ),
)
DSR_SUMMARY_INCOMPLETE = define(
    "dsr.summary.incomplete",
    is_=(
        "Prentaða auðkennið {target} er of stutt til að vera einkvæmt. Það passar við "
        "fleiri en eitt skráð auðkenni og ekkert mark er valið án frekari sönnunar."
    ),
    en=(
        "The printed identifier {target} is too short to be unique. It matches more "
        "than one recorded identifier and no target is chosen without further "
        "evidence."
    ),
)
DSR_SUMMARY_AMBIGUOUS = define(
    "dsr.summary.ambiguous",
    is_=(
        "Prentaða auðkennið {target} passar við fleiri en eina skráða teikningu. "
        "Ekkert mark er valið án frekari sönnunar."
    ),
    en=(
        "The printed identifier {target} matches more than one recorded drawing. No "
        "target is chosen without further evidence."
    ),
)
DSR_SUMMARY_TARGET_RESOLUTION = define(
    "dsr.summary.target_resolution",
    is_=(
        "Upplausn markteikningar fyrir {target} er ófullnægjandi eða ókláruð. "
        "{occurrences} tilvísun(ar) frá {sources} upprunateikningu(m) eru varðveittar "
        "sem opin rýnispurning. Ekki er hægt að fullyrða að markið sé í pakkanum eða "
        "utan hans."
    ),
    en=(
        "The resolution of the target drawing for {target} is insufficient or "
        "unfinished. {occurrences} reference(s) from {sources} source drawing(s) are "
        "kept as an open review question. It cannot be stated whether the target is "
        "inside or outside the package."
    ),
)
DSR_SUMMARY_TARGET_VIEW = define(
    "dsr.summary.target_view",
    is_=(
        "Markteikningin {target} er í pakkanum. Engin einkvæm prentuð sýn passaði við "
        "hringmerki {labels}. {occurrences} tilvísun(ar) frá {sources} "
        "upprunateikningu(m). Þetta er ekki sönnun um að sýnin vanti."
    ),
    en=(
        "The target drawing {target} is in the package. No unique printed view matched "
        "the marker {labels}. {occurrences} reference(s) from {sources} source "
        "drawing(s). This is not proof that the view is missing."
    ),
)
DSR_SUMMARY_SOURCE_VIEW = define(
    "dsr.summary.source_view",
    is_=(
        "Hringtenging á {source} fannst, en ekki tókst að tengja hana afmarkaðri sýn "
        "á upprunablaðinu.{targets} {occurrences} tilvísun(ar) eru varðveittar sem "
        "opnar rýnispurningar."
    ),
    en=(
        "A callout on {source} was found, but it could not be linked to a bounded view "
        "on the source sheet.{targets} {occurrences} reference(s) are kept as open "
        "review questions."
    ),
)
DSR_SUMMARY_REVISION = define(
    "dsr.summary.revision",
    is_=(
        "Ekki tókst að staðfesta útgáfusamræmi fyrir {target}. Útgáfuheimild þarf úr "
        "prentuðum gögnum eða teikningalista."
    ),
    en=(
        "Revision consistency for {target} could not be confirmed. Revision authority "
        "is needed from printed data or a drawing list."
    ),
)
DSR_SUMMARY_AMBIGUOUS_VIEW = define(
    "dsr.summary.ambiguous_view",
    is_=(
        "Sýnartenging fyrir {target} passar við fleiri en eina mögulega sýn eða "
        "merking hennar er ófullnægjandi."
    ),
    en=(
        "The view link for {target} matches more than one possible view, or its "
        "meaning is insufficient."
    ),
)
DSR_SUMMARY_UNRESOLVED = define(
    "dsr.summary.unresolved",
    is_=(
        "Sýnartenging fyrir {target} var ekki leyst með núverandi sönnunargögnum og er "
        "varðveitt sem opin rýnispurning."
    ),
    en=(
        "The view link for {target} was not resolved with the available evidence and "
        "is kept as an open review question."
    ),
)
DSR_TARGETS_MULTI = define(
    "dsr.summary.source_view.targets",
    is_=" {target_count} markteikningar koma við sögu.",
    en=" {target_count} target drawings are involved.",
)
DSR_VARIANT_ONE = define(
    "dsr.variant.one", is_="eitt skráð eintak er", en="one recorded copy is"
)
DSR_VARIANT_MULTIPLE = define(
    "dsr.variant.multiple",
    is_="eitt eða fleiri skráð eintök eru",
    en="one or more recorded copies are",
)
DSR_VARIANT_FALLBACK = define(
    "dsr.variant.fallback", is_="mögulegt eintak", en="possible copy"
)

# -- checked -----------------------------------------------------------------
DSR_CHECKED_IDENTIFIERS = define(
    "dsr.checked.identifiers",
    is_=(
        "Borið saman við skráð auðkenni allra teikninga í pakkanum; nákvæmt auðkenni "
        "{target} fannst ekki."
    ),
    en=(
        "Compared with the recorded identifiers of every drawing in the package; the "
        "exact identifier {target} was not found."
    ),
)
DSR_CHECKED_INCOMPLETE = define(
    "dsr.checked.incomplete",
    is_=(
        "Talið að auðkennið hafi {segments} hluta en full auðkenni pakkans hafa fleiri; "
        "leitað var að samsvarandi forskeyti."
    ),
    en=(
        "The identifier is taken to have {segments} parts while full package "
        "identifiers have more; a matching prefix was searched for."
    ),
)
DSR_CHECKED_AMBIGUOUS = define(
    "dsr.checked.ambiguous",
    is_=(
        "Leitað var að einkvæmu auðkenni í skráðum teikningum pakkans; fleiri en ein "
        "teikning passar."
    ),
    en=(
        "A unique identifier was searched for among the recorded drawings of the "
        "package; more than one drawing matches."
    ),
)
DSR_CHECKED_TARGET_RESOLUTION = define(
    "dsr.checked.target_resolution",
    is_=(
        "Reynt var að leysa prentaða auðkennið í skráðum teikningum pakkans, en "
        "upplausnin er ófullnægjandi eða ókláruð."
    ),
    en=(
        "The printed identifier was resolved against the recorded drawings of the "
        "package, but the resolution is insufficient or unfinished."
    ),
)
DSR_CHECKED_TARGET_VIEW = define(
    "dsr.checked.target_view",
    is_=(
        "Markteikning fannst. Leitað var að prentaðri sýnarfyrirsögn sem passar við "
        "hringmerkinguna; engin einkvæm fyrirsögn fannst."
    ),
    en=(
        "The target drawing was found. A printed view heading matching the marker was "
        "searched for; no unique heading was found."
    ),
)
DSR_CHECKED_SOURCE_VIEW = define(
    "dsr.checked.source_view",
    is_=(
        "Reynt var að tengja hringtenginguna við afmarkaða prentaða sýn á "
        "upprunablaðinu; engin ótvíræð sýn fannst."
    ),
    en=(
        "The callout was linked to a bounded printed view on the source sheet; no "
        "unambiguous view was found."
    ),
)
DSR_CHECKED_REVISION = define(
    "dsr.checked.revision",
    is_="Bornar voru saman prentaðar útgáfur uppruna og marks.",
    en="The printed revisions of the source and target were compared.",
)
DSR_CHECKED_AMBIGUOUS_VIEW = define(
    "dsr.checked.ambiguous_view",
    is_="Bornar voru saman allar mögulegar prentaðar sýnir á markblaðinu.",
    en="All possible printed views on the target sheet were compared.",
)
DSR_CHECKED_UNRESOLVED = define(
    "dsr.checked.unresolved",
    is_="Reynt var að leysa sýnartenginguna úr vistuðum sönnunargögnum.",
    en="The view link was resolved from the stored evidence.",
)

# -- resolve with ------------------------------------------------------------
DSR_RESOLVE_NOT_SUPPLIED = define(
    "dsr.resolve.not_supplied",
    is_=(
        "Viðeigandi teikning úr skilaskrá eða staðfesting á að {target} sé utan "
        "pakkans. Teikningalisti eða útsendingarskrá þarf til að ákvarða hvort hún sé "
        "skilyrt fylgiskjal."
    ),
    en=(
        "The relevant drawing from a submission register, or confirmation that "
        "{target} is outside the package. A drawing list or transmission record is "
        "needed to decide whether it is a conditional attachment."
    ),
)
DSR_RESOLVE_VARIANT = define(
    "dsr.resolve.variant",
    is_=(
        "Staðfesting á réttu auðkenni úr teikningalisti eða skilaskrá; bera saman "
        "prentaða tilvísun og {variant}."
    ),
    en=(
        "Confirmation of the correct identifier from a drawing list or submission "
        "register; compare the printed reference with {variant}."
    ),
)
DSR_RESOLVE_OUTSIDE = define(
    "dsr.resolve.outside",
    is_=(
        "Teikningalisti eða skilaskrá sem staðfestir verk- og lotuauðkenni. Ekkert "
        "skjal er sjálfgefið talið utan pakkans án slíkrar heimildar."
    ),
    en=(
        "A drawing list or submission register confirming the project and batch "
        "identifier. No document is taken to be outside the package by default "
        "without such authority."
    ),
)
DSR_RESOLVE_INCOMPLETE = define(
    "dsr.resolve.incomplete",
    is_=(
        "Heildarauðkenni teikningar (verk-, lotu- og blaðnúmer) eða teikningalisti sem "
        "leysir hvaða skjal er átt við."
    ),
    en=(
        "The complete drawing identifier (project, batch and sheet number) or a "
        "drawing list that resolves which document is meant."
    ),
)
DSR_RESOLVE_AMBIGUOUS = define(
    "dsr.resolve.ambiguous",
    is_="Teikningalisti eða skýrara prentað auðkenni sem velur eitt mark.",
    en="A drawing list or a clearer printed identifier that selects one target.",
)
DSR_RESOLVE_TARGET_RESOLUTION = define(
    "dsr.resolve.target_resolution",
    is_=(
        "Heildarauðkenni og áreiðanleg upplausn markteikningar úr teikningalista eða "
        "skilaskrá."
    ),
    en=(
        "The complete identifier and a reliable resolution of the target drawing from "
        "a drawing list or submission register."
    ),
)
DSR_RESOLVE_TARGET_VIEW = define(
    "dsr.resolve.target_view",
    is_=(
        "Staðfesting á því hvar deilið er prentað (blað og sýn) eða skýrari fyrirsögn "
        "á markblaðinu. Deilaskrá eða teikningalisti getur einnig leyst hvort sýnin er "
        "á öðru blaði."
    ),
    en=(
        "Confirmation of where the detail is printed (sheet and view) or a clearer "
        "heading on the target sheet. A detail register or drawing list can also "
        "resolve whether the view is on another sheet."
    ),
)
DSR_RESOLVE_SOURCE_VIEW = define(
    "dsr.resolve.source_view",
    is_=(
        "Stækkun eða skoðun upprunateikningar sem sýnir hvaða prentaða sýn "
        "hringtengingin tilheyrir; engin fjarlægðarágiskun er notuð."
    ),
    en=(
        "An enlargement or inspection of the source drawing showing which printed view "
        "the callout belongs to; no distance guessing is used."
    ),
)
DSR_RESOLVE_REVISION = define(
    "dsr.resolve.revision",
    is_="Prentuð útgáfumerking beggja blaða eða útgáfulisti verkefnisins.",
    en="The printed revision marking of both sheets or the project's revision list.",
)
DSR_RESOLVE_UNRESOLVED = define(
    "dsr.resolve.unresolved",
    is_="Viðbótarsönnun úr teikningalista, prentaðri sýn eða skilaskrá.",
    en="Additional evidence from a drawing list, a printed view or a submission register.",
)

# -- reasons -----------------------------------------------------------------
DSR_REASON = {
    "target_drawing_absent": define(
        "dsr.reason.target_drawing_absent",
        is_="Auðkennið er ekki meðal skráðra teikninga í pakkanum.",
        en="The identifier is not among the recorded drawings in the package.",
    ),
    "target_drawing_ambiguous": define(
        "dsr.reason.target_drawing_ambiguous",
        is_="Auðkennið passar við fleiri en eina skráða teikningu.",
        en="The identifier matches more than one recorded drawing.",
    ),
    "target_drawing_unresolved": define(
        "dsr.reason.target_drawing_unresolved",
        is_="Markteikningin var ekki leyst úr vistuðum gögnum.",
        en="The target drawing was not resolved from the stored data.",
    ),
    "no_printed_view_label_match": define(
        "dsr.reason.no_printed_view_label_match",
        is_="Engin prentuð fyrirsögn á markblaðinu passar við hringmerkinguna.",
        en="No printed heading on the target sheet matches the marker.",
    ),
    "target_heading_bbox_missing": define(
        "dsr.reason.target_heading_bbox_missing",
        is_=(
            "Fyrirsögn marksýnar hefur ekki staðfestan texta-hólf og er því ekki "
            "notuð sem staðbundin sönnun."
        ),
        en=(
            "The target view heading has no confirmed text box and is therefore not "
            "used as located evidence."
        ),
    ),
    "bare_target_marker_bubble": define(
        "dsr.reason.bare_target_marker_bubble",
        is_=(
            "Fyrirsögnin er aðeins hringmerki án nálægrar prentaðrar titils eða "
            "stærðartákningar; hún getur verið hringtenging, ekki deilifyrirsögn."
        ),
        en=(
            "The heading is only a marker without a nearby printed title or size "
            "callout; it may be a callout, not a detail heading."
        ),
    ),
    "source_view_unresolved": define(
        "dsr.reason.source_view_unresolved",
        is_=(
            "Hringtengingin liggur ekki innan afmarkaðrar sýnar og var ekki tengd með "
            "fjarlægðarágiskun."
        ),
        en=(
            "The callout does not lie within a bounded view and was not linked by "
            "distance guessing."
        ),
    ),
    "source_target_revision_mismatch": define(
        "dsr.reason.source_target_revision_mismatch",
        is_="Prentuð útgáfa uppruna og marks er ekki sú sama.",
        en="The printed revision of the source and target is not the same.",
    ),
    "target_view_unresolved": define(
        "dsr.reason.target_view_unresolved",
        is_="Marksýn var ekki leyst með öruggum hætti.",
        en="The target view was not resolved reliably.",
    ),
    "target_view_ambiguous": define(
        "dsr.reason.target_view_ambiguous",
        is_="Fleiri en ein marksýn passar við hringmerkinguna.",
        en="More than one target view matches the marker.",
    ),
    "not_a_printed_callout": define(
        "dsr.reason.not_a_printed_callout",
        is_="Textinn er ekki prentuð hringtenging með markteikningu.",
        en="The text is not a printed callout with a target drawing.",
    ),
}
DSR_REASON_EMPTY = define(
    "dsr.reason.empty",
    is_="Nákvæm ástæða er ekki skráð.",
    en="The exact reason is not recorded.",
)
DSR_REASON_UNKNOWN = define(
    "dsr.reason.unknown",
    is_="Nákvæm tæknileg ástæða er skráð í reitnum hér fyrir neðan.",
    en="The exact technical reason is recorded in the field below.",
)

# EV-15B-2: category titles and descriptions shown by Results. They were static
# Icelandic dictionaries; the Icelandic text is unchanged and English is additive.
DSR_CATEGORY_TITLES = {
    "referenced_target_not_supplied": define(
        "dsr.category.not_supplied.title",
        is_="Vísað í teikningu sem er ekki í pakkanum",
        en="Reference to a drawing that is not in the package",
    ),
    "referenced_identifier_variant_supplied": define(
        "dsr.category.identifier_variant.title",
        is_="Auðkenni passar við annað eintak í pakkanum",
        en="Identifier matches another copy in the package",
    ),
    "referenced_outside_project_series": define(
        "dsr.category.outside_project.title",
        is_="Vísað utan verkþáttar eða pakka",
        en="Reference outside the work package or package",
    ),
    "incomplete_reference_identifier": define(
        "dsr.category.incomplete_identifier.title",
        is_="Ófullnægjandi auðkenni tilvísunar",
        en="Insufficient reference identifier",
    ),
    "ambiguous_target_drawing": define(
        "dsr.category.ambiguous_target.title",
        is_="Tvírætt markauðkenni",
        en="Ambiguous target identifier",
    ),
    "target_resolution_incomplete": define(
        "dsr.category.target_resolution.title",
        is_="Markaupplausn ófullnægjandi",
        en="Target resolution insufficient",
    ),
    "target_view_not_located": define(
        "dsr.category.target_view.title",
        is_="Markteikning til, marksýn fannst ekki",
        en="Target drawing present, target view not found",
    ),
    "source_view_not_grounded": define(
        "dsr.category.source_view.title",
        is_="Upprunasýn óstaðfest",
        en="Source view not confirmed",
    ),
    "revision_authority_unresolved": define(
        "dsr.category.revision.title",
        is_="Útgáfuheimild óstaðfest",
        en="Revision authority not confirmed",
    ),
    "ambiguous_view_relationship": define(
        "dsr.category.ambiguous_view.title",
        is_="Tvíræð sýnartenging",
        en="Ambiguous view relationship",
    ),
    "unresolved_view_relationship": define(
        "dsr.category.unresolved_view.title",
        is_="Óleyst sýnartenging",
        en="Unresolved view relationship",
    ),
}

DSR_LIMIT_MISSING_NOT_PROOF = define(
    "dsr.limit.missing_not_proof",
    is_=(
        "Fjarvera teikningar í pakkanum er ekki sönnun um að henni vanti í "
        "skilaskrá eða að hönnun sé röng."
    ),
    en=(
        "The absence of a drawing from the package is not proof that it is "
        "missing from a submittal list or that the design is wrong."
    ),
)
DSR_LIMIT_VIEW_NOT_PROOF = define(
    "dsr.limit.view_not_proof",
    is_=(
        "Marksýn sem fannst ekki með núverandi sýnargreiningu er ekki sönnun "
        "um að sýnin sé ekki prentuð á blaðinu."
    ),
    en=(
        "A target view that was not found with the current view analysis is not "
        "proof that the view is not printed on the sheet."
    ),
)
DSR_LIMIT_NO_REGISTER = define(
    "dsr.limit.no_register",
    is_=(
        "Engin teikningalisti eða skilaskrá lá fyrir; því er hvorki staðfest að "
        "tilvísun sé skilyrt fylgiskjal né að hún sé óskylt."
    ),
    en=(
        "No drawing register or submittal list was available; therefore it is "
        "neither confirmed that a reference is a required attachment nor that "
        "it is unrelated."
    ),
)
DSR_LIMIT_EVIDENCE_SCOPE = define(
    "dsr.limit.evidence_scope",
    is_=(
        "Greiningin byggir á vistuðum prentuðum auðkennum og sýnarsönnunargögnum; "
        "hún les ekki efnisinnihald teikninga og býr ekki til samanburð."
    ),
    en=(
        "The analysis rests on stored printed identifiers and view evidence; it "
        "does not read the drawing content and does not create a comparison."
    ),
)
DSR_LIMIT_UNREVIEWED = define(
    "dsr.limit.unreviewed",
    is_="Niðurstöður eru órýndar af verkfræðingi; review_status er unreviewed.",
    en="The results have not been reviewed by an engineer; review_status is unreviewed.",
)
DSR_LIMIT_SCOPE = define(
    "dsr.limit.scope",
    is_=(
        "Greiningin nær yfir {supplied} skráðar teikningar "
        "í þessum pakka; aðrar faggreinar eru óstaðfestar."
    ),
    en=(
        "The analysis covers {supplied} registered drawings in this package; "
        "other disciplines are not confirmed."
    ),
)

DSR_CATEGORY_DESCRIPTIONS = {
    "referenced_target_not_supplied": define(
        "dsr.category.not_supplied.description",
        is_=(
            "Prentað auðkenni er ekki að finna meðal skráðra teikninga í "
            "pakkanum. Þetta er staðfest pakkaathugun, ekki fullyrðing um að "
            "teikningunni vanti eða að hönnun sé röng."
        ),
        en=(
            "The printed identifier is not found among the registered drawings "
            "in the package. This is a confirmed package observation, not an "
            "assertion that the drawing is missing or that the design is wrong."
        ),
    ),
    "referenced_identifier_variant_supplied": define(
        "dsr.category.identifier_variant.description",
        is_=(
            "Nákvæmlega prentaða auðkennið er ekki í pakkanum, en eitt skráð "
            "eintak er að öllu leyti eins nema einn hluti auðkennisins. Staðfesta "
            "þarf hvort um sama skjal er að ræða."
        ),
        en=(
            "The exactly printed identifier is not in the package, but one "
            "registered copy is identical in every respect except one part of "
            "the identifier. It must be confirmed whether this is the same "
            "document."
        ),
    ),
    "referenced_outside_project_series": define(
        "dsr.category.outside_project.description",
        is_=(
            "Prentaða auðkennið ber annað verk- eða lotuauðkenni en aðalteikningar "
            "pakkans. Ekki er hægt að fullyrða að teikningin eigi að fylgja þessum "
            "pakka; teikningalisti eða skilaskrá þarf til."
        ),
        en=(
            "The printed identifier carries a different project or batch "
            "identifier than the package's main drawings. It cannot be asserted "
            "that the drawing belongs with this package; a drawing register or "
            "submittal list is required."
        ),
    ),
    "incomplete_reference_identifier": define(
        "dsr.category.incomplete_identifier.description",
        is_=(
            "Prentaða auðkennið er of stutt til að vera einkvæmt og passar við "
            "fleiri en eitt skráð auðkenni. Heildarauðkenni þarf til að leysa "
            "tilvísunina."
        ),
        en=(
            "The printed identifier is too short to be unique and matches more "
            "than one registered identifier. The full identifier is required to "
            "resolve the reference."
        ),
    ),
    "ambiguous_target_drawing": define(
        "dsr.category.ambiguous_target.description",
        is_=(
            "Prentaða auðkennið passar við fleiri en eina skráða teikningu. "
            "Ekkert mark er valið án frekari sönnunar."
        ),
        en=(
            "The printed identifier matches more than one registered drawing. "
            "No target is selected without further evidence."
        ),
    ),
    "target_resolution_incomplete": define(
        "dsr.category.target_resolution.description",
        is_=(
            "Upplausn markteikningar er ófullnægjandi eða ókláruð. Ekki er hægt "
            "að fullyrða að markteikningin sé í pakkanum eða utan hans."
        ),
        en=(
            "The target drawing resolution is insufficient or unfinished. It "
            "cannot be asserted whether the target drawing is inside or outside "
            "the package."
        ),
    ),
    "target_view_not_located": define(
        "dsr.category.target_view.description",
        is_=(
            "Markteikningin er í pakkanum, en engin einkvæm prentuð sýn á henni "
            "passaði við hringmerkinguna. Þetta er ekki sönnun um að sýnin vanti."
        ),
        en=(
            "The target drawing is in the package, but no unique printed view on "
            "it matched the marker. This is not proof that the view is missing."
        ),
    ),
    "source_view_not_grounded": define(
        "dsr.category.source_view.description",
        is_=(
            "Prentuð hringtenging fannst, en ekki tókst að tengja hana afmarkaðri "
            "sýn á upprunablaðinu án ágiskunar."
        ),
        en=(
            "A printed callout was found, but it could not be linked to a bounded "
            "view on the source sheet without guessing."
        ),
    ),
    "revision_authority_unresolved": define(
        "dsr.category.revision.description",
        is_=(
            "Ekki tókst að staðfesta útgáfusamræmi milli uppruna og marks. "
            "Útgáfuheimild þarf að koma úr prentuðum gögnum eða teikningalista."
        ),
        en=(
            "Revision consistency between the source and the target could not be "
            "confirmed. Revision authority must come from printed data or a "
            "drawing register."
        ),
    ),
    "ambiguous_view_relationship": define(
        "dsr.category.ambiguous_view.description",
        is_=(
            "Sýnartengingin passar við fleiri en eina mögulega sýn eða merking "
            "hennar er ófullnægjandi."
        ),
        en=(
            "The view relationship matches more than one possible view, or its "
            "marking is insufficient."
        ),
    ),
    "unresolved_view_relationship": define(
        "dsr.category.unresolved_view.description",
        is_=(
            "Sýnartengingin var ekki leyst með núverandi sönnunargögnum og er "
            "varðveitt sem opin rýnispurning."
        ),
        en=(
            "The view relationship was not resolved with the current evidence "
            "and is preserved as an open review question."
        ),
    ),
}
