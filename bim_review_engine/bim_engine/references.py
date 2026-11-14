"""Section/detail marker and drawing-reference extraction.

Everything here is derived from positioned text: no vision, no AI, no guessing.
A reference is always stored, even when it cannot be interpreted confidently.
Marker labels are only attached to a reference when the geometry supports it
(a larger marker glyph directly above a standalone drawing number).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Sequence

from .constants import (
    MARKER_DETAIL,
    MARKER_SECTION,
    MARKER_UNKNOWN,
    REF_BODY,
    REF_CALLOUT,
    REF_NOTE,
    REF_TITLE_BLOCK,
)
from .drawing_identity import DrawingIdentity
from .profiles import (
    CollectionIdentityHints,
    ExtractionProfile,
    find_identifier_candidates,
    in_concrete_grade,
    norm_identifier,
)
from .textgroups import SpanRef, TextRun, in_bbox

# A short sheet number in body text is admitted only with an explicit drawing
# reference cue (or collection membership / a callout marker). This keeps room
# labels and detail callouts from becoming drawing references by shape alone.
# Inflected Icelandic forms ("teikningu", "teikningar", "sérteikn.") are matched
# by stem, not by the exact singular noun.
_REFERENCE_CUE_RE = re.compile(
    r"(?:see|refer\w*|ref\.?|drawing\w*|dwg|sheet|sj[áa]|teikn\w*|v[ií]s\w*)",
    re.IGNORECASE,
)

# CONSTRUCTION REVIEW-4: printed body-text drawing references in the compact and
# prefixed identifier families used by plumbing/electrical/structural producers
# (``P1 -11``, ``B1 036``, ``P0 000``, ``S-006``, ``B201``). These are admitted
# only in native text, immediately after an explicit reference cue, and only in
# a conservative sheet-code shape. A code-shaped token with no cue is never a
# reference (``45x95 c/c400``, rebar mark ``K12``, steel grade ``S235``).
_BODY_REFERENCE_CUE_RE = re.compile(
    r"(?:teikn\w*|drawing\w*|\bdwg\b|\bsheet\b|\bsj[áa]\b|\bsbr\.?|"
    r"\bsee\b|\brefer\w*|\bref\.?|\bv[ií]s\w*)",
    re.IGNORECASE,
)
_BODY_CUE_MAX_GAP = 32
_BODY_CODE_MAX_LEN = 48
_BODY_CODE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "dotted",
        re.compile(
            r"(?i)(?<![A-Za-z0-9._\-])(?P<id>[A-Z]{1,3}\d{2,3}\.\d{2,4})"
            r"(?![A-Za-z0-9_\-])(?!\.\w)"
        ),
    ),
    (
        "separated",
        re.compile(
            r"(?i)(?<![A-Za-z0-9._\-])"
            r"(?P<id>[A-Z]{1,3}\d{0,2}[ \t]*-[ \t]*\d{2,4}|"
            r"[A-Z]{1,3}\d{1,2}[ \t]+\d{2,4})"
            r"(?![A-Za-z0-9_\-])(?!\.\w)"
        ),
    ),
    (
        "compact",
        re.compile(
            r"(?i)(?<![A-Za-z0-9._\-])(?P<id>[A-Z]{1,3}\d{3,4})"
            r"(?![A-Za-z0-9_\-])(?!\.\w)"
        ),
    ),
    (
        "structured",
        re.compile(
            r"(?i)(?<![A-Za-z0-9._\-])"
            r"(?P<id>[A-Z0-9]{2,12}(?:-[A-Z0-9]{1,12}){2,9})"
            r"(?![A-Za-z0-9_\-])"
        ),
    ),
    (
        "numeric_composite",
        re.compile(
            r"(?<![\w.,/\-])"
            r"(?P<id>\d{1,4}(?:[.,]\d{1,4})+(?:[-/ ]\d{1,4}(?:[.,]\d{1,4})*)+)"
            r"(?![A-Za-z0-9.,/\-])"
        ),
    ),
)
# Tokens that are code-shaped but are not drawing identifiers. These are
# material/concrete grades, nominal diameters, standards, paper sizes and
# explicit scales. Publication/inspection codes are never guessed from context.
_BODY_NON_SHEET_RE = re.compile(
    r"(?i)^(?:S\d{2,3}|C\d{2,3}|DN\d{1,3}|EN\d{2,5}|A[0-4]|\d{1,2}:\d{1,3})$"
)
# EV-11A: a printed date or date+time stamp is not a drawing identifier. The
# observed print stamp ``11.06.2025 17:18`` reaches the body-code pass as the
# token ``11.06.2025 17`` (the colon ends the numeric composite), whose
# normalized form is the fused ``11.06.202517``. Both forms, a plain date and an
# ISO date, are rejected here. The day/month ranges keep a numeric composite
# such as ``85.01-101`` (a real sheet code) out of the date shape.
_DATE_OR_TIME_RE = re.compile(
    r"(?i)^(?:"
    r"(?:0?[1-9]|[12]\d|3[01])[.\-/](?:0?[1-9]|1[0-2])[.\-/]"
    r"(?:\d{2}|\d{4})(?:[ T]\d{1,2}(?::\d{2}(?::\d{2})?)?)?"
    r"|(?:0?[1-9]|[12]\d|3[01])[.\-/](?:0?[1-9]|1[0-2])[.\-/]\d{4}\d{2}"
    r"|\d{4}-\d{2}-\d{2}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?"
    r")$"
)
# EV-11A: a reference to a *series* is a reference to a group of sheets, not a
# single-sheet target. ``refer to A500 SERIES sheets`` and ``SERIES A500`` are
# read as series mentions and are not extracted as one-sheet references.
_SERIES_WORD_RE = re.compile(
    r"(?i)(?:SERIES|SERIE|S[ÉE]R[ÍI]A|SERÍA|FLOKKUR)(?!\w)"
)
_BODY_UNIT_TAIL_RE = re.compile(
    r"(?i)^(?:mm|cm|m|kn|mpa|m2|m²|m3|m³|kg|%)\b"
)

# EV-9A: a token printed directly after an explicit *non-drawing* field label is
# a review/submittal/permit/contract/job/contact/registration number, not a
# drawing reference. The list is deliberately small and documented; every
# pattern is anchored at the end of the text immediately left of the token, so a
# passing mention of a field name elsewhere in the line cannot suppress a real
# reference. Icelandic and English producer labels are both covered.
_NON_DRAWING_FIELD_LABELS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?i)(?<!\w)(?:review\s*(?:id|no|nr)|yfirfer(?:ð|d)ar?\s*(?:auðkenni|númer|nr)|"
        r"r[ýy]ni\s*(?:id|nr))"
    ),
    re.compile(r"(?i)(?<!\w)(?:submittal|ums[oó]kn(?:ar)?)\s*(?:no|nr|n[uú]mer|#)?"),
    re.compile(r"(?i)(?<!\w)(?:permit|(?:byggingar)?leyfi)\s*(?:no|nr|n[uú]mer|#)?"),
    re.compile(r"(?i)(?<!\w)(?:contract|samnings?)\s*(?:no|nr|n[uú]mer|#)?"),
    re.compile(r"(?i)(?<!\w)(?:job|verk(?:no|n[uú]mer))\s*(?:no|nr|#)?"),
    re.compile(r"(?i)(?<!\w)(?:phone|tel|fax|s[ií]mi)\b"),
    re.compile(r"(?i)(?<!\w)(?:kt\.?|kennitala|vat|vsk)\b"),
    # ``staður``/``stadur`` is deliberately absent: as an unanchored suffix it
    # matched the end of ordinary Icelandic words such as ``verkstaður`` and
    # suppressed a real reference. Address fields alone are not enough to treat
    # the next token as a non-drawing number.
    re.compile(r"(?i)(?<!\w)(?:address|heimilisfang)\b"),
)
# EV-9A: an explicit blank target slot after a drawing-reference cue
# (``RISER E-1 ON DWG --``). Such a cue has no printed target, so an identifier
# *before* the cue is not that target and must not become a reference.
_PLACEHOLDER_TARGET_RE = re.compile(
    r"(?i)^(?:--+|-|—|–|XX+|X+|TBD|T\.B\.D\.?|N/?A|\[\s*\]|_+)$"
)
#: Upper bound on the printed distance between a token and a cue that follows
#: it. A cue farther away cannot make the earlier token its target.
_TRAILING_CUE_MAX_GAP = 40
#: Upper bound on the horizontal gap between a non-drawing field label and the
#: token it labels.
_LABEL_MAX_GAP_PT = 24.0


def _ends_with_non_drawing_label(text: str) -> bool:
    """True when ``text`` ends with an explicit non-drawing field label."""

    tail = str(text or "").rstrip(" \t:.#-")
    if not tail:
        return False
    for pattern in _NON_DRAWING_FIELD_LABELS:
        match = pattern.search(tail)
        if match is not None and match.end() == len(tail):
            return True
    return False


def _non_drawing_field_label_before(bbox, runs: Sequence[TextRun]) -> bool:
    """True when the token at ``bbox`` is printed directly after such a label.

    The label may be a separate text run on the same baseline (the normal case
    in a title block) or the prefix of the token's own run. Only an immediate
    left neighbour within :data:`_LABEL_MAX_GAP_PT` counts.
    """

    x0, y0, _x1, y1 = bbox
    height = max(1e-9, y1 - y0)
    left: list[TextRun] = []
    for run in runs:
        if run.x1 > x0 + 2.0 or run.x1 < x0 - 160.0:
            continue
        overlap = min(y1, run.y1) - max(y0, run.y0)
        if overlap < 0.5 * min(height, max(1e-9, run.y1 - run.y0)):
            continue
        left.append(run)
    if not left:
        return False
    left.sort(key=lambda run: run.x1)
    nearest = left[-1]
    if x0 - nearest.x1 > _LABEL_MAX_GAP_PT:
        return False
    return _ends_with_non_drawing_label(
        " ".join(str(run.text) for run in left[-3:])
    )


def _drawing_cue_before(text: str, start: int) -> bool:
    """True when any drawing cue is printed before ``start``."""

    return bool(_REFERENCE_CUE_RE.search(text, 0, start))


def _drawing_cue_before_in_sentence(text: str, start: int) -> bool:
    """True when a drawing cue precedes ``start`` in the same sentence.

    EV-9A-F: a token that already has its own drawing cue before it is the
    target of that cue and must not be suppressed by a *later* cue. The last cue
    before the token counts only when no sentence boundary separates them.
    """

    best: re.Match[str] | None = None
    for match in _REFERENCE_CUE_RE.finditer(text, 0, start):
        best = match
    if best is None:
        return False
    return not any(
        character in text[best.end() : start] for character in ".;\n\r"
    )


def _trailing_cue_has_placeholder_target(text: str, end: int) -> bool:
    """True when a cue after ``end`` is followed by an explicit blank slot.

    ``RISER E-1 ON DWG --``: the cue ``DWG`` follows the tag ``E-1`` and its
    target slot is the placeholder ``--``, so ``E-1`` is not a reference. The
    test is applied only to a cue in the same sentence, close to the token, and
    stops at the first cue: a real identifier after that cue keeps the token's
    earlier admission unchanged.

    EV-9A-F: an empty tail is **not** a placeholder. A cue at the end of a run
    may be completed by the next run (``... og teikningu`` + ``A-102``), so an
    empty tail must not drop the token. Only an explicitly printed blank slot
    (``--``, ``XX``, ``TBD``, brackets, underscores) suppresses the token.
    """

    for match in _REFERENCE_CUE_RE.finditer(text, end):
        between = text[end:match.start()]
        if len(between) > _TRAILING_CUE_MAX_GAP or any(
            character in between for character in ".;\n\r"
        ):
            return False
        tail = text[match.end():].lstrip()
        if not tail:
            return False
        # Read only the first printed token after the cue. Do not lstrip the
        # placeholder characters themselves: ``DWG -- RISER`` has a blank slot
        # followed by the next legend entry.
        first = re.split(r"\s+", tail)[0].strip(".,;:()[]\"'")
        return bool(_PLACEHOLDER_TARGET_RE.match(first))
    return False


@dataclass
class Anchor:
    role: str
    span: SpanRef


@dataclass
class Marker:
    marker_kind: str
    marker_label: str
    raw_text: str
    x0: float
    y0: float
    x1: float
    y1: float
    method: str
    confidence: float
    anchors: list[Anchor] = field(default_factory=list)
    source_reference: bool = False


@dataclass
class Reference:
    reference_type: str
    raw_identifier: str
    normalized_identifier: str
    x0: float
    y0: float
    x1: float
    y1: float
    context_text: str
    method: str
    confidence: float
    is_self_reference: bool
    marker_index: int | None
    anchors: list[Anchor] = field(default_factory=list)
    # Additive Stage 3 provenance: native | fused | ocr.
    evidence_origin: str = "native"
    ocr_confidence: float | None = None


def _union(bboxes: Sequence[tuple[float, float, float, float]]):
    return (
        min(b[0] for b in bboxes),
        min(b[1] for b in bboxes),
        max(b[2] for b in bboxes),
        max(b[3] for b in bboxes),
    )


def _standalone(run: TextRun, start: int, end: int) -> bool:
    remainder = (run.text[:start] + run.text[end:]).strip().strip(".,;:()[]")
    return remainder == ""


def _glyph_kind(text: str, profile: ExtractionProfile) -> str | None:
    upper = text.upper()
    for g in profile.section_glyphs:
        if g.upper() in upper:
            return MARKER_SECTION
    for g in profile.detail_glyphs:
        if g.upper() in upper:
            return MARKER_DETAIL
    return None


def _in_border(run: TextRun, page_width: float, page_height: float, margin: float) -> bool:
    """True when a run sits in the sheet border/margin (grid bubbles, frames)."""
    if margin <= 0:
        return False
    return (
        run.x0 < margin
        or run.y0 < margin
        or run.x1 > page_width - margin
        or run.y1 > page_height - margin
    )


def _find_marker_above(
    target: tuple[float, float, float, float],
    target_size: float | None,
    runs: Sequence[TextRun],
    profile: ExtractionProfile,
    exclude: set[tuple[int, int, int]],
    page_width: float,
    page_height: float,
) -> TextRun | None:
    tx0, ty0, tx1, ty1 = target
    best: tuple[float, TextRun] | None = None
    for run in runs:
        if run.members and run.members[0].address in exclude:
            continue
        if _in_border(run, page_width, page_height, profile.border_margin_pt):
            continue
        if run.size is None or target_size is None:
            continue
        if run.size < target_size + profile.marker_min_size_delta:
            continue
        if run.size > 30:  # implausible marker height
            continue
        text = run.text.strip()
        if not text or not profile.marker_re.match(text):
            continue
        # A glyph is never the marker identifier (only the number that labels it).
        if _glyph_kind(text, profile):
            continue
        gap = ty0 - run.y1
        if gap < -1.0 or gap > profile.marker_dy:
            continue
        dx = run.x0 - tx0
        if dx < -20.0 or dx > profile.marker_dx:
            continue
        if run.x0 > tx1 + 5.0:
            continue
        score = gap + abs(dx) * 0.01
        if best is None or score < best[0]:
            best = (score, run)
    return best[1] if best else None


def _nearby_glyph_kind(
    target: tuple[float, float, float, float],
    runs: Sequence[TextRun],
    profile: ExtractionProfile,
) -> str | None:
    tx0, ty0, tx1, ty1 = target
    for run in runs:
        kind = _glyph_kind(run.text, profile)
        if not kind:
            continue
        # glyph on the same visual band as the marker (slightly above the target)
        if run.y1 < ty0 - profile.marker_dy * 2.5 or run.y0 > ty1 + profile.marker_dy:
            continue
        if run.x1 < tx0 - 400.0 or run.x0 > tx1 + 400.0:
            continue
        return kind
    return None


def _notes_region(
    runs: Sequence[TextRun],
    profile: ExtractionProfile,
    tb_region: tuple[float, float, float, float],
    page_width: float,
    page_height: float,
) -> tuple[float, float, float, float] | None:
    """Region occupied by a general-notes block, anchored by its heading.

    The notes column starts at the heading and runs to the title block. Only
    used to *label the context* of a reference; it never changes the target.
    """
    if not profile.notes_glyphs:
        return None
    anchor = None
    for run in runs:
        text = run.text.lower()
        if any(g.lower() in text for g in profile.notes_glyphs):
            if anchor is None or (run.y0, run.x0) < (anchor.y0, anchor.x0):
                anchor = run
    if anchor is None:
        return None
    x0 = max(0.0, anchor.x0 - 15.0)
    y0 = max(0.0, anchor.y0 - 15.0)
    x1 = tb_region[0] if tb_region[0] > x0 else page_width
    y1 = page_height
    return (x0, y0, x1, y1)


def _body_cue_before(text: str, start: int) -> re.Match[str] | None:
    """Return the nearest reference cue that immediately precedes ``start``.

    The cue must be in the same sentence: a period, semicolon or newline between
    the cue and the code means the code is not part of that reference statement.
    """

    best: re.Match[str] | None = None
    for match in _BODY_REFERENCE_CUE_RE.finditer(text, 0, start):
        best = match
    if best is None:
        return None
    gap = start - best.end()
    if gap < 0 or gap > _BODY_CUE_MAX_GAP:
        return None
    between = text[best.end() : start]
    cue_text = best.group(0).casefold().rstrip(".")
    # ``teikn.``/``sbr.`` are abbreviations of the cue itself; their sentence
    # period is not a boundary. A full word followed by a period is a boundary.
    if between.startswith(".") and (
        cue_text in {"teikn", "sbr", "ref", "nr", "t.d"}
        or cue_text.endswith("teikn")
    ):
        between = between[1:]
    if any(character in between for character in ".;\n\r"):
        return None
    return best


def _valid_body_code(raw: str) -> bool:
    """Conservative sheet-code shape test for a cue-gated body mention."""

    value = raw.strip()
    if not value or len(value) > _BODY_CODE_MAX_LEN:
        return False
    if _BODY_NON_SHEET_RE.match(value) or _is_date_or_time_token(value):
        return False
    if not any(character.isalpha() for character in value):
        # A numeric composite is only a sheet code when it has a decimal/
        # separator group (``85.01-101``); a plain date or measurement is not.
        return bool(re.search(r"[.,]", value))
    if not any(character.isupper() for character in value):
        # Printed sheet codes are upper-case in the accepted corpora. A lower-
        # case token such as ``c400`` is a spacing/steel note, not a reference.
        return False
    if not any(character.isdigit() for character in value):
        return False
    if re.search(r"[ \t\-.]", value):
        return True
    # Compact family: at least three digits after the letter prefix (``B201``).
    return bool(re.fullmatch(r"[A-Z]{1,3}\d{3,4}", value))


def _is_date_or_time_token(value: str) -> bool:
    """True for a printed date/date-time stamp, never a drawing identifier."""

    return bool(_DATE_OR_TIME_RE.match(str(value or "").strip()))


def _is_series_reference(text: str, start: int, end: int) -> bool:
    """True when a token names a series, not one sheet.

    EV-11A: the series word may immediately follow the token (``A500 SERIES``)
    or immediately introduce it (``SERIES A500``). The test is local to the
    same run and does not suppress a genuine sheet code elsewhere on the line.
    """

    tail = text[end:].lstrip(" \t,.:;-")
    if _SERIES_WORD_RE.match(tail):
        return True
    head = text[:start].rstrip(" \t,.:;-")
    match = _SERIES_WORD_RE.search(head)
    return bool(match is not None and match.end() == len(head))


def _body_code_followed_by_unit(text: str, end: int) -> bool:
    tail = text[end : end + 6].lstrip()
    return bool(_BODY_UNIT_TAIL_RE.match(tail))


def _bbox_overlap_ratio(
    first: tuple[float, float, float, float],
    second: tuple[float, float, float, float],
) -> float:
    x0 = max(first[0], second[0])
    y0 = max(first[1], second[1])
    x1 = min(first[2], second[2])
    y1 = min(first[3], second[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    intersection = (x1 - x0) * (y1 - y0)
    area = max(1e-9, (first[2] - first[0]) * (first[3] - first[1]))
    return intersection / area


def _extract_body_references(
    runs: Sequence[TextRun],
    identity: DrawingIdentity,
    tb_region: tuple[float, float, float, float],
    notes_region: tuple[float, float, float, float] | None,
    existing: Sequence[Reference],
) -> list[Reference]:
    """Extract native, cue-gated compact/prefixed printed drawing references.

    This is the CONSTRUCTION REVIEW-4 extension. The standard pass above already
    handles dotted/structured identifiers and callout markers. This pass adds the
    identifier families that plumbing, electrical and structural producers print
    in body text, without weakening any existing gate:

    * only native text (an OCR misread can never create a documentary finding);
    * the code must immediately follow an explicit reference cue in the same
      sentence;
    * the code shape is conservative (no grades, scales, dates or measurements);
    * a code inside the title block is the page's own identity, not a mention;
    * a span that already produced a reference is never duplicated.
    """

    out: list[Reference] = []
    occupied: list[tuple[tuple[float, float, float, float], str]] = [
        ((ref.x0, ref.y0, ref.x1, ref.y1), ref.normalized_identifier)
        for ref in existing
    ]
    for run in runs:
        origin = str(getattr(run, "evidence_origin", "native") or "native")
        if origin != "native":
            continue
        text = run.text or ""
        if len(text) < 4:
            continue
        for _grammar, pattern in _BODY_CODE_PATTERNS:
            for match in pattern.finditer(text):
                raw = (match.group("id") or "").strip()
                if not _valid_body_code(raw):
                    continue
                start, end = match.start("id"), match.end("id")
                if _is_date_or_time_token(raw) or _is_series_reference(
                    text, start, end
                ):
                    continue
                cue = _body_cue_before(text, start)
                if cue is None:
                    continue
                if in_concrete_grade(text, start, end):
                    continue
                if _body_code_followed_by_unit(text, end):
                    continue
                spans = run.spans_for_range(start, end)
                if not spans:
                    continue
                bbox = _union([(s.x0, s.y0, s.x1, s.y1) for s in spans])
                cx = (bbox[0] + bbox[2]) / 2.0
                cy = (bbox[1] + bbox[3]) / 2.0
                if in_bbox(cx, cy, tb_region):
                    continue
                normalized = norm_identifier(raw)
                if not normalized:
                    continue
                # Two *different* codes can share one printed text span/line
                # (``teikningu P0 000 og P0 001``). Only the same normalized
                # identifier at the same location is a duplicate; a bbox
                # overlap alone must not suppress the second code.
                if any(
                    other_normalized == normalized
                    and _bbox_overlap_ratio(bbox, other_bbox) >= 0.5
                    for other_bbox, other_normalized in occupied
                ):
                    continue
                ref_type = (
                    REF_NOTE
                    if notes_region is not None and in_bbox(cx, cy, notes_region)
                    else REF_BODY
                )
                cue_text = cue.group(0).casefold()
                confidence = (
                    0.7
                    if (
                        "teikn" in cue_text
                        or "drawing" in cue_text
                        or "dwg" in cue_text
                        or "sheet" in cue_text
                    )
                    else 0.6
                )
                out.append(
                    Reference(
                        reference_type=ref_type,
                        raw_identifier=raw,
                        normalized_identifier=normalized,
                        x0=bbox[0],
                        y0=bbox[1],
                        x1=bbox[2],
                        y1=bbox[3],
                        context_text=text.strip()[:200],
                        method="body_text_reference_cue",
                        confidence=confidence,
                        is_self_reference=(
                            normalized == identity.normalized_identifier
                            and bool(identity.normalized_identifier)
                        ),
                        marker_index=None,
                        anchors=[Anchor("target", span) for span in spans],
                        evidence_origin="native",
                    )
                )
                occupied.append((bbox, normalized))
    return out


def extract_markers_and_references(
    runs: Sequence[TextRun],
    profile: ExtractionProfile,
    identity: DrawingIdentity,
    page_width: float,
    page_height: float,
    *,
    collection_hints: CollectionIdentityHints | None = None,
    known_identifiers: set[str] | frozenset[str] | None = None,
) -> tuple[list[Reference], list[Marker]]:
    tb_region = identity.titleblock.region
    notes_region = _notes_region(runs, profile, tb_region, page_width, page_height)
    references: list[Reference] = []
    markers: list[Marker] = []
    used_marker_addr: set[tuple[int, int, int]] = set()
    known = {
        norm_identifier(value)
        for value in (known_identifiers or ())
        if norm_identifier(value)
    }

    for run in runs:
        for candidate in find_identifier_candidates(profile, run.text):
            start, end = candidate.start, candidate.end
            value = candidate.value
            if in_concrete_grade(run.text, start, end):
                # ``C30/37-25-XC3`` is a concrete specification, not a sheet
                # reference; the exposure-class suffix is identifier-shaped.
                continue
            # EV-11A: a date/time stamp or a series mention is not a single
            # drawing reference, regardless of which identifier grammar matched
            # it.
            if _is_date_or_time_token(value) or _is_series_reference(
                run.text, start, end
            ):
                continue
            spans = run.spans_for_range(start, end)
            if not spans:
                continue
            bbox = _union([(s.x0, s.y0, s.x1, s.y1) for s in spans])
            cx = (bbox[0] + bbox[2]) / 2.0
            cy = (bbox[1] + bbox[3]) / 2.0

            # EV-9A: a token printed directly after an explicit non-drawing
            # field label (review ID, submittal/permit/contract/job number,
            # phone, fax, kt., VAT, address) is not a drawing reference. The
            # label may be the prefix of this run or an adjacent run on the
            # same baseline. Separately, a drawing cue *after* this token whose
            # target slot is an explicit blank (``ON DWG --``) has no target,
            # so this token cannot be that target either.
            if _ends_with_non_drawing_label(run.text[:start]):
                continue
            if _non_drawing_field_label_before(bbox, runs):
                continue
            # EV-9A-F: the trailing-cue guard applies only when the token has no
            # drawing cue of its own before it. A token that already follows a
            # cue (``sjá teikningu A-101 og teikningu``) is a real target even
            # when a later cue in the run has no printed target.
            preceded_by_cue = _drawing_cue_before_in_sentence(run.text, start)
            cue_before_anywhere = _drawing_cue_before(run.text, start)
            if (
                not preceded_by_cue
                and _trailing_cue_has_placeholder_target(run.text, end)
            ):
                continue

            is_self = norm_identifier(value) == identity.normalized_identifier and identity.normalized_identifier != ""
            marker_index: int | None = None
            origin = str(getattr(run, "evidence_origin", "native") or "native")
            method = (
                "run_regex_ocr"
                if origin == "ocr"
                else ("run_regex_fused" if origin == "fused" else "run_regex")
            )

            if in_bbox(cx, cy, tb_region):
                ref_type = REF_TITLE_BLOCK
                confidence = 1.0
            elif _standalone(run, start, end):
                marker_run = _find_marker_above(
                    bbox, run.size, runs, profile, used_marker_addr, page_width, page_height
                )
                if marker_run is not None:
                    ref_type = REF_CALLOUT
                    confidence = 0.85
                    kind = _nearby_glyph_kind(bbox, runs, profile) or MARKER_UNKNOWN
                    marker = Marker(
                        marker_kind=kind,
                        marker_label=marker_run.text.strip(),
                        raw_text=marker_run.text.strip(),
                        x0=marker_run.x0,
                        y0=marker_run.y0,
                        x1=marker_run.x1,
                        y1=marker_run.y1,
                        method="callout_marker_above",
                        confidence=0.8,
                        anchors=[Anchor("marker", s) for s in marker_run.members],
                        source_reference=True,
                    )
                    markers.append(marker)
                    marker_index = len(markers) - 1
                    for s in marker_run.members:
                        used_marker_addr.add(s.address)
                elif notes_region is not None and in_bbox(cx, cy, notes_region):
                    ref_type = REF_NOTE
                    confidence = 0.65
                else:
                    ref_type = REF_BODY
                    confidence = 0.5
            else:
                ref_type = REF_NOTE
                confidence = 0.7

            # Short identifiers need positive context. A title-block occurrence
            # is contextual by construction; a callout marker is positive
            # geometry; body/note text needs a collection match or a drawing
            # reference cue. Shape alone is never enough.
            if candidate.short and ref_type != REF_TITLE_BLOCK:
                collection_support = bool(
                    collection_hints and collection_hints.supports(value)
                ) or (candidate.normalized in known)
                # EV-9A-F: a cue printed *after* the token is the cue of the
                # token that follows it (``ON DWG E-101``), not of this token.
                # It must not admit ``E-1`` merely because its own cue is
                # missing.
                if not (
                    collection_support
                    or cue_before_anywhere
                    or ref_type == REF_CALLOUT
                ):
                    continue

            anchors = [Anchor("target", s) for s in spans]
            references.append(
                Reference(
                    reference_type=ref_type,
                    raw_identifier=value,
                    normalized_identifier=norm_identifier(value),
                    x0=bbox[0],
                    y0=bbox[1],
                    x1=bbox[2],
                    y1=bbox[3],
                    context_text=run.text.strip()[:200],
                    method=method,
                    confidence=confidence,
                    is_self_reference=is_self,
                    marker_index=marker_index,
                    anchors=anchors,
                    evidence_origin=getattr(run, "evidence_origin", "native"),
                    ocr_confidence=getattr(run, "ocr_confidence", None),
                )
            )

    # Local section/detail markers (views located on the current drawing) that
    # have no cross-sheet drawing-number target. Only produced when a
    # section/detail glyph gives positive evidence.
    for glyph_run in runs:
        kind = _glyph_kind(glyph_run.text, profile)
        if not kind:
            continue
        if _in_border(glyph_run, page_width, page_height, profile.border_margin_pt):
            continue
        best: tuple[float, TextRun] | None = None
        for run in runs:
            if run.members and run.members[0].address in used_marker_addr:
                continue
            if _in_border(run, page_width, page_height, profile.border_margin_pt):
                continue
            if run.size is None or glyph_run.size is None:
                continue
            if abs(run.size - glyph_run.size) > 3.0:
                continue
            text = run.text.strip()
            if not text or not profile.marker_re.match(text):
                continue
            if _glyph_kind(text, profile):
                continue
            same_band = abs(run.cy - glyph_run.cy) <= profile.baseline_tol_pt + 3.0
            if same_band:
                # The identifier sits immediately to the left of the glyph.
                gap = glyph_run.x0 - run.x1
                if gap < -5.0 or gap > 60.0:
                    continue
                score = gap
            else:
                dy = run.y0 - glyph_run.y1
                if not (-2.0 <= dy <= 25.0):
                    continue
                if run.x1 < glyph_run.x0 - 20.0 or run.x0 > glyph_run.x1 + 20.0:
                    continue
                score = 100.0 + dy
            if best is None or score < best[0]:
                best = (score, run)
        if best is None:
            continue
        marker_run = best[1]
        markers.append(
            Marker(
                marker_kind=kind,
                marker_label=marker_run.text.strip(),
                raw_text=marker_run.text.strip(),
                x0=marker_run.x0,
                y0=marker_run.y0,
                x1=marker_run.x1,
                y1=marker_run.y1,
                method="local_glyph_marker",
                confidence=0.6,
                anchors=[Anchor("marker", s) for s in marker_run.members]
                + [Anchor("glyph", s) for s in glyph_run.members],
                source_reference=False,
            )
        )
        for s in marker_run.members:
            used_marker_addr.add(s.address)

    references.extend(
        _extract_body_references(runs, identity, tb_region, notes_region, references)
    )
    return references, markers
