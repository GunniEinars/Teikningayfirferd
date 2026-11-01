"""CORE-Q1: validate the termination-corroborated annotation spans (read-only).

For every persisted annotation, recompute the measured extent from the recorded
termination segments and compare it with the printed value at the assigned
declared scale. This is an independent re-computation from the persisted source
evidence, not a re-run of the detector.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

MM_PER_PT = 25.4 / 72.0
TOL = 0.02


def end_coordinate(end: dict, orientation: str) -> float | None:
    segment = end.get("segment") or {}
    try:
        if end.get("kind") == "extension_line":
            if orientation == "H":
                return float(segment["x0"]) if abs(segment["x1"] - segment["x0"]) < 0.6 else None
            return float(segment["y0"]) if abs(segment["y1"] - segment["y0"]) < 0.6 else None
        return (
            (float(segment["x0"]) + float(segment["x1"])) / 2.0
            if orientation == "H"
            else (float(segment["y0"]) + float(segment["y1"])) / 2.0
        )
    except (KeyError, TypeError, ValueError):
        return None


def main(db_path: str) -> dict:
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    out = {
        "total_annotations": 0,
        "corrected": 0,
        "corrected_supported": 0,
        "corrected_supported_scale_agrees": 0,
        "corrected_supported_boundary_matches_termination": 0,
        "corrected_supported_max_abs_span_error_pt": 0.0,
        "corrected_not_supported": 0,
        "uncorrected_supported": 0,
        "uncorrected_supported_scale_agrees": 0,
        "corrected_not_supported_reasons": {},
        "corrected_by_scale": {},
        "corrected_by_end_kind": {},
    }
    reasons: dict[str, int] = {}
    scales: dict[str, int] = {}
    kinds: dict[str, int] = {}
    for row in db.execute("SELECT * FROM dimension_annotations"):
        out["total_annotations"] += 1
        try:
            payload = json.loads(row["termination_json"] or "{}")
        except ValueError:
            payload = {}
        basis = str(payload.get("boundary_basis") or "")
        if basis != "dimension_line_termination":
            if row["status"] == "supported":
                out["uncorrected_supported"] += 1
                if int(row["scale_agreement"] or 0):
                    out["uncorrected_supported_scale_agrees"] += 1
            continue
        out["corrected"] += 1
        ends = [e for e in (payload.get("ends") or []) if e]
        kinds[",".join(sorted(str(e.get("kind")) for e in ends))] = (
            kinds.get(",".join(sorted(str(e.get("kind")) for e in ends)), 0) + 1
        )
        orientation = str(payload.get("coordinate_orientation") or row["orientation"])
        scale = row["declared_scale_denominator"]
        scales[str(scale)] = scales.get(str(scale), 0) + 1
        if row["status"] != "supported":
            out["corrected_not_supported"] += 1
            reason = str(row["reason"] or "")[:90]
            reasons[reason] = reasons.get(reason, 0) + 1
            continue
        out["corrected_supported"] += 1
        if int(row["scale_agreement"] or 0):
            out["corrected_supported_scale_agrees"] += 1
        coords = [end_coordinate(e, orientation) for e in ends]
        if len(coords) == 2 and all(c is not None for c in coords):
            lo, hi = sorted(coords)
            if (
                abs(lo - min(float(row["boundary0"]), float(row["boundary1"]))) < 0.05
                and abs(hi - max(float(row["boundary0"]), float(row["boundary1"]))) < 0.05
            ):
                out["corrected_supported_boundary_matches_termination"] += 1
        if scale:
            expected = float(row["printed_value"]) / (int(scale) * MM_PER_PT)
            error = abs(float(row["span_pt"]) - expected)
            out["corrected_supported_max_abs_span_error_pt"] = max(
                out["corrected_supported_max_abs_span_error_pt"], round(error, 4)
            )
    out["corrected_not_supported_reasons"] = dict(
        sorted(reasons.items(), key=lambda item: -item[1])[:6]
    )
    out["corrected_by_scale"] = dict(sorted(scales.items()))
    out["corrected_by_end_kind"] = dict(sorted(kinds.items()))
    return out


if __name__ == "__main__":
    payload = main(sys.argv[1])
    out = Path(sys.argv[2])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    print(json.dumps(payload, indent=1))
