"""Drawing-scale convention recognition (metric ratio and imperial architectural).

The engine's original scale recognition accepted only the metric ratio form
``1:50``. A large class of real professional drawings produced by US/imperial
offices instead print an **architectural scale** such as ``1/8" = 1'-0"``,
``1/4" = 1'-0"``, ``3/4" = 1'-0"`` or ``1" = 30'-0"``. Without recognising
those, every view on a genuine imperial set resolves to ``scale_status =
"unresolved"`` and no scale-dependent measurement can be validated.

This module is the single, shared parser for both conventions. It converts an
imperial architectural scale to the same unitless denominator the metric code
already uses (model length / paper length):

    1/8" = 1'-0"   -> paper 0.125 in, model 12 in  -> denominator 96
    1/4" = 1'-0"   -> 48
    1/2" = 1'-0"   -> 24
    3/4" = 1'-0"   -> 16
    1"   = 1'-0"   -> 12
    3/8" = 1'-0"   -> 32
    1"   = 30'-0"  -> 360

The ratio is dimensionless and identical in inches or millimetres, so the
existing ``mm_per_pt = 25.4 / 72.0 * denominator`` measurement code is correct
for both conventions *provided the PDF page is drawn at true paper size*, which
is the same assumption the metric path already makes and which a wrong
assumption fails closed on (the printed value will not corroborate the span).

Recognition is deliberately conservative: the printed token must be a complete
scale label. A bare ratio embedded in a note is still only treated as a scale
where the caller already required a standalone label. A single explicit cue
immediately before the label (``SCALE: 1/4" = 1'-0"``, ``MÁLSTIKA: 1:50``) is
accepted because real producers routinely print the cue and value as one run;
a ratio embedded in prose is still refused.
"""

from __future__ import annotations

import re

SCALE_CONVENTION_VERSION = "1.1.0"

#: The metric ratio must lie inside the range the downstream code accepts. The
#: imperial conversion reuses the same range so it can never admit a scale the
#: existing measurement code would reject.
SCALE_DENOMINATOR_MIN = 5
SCALE_DENOMINATOR_MAX = 500

_INCH = r'(?:"|\u201d|\u2033|\'\')'
_FOOT = r"(?:'|\u2019|\u2032)"

#: Complete metric label: ``1:50`` / ``1 : 100`` / ``1:2.5``.
_METRIC_FULL_RE = re.compile(r"1\s*:\s*(\d+(?:[.,]\d+)?)")

#: Complete imperial architectural label. The paper side is a whole inch, a
#: fraction, or a mixed number (``1 1/2"`` or the common ``1-1/2"``); the model
#: side is feet with an optional inches part. ``1/2" = 1'`` (no inch part on the
#: model side) is accepted.
_IMPERIAL_FULL_RE = re.compile(
    r"""^\s*
    (?:(?P<whole>\d+)\s*(?:[-\u2010-\u2015]\s*)?)?
    (?:(?P<num>\d+)\s*/\s*(?P<den>\d+))?
    \s*""" + _INCH + r"""\s*
    =\s*
    (?P<feet>\d+)\s*""" + _FOOT + r"""\s*
    (?:-\s*(?P<inches>\d+)?\s*""" + _INCH + r"""?\s*)?
    $""",
    re.VERBOSE,
)

#: Searchable imperial label (used to strip/recognise a scale inside a heading).
_IMPERIAL_SEARCH_RE = re.compile(
    r"""(?<![\d/.])
    (?:(?P<whole>\d+)\s*(?:[-\u2010-\u2015]\s*)?)?
    (?:(?P<num>\d+)\s*/\s*(?P<den>\d+))
    \s*""" + _INCH + r"""\s*=\s*(?P<feet>\d+)\s*""" + _FOOT + r"""
    (?:\s*-\s*(?P<inches>\d+)?\s*""" + _INCH + r""")?""",
    re.VERBOSE,
)

#: Searchable metric label inside a heading (``ÁSÝND 1:50``).
_METRIC_SEARCH_RE = re.compile(r"(?<![\w.])1\s*:\s*(\d+(?:[.,]\d+)?)(?![\w.])")

#: An explicit *printed scale cue* that may immediately precede a complete
#: label: ``SCALE: 1/4" = 1'-0"``, ``SCALE 1:50``, ``MÁLSTIKA: 1:100``,
#: ``MÆLIKVARÐI@A1: 1:50``. Real producers commonly print the cue and the value
#: as one text run, which previously hid the label from the whole-string parser.
#: The cue is accepted only at the start, and the remainder must itself be a
#: *complete* label below, so a ratio embedded in prose is still refused.
_SCALE_CUE_RE = re.compile(
    r"^\s*(?:scale|scales|m[áa]lstika|maelstika|m[æa]likvar[ðd]i|maelikvar[ðd]i|"
    r"kvar[ðd]i|m[äa]lsticka)"
    r"(?:\s*@\s*[A-Za-z0-9]+)?\s*[:=]?\s*",
    re.IGNORECASE,
)


def _strip_scale_cue(value: str) -> str | None:
    """Remove one leading explicit scale cue; ``None`` when no label remains."""
    cue = _SCALE_CUE_RE.match(value)
    if cue is None:
        return value
    remainder = value[cue.end():].strip()
    return remainder or None


def _imperial_denominator(match: re.Match[str]) -> int | None:
    groups = match.groupdict()
    whole = int(groups.get("whole") or 0)
    num = groups.get("num")
    den = groups.get("den")
    if num is not None and den is not None:
        den_i = int(den)
        if den_i == 0:
            return None
        paper = whole + int(num) / den_i
    elif whole:
        paper = float(whole)
    else:
        return None
    if paper <= 0:
        return None
    feet = int(groups.get("feet") or 0)
    inches = int(groups.get("inches") or 0)
    model = feet * 12 + inches
    if model <= 0:
        return None
    denominator = model / paper
    if denominator <= 0 or not denominator < 100000:
        return None
    return int(round(denominator))


def parse_scale_denominator(text: str | None) -> int | None:
    """Return the unitless denominator of a *complete* scale label, else None.

    Accepts a metric ratio (``1:50``) or an imperial architectural scale
    (``1/8" = 1'-0"``). The whole string must be the label; a ratio embedded in
    other text is not accepted here.
    """
    value = (text or "").strip()
    if not value:
        return None
    label = _strip_scale_cue(value)
    if not label:
        return None
    metric = _METRIC_FULL_RE.fullmatch(label)
    if metric:
        try:
            return int(round(float(metric.group(1).replace(",", "."))))
        except (TypeError, ValueError):
            return None
    imperial = _IMPERIAL_FULL_RE.match(label)
    if imperial:
        return _imperial_denominator(imperial)
    return None


def scale_denominator_in_text(text: str | None) -> int | None:
    """Return the first scale denominator found inside arbitrary text, else None."""
    value = text or ""
    if not value.strip():
        return None
    metric = _METRIC_SEARCH_RE.search(value)
    if metric:
        try:
            return int(round(float(metric.group(1).replace(",", "."))))
        except (TypeError, ValueError):
            return None
    imperial = _IMPERIAL_SEARCH_RE.search(value)
    if imperial:
        return _imperial_denominator(imperial)
    return None


def is_scale_notation(text: str | None) -> bool:
    """True when the whole string is a metric or imperial scale label.

    An explicit leading scale cue is part of the label (``SCALE: 1:50``).
    """
    return parse_scale_denominator(text) is not None


def strip_scale_notation(text: str | None) -> str:
    """Remove metric and imperial scale labels from free text (heading cleanup)."""
    value = text or ""
    if parse_scale_denominator(value) is not None:
        # A cue-prefixed complete label (``SCALE: 1:50``) is entirely a scale
        # label; leaving the cue behind would make the cleaned heading non-empty.
        return ""
    value = _METRIC_SEARCH_RE.sub(" ", value)
    value = _IMPERIAL_SEARCH_RE.sub(" ", value)
    return value
