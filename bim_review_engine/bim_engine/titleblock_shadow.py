"""Inert shadow title-block reader (EV-9C).

Read-side only. This module reconstructs a title block from the *persisted*
native text spans of a page (the same rows the ordinary pipeline stores) and
reads four fields — sheet number, drawing title, revision and project number —
with structure and vocabulary rules. It writes nothing, imports nothing from the
rule/bridge/scheduler/persistence layers, and is imported by no production
pipeline. It is a measurement shadow (compare ``dimension_chain_member.py``,
EV-3A) that a later, separately authorised sealed test may consider.

EV-9C-F added a ``composed`` mode: it keeps the unchanged engine's own persisted
value for each field unless a structural guard rejects it, then falls back to
the shadow reading. See ``docs/deepseek/phases/EV-9C-F_titleblock_shadow_fix.md``.

EV-9C-G adds a ``guard`` mode: it keeps the engine's value and the two guard
rules that did the work (a per-file number constant and a number that is the
page's project), but the two shadow fallbacks that produced the holdout's new
wrong values (sheet number, title) are cut. See
``docs/deepseek/phases/EV-9C-G_guard_reader.md``. EV-9C-G-F restores the
shadow-read sheet number as drawing evidence for the project gate (a guard may
never lose a project the engine had right) and makes ``GuardOptions()`` the
frozen default the DEV tool uses. See
``docs/deepseek/phases/EV-9C-G-F_guard_fix.md``.

Design rules (see ``docs/deepseek/phases/EV-9C_titleblock_shadow_reader.md``):

* Text is read in the **visual** (``/Rotate``-applied) frame. Persisted spans
  live in the unrotated CropBox frame; :class:`~bim_engine.extraction
  .PageCoordinateFrame` is the canonical mapping and is reused here.
* A title block is located by **label vocabulary and structure**, never by a
  single template and never by "the block is lower-right".
* Silence is cheap, a wrong value is expensive. Every ambiguous reading stays
  silent.
* A value that repeats on most pages of one file is a per-file constant (a job
  number or a second constant), never that page's sheet number.
* No family, firm, project, file or dev-page identifier is used as a literal.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Mapping, Sequence

from .extraction import PageCoordinateFrame, try_page_frame
from .profiles import (
    ExtractionProfile,
    find_identifier_candidates,
    get_profile,
    norm_identifier,
    norm_label,
    titleblock_label_lookup,
)
from .textgroups import (
    SpanRef,
    TextRun,
    group_text_runs,
    orientation_key,
    oriented_bounds,
)

TITLEBLOCK_SHADOW_VERSION = "1.2.2"

#: Minimum number of pages a value must repeat on before it may be treated as a
#: per-file constant, and the minimum share of the file's block-bearing pages.
#: Chosen from the dev pages (see the EV-9C report): a two-page genuine repeat
#: (the identical D-xx pair) and every file with fewer than three block pages
#: must stay unaffected, while job numbers repeat on essentially every page.
CONSTANT_MIN_PAGES = 3
CONSTANT_MIN_SHARE = 0.6

#: Slots are searched in this order; the first admitted value wins.
_SLOT_ORDER = ("right", "below", "above", "left")

#: Shape specificity, mirroring ``profiles._GRAMMAR_PRIORITY`` (the canonical
#: order used when two grammars match the same span). A test keeps the two
#: lists identical, so this module never drifts from the owner of the grammar.
GRAMMAR_ORDER = {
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

#: Grammars whose tokens are purely numeric. Without a drawing-number label a
#: numeric token in a title block is far more often a dimension, a date
#: fragment, a page count or a reference number than a sheet number, so it is
#: not admitted as a structural sheet-number candidate.
_NUMERIC_GRAMMARS = frozenset(
    {
        "numeric_composite",
        "numeric_dotted_pair",
        "numeric_pair",
        "numeric_single",
        "numeric_dotted",
    }
)

#: A sheet number shorter than this is a fragment, a suffix or a placeholder,
#: never a printed drawing number (the dev labels' shortest real number is 4
#: characters; a two- or three-character stamp is a piece of a split value).
MIN_NUMBER_CHARS = 4

#: Shapes that a title-block cell prints as a measurement compound. Even in a
#: drawing-number slot they are a dimension chain (`30+80+30`) rather than a
#: sheet number, so they are never admitted as `number`.
_DIMENSION_SHAPES = frozenset({"numeric_composite", "numeric_dotted"})

_TITLEBLOCK_KEYS = frozenset(
    {
        "drawing_number",
        "drawing_label",
        "drawing_title",
        "project_number",
        "issue",
        "scale",
        "date",
        "drawing_type",
        "discipline",
        "designer",
        "checked_by",
        "approved_by",
        "drawn_by",
        "status",
        "company",
        "project",
    }
)

_TOKEN_RE = re.compile(r"\S+")


_DIGIT_RUN_RE = re.compile(r"[0-9]{4,}")
_PAGE_COUNT_RE = re.compile(r"[0-9]{1,4}\s*(?:of|af|/)\s*[0-9]{1,4}", re.IGNORECASE)
_PAGE_COUNT_WORDS = (
    "sheet",
    "sheets",
    "blad",
    "blað",
    "blod",
    "blöð",
    "sida",
    "síða",
    "síður",
    "sidur",
    "page",
)
_SCALE_VALUE_RE = re.compile(r"^1\s*:\s*[0-9]{1,4}$")
_REVISION_VALUE_RE = re.compile(
    r"^(?:[A-Za-z]{1,3}|[0-9]{1,2}|[A-Za-z]{1,3}[- ]?[0-9]{1,2})$"
)
_DATE_LIKE_RE = re.compile(
    r"^(?:[0-9]{4}[-./][0-9]{1,2}[-./][0-9]{1,2}"
    r"|[0-9]{1,2}[-./][0-9]{1,2}[-./][0-9]{2,4}"
    r"|[0-9]{1,2}[.\-][0-9]{1,2}[.\-][0-9]{4})$"
)

#: Vocabulary that marks a firm name, an address, a contact line or a date
#: caption. A drawing title never needs these; excluding them keeps the project
#: caption, the firm name and the footer out of ``title``.
_NON_TITLE_WORDS = frozenset(
    {
        "hf",
        "ehf",
        "ohf",
        "sf",
        "slf",
        "ltd",
        "limited",
        "inc",
        "llc",
        "gmbh",
        "plc",
        "corp",
        "co",
        "oy",
        "ab",
        "as",
        "verkfraedistofa",
        "verkfraedistofan",
        "verkfraedistofur",
        "verkfraeding",
        "verkfraedistofu",
        "radgjof",
        "radgjafa",
        "radgjofin",
        "arkitekt",
        "arkitektar",
        "arkitektastofa",
        "engineering",
        "engineers",
        "consultants",
        "address",
        "street",
        "road",
        "gata",
        "gotu",
        "vegur",
        "braut",
        "postholf",
        "postbox",
        "tel",
        "simi",
        "sími",
        "phone",
        "fax",
        "email",
        "netfang",
        "www",
        "http",
        "kennitala",
        "kt",
        "dags",
        "dagsetning",
        "date",
    }
)


@dataclass(frozen=True)
class PageInput:
    """One page exactly as the reader needs it.

    ``width``/``height`` are the **unrotated CropBox** dimensions (the frame of
    the stored spans), not the display rectangle; ``rotation`` is the page
    ``/Rotate`` value. ``file_key`` groups pages that came from one PDF file for
    the per-file constant guard.

    ``engine_values`` carries the unchanged engine's own persisted reading of
    this page (``number``, ``title``, ``revision``, ``project``) and is used by
    :func:`read_document` in its ``composed`` mode only. It is empty in
    ``shadow`` mode; the reader itself never queries a database.
    """

    page_uid: str
    file_key: str
    width: float
    height: float
    rotation: int
    spans: tuple[SpanRef, ...]
    engine_values: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ShadowReading:
    """The shadow reader's per-page result. Empty string means *silent*."""

    number: str = ""
    title: str = ""
    revision: str = ""
    project: str = ""
    #: Class-only diagnostics (reason codes, never text) for measurement.
    trace: Mapping[str, str] = field(default_factory=dict)

    def to_row(self) -> dict[str, str]:
        """The four fields as a mapping for the predictions file."""
        return {
            "number": self.number,
            "title": self.title,
            "revision": self.revision,
            "project": self.project,
        }


@dataclass(frozen=True)
class GuardOptions:
    """Which structural elements the ``guard`` mode applies.

    The guard mode keeps the unchanged engine's value and applies the two rules
    that removed wrong sheet numbers on dev and on the holdout: a per-file
    number constant and a number that is the page's own project. Each element
    can be switched off so its effect is measured separately (EV-9C-G
    ablation). The default is the frozen artefact the DEV tool also uses —
    engine constants only (EV-9C-G-F): the other variants are reachable only by
    explicit options.

    1.2.2 (EV-9C-G-G) narrows the default so that it rejects a subset of what
    1.2.1 rejected: the project-role rule matches exact shapes only, the
    digit-containment constant rule is off, and a number that the page's own
    labelled sheet-number cell confirms is never rejected.
    """

    #: Include the shadow reader's own per-file constant set (the EV-9C-F rule)
    #: in the constant test. Off = engine numbers only (the default).
    shadow_constants: bool = False
    #: Treat a purely numeric engine number that contains a long numeric
    #: per-file constant as that constant (a job number with a suffix). Off by
    #: default since 1.2.2: it changed no measured row and could silence a
    #: legitimate ``job-sequence`` sheet number.
    digit_overlap: bool = False
    #: Reject an engine number that is the page's project number.
    project_role: bool = True
    #: Project-role match by exact shape only (the digits equal the project
    #: digits, or the project followed by stray single-digit tokens). ``False``
    #: restores the 1.2.1 digit-containment match (ablation only).
    project_role_exact: bool = True
    #: Keep an engine number that the page's own labelled sheet-number cell
    #: reads as the same value, even when it repeats through the file (a
    #: multi-page drawing legitimately prints one number on every page).
    label_agreement_keeps: bool = True


@dataclass
class _Row:
    """A reconstructed visual text row (a title-block cell or a line)."""

    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    orientation: int
    size: float | None
    runs: list[TextRun]

    @property
    def cx(self) -> float:
        """Horizontal centre in points."""
        return (self.x0 + self.x1) / 2.0

    @property
    def cy(self) -> float:
        """Vertical centre in points."""
        return (self.y0 + self.y1) / 2.0

    @property
    def height(self) -> float:
        """Row height in points (at least 1.0)."""
        return max(self.y1 - self.y0, 1.0)

    @property
    def width(self) -> float:
        """Row width in points (at least 1.0)."""
        return max(self.x1 - self.x0, 1.0)


@dataclass
class _LabelHit:
    """One label occurrence in a row, with its inline value (may be empty)."""

    row: _Row
    key: str
    value: str
    inline: bool
    label_text: str = ""

    def box(self) -> tuple[float, float, float, float]:
        """The label's own cell box, not the whole row's box.

        Several labels may share one visual row; a value slot is found relative
        to the label cell that owns it.
        """
        wanted = norm_label(self.label_text or "")
        if wanted:
            for run in self.row.runs:
                if wanted and wanted in norm_label(run.text):
                    return (run.x0, run.y0, run.x1, run.y1)
        return (self.row.x0, self.row.y0, self.row.x1, self.row.y1)


@dataclass
class _Candidate:
    """One admitted identifier value with the evidence that produced it."""

    normalized: str
    printed: str
    row: _Row
    grammar: str
    labelled: bool = False
    #: True when the candidate sits on, or in a slot next to, a recognised
    #: drawing-number label row.
    anchored: bool = False
    #: Class-only provenance for measurement (`inline`, `slot:right`, ...).
    source: str = "structural"

    @property
    def confidence(self) -> tuple:
        """Evidence tiers used to choose one sheet number (lower is stronger)."""
        return (
            0 if self.labelled else 1,
            0 if self.anchored else 1,
            GRAMMAR_ORDER.get(self.grammar, len(GRAMMAR_ORDER)),
        )

    @property
    def rank(self) -> tuple:
        """Confidence plus the normalised value, for deterministic sorting."""
        return self.confidence + (self.normalized,)


@dataclass
class _Block:
    """The selected title-block rectangle and the label keys it carries."""

    rect: tuple[float, float, float, float]
    keys: frozenset[str]


# ---------------------------------------------------------------------------
# Frame and row reconstruction
# ---------------------------------------------------------------------------


def _frame(page: PageInput) -> PageCoordinateFrame | None:
    """The visual-frame map, or ``None`` when the rotation is unsupported."""
    return try_page_frame(page.width, page.height, page.rotation)


def _visual_spans(page: PageInput, frame: PageCoordinateFrame) -> list[SpanRef]:
    """Return the page's spans expressed in the visual (rotated) frame."""
    out: list[SpanRef] = []
    for span in page.spans:
        box = frame.to_display_box((span.x0, span.y0, span.x1, span.y1))
        dx, dy = frame.to_display_direction(
            span.direction_x if span.direction_x is not None else 1.0,
            span.direction_y if span.direction_y is not None else 0.0,
        )
        out.append(
            SpanRef(
                block_no=span.block_no,
                line_no=span.line_no,
                span_no=span.span_no,
                text=span.text,
                x0=box[0],
                y0=box[1],
                x1=box[2],
                y1=box[3],
                font=span.font,
                size=span.size,
                direction_x=dx,
                direction_y=dy,
            )
        )
    return out


def _char_width(run: TextRun) -> float:
    """Approximate character width of a run in points (at least 0.5)."""
    length = max(len(run.text.strip()), 1)
    return max((run.x1 - run.x0) / length, 0.5)


def _row_size(runs: Sequence[TextRun]) -> float | None:
    """Median font size of a row, or ``None`` when no size was stored."""
    sizes = sorted(r.size for r in runs if r.size)
    if not sizes:
        return None
    return sizes[len(sizes) // 2]


def _bands(runs: Sequence[TextRun], orientation: int) -> list[list[TextRun]]:
    """Cluster same-orientation runs into visual rows by perpendicular overlap."""
    ordered = sorted(
        runs,
        key=lambda r: (
            oriented_bounds((r.x0, r.y0, r.x1, r.y1), orientation),
            r.members[0].address if r.members else (0, 0, 0),
        ),
    )
    bands: list[dict[str, object]] = []
    for run in ordered:
        _u0, _u1, d0, d1 = oriented_bounds(
            (run.x0, run.y0, run.x1, run.y1), orientation
        )
        placed = False
        for band in bands:
            b0 = float(band["d0"])
            b1 = float(band["d1"])
            overlap = min(b1, d1) - max(b0, d0)
            smaller = min(b1 - b0, d1 - d0)
            if smaller > 0 and overlap >= 0.5 * smaller:
                band["runs"].append(run)  # type: ignore[union-attr]
                band["d0"] = min(b0, d0)
                band["d1"] = max(b1, d1)
                placed = True
                break
        if not placed:
            bands.append({"d0": d0, "d1": d1, "runs": [run]})
    return [band["runs"] for band in bands]  # type: ignore[list-item]


def _build_row(runs: list[TextRun], orientation: int) -> _Row:
    """Build one row from its runs; returns text, box, orientation and size."""
    ordered = sorted(
        runs,
        key=lambda r: (
            oriented_bounds((r.x0, r.y0, r.x1, r.y1), orientation),
            r.members[0].address if r.members else (0, 0, 0),
        ),
    )
    parts: list[str] = []
    prev_end: float | None = None
    prev_width = 5.0
    for run in ordered:
        u0, u1, _d0, _d1 = oriented_bounds(
            (run.x0, run.y0, run.x1, run.y1), orientation
        )
        if prev_end is not None:
            gap = u0 - prev_end
            limit = max(prev_width, _char_width(run))
            if gap > 0.45 * limit:
                parts.append(" ")
        parts.append(run.text)
        prev_end = u1
        prev_width = _char_width(run)
    return _Row(
        text="".join(parts).strip(),
        x0=min(r.x0 for r in ordered),
        y0=min(r.y0 for r in ordered),
        x1=max(r.x1 for r in ordered),
        y1=max(r.y1 for r in ordered),
        orientation=orientation,
        size=_row_size(ordered),
        runs=ordered,
    )


def build_rows(runs: Sequence[TextRun]) -> list[_Row]:
    """Deterministically reconstruct visual rows from text runs."""
    by_orientation: dict[int, list[TextRun]] = {}
    for run in runs:
        by_orientation.setdefault(
            orientation_key(run.direction_x, run.direction_y), []
        ).append(run)
    rows: list[_Row] = []
    for orientation in sorted(by_orientation):
        for band in _bands(by_orientation[orientation], orientation):
            rows.append(_build_row(band, orientation))
    rows.sort(key=lambda r: (round(r.cy, 1), round(r.cx, 1), r.text))
    return rows


# ---------------------------------------------------------------------------
# Labels and their values
# ---------------------------------------------------------------------------


def _lookup() -> dict[str, str]:
    """The generic title-block lookup: normalised label text -> field key.

    The `Útg.`/`Br.` short forms named in the phase were measured on dev with
    the final slot geometry: they add one correct revision but also one wrong
    value and one false positive. Net harmful, so the shadow keeps the shared
    lexicon unchanged. See the phase report for the counts.
    """
    return titleblock_label_lookup(None)


def _row_labels(row: _Row, lookup: Mapping[str, str]) -> list[tuple[str, str, str]]:
    """Split a row into `(key, inline value text, label text)` cells.

    A row may hold several label/value cells (a project-number label followed by
    its value, then a drawing-label cell, and so on). Each label consumes the
    tokens up to the next label; the remaining tokens are that label's inline
    value.
    """
    tokens = [(m.group(0), m.start(), m.end()) for m in _TOKEN_RE.finditer(row.text)]
    if not tokens:
        return []
    starts: list[tuple[int, int, str]] = []
    index = 0
    while index < len(tokens):
        best: tuple[int, str] | None = None
        for end in range(index + 1, min(index + 5, len(tokens)) + 1):
            key = lookup.get(norm_label(" ".join(t[0] for t in tokens[index:end])))
            if key:
                best = (end, key)
        if best is None:
            index += 1
            continue
        starts.append((index, best[0], best[1]))
        index = best[0]
    out: list[tuple[str, str, str]] = []
    for position, (first, last, key) in enumerate(starts):
        next_first = (
            starts[position + 1][0] if position + 1 < len(starts) else len(tokens)
        )
        if next_first > last:
            value = row.text[tokens[last][1] : tokens[next_first - 1][2]]
        else:
            value = ""
        label_text = row.text[tokens[first][1] : tokens[last - 1][2]]
        out.append((key, value.strip(" :;-"), label_text.strip(" :;-")))
    return out


def _is_page_count(row: _Row) -> bool:
    """True when the row reads as an ``N OF M SHEETS`` page count."""
    lowered = row.text.lower()
    if any(word in lowered for word in _PAGE_COUNT_WORDS) and _PAGE_COUNT_RE.search(
        row.text
    ):
        return True
    return False


def _admitted_values(
    value: str, profile: ExtractionProfile, *, field_grammars: bool
) -> list[tuple[str, str]]:
    """Identifier-shaped `(value, grammar)` pairs in a cell, longest first."""
    if not value:
        return []
    candidates = find_identifier_candidates(
        profile, value, include_field_grammars=field_grammars
    )
    return [(candidate.value, candidate.grammar) for candidate in candidates]


def _project_like(value: str) -> bool:
    """A printed job number: 3-20 digits with at most dot/dash separators."""
    text = (value or "").strip()
    if not (3 <= len(text) <= 20):
        return False
    if sum(ch.isdigit() for ch in text) < 3:
        return False
    return text.isdigit()


def _project_number(value: str, profile: ExtractionProfile) -> str:
    """A project/job number: one token, digits, no prose, no date, no scale."""
    text = " ".join((value or "").split())
    if not text or len(text) > 32:
        return ""
    if _DATE_LIKE_RE.match(text) or _SCALE_VALUE_RE.match(text):
        return ""
    candidates = _admitted_values(text, profile, field_grammars=True)
    for candidate, _grammar in candidates:
        if " " not in candidate.strip():
            return candidate.strip()
    token = text.split()[0] if text.split() else ""
    if (
        token
        and len(token) <= 20
        and sum(ch.isdigit() for ch in token) >= 1
        and not _DATE_LIKE_RE.match(token)
    ):
        return token
    return ""


def _row_has_prose(row: _Row) -> bool:
    """True when a row holds enough letters to be prose, not a code."""
    text = row.text.strip()
    if len(text) < 3:
        return False
    letters = sum(ch.isalpha() for ch in text)
    return letters >= max(3, len(text) // 4)


def _row_is_numeric_only(row: _Row) -> bool:
    """True when the row contains no letters at all."""
    return not any(ch.isalpha() for ch in row.text)


def _is_multicolumn_row(row: _Row) -> bool:
    """True when a row joins cells that sit in different columns.

    A visual band can merge a table row's cells: a caption cell on the left and
    a value cell on the right end up in one reconstructed row. Such a string is
    not a printed line and must never become a title (it can splice two
    unrelated cells into one phrase). Runs that are separated along the reading
    direction by more than 1.5 character widths are treated as different cells.
    """
    if len(row.runs) < 2:
        return False
    for left, right in zip(row.runs, row.runs[1:]):
        lu0, lu1, ld0, ld1 = oriented_bounds(
            (left.x0, left.y0, left.x1, left.y1), row.orientation
        )
        ru0, _ru1, rd0, rd1 = oriented_bounds(
            (right.x0, right.y0, right.x1, right.y1), row.orientation
        )
        overlap = min(ld1, rd1) - max(ld0, rd0)
        if overlap <= 0:
            continue
        gap = ru0 - lu1
        if gap > 1.5 * max(_char_width(left), _char_width(right)):
            return True
    return False


def _oriented(row: _Row) -> tuple[float, float, float, float]:
    """The row box in its own reading orientation: ``(u0, u1, d0, d1)``."""
    return oriented_bounds((row.x0, row.y0, row.x1, row.y1), row.orientation)


def _slot_value(
    label_box: tuple[float, float, float, float],
    orientation: int,
    rows: Sequence[_Row],
    label_hits: Mapping[int, bool],
    *,
    slot: str,
) -> _Row | None:
    """Return the row occupying ``slot`` next to ``label``, if any."""
    lu0, lu1, ld0, ld1 = oriented_bounds(label_box, orientation)
    label_height = max(ld1 - ld0, 1.0)
    dx_limit = max(150.0, 4.0 * label_height)
    dy_limit = max(80.0, 3.5 * label_height)
    best: tuple[float, _Row] | None = None
    for index, row in enumerate(rows):
        if row.orientation != orientation:
            continue
        if (
            abs(row.x0 - label_box[0]) < 0.01
            and abs(row.y0 - label_box[1]) < 0.01
            and abs(row.x1 - label_box[2]) < 0.01
            and abs(row.y1 - label_box[3]) < 0.01
        ):
            continue
        if label_hits.get(index):
            # Another label is never a value.
            continue
        u0, u1, d0, d1 = _oriented(row)
        overlap_d = min(ld1, d1) - max(ld0, d0)
        overlap_u = min(lu1, u1) - max(lu0, u0)
        height = min(ld1 - ld0, d1 - d0)
        width = min(lu1 - lu0, u1 - u0)
        if slot == "right":
            gap = u0 - lu1
            if gap < -1.0 or gap > dx_limit:
                continue
            if height <= 0 or overlap_d < -1.0:
                continue
            score = gap
        elif slot == "left":
            gap = lu0 - u1
            if gap < -1.0 or gap > dx_limit:
                continue
            if height <= 0 or overlap_d < -1.0:
                continue
            score = gap
        elif slot == "below":
            gap = d0 - ld1
            if gap < -1.0 or gap > dy_limit:
                continue
            if width <= 0 or overlap_u < -1.0:
                continue
            score = gap
        else:  # above
            gap = ld0 - d1
            if gap < -1.0 or gap > dy_limit:
                continue
            if width <= 0 or overlap_u < -1.0:
                continue
            score = gap
        if best is None or score < best[0]:
            best = (score, row)
    return best[1] if best is not None else None


def _label_value(
    hit: _LabelHit,
    rows: Sequence[_Row],
    label_hits: Mapping[int, bool],
    *,
    prefer: Sequence[str] = _SLOT_ORDER,
) -> tuple[_Row, str] | None:
    """The slot row and slot name holding the value, or ``None`` if no slot.

    An inline value never needs a slot, so ``None`` is also returned for it.
    """
    if hit.inline:
        return None
    # Search from the label's own cell: a visual band can be much wider than
    # its label, and a value printed below a neighbouring field would otherwise
    # be mistaken for this label's value.
    label_box = hit.box()
    for slot in prefer:
        found = _slot_value(
            label_box, hit.row.orientation, rows, label_hits, slot=slot
        )
        if found is not None:
            return found, slot
    return None


def _nearest_run(
    label_box: tuple[float, float, float, float],
    orientation: int,
    row: _Row,
    slot: str,
) -> TextRun | None:
    """The run of `row` that occupies `slot` next to `label`.

    A slot row may be a wide table row: the value is the cell nearest the label
    along the reading direction (right/left) or the cell in the label's column
    (below/above), never the whole row.
    """
    lu0, lu1, ld0, ld1 = oriented_bounds(label_box, orientation)
    best: tuple[tuple[float, float], TextRun] | None = None
    for run in row.runs:
        u0, u1, d0, d1 = oriented_bounds(
            (run.x0, run.y0, run.x1, run.y1), row.orientation
        )
        overlap_u = min(lu1, u1) - max(lu0, u0)
        if slot == "right":
            gap = u0 - lu1
            if gap < -1.0:
                continue
            key = (gap, 0.0)
        elif slot == "left":
            gap = lu0 - u1
            if gap < -1.0:
                continue
            key = (gap, 0.0)
        elif slot == "below":
            gap = d0 - ld1
            if gap < -1.0:
                continue
            # The value cell is printed in the label's column; a table row may
            # hold several cells, so the nearest column wins and overlap only
            # breaks a tie.
            key = (abs((u0 + u1) / 2.0 - (lu0 + lu1) / 2.0), -overlap_u)
        else:
            gap = ld0 - d1
            if gap < -1.0:
                continue
            key = (abs((u0 + u1) / 2.0 - (lu0 + lu1) / 2.0), -overlap_u)
        if best is None or key < best[0]:
            best = (key, run)
    return best[1] if best is not None else None


# ---------------------------------------------------------------------------
# Title-block discovery
# ---------------------------------------------------------------------------


class _UnionFind:
    """Minimal union-find used to cluster label rows."""

    def __init__(self, size: int) -> None:
        """Create ``size`` disjoint singleton sets."""
        self.parent = list(range(size))

    def find(self, item: int) -> int:
        """The representative of ``item``'s set."""
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, left: int, right: int) -> None:
        """Merge the two sets; deterministic (the smaller root wins)."""
        a, b = self.find(left), self.find(right)
        if a != b:
            self.parent[max(a, b)] = min(a, b)


def _display_size(page: PageInput) -> tuple[float, float]:
    """The visual (rotation-applied) page size as ``(width, height)``."""
    if page.rotation in (90, 270):
        return (max(page.width, page.height), min(page.width, page.height))
    return (page.width, page.height)


def _block(rows: Sequence[_Row], page: PageInput) -> _Block | None:
    """Return the title-block rectangle in the visual frame, or ``None``.

    Candidate regions come only from recognised label rows, clustered by
    proximity. A cluster is a title block when it carries at least two distinct
    label keys, or one strong key backed by an admitted identifier. The region
    is the union of the cluster's rows plus a small margin, so a right-hand
    strip, a bottom band and a stacked table are all admissible and no corner is
    assumed.
    """
    lookup = _lookup()
    hits = [(index, row) for index, row in enumerate(rows) if _row_labels(row, lookup)]
    if not hits:
        return None
    width, height = _display_size(page)
    dx = 0.18 * width
    dy = 0.18 * height
    uf = _UnionFind(len(hits))
    for left in range(len(hits)):
        for right in range(left + 1, len(hits)):
            a = hits[left][1]
            b = hits[right][1]
            if abs(a.cx - b.cx) <= dx and abs(a.cy - b.cy) <= dy:
                uf.union(left, right)
    clusters: dict[int, list[tuple[int, _Row]]] = {}
    for position, (index, row) in enumerate(hits):
        clusters.setdefault(uf.find(position), []).append((index, row))
    profile = get_profile(None)
    best: tuple[float, list[tuple[int, _Row]], frozenset[str]] | None = None
    for root in sorted(clusters):
        members = clusters[root]
        keys: set[str] = set()
        for index, row in members:
            for key, _value, _label_text in _row_labels(row, lookup):
                if key in _TITLEBLOCK_KEYS:
                    keys.add(key)
        strong = keys & {"drawing_number", "project_number", "drawing_title", "issue"}
        if len(keys) < 2 and not strong:
            continue
        if len(keys) < 2:
            # One strong key alone is a heading until the block also holds an
            # admitted identifier.
            has_identifier = any(
                _admitted_values(row.text, profile, field_grammars=True)
                for _index, row in members
            )
            if not has_identifier:
                continue
        x0 = min(row.x0 for _i, row in members)
        y0 = min(row.y0 for _i, row in members)
        x1 = max(row.x1 for _i, row in members)
        y1 = max(row.y1 for _i, row in members)
        score = 2.0 * len(keys) + (1.5 if strong else 0.0)
        score += 1.0 * (x1 / width) + 1.0 * (y1 / height)
        if best is None or score > best[0]:
            best = (score, members, frozenset(keys))
    if best is None:
        return None
    members = best[1]
    margin = 0.035 * min(width, height)
    return _Block(
        rect=(
            max(0.0, min(row.x0 for _i, row in members) - margin),
            max(0.0, min(row.y0 for _i, row in members) - margin),
            min(width, max(row.x1 for _i, row in members) + margin),
            min(height, max(row.y1 for _i, row in members) + margin),
        ),
        keys=best[2],
    )


def _expand_block(
    rows: Sequence[_Row],
    rect: tuple[float, float, float, float],
    page: PageInput,
) -> tuple[float, float, float, float]:
    """Grow the block through vertically contiguous, column-aligned rows.

    A title block is a stack of cells; the stack above or below the label row
    belongs to the same block. Growth stops at a gap larger than 0.8 row heights
    and when the block would exceed 35 % of the page.
    """
    width, height = _display_size(page)
    limit = 0.20 * width * height
    current = rect
    for _ in range(40):
        changed = False
        cx0, cy0, cx1, cy1 = current
        for row in rows:
            if (
                row.cx >= cx0 and row.cx <= cx1 and row.cy >= cy0 and row.cy <= cy1
            ):
                continue
            overlap = min(cx1, row.x1) - max(cx0, row.x0)
            if overlap < 0.6 * min(cx1 - cx0, row.width):
                continue
            gap = max(row.y0 - cy1, cy0 - row.y1)
            if gap > 0.8 * row.height:
                continue
            candidate = (
                min(cx0, row.x0),
                min(cy0, row.y0),
                max(cx1, row.x1),
                max(cy1, row.y1),
            )
            if (candidate[2] - candidate[0]) * (candidate[3] - candidate[1]) > limit:
                continue
            current = candidate
            changed = True
        if not changed:
            break
    return current


def _inside(row: _Row, rect: tuple[float, float, float, float]) -> bool:
    """True when the row's centre lies inside the rectangle."""
    return (
        row.cx >= rect[0]
        and row.cx <= rect[2]
        and row.cy >= rect[1]
        and row.cy <= rect[3]
    )


# ---------------------------------------------------------------------------
# Per-page analysis
# ---------------------------------------------------------------------------


@dataclass
class _PageAnalysis:
    """Everything one page contributes before the file-level guard runs."""

    page_uid: str
    file_key: str
    number_value: str = ""
    number_row: _Row | None = None
    project: str = ""
    title: str = ""
    revision: str = ""
    #: Every admitted identifier value on the page (normalized -> candidate).
    candidates: dict[str, _Candidate] = field(default_factory=dict)
    #: Numeric-only values in the block. They never become `number`; they
    #: feed the file constant guard and may become `project`.
    numeric: dict[str, str] = field(default_factory=dict)
    #: Prose rows that could be the drawing title (normalized -> (text, row)).
    prose: dict[str, tuple[str, _Row]] = field(default_factory=dict)
    #: Distinct recognised label keys found in the selected block.
    block_keys: frozenset[str] = frozenset()
    #: True when the block prints a project-number label (value may be unread).
    has_project_label: bool = False
    #: True when the block prints a drawing-number / drawing-label cell.
    has_number_label: bool = False
    #: True when that cell was located but held no admitted identifier.
    number_label_unread: bool = False
    trace: dict[str, str] = field(default_factory=dict)


def _analyse(page: PageInput) -> _PageAnalysis:
    """Analyse one page and return its labels, candidates, prose and traces.

    A page that cannot be read (unknown rotation, no native text, no title
    block) returns an analysis whose trace names the refusal and no values.
    """
    analysis = _PageAnalysis(page_uid=page.page_uid, file_key=page.file_key)
    frame = _frame(page)
    if frame is None:
        analysis.trace = {"page": "frame_unknown"}
        return analysis
    visual = _visual_spans(page, frame)
    if not visual:
        analysis.trace = {"page": "no_native_text"}
        return analysis
    profile = get_profile(None)
    runs = group_text_runs(visual, profile)
    rows = build_rows(runs)
    block = _block(rows, page)
    if block is None:
        analysis.trace = {"page": "no_titleblock"}
        return analysis
    rect = _expand_block(rows, block.rect, page)
    lookup = _lookup()

    labels: list[_LabelHit] = []
    for row in rows:
        if not _inside(row, rect) or _is_page_count(row):
            continue
        for key, value, label_text in _row_labels(row, lookup):
            labels.append(
                _LabelHit(
                    row=row,
                    key=key,
                    value=value,
                    inline=bool(value),
                    label_text=label_text,
                )
            )
    label_hits = {index: bool(_row_labels(row, lookup)) for index, row in enumerate(rows)}

    def value_slot(
        hit: _LabelHit, prefer: Sequence[str] = _SLOT_ORDER
    ) -> tuple[_Row, str] | None:
        """The ``(row, slot)`` holding this label's value, or ``None``."""
        return _label_value(hit, rows, label_hits, prefer=prefer)

    def slot_text(
        hit: _LabelHit, *, cell: bool
    ) -> tuple[str, _Row | None]:
        """The value text in the label's slot, and the row it sits in.

        `cell` selects the single cell nearest the label (used for project and
        revision, where a neighbouring cell in the same table row is a different
        field). The sheet-number slot keeps the whole row: a number is commonly
        printed together with a suffix in the same cell.
        """
        found = value_slot(hit)
        if found is None:
            return "", None
        row, slot = found
        if not cell:
            if _is_multicolumn_row(row):
                # A table row with several cells is not one value: the cell
                # nearest the label is the value, never the whole band.
                run = _nearest_run(hit.box(), hit.row.orientation, row, slot)
                if run is not None:
                    return " ".join(run.text.split()), row
            return row.text, row
        run = _nearest_run(hit.box(), hit.row.orientation, row, slot)
        if run is not None:
            text = " ".join(run.text.split())
            if _admitted_values(text, profile, field_grammars=True):
                return text, row
        if len(row.text.split()) <= 6:
            return row.text, row
        return "", row

    # -- project -----------------------------------------------------------
    project_values: list[str] = []
    for hit in labels:
        if hit.key != "project_number":
            continue
        if hit.inline:
            text = hit.value
        else:
            text, _row = slot_text(hit, cell=True)
        project = _project_number(text, profile)
        if project:
            project_values.append(project)

    # -- number from a labelled slot ---------------------------------------
    labelled_other_values = {norm_identifier(value) for value in project_values}
    number_values: list[tuple[str, str, str, _Row, str]] = []
    for hit in labels:
        if hit.key not in {"drawing_number", "drawing_label"}:
            continue
        bare_label = hit.key == "drawing_label"
        source = "inline" if hit.inline else "slot"
        if hit.inline and any(ch.isdigit() for ch in hit.value):
            text = hit.value
            row = hit.row
            admitted = _admitted_values(text, profile, field_grammars=True)
            if not admitted:
                analysis.number_label_unread = True
            for value, grammar in admitted:
                if grammar == "numeric_composite":
                    continue
                if bare_label and grammar in _NUMERIC_GRAMMARS:
                    continue
                normalized = norm_identifier(value)
                if len(normalized) < MIN_NUMBER_CHARS:
                    continue
                number_values.append((normalized, value, grammar, row, source))
            continue
        # The label has no inline value (or only a caption): read its slots.
        # Every slot cell that holds an admitted identifier is evidence; the
        # label's value must be the same value in every slot. Two different
        # identifiers next to one label are an ambiguity, not a number.
        slot_box = hit.box()
        per_value: dict[str, tuple[str, str, _Row]] = {}
        any_text = False
        for slot in _SLOT_ORDER:
            found = _slot_value(
                slot_box, hit.row.orientation, rows, label_hits, slot=slot
            )
            if found is None:
                continue
            found_row = found
            cells = (
                [" ".join(run.text.split()) for run in found_row.runs]
                if _is_multicolumn_row(found_row)
                else [found_row.text]
            )
            for text in cells:
                if text.strip():
                    any_text = True
                for value, grammar in _admitted_values(
                    text, profile, field_grammars=True
                ):
                    if grammar == "numeric_composite":
                        continue
                    if bare_label and grammar in _NUMERIC_GRAMMARS:
                        continue
                    normalized = norm_identifier(value)
                    if len(normalized) < MIN_NUMBER_CHARS:
                        continue
                    if normalized in labelled_other_values:
                        # A cell that is another labelled field's value is not
                        # this label's value.
                        continue
                    per_value.setdefault(
                        normalized,
                        (value, grammar, found_row),
                    )
        if not per_value:
            if any_text:
                # The declared number cell exists but holds no admitted
                # identifier (a date-shaped stamp, a placeholder, a caption).
                # Structural tokens elsewhere are not a substitute for it.
                analysis.number_label_unread = True
            continue
        if len(per_value) > 1:
            analysis.number_label_unread = True
            continue
        for normalized, (value, grammar, found_row) in per_value.items():
            number_values.append((normalized, value, grammar, found_row, source))
    labelled_numbers: list[tuple[str, str, str, _Row, str]] = []
    seen: set[str] = set()
    for normalized, printed, grammar, row, source in number_values:
        if normalized and normalized not in seen:
            seen.add(normalized)
            labelled_numbers.append((normalized, printed, grammar, row, source))

    # -- revision ----------------------------------------------------------
    revision_values: list[str] = []
    for hit in labels:
        if hit.key not in {"issue", "revision"}:
            continue
        if hit.inline:
            text = hit.value
        else:
            found = value_slot(hit)
            row = found[0] if found is not None else None
            text = (
                _aligned_token(hit.box(), hit.row.orientation, row)
                if row is not None
                else ""
            )
        candidate = " ".join(text.split())
        if not candidate or not _revision_shape(candidate):
            analysis.trace.setdefault("revision", "rejected_shape")
            continue
        revision_values.append(candidate)

    # The generic lexicon maps `Heiti` to the drawing title, but the same
    # word labels the project name in several layouts and a stray label in a
    # legend row is not the title. On the dev pages every labelled title read
    # was wrong, so a title comes only from the structural prose rule below.
    title_values: list[str] = []

    # -- structural candidates --------------------------------------------
    # A drawing-number label is often absent, so the structural scan offers the
    # full grammar (the grammar itself refuses dates, scales, UUIDs and concrete
    # grades). Purely numeric grammars are not admitted without a label: in a
    # title block a numeric token is far more often a dimension, a date
    # fragment, a page count or a reference number than a sheet number.
    anchor_rows = {
        id(hit.row)
        for hit in labels
        if hit.key in {"drawing_number", "drawing_label"}
    }
    anchor_slots: set[int] = set()
    for hit in labels:
        if hit.key not in {"drawing_number", "drawing_label"}:
            continue
        for slot in _SLOT_ORDER:
            found = _slot_value(
                (hit.row.x0, hit.row.y0, hit.row.x1, hit.row.y1),
                hit.row.orientation,
                rows,
                label_hits,
                slot=slot,
            )
            if found is not None:
                anchor_slots.add(id(found))
    labelled_values = {item[0] for item in labelled_numbers}
    labelled_values |= {norm_identifier(value) for value in project_values}
    labelled_values |= {norm_identifier(value) for value in revision_values}
    for value in title_values:
        labelled_values.add(norm_identifier(value))
    candidates: list[_Candidate] = [
        _Candidate(
            normalized=n,
            printed=p,
            row=r,
            grammar=g,
            labelled=True,
            anchored=id(r) in anchor_rows or id(r) in anchor_slots,
            source=src,
        )
        for n, p, g, r, src in labelled_numbers
    ]
    for row in rows:
        if not _inside(row, rect) or _is_page_count(row):
            continue
        wide = len(row.text.split()) > 6
        # A row is scanned whole only when it is short; a wide table row is
        # scanned cell by cell (each reconstructed run is one cell fragment).
        sources = [row.text] if not wide else []
        sources.extend(run.text for run in row.runs)
        for source in sources:
            for value, grammar in _admitted_values(
                source, profile, field_grammars=True
            ):
                if grammar in _NUMERIC_GRAMMARS:
                    analysis.numeric.setdefault(norm_identifier(value), value)
                    continue
                normalized = norm_identifier(value)
                if normalized in labelled_values:
                    continue
                if any(existing.normalized == normalized for existing in candidates):
                    continue
                candidates.append(
                    _Candidate(
                        normalized=normalized,
                        printed=value,
                        row=row,
                        grammar=grammar,
                        labelled=False,
                        anchored=id(row) in anchor_rows or id(row) in anchor_slots,
                    )
                )
        if (
            _inside(row, block.rect)
            and _row_has_prose(row)
            and not _row_is_numeric_only(row)
        ):
            if len(row.text.split()) < 2 or any(ch.isdigit() for ch in row.text):
                # A one-word cell is a heading or a name; a cell with digits is
                # a date, a number caption or a registration line.
                continue
            if _is_multicolumn_row(row):
                # A band that merges two columns is a table row, not a line.
                continue
            width, _height = _display_size(page)
            number_cells = [
                hit.box()
                for hit in labels
                if hit.key in {"drawing_number", "drawing_label"}
            ]
            if number_cells:
                band_x0 = min(box[0] for box in number_cells)
                band_x1 = max(box[2] for box in number_cells)
            else:
                band_x0 = min(hit.box()[0] for hit in labels)
                band_x1 = max(hit.box()[2] for hit in labels)
            label_x0 = band_x0 - 0.1 * width
            label_x1 = band_x1 + 0.1 * width
            if not (label_x0 <= row.cx <= label_x1):
                # A title is printed in the block's own label column, not in a
                # legend or notes area far to the side.
                continue
            cleaned = _clean_title(row.text)
            if cleaned and not _row_labels(row, lookup):
                analysis.prose.setdefault(norm_label(cleaned), (cleaned, row))

    for candidate in candidates:
        analysis.candidates.setdefault(candidate.normalized, candidate)

    # A labelled number is authoritative when exactly one value is printed.
    if len(labelled_numbers) == 1:
        analysis.number_value = labelled_numbers[0][1]
        analysis.number_row = labelled_numbers[0][3]
        analysis.trace["number"] = "labelled"
    elif len(labelled_numbers) > 1:
        analysis.trace["number"] = "ambiguous_label_value"

    analysis.has_project_label = "project_number" in block.keys
    analysis.has_number_label = bool(
        block.keys & {"drawing_number", "drawing_label"}
    )
    analysis.project = project_values[0] if project_values else ""
    if project_values:
        analysis.trace["project"] = "labelled"
    analysis.title = title_values[0] if title_values else ""
    if title_values:
        analysis.trace["title"] = "labelled"
    analysis.revision = revision_values[0] if revision_values else ""
    if revision_values:
        analysis.trace["revision"] = "labelled"
    analysis.block_keys = block.keys
    return analysis


def _revision_shape(text: str) -> bool:
    """A revision cell holds a short code, never a date, dash or sentence."""
    if not text or len(text) > 6:
        return False
    if _DIGIT_RUN_RE.search(text):
        return False
    return bool(_REVISION_VALUE_RE.match(text))


def _aligned_token(
    label_box: tuple[float, float, float, float], orientation: int, row: _Row
) -> str:
    """The token of `row` that sits in `label`'s column and is a revision.

    A revision table prints the value in the same column as its `UTG`/`REV`
    label but in another row; the row may also carry a date and a change note,
    so the whole row is never the value.
    """
    lu0, lu1, _ld0, _ld1 = oriented_bounds(label_box, orientation)
    best: tuple[float, str] | None = None
    for run in row.runs:
        text = " ".join(run.text.split())
        if not _revision_shape(text):
            continue
        ru0, ru1, _rd0, _rd1 = oriented_bounds(
            (run.x0, run.y0, run.x1, run.y1), orientation
        )
        overlap = min(ru1, lu1) - max(ru0, lu0)
        if overlap <= 0.0:
            continue
        if best is None or overlap > best[0]:
            best = (overlap, text)
    if best is None:
        return ""
    return best[1]


def _clean_title(text: str) -> str:
    """Normalise a candidate drawing-title line, or return ``""``.

    A title longer than the evidence supports is worse than silence, so the
    function refuses anything that reads as an address, a firm, a date, a scale
    or a sheet count.
    """
    cleaned = " ".join((text or "").split())
    if len(cleaned) < 3 or len(cleaned) > 160:
        return ""
    words = cleaned.split()
    if len(words) > 14:
        return ""
    lowered = [w.strip(".,:;()[]").lower() for w in words]
    if any(word in _NON_TITLE_WORDS for word in lowered):
        return ""
    if _SCALE_VALUE_RE.match(cleaned) or _DATE_LIKE_RE.match(cleaned):
        return ""
    if _PAGE_COUNT_RE.search(cleaned) and any(
        word in cleaned.lower() for word in _PAGE_COUNT_WORDS
    ):
        return ""
    letters = sum(ch.isalpha() for ch in cleaned)
    if letters < max(3, len(cleaned) // 3):
        return ""
    return cleaned


# ---------------------------------------------------------------------------
# File-level constant guard and final assembly
# ---------------------------------------------------------------------------


def _file_constants(pages: Sequence[_PageAnalysis]) -> tuple[set[str], set[str]]:
    """Return ``(identifier constants, prose constants)`` for one file.

    A value is a per-file constant when it appears in the candidate set of at
    least ``CONSTANT_MIN_PAGES`` block-bearing pages and on at least
    ``CONSTANT_MIN_SHARE`` of them. Files with fewer than three block pages are
    never affected, so a genuine two-page repeat survives.
    """
    eligible = [
        page
        for page in pages
        if page.trace.get("page")
        not in {"frame_unknown", "no_native_text", "no_titleblock"}
    ]
    if len(eligible) < CONSTANT_MIN_PAGES:
        return set(), set()
    identifier_counts: dict[str, int] = {}
    prose_counts: dict[str, int] = {}
    for page in eligible:
        for value in page.candidates:
            identifier_counts[value] = identifier_counts.get(value, 0) + 1
        for value in page.numeric:
            identifier_counts[value] = identifier_counts.get(value, 0) + 1
        for value in page.prose:
            prose_counts[value] = prose_counts.get(value, 0) + 1
    minimum = max(
        CONSTANT_MIN_PAGES, int(CONSTANT_MIN_SHARE * len(eligible) + 0.999)
    )
    identifiers = {v for v, count in identifier_counts.items() if count >= minimum}
    prose = {v for v, count in prose_counts.items() if count >= minimum}
    return identifiers, prose


def _finalise(
    page: _PageAnalysis,
    identifier_constants: set[str],
    prose_constants: set[str],
    project_constants: Sequence[str],
    file_project: str = "",
) -> ShadowReading:
    """Apply the file-level guard and choose each field; returns the reading."""
    analysis = dict(page.trace)
    number = page.number_value
    project = page.project
    title = page.title
    revision = page.revision

    if number and norm_identifier(number) in identifier_constants:
        # A repeated per-file value is a job/second constant, not the sheet
        # number: demote it to ``project`` when that role is still empty.
        analysis["number"] = "constant_suppressed"
        if not project:
            project = number
            analysis["project"] = "constant"
        number = ""

    if not number and page.number_label_unread:
        analysis.setdefault("number", "label_slot_unread")
        remaining: list[_Candidate] = []
    elif not number:
        remaining = [
            candidate
            for normalized, candidate in page.candidates.items()
            if len(normalized) >= MIN_NUMBER_CHARS
            and normalized not in identifier_constants
            and not (project and normalized == norm_identifier(project))
        ]
        if len(remaining) == 1:
            number = remaining[0].printed
            analysis.setdefault("number", "unique_structural")
        elif len(remaining) > 1:
            ordered = sorted(remaining, key=lambda candidate: candidate.rank)
            if ordered[0].confidence < ordered[1].confidence:
                number = ordered[0].printed
                analysis.setdefault("number", "ranked_structural")
            else:
                analysis.setdefault(
                    "number", f"ambiguous_candidates:{len(remaining)}"
                )
        else:
            analysis.setdefault("number", "no_candidate")

    if not project and project_constants:
        numeric = [value for value in project_constants if _project_like(value)]
        if len(numeric) == 1:
            # The only repeated numeric value in the file is the job number.
            project = numeric[0]
            analysis.setdefault("project", "file_constant")
    if not project and file_project and page.has_project_label:
        # A page that prints the project-number label but whose value cell was
        # not readable borrows the value the same file prints beside that label
        # elsewhere. Without the label on this page the inference is refused.
        project = file_project
        analysis.setdefault("project", "file_project")


    if not title:
        candidates = [
            (printed, row)
            for normalized, (printed, row) in page.prose.items()
            if normalized not in prose_constants
        ]
        if len(candidates) == 1:
            title = candidates[0][0]
            analysis.setdefault("title", "unique_prose")
        elif len(candidates) > 1:
            # Prefer a title line that sits beside the sheet-number cell; the
            # drawing title is adjacent to the number in a stacked block.
            anchor = _number_anchor(page, number)
            if anchor is not None:
                near = [
                    text
                    for text, row in candidates
                    if _row_distance(row, anchor) <= 0.12 * max(anchor.width, 1.0)
                ]
                if len(near) == 1:
                    title = near[0]
                    analysis.setdefault("title", "adjacent_prose")
            if not title:
                analysis.setdefault("title", f"ambiguous_prose:{len(candidates)}")
        else:
            analysis.setdefault("title", "no_prose")

    if not revision:
        analysis.setdefault("revision", "no_revision")

    # A register, cover or specification page carries no drawing identity.
    # Without a sheet number, and without a drawing-number cell in the block,
    # no field is emitted: the page is not a drawing sheet.
    if not number:
        identity_keys = page.block_keys & {
            "drawing_number",
            "drawing_label",
        }
        if not identity_keys:
            if title or revision or project:
                analysis["title"] = "non_drawing_gate"
            title = ""
            revision = ""
            project = ""

    for field in ("number", "project", "title", "revision"):
        analysis.setdefault(field, "none")
    return ShadowReading(
        number=number or "",
        title=title or "",
        revision=revision or "",
        project=project or "",
        trace=analysis,
    )


def _row_distance(left: _Row, right: _Row) -> float:
    """Euclidean distance between two row centres, in points."""
    return ((left.cx - right.cx) ** 2 + (left.cy - right.cy) ** 2) ** 0.5


def _number_anchor(page: _PageAnalysis, number: str) -> _Row | None:
    """The row of the page's number cell, for adjacency decisions."""
    if page.number_row is not None:
        return page.number_row
    candidate = page.candidates.get(norm_identifier(number))
    if candidate is not None:
        return candidate.row
    return None


def _engine_number_constants(pages: Sequence[PageInput]) -> set[str]:
    """Engine sheet numbers that repeat on most number-bearing pages of a file.

    The unchanged engine's wrong sheet numbers are per-file constants (a job
    number printed on every page). The composed mode measures that directly on
    the engine's own persisted values: the denominator is the pages of the file
    that carry an engine number, so a page whose number was not read does not
    dilute the evidence. Fewer than ``CONSTANT_MIN_PAGES`` number-bearing pages
    never produce a constant.
    """
    numbers = [
        norm_identifier((page.engine_values or {}).get("number", ""))
        for page in pages
    ]
    numbers = [value for value in numbers if value]
    if len(numbers) < CONSTANT_MIN_PAGES:
        return set()
    counts: dict[str, int] = {}
    for value in numbers:
        counts[value] = counts.get(value, 0) + 1
    minimum = max(
        CONSTANT_MIN_PAGES, int(CONSTANT_MIN_SHARE * len(numbers) + 0.999)
    )
    return {value for value, count in counts.items() if count >= minimum}


def _engine_number_is_constant(
    value: str, constants: set[str], *, digit_overlap: bool = True
) -> bool:
    """True when an engine sheet number is a per-file constant or derives from one.

    A job number is sometimes read together with a suffix (a printed job number
    can arrive with a trailing digit). A purely numeric engine value that
    contains a long numeric constant is treated as that constant: a sheet
    number is not a job number plus a digit. Values with letters are compared
    exactly only. ``digit_overlap=False`` keeps only the exact-value test
    (EV-9C-G ablation).
    """
    normalized = norm_identifier(value)
    if not normalized:
        return False
    if normalized in constants:
        return True
    if not digit_overlap:
        return False
    # Compare digit sequences: `9.999.999` and `9.999.999 9` carry the same
    # printed job number with different separators or a trailing digit.
    digits = "".join(ch for ch in normalized if ch.isdigit())
    if not digits:
        return False
    numeric_only = all(ch.isdigit() or ch in ".-/" for ch in normalized)
    if not numeric_only:
        return False
    for constant in constants:
        candidate = "".join(ch for ch in norm_identifier(constant) if ch.isdigit())
        if len(candidate) >= 6 and candidate in digits:
            return True
    return False


def _project_digits(value: str) -> str:
    """The digit sequence of a printed project value, or ``""``."""
    normalized = norm_identifier(value)
    if not normalized:
        return ""
    if any(ch.isalpha() for ch in normalized):
        return ""
    return "".join(ch for ch in normalized if ch.isdigit())


def _is_the_project_number(value: str, project_digits: str) -> bool:
    """True when a numeric sheet-number value is the page's project number."""
    if len(project_digits) < 6:
        return False
    digits = _project_digits(value)
    if not digits:
        return False
    return project_digits in digits


def _is_the_project_number_exact(value: str, project_digits: str) -> bool:
    """True when a sheet-number value is exactly the page's project number.

    Two shapes only (EV-9C-G-G): the value's digits equal the project digits
    (separators ``.``, ``-``, ``/`` and whitespace ignored), or the value is
    the project number followed by whitespace-separated stray single digits
    (a job number read together with a neighbouring cell's digit). Any other
    containment - a ``job-sequence`` or ``job/sequence`` sheet number, a letter
    suffix, a longer digit run - is a possible real sheet number and is kept.
    """
    if len(project_digits) < 6:
        return False
    tokens = str(value or "").split()
    if not tokens:
        return False
    first = _project_digits(tokens[0])
    if first != project_digits:
        return False
    return all(len(token) == 1 and token.isdigit() for token in tokens[1:])


_PROJECT_TOKEN_RE = re.compile(r"^[0-9A-Za-z.\-/]{3,20}$")


def _project_shaped(value: str) -> bool:
    """True when an engine project value reads as a job number, not prose.

    A persisted project cell is sometimes a whole label band or a caption. A
    project number is one token of a few digits with optional separators and a
    short letter prefix.
    """
    text = (value or "").strip()
    if not _PROJECT_TOKEN_RE.match(text):
        return False
    return sum(ch.isdigit() for ch in text) >= 3


def _composed_reading(
    page: PageInput,
    shadow: ShadowReading,
    analysis: _PageAnalysis,
    identifier_constants: set[str],
    engine_constants: set[str],
) -> ShadowReading:
    """The composed reading: the engine value unless a structural guard rejects it.

    The unchanged engine read the page already; its value is kept when it is a
    plausible field for the role. The engine's per-file number constant is
    rejected (that is the whole failure mode this mode exists to correct), and
    a project value that is prose, not a number, or that is the page's sheet
    number is rejected. Every rejected or missing value falls back to the
    shadow reader, which may also stay silent.
    """
    engine = {
        key: " ".join(str(value or "").split())
        for key, value in (page.engine_values or {}).items()
    }
    engine_number = engine.get("number", "")
    trace = dict(shadow.trace)

    is_drawing = (
        bool(engine_number) or bool(shadow.number) or analysis.has_number_label
    )
    if not is_drawing:
        # A register, cover or specification page carries no sheet identity.
        # Nothing is emitted even when the engine persisted a stray title or
        # project cell on it (the EV-9C non-drawing gate).
        trace["page_role"] = "non_drawing"
        for field in ("number", "title", "revision", "project"):
            trace[field] = "non_drawing_gate"
        return ShadowReading(trace=trace)
    trace["page_role"] = "drawing"

    project_number_evidence = _project_digits(engine.get("project", ""))
    number = engine_number
    if number and _engine_number_is_constant(
        number, identifier_constants | engine_constants
    ):
        trace["number"] = "composed_constant_rejected"
        number = ""
    elif number and _is_the_project_number(number, project_number_evidence):
        # A value cannot be both the project and the sheet number. The engine
        # repeatedly reads the printed job number as the sheet number; its own
        # project cell is the structural evidence that this value is the job.
        trace["number"] = "composed_project_role_rejected"
        number = ""
    if not number:
        number = shadow.number
        trace["number"] = "composed_shadow" if number else "composed_none"
    else:
        trace["number"] = "composed_engine"

    project = engine.get("project", "")
    if project:
        if not _project_shaped(project):
            trace["project"] = "composed_shape_rejected"
            project = ""
        elif number and norm_identifier(project) == norm_identifier(number):
            trace["project"] = "composed_role_collision"
            project = ""
        else:
            trace["project"] = "composed_engine"
    if not project:
        project = shadow.project
        trace["project"] = "composed_shadow" if project else "composed_none"

    title = engine.get("title", "") or shadow.title
    trace["title"] = (
        "composed_engine"
        if engine.get("title")
        else ("composed_shadow" if title else "composed_none")
    )
    revision = engine.get("revision", "") or shadow.revision
    trace["revision"] = (
        "composed_engine"
        if engine.get("revision")
        else ("composed_shadow" if revision else "composed_none")
    )
    return ShadowReading(
        number=number or "",
        title=title or "",
        revision=revision or "",
        project=project or "",
        trace=trace,
    )


def _guard_reading(
    page: PageInput,
    shadow: ShadowReading,
    analysis: _PageAnalysis,
    identifier_constants: set[str],
    engine_constants: set[str],
    options: GuardOptions,
) -> ShadowReading:
    """The guard reading: the engine's value, minus its proven number failure.

    The number is the unchanged engine's persisted sheet number unless one of
    the two guard rules rejects it, in which case the field is silent. There is
    no shadow number fallback: the guard never emits a number the engine did
    not persist. Title and revision are the engine's values, unchanged. The
    project is the engine's when it is project-shaped and not the page's sheet
    number; otherwise the shadow reader's project, otherwise silent. Number and
    project are emitted only on a page with sheet-number evidence: an engine
    number (even one the guard rejects), a shadow-read number, or a
    drawing-number / drawing-label cell (EV-9C-G-F; the shadow-read number was
    missing from the EV-9C-G gate and lost five baseline-correct projects).
    """
    # The engine's values are used verbatim: guard mode may not alter a title,
    # a revision or any other byte the engine persisted.
    engine = {key: str(value or "") for key, value in (page.engine_values or {}).items()}
    engine_number = engine.get("number", "")
    trace = {
        "page_role": "",
        "number": "",
        "title": "",
        "revision": "",
        "project": "",
    }

    is_drawing = (
        bool(engine_number) or bool(shadow.number) or analysis.has_number_label
    )
    trace["page_role"] = "drawing" if is_drawing else "non_drawing"

    constants = engine_constants
    if options.shadow_constants:
        constants = constants | identifier_constants
    number = engine_number
    project_role_test = (
        _is_the_project_number_exact
        if options.project_role_exact
        else _is_the_project_number
    )
    # A labelled sheet-number cell that reads the engine's value protects it
    # from the constant rule only, and never when that value is also one of
    # the page's project readings (a job number printed in the number cell is
    # still a job number). The project-role rule applies regardless, so the
    # project field is decided exactly as it is without the protection.
    project_readings = {
        norm_identifier(engine.get("project", "")),
        norm_identifier(analysis.project or ""),
    } - {""}
    label_confirms = bool(
        options.label_agreement_keeps
        and number
        and analysis.number_value
        and analysis.number_row is not None
        and norm_identifier(analysis.number_value) == norm_identifier(number)
        and norm_identifier(number) not in project_readings
    )
    is_constant = bool(number) and _engine_number_is_constant(
        number, constants, digit_overlap=options.digit_overlap
    )
    if is_constant and not label_confirms:
        number = ""
        trace["number"] = "guard_constant_rejected"
    elif number and options.project_role and project_role_test(
        number, _project_digits(engine.get("project", ""))
    ):
        # A value cannot be both the project and the sheet number.
        number = ""
        trace["number"] = "guard_project_role_rejected"
    elif is_constant:
        # The page's own labelled sheet-number cell reads this value: it is
        # the sheet number even though it repeats through the file.
        trace["number"] = "guard_engine_label_confirmed"
    elif number:
        trace["number"] = "guard_engine"
    else:
        trace["number"] = "guard_silent"

    project = engine.get("project", "")
    if project:
        if not _project_shaped(project):
            project = ""
            trace["project"] = "guard_shape_rejected"
        elif number and norm_identifier(project) == norm_identifier(number):
            project = ""
            trace["project"] = "guard_role_collision"
        else:
            trace["project"] = "guard_engine"
    if not project:
        project = shadow.project
        trace["project"] = "guard_shadow" if project else "guard_silent"

    title = engine.get("title", "")
    trace["title"] = "guard_engine" if title else "guard_silent"
    revision = engine.get("revision", "")
    trace["revision"] = "guard_engine" if revision else "guard_silent"

    if not is_drawing:
        # A register, cover or specification page carries no sheet identity:
        # number and project are silent. Title and revision stay the engine's.
        number = ""
        project = ""
        trace["number"] = "non_drawing_gate"
        trace["project"] = "non_drawing_gate"

    return ShadowReading(
        number=number or "",
        title=title or "",
        revision=revision or "",
        project=project or "",
        trace=trace,
    )


def number_cell_states(pages: Sequence[PageInput]) -> dict[str, str]:
    """Per page: the state of the shadow's labelled sheet-number cell.

    ``absent`` - no drawing-number/drawing-label cell was found; ``labelled`` -
    the cell exists but held no admitted value; ``read`` - the cell holds one
    admitted value. A census helper (EV-9C-G) for counting the information a
    later production phase could use. It reports a class per page and never
    emits a value.
    """
    result: dict[str, str] = {}
    for page in pages:
        analysis = _analyse(page)
        if analysis.number_value and analysis.number_row is not None:
            result[page.page_uid] = "read"
        elif analysis.has_number_label:
            result[page.page_uid] = "labelled"
        else:
            result[page.page_uid] = "absent"
    return result


def read_document(
    pages: Sequence[PageInput],
    *,
    mode: str = "shadow",
    options: GuardOptions | None = None,
) -> dict[str, ShadowReading]:
    """Read every page of a document set. Pure; deterministic; writes nothing.

    ``mode`` is ``shadow`` (the reader's own values), ``composed`` (keep the
    unchanged engine's persisted value unless a structural guard rejects it,
    then fall back to the shadow value) or ``guard`` (keep the engine value
    with no shadow number/title fallback). ``composed`` and ``guard`` need each
    page's ``engine_values`` and accept the ``options`` guard ablation;
    nothing here queries a database.
    """
    if mode not in {"shadow", "composed", "guard"}:
        raise ValueError(f"unknown mode: {mode!r}")
    guard_options = options if options is not None else GuardOptions()
    pages = tuple(pages)
    analyses = [_analyse(page) for page in pages]
    by_file: dict[str, list[_PageAnalysis]] = {}
    inputs_by_file: dict[str, list[PageInput]] = {}
    for page, analysis in zip(pages, analyses):
        by_file.setdefault(analysis.file_key, []).append(analysis)
        inputs_by_file.setdefault(page.file_key, []).append(page)
    constants: dict[str, tuple[set[str], set[str]]] = {}
    engine_constants: dict[str, set[str]] = {}
    for file_key, members in by_file.items():
        constants[file_key] = _file_constants(members)
        engine_constants[file_key] = _engine_number_constants(
            inputs_by_file[file_key]
        )

    project_for_file: dict[str, list[str]] = {}
    labelled_project: dict[str, str] = {}
    for file_key, members in by_file.items():
        identifiers, _prose = constants[file_key]
        counts: dict[str, int] = {}
        printed: dict[str, str] = {}
        for member in members:
            for normalized in member.candidates:
                if normalized in identifiers:
                    counts[normalized] = counts.get(normalized, 0) + 1
                    printed.setdefault(normalized, member.candidates[normalized].printed)
            for normalized, value in member.numeric.items():
                if normalized in identifiers:
                    counts[normalized] = counts.get(normalized, 0) + 1
                    printed.setdefault(normalized, value)
        ordered = sorted(
            counts,
            key=lambda value: (
                -counts[value],
                -sum(ch.isdigit() for ch in printed[value]),
                value,
            ),
        )
        # The project role is only filled from a constant printed on almost
        # every page of the file, never from a value that merely repeats.
        strong = [
            printed[value]
            for value in ordered
            if counts[value] >= 0.8 * max(len(members), 1)
        ]
        project_for_file[file_key] = strong
        labelled_counts: dict[str, int] = {}
        labelled_printed: dict[str, str] = {}
        for member in members:
            if member.project:
                key = norm_identifier(member.project)
                labelled_counts[key] = labelled_counts.get(key, 0) + 1
                labelled_printed.setdefault(key, member.project)
        if len(labelled_counts) == 1:
            only = next(iter(labelled_counts))
            labelled_project[file_key] = labelled_printed[only]

    result: dict[str, ShadowReading] = {}
    inputs = {page.page_uid: page for page in pages}
    for analysis in analyses:
        identifiers, prose = constants[analysis.file_key]
        reading = _finalise(
            analysis,
            identifiers,
            prose,
            project_for_file.get(analysis.file_key, []),
            labelled_project.get(analysis.file_key, ""),
        )
        if mode == "composed":
            reading = _composed_reading(
                inputs[analysis.page_uid],
                reading,
                analysis,
                identifiers,
                engine_constants[analysis.file_key],
            )
        elif mode == "guard":
            reading = _guard_reading(
                inputs[analysis.page_uid],
                reading,
                analysis,
                identifiers,
                engine_constants[analysis.file_key],
                guard_options,
            )
        result[analysis.page_uid] = reading
    return result


__all__ = [
    "CONSTANT_MIN_PAGES",
    "CONSTANT_MIN_SHARE",
    "GuardOptions",
    "PageInput",
    "ShadowReading",
    "TITLEBLOCK_SHADOW_VERSION",
    "build_rows",
    "number_cell_states",
    "read_document",
]
