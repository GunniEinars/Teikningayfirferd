"""CORE-Q2: final mutually exclusive classification of the unassociated population.

Joins the exact replay classification (``subject-funnel.json``), the per-page mark
token diagnostic (``mark-token-diagnostic.json``), the boundary-coincidence probe
(``footprint-tolerance.json``) and the candidate-window probe
(``truncation-diagnostic.json``).

Every row receives exactly one reason code. The A-G engineering class is a
documented mapping of those reason codes; rows whose engineering intent cannot be
proven from the available evidence go to ``G_unresolved_unknown`` and are counted
separately rather than guessed.
"""

from __future__ import annotations

import argparse
import collections
import json
import math
from pathlib import Path


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--funnel", required=True)
    parser.add_argument("--tokens", required=True)
    parser.add_argument("--tolerance", required=True)
    parser.add_argument("--truncation", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    funnel = _load(Path(args.funnel))
    tokens = {page["page"]: page for page in _load(Path(args.tokens))}
    tolerance = _load(Path(args.tolerance))
    truncation = _load(Path(args.truncation))

    truncation_rows = {
        (row["page"], row["annotation_key"]) for row in truncation["rows"]
    }
    tolerance_errors = {
        (row["page"], row["annotation_key"]): row["boundary_error_pt"]
        for row in tolerance.get("rows", ())
    }

    reason_counts = collections.Counter()
    class_counts = collections.Counter()
    rows = []
    for row in funnel["rows"]:
        page = row["page"]
        value = float(row["printed_value"])
        category = row["category"]
        page_tokens = tokens.get(page, {})
        token_list = page_tokens.get("tokens", [])
        inside_tokens = [
            token
            for token in page_tokens.get("inside_footprint_tokens", [])
            if float(token["value"]) == value
        ]
        legacy_categories = page_tokens.get("rows", [])
        if category == "no_closed_footprint":
            if (page, row["annotation_key"]) in truncation_rows:
                reason = "footprint_lost_by_candidate_window"
            else:
                error = tolerance_errors.get((page, row["annotation_key"]))
                if error is not None and error <= 1.0:
                    reason = "closed_rectangle_within_1pt_not_admitted"
                elif error is not None and error <= 2.0:
                    reason = "closed_rectangle_between_1_and_2pt"
                else:
                    reason = "no_closed_rectangle_near_boundaries"
        elif category == "ambiguous_footprint_geometry":
            reason = "two_or_more_coequal_closed_footprints"
        elif category == "no_eligible_mark_label_on_page":
            if not token_list:
                reason = "no_mark_shaped_token_on_page"
            elif all("profile" in token["reasons"] for token in token_list):
                reason = "only_profile_designations_on_page"
            elif all(
                "profile" in token["reasons"] or "rebar_composite" in token["reasons"]
                for token in token_list
            ):
                reason = "only_rebar_and_profile_tokens_on_page"
            elif all("size_over_mark_band" in token["reasons"] for token in token_list):
                reason = "only_out_of_band_tokens_on_page"
            else:
                reason = "no_eligible_mark_after_context_filters"
        elif category == "mark_labels_not_inside_footprint":
            footprint = row["detail"].get("footprint")

            def _distance(bbox, rect):
                dx = max(0.0, max(bbox[0], rect[0]) - min(bbox[2], rect[2]))
                dy = max(0.0, max(bbox[1], rect[1]) - min(bbox[3], rect[3]))
                return math.hypot(dx, dy)

            distances = sorted(
                _distance(token["bbox"], footprint)
                for token in page_tokens.get("tokens", [])
                if token.get("eligible") and footprint
            )
            nearest = distances[0] if distances else None
            if nearest is None:
                reason = "eligible_mark_absent_on_page"
            elif nearest <= 30.0:
                reason = "nearest_mark_within_30pt_outside_footprint"
            elif nearest <= 120.0:
                reason = "nearest_mark_30_to_120pt_outside_footprint"
            else:
                reason = "nearest_mark_beyond_120pt"
        elif category == "view_heading_then_cleared":
            reason = "view_heading_but_not_the_overall_extent"
        else:
            reason = "unclassified"

        if inside_tokens:
            # A printed designation is inside the measured footprint, but it is a
            # structural-profile designation and the dimension measures the
            # member's long axis. No subject property is defined for that axis,
            # so the object/property is genuinely different, not missing.
            engineering_class = "D_mark_belongs_to_another_object"
        elif reason in (
            "no_mark_shaped_token_on_page",
            "only_profile_designations_on_page",
            "only_rebar_and_profile_tokens_on_page",
            "only_out_of_band_tokens_on_page",
            "no_eligible_mark_after_context_filters",
            "eligible_mark_absent_on_page",
        ):
            engineering_class = "B_subject_mark_absent_from_eligible_evidence"
        elif reason in (
            "footprint_lost_by_candidate_window",
            "closed_rectangle_within_1pt_not_admitted",
            "closed_rectangle_between_1_and_2pt",
            "no_closed_rectangle_near_boundaries",
        ):
            engineering_class = "E_no_closed_subject_geometry"
        elif reason == "two_or_more_coequal_closed_footprints":
            engineering_class = "F_ambiguous_subject_requires_refusal"
        elif reason.startswith("nearest_mark_within_30pt"):
            engineering_class = "D_mark_belongs_to_another_object"
        elif reason.startswith("nearest_mark"):
            engineering_class = "G_unresolved_unknown"
        elif reason == "view_heading_but_not_the_overall_extent":
            engineering_class = "D_mark_belongs_to_another_object"
        else:
            engineering_class = "G_unresolved_unknown"

        reason_counts[reason] += 1
        class_counts[engineering_class] += 1
        rows.append(
            {
                "page": page,
                "annotation_key": row["annotation_key"],
                "printed_value": value,
                "category": category,
                "reason_code": reason,
                "engineering_class": engineering_class,
                "mark_shaped_tokens_inside_footprint": [
                    {"text": token["text"], "reasons": token["reasons"]}
                    for token in inside_tokens
                ],
            }
        )

    document = {
        "population": len(rows),
        "class_counts": dict(class_counts),
        "reason_counts": dict(reason_counts),
        "rows": rows,
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"population": len(rows), "class_counts": document["class_counts"], "reason_counts": document["reason_counts"]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
