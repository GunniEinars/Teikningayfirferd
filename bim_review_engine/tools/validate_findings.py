r"""Validate Phase 3 candidate findings against a labelled fixture.

Runs entirely offline against the local SQLite detection output and a labelled
fixture supplied with ``--fixture`` (default
``tests/fixtures/phase3_ground_truth.json``). Reports precision/recall per rule,
verifies the rules expected to produce no findings, and checks that the findings
stay within the documented confidence/severity bounds. The developer-reviewed
fixture derived from the real drawing collection is confidential and is not
published; supply your own with ``--fixture``.

Usage (PowerShell, from the bim_review_engine directory):
    python tools/validate_findings.py --fixture <labelled-fixture.json>
    python tools/validate_findings.py --data-dir "C:\path\to\data"
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running as a plain script from the engine directory.
_ENGINE_DIR = Path(__file__).resolve().parent.parent
if str(_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(_ENGINE_DIR))

from bim_engine.findings_report import build_finding_candidates
from bim_engine.findings_store import FindingsStore
from bim_engine.storage import Database


def finding_key(candidate: dict) -> tuple:
    r = candidate["rule_id"]
    if r == "R-B1":
        return (r, candidate["source_identifier"], candidate["comparison"].get("marker_label"))
    if r == "R-D1":
        return (r, candidate["target_identifiers"][0])
    if r in ("R-A1", "R-E1", "R-H1"):
        return (r, candidate["source_identifier"])
    if r in ("R-E2",):
        return (r, candidate["target_identifiers"][0])
    if r == "R-F1":
        return (r, candidate["source_identifier"], candidate["comparison"].get("marker_label"))
    return (r, candidate["finding_fingerprint"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    engine_dir = Path(__file__).resolve().parent.parent
    ap.add_argument("--data-dir", default=str(engine_dir / "data"))
    ap.add_argument("--fixture", default=str(engine_dir / "tests" / "fixtures" / "phase3_ground_truth.json"))
    ap.add_argument("--run-id", default=None)
    args = ap.parse_args(argv)

    db_path = Path(args.data_dir) / "bim_review.sqlite3"
    if not db_path.exists():
        print(f"ERROR: database not found: {db_path}", file=sys.stderr)
        return 2

    fixture = json.loads(Path(args.fixture).read_text(encoding="utf-8"))
    run_id = args.run_id or fixture["run_id"]

    db = Database(db_path)
    try:
        store = FindingsStore(db)
        det = store.latest_detection(run_id)
        if det is None:
            print(f"ERROR: no detection pass for run {run_id}. Run 'detect' first.", file=sys.stderr)
            return 2
        report = build_finding_candidates(db, run_id, detection_id=det["detection_id"])
    finally:
        db.close()

    candidates = report["candidates"]
    actual_keys = {finding_key(c): c for c in candidates}

    expected: dict[str, set] = {}
    for rule_id, items in fixture["expected_findings"].items():
        expected[rule_id] = {(rule_id, *tuple(item["key"])) for item in items}

    print("=" * 72)
    print("PHASE 3 FINDING GROUND-TRUTH VALIDATION")
    print("=" * 72)
    print(f"run_id       : {run_id}")
    print(f"detection_id : {det['detection_id']}")
    print(f"provenance   : {fixture['provenance']}")
    print(f"candidates   : {len(candidates)}")
    print("")

    all_ok = True
    total_tp = total_fp = total_fn = 0
    for rule_id in sorted(expected):
        exp = expected[rule_id]
        act = {k for k in actual_keys if k[0] == rule_id}
        tp = exp & act
        fp = act - exp
        fn = exp - act
        total_tp += len(tp); total_fp += len(fp); total_fn += len(fn)
        precision = len(tp) / (len(tp) + len(fp)) if (tp or fp) else 1.0
        recall = len(tp) / (len(tp) + len(fn)) if (tp or fn) else 1.0
        status = "OK" if not fp and not fn else "DEVIATION"
        print(f"{rule_id:<6} expected={len(exp):<3} found={len(act):<3} "
              f"TP={len(tp):<3} FP={len(fp):<3} FN={len(fn):<3} "
              f"precision={precision:.3f} recall={recall:.3f}  [{status}]")
        for k in sorted(fp):
            print(f"      FP: {k}")
        for k in sorted(fn):
            print(f"      FN: {k}")
        if fp or fn:
            all_ok = False

    print("")
    print("ZERO-FINDINGS RULES (must produce no candidates in this collection)")
    for rule_id in fixture.get("expect_zero_findings_rules", []):
        got = [k for k in actual_keys if k[0] == rule_id]
        print(f"  {rule_id:<6}: {'OK (0)' if not got else 'DEVIATION: ' + str(got)}")
        if got:
            all_ok = False

    print("")
    print("BOUNDS / CLASSIFICATION")
    for rule_id, bounds in fixture.get("bounds", {}).items():
        got = [c for c in candidates if c["rule_id"] == rule_id]
        n = len(got)
        in_bounds = bounds["min"] <= n <= bounds["max"]
        sev_ok = all(c["severity"] == bounds["severity"] for c in got)
        conf_ok = all(c["confidence"] == bounds["confidence"] for c in got)
        print(f"  {rule_id:<6}: count={n} (expected {bounds['min']}..{bounds['max']}) "
              f"severity_ok={sev_ok} confidence_ok={conf_ok}  "
              f"[{'OK' if (in_bounds and sev_ok and conf_ok) else 'DEVIATION'}]")
        if not (in_bounds and sev_ok and conf_ok):
            all_ok = False

    precision = total_tp / (total_tp + total_fp) if (total_tp + total_fp) else 1.0
    recall = total_tp / (total_tp + total_fn) if (total_tp + total_fn) else 1.0
    print("")
    print(f"OVERALL  TP={total_tp}  FP={total_fp}  FN={total_fn}  "
          f"precision={precision:.3f}  recall={recall:.3f}")
    print("")
    print("RESULT:", "ALL DEVELOPER-REVIEWED CHECKS PASS" if all_ok
          else "DEVIATIONS PRESENT (see above)")
    print("NOTE: this is a developer-reviewed sample, not independent engineer "
          "validation, and does not prove the absence of undetected issues.")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
