"""Compare two EV15B_TEXT_DUMP files (EV-15B Icelandic-parity census).

Usage (from ``bim_review_engine``)::

    # before converting a producer, per focused test file, one fresh process each:
    $env:EV15B_TEXT_DUMP = "$env:TEMP\\kilo\\ev15b\\before.jsonl"
    python -m pytest tests/test_xxx.py -q
    # after converting, same files, new path, then:
    python tools/ev15b_text_census_compare.py before.jsonl after.jsonl

Each line is one persisted finding: test id, kind, rule/category and the SHA-256 of each
Icelandic text after volatile tokens (hex ids, temp dirs, timestamps) are normalised; the
fingerprint is not compared (it can embed per-run content hashes). The comparison is a multiset per test: every finding the
baseline persisted must be persisted again with identical text hashes, and nothing new
may appear. Exit code 0 only when there are no differences. Prints counts and test ids
only (never text).
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path


def load(path: Path) -> Counter:
    counter: Counter = Counter()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        counter[(
            rec["test"], rec["kind"], rec["key"],
            json.dumps(rec["texts"], sort_keys=True),
        )] += 1
    return counter


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    before, after = load(Path(argv[1])), load(Path(argv[2]))
    missing = before - after
    added = after - before
    rules = Counter(key[2] for key in before.elements())
    print(f"findings before={sum(before.values())} after={sum(after.values())} "
          f"distinct_before={len(before)} distinct_after={len(after)}")
    print("by rule/category (before):", dict(sorted(rules.items())))
    if not missing and not added:
        print("CENSUS: 0 differences")
        return 0
    print(f"CENSUS: {sum(missing.values())} baseline findings changed or missing, "
          f"{sum(added.values())} new or changed")
    for label, bag in (("changed/missing", missing), ("new/changed", added)):
        tests = Counter(key[0] for key in bag.elements())
        print(label, "per test:", dict(tests.most_common(20)))
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
