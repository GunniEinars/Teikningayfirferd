"""Capture the EV-15B-3a Icelandic goldens from the un-converted producers.

Run once, from ``bim_review_engine``, BEFORE editing ``report_pdf``::

    python tests/_ev15b3a_capture.py

Writes two goldens:

* ``golden/ev15b3a_text_is.json`` — every branch of the converted limitation and
  status functions (hand-built synthetic data, no database);
* ``golden/ev15b3a_report_is.json`` — the extracted text (all pages, in order) of
  the standard fixture reports in ``locale="is"``, built from the same fixtures
  the report tests use.

A fixed ``generated_at`` keeps the golden stable across days.
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")

from tests._ev15b3a_cases import NAMES, run_case
from tests._msg_golden import GOLDEN_DIR

GENERATED_AT = "2026-01-01T00:00:00+00:00"
OPTIONS = dict(
    scope="all",
    include_evidence=False,
    generated_at=GENERATED_AT,
    project_name="GOLDEN",
    project_number="00000",
)
REPORT_CASES = (
    "phase5d_detailed",
    "phase5d_management",
)  # informational: the deterministic report cases in the golden

#: The fixture builders mint a run id and review timestamps from the clock. They are
#: not report content; normalise them so the golden proves the *wording* is unchanged.
_VOLATILE = (
    (re.compile(r"run-\d{8}-\d{6}-[0-9a-f]+"), "<run>"),
    (re.compile(r"\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}"), "<date>"),
    (re.compile(r"\b[0-9a-f]{12,}\b"), "<hash>"),
)


def normalize_report_text(pages: list[str]) -> list[str]:
    return [_normalize(text) for text in pages]


def _normalize(text: str) -> str:
    for pattern, replacement in _VOLATILE:
        text = pattern.sub(replacement, text)
    return text


def _pdf_text(path: Path) -> list[str]:
    import fitz

    doc = fitz.open(path)
    try:
        return [doc[i].get_text() for i in range(doc.page_count)]
    finally:
        doc.close()


def _report_cases(tmp: Path) -> dict[str, list[str]]:
    from bim_engine import report_pdf as rp
    from tests.test_phase5d_report import _populated_db

    out: dict[str, list[str]] = {}

    db, _cfg, _src, _sheet, _puid, _ids = _populated_db(tmp / "phase5d")
    try:
        for kind in ("detailed", "management"):
            path = tmp / f"phase5d-{kind}.pdf"
            rp.build_review_report_pdf(
                db,
                "run-1",
                options=rp.ReportOptions(report_kind=kind, **OPTIONS),
                output_path=path,
            )
            out[f"phase5d_{kind}"] = normalize_report_text(_pdf_text(path))
    finally:
        db.close()
    return out


def main() -> None:
    GOLDEN_DIR.mkdir(exist_ok=True)

    text = {}
    for name in NAMES:
        try:
            text[name] = dict(run_case(name))
        except Exception as exc:  # a failing case is part of the contract too
            text[name] = {"error": f"{type(exc).__name__}: {exc}"}
    (GOLDEN_DIR / "ev15b3a_text_is.json").write_text(
        json.dumps(text, ensure_ascii=False, indent=1, sort_keys=True),
        encoding="utf-8",
    )

    tmp = Path(tempfile.mkdtemp(prefix="ev15b3a-"))
    reports = _report_cases(tmp)
    (GOLDEN_DIR / "ev15b3a_report_is.json").write_text(
        json.dumps(reports, ensure_ascii=False, indent=1, sort_keys=True),
        encoding="utf-8",
    )
    print(f"captured {len(text)} text cases and {len(reports)} report cases")


if __name__ == "__main__":
    main()


