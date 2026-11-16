"""Catalogue: assistant overview answer and its shared fragments (EV-15B-4b).

Icelandic templates are the former f-strings of ``review_assistant._overview_answer``,
``_scope_prefix``, ``_scope_warnings``, ``_comparison_breakdown_text`` and
``_comparison_claim_qualifier``, byte for byte (the golden test
``tests/test_ev15b4b_assistant_english.py`` proves it). English presents the same facts
with the same hedges; every "does not confirm / not a confirmed defect / requires review"
keeps its force. Optional fragments carry their own leading space, exactly like the
f-strings they replace.
"""
from __future__ import annotations

from .core import define

# --- scope prefix ----------------------------------------------------------
PREFIX_DRAWING = define(
    "aov.prefix.drawing",
    is_="Fyrir teikningu {label}: ",
    en="For drawing {label}: ",
)
PREFIX_MARK = define(
    "aov.prefix.mark",
    is_="Fyrir auðkennið {label}: ",
    en="For identifier {label}: ",
)

# --- payload warnings ------------------------------------------------------
WARN_STALE = define(
    "aov.warn.stale",
    is_=(
        "ATHUGIÐ: upprunateikningar hafa breyst, horfið eða eru ekki læsilegar "
        "eftir greininguna. Niðurstöðurnar hér eru varðveittar sögulegar "
        "niðurstöður og staðfesta ekki núverandi skrár."
    ),
    en=(
        "NOTE: the source drawings have changed, disappeared or are unreadable "
        "after the analysis. The results here are preserved historical results "
        "and do not confirm the current files."
    ),
)
WARN_VERIFICATION = define(
    "aov.warn.verification",
    is_=(
        "ATHUGIÐ: ekki tókst að sannreyna að upprunateikningar séu óbreyttar. "
        "Vélræn staðfesting er felld niður þar til sannreyning tekst."
    ),
    en=(
        "NOTE: it could not be verified that the source drawings are unchanged. "
        "Mechanical confirmation is withdrawn until verification succeeds."
    ),
)
WARN_RUN_STATUS = define(
    "aov.warn.run_status",
    is_="Athugið: keyrslan er ekki í lokastöðu (staða: {status}).",
    en="Note: the run is not in a final state (status: {status}).",
)

# --- overview: findings and comparisons ------------------------------------
TOTAL_NONE = define(
    "aov.total.none",
    is_="Engar athugasemdir eru skráðar í þessari yfirferð.",
    en="No findings are recorded in this review.",
)
TOTAL_ONE = define(
    "aov.total.one",
    is_=(
        "Í yfirferðinni er 1 skráð athugasemd. Í gildandi niðurstöðu: {current}. "
        "Eldri/úreltar: {stale}. Staða í gildandi niðurstöðu: {pending} "
        "óyfirfarin, {accepted} samþykkt, {rejected} hafnað."
    ),
    en=(
        "The review has 1 recorded finding. In the current result: {current}. "
        "Older/stale: {stale}. Status in the current result: {pending} "
        "unreviewed, {accepted} accepted, {rejected} rejected."
    ),
)
TOTAL_MANY = define(
    "aov.total.many",
    is_=(
        "Í yfirferðinni eru {total} skráðar athugasemdir. Í gildandi niðurstöðu: "
        "{current}. Eldri/úreltar: {stale}. Staða í gildandi niðurstöðu: {pending} "
        "óyfirfarnar, {accepted} samþykktar, {rejected} hafnaðar."
    ),
    en=(
        "The review has {total} recorded findings. In the current result: "
        "{current}. Older/stale: {stale}. Status in the current result: {pending} "
        "unreviewed, {accepted} accepted, {rejected} rejected."
    ),
)
GROUPS = define(
    "aov.groups",
    is_=(
        "Þau byggja á {distinct} aðgreindum yfirferðarmálum; {total} tilvik eru "
        "endurtekin framsetning sömu atriða, ekki sjálfstæð hönnunarvilla hvert "
        "um sig."
    ),
    en=(
        "They rest on {distinct} distinct review issues; {total} occurrences are "
        "repeated presentations of the same item, not each an independent design "
        "error."
    ),
)
COMPILED = define(
    "aov.compiled",
    is_=(
        "Að minnsta kosti ein upprunaskrá er líklega samantekt eða endurtekin "
        "framsetning og er ekki útilokuð sjálfkrafa."
    ),
    en=(
        "At least one source file is probably a compilation or repeated "
        "presentation and is not automatically excluded."
    ),
)
COMPARISONS_NONE = define(
    "aov.comparisons.none",
    is_="Engir samanburðir eru skráðir í gildandi niðurstöðu.",
    en="No comparisons are recorded in the current result.",
)
COMPARISONS_STALE = define(
    "aov.comparisons.stale",
    is_=(
        "{stale} eldri samanburðarfærslur eru varðveittar sem saga en teljast "
        "ekki með í gildandi niðurstöðu."
    ),
    en=(
        "{stale} older comparison records are preserved as history but are not "
        "counted in the current result."
    ),
)
COMPARISONS_ONE = define(
    "aov.comparisons.one",
    is_="Skráður er 1 samanburður: {breakdown}.",
    en="1 comparison is recorded: {breakdown}.",
)
COMPARISONS_MANY = define(
    "aov.comparisons.many",
    is_="Skráðir eru {n} samanburðir: {breakdown}.",
    en="{n} comparisons are recorded: {breakdown}.",
)

# --- overview: coverage line and its blocks -------------------------------
COVERAGE = define(
    "aov.coverage.line",
    is_="Þekja: {label} ({pages}).",
    en="Coverage: {label} ({pages}).",
)
GRID_QUAL_INDEPENDENT = define(
    "aov.grid.qual_independent",
    is_="{n} gildisfrjálsra hnitnetssamsvarana",
    en="{n} value-independent grid-system correspondences",
)
GRID_QUAL_CONFIRMED = define(
    "aov.grid.qual_confirmed",
    is_="{n} staðfestra hnitnetssamsvarana",
    en="{n} confirmed grid-system correspondences",
)
GRID_DIFFERENT = define(
    "aov.grid.different",
    is_=(
        " {n} þeirra sýndu frábrugðið skráð gildi og eru rannsóknarathuganir, "
        "ekki staðfestir gallar."
    ),
    en=(
        " {n} of them showed a different recorded value and are investigative "
        "observations, not confirmed defects."
    ),
)
GRID_ADMITTED = define(
    "aov.grid.admitted",
    is_=(
        "Þar af eru {subjects} grid-ásviðföng skráð sem viðföng; {admitted} "
        "þeirra voru borin saman innan {qualification}. Samsvörunin þarf ekki "
        "jöfn mæld gildi; gildin eru borin saman eftir að samsvörunin er "
        "staðfest.{different} Önnur eru ekki borin saman."
    ),
    en=(
        "Of these, {subjects} grid-axis subjects are recorded as subjects; "
        "{admitted} of them were compared within {qualification}. The "
        "correspondence does not require equal measured values; the values are "
        "compared after the correspondence is confirmed.{different} Others are "
        "not compared."
    ),
)
GRID_UNCOMPARED = define(
    "aov.grid.uncompared",
    is_=(
        "Þar af eru {subjects} grid-ásviðföng ({identities} ólík ásauðkenni) "
        "skráð sem viðföng en ekki sem samanburðir."
    ),
    en=(
        "Of these, {subjects} grid-axis subjects ({identities} distinct axis "
        "identifiers) are recorded as subjects but not as comparisons."
    ),
)
CHAIN = define(
    "aov.chain",
    is_=(
        "Samfelld víddarkeðja: {chains} keðja athuguð; {exact} samsvara "
        "nákvæmlega, {rounding} innan námundunarmarka.{different}{raster} "
        "Keðjutengslin eru staðfest af víddarlínum, endamörkum, sýn og "
        "mælikvarða án notkunar prentaðra gilda."
    ),
    en=(
        "Continuous dimension chain: {chains} chains examined; {exact} agree "
        "exactly, {rounding} within rounding limits.{different}{raster} The "
        "chain links are confirmed by dimension lines, terminations, view and "
        "scale without using the printed values."
    ),
)
CHAIN_DIFFERENT = define(
    "aov.chain.different",
    is_=(
        " {n} þeirra bera samlagningarmun og eru rannsóknarathuganir, ekki "
        "staðfestir gallar."
    ),
    en=(
        " {n} of them carry an addition difference and are investigative "
        "observations, not confirmed defects."
    ),
)
CHAIN_RASTER = define(
    "aov.chain.raster",
    is_=(
        " {n} þeirra eru rasterhæfðar úr skönnuðum teikningum og aðskildar frá "
        "native PDF-vektorheimild; þær eru ábendingar, ekki staðfesting."
    ),
    en=(
        " {n} of them are raster-qualified from scanned drawings and are kept "
        "separate from native PDF vector evidence; they are indications, not "
        "confirmation."
    ),
)
CHAIN_NONE = define(
    "aov.chain.none",
    is_=(
        "Engin hæf samfelld víddarkeðja með samsíða heildarmáli fannst; það er "
        "ekki staðfesting á að víddir séu réttar."
    ),
    en=(
        "No eligible continuous dimension chain with a parallel overall "
        "dimension was found; that is not confirmation that the dimensions are "
        "correct."
    ),
)
FOUNDATION = define(
    "aov.foundation",
    is_=(
        "Undirstöðugerð á grunnmynd: {checked} samanburðir á {types} gerðum; "
        "{consistent} samræmast gerðarteikningu.{different} Pörun byggir á "
        "prentuðu gerðarmerki og lokuðu rúmfræðilegu þversniði, ekki á jöfnum "
        "prentuðum gildum, og fullyrðir ekki um sama líkamlega undirstöðu."
    ),
    en=(
        "Foundation pad type on plan: {checked} comparisons across {types} "
        "types; {consistent} agree with the type drawing.{different} The pairing "
        "rests on the printed type mark and a closed geometric section, not on "
        "equal printed values, and does not assert the same physical foundation."
    ),
)
FOUNDATION_DIFFERENT = define(
    "aov.foundation.different",
    is_=(
        " {n} þeirra víkja frá gerð og eru rannsóknarathuganir, ekki staðfestir "
        "gallar."
    ),
    en=(
        " {n} of them deviate from the type and are investigative observations, "
        "not confirmed defects."
    ),
)
FOUNDATION_PARTIAL = define(
    "aov.foundation.partial",
    is_=(
        "Undirstöðugerð á grunnmynd: gerðar- eða grunnmyndargögn fundust en "
        "enginn samanburður var samþykktur; það er ekki staðfesting á að stærðir "
        "séu réttar."
    ),
    en=(
        "Foundation pad type on plan: type or plan data was found but no "
        "comparison was admitted; that is not confirmation that the sizes are "
        "correct."
    ),
)
OPENING = define(
    "aov.opening",
    is_=(
        "Hurða- og gluggategundir: {checked} prentuð opnunartákn athuguð á móti "
        "{types} skráðum tegundum; {consistent} eru skráð.{different} Samsvörun "
        "byggir á prentuðu merki og teikningaseríu, ekki á jöfnum mældum gildum, "
        "og fullyrðir ekki um eina líkamlega hurð eða glugga."
    ),
    en=(
        "Door and window types: {checked} printed opening marks examined against "
        "{types} recorded types; {consistent} are recorded.{different} The "
        "correspondence rests on the printed mark and drawing series, not on "
        "equal measured values, and does not assert one physical door or window."
    ),
)
OPENING_DIFFERENT = define(
    "aov.opening.different",
    is_=(
        " {n} þeirra eru ekki skráð í hurða- og gluggateikningunni og eru "
        "rannsóknarathuganir um skráningarvöntun, ekki staðfestir gallar."
    ),
    en=(
        " {n} of them are not recorded in the door and window drawing and are "
        "investigative observations about a recording omission, not confirmed "
        "defects."
    ),
)
OPENING_PARTIAL = define(
    "aov.opening.partial",
    is_=(
        "Hurða- og gluggategundir: skráning fannst en engin hæf opnunartákn voru "
        "borin saman; það er ekki staðfesting á að merkingar séu réttar."
    ),
    en=(
        "Door and window types: a schedule was found but no eligible opening "
        "marks were compared; that is not confirmation that the markings are "
        "correct."
    ),
)
OPENING_PROPERTY = define(
    "aov.opening_property",
    is_=(
        "Hurða- og gluggaeiginleikar: {checked} samanburðir á {claims} ólíkum "
        "tegundum/eiginleikum á sama mæligrunni ({consistent} samræmast)."
        "{different}{basis} Sambandið byggir á prentuðu tegundarmerki, "
        "opnunarferningi og skýrri mælikvarða, ekki á jöfnum prentuðum gildum, og "
        "fullyrðir ekki um eina líkamlega opnun."
    ),
    en=(
        "Door and window properties: {checked} comparisons across {claims} "
        "distinct types/properties on the same measurement basis ({consistent} "
        "agree).{different}{basis} The relationship rests on the printed type "
        "mark, opening rectangle and explicit scale, not on equal printed "
        "values, and does not assert one physical opening."
    ),
)
PROPERTY_DIFFERENT = define(
    "aov.property.different",
    is_=(
        " {n} þeirra víkja frá innan sama mæligrunns og eru "
        "rannsóknarathuganir, ekki staðfestir gallar."
    ),
    en=(
        " {n} of them deviate within the same measurement basis and are "
        "investigative observations, not confirmed defects."
    ),
)
PROPERTY_BASIS = define(
    "aov.property.basis",
    is_=(
        " {pairs} pör smíðamála og gatmála voru hafnað ({claims} ólík "
        "tegund/eiginleiki) sem ósamrýmanlegum mæligrunni; engin skjalfest "
        "umreikningsheimild var notuð og tölulegur munur er ekki staðfest "
        "ósamræmi."
    ),
    en=(
        " {pairs} fabrication/hole dimension pairs were refused ({claims} "
        "distinct type/property) as an incompatible measurement basis; no "
        "documented conversion authority was used and a numerical difference is "
        "not a confirmed inconsistency."
    ),
)
LEVEL = define(
    "aov.level",
    is_=(
        "GK-hæðarsamræmi milli teikninga: {checked} samanburðir á {pages} "
        "blaðsíðum með hæðarsett; {consistent} samræmast.{different} Hæðir eru "
        "paraðar eftir hækkandi röð innan hæðarsettsins í sama staðfesta "
        "verkefni og sömu teikningaseríu, ekki eftir nákvæmu tölugildi; þetta er "
        "töluleg röðunartenging, ekki sjálfstætt auðkennd hæð, og "
        "samanburðurinn fullyrðir ekki um útgáfuröð eða sama líkamlega ástand."
    ),
    en=(
        "GK level consistency across drawings: {checked} comparisons across "
        "{pages} sheet pages with level sets; {consistent} agree.{different} "
        "Levels are paired by ascending order within the level set in the same "
        "confirmed project and the same drawing series, not by exact numeric "
        "value; this is a numerical ordering connection, not an independently "
        "identified level, and the comparison does not assert revision order or "
        "the same physical condition."
    ),
)
LEVEL_DIFFERENT = define(
    "aov.level.different",
    is_=(
        " {n} þeirra víkja frá og eru rannsóknarathuganir milli teikninga, ekki "
        "staðfestir gallar."
    ),
    en=(
        " {n} of them deviate and are investigative observations across "
        "drawings, not confirmed defects."
    ),
)
LEVEL_PARTIAL = define(
    "aov.level.partial",
    is_=(
        "GK-hæðarsamræmi milli teikninga: hæðarsett fundust en enginn "
        "samanburður var samþykktur; það er ekki staðfesting á að hæðir séu "
        "réttar."
    ),
    en=(
        "GK level consistency across drawings: level sets were found but no "
        "comparison was admitted; that is not confirmation that the levels are "
        "correct."
    ),
)
GAP_EMPTY = define(
    "aov.gap.empty",
    is_="Verkfræðileg þekja er ekki full.",
    en="Engineering coverage is not complete.",
)
GAP = define(
    "aov.gap",
    is_="Verkfræðileg þekja er ekki full: {gap}.",
    en="Engineering coverage is not complete: {gap}.",
)

# --- overview: closing caveats --------------------------------------------
CAVEAT_NO_COMPARISONS = define(
    "aov.caveat.no_comparisons",
    is_=(
        "Engir samanburðir voru gerðir; það er ekki staðfesting á því að "
        "teikningasafnið sé gallalaust."
    ),
    en=(
        "No comparisons were made; that is not confirmation that the drawing "
        "set is defect-free."
    ),
)
CAVEAT_NO_EQUAL = define(
    "aov.caveat.no_equal",
    is_=(
        "Engir jafnir samanburðir voru skráðir; því er ekki hægt að fullyrða að "
        "skráð mæligildi samsvari."
    ),
    en=(
        "No equal comparisons were recorded; it therefore cannot be stated that "
        "the recorded measurement values agree."
    ),
)
CAVEAT_COMPLETE = define(
    "aov.caveat.complete",
    is_=(
        "Jöfn gildi staðfesta samræmi þeirra mæligilda sem voru borin saman; þau "
        "staðfesta ekki hönnunina í heild."
    ),
    en=(
        "Equal values confirm the agreement of the measurement values that were "
        "compared; they do not confirm the design as a whole."
    ),
)
CAVEAT_PARTIAL = define(
    "aov.caveat.partial",
    is_=(
        "Þekja er ekki full. Fjarvera athugasemda er ekki sönnun þess að "
        "teikningasafnið sé gallalaust."
    ),
    en=(
        "Coverage is not complete. The absence of findings is not proof that the "
        "drawing set is defect-free."
    ),
)

# --- comparison breakdown and claim qualifier -----------------------------
BREAKDOWN_NONE = define("aov.breakdown.none", is_="engir", en="none")
BREAKDOWN_ITEM = define(
    "aov.breakdown.item", is_="{label}: {n}", en="{label}: {n}"
)
BREAKDOWN_EQUAL = define("aov.breakdown.equal", is_="jafnir", en="equal")
BREAKDOWN_DIFFERENT = define(
    "aov.breakdown.different", is_="mismunandi", en="different"
)
BREAKDOWN_NOT_COMPARABLE = define(
    "aov.breakdown.not_comparable", is_="ekki sambærilegir", en="not comparable"
)
BREAKDOWN_UNRESOLVED = define(
    "aov.breakdown.unresolved", is_="óleystir", en="unresolved"
)
BREAKDOWN_INCOMPLETE = define(
    "aov.breakdown.incomplete", is_="ófullnægjandi gögn", en="incomplete data"
)
BREAKDOWN_UNKNOWN = define(
    "aov.breakdown.unknown", is_="óskilgreindir", en="undefined"
)
BREAKDOWN_LABELS = (
    ("equal", BREAKDOWN_EQUAL),
    ("different", BREAKDOWN_DIFFERENT),
    ("not_comparable", BREAKDOWN_NOT_COMPARABLE),
    ("unresolved", BREAKDOWN_UNRESOLVED),
    ("incomplete", BREAKDOWN_INCOMPLETE),
    ("unknown", BREAKDOWN_UNKNOWN),
)

QUALIFIER_DISTINCT = define(
    "aov.qualifier.distinct",
    is_="Þær byggja á {n} ólíkum gildisviðföngum.",
    en="They rest on {n} distinct value subjects.",
)
QUALIFIER_TYPE_LEVEL = define(
    "aov.qualifier.type_level",
    is_=(
        "Allir eru á gerðarstigi (type_level) og staðfesta ekki að um sama "
        "líkamlega einingu sé að ræða."
    ),
    en=(
        "All are at type level (type_level) and do not confirm that the same "
        "physical element is involved."
    ),
)
QUALIFIER_PROJECT_PROPERTY = define(
    "aov.qualifier.project_property",
    is_=(
        "{n} þeirra eru skýrðir eiginleikar (hæðarmerki eða steypuhula) bornir "
        "saman innan sama skýrts verkefnisviðs. Þeir staðfesta tegundarlegt "
        "verkefnissamræmi, ekki líkamlega einingu."
    ),
    en=(
        "{n} of them are explicit properties (level marks or concrete cover) "
        "compared within the same explicit project scope. They confirm "
        "type-level project consistency, not a physical element."
    ),
)
