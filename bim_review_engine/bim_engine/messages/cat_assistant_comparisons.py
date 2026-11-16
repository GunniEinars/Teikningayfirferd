"""Catalogue: assistant comparison answers (EV-15B-4c).

Icelandic templates are the former f-strings of ``review_assistant._comparison_answer``,
``_comparison_line`` and the comparison-group labels of ``_comparison_summary``, byte for
byte (the golden test ``tests/test_ev15b4c_assistant_english.py`` proves it). English
presents the same facts with the same hedges; every "does not confirm / not a confirmed
design error / requires review" keeps its force. The group labels reuse the interface
vocabulary of ``desktop/src/presentation_en.json`` (``comparison_group_labels``).
"""
from __future__ import annotations

from .core import define

# --- one comparison line ----------------------------------------------------

UNKNOWN_IDENTIFIER = define(
    "aicmp.unknown_identifier", is_="óþekkt auðkenni", en="unknown identifier"
)
COMPARISON_LINE = define(
    "aicmp.line",
    is_=(
        "{subject} · {property_name}: {source} á móti {target} "
        "({source_drawing} / {target_drawing})"
    ),
    en=(
        "{subject} · {property_name}: {source} versus {target} "
        "({source_drawing} / {target_drawing})"
    ),
)

# --- comparison answer ------------------------------------------------------

OPENING_NOTE = define(
    "aicmp.opening_note",
    is_=(
        " Auk þess luku {checks} samanburðir á "
        "opnunareiginleikum ({claims} ólík tegund/eiginleiki) "
        "á sama mæligrunni; þeir eru þekjuathuganir en ekki vistaðir "
        "teikningasamanburðir."
    ),
    en=(
        " In addition, {checks} opening-property comparisons completed "
        "({claims} distinct type/property) on the same measurement basis; they "
        "are coverage checks, not stored drawing comparisons."
    ),
)
OPENING_NOTE_ONE = define(
    "aicmp.opening_note.one",
    is_=(
        " Auk þess luku 1 samanburðir á "
        "opnunareiginleikum ({claims} ólík tegund/eiginleiki) "
        "á sama mæligrunni; þeir eru þekjuathuganir en ekki vistaðir "
        "teikningasamanburðir."
    ),
    en=(
        " In addition, 1 opening-property comparison completed "
        "({claims} distinct type/property) on the same measurement basis; it "
        "is a coverage check, not a stored drawing comparison."
    ),
)
NONE = define(
    "aicmp.none",
    is_=(
        "Engir samanburðir eru skráðir í gildandi niðurstöðu. "
        "Það staðfestir ekki að teikningasafnið sé gallalaust."
    ),
    en=(
        "No comparisons are recorded in the current result. "
        "That does not confirm that the drawing set is defect-free."
    ),
)
NONE_STALE = define(
    "aicmp.none_stale",
    is_=(
        " {n} eldri samanburðarfærslur eru varðveittar sem "
        "saga en teljast ekki með í gildandi niðurstöðu. Ný yfirferð á "
        "sömu teikningum getur endurreist gilda samanburði."
    ),
    en=(
        " {n} older comparison records are preserved as history but are not "
        "counted in the current result. A new review of the same drawings can "
        "restore valid comparisons."
    ),
)
NONE_STALE_ONE = define(
    "aicmp.none_stale.one",
    is_=(
        " 1 eldri samanburðarfærslur eru varðveittar sem "
        "saga en teljast ekki með í gildandi niðurstöðu. Ný yfirferð á "
        "sömu teikningum getur endurreist gilda samanburði."
    ),
    en=(
        " 1 older comparison record is preserved as history but is not "
        "counted in the current result. A new review of the same drawings can "
        "restore valid comparisons."
    ),
)
COUNT_ONE = define(
    "aicmp.count.one",
    is_="Skráður er 1 samanburður í gildandi niðurstöðu: {breakdown}.",
    en="1 comparison is recorded in the current result: {breakdown}.",
)
COUNT_MANY = define(
    "aicmp.count.many",
    is_="Skráðir eru {n} samanburðir í gildandi niðurstöðu: {breakdown}.",
    en="{n} comparisons are recorded in the current result: {breakdown}.",
)
EQUAL_NONE = define(
    "aicmp.equal.none",
    is_="Engir jafnir samanburðir eru skráðir.",
    en="No equal comparisons are recorded.",
)
EQUAL_ONE = define(
    "aicmp.equal.one", is_="1 samanburður er jafn.", en="1 comparison is equal."
)
EQUAL_MANY = define(
    "aicmp.equal.many",
    is_="{n} samanburðir eru jafnir.",
    en="{n} comparisons are equal.",
)
EQUAL_NOTE = define(
    "aicmp.equal.note",
    is_=(
        " Jafn samanburður þýðir að skráð mæligildi samsvara; hann staðfestir "
        "ekki hönnunina í heild."
    ),
    en=(
        " An equal comparison means that the recorded measured values "
        "correspond; it does not confirm the design as a whole."
    ),
)
DIFFERENT_NONE = define(
    "aicmp.different.none",
    is_=(
        "Engir mismunandi eða ósamræmdir samanburðir eru skráðir í "
        "gildandi niðurstöðu. Það þýðir aðeins að þau gildi sem voru borin "
        "saman stemma, ekki að allar teikningar séu réttar."
    ),
    en=(
        "No different or inconsistent comparisons are recorded in the current "
        "result. That only means that the values that were compared "
        "correspond, not that all drawings are correct."
    ),
)
DIFFERENT_ONE = define(
    "aicmp.different.one",
    is_="1 samanburður sýnir mismunandi eða ósamræmt gildi.",
    en="1 comparison shows a different or inconsistent value.",
)
DIFFERENT_MANY = define(
    "aicmp.different.many",
    is_="{n} samanburðir sýna mismunandi eða ósamræmd gildi.",
    en="{n} comparisons show different or inconsistent values.",
)
DIFFERENT_ADVISORY_ONE = define(
    "aicmp.different.advisory.one",
    is_=(
        " Það er vélræn ábending"
        " sem krefst yfirferðar, ekki staðfest hönnunarvilla."
    ),
    en=(
        " That is a mechanical advisory note"
        " requiring review, not a confirmed design error."
    ),
)
DIFFERENT_ADVISORY_MANY = define(
    "aicmp.different.advisory.many",
    is_=(
        " Þau eru vélrænar ábendingar"
        " sem krefst yfirferðar, ekki staðfest hönnunarvilla."
    ),
    en=(
        " They are mechanical advisory notes"
        " requiring review, not a confirmed design error."
    ),
)
DIFFERENT_REVISION = define(
    "aicmp.different.revision",
    is_=(
        " Þar af eru {n} skráðar breytingar milli "
        "útgáfa (revision_change), sem eru venjuleg þróun teikningar "
        "en ekki misræmi."
    ),
    en=(
        " Of these, {n} are recorded changes between revisions "
        "(revision_change), which are normal drawing evolution and not an "
        "inconsistency."
    ),
)

# --- comparison-group labels (facts) ---------------------------------------

GROUP_EQUAL = define(
    "aicmp.group.equal",
    is_="Samanburði lokið — gildi samsvara",
    en="Comparison complete — values correspond",
)
GROUP_DIFFERENT = define(
    "aicmp.group.different",
    is_="Mögulegur munur — krefst yfirferðar",
    en="Possible difference — requires review",
)
GROUP_NOT_COMPARABLE = define(
    "aicmp.group.not_comparable",
    is_="Ekki sambærilegt — samanburði hafnað",
    en="Not comparable — comparison refused",
)
GROUP_UNRESOLVED = define(
    "aicmp.group.unresolved",
    is_="Óleyst — ekki hægt að meta",
    en="Unresolved — cannot be evaluated",
)
GROUP_INCOMPLETE = define(
    "aicmp.group.incomplete",
    is_="Ófullnægjandi gögn — mat ekki lokið",
    en="Insufficient data — evaluation not complete",
)
GROUP_UNKNOWN = define(
    "aicmp.group.unknown",
    is_="Niðurstaða óskilgreind",
    en="Result undefined",
)

GROUP_LABELS_EN = {
    "equal": GROUP_EQUAL,
    "different": GROUP_DIFFERENT,
    "notComparable": GROUP_NOT_COMPARABLE,
    "unresolved": GROUP_UNRESOLVED,
    "incomplete": GROUP_INCOMPLETE,
    "unknown": GROUP_UNKNOWN,
}
