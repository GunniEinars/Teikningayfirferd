"""Capture the EV-15B-4a Icelandic assistant golden from the un-converted module.

Run once, from ``bim_review_engine``, BEFORE editing ``review_assistant.py``::

    python tests/_ev15b4a_capture.py
"""

import json
import sys

sys.path.insert(0, ".")

from tests._ev15b4a_cases import NAMES, run_case
from tests._msg_golden import GOLDEN_DIR


def main() -> None:
    data = {}
    for name in NAMES:
        try:
            data[name] = dict(run_case(name))
        except Exception as exc:  # a failing case is part of the contract too
            data[name] = {"error": f"{type(exc).__name__}: {exc}"}
    GOLDEN_DIR.mkdir(exist_ok=True)
    (GOLDEN_DIR / "ev15b4a_assistant_is.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8"
    )
    print(f"captured {len(data)} cases")


if __name__ == "__main__":
    main()
