"""Distinct-issue grouping text (EV-15B-1c)."""
from __future__ import annotations

from .core import define

BR_GROUP_FALLBACK_TITLE = define(
    "br.group.fallback_title",
    is_="Yfirferðaratriði",
    en="Review item",
)

# Plural nouns chosen in code from the count (Icelandic f-string behaviour).
BR_TARGET_SHEET_ONE = define("br.target_sheet.one", is_="markblað", en="target sheet")
BR_TARGET_SHEET_OTHER = define(
    "br.target_sheet.other", is_="markblöð", en="target sheets"
)
BR_SHEET_ONE = define("br.sheet.one", is_="blaði", en="sheet")
BR_SHEET_OTHER = define("br.sheet.other", is_="blöðum", en="sheets")

BR_AMBIGUOUS = define(
    "br.ambiguous",
    is_=(
        "Auðkennið „{identifier}“ passar nákvæmlega við {count} {target}; "
        "{members} tilvik í safninu vísa í það."
    ),
    en=(
        "The identifier “{identifier}” matches exactly {count} {target}; {members} "
        "occurrence(s) in the set refer to it."
    ),
)

BR_DUPLICATE = define(
    "br.duplicate",
    is_=(
        "Auðkennið „{identifier}“ kemur fyrir á {count} {sheet}; {members} tilvik í "
        "safninu."
    ),
    en=(
        "The identifier “{identifier}” appears on {count} {sheet}; {members} "
        "occurrence(s) in the set."
    ),
)

BR_DUPLICATE_SUBMISSION = define(
    "br.duplicate_submission",
    is_=(
        "Endurtekin framsetning sama skjals: {members} auðkenni í {documents} "
        "upprunaskrám eru eitt skjallegt atriði, ekki mörg sjálfstæð verkfræðileg "
        "atvik."
    ),
    en=(
        "Repeated presentation of the same document: {members} identifiers in "
        "{documents} source files are one documentary item, not several independent "
        "engineering occurrences."
    ),
)

BR_DOCUMENT_COMPLETENESS = define(
    "br.document_completeness",
    is_=(
        "{members} tilvísun/-ir vísa á teikningar sem eru ekki í afhenta "
        "teikningasafninu. Þetta er eitt skjallegt lokaatriði vegna afhendingar, ekki "
        "verkfræðileg villa og ekki staðfesting á að tilvísunin sé röng."
    ),
    en=(
        "{members} reference(s) point to drawings that are not in the delivered "
        "drawing set. This is one documentary closing item due to delivery, not an "
        "engineering defect and not a confirmation that the reference is wrong."
    ),
)

# -- subject labels ----------------------------------------------------------
BR_SUBJECT_EXACT_ONE = define(
    "br.subject.exact_one", is_="nákvæmt markblað", en="exact target sheet"
)
BR_SUBJECT_EXACT_OTHER = define(
    "br.subject.exact_other", is_="nákvæm markblöð", en="exact target sheets"
)
BR_SUBJECT_SOURCE_ONE = define(
    "br.subject.source_one", is_="upprunaskrá", en="source file"
)
BR_SUBJECT_SOURCE_OTHER = define(
    "br.subject.source_other", is_="upprunaskrár", en="source files"
)
BR_SUBJECT_AMBIGUOUS = define(
    "br.subject.ambiguous",
    is_="„{identifier}“ → {count} {target}",
    en="“{identifier}” → {count} {target}",
)
BR_SUBJECT_DUPLICATE = define(
    "br.subject.duplicate",
    is_="auðkennið „{identifier}“ á {count} {sheet}",
    en="the identifier “{identifier}” on {count} {sheet}",
)
BR_SUBJECT_DUPLICATE_SUBMISSION = define(
    "br.subject.duplicate_submission",
    is_="endurtekin framsetning sama skjals ({count} {source})",
    en="repeated presentation of the same document ({count} {source})",
)
BR_SUBJECT_DOCUMENT_COMPLETENESS = define(
    "br.subject.document_completeness",
    is_="teikningar utan afhents safns (skjalleg lok)",
    en="drawings outside the delivered set (documentary closing)",
)
BR_SUBJECT_FOUNDATION = define(
    "br.subject.foundation",
    is_="undirstöðugerð {mark} í verkefni {project}",
    en="foundation type {mark} in project {project}",
)
BR_SUBJECT_RULE_GROUP = define(
    "br.subject.rule_group",
    is_="regluhópur {key}",
    en="rule group {key}",
)
BR_SUBJECT_SINGLETON = define(
    "br.subject.singleton", is_="einstakt atriði", en="single item"
)
