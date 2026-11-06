"""Configurable, data-driven extraction profiles for drawing intelligence.

Phase 2 must stay a *general-purpose* engineering-drawing engine, so all
project-specific knowledge (drawing-number grammar, title-block labels, marker
vocabulary) lives in data here rather than being hard-coded into the algorithms.

A profile is selected per run. ``auto`` picks the first profile whose
title-block labels are actually observed on the page; otherwise the generic
profile is used.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Iterable, Mapping, Sequence

from .constants import INDEX_RULE_VERSION

# ---------------------------------------------------------------------------
# Identifier handling (profile-independent helpers)
# ---------------------------------------------------------------------------


# Typographic separators PyMuPDF (and real producers) may emit inside a single
# logical token. They are rendered as a hyphen/space but are not the ASCII
# characters a regex expects. Replacement is one-for-one, so character offsets
# remain valid for evidence mapping.
_SEPARATOR_TRANSLATION = {
    0x00AD: "-",  # soft hyphen
    0x2010: "-",  # hyphen
    0x2011: "-",  # non-breaking hyphen
    0x2012: "-",  # figure dash
    0x2013: "-",  # en dash
    0x2014: "-",  # em dash
    0x2015: "-",  # horizontal bar
    0x2212: "-",  # minus sign
    0x00A0: " ",  # no-break space
    0x2007: " ",  # figure space
    0x202F: " ",  # narrow no-break space
}


def normalize_for_matching(value: str | None) -> str:
    """Normalise typographic separators without changing token identity.

    Hyphen variants become ``-`` and non-breaking spaces become a normal space.
    Every replacement is one character wide, so a regex match's offsets still
    identify the exact raw source characters. No digit, letter or separator is
    added, removed or reordered, so ``1-00`` still cannot be confused with
    ``1-50``. A zero-width-space-only spelling is not normalised; that remains
    an explicit recall limitation rather than a source-offset risk.
    """
    if not value:
        return ""
    return value.translate(_SEPARATOR_TRANSLATION)


def norm_identifier(value: str | None) -> str:
    """Case/space-insensitive canonical form used for matching.

    Only safe, reversible normalisation is performed: typographic separator
    variants are folded, whitespace is collapsed and removed inside the token,
    and case is folded. No digits or separators are ever invented or dropped, so
    ``1-00`` can never be confused with ``1-50`` or with a revision code.
    """
    if not value:
        return ""
    return re.sub(r"\s+", "", normalize_for_matching(value)).upper()


def norm_label(value: str | None) -> str:
    """Canonical form for title-block label *lookup only*.

    Label punctuation is not evidence, so spaces, colons, dots, slashes and
    underscores are removed and case is folded. The original run text is always
    preserved separately for evidence.
    """
    if not value:
        return ""
    return re.sub(r"[_\W]+", "", value, flags=re.UNICODE).upper()


def identifier_parts(value: str | None) -> tuple[str, ...]:
    """Split a drawing identifier into its ``-``-separated components."""
    if not value:
        return ()
    return tuple(p for p in norm_identifier(value).split("-") if p != "")


# ---------------------------------------------------------------------------
# Adaptive identifier grammar
# ---------------------------------------------------------------------------
#
# The old generic profile required four dash-separated groups plus a five-digit
# component. That rejects ordinary engineering identifiers such as ``A-101`` and
# ``S-201``. The adaptive grammar below produces *candidates*, each with its
# grammar and parsed components. Admission is a separate, evidence-based step
# (title-block location, field context, filename correlation, collection
# membership or structural consistency); a bare short token is still not an
# identity on its own.

# Three or more dash-separated groups, with at least one letter and one digit.
_STRUCTURED_RE = re.compile(
    r"(?<![0-9A-Za-z_.\-])"
    r"(?P<id>[A-Z0-9]{2,12}(?:-[A-Z0-9]{1,12}){2,9})"
    r"(?![0-9A-Za-z_.\-])",
    re.IGNORECASE,
)
# The familiar short discipline sheet number: A-101, S-201, etc.
_SHORT_RE = re.compile(
    r"(?<![0-9A-Za-z_.\-])"
    r"(?P<id>[A-Z]{1,3}-[0-9]{1,5})"
    r"(?![0-9A-Za-z_.\-])",
    re.IGNORECASE,
)
# Dot-separated discipline sheet number used by several Icelandic producers:
# C50.030, C10.031. A leading alphabetic prefix and at least two digits after
# the dot keep scales (1.5), dates (2024.05.10) and part codes (M16.5) out. The
# observation is still only a *candidate*; admission needs title-block,
# filename or collection context (see ``drawing_identity``).
_DOTTED_RE = re.compile(
    r"(?<![0-9A-Za-z_.\-])"
    r"(?P<id>[A-Z]{1,3}[0-9]{2,3}\.[0-9]{2,4})"
    r"(?![0-9A-Za-z_.\-])",
    re.IGNORECASE,
)
# Common sheet-number shapes that are *too ambiguous for free text*: a numeric
# pair (``13-06``), a bare numeric sheet number (``101481``), a prefixed pair
# with a digit in the prefix (``P1-11``) and a compact letter+digits stamp
# (``S001``). Dimension pairs, room ranges, legal/company identifiers and
# revision codes share these shapes, so these grammars are offered only to a
# recognised drawing-number *label slot* (``include_field_grammars``). They are
# never used for filename or unlabelled spatial discovery.
_NUMERIC_PAIR_RE = re.compile(
    r"(?<![\w.\-])(?P<id>[0-9]{1,5}\s*-\s*[0-9]{1,5})(?!\s*[\w.\-])"
)
_NUMERIC_SINGLE_RE = re.compile(
    r"(?<![\w.\-])(?P<id>[0-9]{5,7})(?![\w.\-])"
)
_PREFIXED_PAIR_RE = re.compile(
    r"(?<![\w.\-])(?P<id>[A-Z][A-Z0-9]{0,2}\s*-\s*[0-9]{1,5})(?!\s*[\w.\-])",
    re.IGNORECASE,
)
_COMPACT_SHEET_RE = re.compile(
    r"(?<![\w.\-])(?P<id>[A-Z][A-Z0-9]?\s*[0-9]{2,4})(?![\w.\-])",
    re.IGNORECASE,
)
_NUMERIC_DOTTED_RE = re.compile(
    r"(?<![\w.\-])(?P<id>[0-9]{1,4}(?:\.[0-9]{1,4}){2,})(?![\w.\-])"
)
# Label-slot composite sheet/group numbers such as ``85.01-101``,
# ``85.01 1.02`` and ``85,01-1,03``. The first component must carry a decimal
# separator; a second numeric component may be joined by a dash, slash or the
# printed whitespace. This is deliberately field-only: free text still uses the
# conservative grammars above, so a dimension pair or a date is never promoted.
_NUMERIC_COMPOSITE_RE = re.compile(
    r"(?<![\w.,/\-])"
    r"(?P<id>[0-9]{1,4}(?:[.,][0-9]{1,4})+"
    r"(?:(?:\s*[-/]\s*|\s+)[0-9]{1,4}(?:[.,][0-9]{1,4})*)+)"
    r"(?![\w.,/\-])"
)
# A two-component dotted number such as ``85.01``. The partial-date check in
# ``_candidate_from_match`` keeps ``06.07`` out when both components are valid
# day/month values.
_NUMERIC_DOTTED_PAIR_RE = re.compile(
    r"(?<![\w.,/\-])(?P<id>[0-9]{2,4}[.,][0-9]{2,4})(?![\w.,/\-])"
)
# A labelled identifier that mixes a short alphanumeric group, an optional
# parenthesised/ampersand prefix and one or more separator-joined groups, for
# example ``(A+V)34-01`` or ``AB12-34``. It must contain both a letter and a
# digit; pure numeric pairs stay on the numeric grammars above.
_FIELD_ALNUM_RE = re.compile(
    r"(?<![\w(])"
    r"(?P<id>\(?[A-Z0-9]{1,8}(?:[+&][A-Z0-9]{1,8})*\)?[A-Z0-9]{0,8}"
    r"(?:[-/.]/?[A-Z0-9]{1,8})+)"
    r"(?![\w)])",
    re.IGNORECASE,
)
_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}$")
# Dotted/spaced dates that would otherwise match the field grammars.
_DOTTED_DATE_RE = re.compile(
    r"^(?:(?:19|20)[0-9]{2}[.,\- ](?:0?[1-9]|1[0-2])[.,\- ]"
    r"(?:0?[1-9]|[12][0-9]|3[01])"
    r"|(?:0?[1-9]|[12][0-9]|3[01])[.,\- ](?:0?[1-9]|1[0-2])"
    r"[.,\- ](?:19|20)?[0-9]{2})$"
)
# A valid day.month or month.day pair without a year.
_PARTIAL_DATE_RE = re.compile(
    r"^(?:(?:0?[1-9]|[12][0-9]|3[01])[.](?:0?[1-9]|1[0-2])"
    r"|(?:0?[1-9]|1[0-2])[.](?:0?[1-9]|[12][0-9]|3[01]))$"
)
# Compact date spellings that collide with the numeric-single sheet grammar.
# Both common orders are covered; implausible month/day values are not dates.
_COMPACT_DATE_RE = re.compile(
    r"^(?:(?:19|20)[0-9]{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12][0-9]|3[01])"
    r"|(?:0[1-9]|[12][0-9]|3[01])(?:0[1-9]|1[0-2])(?:19|20)[0-9]{2}"
    r"|(?:0[1-9]|[12][0-9]|3[01])(?:0[1-9]|1[0-2])[0-9]{2}"
    r"|[0-9]{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12][0-9]|3[01]))$"
)
# Opaque storage identifiers (UUID/GUID) are not drawing numbers. Some public
# archives and document exports name every PDF after a UUID; admitting that
# token as an identity makes every page of a multi-page PDF look like a
# duplicate sheet. Reject the shape before it can become a candidate.
_UUID_RE = re.compile(
    r"^\{?[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}\}?$"
    r"|^[0-9A-F]{32}$",
    re.IGNORECASE,
)
_UUID_TOKEN_RE = re.compile(
    r"\{?[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}\}?",
    re.IGNORECASE,
)
# A truncated UUID (the first four groups) is still opaque storage identity.
_UUID_FRAGMENT_RE = re.compile(
    r"^[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}$",
    re.IGNORECASE,
)

# When two grammars match the same span, the more specific field grammar wins.
_GRAMMAR_PRIORITY = {
    "tekla": 0,
    "structured": 1,
    "numeric_composite": 2,
    "numeric_dotted_pair": 3,
    "prefixed_pair": 4,
    "numeric_pair": 5,
    "numeric_single": 6,
    "numeric_dotted": 7,
    "compact_sheet": 8,
    "dotted": 9,
    "short": 10,
    "alnum_field_id": 11,
}
_REVISION_ONLY_RE = re.compile(r"^(?:REV|R)-?[0-9]{1,3}$")
_SCALE_RE = re.compile(r"^[0-9]+:[0-9]+$")
_EXPLICIT_REVISION_SUFFIX_RE = re.compile(r"^(?:REV|R)[0-9]{1,3}$")
# Concrete strength/exposure class (e.g. C30/37-25-XC3). The structural suffix
# is identifier-shaped but is a material specification, never a drawing number.
_CONCRETE_GRADE_RE = re.compile(
    r"C\s*[0-9]{2}\s*/\s*[0-9]{2}\s*-\s*[0-9]{2}\s*-\s*XC\s*[0-9]",
    re.IGNORECASE,
)


def in_concrete_grade(text: str | None, start: int, end: int) -> bool:
    """True when ``text[start:end]`` lies inside a concrete grade token."""
    if not text:
        return False
    # PDF text layers sometimes expose soft/non-breaking hyphens. Normalising
    # them one-for-one keeps the candidate offsets valid.
    canonical = (
        text.replace("\u00ad", "-")
        .replace("\u2010", "-")
        .replace("\u2011", "-")
        .replace("\xa0", " ")
    )
    for match in _CONCRETE_GRADE_RE.finditer(canonical):
        if start >= match.start() and end <= match.end():
            return True
    return False


@dataclass(frozen=True)
class IdentifierCandidate:
    """A raw identifier-shaped observation, before identity admission."""

    value: str
    start: int
    end: int
    # ``tekla`` | ``structured`` | ``dotted`` | ``short`` plus the
    # labelled-field-only ``numeric_pair``, ``numeric_single``,
    # ``numeric_dotted``, ``prefixed_pair``, ``compact_sheet``,
    # ``numeric_composite``, ``numeric_dotted_pair`` and ``alnum_field_id``
    # grammars.
    grammar: str
    parts: tuple[str, ...]
    revision_suffix: str | None = None
    raw_value: str = ""

    @property
    def short(self) -> bool:
        return self.grammar == "short"

    @property
    def normalized(self) -> str:
        return norm_identifier(self.value)

    def to_dict(self) -> dict:
        return {
            "raw_text": self.raw_value or self.value,
            "value": self.value,
            "normalized": self.normalized,
            "grammar": self.grammar,
            "parts": list(self.parts),
            "revision_suffix": self.revision_suffix,
            "short": self.short,
        }


def _candidate_from_match(
    match: re.Match[str],
    grammar: str,
    source_text: str | None = None,
) -> IdentifierCandidate | None:
    value = match.group("id")
    raw_value = (
        source_text[match.start("id") : match.end("id")]
        if source_text is not None
        else value
    )
    normalized = norm_identifier(value)
    if not value or len(value) > 64:
        return None
    if _UUID_RE.match(normalized) or _UUID_FRAGMENT_RE.match(normalized):
        # A UUID/GUID is an opaque file-storage token, never a printed drawing
        # number. Treating it as an identifier produces false duplicate-sheet
        # findings for every page of a multi-page PDF.
        return None
    if source_text:
        # A grammar may match one fragment of a full UUID (the ASCII hyphens are
        # identifier-shaped). Reject anything contained in a UUID token.
        for uuid_match in _UUID_TOKEN_RE.finditer(source_text):
            # Any overlap (not only full containment) is part of an opaque
            # storage identifier; an extension or separator can extend the
            # grammar match past the UUID token.
            if (
                uuid_match.start() < match.end("id")
                and match.start("id") < uuid_match.end()
            ):
                return None
    parts = identifier_parts(value)
    if grammar == "short":
        if len(parts) != 2 or not (
            1 <= len(parts[0]) <= 3 and 1 <= len(parts[1]) <= 5
        ):
            return None
    elif grammar == "prefixed_pair":
        # ``P1-11``, ``B01-032``, ``R1-06``. The prefix must start with a
        # letter and contain at most one digit; the sheet part is numeric.
        if len(parts) != 2:
            return None
        prefix = parts[0]
        if not (1 <= len(prefix) <= 3) or not prefix[0].isalpha():
            return None
        if sum(ch.isdigit() for ch in prefix) > 1:
            return None
        if not parts[1].isdigit() or not (1 <= len(parts[1]) <= 5):
            return None
    elif grammar == "numeric_pair":
        # ``13-06``, ``157-85``, ``0-51``. Deliberately no date: a three-part
        # date cannot match this two-part grammar, and the lookahead rejects a
        # following ``-`` group.
        if len(parts) != 2 or not all(p.isdigit() for p in parts):
            return None
        if not (1 <= len(parts[0]) <= 5 and 1 <= len(parts[1]) <= 5):
            return None
    elif grammar == "numeric_dotted":
        # ``2.00.01`` — a numeric dotted sheet number. Only a drawing-number
        # label slot may request this grammar; free text/scales are excluded.
        dotted = tuple(p for p in normalized.split(".") if p)
        if len(dotted) < 3 or not all(p.isdigit() for p in dotted):
            return None
        if not all(1 <= len(p) <= 4 for p in dotted):
            return None
        if _DOTTED_DATE_RE.match(normalized):
            return None
        parts = dotted
    elif grammar == "numeric_composite":
        # ``85.01-101`` / ``85.01 1.02`` / ``85,01-1,03``. The field label and
        # slot are the admission context; this branch only proves the printed
        # token is a coherent multi-component number, never a date or scale.
        if len(value) < 4 or len(value) > 32:
            return None
        digits = sum(ch.isdigit() for ch in value)
        if digits < 3:
            return None
        if not re.search(r"[.,]", value):
            return None
        if (
            _DATE_RE.match(normalized)
            or _DOTTED_DATE_RE.match(normalized)
            or _COMPACT_DATE_RE.match(normalized)
            or _SCALE_RE.match(normalized)
        ):
            return None
        parts = tuple(
            p for p in re.split(r"[.,\-\s]+", value.strip()) if p
        )
        if len(parts) < 2:
            return None
        if not all(p.isdigit() for p in parts):
            return None
    elif grammar == "numeric_dotted_pair":
        # ``85.01``. Two numeric dotted groups are common sheet identifiers in a
        # drawing-number slot; a valid day.month pair is rejected as a date.
        if len(value) < 4 or len(value) > 16:
            return None
        if _PARTIAL_DATE_RE.match(normalized) or _DOTTED_DATE_RE.match(normalized):
            return None
        parts = tuple(p for p in normalized.split(".") if p)
        if len(parts) != 2 or not all(p.isdigit() for p in parts):
            return None
        if not all(2 <= len(p) <= 4 for p in parts):
            return None
    elif grammar == "alnum_field_id":
        # ``(A+V)34-01`` / ``AB12-34``. A labelled field slot may contain a
        # separator-joined alphanumeric stamp; prose, profile designations,
        # revision codes, dates, scales and concrete grades are refused.
        if len(value) < 4 or len(value) > 32:
            return None
        if not any(ch.isalpha() for ch in value):
            return None
        if sum(ch.isdigit() for ch in value) < 2:
            return None
        if not re.search(r"[-/+.]", value):
            return None
        if in_concrete_grade(source_text, match.start("id"), match.end("id")):
            return None
        if (
            _DATE_RE.match(normalized)
            or _DOTTED_DATE_RE.match(normalized)
            or _REVISION_ONLY_RE.match(normalized)
            or _SCALE_RE.match(normalized)
        ):
            return None
        parts = tuple(p for p in re.split(r"[-/+.\s]+", value) if p)
    elif grammar == "numeric_single":
        # A bare printed sheet number such as ``101481``. Only 5-7 digits are
        # accepted; four-digit years and eight-digit dates never match.
        if len(parts) != 1 or not normalized.isdigit():
            return None
        if not (5 <= len(normalized) <= 7):
            return None
        if _COMPACT_DATE_RE.match(normalized):
            return None
    elif grammar == "compact_sheet":
        # ``S001`` / ``C101`` / ``R6041``. Two letters at most keeps common
        # standard/company prefixes (``ISO9001``, ``ASTM36``) out.
        if len(parts) != 1:
            return None
        if not (4 <= len(normalized) <= 6):
            return None
        letters = sum(ch.isalpha() for ch in normalized)
        digits = sum(ch.isdigit() for ch in normalized)
        if not (1 <= letters <= 2):
            return None
        if not (2 <= digits <= 4) or letters + digits != len(normalized):
            return None
    elif grammar == "dotted":
        # A single dot-separated sheet token: the dot is part of the value, not
        # a dash-separated group. Require both a letter prefix and digits.
        if len(parts) != 1 or "." not in value:
            return None
        if not any(ch.isalpha() for ch in normalized) or not any(
            ch.isdigit() for ch in normalized
        ):
            return None
    else:
        if len(parts) < 3 or len(parts) > 10:
            return None
        if not any(ch.isalpha() for ch in normalized):
            # All-numeric groups (dates, dimensions, room ranges) are not
            # engineering drawing identifiers.
            return None
        if not any(ch.isdigit() for ch in normalized):
            return None
    if _DATE_RE.match(normalized) or _REVISION_ONLY_RE.match(normalized):
        return None
    if _SCALE_RE.match(normalized):
        return None
    revision_suffix = None
    if len(parts) >= 3 and _EXPLICIT_REVISION_SUFFIX_RE.match(parts[-1]):
        revision_suffix = parts[-1]
    return IdentifierCandidate(
        value=value,
        start=match.start("id"),
        end=match.end("id"),
        grammar=grammar,
        parts=parts,
        revision_suffix=revision_suffix,
        raw_value=raw_value,
    )


def find_identifier_candidates(
    profile: ExtractionProfile | str | None,
    text: str,
    *,
    include_short: bool = True,
    include_field_grammars: bool = False,
) -> list[IdentifierCandidate]:
    """Return identifier-shaped observations in ``text``.

    This is intentionally broader than :func:`find_identifiers`; callers must
    apply contextual admission. Overlapping matches prefer the longest value so
    a profile-specific full identifier is never truncated by the generic
    grammar.

    ``include_field_grammars`` enables shapes that are common sheet numbers but
    ambiguous in free text (numeric pairs, bare numeric numbers, prefixed pairs
    with a digit in the prefix and compact letter+digit stamps). Only a
    recognised drawing-number label slot may request them; filename and
    unlabelled spatial discovery must stay on the conservative grammars.
    """
    if isinstance(profile, str) or profile is None:
        profile = get_profile(profile)
    if not text:
        return []
    match_text = normalize_for_matching(text)
    found: list[IdentifierCandidate] = []
    for match in profile.drawing_re.finditer(match_text):
        # The profile pattern always exposes the named ``id`` group.
        grammar = "tekla" if profile.name == "tekla_is" else "structured"
        candidate = _candidate_from_match(match, grammar, text)
        if candidate is not None:
            found.append(candidate)
    for match in _STRUCTURED_RE.finditer(match_text):
        candidate = _candidate_from_match(match, "structured", text)
        if candidate is not None:
            found.append(candidate)
    for match in _DOTTED_RE.finditer(match_text):
        candidate = _candidate_from_match(match, "dotted", text)
        if candidate is not None:
            found.append(candidate)
    if include_short:
        for match in _SHORT_RE.finditer(match_text):
            candidate = _candidate_from_match(match, "short", text)
            if candidate is not None:
                found.append(candidate)
    if include_field_grammars:
        for regex, grammar in (
            (_NUMERIC_COMPOSITE_RE, "numeric_composite"),
            (_NUMERIC_DOTTED_PAIR_RE, "numeric_dotted_pair"),
            (_FIELD_ALNUM_RE, "alnum_field_id"),
            (_NUMERIC_PAIR_RE, "numeric_pair"),
            (_NUMERIC_SINGLE_RE, "numeric_single"),
            (_NUMERIC_DOTTED_RE, "numeric_dotted"),
            (_PREFIXED_PAIR_RE, "prefixed_pair"),
            (_COMPACT_SHEET_RE, "compact_sheet"),
        ):
            for match in regex.finditer(match_text):
                candidate = _candidate_from_match(match, grammar, text)
                if candidate is not None:
                    found.append(candidate)
    if not found:
        return []
    # Longest match wins on overlap; identical spans are de-duplicated with the
    # more specific field grammar first.
    found.sort(
        key=lambda c: (
            c.start,
            -(c.end - c.start),
            _GRAMMAR_PRIORITY.get(c.grammar, 99),
            c.grammar,
            c.value,
        )
    )
    out: list[IdentifierCandidate] = []
    for candidate in found:
        if any(
            candidate.start < existing.end and candidate.end > existing.start
            for existing in out
        ):
            continue
        out.append(candidate)
    return out


@dataclass(frozen=True)
class CollectionIdentityHints:
    """Collection-level filename evidence used to admit short identifiers.

    Membership is *supporting* evidence only. It never overrides an explicit
    title-block field, and an empty hint set falls back to the conservative
    single-sheet rules.
    """

    known_identifiers: frozenset[str] = frozenset()
    prefixes: Mapping[str, int] = field(default_factory=dict)
    segment_counts: Mapping[int, int] = field(default_factory=dict)
    file_count: int = 0

    def supports(self, value: str | None) -> bool:
        norm = norm_identifier(value)
        if not norm:
            return False
        if norm in self.known_identifiers:
            return True
        parts = identifier_parts(norm)
        if not parts:
            return False
        return int(self.prefixes.get(parts[0], 0)) >= 2

    def to_dict(self) -> dict:
        return {
            "known_identifiers": sorted(self.known_identifiers),
            "prefixes": dict(sorted(self.prefixes.items())),
            "segment_counts": {
                str(k): v for k, v in sorted(self.segment_counts.items())
            },
            "file_count": self.file_count,
        }


def filename_candidates(
    rel_path: str, profile: ExtractionProfile | str | None = None
) -> list[IdentifierCandidate]:
    """Identifier candidates present in a file stem, strongest coverage first."""
    import os

    if isinstance(profile, str) or profile is None:
        profile = get_profile(profile)
    stem = os.path.splitext(os.path.basename(rel_path))[0]
    candidates = find_identifier_candidates(profile, stem)
    if not candidates:
        return []
    out: list[IdentifierCandidate] = []
    for candidate in candidates:
        coverage = (candidate.end - candidate.start) / max(len(stem), 1)
        # A token embedded in a descriptive filename is a weak observation, not
        # a filename identity. Exact or dominant coverage is required.
        if coverage >= 0.6:
            out.append(candidate)
    out.sort(
        key=lambda c: (
            -(c.end - c.start),
            0 if c.grammar == "tekla" else 1,
            c.start,
        )
    )
    return out


def collection_hints_from_paths(
    rel_paths: Iterable[str], profile: ExtractionProfile | str | None = None
) -> CollectionIdentityHints:
    """Derive conservative collection hints from a run's file names."""
    known: set[str] = set()
    prefixes: dict[str, int] = {}
    segments: dict[int, int] = {}
    count = 0
    for rel_path in rel_paths:
        count += 1
        candidates = filename_candidates(rel_path, profile)
        if not candidates:
            continue
        best = candidates[0]
        known.add(best.normalized)
        if best.parts:
            prefixes[best.parts[0]] = prefixes.get(best.parts[0], 0) + 1
        segments[len(best.parts)] = segments.get(len(best.parts), 0) + 1
    return CollectionIdentityHints(
        known_identifiers=frozenset(known),
        prefixes=prefixes,
        segment_counts=segments,
        file_count=count,
    )


# ---------------------------------------------------------------------------
# Profile definition
# ---------------------------------------------------------------------------


@lru_cache(maxsize=64)
def _compiled(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern)


@dataclass(frozen=True)
class ExtractionProfile:
    name: str
    # Regex with a named group ``id`` matching a full drawing identifier.
    drawing_number_pattern: str
    # Regex matching a marker/callout identifier token (a section/detail id).
    marker_pattern: str
    # Labels for title-block fields, with the anchor text variants observed.
    titleblock_labels: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # Glyphs that, adjacent to a marker, prove a section / detail view.
    section_glyphs: tuple[str, ...] = ()
    detail_glyphs: tuple[str, ...] = ()
    # Headings that mark a general-notes region (case-insensitive substring).
    notes_glyphs: tuple[str, ...] = ()
    scale_pattern: str = r"\b1\s*:\s*\d{1,4}\b"
    # Fallback title-block region as fractions of the page (used only when no
    # label anchors were found). (x_frac, y_frac) = start of the strip.
    titleblock_fallback_x_frac: float = 0.80
    titleblock_fallback_y_frac: float = 0.55
    # Value slot tolerances for label->value association (PDF points).
    label_value_dx: float = 80.0
    label_value_dy: float = 60.0
    # Where a value may sit relative to its title-block label, in the label's
    # own reading frame:
    #   ``below``        - the historical default (next row down);
    #   ``inline_right`` - same row, immediately after the label;
    #   ``above_top``    - topmost row of the label's column above it (revision
    #                      history tables list the newest issue at the top).
    # A profile-scoped list keeps producers that rely on the historical
    # behaviour unchanged.
    label_value_slots: tuple[str, ...] = ("below",)
    # Optional structured title-block layout. ``verkis_standard`` recognises the
    # Verkis layout where the project number and drawing number are inline after
    # ``VERKFANG``/``TEIKNING`` and the unlabeled project/discipline/title block
    # sits directly above that row.
    titleblock_layout: str | None = None
    # Spatial tolerances for marker/target and callout grouping.
    marker_dx: float = 175.0
    marker_dy: float = 32.0
    marker_min_size_delta: float = 1.0
    # Markers are never drawn inside the sheet border/grid margin.
    border_margin_pt: float = 60.0
    line_merge_gap_pt: float = 2.5
    baseline_tol_pt: float = 3.0
    rule_version: str = INDEX_RULE_VERSION
    # Exact label variants that constitute *distinctive* evidence for this
    # profile. Used only for automatic selection, and only in addition to two
    # observed profile labels; an explicitly requested profile is never gated.
    distinctive_labels: tuple[str, ...] = ()

    @property
    def drawing_re(self) -> re.Pattern[str]:
        return _compiled(self.drawing_number_pattern)

    @property
    def marker_re(self) -> re.Pattern[str]:
        return _compiled(self.marker_pattern)

    @property
    def scale_re(self) -> re.Pattern[str]:
        return _compiled(self.scale_pattern)


# Icelandic / Tekla Structures title-block profile observed in the current
# collection. Kept fully data-driven so a new project only needs a new profile.
TEKLA_IS = ExtractionProfile(
    name="tekla_is",
    # e.g. 77031-TC-902-20000-1-00-A41  and  77031-TC-902-20100-3-001
    drawing_number_pattern=(
        r"(?<![0-9A-Za-z\-])"
        r"(?P<id>[0-9]{5}-[A-Z]{2}-[0-9]{3}-[0-9]{5}(?:-[A-Z0-9]{1,6}){1,4})"
        r"(?![0-9A-Za-z\-])"
    ),
    marker_pattern=r"^(?:SNI[ÐD]|DEILI|DEIL|SECT(?:ION)?|DETAIL|ELEV(?:ATION)?|S?[A-Z]?\d{1,3}(?:-\d{1,3})?)$",
    titleblock_labels={
        "drawing_number": ("Nr. teikningar:", "Nr. teikningar", "Drawing number:"),
        "drawing_type": ("Tegund teikningar:", "Tegund teikningar", "Drawing type:"),
        "company": ("Fyrirtæki:", "Company:"),
        "discipline": ("Fagsvið/AD:", "Fagsvið", "Discipline:"),
        "scale": ("Mælikvarði@A1:", "Mælikvarði", "Scale:"),
        "milestone": ("Tímamót:", "Milestone:"),
        "status": ("Staða:", "Status:"),
        "project_stage": ("Verkefnastig:", "Project stage:"),
        "project_number": ("Verknúmer:", "Project number:"),
        "land_number": ("Landnúmer:", "Land number:"),
        "place_ref": ("Staðgreinir:", "Location ref:"),
        "project": ("Verkefni:", "Project:"),
        "designer": ("Hönnuður:", "Designer:"),
        "checked_by": ("Skoðað af:", "Checked by:"),
        "approved_by": ("Samþykkt af:", "Approved by:"),
        "drawn_by": ("Teiknað af:", "Drawn by:"),
        "issue": ("Útgáfa:", "Issue:"),
    },
    section_glyphs=("SNIÐ", "SNID", "SNI\u00d0", "SECTION", "SECT"),
    detail_glyphs=("DEILI", "DEIL", "DETAIL"),
    notes_glyphs=("skýringar", "skýring", "skyr", "general note", "notes:"),
    scale_pattern=r"\b1\s*:\s*\d{1,4}\b",
    distinctive_labels=(
        "Nr. teikningar:",
        "Tegund teikningar:",
        "Fagsvið/AD:",
        "Mælikvarði@A1:",
        "Landnúmer:",
        "Staðgreinir:",
    ),
)

# Verkis standard title block (observed on the 17184 structural set). The row
# is: ``VERKFANG 17184 TEIKNING C50.030 A`` and the revision table above it uses
# labels ``ÚTG``/``DAGS``/``SKÝRINGAR``/``HANNAÐ`` with newest issue on top. The
# unlabeled block above carries location, project name, discipline and drawing
# title. Everything below is evidence, never a mandatory template: a sheet that
# does not show these labels never selects this profile.
VERKIS_IS = ExtractionProfile(
    name="verkis_is",
    # e.g. C50.030, C10.031
    drawing_number_pattern=(
        r"(?<![0-9A-Za-z_.\-])"
        r"(?P<id>[A-Z]{1,3}[0-9]{2,3}\.[0-9]{2,4})"
        r"(?![0-9A-Za-z_.\-])"
    ),
    marker_pattern=r"^(?:SNI[ÐD]|DEILI|DEIL|SECT(?:ION)?|DETAIL|ELEV(?:ATION)?|S?[A-Z]?\d{1,3}(?:[-.]\d{1,3})?)$",
    titleblock_labels={
        "project_number": ("VERKFANG",),
        "drawing_number": ("TEIKNING",),
        "date": ("DAGS", "DAGSETNING"),
        "designer": ("HANNAÐ", "HANNAÐUR", "HÖNNUÐUR", "HANNAD"),
        "revision_note": ("SKÝRINGAR", "SKYRINGAR"),
        "issue_number": ("ÚTG", "ÚTGÁFA", "UTG"),
        "project": ("VERKHEITI", "VERKEFNI"),
    },
    notes_glyphs=("almennar skýringar", "skýringar", "skyr"),
    scale_pattern=r"\b1\s*:\s*\d{1,4}\b",
    titleblock_fallback_x_frac=0.78,
    titleblock_fallback_y_frac=0.55,
    label_value_dx=140.0,
    label_value_dy=90.0,
    label_value_slots=("inline_right", "above_top"),
    titleblock_layout="verkis_standard",
    distinctive_labels=("VERKFANG",),
)

# Generic fallback. The regex still recognises the established four-part
# conventions, but *identity admission* uses the adaptive candidate grammar
# above so short sheet numbers are not silently excluded. The legacy
# ``validate_identifier`` remains available for callers that explicitly want
# the old conservative check.
DEFAULT = ExtractionProfile(
    name="default",
    drawing_number_pattern=r"(?<![0-9A-Za-z\-])(?P<id>[A-Z0-9]{2,8}(?:-[A-Z0-9]{1,8}){3,8})(?![0-9A-Za-z\-])",
    marker_pattern=r"^(?:S?[A-Z]?\d{1,3}(?:[-.]\d{1,3})?)$",
    titleblock_labels={},
    section_glyphs=(),
    detail_glyphs=(),
)

PROFILES: dict[str, ExtractionProfile] = {
    TEKLA_IS.name: TEKLA_IS,
    VERKIS_IS.name: VERKIS_IS,
    DEFAULT.name: DEFAULT,
}


# ---------------------------------------------------------------------------
# Shared title-block label lexicon
# ---------------------------------------------------------------------------
#
# These are *clues*, not a mandatory template. Profile-specific labels take
# precedence; the generic lexicon lets a new collection be understood without a
# new profile and without assuming Tekla/Icelandic labels.

GENERIC_TITLEBLOCK_LABELS: Mapping[str, tuple[str, ...]] = {
    "drawing_number": (
        "Teikninganúmer",
        "Teikninganumer",
        "Teikningarnúmer",
        "Teikningarnumer",
        "Teikninúmer",
        "Teikninumer",
        "Númer teikningar",
        "Numer teikningar",
        "Teikning nr",
        "Teikning nr.",
        "Teikningar nr",
        "Teikn nr",
        "Teikn nr.",
        "Teikn. nr",
        "Teikn. nr.",
        "Tkn nr",
        "Tkn nr.",
        "Tkn. nr",
        "Tkn. nr.",
        "Nr. teikningar",
        "Nr. teikningar:",
        "Telkn nr",
        "Drawing No",
        "Drawing No.",
        "Drawing Number",
        "Drawing #",
        "DWG No",
        "DWG No.",
        "Dwg No",
        "Dwg. No.",
        "Dwg nr",
        "Dwg. nr",
        "Drg No",
        "Drg. No.",
        "Sheet No",
        "Sheet Number",
    ),
    # A bare "Teikning"/"Drawing" label may head either the drawing number or
    # the drawing title cell. It is resolved from the associated value shape,
    # never from an assumed layout.
    "drawing_label": ("Teikning", "Drawing"),
    "drawing_type": (
        "Tegund teikningar",
        "Tegund",
        "Drawing type",
        "Sheet type",
    ),
    "drawing_title": (
        "Heiti",
        "Heiti teikningar",
        "Teikniheiti",
        "Titill",
        "Title",
        "Drawing Title",
        "Drawing Title:",
    ),
    "issue": (
        "Útgáfa",
        "Utgafa",
        "Útgáfa:",
        "Revision",
        "Revision No",
        "Revision No.",
        "Rev",
        "Rev.",
        "Rev No",
        "Rev No.",
    ),
    "scale": (
        "Kvarði",
        "Kvardi",
        "Mælikvarði",
        "Maelikvardi",
        "Mælikvarði@A1",
        "Maelikvardi@A1",
        "Scale",
        "Scale @A1",
    ),
    "date": ("Dagsetning", "Dags", "Date", "Date Drawn"),
    "project": (
        "Verkefni",
        "Verkefnisheiti",
        "Verkheiti",
        "Project",
        "Project Name",
    ),
    "project_number": (
        "Verknúmer",
        "Verknumer",
        "Verk nr",
        "Project No",
        "Project No.",
        "Project Number",
        "Project #",
    ),
    "discipline": (
        "Fagsvið",
        "Fagsvith",
        "Fagsvið/AD",
        "Fagsvith/AD",
        "Fag",
        "Discipline",
        "Discipline Code",
        "Discipline/Dept",
    ),
    "drawing_type": (
        "Tegund teikningar",
        "Tegund",
        "Drawing Type",
        "Type",
    ),
    "company": ("Fyrirtæki", "Fyrirtaeki", "Company"),
    "designer": (
        "Hönnuður",
        "Honnudur",
        "Hannað",
        "Hannad",
        "Designer",
        "Designed by",
    ),
    "checked_by": (
        "Skoðað af",
        "Skodad af",
        "Yfirfarið",
        "Yfirfarid",
        "Checked by",
        "Checked",
    ),
    "approved_by": ("Samþykkt af", "Samthykkt af", "Approved by", "Approved"),
    "drawn_by": (
        "Teiknað af",
        "Teiknad af",
        "Teiknað",
        "Teiknad",
        "Drawn by",
        "Drawn",
    ),
    "status": ("Staða", "Stada", "Status"),
    "milestone": ("Tímamót", "Timamot", "Milestone"),
    "project_stage": ("Verkefnastig", "Project Stage"),
    "owner": ("Eigandi", "Owner"),
}


def titleblock_label_lookup(
    profile: ExtractionProfile | str | None = None,
) -> dict[str, str]:
    """Normalized label text -> canonical field key.

    Profile labels win over generic labels when both spell a variant.
    """
    if isinstance(profile, str) or profile is None:
        profile = get_profile(profile)
    lookup: dict[str, str] = {}
    if not profile.titleblock_labels:
        # General-purpose path: the multilingual lexicon is the vocabulary.
        for key, variants in GENERIC_TITLEBLOCK_LABELS.items():
            for variant in variants:
                lookup.setdefault(norm_label(variant), key)
        return lookup
    # A specific profile is a compatibility mode. Its own labels define the
    # slots; generic words must not split an existing value area (for example a
    # value literally printed as "Title" under "Tegund teikningar").
    for key, variants in profile.titleblock_labels.items():
        for variant in variants:
            lookup[norm_label(variant)] = key
    return lookup


def get_profile(name: str | None) -> ExtractionProfile:
    """Resolve a profile name.

    ``auto``/``None`` means *general-purpose extraction*, never the Tekla
    profile. A caller that has positive Tekla label evidence (see
    :func:`detect_profile`) must request ``tekla_is`` explicitly.
    """
    if not name or name == "auto":
        return DEFAULT
    profile = PROFILES.get(name)
    if profile is None:
        raise KeyError(f"Unknown extraction profile: {name}")
    return profile


def detect_profile(label_texts: Sequence[str]) -> str:
    """Choose a profile name from the label vocabulary actually present.

    Only positive evidence for a profile returns that profile. Absence of
    evidence returns ``default``; it never means Tekla by default.
    """
    observed = {norm_label(t) for t in label_texts}
    # OCR lines often merge adjacent title-block cells into one run
    # (``VERKFANG 03076 TEIKNING``). A short line's tokens are therefore also
    # label evidence; long prose lines are not tokenised, so a note that
    # happens to contain a label word cannot select a producer profile.
    for text in label_texts:
        stripped = (text or "").strip()
        parts = [p for p in re.split(r"\s+", stripped) if p]
        if 0 < len(parts) <= 6:
            observed.update(norm_label(p) for p in parts)
    # A lower-resolution OCR pass can drop every space in a title-block row
    # (``VERKFANG17184TEIKNING``). For short, stamp-like lines only, accept
    # known label words as substrings as well; this restores the producer
    # profile without letting prose select one.
    known_labels = {
        norm_label(variant)
        for profile in PROFILES.values()
        for variants in profile.titleblock_labels.values()
        for variant in variants
        if len(norm_label(variant)) >= 6
    }
    for text in label_texts:
        stripped = (text or "").strip()
        if not stripped or len(stripped) > 80:
            continue
        if not (stripped.isupper() or any(character.isdigit() for character in stripped)):
            continue
        normalized = norm_label(stripped)
        observed.update(
            label for label in known_labels if label and label in normalized
        )
    best_name = DEFAULT.name
    best_hits = 0
    best_hint_hits = 0
    for profile in PROFILES.values():
        if not profile.titleblock_labels:
            continue
        variants = {
            norm_label(v)
            for vs in profile.titleblock_labels.values()
            for v in vs
        }
        hits = len(observed & variants)
        distinctive = {norm_label(v) for v in profile.distinctive_labels}
        distinctive_hits = len(observed & distinctive)
        if hits > best_hits:
            best_hits = hits
            best_hint_hits = distinctive_hits
            best_name = profile.name
    # Two generic words (for example ``Project`` and ``Scale``) are not enough
    # evidence for a specific profile. A profile with declared distinctive
    # labels also needs at least one of them; ambiguity resolves to the
    # general-purpose path, never to a specific producer by default.
    if best_hits < 2:
        return DEFAULT.name
    selected = PROFILES.get(best_name)
    if selected is not None and selected.distinctive_labels and best_hint_hits < 1:
        return DEFAULT.name
    return best_name


def validate_identifier(profile: ExtractionProfile, value: str) -> bool:
    """Legacy conservative structural validation.

    Kept for callers/tests that intentionally use the pre-Stage-2 rule. The
    adaptive identity path uses :func:`find_identifier_candidates` plus explicit
    contextual admission instead.
    """
    parts = identifier_parts(value)
    if len(parts) < 4:
        return False
    if profile.name == DEFAULT.name:
        return any(p.isdigit() and len(p) >= 5 for p in parts)
    return True


def find_identifiers(profile: ExtractionProfile, text: str) -> list[tuple[int, int, str]]:
    """Legacy strict matching used by preserved baseline tests.

    New callers should use :func:`find_identifier_candidates` and admit the
    result against title-block/context/collection evidence.

    Matching happens on reconstructed text, but the character offsets let the
    caller map a match back to the exact member spans that produced it, so no
    source evidence is lost when an identifier spans several PDF spans.
    """
    out: list[tuple[int, int, str]] = []
    for m in profile.drawing_re.finditer(text or ""):
        value = m.group("id")
        if validate_identifier(profile, value):
            out.append((m.start("id"), m.end("id"), value))
    return out
