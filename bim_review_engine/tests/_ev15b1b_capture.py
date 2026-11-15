"""Capture the EV-15B-1b Icelandic golden from the un-converted producers.

Run once, from ``bim_review_engine``, BEFORE editing skill_dimension.py,
project_property_consistency.py or opening_property_consistency.py::

    python tests/_ev15b1b_capture.py
"""

import sys

sys.path.insert(0, ".")

from tests._ev15b1b_cases import CASES, run_case
from tests._msg_golden import capture

if __name__ == "__main__":
    capture("ev15b1b_finding_text_is.json", sorted(CASES), run_case)
    print(f"captured {len(CASES)} cases")
