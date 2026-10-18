"""Score provisional reviewer labels against the annotation engine.

The input labels may be produced by a developer or software reviewer. They are
NOT qualified-engineer approval. This tool therefore reports "provisional
agreement" for the labelled subset and never calls it professional accuracy.

Definitions (only for cases with a decisive label):

* source positive: ``source_valid_dimension == "yes"``
* engine positive: persisted ``status == "supported"``
* true positive: source positive AND engine positive AND decision ``confirm``
* false positive: engine positive AND (source negative OR decision reject/correct)
* false negative: source positive AND engine negative
* true negative: source negative AND engine negative
* unsure labels are excluded from every metric

Sampling is stratified and is not a prevalence sample, so precision/recall
describe the labelled case set, not the whole drawing population.
"""

from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path
from typing import Any


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _score(
    cases: list[dict[str, Any]], labels: dict[str, Any]
) -> dict[str, Any]:
    per_category: dict[str, collections.Counter[str]] = {}
    overall: collections.Counter[str] = collections.Counter()
    disagreements: list[dict[str, Any]] = []
    for case in cases:
        label = labels.get(case["case_id"])
        if not label:
            overall["unlabelled"] += 1
            continue
        source = label.get("source_valid_dimension")
        decision = label.get("reviewer_label")
        if source not in ("yes", "no") or decision not in (
            "confirm", "correct", "reject"
        ):
            overall["unsure_or_incomplete"] += 1
            continue
        source_positive = source == "yes"
        engine_positive = case.get("engine_status") == "supported"
        if engine_positive and source_positive and decision == "confirm":
            outcome = "tp"
        elif engine_positive:
            outcome = "fp"
        elif source_positive:
            outcome = "fn"
        else:
            outcome = "tn"
        category = str(case.get("category") or "unknown")
        per_category.setdefault(category, collections.Counter())[outcome] += 1
        overall[outcome] += 1
        if outcome in ("fp", "fn"):
            disagreements.append(
                {
                    "case_id": case["case_id"],
                    "category": category,
                    "pdf_rel_path": case["pdf_rel_path"],
                    "printed_text": case["printed_text"],
                    "engine_status": case.get("engine_status"),
                    "engine_view_assignment": case.get("engine_view_assignment"),
                    "engine_scale": case.get("declared_scale_denominator"),
                    "source_valid_dimension": source,
                    "reviewer_label": decision,
                    "reviewer_correction": {
                        "value": label.get("correction_value"),
                        "scale": label.get("correction_scale"),
                        "view": label.get("correction_view"),
                    },
                    "notes": label.get("notes"),
                    "outcome": outcome,
                }
            )

    def metrics(counter: collections.Counter[str]) -> dict[str, Any]:
        tp, fp, fn, tn = (counter.get(key, 0) for key in ("tp", "fp", "fn", "tn"))
        precision = tp / (tp + fp) if (tp + fp) else None
        recall = tp / (tp + fn) if (tp + fn) else None
        return {
            "labelled_decisive": tp + fp + fn + tn,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "precision": round(precision, 4) if precision is not None else None,
            "recall": round(recall, 4) if recall is not None else None,
        }

    return {
        "label_status": "developer_or_software_reviewer_provisional",
        "engineer_confirmed": False,
        "sample_note": (
            "Stratified, non-prevalence sample. Metrics describe the labelled "
            "case set only and must not be reported as qualified-engineer "
            "accuracy or as whole-corpus performance."
        ),
        "overall": metrics(overall),
        "by_category": {
            category: metrics(counter)
            for category, counter in sorted(per_category.items())
        },
        "unlabelled": overall.get("unlabelled", 0),
        "unsure_or_incomplete": overall.get("unsure_or_incomplete", 0),
        "disagreements": disagreements,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", dest="set_path", required=True)
    parser.add_argument("--labels", required=True)
    parser.add_argument("--out", default=None)
    parser.add_argument(
        "--held-out-only",
        action="store_true",
        help="score only cases flagged held_out in the reference set",
    )
    args = parser.parse_args(argv)
    reference = _load(Path(args.set_path).expanduser().resolve())
    labels_doc = _load(Path(args.labels).expanduser().resolve())
    labels = labels_doc.get("labels") or labels_doc
    cases = list(reference.get("cases") or [])
    if args.held_out_only:
        cases = [case for case in cases if case.get("held_out")]
    result = _score(cases, labels)
    result["set_path"] = str(Path(args.set_path).resolve())
    result["labels_path"] = str(Path(args.labels).resolve())
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).expanduser().resolve().write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
