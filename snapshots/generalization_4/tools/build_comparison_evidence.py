"""Build GENERALIZATION_4_COMPARISON_EVIDENCE.json from the read-only audits.

This merges ``measurements.json`` (every same-value candidate pair and its
blocking stage) with ``candidate_refusals.json`` (the reproduced reason each
candidate class fails). It never admits a comparison; the output asserts zero
admitted comparisons and records the traceable evidence location for each
refusal.
"""

from __future__ import annotations

import argparse
import json
import os
from collections import Counter


def _load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measurements", required=True)
    parser.add_argument("--refusals", required=True)
    parser.add_argument("--duplicate-proof", required=True)
    parser.add_argument("--duplicate-scan", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    measurements = _load(args.measurements)
    refusals = _load(args.refusals)
    duplicate_proof = _load(args.duplicate_proof)
    duplicate_scan = _load(args.duplicate_scan)

    pairs = []
    for case_id, pair in (
        (item["case_id"], item)
        for item in measurements.get("same_value_cross_page_pairs", [])
    ):
        pairs.append(
            {
                "case_id": case_id,
                "printed_value": pair["value"],
                "engineering_orientation": pair["orientation"],
                "admitted": False,
                "refusal_stage": "engineering_identity",
                "reason": pair["refusal"],
                "source_evidence": {
                    "page_uid": pair["source"]["page_uid"],
                    "annotation_key": pair["source"]["annotation_key"],
                    "view_key": pair["source"]["view_key"],
                    "identity": pair["source"]["identity"],
                },
                "target_evidence": {
                    "page_uid": pair["target"]["page_uid"],
                    "annotation_key": pair["target"]["annotation_key"],
                    "view_key": pair["target"]["view_key"],
                    "identity": pair["target"]["identity"],
                },
            }
        )

    same_page = []
    for case_id, case in refusals.get("cases", {}).items():
        for group in case.get("same_value_groups", []):
            same_page.append(
                {
                    "case_id": case_id,
                    "page_uid": case.get("page_uid"),
                    "printed_value": group["printed_value"],
                    "occurrences": group["occurrences"],
                    "view_keys": group["view_keys"],
                    "admitted": False,
                    "refusal_stage": (
                        "view_authority" if group["same_view"] else "engineering_identity"
                    ),
                    "reason": group["refusal"],
                    "source_page_sha256": None,
                }
            )

    stage_counts = Counter(pair["refusal_stage"] for pair in pairs)
    stage_counts.update(
        Counter(item["refusal_stage"] for item in same_page)
    )
    comparator_level = duplicate_proof.get("comparisons", [])
    output = {
        "schema_version": "1.0.0",
        "scope": "GENERALIZATION-4 new engineering comparison evidence",
        "admission_rule": (
            "Reuse skill_dimension.compare_dimension_pairs. A comparison requires "
            "the same value-independent engineering subject identity, qualified "
            "units/direction and an admitted relationship. A shared printed value "
            "is never identity."
        ),
        "summary": {
            "admitted_at_comparator_level": duplicate_scan.get("summary", {}).get(
                "admitted_equal", 0
            ),
            "admitted_at_comparator_level_different": duplicate_scan.get(
                "summary", {}
            ).get("admitted_different", 0),
            "integrated_in_production": False,
            "cross_page_candidate_pairs": len(pairs),
            "same_page_same_value_candidates": len(same_page),
            "refusals_by_stage": dict(stage_counts),
            "status": "comparator-level proven; production integration blocked",
        },
        "admitted_comparisons": [],
        "admitted_at_comparator_level": comparator_level,
        "duplicate_layout_scan": duplicate_scan,
        "integrated_in_production": False,
        "production_blocker": (
            "The production identity layer persists both duplicate-submission "
            "pages as identity_source=none even though their native title blocks "
            "carry the same printed project number and drawing title, and no "
            "production correspondence adapter supplies the layout identity to "
            "the comparison run. The comparator itself admits the pair; the "
            "application does not yet."
        ),
        "refused_cross_page_candidates": pairs,
        "refused_same_page_candidates": same_page,
        "reproduced_candidate_refusals": refusals.get("cases", {}),
        "conclusion": (
            "One real equal engineering comparison (1445 mm between two archive "
            "submissions of the same drawing) is proven at the unchanged "
            "comparator level. It is not integrated into the running application. "
            "All other same-value candidates are refused: case-USK24030047 page 5 "
            "assigns two sections to one view; case-USK23020107 labels are not "
            "machine-readable; the USK23070155 1350 and 1445 cross-page candidates "
            "were checked, and only the duplicate-submission 1445 pair satisfies "
            "the strict identity conditions. The production milestone therefore "
            "remains blocked at identity resolution and correspondence wiring."
        ),
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(output, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(json.dumps(output["summary"], indent=2))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
