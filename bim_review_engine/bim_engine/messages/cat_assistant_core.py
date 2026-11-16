"""Assistant core text: refusals, clarifications and the published info note (EV-15B-4a).

The assistant answers are converted in EV-15B-4b..4d; this module carries the question
catalogue's own text: an unsupported question's refusal (with the localized example list),
the drawing/mark clarifications, the selected-record context rejection sentences and the
static note/grounding lines of ``assistant_info``. Icelandic is copied verbatim from the
former f-strings and constants; English keeps every hedge. The assistant remains read-only
over the review contract and makes no network, model or provider request.
"""
from __future__ import annotations

from .core import define

UNSUPPORTED = define(
    "asst.unsupported",
    is_=(
        "Ég get ekki svarað þessari spurningu með sannreyindum gögnum úr "
        "yfirferðinni. Stuðningsspurningar eru til dæmis: {examples}."
    ),
    en=(
        "I cannot answer this question from verified data in the review. "
        "Supported questions include: {examples}."
    ),
)

CLARIFY_DRAWING_CANDIDATES = define(
    "asst.clarify.drawing_candidates",
    is_=(
        "Ég þarf að vita hvaða teikningu þú átt við. Fundust fleiri en ein "
        "möguleg auðkenni: {candidates}."
    ),
    en=(
        "I need to know which drawing you mean. More than one possible "
        "identifier was found: {candidates}."
    ),
)

CLARIFY_DRAWING_NOT_FOUND = define(
    "asst.clarify.drawing_not_found",
    is_=(
        "Ég finn ekki teikninguna „{token}“ í þessari yfirferð. Athugaðu "
        "auðkennið eða spurðu um aðra teikningu."
    ),
    en=(
        "I cannot find the drawing “{token}” in this review. Check the "
        "identifier or ask about another drawing."
    ),
)

CLARIFY_MARK_CANDIDATES = define(
    "asst.clarify.mark_candidates",
    is_=(
        "Ég þarf að vita hvaða auðkenni þú átt við. Fundust fleiri en eitt "
        "mögulegt auðkenni: {candidates}."
    ),
    en=(
        "I need to know which identifier you mean. More than one possible "
        "identifier was found: {candidates}."
    ),
)

CLARIFY_MARK_NOT_FOUND = define(
    "asst.clarify.mark_not_found",
    is_=(
        "Ég finn ekki auðkennið „{token}“ í þessari yfirferð. Athugaðu "
        "auðkennið eða spurðu um aðra teikningu."
    ),
    en=(
        "I cannot find the identifier “{token}” in this review. Check the "
        "identifier or ask about another drawing."
    ),
)

CLARIFY_DRAWING_ABSENT = define(
    "asst.clarify.drawing_absent",
    is_=(
        "Hvaða teikningu áttirðu við? Nefndu auðkenni teikningar, til dæmis "
        "C50.137."
    ),
    en=(
        "Which drawing did you mean? Name a drawing identifier, for example "
        "C50.137."
    ),
)

CLARIFY_GENERIC = define(
    "asst.clarify.generic",
    is_="Ég þarf skýrari spurningu til að svara með gögnum yfirferðarinnar.",
    en="I need a clearer question to answer from the review data.",
)

#: Selected-record context rejection reasons (codes are the public contract).
CONTEXT_INVALID = define(
    "asst.ctx.reason.context_invalid",
    is_="Samhengið sem fylgdi spurningunni er ekki gilt.",
    en="The context supplied with the question is not valid.",
)

CONTEXT_PROJECT_MISMATCH = define(
    "asst.ctx.reason.context_project_mismatch",
    is_=(
        "Samhengið tilheyrir öðru verkefni en því sem er opið; það er ekki "
        "notað."
    ),
    en=(
        "The context belongs to a different project than the one open; it is "
        "not used."
    ),
)

CONTEXT_PROJECT_UNPROVEN = define(
    "asst.ctx.reason.context_project_unproven",
    is_=(
        "Ekki er hægt að sannreyna hvaða verkefni samhengið tilheyrir; það er "
        "ekki notað."
    ),
    en=(
        "It cannot be verified which project the context belongs to; it is not "
        "used."
    ),
)

CONTEXT_RUN_MISMATCH = define(
    "asst.ctx.reason.context_run_mismatch",
    is_=(
        "Samhengið tilheyrir annarri greiningarkeyrslu en gildandi niðurstöðu; "
        "það er ekki notað."
    ),
    en=(
        "The context belongs to a different analysis run than the current "
        "result; it is not used."
    ),
)

CONTEXT_RUN_UNPROVEN = define(
    "asst.ctx.reason.context_run_unproven",
    is_=(
        "Ekki er hægt að sannreyna að samhengið tilheyri gildandi keyrslu; "
        "það er ekki notað."
    ),
    en=(
        "It cannot be verified that the context belongs to the current run; "
        "it is not used."
    ),
)

CONTEXT_KIND_INVALID = define(
    "asst.ctx.reason.context_kind_invalid",
    is_="Samhengið tilgreinir ekki athugasemd eða samanburð.",
    en="The context does not specify a finding or a comparison.",
)

CONTEXT_ID_INVALID = define(
    "asst.ctx.reason.context_id_invalid",
    is_="Auðkenni í samhenginu er ekki gilt.",
    en="The identifier in the context is not valid.",
)

CONTEXT_RECORD_NOT_FOUND = define(
    "asst.ctx.reason.context_record_not_found",
    is_="Valda færslan finnst ekki í gildandi niðurstöðu þessa verkefnis.",
    en="The selected record is not found in the current result of this project.",
)

CONTEXT_RECORD_STALE = define(
    "asst.ctx.reason.context_record_stale",
    is_=(
        "Valda færslan er eldri/úrelt niðurstaða og er ekki notuð sem gildandi "
        "samhengi."
    ),
    en=(
        "The selected record is an older/stale result and is not used as "
        "current context."
    ),
)

CONTEXT_RECORD_AMBIGUOUS = define(
    "asst.ctx.reason.context_record_ambiguous",
    is_=(
        "Valda færslan er ekki einkvæm í gildandi niðurstöðu; ekki er hægt að "
        "nota hana."
    ),
    en=(
        "The selected record is not unique in the current result; it cannot be "
        "used."
    ),
)

CONTEXT_CLOSING = define(
    "asst.ctx.closing",
    is_=(
        "Ég svara ekki verkefninu í heild í staðinn; veldu gildandi færslu og "
        "spurðu aftur."
    ),
    en=(
        "I will not answer for the whole project instead; choose a current "
        "record and ask again."
    ),
)

INFO_CONTEXT_NOTE = define(
    "asst.info.context_note",
    is_=(
        "Samhengi er valfrjálst og er aðeins notað eftir að það hefur verið "
        "sannreynt gegn gildandi verkefni, keyrslu og samningi."
    ),
    en=(
        "Context is optional and is used only after it has been verified "
        "against the current project, run and contract."
    ),
)

INFO_GROUNDING = define(
    "asst.info.grounding",
    is_=(
        "Svar er reiknað úr vistuðum niðurstöðum yfirferðarinnar "
        "(review_contract). Engin net-, líkan- eða gervigreindarbeiðni er gerð."
    ),
    en=(
        "The answer is computed from the stored results of the review "
        "(review_contract). No network, model or artificial-intelligence "
        "request is made."
    ),
)

#: reason code -> message factory (the order here mirrors the former dict).
CONTEXT_REASONS = {
    "context_invalid": CONTEXT_INVALID,
    "context_project_mismatch": CONTEXT_PROJECT_MISMATCH,
    "context_project_unproven": CONTEXT_PROJECT_UNPROVEN,
    "context_run_mismatch": CONTEXT_RUN_MISMATCH,
    "context_run_unproven": CONTEXT_RUN_UNPROVEN,
    "context_kind_invalid": CONTEXT_KIND_INVALID,
    "context_id_invalid": CONTEXT_ID_INVALID,
    "context_record_not_found": CONTEXT_RECORD_NOT_FOUND,
    "context_record_stale": CONTEXT_RECORD_STALE,
    "context_record_ambiguous": CONTEXT_RECORD_AMBIGUOUS,
}
