"""Grounded, local review assistant for a completed engineering review.

The assistant has two deliberately separate layers:

1. **Authoritative retrieval** — :func:`retrieve_facts` reads the same
   :func:`bim_engine.review_contract.build_review_contract` projection that the
   Results view, drawing workspace and PDF reports already use. It never reads a
   second database, never recomputes an engineering comparison and never writes.
2. **Icelandic presentation** — :func:`render_answer` converts those facts into
   short Icelandic sentences. It may group and summarise stored facts, but it
   cannot invent a measurement, comparison, finding, reviewer decision or source
   identifier.

The question contract is a small explicit intent table, not a general NLP
classifier. An unsupported question is refused; an ambiguous drawing identifier
asks for clarification instead of guessing. The returned ``data_layer`` block is
stable and machine-readable so a future locally bundled language model can
rephrase the same authoritative facts without changing retrieval.

No network, provider, OCR inference or VLM is used here. The module is read-only.
"""

from __future__ import annotations

import re
from typing import Any, Iterable, Mapping, Sequence

from .messages import Msg, join, normalize_locale
from .messages import cat_assistant_core as AS
from .presentation_is import (
    comparison_group_key,
    comparison_group_label,
    comparison_group_note,
    comparison_state_label,
)

ASSISTANT_CONTRACT = "bim_review_engine.review_assistant"
ASSISTANT_VERSION = "1.4.0"
#: Version of the optional selected-record context contract. It is separate from
#: the published question-intent contract so existing callers stay compatible.
ASSISTANT_CONTEXT_VERSION = "1.0.0"
ASSISTANT_CAPABILITIES = {
    "review_assistant": True,
    "grounded_retrieval": True,
    "selected_record_context": True,
    "english_question_variants": True,
    "short_selected_record_followups": True,
    "model_required": False,
    "network_required": False,
}

#: Questions the assistant understands. This list is the public contract and is
#: also returned to the desktop so suggested questions cannot drift from code.
#: ``question_en``/``description_en`` are the English presentation of the same
#: intent; both languages are always accepted, whatever the interface locale.
SUPPORTED_INTENTS: tuple[dict[str, str], ...] = (
    {
        "id": "overview.summary",
        "question": "Hvað fannst í yfirferðinni?",
        "description": "Yfirlit yfir athugasemdir, samanburði og þekju.",
        "question_en": "What did the review find?",
        "description_en": "Overview of findings, comparisons and coverage.",
    },
    {
        "id": "findings.count",
        "question": "Hversu margar athugasemdir fundust?",
        "description": "Fjöldi skráðra athugasemda og stöðu þeirra.",
        "question_en": "How many findings were found?",
        "description_en": "Number of recorded findings and their status.",
    },
    {
        "id": "comparisons.count",
        "question": "Hversu margir samanburðir voru gerðir?",
        "description": "Fjöldi samanburða eftir niðurstöðu.",
        "question_en": "How many comparisons were made?",
        "description_en": "Number of comparisons by outcome.",
    },
    {
        "id": "findings.pending",
        "question": "Hvað er eftir að yfirfara?",
        "description": "Athugasemdir sem bíða yfirferðar.",
        "question_en": "What is left to review?",
        "description_en": "Findings awaiting review.",
    },
    {
        "id": "findings.rejected",
        "question": "Hversu mörgum athugasemdum hefur verið hafnað?",
        "description": "Hafnaðar athugasemdir og varðveitt yfirferðarsaga.",
        "question_en": "How many findings were rejected?",
        "description_en": "Rejected findings and the preserved review history.",
    },
    {
        "id": "findings.accepted",
        "question": "Hvaða athugasemdir hafa verið samþykktar?",
        "description": "Samþykktar athugasemdir.",
        "question_en": "Which findings were accepted?",
        "description_en": "Accepted findings.",
    },
    {
        "id": "findings.for_drawing",
        "question": "Hvaða athugasemdir tengjast teikningu C50.137?",
        "description": "Athugasemdir fyrir tiltekna teikningu.",
        "question_en": "Which findings relate to drawing C50.137?",
        "description_en": "Findings for a particular drawing.",
    },
    {
        "id": "drawings.unresolved",
        "question": "Hvaða teikningar eru með óleyst atriði?",
        "description": "Teikningar með athugasemdir sem ekki er lokið.",
        "question_en": "Which drawings have unresolved items?",
        "description_en": "Drawings with findings that are not closed.",
    },
    {
        "id": "comparisons.list",
        "question": "Hvaða málsetningar voru bornar saman?",
        "description": "Skráðir samanburðir með mæligildum.",
        "question_en": "Which dimensions were compared?",
        "description_en": "Recorded comparisons with measured values.",
    },
    {
        "id": "comparisons.different",
        "question": "Fundust mismunandi málsetningar fyrir sama byggingarhluta?",
        "description": "Samanburðir þar sem gildi víkja frá.",
        "question_en": "Were different dimensions found for the same element?",
        "description_en": "Comparisons where values deviate.",
    },
    {
        "id": "comparisons.equal",
        "question": "Hvaða samanburðir voru jafnir?",
        "description": "Samanburðir þar sem gildi samsvara.",
        "question_en": "Which comparisons were equal?",
        "description_en": "Comparisons where values agree.",
    },
    {
        "id": "coverage.limitations",
        "question": "Hvað gat kerfið ekki yfirfarið?",
        "description": "Þekja, takmarkanir og hvað var ekki staðfest.",
        "question_en": "What could the system not review?",
        "description_en": "Coverage, limitations and what was not confirmed.",
    },
    {
        "id": "coverage.why_not_compared",
        "question": "Af hverju var ekki hægt að bera saman ákveðnar teikningar?",
        "description": "Ástæður fyrir því að samanburður var ekki gerður.",
        "question_en": "Why could the drawings not be compared?",
        "description_en": "Reasons why a comparison was not made.",
    },
    {
        "id": "coverage.ocr",
        "question": "Var OCR notað?",
        "description": "Staðbundið OCR og hvort það gaf verkfræðilega sönnun.",
        "question_en": "Was OCR used?",
        "description_en": "Local OCR and whether it produced engineering evidence.",
    },
    {
        "id": "coverage.vlm",
        "question": "Var staðbundið VLM notað og bætti það einhverju við?",
        "description": "Staðbundin myndgervigreind og áhrif hennar.",
        "question_en": "Was the local VLM used and did it add anything?",
        "description_en": "Local visual model and its effect.",
    },
    {
        "id": "findings.chain_member",
        "question": "Hvað er R-J7 og hvaða hlutmál stangast á við heildarmálið?",
        "description": "Hlutmál í víddarkeðju sem stemmir ekki við teiknaða lengd.",
        "question_en": "What is R-J7 and which chain member contradicts its overall dimension?",
        "description_en": "A chain member that does not agree with its drawn length.",
    },
    {
        "id": "findings.by_id",
        "question": "Hvað segir athugasemd 1?",
        "description": "Ein tiltekin athugasemd eftir númeri.",
        "question_en": "What does finding 1 say?",
        "description_en": "One particular finding by number.",
    },
    {
        "id": "findings.list",
        "question": "Hvaða athugasemdir eru skráðar?",
        "description": "Allar skráðar athugasemdir með stöðu.",
        "question_en": "Which findings are recorded?",
        "description_en": "All recorded findings with status.",
    },
)

#: English question wording per published intent (derived from the tuple so the two
#: representations cannot drift). Kept as a named map for callers and tests.
_ENGLISH_QUESTIONS: dict[str, str] = {
    str(item["id"]): str(item["question_en"]) for item in SUPPORTED_INTENTS
}

_EXAMPLE_LIMIT = 12

#: Comparison states as persisted by the review contract.
_STATE_EQUAL = "comparable_equal"
_STATE_DIFFERENT = "comparable_different"
_REVISION_CHANGE = "revision_change"

#: Human-review states that still need a decision, and states that are closed.
_PENDING_STATUSES = {"unreviewed", "open"}
_CLOSED_STATUSES = {"accepted", "rejected", "resolved"}

_REVIEW_STATUS_LABELS = {
    "unreviewed": "óyfirfarið",
    "open": "opin",
    "accepted": "samþykkt",
    "rejected": "hafnað",
    "resolved": "leyst",
    "deferred": "frestað",
}

_COVERAGE_STATUS_LABELS = {
    "fully_analyzed": "full greining",
    "analyzed_with_findings": "greining lokið með athugasemdum",
    "analyzed_with_no_reportable_findings": "greining lokið án skýrsluhæfra athugasemda",
    "partially_analyzed": "hlutaþekja — verkfræðilegri yfirferð er ekki lokið",
    "not_analyzed": "ógreint",
    "not_evaluated": "þekja ekki metin",
    "not_run": "greining ekki keyrð",
    "failed": "greining mistókst",
    "completed": "lokið",
    "paused": "í bið",
    "stopped": "stöðvuð",
    "interrupted": "rofinn",
}

_VLM_STATUS_LABELS = {
    "not_configured": "ekki stillt",
    "not_requested": "ekki beðið um",
    "not_applicable": "ekki viðeigandi",
    "not_run": "ekki keyrt",
    "available_unused": "tiltækt en notað ekki",
    "completed": "lokið",
    "paused": "í bið",
    "stopped": "stöðvuð",
    "interrupted": "rofinn",
    "failed": "mistókst",
}

_ACCENT_MAP = str.maketrans(
    {
        "á": "a",
        "é": "e",
        "í": "i",
        "ó": "o",
        "ú": "u",
        "ý": "y",
        "ð": "d",
        "þ": "th",
        "æ": "ae",
        "ö": "o",
        "å": "a",
        "ø": "o",
        "ü": "u",
        "û": "u",
        "ì": "i",
        "ò": "o",
        "ù": "u",
        "â": "a",
        "ê": "e",
        "î": "i",
        "ô": "o",
    }
)

_TOKEN_RE = re.compile(r"[0-9a-z]+(?:[.\-][0-9a-z]+)*")
_RAW_TOKEN_RE = re.compile(r"[0-9A-Za-zÁÉÍÓÚÝÐÞÆÖáéíóúýðþæö]+(?:[.\-][0-9A-Za-zÁÉÍÓÚÝÐÞÆÖáéíóúýðþæö]+)*")
_FINDING_ID_RE = re.compile(
    r"(?:#|nr\.?\s*|numer\s*|númer\s*)(\d+)"
    r"|(?:athugasemd|funning|funn|finding)\s*(?:nr\.?\s*)?#?\s*(\d+)"
)

#: Record-relative wording. A question that uses one of these forms can only be
#: answered from an explicitly selected record; it must never silently fall back
#: to project-wide totals. English "there" is deliberately absent: "how many
#: findings are there?" is existential, not record-relative (Icelandic "þar" stays).
_DEICTIC_RE = re.compile(
    r"\b("
    r"thessi|thessa|thetta|thessar|thessum|thessari|thessara|"
    r"thennan|thenna|thenni|her|thar|"
    r"this|that|these|those|here|corresponding|samsvarandi"
    r")\b"
)

_SEVERITY_LABELS = {
    "critical": "alvarleg",
    "warning": "viðvörun",
    "inquiry": "fyrirspurn",
}

#: Selected-record context rejection sentences (catalogue keys; EV-15B-4a).
_CONTEXT_REASONS = AS.CONTEXT_REASONS



# ---------------------------------------------------------------------------
# Text normalisation
# ---------------------------------------------------------------------------


def normalise(text: Any) -> str:
    """Lowercase, fold Icelandic accents and keep identifier separators."""

    value = str(text or "").strip().lower().translate(_ACCENT_MAP)
    value = re.sub(r"[^0-9a-z.\-]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _tokens(text: Any) -> list[str]:
    return _TOKEN_RE.findall(normalise(text))


def _contains(text: str, *phrases: str) -> bool:
    return all(phrase in text for phrase in phrases)


def _contains_any(text: str, *phrases: str) -> bool:
    return any(phrase in text for phrase in phrases)


def _int(value: Any, default: int = 0) -> int:
    try:
        if isinstance(value, bool):
            return int(value)
        return int(value)
    except (TypeError, ValueError):
        return default


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _sequence(value: Any) -> Sequence[Any]:
    if isinstance(value, (list, tuple)):
        return value
    return ()


def _text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text or default


# ---------------------------------------------------------------------------
# Identifier resolution
# ---------------------------------------------------------------------------


def _drawing_index(contract: Mapping[str, Any]) -> dict[str, str]:
    """normalised drawing identifier -> canonical printed identifier"""

    drawings: dict[str, str] = {}
    for file in _sequence(_mapping(contract.get("inventory")).get("files")):
        identifier = _text(_mapping(file).get("drawing_identifier"))
        if identifier:
            drawings.setdefault(normalise(identifier).replace(" ", ""), identifier)
    for comparison in _sequence(_mapping(contract.get("comparisons")).get("items")):
        item = _mapping(comparison)
        for side_key, identifier_key in (
            ("source_side", "source_identifier"),
            ("target_side", "target_identifier"),
        ):
            identifier = _text(
                _mapping(item.get(side_key)).get("drawing_identifier")
            ) or _text(item.get(identifier_key))
            if identifier:
                drawings.setdefault(normalise(identifier).replace(" ", ""), identifier)
    for finding in _sequence(contract.get("findings")):
        for identifier in _finding_drawings(_mapping(finding)):
            drawings.setdefault(normalise(identifier).replace(" ", ""), identifier)
    return drawings


def _mark_index(contract: Mapping[str, Any]) -> dict[str, tuple[str, str]]:
    """normalised mark -> (full element identifier, short display label)"""

    marks: dict[str, tuple[str, str]] = {}

    def add(mark: str) -> None:
        mark = _text(mark)
        if not mark:
            return
        marks.setdefault(normalise(mark), (mark, mark))
        short = re.split(r"[:/|]", mark)[-1].strip()
        if short and short != mark:
            marks.setdefault(normalise(short), (mark, short))

    for comparison in _sequence(_mapping(contract.get("comparisons")).get("items")):
        item = _mapping(comparison)
        for key in ("element_identifier", "subject_key"):
            add(_text(item.get(key)))
    # A mark may be recorded only on a finding (for example a subject that was
    # examined but produced no comparison). Such a mark is still a known
    # identifier in this run and must not be reported as unknown. Only the
    # top-level field survives ``_finding_item``, so only that field can scope
    # findings deterministically.
    for finding in _sequence(contract.get("findings")):
        add(_text(_mapping(finding).get("element_identifier")))
    return marks


def _looks_like_drawing_token(token: str) -> bool:
    if len(token) < 4 or not any(ch.isdigit() for ch in token):
        return False
    return bool(re.fullmatch(r"[0-9a-z]+(?:[.\-][0-9a-z]+)+|[a-z]{1,4}[0-9]{2,}", token))


#: Technical terms that contain a digit but are never element-mark references.
_NON_MARK_TOKENS = frozenset({"v1", "v2", "v3", "wp6", "wp7", "wp7r"})


def _looks_like_short_mark_token(token: str) -> bool:
    """A short identifier such as ``U9`` that is not a drawing token.

    ``_looks_like_drawing_token`` deliberately requires at least four characters
    or two trailing digits; that made a short unknown mark disappear from the
    reference resolver and the question was answered project-wide. This helper
    recognises a letter-prefixed short identifier so it can be refused instead.
    """

    if token in _NON_MARK_TOKENS:
        return False
    if not re.fullmatch(r"[a-z]{1,3}[0-9]{1,4}(?:[.\-][0-9a-z]+)*", token):
        return False
    return not _looks_like_drawing_token(token)


def _resolve_references(
    question: str,
    contract: Mapping[str, Any],
) -> dict[str, Any]:
    drawings = _drawing_index(contract)
    marks = _mark_index(contract)
    tokens = _tokens(question)
    compact = [token.replace(" ", "") for token in tokens]

    # An explicit short identifier that is not a known mark must never be
    # silently dropped: dropping it turns a mark-scoped question into a
    # project-wide answer. Resolve it to an explicit not-found/ambiguous result
    # before any unscoped fallback.
    raw_tokens = _RAW_TOKEN_RE.findall(str(question or ""))
    unknown_marks: dict[str, str] = {}
    for token in compact:
        if token in marks or not _looks_like_short_mark_token(token):
            continue
        display = next(
            (
                raw
                for raw in raw_tokens
                if normalise(raw).replace(" ", "") == token
            ),
            token,
        )
        unknown_marks.setdefault(token, display)
    if unknown_marks:
        displays = list(dict.fromkeys(unknown_marks.values()))
        if len(displays) > 1:
            return {
                "drawing_identifier": None,
                "drawing_candidates": [],
                "drawing_status": "absent",
                "mark": None,
                "mark_status": "ambiguous",
                "mark_token": displays[0],
                "mark_candidates": displays,
            }
        return {
            "drawing_identifier": None,
            "drawing_candidates": [],
            "drawing_status": "absent",
            "mark": None,
            "mark_status": "not_found",
            "mark_token": displays[0],
        }

    exact: list[tuple[str, str]] = []
    for token in compact:
        if token in drawings:
            exact.append((token, drawings[token]))
    if len({canonical for _, canonical in exact}) > 1:
        return {
            "drawing_identifier": None,
            "drawing_candidates": [canonical for _, canonical in exact],
            "drawing_status": "ambiguous",
        }
    if exact:
        return {
            "drawing_identifier": exact[0][1],
            "drawing_candidates": [],
            "drawing_status": "resolved",
        }

    # A short identifier such as "A41" or a typo-free prefix such as "C50.13".
    prefix_matches: dict[str, list[str]] = {}
    for token in compact:
        if not _looks_like_drawing_token(token):
            continue
        matches = [
            canonical
            for key, canonical in drawings.items()
            if key.startswith(token) or key.endswith("." + token) or key.endswith("-" + token)
        ]
        if matches:
            prefix_matches[token] = sorted(set(matches))
    if prefix_matches:
        candidates = sorted(
            {candidate for matches in prefix_matches.values() for candidate in matches}
        )
        if len(candidates) == 1:
            return {
                "drawing_identifier": candidates[0],
                "drawing_candidates": [],
                "drawing_status": "resolved",
            }
        return {
            "drawing_identifier": None,
            "drawing_candidates": candidates,
            "drawing_status": "ambiguous",
        }

    unknown = [
        token
        for token in compact
        if _looks_like_drawing_token(token) and token not in marks
    ]
    if unknown:
        raw_tokens = _RAW_TOKEN_RE.findall(str(question or ""))
        display = next(
            (
                raw
                for raw in raw_tokens
                if normalise(raw).replace(" ", "") == unknown[0]
            ),
            unknown[0],
        )
        # Context decides whether an unknown identifier is a drawing or an
        # element mark. A question about "teikning"/"drawing" must never be
        # answered from a different drawing; a comparison question must never
        # silently fall back to every element.
        if _contains_any(normalise(question), "teikning", "drawing"):
            return {
                "drawing_identifier": None,
                "drawing_candidates": [],
                "drawing_status": "not_found",
                "drawing_token": display,
            }
        return {
            "drawing_identifier": None,
            "drawing_candidates": [],
            "drawing_status": "absent",
            "mark": None,
            "mark_status": "not_found",
            "mark_token": display,
        }

    mark = None
    mark_label = None
    for token in tokens:
        if token in marks:
            mark, mark_label = marks[token]
            break
    return {
        "drawing_identifier": None,
        "drawing_candidates": [],
        "drawing_status": "absent",
        "mark": mark,
        "mark_label": mark_label,
    }


def _finding_id(question: str) -> int | None:
    for match in _FINDING_ID_RE.finditer(normalise(question)):
        value = match.group(1) or match.group(2)
        if value:
            return int(value)
    return None


def _finding_kind_from_question(question: str) -> str | None:
    text = normalise(question)
    if "visual_finding" in text or "visual finding" in text or "sjónræn" in text:
        return "visual_finding"
    if "phase3_finding" in text or "phase3 finding" in text or "phase 3" in text:
        return "phase3_finding"
    return None


# ---------------------------------------------------------------------------
# Selected-record context
# ---------------------------------------------------------------------------


def _positive_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _context_identity(
    *,
    kind: str,
    project_id: str,
    run_id: str,
    finding_kind: str = "",
    finding_id: int | None = None,
    comparison_id: int | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "kind": kind,
        "project_id": project_id,
        "run_id": run_id,
    }
    if finding_id is not None:
        payload["finding_kind"] = finding_kind
        payload["finding_id"] = finding_id
    if comparison_id is not None:
        payload["comparison_id"] = comparison_id
    return payload


def validate_context(
    contract: Mapping[str, Any],
    context: Mapping[str, Any] | None,
    *,
    project_id: str | None = None,
) -> dict[str, Any]:
    """Resolve an optional selected-record reference against this contract.

    The caller may name a record, but it cannot choose the project or the
    analysis run. Both identities are compared with the authoritative current
    scope, and the record itself must still exist and be current in the exact
    contract that produced this answer. A rejected reference is never replaced
    with a project-wide answer.
    """

    if context is None:
        return {"status": "absent"}

    if not isinstance(context, Mapping):
        return {"status": "rejected", "reason": "context_invalid"}

    kind = _text(context.get("kind"))
    context_project = _text(context.get("project_id"))
    context_run = _text(context.get("run_id"))
    contract_run = _text(_mapping(contract.get("run")).get("run_id"))

    if not project_id or not _text(project_id):
        return {"status": "rejected", "reason": "context_project_unproven"}
    if not context_project or context_project != _text(project_id):
        return {"status": "rejected", "reason": "context_project_mismatch"}
    if not context_run or not contract_run or context_run != contract_run:
        if not context_run or not contract_run:
            return {"status": "rejected", "reason": "context_run_unproven"}
        return {"status": "rejected", "reason": "context_run_mismatch"}

    if kind == "finding":
        finding_kind = _text(context.get("finding_kind"))
        finding_id = _positive_int(context.get("finding_id"))
        if not finding_kind or finding_id is None:
            return {"status": "rejected", "reason": "context_id_invalid"}
        matches = [
            _mapping(record)
            for record in _sequence(contract.get("findings"))
            if _text(_mapping(record).get("kind")) == finding_kind
            and _positive_int(_mapping(record).get("finding_id")) == finding_id
        ]
        if not matches:
            return {"status": "rejected", "reason": "context_record_not_found"}
        if len(matches) > 1:
            return {"status": "rejected", "reason": "context_record_ambiguous"}
        record = matches[0]
        if record.get("machine_stale"):
            return {"status": "rejected", "reason": "context_record_stale"}
        item = _finding_item(record)
        return {
            "status": "resolved",
            "kind": "finding",
            "record": record,
            "item": item,
            "identity": _context_identity(
                kind="finding",
                project_id=_text(project_id),
                run_id=contract_run,
                finding_kind=finding_kind,
                finding_id=finding_id,
            ),
        }

    if kind == "comparison":
        comparison_id = _positive_int(context.get("comparison_id"))
        if comparison_id is None:
            return {"status": "rejected", "reason": "context_id_invalid"}
        matches = [
            _mapping(record)
            for record in _sequence(_mapping(contract.get("comparisons")).get("items"))
            if _positive_int(_mapping(record).get("comparison_id")) == comparison_id
        ]
        if not matches:
            return {"status": "rejected", "reason": "context_record_not_found"}
        if len(matches) > 1:
            return {"status": "rejected", "reason": "context_record_ambiguous"}
        record = matches[0]
        if record.get("machine_stale"):
            return {"status": "rejected", "reason": "context_record_stale"}
        item = _comparison_item(record)
        return {
            "status": "resolved",
            "kind": "comparison",
            "record": record,
            "item": item,
            "identity": _context_identity(
                kind="comparison",
                project_id=_text(project_id),
                run_id=contract_run,
                comparison_id=comparison_id,
            ),
        }

    return {"status": "rejected", "reason": "context_kind_invalid"}


def _context_rejection_text(reason: str) -> Msg:
    factory = _CONTEXT_REASONS.get(reason, _CONTEXT_REASONS["context_invalid"])
    return join(factory(), AS.CONTEXT_CLOSING(), sep=" ")


# ---------------------------------------------------------------------------
# Intent contract
# ---------------------------------------------------------------------------


def _context_target_from_question(text: str) -> str:
    wants_finding = _contains_any(
        text,
        "athugasemd",
        "funning",
        "funn",
        "finding",
        "observation",
        "issue",
        "remark",
    )
    wants_comparison = _contains_any(
        text, "samanbur", "comparison", "compared", "compare", "saman"
    )
    if wants_finding and not wants_comparison:
        return "finding"
    if wants_comparison and not wants_finding:
        return "comparison"
    return ""


def _context_mode_from_question(text: str, target: str) -> str:
    if _contains_any(
        text,
        "gogn",
        "sonnun",
        "sonnunargogn",
        "evidence",
        "styd",
        "support",
        "source",
        "sources",
        "documentation",
        "provenance",
        "what data",
    ):
        return "evidence"
    if _contains_any(
        text,
        "opna",
        "opnadu",
        "syndu",
        "syna",
        "syna mer",
        "open",
        "show",
        "display",
        "navigate",
        "jump to",
        "go to",
    ):
        return "open"
    if target == "comparison" and _contains_any(
        text,
        "hafnad",
        "hafna",
        "samthykkt",
        "samthykkja",
        "admit",
        "admitted",
        "admission",
        "refus",
        "reject",
        "accept",
        "approve",
        "declin",
        "notad",
        "notadur",
    ) and _contains_any(
        text,
        "af hverju",
        "hvers vegna",
        "hvernig",
        "why",
        "what reason",
        "for what reason",
    ):
        return "admission"
    if _contains_any(
        text, "teikning", "teikningar", "drawing", "drawings", "sheet", "sheets"
    ):
        return "drawings"
    if target in {"", "finding"} and _contains_any(
        text,
        "fyrirspurn",
        "inquiry",
        "galli",
        "defect",
        "alvarleiki",
        "severity",
        "stada",
        "status",
        "flagged",
        "marked",
        "advisory",
    ):
        return "status"
    return "explain"


def _short_context_followup(text: str) -> str | None:
    """Map a short, clearly record-relative follow-up to a context mode.

    This is deliberately a closed vocabulary, not a general conversation model.
    The engine only applies it when the caller supplied an already validated
    selected-record context; without one it remains unsupported rather than
    guessing which record the user meant. Longer questions keep the normal
    explicit-intent path.
    """

    if not text or len(text.split()) > 6:
        return None
    # A genuine comparison/coverage question keeps its explicit intent even when
    # a record happens to be selected.
    if _contains_any(
        text,
        "bera saman",
        "samanbur",
        "compare",
        "comparison",
        "takmarkan",
        "takmork",
        "limitation",
        "coverage",
        "ocr",
        "vlm",
        "spurning",
        "question",
    ):
        return None
    if _contains_any(
        text,
        "hvada gogn",
        "hvada sonnun",
        "what evidence",
        "show evidence",
        "evidence",
        "what data",
        "what sources",
        "which sources",
    ):
        return "evidence"
    if _contains_any(
        text,
        "opna",
        "opnadu",
        "syndu",
        "syna",
        "open",
        "show",
        "open it",
        "show it",
        "open this",
        "show this",
        "display",
        "go to",
        "jump to",
    ):
        return "open"
    if _contains_any(
        text,
        "hvad er stad",
        "hver er stad",
        "stadan",
        "what is the status",
        "status",
        "current status",
        "review status",
    ):
        return "status"
    if _contains_any(
        text,
        "af hverju",
        "hvers vegna",
        "why",
        "hvad segir",
        "what does it say",
        "explain",
        "utskyring",
        "what is it",
        "tell me more",
    ):
        return "explain"
    return None


def _context_requested(text: str, parameters: Mapping[str, Any]) -> bool:
    """True only for a clearly record-relative question.

    Explicit identifiers always keep their existing intent. A coverage question
    that merely contains "þessari yfirferð" is not a selected-record question.
    """

    if parameters.get("finding_id") is not None:
        return False
    if parameters.get("drawing_identifier"):
        return False
    if parameters.get("mark"):
        return False
    if _text(parameters.get("drawing_status")) in {"resolved", "ambiguous", "not_found"}:
        return False
    if _text(parameters.get("mark_status")) in {"ambiguous", "not_found"}:
        return False
    if not _DEICTIC_RE.search(text):
        return False
    # "þessi teikning" / "þessari teikningu" is a drawing reference, not the
    # selected finding/comparison. It must keep the existing drawing-resolution
    # path (and its clarification when no drawing identifier is supplied).
    if re.search(
        r"\b(?:thessi|thessa|thessar|thessari|thessum)\s+teikning"
        r"|\b(?:this|that|these|those)\s+(?:drawing|drawings|sheet|sheets)",
        text,
    ):
        return False
    # "í þessari yfirferð" is the whole review, not a selected record.
    if re.search(
        r"\b(?:thessi|thessa|thessar|thessari|thessum|this|that)\s+(?:yfirfer|review)",
        text,
    ):
        return False
    has_record_noun = _contains_any(
        text,
        "athugasemd",
        "funning",
        "funn",
        "finding",
        "observation",
        "issue",
        "remark",
        "samanbur",
        "comparison",
    )
    coverage_like = _contains_any(
        text,
        "yfirfer",
        "ocr",
        "vlm",
        "takmarkan",
        "takmork",
        "gat ekki",
        "ekki yfirfar",
        "review",
        "limitation",
        "coverage",
        "could not",
        "not checked",
        "not reviewed",
    )
    return has_record_noun or not coverage_like


def interpret_question(
    question: str,
    contract: Mapping[str, Any],
    *,
    context_available: bool = False,
) -> dict[str, Any]:
    """Classify one question into the explicit intent contract.

    The rules are ordered and mutually exclusive. A question outside every rule
    is ``unsupported``; it is never mapped to a nearby intent. Record-relative
    wording is recognised separately; it is only answerable when the caller also
    supplies a validated selected-record context. ``context_available`` enables
    the closed set of short follow-ups (for example "af hverju?" / "why?") that
    are meaningless without a selected finding or comparison.
    """

    raw = _text(question)
    text = normalise(raw)
    if not text:
        return {
            "intent": "unsupported",
            "supported": False,
            "parameters": {},
            "reason": "empty_question",
        }

    references = _resolve_references(raw, contract)
    parameters = dict(references)
    parameters["finding_id"] = _finding_id(raw)
    parameters["finding_kind"] = _finding_kind_from_question(raw)

    def result(intent: str, **extra: Any) -> dict[str, Any]:
        payload = {
            "intent": intent,
            "supported": True,
            "parameters": parameters,
        }
        payload.update(extra)
        return payload

    if _context_requested(text, parameters):
        target = _context_target_from_question(text)
        parameters["context_target"] = target
        parameters["context_mode"] = _context_mode_from_question(text, target)
        return result("context.record")

    # Local visual assistance is a distinct coverage question even when the
    # phrase also contains "notað".
    if _contains_any(
        text,
        "vlm",
        "sjonlikan",
        "vision model",
        "visual model",
        "vision language",
        "visual language",
        "multimodal",
        "local model",
    ) or _contains(text, "stadbundid", "likan"):
        return result("coverage.vlm")
    if "ocr" in text:
        return result("coverage.ocr")
    if _contains_any(
        text, "r-j7", "rj7", "chain member", "chain-member", "member dimension"
    ) or (
        _contains(text, "member") and _contains_any(text, "chain", "overall", "contradict")
    ) or (
        _contains(text, "hlutm")
        and _contains_any(text, "kedj", "heildarmal", "stangast")
    ):
        # "R-J7" is the rule name here, not a drawing reference. The generic
        # identifier resolver sees the token as an unknown mark; that must not
        # turn a rule question into a not-found refusal.
        if (
            _text(parameters.get("mark_status")) == "not_found"
            and normalise(parameters.get("mark_token")) in {"r-j7", "rj7"}
        ):
            parameters.update(
                {"mark": None, "mark_status": "absent", "mark_token": None}
            )
        return result("findings.chain_member")
    if _contains_any(
        text, "af hverju", "hvers vegna", "why", "what reason", "for what reason"
    ) and _contains_any(
        text, "bera saman", "samanbur", "compare", "comparison", "compared"
    ):
        return result("coverage.why_not_compared")
    if _contains_any(text, "takmarkan", "takmork", "limitation") or (
        _contains(text, "gat", "ekki", "yfirfar")
        or _contains(text, "ekki", "yfirfara")
        or _contains(text, "could", "not", "review")
        or _contains(text, "not", "checked")
        or _contains(text, "not", "examined")
        or _contains(text, "not", "confirm")
        or _contains_any(text, "unchecked", "unverified")
    ):
        return result("coverage.limitations")

    # A short follow-up such as "af hverju?" / "why?" is answerable only from an
    # explicitly selected record. It never falls back to a project-wide answer.
    if (
        context_available
        and parameters.get("finding_id") is None
        and not parameters.get("drawing_identifier")
        and not parameters.get("mark")
        and _text(parameters.get("drawing_status")) not in {"resolved", "ambiguous", "not_found"}
        and _text(parameters.get("mark_status")) not in {"ambiguous", "not_found"}
    ):
        followup_mode = _short_context_followup(text)
        if followup_mode:
            parameters["context_target"] = ""
            parameters["context_mode"] = followup_mode
            return result("context.record")

    if parameters.get("finding_id") is not None:
        return result("findings.by_id")

    if (
        "hafnad" in text
        or "hafna" in text
        or _contains_any(text, "rejected", "reject", "declined", "dismissed")
    ):
        return result("findings.rejected")
    if _contains_any(
        text, "samthykkt", "sampsykkt", "accepted", "accept", "approved", "approve"
    ):
        return result("findings.accepted")
    if _contains_any(
        text,
        "hversu marg",
        "hversu morg",
        "fjoldi",
        "how many",
        "number of",
        "count of",
    ) and _contains_any(
        text,
        "athugasemd",
        "finding",
        "observation",
        "issue",
        "adgreind",
        "yfirferdarmal",
        "review issue",
        "distinct issue",
    ):
        return result("findings.count")
    if _contains_any(
        text,
        "hversu marg",
        "hversu morg",
        "fjoldi",
        "how many",
        "number of",
        "count of",
    ) and _contains_any(text, "samanbur", "comparison"):
        return result("comparisons.count")
    if (
        (
            _contains_any(text, "eftir", "oyfirfar", "bidur", "bidja")
            and _contains_any(text, "yfirfar", "athugasemd")
        )
        or _contains(text, "ekki", "yfirfar")
        or _contains_any(
            text,
            "left to review",
            "remain to review",
            "remains to be reviewed",
            "remaining to review",
            "remain to be reviewed",
            "to be reviewed",
            "pending",
            "unreviewed",
            "not yet reviewed",
            "what is still open",
        )
        or (
            _contains_any(text, "still open", "still pending")
            and _contains_any(text, "finding", "athugasemd", "observation")
        )
    ):
        return result("findings.pending")
    if _contains_any(
        text,
        "oleyst",
        "opnar spurningar",
        "vantar",
        "unresolved",
        "open questions",
        "open items",
        "missing",
        "outstanding",
        "incomplete",
        "still open",
    ) and _contains_any(text, "teikning", "drawing", "sheet"):
        return result("drawings.unresolved")
    if _contains_any(
        text,
        "mismunandi",
        "vikja",
        "vikur",
        "different",
        "differ",
        "mismatch",
        "deviat",
        "disagree",
        "inconsisten",
        "not equal",
        "not the same",
    ) or _contains(text, "munur", "mal"):
        return result("comparisons.different")
    if _contains_any(
        text, "jafnir", "jafn", "samsvara", "equal", "match", "agree", "identical", "same"
    ) and _contains_any(
        text, "samanbur", "comparison", "comparisons", "value", "values", "measurements"
    ):
        return result("comparisons.equal")
    if _contains_any(
        text,
        "bornar saman",
        "bera saman",
        "samanburdir",
        "compared",
        "comparison",
        "comparisons",
    ) and _contains_any(
        text,
        "hvada",
        "hverjir",
        "hvaða",
        "which",
        "what",
        "list",
        "show",
        "give",
        "tell",
    ):
        return result("comparisons.list")

    if _contains_any(text, "athugasemd", "finding", "observation", "issue", "remark"):
        if parameters.get("drawing_status") in {"resolved", "ambiguous", "not_found"}:
            return result("findings.for_drawing")
        if parameters.get("mark_status") in {"ambiguous", "not_found"}:
            return result("findings.for_drawing")
        if _contains_any(
            text,
            "tengjast",
            "tengist",
            "relate",
            "related",
            "for drawing",
            "on drawing",
            "about drawing",
            "regarding",
            "belong",
            "linked",
            "tied to",
        ) and _contains_any(text, "teikning", "drawing", "sheet"):
            return result("findings.for_drawing")
        if _contains_any(
            text, "hvada", "hverjar", "hver", "which", "what", "list", "show", "tell"
        ):
            return result("findings.list")

    if _contains_any(
        text,
        "hvad fannst",
        "yfirlit",
        "hvernig for",
        "nidurstadan",
        "what did the review find",
        "what did the review show",
        "what was found",
        "overview",
        "summary",
        "review summary",
        "review overview",
        "how did the review go",
        "review result",
    ):
        return result("overview.summary")
    if _contains_any(
        text, "bornar saman", "samanbur", "comparison", "compared"
    ):
        return result("comparisons.list")
    if _contains_any(text, "athugasemd", "finding", "observation"):
        return result("findings.list")
    if (
        _contains_any(text, "hvad er", "hversu") and "mal" in text
    ) or _contains_any(
        text,
        "which dimensions",
        "what dimensions",
        "which dimension",
        "what dimension",
    ):
        return result("comparisons.list")

    return {
        "intent": "unsupported",
        "supported": False,
        "parameters": parameters,
        "reason": "no_supported_intent",
    }


# ---------------------------------------------------------------------------
# Authoritative retrieval
# ---------------------------------------------------------------------------


def _finding_drawings(finding: Mapping[str, Any]) -> list[str]:
    """Every drawing identifier a finding touches (subject and references).

    Mirrors ``findingDrawings`` in the Results projection: source and target
    sides, all located sides, own ``target_references`` and any legacy
    ``linked_drawings``.
    """

    evidence = _mapping(finding.get("evidence"))
    found: set[str] = set()
    for key in ("source", "target"):
        side = _mapping(evidence.get(key))
        identifier = _text(side.get("drawing_identifier"))
        if identifier:
            found.add(identifier)
    for key in ("source_locations", "target_locations"):
        for side in _sequence(evidence.get(key)):
            identifier = _text(_mapping(side).get("drawing_identifier"))
            if identifier:
                found.add(identifier)
    for reference in _sequence(evidence.get("target_references")):
        identifier = _text(_mapping(reference).get("drawing_identifier"))
        if identifier:
            found.add(identifier)
    for linked in _sequence(evidence.get("linked_drawings")):
        identifier = _text(_mapping(linked).get("drawing_identifier"))
        if identifier:
            found.add(identifier)
    return sorted(found)


def _finding_subject_drawings(finding: Mapping[str, Any]) -> list[str]:
    """Observed source drawings only (never a target reference).

    Mirrors ``sourceDrawings`` in the Results projection: prefer explicit source
    locations, then the source side, and exclude any side whose evidence was not
    actually observed.
    """

    evidence = _mapping(finding.get("evidence"))
    locations = _sequence(evidence.get("source_locations"))
    sides = locations if locations else [_mapping(evidence.get("source"))]
    found: set[str] = set()
    for side in sides:
        item = _mapping(side)
        if item.get("observed_evidence") is False:
            continue
        identifier = _text(item.get("drawing_identifier"))
        if identifier:
            found.add(identifier)
    return sorted(found)


def _finding_marks(finding: Mapping[str, Any]) -> set[str]:
    """Explicit element marks attached to a finding, normalised."""

    marks: set[str] = set()

    def add(value: Any) -> None:
        text = _text(value)
        if text:
            marks.add(normalise(text))

    add(finding.get("element_identifier"))
    add(finding.get("subject_key"))
    for key in ("provenance", "revision_pair", "cross_view"):
        block = _mapping(finding.get(key))
        add(block.get("element_identifier"))
        add(block.get("subject_key"))
    evidence = _mapping(finding.get("evidence"))
    for key in ("source", "target"):
        side = _mapping(evidence.get(key))
        add(side.get("element_identifier"))
        add(side.get("marker_label"))
    for key in ("source_locations", "target_locations"):
        for side in _sequence(evidence.get(key)):
            add(_mapping(side).get("element_identifier"))
    return marks


def _finding_item(finding: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "kind": "finding",
        "finding_kind": _text(finding.get("kind")),
        "finding_id": _int(finding.get("finding_id")),
        "rule_id": _text(finding.get("rule_id")) or None,
        "category": _text(finding.get("category")) or None,
        "issue_class": _text(finding.get("issue_class")) or None,
        "severity": _text(finding.get("severity")) or None,
        "review_status": _text(finding.get("review_status"), "unreviewed"),
        "machine_stale": bool(finding.get("machine_stale")),
        "title_is": _text(finding.get("title_is")),
        "summary_is": _text(finding.get("summary_is")),
        "uncertainty_is": _text(finding.get("uncertainty_is")) or None,
        "title_en": _text(finding.get("title_en")) or None,
        "summary_en": _text(finding.get("summary_en")) or None,
        "uncertainty_en": _text(finding.get("uncertainty_en")) or None,
        "element_identifier": _text(finding.get("element_identifier")) or None,
        "source_input_ids": list(
            str(item) for item in _sequence(finding.get("source_input_ids"))
        ),
        "drawings": _finding_subject_drawings(finding),
        "linked_drawings": _finding_drawings(finding),
        "chain_member": (
            dict(_mapping(finding.get("chain_member")))
            if _mapping(finding.get("chain_member"))
            else None
        ),
    }


def _comparison_item(comparison: Mapping[str, Any]) -> dict[str, Any]:
    source_side = _mapping(comparison.get("source_side"))
    target_side = _mapping(comparison.get("target_side"))
    state = _text(comparison.get("comparison_state"))
    return {
        "kind": "comparison",
        "comparison_id": _int(comparison.get("comparison_id")),
        "comparison_kind": _text(comparison.get("comparison_kind")) or None,
        "comparison_state": state or None,
        "outcome": _text(comparison.get("outcome")) or None,
        "classification": _text(comparison.get("classification")) or None,
        "machine_stale": bool(comparison.get("machine_stale")),
        "machine_stale_reason": _text(comparison.get("machine_stale_reason"))
        or None,
        "element_identifier": _text(comparison.get("element_identifier")) or None,
        "property_name": _text(comparison.get("property_name")) or None,
        "direction": _text(comparison.get("direction")) or None,
        "scope": _text(comparison.get("scope")) or None,
        "unit": _text(comparison.get("unit")) or None,
        "source_identifier": _text(comparison.get("source_identifier")) or None,
        "target_identifier": _text(comparison.get("target_identifier")) or None,
        "source_drawing": _text(source_side.get("drawing_identifier"))
        or _text(comparison.get("source_identifier"))
        or None,
        "target_drawing": _text(target_side.get("drawing_identifier"))
        or _text(comparison.get("target_identifier"))
        or None,
        "source_value": _text(comparison.get("source_value")) or None,
        "target_value": _text(comparison.get("target_value")) or None,
        "delta": comparison.get("delta"),
        "source_page_uid": _text(comparison.get("source_page_uid")) or None,
        "target_page_uid": _text(comparison.get("target_page_uid")) or None,
        "review_note": None,
    }


def _localise_item_texts(item: dict[str, Any], locale: str) -> None:
    """Add the requested-language item text next to the unchanged ``*_is`` field.

    English uses the contract's ``*_en`` sibling when the producer has an English
    message; otherwise the Icelandic text is carried (a declared gap until the
    producer is converted), never a fabricated translation.
    """

    for base in ("title", "summary", "uncertainty"):
        is_key = f"{base}_is"
        if is_key not in item:
            continue
        if locale == "en":
            english = item.get(f"{base}_en")
            item[base] = english if isinstance(english, str) and english else item.get(is_key)
        else:
            item[base] = item.get(is_key)


def _all_findings(contract: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_finding_item(_mapping(finding)) for finding in _sequence(contract.get("findings"))]


def _current_comparisons(contract: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [
        _comparison_item(_mapping(item))
        for item in _sequence(_mapping(contract.get("comparisons")).get("items"))
        if not _mapping(item).get("machine_stale")
    ]


def _review_counts(findings: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for finding in findings:
        status = _text(finding.get("review_status"), "unreviewed")
        counts[status] = counts.get(status, 0) + 1
    return counts


def _coverage_facts(contract: Mapping[str, Any]) -> dict[str, Any]:
    coverage = _mapping(contract.get("analysis_coverage"))
    native = _mapping(contract.get("native_dimension_comparison")) or _mapping(
        coverage.get("native_dimension_comparison")
    )
    ocr = _mapping(coverage.get("ocr_engineering_evidence"))
    documentary = _mapping(coverage.get("ocr_documentary_coverage"))
    documentary_qualification = _mapping(
        coverage.get("ocr_documentary_qualification")
    )
    measurement = _mapping(coverage.get("measurement_subject_coverage"))
    dimension_chain = _mapping(coverage.get("dimension_chain_coverage"))
    dimension_chain_member = _mapping(
        coverage.get("dimension_chain_member_coverage")
    )
    foundation_pad = _mapping(coverage.get("foundation_pad_coverage"))
    opening_schedule = _mapping(coverage.get("opening_schedule_coverage"))
    opening_property = _mapping(coverage.get("opening_property_coverage"))
    level_consistency = _mapping(coverage.get("level_consistency_coverage"))
    identity = _mapping(coverage.get("identity_coverage"))
    extraction = _mapping(coverage.get("extraction"))
    questions = _mapping(contract.get("questions"))
    inventory = _mapping(contract.get("inventory"))
    reconciliation = _mapping(inventory.get("reconciliation"))
    analysis_mode = _mapping(contract.get("analysis_mode"))
    v2 = _mapping(analysis_mode.get("v2"))
    v1 = _mapping(contract.get("v1_visual")) or _mapping(analysis_mode.get("v1"))
    local_vlm = _mapping(contract.get("local_vlm"))
    source_freshness = _mapping(contract.get("source_freshness"))

    refusal_counts = _mapping(native.get("refusal_counts"))
    cross_revision_refusal_counts = _mapping(native.get("cross_revision_refusal_counts"))

    question_items = _sequence(questions.get("items"))
    if questions.get("available") and question_items:
        questions_open = sum(
            1 for item in question_items if _text(_mapping(item).get("status")) == "open"
        )
    else:
        questions_open = _int(v2.get("unresolved_mandatory")) + _int(
            v2.get("unresolved_advisory")
        )

    native_status = _text(native.get("status")) or None
    native_incomplete = native.get("engineering_complete") is False
    engineering_rules = _text(coverage.get("engineering_rules"), "not_run")
    vlm_coverage = _mapping(local_vlm.get("coverage"))
    gap_reasons: list[str] = []
    if _int(extraction.get("alternative_required")):
        gap_reasons.append("alternative_read_required")
    if _int(ocr.get("annotations_total")) and _int(ocr.get("comparison_admitted")) < _int(
        ocr.get("annotations_total")
    ):
        gap_reasons.append("ocr_evidence_advisory")
    if native_status not in {None, "completed", "not_applicable"}:
        gap_reasons.append(f"native_{native_status}")
    if native_incomplete:
        gap_reasons.append("native_incomplete")
    if native.get("cross_view_limited") or native.get("cross_revision_limited"):
        gap_reasons.append("cross_comparison_limited")
    if native.get("project_property_limited"):
        gap_reasons.append("project_property_limited")
    if engineering_rules not in {"complete", "not_applicable"}:
        gap_reasons.append(f"engineering_rules_{engineering_rules}")
    if v2 and _mapping(v2).get("partial_coverage"):
        gap_reasons.append("v2_partial_coverage")
    engineering_complete = not gap_reasons

    return {
        "status": _text(coverage.get("overall_status"))
        or _text(coverage.get("status"), "not_evaluated"),
        "coverage_status": _text(coverage.get("status")),
        "task_complete": coverage.get("task_complete"),
        "engineering_complete": engineering_complete,
        "engineering_gap_reasons": gap_reasons,
        "pages_total": _int(coverage.get("pages_total")),
        "pages_evaluated": _int(coverage.get("pages_evaluated")),
        "extraction": {
            "extracted": _int(extraction.get("extracted")),
            "alternative_required": _int(extraction.get("alternative_required")),
            "failed": _int(extraction.get("failed")),
            "pending": _int(extraction.get("pending")),
        },
        "identity": {
            "resolved": _int(identity.get("resolved_pages")),
            "ambiguous": _int(identity.get("ambiguous_pages")),
            "unresolved": _int(identity.get("unresolved_pages")),
            "ocr_supported": _int(identity.get("ocr_supported_pages")),
            "conflicting": _int(identity.get("conflicting_pages")),
            "competing_titleblock": _int(identity.get("competing_titleblock_pages")),
            # EV-11A: the cross-sheet identity-coverage state and its limitation.
            "state": _text(identity.get("state")) or None,
            "drawing_pages": _int(identity.get("drawing_pages")),
            "drawing_pages_with_identifier": _int(
                identity.get("drawing_pages_with_identifier")
            ),
            "limitation": _text(identity.get("limitation")) or None,
        },
        "ocr": {
            "required_pages": _int(coverage.get("ocr_required_pages")),
            "completed_pages": _int(coverage.get("ocr_completed_pages")),
            "regions_total": _int(coverage.get("ocr_regions_total")),
            "regions_completed": _int(coverage.get("ocr_regions_completed")),
            "regions_unread": _int(coverage.get("ocr_regions_unread")),
            "annotations_total": _int(ocr.get("annotations_total")),
            "annotations_current": _int(ocr.get("annotations_current")),
            "annotations_stale": _int(ocr.get("annotations_stale")),
            "geometry_corroborated": _int(ocr.get("geometry_corroborated")),
            "comparison_admitted": _int(ocr.get("comparison_admitted")),
            "advisory": _int(ocr.get("observed_advisory"))
            + _int(ocr.get("ambiguous_advisory"))
            + _int(ocr.get("other_advisory")),
            # CR5: advisory OCR drawing-body documentary candidates. These are
            # evidence visibility only; they are never admitted references.
            "documentary_candidates": _int(documentary.get("candidates_total")),
            "documentary_pages": _int(documentary.get("pages_with_candidates")),
            "documentary_corroborated": _int(documentary.get("corroborated_total")),
            "documentary_not_present": _int(documentary.get("not_present_total")),
            "documentary_authority": _text(documentary.get("authority")) or None,
            "documentary_qualified": _int(
                documentary_qualification.get("qualified_total")
            ),
            "documentary_qualified_observations": _int(
                documentary_qualification.get("qualified_observations")
            ),
            "documentary_qualification_authority": (
                _text(documentary_qualification.get("authority")) or None
            ),
        },
        "engineering_rules": engineering_rules,
        "measurement_subjects": {
            "version": _text(measurement.get("measurement_subject_version")),
            "grid_axis_span": _int(
                _mapping(measurement.get("subject_class_counts")).get("grid_axis_span")
            ),
            "distinct_identities": _int(
                measurement.get("qualified_distinct_identities")
            ),
            "withheld": _int(measurement.get("withheld_observations")),
            "comparison_admitted": _int(
                measurement.get("comparison_admitted_subjects")
            ),
            "comparison_authority": _text(measurement.get("comparison_authority")),
        },
        "dimension_chain": {
            "version": _text(dimension_chain.get("version")),
            "status": _text(dimension_chain.get("status")),
            "qualified_chains": _int(dimension_chain.get("qualified_chains")),
            "raster_qualified_chains": _int(
                dimension_chain.get("raster_qualified_chains")
            ),
            "consistent_exact": _int(dimension_chain.get("consistent_exact")),
            "consistent_within_rounding": _int(
                dimension_chain.get("consistent_within_rounding")
            ),
            "arithmetic_disagreements": _int(
                dimension_chain.get("arithmetic_disagreements")
            ),
            "pages_applicable": _int(dimension_chain.get("pages_applicable")),
            "refused_candidates": {
                str(k): _int(v)
                for k, v in _mapping(dimension_chain.get("refused_candidates")).items()
            },
            "authority": _text(dimension_chain.get("authority")),
        },
        "chain_member": {
            "version": _text(dimension_chain_member.get("version")),
            "status": _text(dimension_chain_member.get("status")),
            "qualified_chains": _int(
                dimension_chain_member.get("qualified_chains")
            ),
            "signature_chains": _int(
                dimension_chain_member.get("signature_chains")
            ),
            "advisory_inquiries": _int(
                dimension_chain_member.get("advisory_inquiries")
            ),
            "gated_out": _int(dimension_chain_member.get("gated_out")),
            "members_skipped_by_gate": _int(
                dimension_chain_member.get("members_skipped_by_gate")
            ),
            "members_without_usable_ends": _int(
                dimension_chain_member.get("members_without_usable_ends")
            ),
            "members_lost_millimetre_qualification": _int(
                dimension_chain_member.get(
                    "members_lost_millimetre_qualification"
                )
            ),
            "readings_included": _int(
                dimension_chain_member.get("readings_included")
            ),
            "authority": _text(dimension_chain_member.get("authority")),
            "scope_is": _text(dimension_chain_member.get("explanation_is")),
        },
        "foundation_pad": {
            "version": _text(foundation_pad.get("version")),
            "status": _text(foundation_pad.get("status")),
            "type_definitions": _int(foundation_pad.get("type_definitions")),
            "occurrences": _int(foundation_pad.get("occurrences")),
            "completed_checks": _int(foundation_pad.get("completed_checks")),
            "consistent": _int(foundation_pad.get("consistent")),
            "inconsistent": _int(foundation_pad.get("inconsistent")),
            "pages_applicable": _int(foundation_pad.get("pages_applicable")),
            "refused_candidates": {
                str(k): _int(v)
                for k, v in _mapping(foundation_pad.get("refused_candidates")).items()
            },
            "authority": _text(foundation_pad.get("authority")),
        },
        "opening_schedule": {
            "version": _text(opening_schedule.get("version")),
            "status": _text(opening_schedule.get("status")),
            "schedule_pages": _int(opening_schedule.get("schedule_pages")),
            "types_defined": _int(opening_schedule.get("types_defined")),
            "occurrences": _int(opening_schedule.get("occurrences")),
            "completed_checks": _int(opening_schedule.get("completed_checks")),
            "consistent": _int(opening_schedule.get("consistent")),
            "inconsistent": _int(opening_schedule.get("inconsistent")),
            "excluded_pages": _int(opening_schedule.get("excluded_pages")),
            "pages_applicable": _int(opening_schedule.get("pages_applicable")),
            "authority": _text(opening_schedule.get("authority")),
        },
        "opening_property": {
            "version": _text(opening_property.get("version")),
            "status": _text(opening_property.get("status")),
            "observations": _int(opening_property.get("observations")),
            "completed_checks": _int(opening_property.get("completed_checks")),
            "consistent": _int(opening_property.get("consistent")),
            "inconsistent": _int(opening_property.get("inconsistent")),
            "distinct_claims": _int(opening_property.get("distinct_claims")),
            "collapsed_duplicates": _int(
                opening_property.get("collapsed_duplicates")
            ),
            "incompatible_basis_pairs": _int(
                opening_property.get("incompatible_basis_pairs")
            ),
            "incompatible_basis_claims": _int(
                opening_property.get("incompatible_basis_claims")
            ),
            "schedule_pages": _int(opening_property.get("schedule_pages")),
            "hole_pages": _int(opening_property.get("hole_pages")),
            "authority": _text(opening_property.get("authority")),
        },
        "level_consistency": {
            "version": _text(level_consistency.get("version")),
            "pages_with_level_sets": _int(
                level_consistency.get("pages_with_level_sets")
            ),
            "completed_checks": _int(level_consistency.get("completed_checks")),
            "consistent": _int(level_consistency.get("consistent")),
            "inconsistent": _int(level_consistency.get("inconsistent")),
            "distinct_claims": _int(level_consistency.get("distinct_claims")),
            "refused_counts": {
                str(k): _int(v)
                for k, v in _mapping(level_consistency.get("refused_counts")).items()
            },
            "authority": "advisory_type_level_cross_drawing_level_coordination",
        },
        "native": {
            "status": native_status,
            "engineering_complete": native.get("engineering_complete"),
            "pairs_considered": _int(native.get("pairs_considered")),
            "pairs_admitted": _int(native.get("pairs_admitted")),
            "pairs_refused": _int(native.get("pairs_refused")),
            "cross_view_status": _text(native.get("cross_view_status")) or None,
            "cross_revision_status": _text(native.get("cross_revision_status")) or None,
            "cross_view_limited": bool(native.get("cross_view_limited")),
            "cross_revision_limited": bool(native.get("cross_revision_limited")),
            "cross_view_pairs_admitted": _int(native.get("cross_view_pairs_admitted")),
            "cross_view_refusal_events": _int(native.get("cross_view_refusal_events")),
            "cross_revision_pairs_admitted": _int(
                native.get("cross_revision_pairs_admitted")
            ),
            "cross_revision_pairs_refused": _int(
                native.get("cross_revision_pairs_refused")
            ),
            "grid_correspondence_status": _text(
                native.get("grid_correspondence_status")
            )
            or None,
            "grid_correspondence_systems_confirmed": _int(
                native.get("grid_correspondence_systems_confirmed")
            ),
            "grid_correspondence_value_independent_systems_confirmed": _int(
                native.get("grid_correspondence_value_independent_systems_confirmed")
            ),
            "grid_correspondence_pairs_admitted": _int(
                native.get("grid_correspondence_pairs_admitted")
            ),
            "grid_correspondence_value_independent_pairs_admitted": _int(
                native.get("grid_correspondence_value_independent_pairs_admitted")
            ),
            "grid_correspondence_pairs_with_value_difference": _int(
                native.get("grid_correspondence_pairs_with_value_difference")
            ),
            "grid_correspondence_different_comparisons": _int(
                native.get("grid_correspondence_different_comparisons")
            ),
            "grid_correspondence_pairs_refused": _int(
                native.get("grid_correspondence_pairs_refused")
            ),
            "grid_correspondence_limited": bool(
                native.get("grid_correspondence_limited")
            ),
            "related_page_pairs_without_subject": _int(
                native.get("related_page_pairs_without_subject")
            ),
            "refusal_counts": {str(k): _int(v) for k, v in refusal_counts.items()},
            "cross_revision_refusal_counts": {
                str(k): _int(v) for k, v in cross_revision_refusal_counts.items()
            },
        },
        "comparison_pair_coverage": dict(
            _mapping(_mapping(contract.get("comparisons")).get("pair_coverage"))
        ),
        "questions_total": _int(questions.get("total")),
        "questions_open": questions_open,
        "questions_available": bool(questions.get("available")),
        "inventory": {
            "total_files": _int(inventory.get("total_files")),
            "total_pages": _int(inventory.get("total_pages")),
            "processed_pages": _int(inventory.get("processed_pages")),
            "incomplete_pages": _int(inventory.get("incomplete_pages")),
            "failed_pages": _int(inventory.get("failed_pages")),
            "alternative_required_pages": _int(
                inventory.get("alternative_required_pages")
            ),
            "unsupported_inputs": _int(reconciliation.get("unsupported_inputs")),
            "failed_inputs": _int(reconciliation.get("failed_inputs")),
        },
        "analysis_mode": {
            "mode": _text(analysis_mode.get("mode"), "v1"),
            "recorded": bool(analysis_mode.get("recorded")),
        },
        "v2": {
            "execution_status": _text(v2.get("execution_status")) or None,
            "engineering_complete": v2.get("engineering_complete"),
            "partial_coverage": v2.get("partial_coverage"),
            "unresolved_mandatory": _int(v2.get("unresolved_mandatory")),
            "unresolved_advisory": _int(v2.get("unresolved_advisory")),
        }
        if v2
        else None,
        "v1": {
            "execution_status": _text(v1.get("execution_status")) or None,
            "provider_state": _text(v1.get("provider_state")) or None,
        }
        if v1
        else None,
        "vlm": {
            "available": bool(local_vlm.get("available")),
            "status": _text(local_vlm.get("status"), "not_run"),
            "status_label": _VLM_STATUS_LABELS.get(
                _text(local_vlm.get("status"), "not_run"),
                _text(local_vlm.get("status"), "not_run"),
            ),
            "note_is": _text(local_vlm.get("note_is")) or None,
            "engineering_admitted": _int(local_vlm.get("engineering_admitted")),
            "comparisons_created": _int(local_vlm.get("comparisons_created")),
            "findings_created": _int(local_vlm.get("findings_created")),
            "advisory_only": bool(local_vlm.get("advisory_only")),
            "planned": _int(vlm_coverage.get("planned")),
            "model_calls": _int(
                vlm_coverage.get("model_calls", vlm_coverage.get("calls"))
            ),
            "visual_candidates": _int(
                vlm_coverage.get("visual_candidates")
                if vlm_coverage.get("visual_candidates") is not None
                else vlm_coverage.get("advisory_candidates")
            ),
            "coverage": dict(vlm_coverage),
        },
        "source_freshness": {
            "current": source_freshness.get("current"),
            "stale": bool(source_freshness.get("stale")),
            "verification_limited": bool(
                source_freshness.get("verification_limited")
            ),
            "changed_files": len(_sequence(source_freshness.get("changed_files"))),
            "missing_files": len(_sequence(source_freshness.get("missing_files"))),
            "unreadable_files": len(
                _sequence(source_freshness.get("unreadable_files"))
            ),
        },
        "technical_limitations": [
            str(item)
            for item in list(_sequence(coverage.get("limitations")))
            + list(_sequence(documentary.get("limitations")))
            if str(item).strip()
        ],
    }


def _scope_facts(contract: Mapping[str, Any]) -> dict[str, Any]:
    run = _mapping(contract.get("run"))
    return {
        "run_id": _text(run.get("run_id")),
        "source_root": _text(run.get("source_root")),
        "run_status": _text(run.get("status")),
        "total_files": _int(run.get("total_files")),
        "total_pages": _int(run.get("total_pages")),
        "contract_version": _text(contract.get("contract_version")),
        "generated_at": _text(contract.get("generated_at")),
        "current": _mapping(contract.get("source_freshness")).get("current"),
        "stale": bool(_mapping(contract.get("source_freshness")).get("stale")),
    }


def _findings_summary(findings: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    current = [finding for finding in findings if not finding.get("machine_stale")]
    stale = [finding for finding in findings if finding.get("machine_stale")]

    def status_count(items: Sequence[Mapping[str, Any]], status: str) -> int:
        return sum(
            1
            for finding in items
            if _text(finding.get("review_status"), "unreviewed") == status
        )

    return {
        "total": len(findings),
        "current": len(current),
        "stale": len(stale),
        "current_by_review_status": _review_counts(current),
        "total_by_review_status": _review_counts(findings),
        "pending_current": sum(
            1
            for finding in current
            if _text(finding.get("review_status"), "unreviewed")
            in _PENDING_STATUSES
        ),
        "pending_stale": sum(
            1
            for finding in stale
            if _text(finding.get("review_status"), "unreviewed")
            in _PENDING_STATUSES
        ),
        "accepted": status_count(findings, "accepted"),
        "rejected": status_count(findings, "rejected"),
        "resolved": status_count(findings, "resolved"),
        "accepted_current": status_count(current, "accepted"),
        "rejected_current": status_count(current, "rejected"),
        "resolved_current": status_count(current, "resolved"),
    }


def _issue_groups_facts(
    contract: Mapping[str, Any],
    findings: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    groups = contract.get("finding_issue_groups") or []
    keys = {
        f"{_text(finding.get('finding_kind') or finding.get('kind') or 'phase3_finding')}:"
        f"{_int(finding.get('finding_id'))}"
        for finding in findings
        if finding.get("finding_id") is not None
    }
    selected: list[dict[str, Any]] = []
    occurrences = 0
    for group in groups:
        if not isinstance(group, Mapping):
            continue
        member_keys = set(group.get("member_keys") or ())
        overlap = member_keys & keys
        if not overlap:
            continue
        occurrences += len(overlap)
        selected.append(
            {
                "issue_key": _text(group.get("issue_key")),
                "rule_id": _text(group.get("rule_id")),
                "category": _text(group.get("category")),
                "issue_class": _text(group.get("issue_class")),
                "title_is": _text(group.get("title_is")),
                "subject_is": _text(group.get("subject_is")),
                "occurrences": len(overlap),
                "total_occurrences": _int(group.get("occurrence_count")),
                "affected_drawing_count": _int(group.get("affected_drawing_count")),
                "review_state": _text(group.get("review_state")),
                "severity": _text(group.get("severity")),
                "package_context": _text(group.get("package_context")),
                "related_issue_keys": list(group.get("related_issue_keys") or ()),
            }
        )
    summary = _mapping(contract.get("issue_grouping"))
    roles = _mapping(_mapping(contract.get("inventory")).get("document_role_summary"))
    return {
        "version": _text(summary.get("version")),
        "method": _text(summary.get("method")),
        "distinct": len(selected),
        "occurrences": occurrences,
        "groups": selected,
        "by_issue_class": dict(summary.get("by_issue_class") or {}),
        "by_review_state": dict(summary.get("by_review_state") or {}),
        "compiled_documents": _int(roles.get("compiled_or_repeated_candidate")),
        "document_roles": dict(roles),
        "authority": "presentation_grouping_only_no_finding_mutation",
    }


def retrieve_facts(
    contract: Mapping[str, Any],
    interpretation: Mapping[str, Any],
    *,
    context_resolution: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Layer 1: authoritative facts for one interpreted question.

    A resolved drawing or mark reference scopes every current finding and
    comparison used by the answer. The assistant never drops a resolved
    reference and answers project-wide. A validated selected-record context
    scopes the same facts to that one current record.
    """

    intent = _text(interpretation.get("intent"), "unsupported")
    parameters = dict(_mapping(interpretation.get("parameters")))
    all_findings = _all_findings(contract)
    all_comparisons = _current_comparisons(contract)
    coverage = _coverage_facts(contract)
    context_focus: dict[str, Any] | None = None

    drawing = _text(parameters.get("drawing_identifier"))
    drawing_scope: dict[str, Any] | None = None
    if drawing:
        key = normalise(drawing)
        file_inputs = _input_ids_for_drawing(contract, drawing)
        drawing_scope = {
            "drawing_identifier": drawing,
            "findings": [
                finding
                for finding in all_findings
                if _finding_matches_drawing(finding, key, file_inputs)
            ],
            "comparisons": [
                comparison
                for comparison in all_comparisons
                if normalise(comparison.get("source_drawing")) == key
                or normalise(comparison.get("target_drawing")) == key
            ],
            "input_ids": sorted(file_inputs),
        }

    mark = _text(parameters.get("mark"))
    mark_label = _text(parameters.get("mark_label")) or mark
    mark_scope: dict[str, Any] | None = None
    if not mark and _text(parameters.get("mark_status")) == "not_found":
        mark_scope = {
            "mark": _text(parameters.get("mark_token")),
            "matched": 0,
            "findings": [],
            "comparisons": [],
            "status": "not_found",
        }
    elif mark:
        mark_key = normalise(mark)
        mark_keys = {mark_key}
        short_mark = re.split(r"[:/|]", mark)[-1].strip()
        if short_mark:
            mark_keys.add(normalise(short_mark))
        scoped_findings = [
            finding
            for finding in all_findings
            if mark_keys & _finding_marks(finding)
        ]
        scoped_comparisons = [
            comparison
            for comparison in all_comparisons
            if normalise(comparison.get("element_identifier")) == mark_key
        ]
        mark_scope = {
            "mark": mark_label,
            "mark_key": mark,
            "matched": len(scoped_comparisons),
            "findings": scoped_findings,
            "comparisons": scoped_comparisons,
        }

    scope_applied: dict[str, Any] | None = None
    scoped_findings = all_findings
    scoped_comparisons = all_comparisons
    if drawing_scope is not None:
        scoped_findings = list(drawing_scope["findings"])
        scoped_comparisons = list(drawing_scope["comparisons"])
        scope_applied = {
            "kind": "drawing",
            "label": drawing,
            "findings_total": len(scoped_findings),
            "comparisons_total": len(scoped_comparisons),
        }
    elif mark_scope is not None:
        scoped_findings = list(mark_scope.get("findings") or ())
        scoped_comparisons = list(mark_scope.get("comparisons") or ())
        scope_applied = {
            "kind": "mark",
            "label": _text(mark_scope.get("mark")),
            "findings_total": len(scoped_findings),
            "comparisons_total": len(scoped_comparisons),
            "status": _text(mark_scope.get("status")) or None,
        }

    if context_resolution and context_resolution.get("status") == "resolved":
        context_kind = _text(context_resolution.get("kind"))
        item = dict(_mapping(context_resolution.get("item")))
        if context_kind == "finding":
            scoped_findings = [item]
            scoped_comparisons = []
            context_focus = {
                "status": "resolved",
                "kind": "finding",
                "finding_kind": item.get("finding_kind"),
                "finding_id": item.get("finding_id"),
                "review_status": item.get("review_status"),
                "severity": item.get("severity"),
                "machine_stale": bool(item.get("machine_stale")),
            }
        elif context_kind == "comparison":
            scoped_findings = []
            scoped_comparisons = [item]
            context_focus = {
                "status": "resolved",
                "kind": "comparison",
                "comparison_id": item.get("comparison_id"),
                "comparison_state": item.get("comparison_state"),
                "machine_stale": bool(item.get("machine_stale")),
            }
        scope_applied = {
            "kind": "selected_record",
            "label": (
                f"athugasemd #{_int(item.get('finding_id'))}"
                if context_kind == "finding"
                else f"samanburður #{_int(item.get('comparison_id'))}"
            ),
            "findings_total": len(scoped_findings),
            "comparisons_total": len(scoped_comparisons),
        }

    facts: dict[str, Any] = {
        "intent": intent,
        "scope": _scope_facts(contract),
        "parameters": parameters,
        "scope_applied": scope_applied,
        "mark_scope": mark_scope,
        "findings": _findings_summary(scoped_findings),
        "issue_groups": _issue_groups_facts(contract, scoped_findings),
        "comparisons": _comparison_summary(
            scoped_comparisons,
            0
            if scope_applied
            else _int(_mapping(contract.get("comparisons")).get("stale_count")),
        ),
        "coverage": coverage,
        "data": {
            "findings": scoped_findings,
            "current_findings": [
                finding for finding in scoped_findings if not finding.get("machine_stale")
            ],
            "comparisons": scoped_comparisons,
        },
    }
    if context_focus is not None:
        facts["context"] = context_focus
    if drawing_scope is not None:
        facts["drawing_scope"] = drawing_scope
    return facts


def _comparison_summary(
    comparisons: Sequence[Mapping[str, Any]], stale_count: int = 0
) -> dict[str, Any]:
    groups = {
        "equal": 0,
        "different": 0,
        "notComparable": 0,
        "unresolved": 0,
        "incomplete": 0,
        "unknown": 0,
    }
    by_state: dict[str, int] = {}
    claim_signatures: set[tuple[str, ...]] = set()
    for item in comparisons:
        state = _text(item.get("comparison_state")) or "unknown"
        by_state[state] = by_state.get(state, 0) + 1
        group = comparison_group_key(state)
        groups[group] = groups.get(group, 0) + 1
        element = _text(item.get("element_identifier"))
        prop = _text(item.get("property_name"))
        direction = _text(item.get("direction"))
        if element and prop and direction:
            claim_signatures.add(
                (
                    element,
                    prop,
                    direction,
                    state,
                    _text(
                        item.get("source_value_normalized")
                        or item.get("source_value_raw")
                    ),
                    _text(
                        item.get("target_value_normalized")
                        or item.get("target_value_raw")
                    ),
                    _text(item.get("source_unit") or item.get("unit")),
                    _text(item.get("target_unit") or item.get("unit")),
                )
            )
    return {
        "current": len(comparisons),
        "stale": stale_count,
        "equal": groups["equal"],
        "different": groups["different"],
        "not_comparable": groups["notComparable"],
        "unresolved": groups["unresolved"],
        "incomplete": groups["incomplete"],
        "unknown": groups["unknown"],
        "other": groups["unresolved"] + groups["incomplete"] + groups["unknown"],
        "by_group": groups,
        "group_labels": {
            key: comparison_group_label(key) for key in groups
        },
        "by_state": by_state,
        "by_scope": _count_by(comparisons, "scope"),
        "distinct_claims": len(claim_signatures),
        "different_revision_change": sum(
            1
            for item in comparisons
            if item.get("comparison_state") == _STATE_DIFFERENT
            and item.get("classification") == _REVISION_CHANGE
        ),
        "by_kind": _count_by(comparisons, "comparison_kind"),
    }


def _count_by(items: Iterable[Mapping[str, Any]], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        value = _text(item.get(key), "unknown")
        counts[value] = counts.get(value, 0) + 1
    return counts


def _input_ids_for_drawing(
    contract: Mapping[str, Any], drawing_identifier: str
) -> set[str]:
    key = normalise(drawing_identifier)
    found: set[str] = set()
    for file in _sequence(_mapping(contract.get("inventory")).get("files")):
        item = _mapping(file)
        if normalise(item.get("drawing_identifier")) == key:
            identifier = _text(item.get("input_id"))
            if identifier:
                found.add(identifier)
    return found


def _finding_matches_drawing(
    finding: Mapping[str, Any], key: str, input_ids: set[str]
) -> bool:
    identifiers = list(finding.get("linked_drawings") or ()) + list(
        finding.get("drawings") or ()
    )
    if any(normalise(identifier) == key for identifier in identifiers):
        return True
    if input_ids and set(finding.get("source_input_ids") or ()) & input_ids:
        return True
    return False


# ---------------------------------------------------------------------------
# Icelandic presentation (Layer 2)
# ---------------------------------------------------------------------------


def _n(value: Any) -> str:
    return f"{_int(value):,}".replace(",", ".")


def _coverage_label(status: str) -> str:
    return _COVERAGE_STATUS_LABELS.get(status, status)


def _coverage_pages_phrase(status: str, evaluated: int, total: int) -> str:
    """Truthful page-coverage phrase for modern and legacy runs.

    A legacy run can have processed pages before pass-scoped coverage rows
    existed. Reporting "0 of N evaluated" would falsely suggest the drawings were
    never read; the honest fact is that reading coverage was not recorded.
    """

    if total > 0 and evaluated == 0 and status == "not_evaluated":
        return (
            f"{_n(total)} síður skráðar; lestrarþekja þessarar keyrslu er ekki metin"
        )
    return f"{_n(evaluated)} af {_n(total)} síðum metnar"


def _review_status_is(status: str) -> str:
    return _REVIEW_STATUS_LABELS.get(status, status)


def _finding_line(item: Mapping[str, Any]) -> str:
    identifier = f"#{_int(item.get('finding_id'))}"
    title = _text(item.get("title_is"), "Athugasemd")
    drawings = ", ".join(item.get("drawings") or ()) or "óþekkt teikning"
    status = _review_status_is(_text(item.get("review_status"), "unreviewed"))
    stale = " · eldri niðurstaða" if item.get("machine_stale") else ""
    return f"{identifier} {title} ({drawings}; {status}{stale})"


def _comparison_line(item: Mapping[str, Any]) -> str:
    subject = (
        _text(item.get("element_identifier"))
        or _text(item.get("source_identifier"))
        or "óþekkt auðkenni"
    )
    property_name = _text(item.get("property_name"), "eiginleiki")
    unit = _text(item.get("unit"))
    source = _text(item.get("source_value"), "?")
    target = _text(item.get("target_value"), "?")
    return (
        f"{subject} · {property_name}: {source}{(' ' + unit) if unit else ''} "
        f"á móti {target}{(' ' + unit) if unit else ''} "
        f"({_text(item.get('source_drawing'), '?')} / {_text(item.get('target_drawing'), '?')})"
    )


def _public_facts(facts: Mapping[str, Any]) -> dict[str, Any]:
    """Facts safe for transport: summaries and counts, no full row lists."""

    public = {
        key: value
        for key, value in facts.items()
        if key not in {"data", "drawing_scope"}
    }
    mark_scope = _mapping(public.get("mark_scope"))
    if mark_scope:
        public["mark_scope"] = {
            key: value
            for key, value in mark_scope.items()
            if key not in {"findings", "comparisons"}
        }
    return public


def _scope_prefix(facts: Mapping[str, Any]) -> str:
    scoped = _mapping(facts.get("scope_applied"))
    label = _text(scoped.get("label"))
    if not label:
        return ""
    if _text(scoped.get("kind")) == "drawing":
        return f"Fyrir teikningu {label}: "
    return f"Fyrir auðkennið {label}: "


def _scope_warnings(facts: Mapping[str, Any]) -> list[str]:
    scope = _mapping(facts.get("scope"))
    coverage = _mapping(facts.get("coverage"))
    freshness = _mapping(coverage.get("source_freshness"))
    warnings: list[str] = []
    if freshness.get("stale"):
        warnings.append(
            "ATHUGIÐ: upprunateikningar hafa breyst, horfið eða eru ekki læsilegar "
            "eftir greininguna. Niðurstöðurnar hér eru varðveittar sögulegar "
            "niðurstöður og staðfesta ekki núverandi skrár."
        )
    elif freshness.get("verification_limited"):
        warnings.append(
            "ATHUGIÐ: ekki tókst að sannreyna að upprunateikningar séu óbreyttar. "
            "Vélræn staðfesting er felld niður þar til sannreyning tekst."
        )
    if _text(scope.get("run_status")) not in {"completed", ""}:
        warnings.append(
            f"Athugið: keyrslan er ekki í lokastöðu (staða: {_text(scope.get('run_status'))})."
        )
    return warnings


def _comparison_breakdown_text(summary: Mapping[str, Any], *, include_zero: bool = False) -> str:
    labels = (
        ("equal", "jafnir"),
        ("different", "mismunandi"),
        ("not_comparable", "ekki sambærilegir"),
        ("unresolved", "óleystir"),
        ("incomplete", "ófullnægjandi gögn"),
        ("unknown", "óskilgreindir"),
    )
    parts = [
        f"{label}: {_n(summary.get(key))}"
        for key, label in labels
        if include_zero or _int(summary.get(key))
    ]
    return ", ".join(parts) if parts else "engir"


def _comparison_claim_qualifier(summary: Mapping[str, Any]) -> str:
    """Truthful scope note for a comparison count (GENERALIZATION-4H).

    A page-pair record is not necessarily a distinct engineering claim, and a
    type-level comparison is not a physical-instance agreement. The qualifier
    never changes a count and never makes a new engineering claim.
    """

    total = _int(summary.get("current"))
    distinct = _int(summary.get("distinct_claims"))
    scopes = _mapping(summary.get("by_scope"))
    parts: list[str] = []
    if total and 0 < distinct < total:
        parts.append(f"Þær byggja á {_n(distinct)} ólíkum gildisviðföngum.")
    if total and _int(scopes.get("type_level")) == total:
        parts.append(
            "Allir eru á gerðarstigi (type_level) og staðfesta ekki að um sama "
            "líkamlega einingu sé að ræða."
        )
    project_property = _int(scopes.get("project_scoped_explicit_property"))
    if project_property:
        parts.append(
            f"{_n(project_property)} þeirra eru skýrðir eiginleikar "
            "(hæðarmerki eða steypuhula) bornir saman innan sama skýrts "
            "verkefnisviðs. Þeir staðfesta tegundarlegt verkefnissamræmi, ekki "
            "líkamlega einingu."
        )
    return (" " + " ".join(parts)) if parts else ""


def _engineering_gap_text(reasons: Sequence[Any]) -> str:
    labels = {
        "alternative_read_required": "sumar síður voru ekki lesnar úr vektorgögnum",
        "ocr_evidence_advisory": "OCR-gögn eru ráðgefandi",
        "native_failed": "V1 samanburður mistókst",
        "native_stopped": "V1 samanburður stöðvaðist",
        "native_interrupted": "V1 samanburður rofnaði",
        "native_paused": "V1 samanburður er í bið",
        "native_incomplete": "V1 samanburður er ófullnægjandi",
        "cross_comparison_limited": "fjölteikningssamanburður er takmarkaður",
        "project_property_limited": (
            "verkefnaskýrður eiginleikasamanburður er takmarkaður"
        ),
        "v2_partial_coverage": "V2 þekja er hlutlæg",
    }
    parts: list[str] = []
    for reason in reasons:
        text = _text(reason)
        if not text:
            continue
        if text.startswith("native_"):
            label = labels.get(text, f"V1 staða: {text[7:]}")
        elif text.startswith("engineering_rules_"):
            label = "verkfræðireglur lauk ekki"
        else:
            label = labels.get(text, text.replace("_", " "))
        if label not in parts:
            parts.append(label)
    return "; ".join(parts)


def _overview_answer(facts: Mapping[str, Any]) -> tuple[str, list[str]]:
    findings = _mapping(facts.get("findings"))
    comparisons = _mapping(facts.get("comparisons"))
    coverage = _mapping(facts.get("coverage"))
    coverage_status = _text(coverage.get("status"))
    total = _int(findings.get("total"))
    current = _int(findings.get("current"))
    stale = _int(findings.get("stale"))
    pending = _int(findings.get("pending_current"))
    accepted = _int(findings.get("accepted_current"))
    rejected = _int(findings.get("rejected_current"))
    equal = _int(comparisons.get("equal"))
    comparison_total = _int(comparisons.get("current"))
    scope_prefix = _scope_prefix(facts)

    if total == 0:
        first = "Engar athugasemdir eru skráðar í þessari yfirferð."
    elif total == 1:
        first = (
            "Í yfirferðinni er 1 skráð athugasemd. "
            f"Í gildandi niðurstöðu: {_n(current)}. "
            f"Eldri/úreltar: {_n(stale)}. "
            f"Staða í gildandi niðurstöðu: {_n(pending)} óyfirfarin, "
            f"{_n(accepted)} samþykkt, {_n(rejected)} hafnað."
        )
    else:
        first = (
            f"Í yfirferðinni eru {_n(total)} skráðar athugasemdir. "
            f"Í gildandi niðurstöðu: {_n(current)}. "
            f"Eldri/úreltar: {_n(stale)}. "
            f"Staða í gildandi niðurstöðu: {_n(pending)} óyfirfarnar, "
            f"{_n(accepted)} samþykktar, {_n(rejected)} hafnaðar."
        )

    groups = _mapping(facts.get("issue_groups"))
    distinct = _int(groups.get("distinct"))
    if distinct and total and distinct < total:
        first += (
            f" Þau byggja á {_n(distinct)} aðgreindum yfirferðarmálum; "
            f"{_n(total)} tilvik eru endurtekin framsetning sömu atriða, ekki "
            "sjálfstæð hönnunarvilla hvert um sig."
        )
        if _int(groups.get("compiled_documents")):
            first += (
                " Að minnsta kosti ein upprunaskrá er líklega samantekt eða "
                "endurtekin framsetning og er ekki útilokuð sjálfkrafa."
            )

    if comparison_total == 0:
        second = "Engir samanburðir eru skráðir í gildandi niðurstöðu."
        stale_comparisons = _int(comparisons.get("stale"))
        if stale_comparisons:
            second += (
                f" {_n(stale_comparisons)} eldri samanburðarfærslur eru "
                "varðveittar sem saga en teljast ekki með í gildandi niðurstöðu."
            )
    elif comparison_total == 1:
        second = f"Skráður er 1 samanburður: {_comparison_breakdown_text(comparisons)}."
    else:
        second = (
            f"Skráðir eru {_n(comparison_total)} samanburðir: "
            f"{_comparison_breakdown_text(comparisons)}."
        )

    engineering_complete = bool(coverage.get("engineering_complete"))
    complete = (
        coverage_status
        in {
            "fully_analyzed",
            "analyzed_with_findings",
            "analyzed_with_no_reportable_findings",
        }
        and engineering_complete
    )
    third = (
        f"Þekja: {_coverage_label(coverage_status)} "
        f"({_coverage_pages_phrase(coverage_status, _int(coverage.get('pages_evaluated')), _int(coverage.get('pages_total')))})."
    )
    measurement = _mapping(coverage.get("measurement_subjects"))
    grid_subjects = _int(measurement.get("grid_axis_span"))
    if grid_subjects:
        native = _mapping(coverage.get("native"))
        grid_admitted = _int(native.get("grid_correspondence_pairs_admitted"))
        grid_systems = _int(native.get("grid_correspondence_systems_confirmed"))
        grid_value_independent = _int(
            native.get("grid_correspondence_value_independent_systems_confirmed")
        )
        grid_value_independent_pairs = _int(
            native.get("grid_correspondence_value_independent_pairs_admitted")
        )
        grid_different = _int(
            native.get("grid_correspondence_different_comparisons")
        )
        if grid_admitted:
            qualification = (
                f"{_n(grid_value_independent)} gildisfrjálsra hnitnetssamsvarana"
                if grid_value_independent
                else f"{_n(grid_systems)} staðfestra hnitnetssamsvarana"
            )
            different_note = (
                f" {_n(grid_different)} þeirra sýndu frábrugðið skráð gildi og "
                "eru rannsóknarathuganir, ekki staðfestir gallar."
                if grid_different
                else ""
            )
            third += (
                f" Þar af eru {_n(grid_subjects)} grid-ásviðföng skráð sem viðföng; "
                f"{_n(grid_admitted)} þeirra voru borin saman innan "
                f"{qualification}. Samsvörunin þarf ekki jöfn mæld gildi; gildin "
                "eru borin saman eftir að samsvörunin er staðfest."
                f"{different_note} Önnur eru ekki borin saman."
            )
        else:
            third += (
                f" Þar af eru {_n(grid_subjects)} grid-ásviðföng "
                f"({_n(measurement.get('distinct_identities'))} ólík ásauðkenni) "
                "skráð sem viðföng en ekki sem samanburðir."
            )
    chain = _mapping(coverage.get("dimension_chain"))
    chain_checked = _int(chain.get("qualified_chains"))
    if chain_checked:
        chain_different = _int(chain.get("arithmetic_disagreements"))
        chain_note = (
            f" {_n(chain_different)} þeirra bera samlagningarmun og eru "
            "rannsóknarathuganir, ekki staðfestir gallar."
            if chain_different
            else ""
        )
        chain_raster = _int(chain.get("raster_qualified_chains"))
        raster_note = (
            f" {_n(chain_raster)} þeirra eru rasterhæfðar úr skönnuðum "
            "teikningum og aðskildar frá native PDF-vektorheimild; þær eru "
            "ábendingar, ekki staðfesting."
            if chain_raster
            else ""
        )
        third += (
            f" Samfelld víddarkeðja: {_n(chain_checked)} keðja athuguð; "
            f"{_n(chain.get('consistent_exact'))} samsvara nákvæmlega, "
            f"{_n(chain.get('consistent_within_rounding'))} innan námundunarmarka."
            f"{chain_note}{raster_note} Keðjutengslin eru staðfest af víddarlínum, "
            "endamörkum, sýn og mælikvarða án notkunar prentaðra gilda."
        )
    elif _text(chain.get("status")) == "not_applicable":
        third += (
            " Engin hæf samfelld víddarkeðja með samsíða heildarmáli fannst; "
            "það er ekki staðfesting á að víddir séu réttar."
        )
    foundation = _mapping(coverage.get("foundation_pad"))
    foundation_checked = _int(foundation.get("completed_checks"))
    foundation_consistent = _int(foundation.get("consistent"))
    if foundation_checked:
        foundation_different = _int(foundation.get("inconsistent"))
        foundation_note = (
            f" {_n(foundation_different)} þeirra víkja frá gerð og eru "
            "rannsóknarathuganir, ekki staðfestir gallar."
            if foundation_different
            else ""
        )
        third += (
            f" Undirstöðugerð á grunnmynd: {_n(foundation_checked)} "
            f"samanburðir á {_n(foundation.get('type_definitions'))} gerðum; "
            f"{_n(foundation.get('consistent'))} samræmast gerðarteikningu."
            f"{foundation_note} Pörun byggir á prentuðu gerðarmerki og lokuðu "
            "rúmfræðilegu þversniði, ekki á jöfnum prentuðum gildum, og "
            "fullyrðir ekki um sama líkamlega undirstöðu."
        )
    elif _text(foundation.get("status")) == "partial":
        third += (
            " Undirstöðugerð á grunnmynd: gerðar- eða grunnmyndargögn fundust "
            "en enginn samanburður var samþykktur; það er ekki staðfesting á að "
            "stærðir séu réttar."
        )
    opening = _mapping(coverage.get("opening_schedule"))
    opening_checked = _int(opening.get("completed_checks"))
    if opening_checked:
        opening_different = _int(opening.get("inconsistent"))
        opening_note = (
            f" {_n(opening_different)} þeirra eru ekki skráð í hurða- og "
            "gluggateikningunni og eru rannsóknarathuganir um skráningarvöntun, "
            "ekki staðfestir gallar."
            if opening_different
            else ""
        )
        third += (
            f" Hurða- og gluggategundir: {_n(opening_checked)} prentuð "
            f"opnunartákn athuguð á móti "
            f"{_n(opening.get('types_defined'))} skráðum tegundum; "
            f"{_n(opening.get('consistent'))} eru skráð."
            f"{opening_note} Samsvörun byggir á prentuðu merki og "
            "teikningaseríu, ekki á jöfnum mældum gildum, og fullyrðir ekki um "
            "eina líkamlega hurð eða glugga."
        )
    elif _text(opening.get("status")) == "partial":
        third += (
            " Hurða- og gluggategundir: skráning fannst en engin hæf "
            "opnunartákn voru borin saman; það er ekki staðfesting á að "
            "merkingar séu réttar."
        )
    opening_property = _mapping(coverage.get("opening_property"))
    property_checked = _int(opening_property.get("completed_checks"))
    property_claims = _int(opening_property.get("distinct_claims"))
    property_basis_refusals = _int(opening_property.get("incompatible_basis_pairs"))
    property_basis_claims = _int(opening_property.get("incompatible_basis_claims"))
    if property_checked or property_basis_refusals:
        property_note = (
            f" {_n(_int(opening_property.get('inconsistent')))} þeirra víkja frá "
            "innan sama mæligrunns og eru rannsóknarathuganir, ekki staðfestir "
            "gallar."
            if _int(opening_property.get("inconsistent"))
            else ""
        )
        basis_note = (
            f" {_n(property_basis_refusals)} pör smíðamála og gatmála voru "
            f"hafnað ({_n(property_basis_claims)} ólík tegund/eiginleiki) sem "
            "ósamrýmanlegum mæligrunni; engin skjalfest "
            "umreikningsheimild var notuð og tölulegur munur er ekki staðfest "
            "ósamræmi."
            if property_basis_refusals
            else ""
        )
        third += (
            f" Hurða- og gluggaeiginleikar: {_n(property_checked)} samanburðir "
            f"á {_n(property_claims)} ólíkum tegundum/eiginleikum á sama "
            "mæligrunni "
            f"({_n(_int(opening_property.get('consistent')))} samræmast)."
            f"{property_note}{basis_note} Sambandið byggir á prentuðu "
            "tegundarmerki, opnunarferningi og skýrri mælikvarða, ekki á jöfnum "
            "prentuðum gildum, og fullyrðir ekki um eina líkamlega opnun."
        )
    level = _mapping(coverage.get("level_consistency"))
    level_checked = _int(level.get("completed_checks"))
    level_pages = _int(level.get("pages_with_level_sets"))
    if level_checked:
        level_different = _int(level.get("inconsistent"))
        level_note = (
            f" {_n(level_different)} þeirra víkja frá og eru "
            "rannsóknarathuganir milli teikninga, ekki staðfestir gallar."
            if level_different
            else ""
        )
        third += (
            f" GK-hæðarsamræmi milli teikninga: {_n(level_checked)} "
            f"samanburðir á {_n(level_pages)} blaðsíðum með hæðarsett; "
            f"{_n(level.get('consistent'))} samræmast."
            f"{level_note} Hæðir eru paraðar eftir hækkandi röð innan "
            "hæðarsettsins í sama staðfesta verkefni og sömu teikningaseríu, "
            "ekki eftir nákvæmu tölugildi; þetta er töluleg röðunartenging, ekki "
            "sjálfstætt auðkennd hæð, og samanburðurinn fullyrðir ekki um "
            "útgáfuröð eða sama líkamlega ástand."
        )
    elif level_pages:
        third += (
            " GK-hæðarsamræmi milli teikninga: hæðarsett fundust en enginn "
            "samanburður var samþykktur; það er ekki staðfesting á að hæðir séu "
            "réttar."
        )
    if not engineering_complete:
        gap_text = _engineering_gap_text(
            _sequence(coverage.get("engineering_gap_reasons"))
        )
        third += " Verkfræðileg þekja er ekki full"
        if gap_text:
            third += f": {gap_text}"
        third += "."
    if comparison_total == 0 and not foundation_checked:
        caveat = (
            "Engir samanburðir voru gerðir; það er ekki staðfesting á því að "
            "teikningasafnið sé gallalaust."
        )
    elif equal == 0 and not foundation_consistent:
        caveat = (
            "Engir jafnir samanburðir voru skráðir; því er ekki hægt að fullyrða "
            "að skráð mæligildi samsvari."
        )
    elif complete:
        caveat = (
            "Jöfn gildi staðfesta samræmi þeirra mæligilda sem voru borin saman; "
            "þau staðfesta ekki hönnunina í heild."
        )
    else:
        caveat = (
            "Þekja er ekki full. Fjarvera athugasemda er ekki sönnun þess að "
            "teikningasafnið sé gallalaust."
        )
    return scope_prefix + " ".join([first, second, third, caveat]), []


def _chain_member_answer(
    facts: Mapping[str, Any],
) -> tuple[str, list[str]]:
    """R-J7: what the chain-member check is, what it examined and what it found.

    The answer restates persisted counts and finding summaries. It never states
    which printed value is correct and never calls the result a defect.
    """

    coverage = _mapping(facts.get("coverage"))
    block = _mapping(coverage.get("chain_member"))
    current = [
        finding
        for finding in _mapping(facts.get("data")).get("current_findings") or ()
        if _text(finding.get("rule_id")) == "R-J7"
    ]
    stale_count = sum(
        1
        for finding in _mapping(facts.get("data")).get("findings") or ()
        if _text(finding.get("rule_id")) == "R-J7" and finding.get("machine_stale")
    )
    qualified = _int(block.get("qualified_chains"))
    inquiries = _int(block.get("advisory_inquiries"))
    skipped = (
        _int(block.get("members_skipped_by_gate"))
        + _int(block.get("members_without_usable_ends"))
        + _int(block.get("members_lost_millimetre_qualification"))
        + _int(block.get("gated_out"))
    )
    intro = (
        "R-J7 ber hvert hlutmál í samfelldri víddarkeðju saman við teiknaða "
        "lengd sína úr endamörkum víddarlínunnar. Keðjan, sýnin, stefnan og "
        "mælikvarðinn eru skilgreind án þess að nota prentuðu gildin. Ef "
        "nákvæmlega eitt hlutmál víkur á meðan önnur hlutmál og heildarmálið "
        "stemma er búin til vélræn ábending fyrir yfirferðarmann; hún er ekki "
        "staðfest hönnunarvilla og segir ekki til um hvort talan eða teiknuð "
        "lengd er rétt."
    )
    if not block or _text(block.get("status")) in {"", "not_applicable"}:
        return (
            intro
            + " Engin hæf samfelld víddarkeðja með samsíða heildarmáli fannst í "
            "þessari yfirferð, svo athugunin var ekki beitt. Það er ekki "
            "staðfesting á að víddir séu réttar.",
            [],
        )
    parts = [intro]
    if qualified:
        inquiry_text = (
            "1 ábending R-J7 er skráð í gildandi niðurstöðu."
            if inquiries == 1
            else f"{_n(inquiries)} ábendingar R-J7 eru skráðar í gildandi niðurstöðu."
        )
        parts.append(
            f" Athuguð voru {_n(qualified)} víddarkeðja; {inquiry_text}"
        )
    else:
        parts.append(
            " Athugunin fann enga hæfa víddarkeðju í þessari keyrslu; það er "
            "ekki staðfesting á að víddir séu réttar."
        )
    if skipped:
        parts.append(
            f" {_n(skipped)} hlutmál eða keðja var ekki metin vegna "
            "valskilyrða, ófullnægjandi endamarka eða einingar; núll ábendingar "
            "þýða því ekki hreina niðurstöðu fyrir þau."
        )
    if stale_count:
        parts.append(
            f" {_n(stale_count)} eldri R-J7 ábending(ar) eru varðveittar en "
            "teljast ekki með í gildandi niðurstöðu."
        )
    if current:
        parts.append(" Eftirfarandi hlutmál stangast á við heildarmál keðjunnar:")
        for finding in current[:10]:
            parts.append(
                f" #{_int(finding.get('finding_id'))} "
                f"{_text(finding.get('summary_is'), _text(finding.get('title_is')))}"
            )
    else:
        parts.append(
            " Engin R-J7 ábending er í gildandi niðurstöðu. Það þýðir að ekki "
            "fannst eitt hlutmál sem víkur á meðan önnur hlutmál og "
            "heildarmálið stemma, ekki að allar víddir hafi verið bornar saman."
        )
    return " ".join(parts), []


def _findings_answer(facts: Mapping[str, Any]) -> tuple[str, list[str]]:
    findings = _mapping(facts.get("findings"))
    total = _int(findings.get("total"))
    current = _int(findings.get("current"))
    stale = _int(findings.get("stale"))
    counts = _mapping(findings.get("current_by_review_status"))
    groups = _mapping(facts.get("issue_groups"))
    distinct = _int(groups.get("distinct"))
    if total == 0:
        text = "Engar athugasemdir eru skráðar."
    elif distinct and distinct < total:
        text = (
            f"Samtals eru {_n(distinct)} aðgreind yfirferðarmál sem byggja á "
            f"{_n(total)} skráðum tilvikum. Endurtekin tilvik eru sama atriði í "
            "mörgum skrám, ekki sjálfstæð hönnunarvilla hvert um sig."
        )
    elif total == 1:
        text = "Samtals er 1 athugasemd skráð."
    else:
        text = f"Samtals eru {_n(total)} athugasemdir skráðar."
    text += (
        f" Í gildandi niðurstöðu: {_n(current)}. "
        f"Eldri/úreltar: {_n(stale)}."
    )
    if _int(groups.get("compiled_documents")):
        text += (
            " Að minnsta kosti ein upprunaskrá er líklega samantekt eða "
            "endurtekin framsetning; hún er ekki útilokuð og öll tilvik hennar "
            "eru varðveitt."
        )
    if counts:
        parts = ", ".join(
            f"{_review_status_is(status)}: {_n(count)}"
            for status, count in sorted(counts.items())
        )
        text += f" Staða í gildandi niðurstöðu: {parts}."
    return _scope_prefix(facts) + text, []


def _pending_answer(facts: Mapping[str, Any]) -> tuple[str, list[str]]:
    findings = _mapping(facts.get("findings"))
    pending = _int(findings.get("pending_current"))
    stale_pending = _int(findings.get("pending_stale"))
    if pending == 0:
        text = "Engar athugasemdir í gildandi niðurstöðu bíða yfirferðar."
    elif pending == 1:
        text = "1 athugasemd í gildandi niðurstöðu bíður yfirferðar."
    else:
        text = f"{_n(pending)} athugasemdir í gildandi niðurstöðu bíða yfirferðar."
    if stale_pending:
        text += (
            f" Auk þess eru {_n(stale_pending)} eldri athugasemdir óyfirfarnar; "
            "þær eru varðveittar sem saga en teljast ekki með í gildandi niðurstöðu."
        )
    return _scope_prefix(facts) + text, []


def _review_status_answer(
    facts: Mapping[str, Any], status: str, label: str
) -> tuple[str, list[str]]:
    findings = _mapping(facts.get("findings"))
    rejected = _int(findings.get("rejected"))
    accepted = _int(findings.get("accepted"))
    count = rejected if status == "rejected" else accepted
    current = (
        _int(findings.get("rejected_current"))
        if status == "rejected"
        else _int(findings.get("accepted_current"))
    )
    if status == "rejected":
        text = (
            (
                "1 athugasemd hefur verið hafnað. Hafnaðar athugasemdir "
                if count == 1
                else f"{_n(count)} athugasemdum hefur verið hafnað. Hafnaðar athugasemdir "
            )
            + "eru varðveittar í yfirferðarsögunni og eru ekki taldar með í "
            "sjálfgefna virka listanum."
        )
    else:
        text = (
            (
                "1 athugasemd hefur verið samþykkt. Samþykkt er "
                if count == 1
                else f"{_n(count)} athugasemdir hafa verið samþykktar. Samþykkt er "
            )
            + "mannleg ákvörðun og er aðskilin frá upprunalegri alvarleikaflokkun "
            "vélarinnar."
        )
    if current != count:
        text += (
            f" Þar af eru {_n(current)} í gildandi niðurstöðu; "
            f"{_n(count - current)} eru eldri eða úreltar."
        )
    return _scope_prefix(facts) + text, []


def _drawing_findings_answer(facts: Mapping[str, Any]) -> tuple[str, list[str]]:
    scoped = _mapping(facts.get("scope_applied"))
    label = _text(scoped.get("label"))
    kind = _text(scoped.get("kind"))
    if kind == "mark":
        subject = f"auðkennið {label}"
    else:
        subject = f"teikningu {label}"
    data = _mapping(facts.get("data"))
    items = list(data.get("findings") or ())
    current = [item for item in items if not item.get("machine_stale")]
    comparisons = list(data.get("comparisons") or ())
    if not items:
        text = (
            f"Engar athugasemdir eru skráðar fyrir {subject}. "
            "Það staðfestir ekki að hún sé rétt."
        )
    else:
        if len(items) == 1:
            text = (
                f"Fyrir {subject} er 1 athugasemd skráð; "
                f"{_n(len(current))} í gildandi niðurstöðu."
            )
        else:
            text = (
                f"Fyrir {subject} eru {_n(len(items))} athugasemdir skráðar; "
                f"{_n(len(current))} þeirra eru í gildandi niðurstöðu."
            )
    if comparisons:
        text += (
            " Auk þess er 1 samanburður skráður fyrir hana."
            if len(comparisons) == 1
            else f" Auk þess eru {_n(len(comparisons))} samanburðir skráðir fyrir hana."
        )
    return text, []


def _unresolved_answer(facts: Mapping[str, Any]) -> tuple[str, list[str]]:
    current = list(_mapping(facts.get("data")).get("current_findings") or ())
    open_findings = [
        finding
        for finding in current
        if _text(finding.get("review_status"), "unreviewed")
        not in _CLOSED_STATUSES
    ]
    grouped: dict[str, int] = {}
    for finding in open_findings:
        drawings = finding.get("drawings") or ["óþekkt teikning"]
        for drawing in drawings:
            grouped[drawing] = grouped.get(drawing, 0) + 1
    questions = _int(_mapping(facts.get("coverage")).get("questions_open"))
    if not grouped:
        text = "Engar teikningar hafa opin eða óyfirfarin atriði í gildandi niðurstöðu."
    elif len(grouped) == 1:
        text = (
            "1 teikning er með opin eða óyfirfarin atriði "
            f"({_n(len(open_findings))} atriði samtals)."
        )
    else:
        text = (
            f"{_n(len(grouped))} teikningar eru með opin eða óyfirfarin atriði "
            f"({_n(len(open_findings))} atriði samtals)."
        )
    if questions:
        text += (
            f" Auk þess eru {_n(questions)} opin greiningarspurningar skráðar; "
            "þær eru ekki athugasemdir og eru ekki staðfesting á villu."
        )
    document_completeness = sum(
        1
        for finding in open_findings
        if _text(finding.get("issue_class")) == "document_completeness"
    )
    reference_quality = sum(
        1
        for finding in open_findings
        if _text(finding.get("rule_id")) == "R-D1"
        and _text(finding.get("issue_class")) != "document_completeness"
    )
    if document_completeness:
        text += (
            f" {_n(document_completeness)} atriði eru skjalleg lok: tilvísun í "
            "teikningu sem er ekki í afhenta teikningasafninu. Það er ekki "
            "staðfest hönnunarvilla og ekki merki um að tilvísunin sé röng."
        )
    if reference_quality:
        text += (
            f" {_n(reference_quality)} atriði eru skjallegar gæðaspurningar "
            "(stytt/ógilt auðkenni eða tilvísun í annað verkefni)."
        )
    return _scope_prefix(facts) + text, []


def _comparison_answer(
    facts: Mapping[str, Any], mode: str
) -> tuple[str, list[str]]:
    comparisons = _mapping(facts.get("comparisons"))
    total = _int(comparisons.get("current"))
    equal = _int(comparisons.get("equal"))
    different = _int(comparisons.get("different"))
    revision_change = _int(comparisons.get("different_revision_change"))
    coverage = _mapping(facts.get("coverage"))
    property_cov = _mapping(coverage.get("opening_property"))
    property_checks = _int(property_cov.get("completed_checks"))
    property_claims = _int(property_cov.get("distinct_claims"))
    prefix = _scope_prefix(facts)

    def opening_note() -> str:
        if not property_checks:
            return ""
        return (
            f" Auk þess luku {_n(property_checks)} samanburðir á "
            f"opnunareiginleikum ({_n(property_claims)} ólík tegund/eiginleiki) "
            "á sama mæligrunni; þeir eru þekjuathuganir en ekki vistaðir "
            "teikningasamanburðir."
        )

    def scope(sentence: str) -> str:
        if not prefix:
            return sentence
        return f"{prefix}{sentence[0].lower()}{sentence[1:]}"

    if total == 0:
        sentence = (
            "Engir samanburðir eru skráðir í gildandi niðurstöðu. "
            "Það staðfestir ekki að teikningasafnið sé gallalaust."
        )
        stale = _int(comparisons.get("stale"))
        if stale:
            sentence += (
                f" {_n(stale)} eldri samanburðarfærslur eru varðveittar sem "
                "saga en teljast ekki með í gildandi niðurstöðu. Ný yfirferð á "
                "sömu teikningum getur endurreist gilda samanburði."
            )
        return scope(sentence) + opening_note(), []
    if mode == "count":
        if total == 1:
            sentence = (
                "Skráður er 1 samanburður í gildandi niðurstöðu: "
                f"{_comparison_breakdown_text(comparisons)}."
            )
        else:
            sentence = (
                f"Skráðir eru {_n(total)} samanburðir í gildandi niðurstöðu: "
                f"{_comparison_breakdown_text(comparisons)}."
            )
        return (
            scope(sentence + _comparison_claim_qualifier(comparisons))
            + opening_note(),
            [],
        )
    if mode == "equal":
        if equal == 0:
            sentence = "Engir jafnir samanburðir eru skráðir."
        elif equal == 1:
            sentence = "1 samanburður er jafn."
        else:
            sentence = f"{_n(equal)} samanburðir eru jafnir."
        text = scope(sentence) + (
            " Jafn samanburður þýðir að skráð mæligildi samsvara; hann staðfestir "
            "ekki hönnunina í heild."
        ) + _comparison_claim_qualifier(comparisons)
        return text + opening_note(), []
    if mode == "different":
        if different == 0:
            text = scope(
                "Engir mismunandi eða ósamræmdir samanburðir eru skráðir í "
                "gildandi niðurstöðu. Það þýðir aðeins að þau gildi sem voru borin "
                "saman stemma, ekki að allar teikningar séu réttar."
            )
        else:
            if different == 1:
                sentence = "1 samanburður sýnir mismunandi eða ósamræmt gildi."
            else:
                sentence = (
                    f"{_n(different)} samanburðir sýna mismunandi eða ósamræmd gildi."
                )
            text = scope(
                sentence
                + (
                    " Það er vélræn ábending"
                    if different == 1
                    else " Þau eru vélrænar ábendingar"
                )
                + " sem krefst yfirferðar, ekki staðfest hönnunarvilla."
            )
            if revision_change:
                text += (
                    f" Þar af eru {_n(revision_change)} skráðar breytingar milli "
                    "útgáfa (revision_change), sem eru venjuleg þróun teikningar "
                    "en ekki misræmi."
                )
        return text + opening_note(), []
    if total == 1:
        sentence = (
            "Skráður er 1 samanburður í gildandi niðurstöðu: "
            f"{_comparison_breakdown_text(comparisons)}."
        )
    else:
        sentence = (
            f"Skráðir eru {_n(total)} samanburðir í gildandi niðurstöðu: "
            f"{_comparison_breakdown_text(comparisons)}."
        )
    return scope(sentence) + opening_note(), []


def _freshness_suffix(coverage: Mapping[str, Any]) -> str:
    freshness = _mapping(coverage.get("source_freshness"))
    if freshness.get("stale"):
        return (
            " Upprunateikningar hafa breyst eftir greininguna; niðurstöðurnar "
            "staðfesta ekki núverandi skrár."
        )
    if freshness.get("verification_limited"):
        return (
            " Ekki tókst að sannreyna óbreyttar upprunateikningar; vélræn "
            "staðfesting er felld niður."
        )
    return ""


def _coverage_answer(facts: Mapping[str, Any], mode: str) -> tuple[str, list[str]]:
    coverage = _mapping(facts.get("coverage"))
    status = _text(coverage.get("status"), "not_evaluated")
    pages_evaluated = _int(coverage.get("pages_evaluated"))
    pages_total = _int(coverage.get("pages_total"))
    extraction = _mapping(coverage.get("extraction"))
    identity = _mapping(coverage.get("identity"))
    ocr = _mapping(coverage.get("ocr"))
    native = _mapping(coverage.get("native"))
    questions = _int(coverage.get("questions_open"))
    vlm = _mapping(coverage.get("vlm"))

    if mode == "ocr":
        required = _int(ocr.get("required_pages"))
        completed = _int(ocr.get("completed_pages"))
        regions_total = _int(ocr.get("regions_total"))
        regions_completed = _int(ocr.get("regions_completed"))
        annotations = _int(ocr.get("annotations_total"))
        corroborated = _int(ocr.get("geometry_corroborated"))
        admitted = _int(ocr.get("comparison_admitted"))
        if required == 0 and annotations == 0:
            return (
                "Nei, staðbundið OCR var ekki notað í þessari yfirferð "
                "(engar síður þurftu aðra lestur og engir OCR-textar eru skráðir). "
                "Vektorgögn PDF-skrárnar voru notuð þar sem þau voru til staðar.",
                [],
            )
        if required == 0 and annotations:
            text = (
                "Engin síða þurfti OCR í þessari keyrslu, en OCR-textar eru "
                "skráðir frá fyrri vinnslu. "
            )
        elif completed == 0:
            text = (
                f"OCR var nauðsynlegt á {_n(required)} síðum en engin síða var "
                "OCR-uð. Því er ekki hægt að fullyrða að OCR hafi skilað texta."
            )
        else:
            if required == 1 and completed == 1:
                text = (
                    "Já, staðbundið OCR var notað: 1 síða þurfti aðra lestur og "
                    "var OCR-uð. "
                )
            else:
                text = (
                    f"Já, staðbundið OCR var notað: {_n(completed)} af {_n(required)} "
                    "síðum sem þurftu aðra lestur voru OCR-aðar. "
                )
            if regions_total:
                text += (
                    f"OCR var unnið á {_n(regions_completed)} af "
                    f"{_n(regions_total)} svæðum. "
                )
        if annotations == 0:
            text += "Engir málsetningartextar fundust með OCR."
        elif annotations == 1:
            text += "1 málsetningartexti fannst með OCR."
        else:
            text += f"{_n(annotations)} málsetningartextar fundust með OCR."
        if annotations:
            corroborated_text = (
                "1 þeirra fékk óháða sannreyningu"
                if corroborated == 1
                else f"{_n(corroborated)} þeirra fengu óháða sannreyningu"
            )
            admitted_text = (
                "1 var notaður"
                if admitted == 1
                else f"{_n(admitted)} voru notaðir"
            )
            text += (
                f" {corroborated_text} úr vektorrúmfræði og mælikvarða og "
                f"{admitted_text} í verkfræðilegan samanburð. OCR-texti einn og "
                "sér er ekki verkfræðileg sönnun."
            )
        documentary_qualified = _int(ocr.get("documentary_qualified"))
        if documentary_qualified:
            text += (
                f" Auk þess uppfylla {_n(documentary_qualified)} OCR-tilvísun(ir) "
                "endurtekna athugun á a.m.k. tveimur ólíkum skönnuðum blaðsíðum "
                "og eru lagðar fyrir yfirferð (R-D2); þær staðfesta hvorki villu "
                "né vantaða teikningu."
            )
        return text, []

    if mode == "vlm":
        if not vlm.get("available"):
            note = _text(vlm.get("note_is"))
            return (
                note
                or "Staðbundin myndgervigreind (VLM) var ekki keyrð í þessari yfirferð.",
                [],
            )
        admitted = _int(vlm.get("engineering_admitted"))
        comparisons_created = _int(vlm.get("comparisons_created"))
        findings_created = _int(vlm.get("findings_created"))
        planned = _int(vlm.get("planned"))
        calls = _int(vlm.get("model_calls"))
        candidates = _int(vlm.get("visual_candidates"))
        status = _text(vlm.get("status"), "not_run")
        status_label = _text(vlm.get("status_label"), status)
        if calls == 0:
            if status in {"not_applicable", "not_requested", "not_configured"}:
                text = f"Staðbundið VLM var ekki viðeigandi (staða: {status_label})."
            elif status == "failed":
                text = (
                    "Staðbundið VLM var reynt en mistókst áður en líkan var kallað "
                    f"(staða: {status_label})."
                )
            else:
                text = f"Staðbundið VLM var ekki notað (staða: {status_label})."
            if candidates:
                text += f" {_n(candidates)} tillögur eru skráðar sem ráðgefandi."
            return text, []
        text = (
            f"Já, staðbundið VLM var notað: {_n(calls)} af {_n(planned)} "
            f"fyrirspurnum keyrðar (staða: {status_label})."
        )
        if status != "completed":
            text += " Passinu lauk ekki."
        if candidates:
            text += f" {_n(candidates)} tillögur voru skráðar sem ráðgefandi."
        if admitted or comparisons_created or findings_created:
            text += (
                f" {_n(admitted)} tillögur voru samþykktar inn í verkfræðilega "
                f"greiningu og leiddu til {_n(comparisons_created)} samanburða og "
                f"{_n(findings_created)} athugasemda."
            )
        else:
            text += (
                " Engin tillaga var samþykkt og VLM bætti engu við verkfræðilegar "
                "niðurstöður. Það er ráðgefandi og hefur enga verkfræðilega heimild."
            )
        return text, []

    if mode == "why_not_compared":
        native_status = _text(native.get("status"))
        native_pairs = _int(native.get("pairs_considered"))
        refused = _int(native.get("pairs_refused"))
        cross_view_admitted = _int(native.get("cross_view_pairs_admitted"))
        cross_revision_admitted = _int(native.get("cross_revision_pairs_admitted"))
        pair_coverage = _mapping(coverage.get("comparison_pair_coverage"))
        parts = [
            "Ástæður þess að samanburður var ekki gerður koma úr skráðri þekju, "
            "ekki úr ágiskun."
        ]
        if not native_status:
            parts.append(
                "V1 samanburðarstaða er ekki skráð; því er ekki hægt að fullyrða "
                "að leit hafi farið fram."
            )
        elif native_status != "completed":
            parts.append(
                f"V1 samanburði lauk ekki (staða: {native_status}); því er ekki "
                "hægt að fullyrða að enginn samanburðarhæfur þáttur hafi fundist."
            )
        elif (
            native_pairs == 0
            and cross_view_admitted == 0
            and cross_revision_admitted == 0
        ):
            parts.append(
                "V1 samanburður lauk og fann engan samanburðarhæfan þátt "
                "(engar samanburðarhæfar málsetningar með sama auðkenni)."
            )
        else:
            parts.append(
                f"V1 skoðaði {_n(native_pairs)} möguleg pör og hafnaði {_n(refused)}."
            )
        if cross_view_admitted:
            parts.append(
                f"Fjölteikningssamanburður (sama blað, ólíkar séðar) samþykkti "
                f"{_n(cross_view_admitted)} pör."
            )
        if cross_revision_admitted:
            parts.append(
                f"Útgáfusamanburður samþykkti {_n(cross_revision_admitted)} pör."
            )
        measurement = _mapping(coverage.get("measurement_subjects"))
        grid_subjects = _int(measurement.get("grid_axis_span"))
        if grid_subjects:
            grid_admitted = _int(native.get("grid_correspondence_pairs_admitted"))
            grid_systems = _int(native.get("grid_correspondence_systems_confirmed"))
            grid_value_independent = _int(
                native.get("grid_correspondence_value_independent_systems_confirmed")
            )
            grid_different = _int(
                native.get("grid_correspondence_different_comparisons")
            )
            if grid_admitted:
                qualification = (
                    f"{_n(grid_value_independent)} gildisfrjálsra "
                    "hnitnetssamsvarana"
                    if grid_value_independent
                    else f"{_n(grid_systems)} staðfestra hnitnetssamsvarana"
                )
                different_note = (
                    f" {_n(grid_different)} þeirra sýndu frábrugðið skráð gildi; "
                    "það er rannsóknarathugun, ekki staðfestur galli."
                    if grid_different
                    else ""
                )
                parts.append(
                    f"{_n(grid_subjects)} grid-ásviðföng eru skráð sem viðföng; "
                    f"{_n(grid_admitted)} þeirra voru borin saman innan "
                    f"{qualification}. Samsvörunin byggist á óháðum "
                    "hnitnetssönnunargögnum, ekki á því að gildin séu jöfn; gildin "
                    "eru borin saman eftir á."
                    f"{different_note} Önnur eru ekki borin saman því "
                    "milli-síðna grid-auðkenning er ekki staðfest; jöfn gildi eða "
                    "sama ásmerking ein sér er ekki sama ás."
                )
            else:
                parts.append(
                    f"{_n(grid_subjects)} grid-ásviðföng eru skráð sem viðföng, en "
                    "milli-síðna grid-auðkenning er ekki staðfest og því voru þau "
                    "ekki borin saman; jöfn gildi eða sama ásmerking ein sér er ekki "
                    "sama ás."
                )
        if _int(pair_coverage.get("pairs_not_eligible")):
            parts.append(
                f"{_n(pair_coverage.get('pairs_not_eligible'))} pör voru ekki "
                "gjaldgeng í samanburð."
            )
        if _int(ocr.get("annotations_total")):
            parts.append(
                f"{_n(ocr.get('annotations_total'))} OCR-textar fundust en "
                f"aðeins {_n(ocr.get('comparison_admitted'))} þeirra voru notaðir "
                "í samanburð; OCR-texti einn og sér er ráðgefandi."
            )
        refusal_counts = _mapping(native.get("refusal_counts"))
        if refusal_counts:
            parts.append(
                "Skráðar höfnunarástæður: "
                + ", ".join(
                    f"{key} ({_n(value)})" for key, value in sorted(refusal_counts.items())
                )
                + "."
            )
        if _int(extraction.get("alternative_required")):
            parts.append(
                f"{_n(extraction.get('alternative_required'))} síður þurftu aðra "
                "lestur og höfðu ekki fulla vektorrúmfræði og mælikvarða."
            )
        if not coverage.get("engineering_complete"):
            gap_text = _engineering_gap_text(
                _sequence(coverage.get("engineering_gap_reasons"))
            )
            if gap_text:
                parts.append(f"Verkfræðileg þekja er ekki full: {gap_text}.")
        return " ".join(parts) + _freshness_suffix(coverage), []

    # coverage.limitations
    parts = [
        f"Þekja: {_coverage_label(status)} "
        f"({_coverage_pages_phrase(status, pages_evaluated, pages_total)})."
    ]
    if _int(extraction.get("alternative_required")):
        alternative = _int(extraction.get("alternative_required"))
        parts.append(
            (
                "1 síða þurfti aðra lestur (t.d. OCR) og var ekki lesin úr "
                "vektorgögnum PDF-skrárinnar."
                if alternative == 1
                else f"{_n(alternative)} síður þurftu aðra lestur (t.d. OCR) og "
                "voru ekki lesnar úr vektorgögnum PDF-skrárinnar."
            )
        )
    if _int(extraction.get("failed")):
        failed = _int(extraction.get("failed"))
        parts.append(
            "1 síða mistókst í lestri."
            if failed == 1
            else f"{_n(failed)} síður mistókust í lestri."
        )
    if _int(identity.get("ambiguous")):
        ambiguous = _int(identity.get("ambiguous"))
        parts.append(
            "1 síða hefur tvíræða auðkenningu."
            if ambiguous == 1
            else f"{_n(ambiguous)} síður hafa tvíræða auðkenningu."
        )
    if _int(identity.get("unresolved")):
        unresolved = _int(identity.get("unresolved"))
        parts.append(
            "1 síða hefur óleyst auðkenni."
            if unresolved == 1
            else f"{_n(unresolved)} síður hafa óleyst auðkenni."
        )
    if _text(identity.get("state")) == "identity_low":
        limitation = _text(identity.get("limitation"))
        if limitation:
            parts.append(limitation)
    if _int(ocr.get("required_pages")):
        ocr_required = _int(ocr.get("required_pages"))
        ocr_completed = _int(ocr.get("completed_pages"))
        parts.append(
            f"OCR: {_n(ocr_completed)} af {_n(ocr_required)} síðum voru OCR-aðar."
        )
    if _int(ocr.get("annotations_total")):
        annotations = _int(ocr.get("annotations_total"))
        corroborated = _int(ocr.get("geometry_corroborated"))
        admitted = _int(ocr.get("comparison_admitted"))
        parts.append(
            (
                "1 málsetningartexti fannst; "
                if annotations == 1
                else f"{_n(annotations)} málsetningartextar fundust; "
            )
            + (
                "1 fékk staðfesta rúmfræði og mælikvarða"
                if corroborated == 1
                else f"{_n(corroborated)} fengu staðfesta rúmfræði og mælikvarða"
            )
            + (
                " og 1 var notaður í samanburð."
                if admitted == 1
                else f" og {_n(admitted)} voru notaðir í samanburð."
            )
        )
    documentary_candidates = _int(ocr.get("documentary_candidates"))
    if documentary_candidates:
        documentary_pages = _int(ocr.get("documentary_pages"))
        corroborated = _int(ocr.get("documentary_corroborated"))
        not_present = _int(ocr.get("documentary_not_present"))
        parts.append(
            f"{_n(documentary_candidates)} OCR-ráðgefandi tilvísanir fundust á "
            f"{_n(documentary_pages)} síðum; {_n(corroborated)} passa við þekkt "
            "auðkenni í safninu og "
            f"{_n(not_present)} passa ekki við innflutt auðkenni. Þær eru "
            "ráðgefandi og búa ekki til niðurstöður eða staðfesta vöntun."
        )
    documentary_qualified = _int(ocr.get("documentary_qualified"))
    if documentary_qualified:
        parts.append(
            f"{_n(documentary_qualified)} OCR-tilvísun(ir) uppfylla endurtekna "
            "athugun á að minnsta kosti tveimur ólíkum skönnuðum blaðsíðum og "
            "eru lagðar fyrir yfirferð (R-D2). Þær staðfesta hvorki villu né "
            "vantaða teikningu."
        )
    native_status = _text(native.get("status"))
    cross_view_admitted = _int(native.get("cross_view_pairs_admitted"))
    cross_revision_admitted = _int(native.get("cross_revision_pairs_admitted"))
    if native_status and native_status != "completed":
        parts.append(f"V1 samanburður lauk ekki (staða: {native_status}).")
    elif native_status == "completed":
        if (
            _int(native.get("pairs_considered")) == 0
            and cross_view_admitted == 0
            and cross_revision_admitted == 0
        ):
            parts.append(
                "V1 samanburður fann engan samanburðarhæfan þátt; það er ekki "
                "staðfesting á því að teikningarnar stemmi."
            )
        refused_pairs = _int(native.get("pairs_refused"))
        if refused_pairs:
            parts.append(
                "Hafnað var 1 mögulegum samanburði."
                if refused_pairs == 1
                else f"Hafnað var {_n(refused_pairs)} mögulegum samanburðum."
            )
    opening_property = _mapping(coverage.get("opening_property"))
    property_checked = _int(opening_property.get("completed_checks"))
    property_claims = _int(opening_property.get("distinct_claims"))
    property_basis_refusals = _int(opening_property.get("incompatible_basis_pairs"))
    property_basis_claims = _int(opening_property.get("incompatible_basis_claims"))
    if property_checked or property_basis_refusals:
        parts.append(
            f"Hurða- og gluggaeiginleikar: {_n(property_checked)} samanburðir á "
            f"sama mæligrunni ({_n(property_claims)} ólík tegund/eiginleiki; "
            f"{_n(_int(opening_property.get('consistent')))} "
            f"samræmast, {_n(_int(opening_property.get('inconsistent')))} víkja frá)."
            + (
                f" {_n(property_basis_refusals)} pör smíðamála og gatmála voru "
                f"hafnað ({_n(property_basis_claims)} ólík tegund/eiginleiki) sem "
                "ósamrýmanlegum mæligrunni; engin skjalfest "
                "umreikningsheimild var notuð og tölulegur munur er ekki staðfest "
                "ósamræmi."
                if property_basis_refusals
                else ""
            )
        )
    if questions:
        parts.append(
            "1 opin greiningarspurning er skráð."
            if questions == 1
            else f"{_n(questions)} opnar greiningarspurningar eru skráðar."
        )
    if vlm.get("available") and _int(vlm.get("model_calls")) > 0:
        parts.append(
            f"Staðbundið VLM var notað ({_n(vlm.get('model_calls'))} líkanköll) "
            f"en samþykkti {_n(vlm.get('engineering_admitted'))} verkfræðileg atriði."
        )
    else:
        parts.append("Staðbundið VLM var ekki notað.")
    if not coverage.get("engineering_complete"):
        gap_text = _engineering_gap_text(
            _sequence(coverage.get("engineering_gap_reasons"))
        )
        if gap_text:
            parts.append(f"Verkfræðileg þekja er ekki full: {gap_text}.")
    parts.append(
        "Niðurstöður ná aðeins til þeirra samanburða sem voru gerðir; þær staðfesta "
        "ekki hönnunina í heild."
        if _int(_mapping(facts.get("findings")).get("total"))
        else "Fjarvera athugasemda er ekki sönnun þess að teikningasafnið sé gallalaust."
    )
    return " ".join(parts) + _freshness_suffix(coverage), []


def _finding_status_sentence(item: Mapping[str, Any]) -> str:
    severity = _text(item.get("severity"))
    status = _text(item.get("review_status"), "unreviewed")
    severity_label = _SEVERITY_LABELS.get(severity, severity or "ekki skráð")
    if severity == "inquiry":
        sentence = (
            "Hún er skráð sem fyrirspurn (inquiry), það er atriði sem krefst "
            "yfirferðar, ekki staðfestur hönnunargalli."
        )
    elif severity:
        sentence = (
            f"Hún er skráð með alvarleikann {severity_label}; það er vélræn "
            "skráning, ekki staðfesting á hönnunargalla."
        )
    else:
        sentence = "Alvarleiki er ekki skráður fyrir þessa athugasemd."
    if status == "accepted":
        sentence += (
            " Yfirferðaraðili hefur samþykkt hana; það er mannleg ákvörðun, ekki "
            "sjálfvirk staðfesting á villu."
        )
    elif status == "rejected":
        sentence += (
            " Henni hefur verið hafnað í yfirferð; hún er ekki gild staðfest "
            "niðurstaða og á ekki að vera kynnt sem galli."
        )
    elif status in _PENDING_STATUSES:
        sentence += " Hún bíður enn yfirferðar og er því ekki staðfest niðurstaða."
    elif status == "resolved":
        sentence += " Hún er skráð leyst í yfirferðarsögunni."
    return sentence


def _finding_evidence_text(raw: Mapping[str, Any]) -> str:
    item = _finding_item(raw)
    evidence = _mapping(raw.get("evidence"))
    parts: list[str] = []
    source = _mapping(evidence.get("source"))
    target = _mapping(evidence.get("target"))
    source_locations = [_mapping(entry) for entry in _sequence(evidence.get("source_locations"))]
    target_locations = [_mapping(entry) for entry in _sequence(evidence.get("target_locations"))]
    source_sides = source_locations or ([source] if source else [])
    target_sides = target_locations or ([target] if target else [])
    references = [_mapping(entry) for entry in _sequence(evidence.get("target_references"))]

    def side_text(sides: Sequence[Mapping[str, Any]]) -> str:
        values: list[str] = []
        for side in sides:
            drawing = _text(side.get("drawing_identifier"))
            page_uid = _text(side.get("page_uid"))
            location = _text(_mapping(side.get("location")).get("status"))
            if not (drawing or page_uid or location):
                continue
            entry = drawing or "óþekkt teikning"
            if page_uid:
                entry += f" (síða {page_uid})"
            if location:
                entry += f", staðsetning: {location}"
            values.append(entry)
        return "; ".join(values)

    source_text = side_text(source_sides)
    target_text = side_text(target_sides)
    located = bool(source_text or target_text or references)
    if source_text:
        parts.append(f"Uppruni: {source_text}.")
    if target_text:
        parts.append(f"Samanburðarhlið: {target_text}.")
    if references:
        names = ", ".join(
            _text(reference.get("drawing_identifier")) or "óþekkt teikning"
            for reference in references
        )
        parts.append(f"Tilvísanir í aðrar teikningar: {names}.")
    if not located:
        parts.append(
            "Engin staðbundin sönnunargögn (uppruni, samanburðarhlið eða "
            "tilvísanir) eru skráð fyrir þessa athugasemd í gildandi samningi."
        )
    rule = _text(raw.get("rule_id"))
    category = _text(raw.get("category"))
    confidence = _text(raw.get("confidence"))
    metadata = [
        f"regla {rule}" if rule else "",
        f"flokkur {category}" if category else "",
        f"vissuflokkur {confidence}" if confidence else "",
    ]
    metadata = [value for value in metadata if value]
    if metadata:
        parts.append("Skráð grunnupplýsing: " + ", ".join(metadata) + ".")
    if located:
        parts.append(
            "Þetta eru skráðar tilvísanir; sjálf sönnunargögnin eru vistuð í "
            "yfirferðinni og opnast með athugasemdinni."
        )
    uncertainty = _text(item.get("uncertainty_is"))
    if uncertainty:
        parts.append(f"Skráð óvissa: {uncertainty}")
    return " ".join(parts)


def _finding_context_answer(
    raw: Mapping[str, Any], item: Mapping[str, Any], mode: str
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    title = _text(item.get("title_is"), "Athugasemd")
    summary = _text(item.get("summary_is"))
    line = _finding_line(item)
    status = _text(item.get("review_status"), "unreviewed")
    mode = mode if mode in {"explain", "status", "evidence", "drawings", "open"} else "explain"

    if mode == "evidence":
        text = f"Sönnunargögn fyrir athugasemd #{_int(item.get('finding_id'))} ({title}). "
        text += _finding_evidence_text(raw)
    elif mode == "drawings":
        subject = list(item.get("drawings") or ())
        linked = [
            value
            for value in item.get("linked_drawings") or ()
            if value not in subject
        ]
        text = f"Athugasemd #{_int(item.get('finding_id'))} ({title}). "
        if subject:
            text += "Meginteikningar í skráðri niðurstöðu: " + ", ".join(subject) + ". "
        else:
            text += "Engin meginteikning er skráð fyrir athugasemdina. "
        if linked:
            text += "Tengdar teikningar: " + ", ".join(linked) + ". "
        text += (
            "Þetta eru skráðar teikningatilvísanir; þær staðfesta ekki að allar "
            "teikningar séu réttar."
        )
    elif mode == "status":
        text = f"Athugasemd #{_int(item.get('finding_id'))} ({title}). "
        text += _finding_status_sentence(item)
        if summary:
            text += f" Skráð samantekt: {summary}"
        uncertainty = _text(item.get("uncertainty_is"))
        if uncertainty:
            text += f" Óvissa: {uncertainty}"
    else:
        text = line + "."
        if summary:
            text += f" {summary}"
        if mode == "open":
            text += (
                " Opnaðu athugasemdina til að sjá hana með vistuðum sönnunargögnum "
                "í Results."
            )
        if status in _PENDING_STATUSES:
            text += (
                " Hún bíður yfirferðar; því er hún ekki staðfest niðurstaða."
            )
        elif status == "rejected":
            text += " Henni hefur verið hafnað og hún er ekki gild niðurstaða."
        elif status == "accepted":
            text += " Hún hefur verið samþykkt af yfirferðaraðila."

    links = [
        {
            "kind": "finding",
            "finding_kind": item.get("finding_kind"),
            "finding_id": item.get("finding_id"),
            "title_is": item.get("title_is"),
            "context_selected": True,
        }
    ]
    return text, [dict(item)], links


def _comparison_evidence_text(raw: Mapping[str, Any]) -> str:
    item = _comparison_item(raw)
    parts: list[str] = []
    source_side = _mapping(raw.get("source_side"))
    target_side = _mapping(raw.get("target_side"))
    source_anchor = _mapping(raw.get("source_evidence"))
    target_anchor = _mapping(raw.get("target_evidence"))
    for label, side, anchor, identifier, page_uid in (
        ("Uppruni", source_side, source_anchor, item.get("source_drawing"), item.get("source_page_uid")),
        ("Samanburðarhlið", target_side, target_anchor, item.get("target_drawing"), item.get("target_page_uid")),
    ):
        drawing = (
            _text(side.get("drawing_identifier"))
            or _text(identifier)
            or "óþekkt teikning"
        )
        location = _text(_mapping(side.get("location")).get("status")) or _text(
            _mapping(anchor.get("location")).get("status")
        )
        page = _text(page_uid) or _text(side.get("page_uid"))
        entry = f"{label}: {drawing}"
        if page:
            entry += f" (síða {page})"
        if location:
            entry += f", staðsetning: {location}"
        parts.append(entry + ".")
    evidence_text = _text(source_anchor.get("evidence_text")) or _text(
        target_anchor.get("evidence_text")
    )
    if evidence_text:
        parts.append(f"Skráður sönnunartexti: {evidence_text}.")
    matching = _text(raw.get("matching_basis")) or _text(
        source_anchor.get("matching_basis")
    )
    if matching:
        parts.append(f"Skráður samanburðargrunnur: {matching}.")
    if not parts:
        parts.append(
            "Engar staðbundnar hliðar eða staðsetningar eru skráðar fyrir þennan "
            "samanburð í gildandi samningi."
        )
    return " ".join(parts)


def _comparison_context_answer(
    raw: Mapping[str, Any], item: Mapping[str, Any], mode: str
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    state = _text(item.get("comparison_state"))
    group = comparison_group_key(state)
    group_label = comparison_group_label(group)
    state_label = comparison_state_label(state)
    outcome_label = (
        state_label if state_label == group_label else f"{state_label} ({group_label})"
    )
    group_note = comparison_group_note(group)
    identifier = _int(item.get("comparison_id"))
    subject = (
        _text(item.get("element_identifier"))
        or _text(item.get("source_identifier"))
        or "óþekkt auðkenni"
    )
    property_name = _text(item.get("property_name"), "eiginleiki")
    unit = _text(item.get("unit"))
    unit_text = f" {unit}" if unit else ""
    mode = mode if mode in {"explain", "drawings", "evidence", "admission", "open"} else "explain"

    if mode == "evidence":
        text = (
            f"Sönnunargögn fyrir samanburð #{identifier} ({subject} / "
            f"{property_name}). "
        )
        text += _comparison_evidence_text(raw)
    elif mode == "drawings":
        text = (
            f"Samanburður #{identifier} ({subject} / {property_name}) varðar "
            f"teikninguna {_text(item.get('source_drawing'), 'óþekkt')} og "
            f"teikninguna {_text(item.get('target_drawing'), 'óþekkt')}. "
            "Þetta eru skráðar hliðar samanburðarins; það staðfestir ekki aðrar "
            "teikningar."
        )
    elif mode == "admission":
        text = (
            f"Skráð staða samanburðar #{identifier} er {outcome_label}. "
            f"{group_note}"
        )
        reason = _text(raw.get("reason")) or _text(raw.get("machine_stale_reason"))
        if reason:
            text += f" Skráð ástæða: {reason}"
        else:
            text += " Engin sérstök ástæða er skráð í gildandi samningi."
        if raw.get("both_sides_examined") is False:
            text += " Báðar hliðar voru ekki skoðaðar."
        authority = _text(raw.get("evidence_authority"))
        if authority:
            text += f" Heimild sönnunargagna: {authority}."
        if group == "different":
            text += (
                " Mismunur er vélræn ábending sem krefst yfirferðar, ekki staðfest "
                "hönnunarvilla."
            )
        elif group == "equal":
            text += (
                " Jöfn gildi staðfesta samræmi þeirra gilda sem voru borin saman, "
                "ekki hönnunina í heild."
            )
    else:
        text = (
            f"Samanburður #{identifier}: {subject} / {property_name} "
            f"({_text(item.get('direction'), 'án stefnu')}). "
            f"{_text(item.get('source_drawing'), 'óþekkt teikning')}: "
            f"{_text(item.get('source_value'), '?')}{unit_text} á móti "
            f"{_text(item.get('target_drawing'), 'óþekkt teikning')}: "
            f"{_text(item.get('target_value'), '?')}{unit_text}. "
            f"Skráð niðurstaða: {outcome_label}. {group_note}"
        )
        if mode == "open":
            text += (
                " Opnaðu samanburðinn til að sjá hliðarnar hlið við hlið með "
                "vistuðum sönnunargögnum."
            )
        if group == "different":
            text += " Þetta er vélræn ábending, ekki staðfest hönnunarvilla."
        elif group == "equal":
            text += " Þetta staðfestir ekki hönnunina í heild."

    links = [
        {
            "kind": "comparison",
            "comparison_id": item.get("comparison_id"),
            "element_identifier": item.get("element_identifier"),
            "property_name": item.get("property_name"),
            "source_page_uid": item.get("source_page_uid"),
            "target_page_uid": item.get("target_page_uid"),
            "context_selected": True,
        }
    ]
    return text, [dict(item)], links


def _context_answer(
    resolution: Mapping[str, Any], mode: str
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    kind = _text(resolution.get("kind"))
    raw = _mapping(resolution.get("record"))
    item = _mapping(resolution.get("item"))
    if kind == "finding":
        return _finding_context_answer(raw, item, mode)
    return _comparison_context_answer(raw, item, mode)


def _by_id_answer(facts: Mapping[str, Any]) -> tuple[str, list[str]]:
    parameters = _mapping(facts.get("parameters"))
    identifier = _int(parameters.get("finding_id"))
    requested_kind = _text(parameters.get("finding_kind"))
    findings = list(_mapping(facts.get("data")).get("findings") or ())
    match = next(
        (
            item
            for item in findings
            if _int(item.get("finding_id")) == identifier
            and (
                not requested_kind
                or _text(item.get("finding_kind")) == requested_kind
            )
        ),
        None,
    )
    if match is None:
        return (
            f"Ég finn enga athugasemd númer {_n(identifier)} í þessari yfirferð.",
            [],
        )
    text = _finding_line(match)
    summary = _text(match.get("summary_is"))
    if summary:
        text += f". {summary}"
    uncertainty = _text(match.get("uncertainty_is"))
    if uncertainty:
        text += f" Óvissa: {uncertainty}"
    return text, []


def _unsupported_answer(locale: str = "is") -> Msg:
    """Refuse an unsupported question; the example list is in the requested language."""
    language = normalize_locale(locale)
    left, right = ("„", "“") if language == "is" else ("“", "”")
    examples = " · ".join(
        f"{left}{item['question' if language == 'is' else 'question_en']}{right}"
        for item in SUPPORTED_INTENTS[:_EXAMPLE_LIMIT]
    )
    return AS.UNSUPPORTED(examples=examples)


def _clarification_answer(
    interpretation: Mapping[str, Any],
) -> tuple[Msg, list[str]]:
    parameters = _mapping(interpretation.get("parameters"))
    candidates = list(parameters.get("drawing_candidates") or ())
    status = _text(parameters.get("drawing_status"))
    if candidates:
        return (
            AS.CLARIFY_DRAWING_CANDIDATES(candidates=", ".join(candidates)),
            candidates,
        )
    if status == "not_found":
        token = _text(parameters.get("drawing_token"))
        return AS.CLARIFY_DRAWING_NOT_FOUND(token=token), []
    if _text(parameters.get("mark_status")) == "ambiguous":
        mark_candidates = [str(item) for item in parameters.get("mark_candidates") or ()]
        return (
            AS.CLARIFY_MARK_CANDIDATES(candidates=", ".join(mark_candidates)),
            mark_candidates,
        )
    if _text(parameters.get("mark_status")) == "not_found":
        token = _text(parameters.get("mark_token"))
        return AS.CLARIFY_MARK_NOT_FOUND(token=token), []
    if status == "absent":
        return AS.CLARIFY_DRAWING_ABSENT(), []
    return AS.CLARIFY_GENERIC(), []


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------


def assistant_info(locale: str = "is") -> dict[str, Any]:
    """The explicit supported-question contract (no database access).

    ``locale`` selects the published question/description language and the static
    note/grounding sentences. Both languages are always understood. Answers are
    converted in EV-15B-4b..4d, so ``answer_language`` still states Icelandic.
    """

    language = normalize_locale(locale)

    def _published(item: Mapping[str, str]) -> dict[str, Any]:
        published: dict[str, Any] = dict(item)
        published["question_en"] = str(item.get("question_en") or "")
        published["description_en"] = str(item.get("description_en") or "")
        if language == "en":
            published["question"] = published["question_en"]
            published["description"] = published["description_en"]
        return published

    return {
        "contract": ASSISTANT_CONTRACT,
        "version": ASSISTANT_VERSION,
        "language": language,
        "answer_language": "is",
        "question_languages": ["is", "en"],
        "capabilities": dict(ASSISTANT_CAPABILITIES),
        "intents": [_published(item) for item in SUPPORTED_INTENTS],
        "examples": [_published(item) for item in SUPPORTED_INTENTS[:_EXAMPLE_LIMIT]],
        "context": {
            "version": ASSISTANT_CONTEXT_VERSION,
            "kinds": ["finding", "comparison"],
            "required_fields": {
                "finding": ["kind", "project_id", "run_id", "finding_kind", "finding_id"],
                "comparison": ["kind", "project_id", "run_id", "comparison_id"],
            },
            "note": AS.INFO_CONTEXT_NOTE().render(language),
        },
        "grounding": AS.INFO_GROUNDING().render(language),
    }


def answer_question(
    contract: Mapping[str, Any],
    question: str,
    *,
    project_id: str | None = None,
    context: Mapping[str, Any] | None = None,
    locale: str = "is",
) -> dict[str, Any]:
    """Answer one question from the authoritative review contract.

    ``locale`` ("is" default, "en") selects the answer language as EV-15B converts the assistant.

    ``contract`` must be the exact :func:`build_review_contract` projection for
    the selected project/run. ``context`` is an optional, validated reference to
    the finding or comparison the user selected in Results. It cannot choose a
    different project or run. No database write, provider call or model load is
    performed.
    """

    context_resolution = validate_context(contract, context, project_id=project_id)
    interpretation = interpret_question(
        question,
        contract,
        context_available=context_resolution.get("status") == "resolved",
    )
    intent = _text(interpretation.get("intent"), "unsupported")
    parameters = _mapping(interpretation.get("parameters"))
    context_mode = _text(parameters.get("context_mode"), "explain")
    context_target = _text(parameters.get("context_target"))

    payload: dict[str, Any] = {
        "contract": ASSISTANT_CONTRACT,
        "version": ASSISTANT_VERSION,
        "locale": normalize_locale(locale),
        "question": _text(question),
        "intent": intent,
        "supported": bool(interpretation.get("supported")),
        "parameters": dict(parameters),
        "scope": {
            "project_id": project_id,
            "run_id": _text(_mapping(contract.get("run")).get("run_id")),
            "contract_version": _text(contract.get("contract_version")),
            "generated_at": _text(contract.get("generated_at")),
        },
        "context": {
            "version": ASSISTANT_CONTEXT_VERSION,
            "status": _text(context_resolution.get("status"), "absent"),
            "reason": _text(context_resolution.get("reason")) or None,
            "kind": _text(context_resolution.get("kind")) or None,
            "mode": context_mode if intent == "context.record" else None,
            "project_id": project_id,
            "run_id": _text(_mapping(contract.get("run")).get("run_id")),
        },
        "status": "answered",
        "answer_is": "",
        "answer": "",
        "warnings_is": [],
        "warnings": [],
        "items": [],
        "evidence_links": [],
        "facts": {},
        "data_layer": {},
    }
    locale_name = payload["locale"]

    def finish(result: dict[str, Any]) -> dict[str, Any]:
        """Fill the requested-language siblings; ``*_is`` fields are never changed."""
        if not result.get("answer"):
            result["answer"] = result.get("answer_is", "")
        if not result.get("warnings"):
            result["warnings"] = list(result.get("warnings_is") or ())
        for item in result.get("items") or ():
            _localise_item_texts(item, locale_name)
        return result

    if context_resolution.get("status") == "resolved":
        identity = _mapping(context_resolution.get("identity"))
        payload["context"].update(identity)

    if not interpretation.get("supported"):
        payload["status"] = "unsupported"
        msg = _unsupported_answer(locale_name)
        payload["answer_is"] = msg.icelandic()
        payload["answer"] = msg.render(locale_name)
        payload["data_layer"] = {
            "supported_intents": [item["id"] for item in SUPPORTED_INTENTS],
            "reason": _text(interpretation.get("reason")),
            "context_version": ASSISTANT_CONTEXT_VERSION,
        }
        return finish(payload)

    if intent == "context.record":
        if context_resolution.get("status") == "rejected":
            reason = _text(context_resolution.get("reason"), "context_invalid")
            payload["status"] = "not_found"
            msg = _context_rejection_text(reason)
            payload["answer_is"] = msg.icelandic()
            payload["answer"] = msg.render(locale_name)
            payload["data_layer"] = {
                "intent": intent,
                "parameters": dict(parameters),
                "context_rejection": reason,
                "context_version": ASSISTANT_CONTEXT_VERSION,
            }
            return finish(payload)
        if context_resolution.get("status") != "resolved":
            payload["status"] = "clarification_required"
            payload["answer_is"] = (
                "Þú vísaðir í valda færslu, en engin gild athugasemd eða "
                "samanburður er valinn í gildandi niðurstöðu. Veldu færslu í "
                "Results og spurðu aftur; ég giska ekki á hvaða færslu þú átt við."
            )
            payload["clarification"] = {"kind": "selected_record", "candidates": []}
            payload["data_layer"] = {
                "intent": intent,
                "parameters": dict(parameters),
                "context_required": True,
                "context_version": ASSISTANT_CONTEXT_VERSION,
            }
            return finish(payload)

        resolved_kind = _text(context_resolution.get("kind"))
        if context_target and context_target != resolved_kind:
            payload["status"] = "clarification_required"
            payload["answer_is"] = (
                "Valda færslan er "
                + ("athugasemd" if resolved_kind == "finding" else "samanburður")
                + ", en spurningin vísar í "
                + ("athugasemd" if context_target == "finding" else "samanburð")
                + ". Ég svara ekki um aðra færslu en þá sem er valin."
            )
            payload["clarification"] = {
                "kind": "selected_record",
                "candidates": [],
            }
            payload["data_layer"] = {
                "intent": intent,
                "parameters": dict(parameters),
                "context_kind_mismatch": True,
                "context_version": ASSISTANT_CONTEXT_VERSION,
            }
            return finish(payload)
        valid_modes = (
            {"explain", "status", "evidence", "drawings", "open"}
            if resolved_kind == "finding"
            else {"explain", "drawings", "evidence", "admission", "open"}
        )
        if context_mode not in valid_modes:
            payload["status"] = "clarification_required"
            payload["answer_is"] = (
                "Spurningin passar ekki við valda færslu. Veldu viðeigandi "
                "færslu eða spurðu skýrar."
            )
            payload["clarification"] = {
                "kind": "selected_record",
                "candidates": [],
            }
            payload["data_layer"] = {
                "intent": intent,
                "parameters": dict(parameters),
                "context_mode_invalid": context_mode,
                "context_version": ASSISTANT_CONTEXT_VERSION,
            }
            return finish(payload)

        facts = retrieve_facts(
            contract,
            interpretation,
            context_resolution=context_resolution,
        )
        text, items, links = _context_answer(context_resolution, context_mode)
        payload["answer_is"] = text
        payload["warnings_is"] = _scope_warnings(facts)
        payload["items"] = items
        payload["evidence_links"] = links
        payload["facts"] = _public_facts(facts)
        payload["data_layer"] = {
            "intent": intent,
            "parameters": dict(parameters),
            "context_mode": context_mode,
            "context_version": ASSISTANT_CONTEXT_VERSION,
            "technical_limitations": list(
                _mapping(facts.get("coverage")).get("technical_limitations") or ()
            ),
        }
        return finish(payload)

    reference_problem = (
        _text(parameters.get("drawing_status")) in {"ambiguous", "not_found"}
        or _text(parameters.get("mark_status")) in {"ambiguous", "not_found"}
    )
    missing_drawing_for_intent = (
        intent == "findings.for_drawing"
        and not parameters.get("drawing_identifier")
        and not parameters.get("mark")
        and _text(parameters.get("drawing_status")) == "absent"
    )
    if reference_problem or missing_drawing_for_intent:
        payload["status"] = (
            "not_found"
            if _text(parameters.get("drawing_status")) == "not_found"
            or _text(parameters.get("mark_status")) == "not_found"
            else "clarification_required"
        )
        text, candidates = _clarification_answer(interpretation)
        payload["answer_is"] = text.icelandic()
        payload["answer"] = text.render(locale_name)
        payload["clarification"] = {
            "kind": (
                "mark"
                if _text(parameters.get("mark_status")) in {"ambiguous", "not_found"}
                and not parameters.get("drawing_identifier")
                else "drawing_identifier"
            ),
            "candidates": candidates,
        }
        payload["data_layer"] = {"interpretation": interpretation}
        return finish(payload)

    facts = retrieve_facts(contract, interpretation)
    payload["warnings_is"] = _scope_warnings(facts)
    coverage = _mapping(facts.get("coverage"))

    # A resolved reference in a run-level coverage question would be silently
    # ignored; refuse it instead of answering a different question.
    if (
        intent.startswith("coverage.")
        and (
            parameters.get("drawing_identifier")
            or parameters.get("mark")
        )
    ):
        payload["status"] = "unsupported"
        payload["answer_is"] = (
            "Þekja og takmarkanir eru skráð fyrir yfirferðina í heild. "
            "Ekki er hægt að takmarka þá spurningu við eina teikningu eða eitt "
            "auðkenni; spurðu um alla yfirferðina."
        )
        payload["facts"] = _public_facts(facts)
        payload["data_layer"] = {
            "intent": intent,
            "parameters": dict(parameters),
            "technical_limitations": list(coverage.get("technical_limitations") or ()),
        }
        return finish(payload)

    if intent == "findings.by_id":
        identifier = _int(parameters.get("finding_id"))
        requested_kind = _text(parameters.get("finding_kind"))
        matches = [
            item
            for item in _mapping(facts.get("data")).get("findings") or ()
            if _int(item.get("finding_id")) == identifier
            and (not requested_kind or _text(item.get("finding_kind")) == requested_kind)
        ]
        if len(matches) > 1:
            items, links = _items_for_intent(intent, facts)
            payload["status"] = "clarification_required"
            payload["answer_is"] = (
                f"Ég fann {len(matches)} athugasemdir númer {_n(identifier)}: "
                + "; ".join(
                    f"{_text(item.get('finding_kind'))} #{_int(item.get('finding_id'))} "
                    f"({_text(item.get('title_is'), 'án titils')})"
                    for item in matches
                )
                + ". Segðu mér hvora þú átt við."
            )
            payload["items"] = items
            payload["evidence_links"] = links
            payload["clarification"] = {
                "kind": "finding_id",
                "candidates": [
                    f"{_text(item.get('finding_kind'))} #{_int(item.get('finding_id'))}"
                    for item in matches
                ],
                "questions": [
                    f"Hvað segir athugasemd {_text(item.get('finding_kind'))} "
                    f"{_int(item.get('finding_id'))}?"
                    for item in matches
                ],
            }
            payload["facts"] = _public_facts(facts)
            payload["data_layer"] = {
                "intent": intent,
                "parameters": dict(parameters),
                "technical_limitations": list(
                    coverage.get("technical_limitations") or ()
                ),
            }
            return finish(payload)

    if intent == "overview.summary":
        text, _ = _overview_answer(facts)
    elif intent == "findings.count":
        text, _ = _findings_answer(facts)
    elif intent == "findings.pending":
        text, _ = _pending_answer(facts)
    elif intent == "findings.rejected":
        text, _ = _review_status_answer(facts, "rejected", "hafnað")
    elif intent == "findings.accepted":
        text, _ = _review_status_answer(facts, "accepted", "samþykkt")
    elif intent == "findings.for_drawing":
        text, _ = _drawing_findings_answer(facts)
    elif intent == "drawings.unresolved":
        text, _ = _unresolved_answer(facts)
    elif intent == "comparisons.count":
        text, _ = _comparison_answer(facts, "count")
    elif intent == "comparisons.equal":
        text, _ = _comparison_answer(facts, "equal")
    elif intent == "comparisons.different":
        text, _ = _comparison_answer(facts, "different")
    elif intent == "comparisons.list":
        text, _ = _comparison_answer(facts, "list")
    elif intent == "coverage.ocr":
        text, _ = _coverage_answer(facts, "ocr")
    elif intent == "coverage.vlm":
        text, _ = _coverage_answer(facts, "vlm")
    elif intent == "coverage.why_not_compared":
        text, _ = _coverage_answer(facts, "why_not_compared")
    elif intent == "coverage.limitations":
        text, _ = _coverage_answer(facts, "limitations")
    elif intent == "findings.chain_member":
        text, _ = _chain_member_answer(facts)
    elif intent == "findings.by_id":
        text, _ = _by_id_answer(facts)
    elif intent == "findings.list":
        text, _ = _findings_answer(facts)
    else:  # pragma: no cover - table is exhaustive above
        payload["status"] = "unsupported"
        msg = _unsupported_answer(locale_name)
        payload["answer_is"] = msg.icelandic()
        payload["answer"] = msg.render(locale_name)
        return finish(payload)

    items, links = _items_for_intent(intent, facts)
    payload["answer_is"] = text
    payload["items"] = items
    payload["evidence_links"] = links
    payload["facts"] = _public_facts(facts)
    payload["data_layer"] = {
        "intent": intent,
        "parameters": dict(parameters),
        "technical_limitations": list(coverage.get("technical_limitations") or ()),
    }
    return finish(payload)


def _items_for_intent(
    intent: str, facts: Mapping[str, Any]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    data = _mapping(facts.get("data"))
    current = list(data.get("current_findings") or ())
    all_findings = list(data.get("findings") or ())
    comparisons = list(data.get("comparisons") or ())

    items: list[dict[str, Any]] = []
    if intent == "overview.summary":
        items = [
            {
                "kind": "summary",
                "findings_current": _int(_mapping(facts.get("findings")).get("current")),
                "comparisons_current": _int(
                    _mapping(facts.get("comparisons")).get("current")
                ),
            }
        ]
    elif intent == "findings.count":
        # A count question returns the exact count and review-state breakdown in
        # the answer/facts; it does not dump every finding into the transport.
        items = []
    elif intent == "findings.list":
        items = sorted(
            all_findings,
            key=lambda item: (bool(item.get("machine_stale")), _int(item.get("finding_id"))),
        )[:50]
    elif intent == "findings.pending":
        items = [
            item
            for item in current
            if _text(item.get("review_status"), "unreviewed") in _PENDING_STATUSES
        ][:50]
    elif intent == "findings.rejected":
        items = [item for item in all_findings if _text(item.get("review_status")) == "rejected"][:50]
    elif intent == "findings.accepted":
        items = [item for item in all_findings if _text(item.get("review_status")) == "accepted"][:50]
    elif intent == "findings.for_drawing":
        items = sorted(
            list(_mapping(facts.get("data")).get("findings") or ()),
            key=lambda item: (bool(item.get("machine_stale")), _int(item.get("finding_id"))),
        )[:50]
    elif intent == "drawings.unresolved":
        grouped: dict[str, dict[str, Any]] = {}
        for finding in current:
            if _text(finding.get("review_status"), "unreviewed") in _CLOSED_STATUSES:
                continue
            for drawing in finding.get("drawings") or ["óþekkt teikning"]:
                entry = grouped.setdefault(
                    drawing,
                    {"kind": "drawing", "drawing_identifier": drawing, "finding_count": 0,
                     "unreviewed": 0},
                )
                entry["finding_count"] += 1
                if _text(finding.get("review_status"), "unreviewed") in _PENDING_STATUSES:
                    entry["unreviewed"] += 1
        items = sorted(grouped.values(), key=lambda item: item["drawing_identifier"])
    elif intent == "comparisons.count":
        items = [
            {"kind": "summary", **_comparison_counts(facts)}
        ]
    elif intent == "comparisons.equal":
        items = [
            item
            for item in comparisons
            if item.get("comparison_state") == _STATE_EQUAL
        ][:50]
    elif intent == "comparisons.different":
        items = [
            item
            for item in comparisons
            if comparison_group_key(item.get("comparison_state")) == "different"
        ][:50]
    elif intent == "comparisons.list":
        items = comparisons[:50]
    elif intent == "findings.by_id":
        identifier = _int(_mapping(facts.get("parameters")).get("finding_id"))
        requested_kind = _text(
            _mapping(facts.get("parameters")).get("finding_kind")
        )
        items = [
            item
            for item in all_findings
            if _int(item.get("finding_id")) == identifier
            and (
                not requested_kind
                or _text(item.get("finding_kind")) == requested_kind
            )
        ]
    elif intent == "findings.chain_member":
        items = [
            item
            for item in current
            if _text(item.get("rule_id")) == "R-J7"
        ][:50]
    elif intent == "coverage.limitations":
        coverage = _mapping(facts.get("coverage"))
        ocr = _mapping(coverage.get("ocr"))
        items = [
            {
                "kind": "coverage",
                "status": coverage.get("status"),
                "coverage_status": coverage.get("status"),
                "engineering_complete": coverage.get("engineering_complete"),
                "engineering_gap_reasons": list(
                    coverage.get("engineering_gap_reasons") or ()
                ),
                "pages_evaluated": coverage.get("pages_evaluated"),
                "pages_total": coverage.get("pages_total"),
                "ocr_annotations": ocr.get("annotations_total"),
                "ocr_geometry_corroborated": ocr.get("geometry_corroborated"),
                "ocr_comparison_admitted": ocr.get("comparison_admitted"),
                "open_questions": coverage.get("questions_open"),
            }
        ]
    elif intent == "coverage.why_not_compared":
        coverage = _mapping(facts.get("coverage"))
        items = [
            {
                "kind": "coverage",
                "coverage_status": coverage.get("status"),
                **_native_refusal_summary(coverage),
            }
        ]
    elif intent in {"coverage.ocr", "coverage.vlm"}:
        coverage = _mapping(facts.get("coverage"))
        if intent == "coverage.ocr":
            block = dict(_mapping(coverage.get("ocr")))
            items = [
                {
                    "kind": "coverage",
                    "status": coverage.get("status"),
                    "coverage_status": coverage.get("status"),
                    **block,
                }
            ]
        else:
            block = dict(_mapping(coverage.get("vlm")))
            items = [
                {
                    **block,
                    "kind": "coverage",
                    "status": block.get("status"),
                    "vlm_status": block.get("status"),
                    "coverage_status": coverage.get("status"),
                }
            ]

    links: list[dict[str, Any]] = []
    for item in items:
        if item.get("kind") == "finding":
            links.append(
                {
                    "kind": "finding",
                    "finding_kind": item.get("finding_kind"),
                    "finding_id": item.get("finding_id"),
                    "title_is": item.get("title_is"),
                }
            )
        elif item.get("kind") == "comparison":
            links.append(
                {
                    "kind": "comparison",
                    "comparison_id": item.get("comparison_id"),
                    "element_identifier": item.get("element_identifier"),
                    "property_name": item.get("property_name"),
                    "source_page_uid": item.get("source_page_uid"),
                    "target_page_uid": item.get("target_page_uid"),
                }
            )
    return items, links


def _comparison_counts(facts: Mapping[str, Any]) -> dict[str, int]:
    comparisons = _mapping(facts.get("comparisons"))
    return {
        "current": _int(comparisons.get("current")),
        "comparisons_current": _int(comparisons.get("current")),
        "equal": _int(comparisons.get("equal")),
        "different": _int(comparisons.get("different")),
        "not_comparable": _int(comparisons.get("not_comparable")),
        "unresolved": _int(comparisons.get("unresolved")),
        "incomplete": _int(comparisons.get("incomplete")),
        "unknown": _int(comparisons.get("unknown")),
        "other": _int(comparisons.get("other")),
        "revision_change": _int(comparisons.get("different_revision_change")),
    }


def _native_refusal_summary(coverage: Mapping[str, Any]) -> dict[str, Any]:
    native = _mapping(coverage.get("native"))
    return {
        "native_status": native.get("status"),
        "native_engineering_complete": native.get("engineering_complete"),
        "pairs_considered": _int(native.get("pairs_considered")),
        "pairs_admitted": _int(native.get("pairs_admitted")),
        "pairs_refused": _int(native.get("pairs_refused")),
        "refusal_counts": dict(_mapping(native.get("refusal_counts"))),
        "cross_view_pairs_admitted": _int(native.get("cross_view_pairs_admitted")),
        "cross_revision_pairs_admitted": _int(
            native.get("cross_revision_pairs_admitted")
        ),
        "cross_revision_pairs_refused": _int(
            native.get("cross_revision_pairs_refused")
        ),
    }


__all__ = [
    "ASSISTANT_CONTRACT",
    "ASSISTANT_CONTEXT_VERSION",
    "ASSISTANT_VERSION",
    "SUPPORTED_INTENTS",
    "answer_question",
    "assistant_info",
    "interpret_question",
    "normalise",
    "retrieve_facts",
    "validate_context",
]
