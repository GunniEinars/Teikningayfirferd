"""Audit persisted G4C geometric-subject evidence against native source primitives.

For every stage-D annotation in a disposable re-indexed database, verify:

* the printed value text exists on the page;
* every recorded termination segment exists in ``page_geometry``;
* a collinear dimension-line stroke spans the recorded boundaries;
* ``span_pt × (25.4/72) × denominator`` reproduces the printed value;
* the annotation has an explicit view and a stable value-independent identity.

It also reports identity collisions (same geometric span, different printed
values) and stage-E semantic bindings. It writes aggregate counts only.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.storage import Database  # noqa: E402

WORK = Path(os.environ.get("BIM_G4C_WORK_ROOT", r"C:\Users\goe\AppData\Local\Temp\kilo\generalization_4c\reindex"))
OUT = REPO / "snapshots" / "generalization_4c" / "audit-subject-evidence.json"
MM_PER_PT = 25.4 / 72.0


def _segments(primitives):
    out = []
    for primitive in primitives:
        if primitive.get("k") != "s":
            continue
        try:
            out.append(
                (
                    float(primitive["x0"]),
                    float(primitive["y0"]),
                    float(primitive["x1"]),
                    float(primitive["y1"]),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _segment_exists(segments, x0, y0, x1, y1, tolerance=0.8):
    def close(a, b):
        return abs(a - b) <= tolerance

    for sx0, sy0, sx1, sy1 in segments:
        if (close(sx0, x0) and close(sy0, y0) and close(sx1, x1) and close(sy1, y1)) or (
            close(sx0, x1) and close(sy0, y1) and close(sx1, x0) and close(sy1, y0)
        ):
            return True
    return False


def _line_exists(segments, orientation, line, low, high, tolerance=0.8):
    for x0, y0, x1, y1 in segments:
        if orientation == "H":
            if abs(y0 - line) <= tolerance and abs(y1 - line) <= tolerance:
                lo, hi = sorted((x0, x1))
                if lo <= low + tolerance and hi >= high - tolerance:
                    return True
        else:
            if abs(x0 - line) <= tolerance and abs(x1 - line) <= tolerance:
                lo, hi = sorted((y0, y1))
                if lo <= low + tolerance and hi >= high - tolerance:
                    return True
    return False


def main() -> int:
    families = []
    for case_dir in sorted(p for p in WORK.iterdir() if p.is_dir()):
        db_path = case_dir / "bim_review.sqlite3"
        if not db_path.exists():
            continue
        db = Database(str(db_path))
        try:
            texts: dict[str, list[sqlite3.Row]] = defaultdict(list)
            for row in db.conn.execute("SELECT page_uid, text, x0, y0, x1, y1 FROM text_spans"):
                texts[row["page_uid"]].append(row)
            geometry: dict[str, list] = {}

            def primitives(page_uid):
                if page_uid not in geometry:
                    geometry[page_uid] = _segments(db.get_page_geometry(page_uid))
                return geometry[page_uid]

            counts: Counter = Counter()
            identities: dict[str, set] = defaultdict(set)
            identity_pages: dict[str, set] = defaultdict(set)
            for row in db.conn.execute("SELECT * FROM dimension_annotations"):
                try:
                    evidence = json.loads(row["evidence_json"] or "{}")
                except ValueError:
                    continue
                subject = evidence.get("geometric_subject") or {}
                if subject.get("stage") != "D":
                    continue
                counts["stage_d"] += 1
                term = json.loads(row["termination_json"] or "{}")
                value = row["printed_value"]
                spans = texts.get(row["page_uid"], [])
                counts["printed_text_found"] += int(
                    any(str(int(value)) in (span["text"] or "") for span in spans)
                )
                segments = primitives(row["page_uid"])
                ends = [end for end in (term.get("ends") or []) if end]
                found = 0
                for end in ends:
                    segment = end.get("segment") or {}
                    try:
                        ok = _segment_exists(
                            segments,
                            float(segment["x0"]),
                            float(segment["y0"]),
                            float(segment["x1"]),
                            float(segment["y1"]),
                        )
                    except (KeyError, TypeError, ValueError):
                        ok = False
                    found += int(ok)
                counts[f"terminations_found_{found}_of_2"] += 1
                orientation = term.get("coordinate_orientation") or term.get("orientation")
                line = term.get("dimension_line")
                boundaries = term.get("boundaries") or []
                if line is not None and len(boundaries) == 2 and orientation in ("H", "V"):
                    low, high = sorted(float(v) for v in boundaries)
                    counts["dimension_line_found"] += int(
                        _line_exists(segments, orientation, float(line), low, high)
                    )
                denominator = row["declared_scale_denominator"]
                span = row["span_pt"]
                if denominator and span and value:
                    measured = float(span) * MM_PER_PT * int(denominator)
                    if abs(measured - float(value)) / float(value) <= 0.02:
                        counts["value_span_agreement"] += 1
                counts["explicit_view"] += int(bool(row["view_key"]))
                geometric = subject.get("geometric_subject") or {}
                key = geometric.get("identity_key")
                if key:
                    identities[key].add(value)
                    identity_pages[key].add(row["page_uid"])
                semantic = subject.get("semantic_subject")
                if isinstance(semantic, dict) and semantic.get("value_independent"):
                    counts["semantic_stage_e"] += 1
            collisions = {
                key: sorted(values)
                for key, values in identities.items()
                if len(values) > 1
            }
            families.append(
                {
                    "case": case_dir.name,
                    "counts": dict(sorted(counts.items())),
                    "identity_collisions_same_span_different_value": len(collisions),
                    "duplicate_annotations_same_identity": sum(
                        1 for values in identities.values() if len(values) >= 1
                    ),
                }
            )
            print(case_dir.name, dict(sorted(counts.items())), "collisions", len(collisions))
        finally:
            db.close()
    payload = {
        "schema_version": "1.0.0",
        "mm_per_pt": MM_PER_PT,
        "families": families,
        "notes": [
            "Counts are source audits of persisted evidence, not new truth labels.",
            "A stage-D annotation must reproduce its printed value at its declared view scale.",
            "Termination and dimension-line segments must exist in the preserved native geometry.",
        ],
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
