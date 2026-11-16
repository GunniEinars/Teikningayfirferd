"""Capture the EV-15B-1c Icelandic golden from the un-converted producers.

Run once, from ``bim_review_engine``, BEFORE editing the producers::

    python tests/_ev15b1c_capture.py
"""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")

from tests._ev15b1c_cases import ALL_CASES, run_case
from tests._msg_golden import GOLDEN_DIR


def main() -> None:
    data = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name in ALL_CASES:
            try:
                data[name] = dict(run_case(name, root / name))
            except Exception as exc:  # a failing case is part of the contract too
                data[name] = {"error": f"{type(exc).__name__}: {exc}"}
    GOLDEN_DIR.mkdir(exist_ok=True)
    (GOLDEN_DIR / "ev15b1c_finding_text_is.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8"
    )
    print(f"captured {len(data)} cases")


if __name__ == "__main__":
    main()
