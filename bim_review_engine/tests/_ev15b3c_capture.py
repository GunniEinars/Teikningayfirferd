"""Capture the EV-15B-3c Icelandic goldens from the un-converted producers.

Run once, from ``bim_review_engine``, BEFORE editing ``report_pdf``::

    python tests/_ev15b3c_capture.py

Writes two goldens:

* ``golden/ev15b3c_text_is.json`` — every branch of the converted cover, summary,
  issue-group, package-review, finding-block and evidence functions (hand-built
  synthetic data, no database);
* ``golden/ev15b3c_report_is.json`` — the extracted text (all pages, in order) of
  the standard fixture reports in ``locale="is"``, built from the same fixtures
  the report tests use.

A fixed ``generated_at`` keeps the golden stable across days.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")

from tests._ev15b3a_capture import _report_cases
from tests._ev15b3c_cases import NAMES, run_case
from tests._msg_golden import GOLDEN_DIR


def main() -> None:
    GOLDEN_DIR.mkdir(exist_ok=True)

    text = {}
    for name in NAMES:
        try:
            text[name] = dict(run_case(name))
        except Exception as exc:  # a failing case is part of the contract too
            text[name] = {"error": f"{type(exc).__name__}: {exc}"}
    (GOLDEN_DIR / "ev15b3c_text_is.json").write_text(
        json.dumps(text, ensure_ascii=False, indent=1, sort_keys=True),
        encoding="utf-8",
    )

    tmp = Path(tempfile.mkdtemp(prefix="ev15b3c-"))
    reports = _report_cases(tmp)
    (GOLDEN_DIR / "ev15b3c_report_is.json").write_text(
        json.dumps(reports, ensure_ascii=False, indent=1, sort_keys=True),
        encoding="utf-8",
    )
    print(f"captured {len(text)} text cases and {len(reports)} report cases")


if __name__ == "__main__":
    main()
