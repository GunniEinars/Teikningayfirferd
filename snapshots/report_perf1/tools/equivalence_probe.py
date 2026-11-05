"""Exhaustive numerical-equivalence probe for the report text fast path.

The production report measures text through ``Fonts.width``, which sums cached
per-code-point glyph advances. This probe compares that fast path with the
authoritative ``Font.text_length`` over:

* every BMP code point plus representative astral code points, both styles;
* randomized mixed Icelandic/typographic strings across report font sizes;
* long strings (500-50,000 characters) that stress accumulated float rounding.

It reads no database and writes only the requested JSON artifact.

Usage (from the repository root):

    python snapshots/report_perf1/tools/equivalence_probe.py \
        --out snapshots/report_perf1/equivalence-probe.json

Optional branded-font coverage:

    python .../equivalence_probe.py --custom-font C:\\Windows\\Fonts\\arial.ttf \
        --out snapshots/report_perf1/equivalence-probe.json
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

import fitz

from bim_engine.report_pdf import Fonts

_ALPHABET = (
    [chr(code) for code in range(32, 127)]
    + list("áéíóúýþðæöüÁÉÍÓÚÝÞÐÆÖÜ")
    + list("\u2014\u2013\u201c\u201d\u201e\u201a\u2018\u2019\u2026\u00a0"
           "\u2022\u00b7\u2192\u2264\u2265")
)
_ASTRAL = [0x1F600, 0x1F4A9, 0x20000, 0x10FFFF]
_STYLES = ((False, "regular"), (True, "bold"))


def _authoritative(fonts: Fonts, text: str, size: float, bold: bool) -> float:
    font = fonts.bold if bold else fonts.reg
    raw = "" if text is None else str(text)
    measured = raw if fonts._needs_unicode_text(raw, bold) else fonts.sanitize(raw)
    return float(font.text_length(measured, fontsize=size))


def _record(
    fonts: Fonts,
    stats: dict,
    text: str,
    size: float,
    bold: bool,
    *,
    kind: str,
    code_point: int | None = None,
) -> None:
    try:
        expected = _authoritative(fonts, text, size, bold)
    except Exception as exc:  # text_length itself cannot measure this input
        stats["authoritative_exceptions"] += 1
        if len(stats["exception_samples"]) < 10:
            stats["exception_samples"].append(
                {"kind": kind, "code_point": code_point, "error": repr(exc)}
            )
        return
    actual = fonts.width(text, size, bold)
    delta = abs(expected - actual)
    stats["measurements"] += 1
    if delta > stats["max_abs_delta"]:
        stats["max_abs_delta"] = delta
        stats["max_delta_sample"] = {
            "kind": kind,
            "code_point": code_point,
            "bold": bold,
            "size": size,
            "length": len(text),
            "expected": expected,
            "actual": actual,
        }
    if delta != 0.0:
        stats["mismatches"] += 1
        if len(stats["mismatch_samples"]) < 10:
            stats["mismatch_samples"].append(
                {
                    "kind": kind,
                    "code_point": code_point,
                    "bold": bold,
                    "size": size,
                    "expected": expected,
                    "actual": actual,
                    "delta": delta,
                    "text": text[:80],
                }
            )


def _scan(fonts: Fonts, label: str) -> dict:
    stats = {
        "label": label,
        "unicode_safe": fonts.unicode_safe,
        "regular_path": fonts.regular_path,
        "bold_path": fonts.bold_path,
        "measurements": 0,
        "mismatches": 0,
        "max_abs_delta": 0.0,
        "max_delta_sample": None,
        "mismatch_samples": [],
        "authoritative_exceptions": 0,
        "exception_samples": [],
        "coverage": {},
    }

    # Every BMP code point plus representative astral code points.
    code_points = list(range(0x0, 0x10000)) + _ASTRAL
    stats["coverage"]["single_code_points"] = len(code_points)
    for bold, style in _STYLES:
        for code_point in code_points:
            _record(
                fonts,
                stats,
                chr(code_point),
                1.0,
                bold,
                kind=f"single:{style}",
                code_point=code_point,
            )

    # Randomized mixed strings across the report's actual size range.
    rng = random.Random(20261105)
    random_cases = 20000
    stats["coverage"]["random_strings_per_style"] = random_cases
    stats["coverage"]["random_lengths"] = [0, 200]
    stats["coverage"]["random_sizes"] = [6.0, 16.0]
    for bold, style in _STYLES:
        for _ in range(random_cases):
            length = rng.randint(0, 200)
            text = "".join(rng.choice(_ALPHABET) for _ in range(length))
            _record(
                fonts,
                stats,
                text,
                rng.uniform(6.0, 16.0),
                bold,
                kind=f"random:{style}",
            )

    # Long strings stress summation order and float accumulation.
    long_lengths = [500, 2000, 10000, 50000]
    stats["coverage"]["long_lengths"] = long_lengths
    for bold, style in _STYLES:
        for length in long_lengths:
            mixed = "".join(rng.choice(_ALPHABET) for _ in range(length))
            for text in (mixed, "A" * length, ("word " * (length // 5 + 1))[:length]):
                for size in (7.2, 9.2, 13.0):
                    _record(
                        fonts,
                        stats,
                        text,
                        size,
                        bold,
                        kind=f"long:{style}",
                    )
    return stats


def _fonts_with_env(font: str | None, bold: str | None) -> Fonts:
    previous = {
        key: os.environ.get(key)
        for key in ("BIM_REPORT_FONT", "BIM_REPORT_FONT_BOLD")
    }
    try:
        if font:
            os.environ["BIM_REPORT_FONT"] = font
        else:
            os.environ.pop("BIM_REPORT_FONT", None)
        if bold:
            os.environ["BIM_REPORT_FONT_BOLD"] = bold
        else:
            os.environ.pop("BIM_REPORT_FONT_BOLD", None)
        return Fonts()
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--custom-font", default=None)
    parser.add_argument("--custom-font-bold", default=None)
    args = parser.parse_args()

    payload = {
        "probe": "report-perf1-glyph-advance-equivalence",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "python": sys.version,
            "pymupdf": fitz.__doc__.splitlines()[0] if fitz.__doc__ else None,
            "pymupdf_version": getattr(fitz, "__version__", None),
        },
        "authority": "Font.text_length(measured, fontsize=size)",
        "fast_path": "Fonts.width(measured, size, bold)",
        "runs": [],
    }

    payload["runs"].append(_scan(_fonts_with_env(None, None), "base14-default"))
    if args.custom_font:
        payload["runs"].append(
            _scan(
                _fonts_with_env(args.custom_font, args.custom_font_bold),
                f"custom:{args.custom_font}",
            )
        )

    total_measurements = sum(run["measurements"] for run in payload["runs"])
    total_mismatches = sum(run["mismatches"] for run in payload["runs"])
    worst = max((run["max_abs_delta"] for run in payload["runs"]), default=0.0)
    payload["summary"] = {
        "runs": len(payload["runs"]),
        "measurements": total_measurements,
        "mismatches": total_mismatches,
        "max_abs_delta": worst,
        "equivalent": total_mismatches == 0 and worst == 0.0,
    }

    text = json.dumps(payload, indent=2, ensure_ascii=False)
    Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    return 0 if payload["summary"]["equivalent"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
