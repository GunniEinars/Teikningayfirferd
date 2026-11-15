import sys

sys.path.insert(0, ".")

from tests._ev15b1a_cases import CASES, run_case
from tests._msg_golden import capture

if __name__ == "__main__":
    capture("ev15b1a_rule_text_is.json", sorted(CASES), run_case)
    print(f"captured {len(CASES)} cases")
