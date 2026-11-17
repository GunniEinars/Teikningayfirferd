"""Capture the EV-15B-8B English golden from the un-converted producer.

Run once, from ``bim_review_engine``, BEFORE editing ``analysis_coverage``::

    python tests/_ev15b8b_capture.py

The golden stores ``locale="en"`` output only: the Icelandic text changes by
design in this slice (an English sentence becomes an Icelandic one).
"""

import json
import sys

sys.path.insert(0, ".")

from tests._ev15b8b_cases import NAMES, run_case
from tests._msg_golden import GOLDEN_DIR


def main() -> None:
    data = {}
    for name in NAMES:
        try:
            data[name] = dict(run_case(name))
        except Exception as exc:  # a failing case is part of the contract too
            data[name] = {"error": f"{type(exc).__name__}: {exc}"}
    GOLDEN_DIR.mkdir(exist_ok=True)
    (GOLDEN_DIR / "ev15b8b_text_en.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True),
        encoding="utf-8",
    )
    print(f"captured {len(data)} cases")


if __name__ == "__main__":
    main()
