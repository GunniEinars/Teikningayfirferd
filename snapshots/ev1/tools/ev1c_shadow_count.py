"""EV-1C contradiction shadow count (read-only, counts only).

The "contradiction signature" is the state the engine already persists when a
printed dimension value disagrees with its own drawn span and declared scale by
more than the 2 % admission tolerance:

* annotation status is ``ambiguous`` or ``observed``;
* ``candidate_selection`` records exactly one plausible, stable dimension line;
* ``termination_json`` records a dimension line and two real terminations;
* exactly one explicit declared scale is persisted and the unit is millimetres;
* ``measurement_corroboration.status == "contradicted"``.

Everything is read from the engine's own persisted fields; geometry is never
re-derived. This tool answers whether that single-run signature separates a
planted typo from natural ambiguity.

Privacy: counts only. The mutated roots and ledgers under ``%TEMP%`` are read
here but no drawing text is printed or written to the result.

Usage:
    python snapshots/ev1/tools/ev1c_shadow_count.py shadow \
        --inventory snapshots/ev0/inventory.json \
        --out %TEMP%\\kilo\\ev1c\\step4.json

    python snapshots/ev1/tools/ev1c_shadow_count.py shadow \
        --inventory snapshots/ev0/inventory.json \
        --index %TEMP%\\kilo\\ev1c\\index.json \
        --ledger %TEMP%\\kilo\\ev1\\ledger.json \
        --private %TEMP%\\kilo\\ev1c\\labels.json \
        --out %TEMP%\\kilo\\ev1c\\step4.json
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Mapping, Sequence

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import ev1b_harness as harness  # noqa: E402
from bim_engine.storage import Database  # noqa: E402

DB_FILENAME = "bim_review.sqlite3"
_NEAR_PT = 20.0
_SIGNATURE_STATUSES = {"ambiguous", "observed"}
_UNIT_MM = "mm"


# ---------------------------------------------------------------------------
# Pure signature helpers (unit-tested)
# ---------------------------------------------------------------------------


def _json(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return None


def signature_components(row: Mapping[str, Any]) -> dict[str, bool]:
    """Every criterion, so the result can say why a row is or is not a match."""

    evidence = _json(row.get("evidence_json"))
    evidence = evidence if isinstance(evidence, Mapping) else {}
    termination = _json(row.get("termination_json"))
    termination = termination if isinstance(termination, Mapping) else {}
    selection = evidence.get("candidate_selection")
    selection = selection if isinstance(selection, Mapping) else {}
    corroboration = evidence.get("measurement_corroboration")
    corroboration = corroboration if isinstance(corroboration, Mapping) else {}
    declared_scales = evidence.get("declared_scales") or []
    ends = termination.get("ends") or []
    boundaries = termination.get("boundaries") or []
    return {
        "status_ambiguous_or_observed": str(row.get("status") or "") in _SIGNATURE_STATUSES,
        "measurement_contradicted": str(corroboration.get("status") or "") == "contradicted",
        "unique_plausible_line": selection.get("plausible_geometry_count") == 1,
        "geometry_stable": selection.get("geometry_stable") is True,
        "dimension_line": termination.get("dimension_line") is not None,
        "two_real_terminations": len(ends) == 2 and len(boundaries) == 2,
        "one_declared_scale": isinstance(declared_scales, (list, tuple))
        and len(declared_scales) == 1,
        "unit_mm": str(evidence.get("unit") or "") == _UNIT_MM,
        "measured_and_printed_values": corroboration.get("measured_span_mm") is not None
        and corroboration.get("printed_value_mm") is not None,
    }


def carries_signature(row: Mapping[str, Any]) -> bool:
    return all(signature_components(row).values())


def signature_definition() -> dict[str, str]:
    return {
        "status": "ambiguous or observed",
        "geometry": "one plausible, stable dimension line with two real terminations",
        "scale": "exactly one explicit declared scale",
        "unit": "millimetres",
        "value": "measurement_corroboration.status = contradicted (relative error > 0.02)",
        "source": "persisted dimension_annotations fields only; no re-derivation",
    }


def privacy_scan(
    payload: Any, forbidden: Sequence[str] = (), *, max_string: int = 300
) -> dict[str, int]:
    strings: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, str):
            strings.append(value)
        elif isinstance(value, Mapping):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(payload)
    suspicious = [
        text
        for text in strings
        if any(token and token in text for token in forbidden) or len(text) > max_string
    ]
    return {"string_values": len(strings), "suspicious": len(suspicious)}


# ---------------------------------------------------------------------------
# Database reads
# ---------------------------------------------------------------------------


def _open_ro(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{Path(path)}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _latest_run(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        "SELECT run_id FROM runs ORDER BY created_at DESC, rowid DESC LIMIT 1"
    ).fetchone()
    return str(row[0]) if row else None


def annotation_rows(conn: sqlite3.Connection, run_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT annotation_key, page_uid, text_bbox_json, printed_text, status, "
        "evidence_json, termination_json FROM dimension_annotations WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    return [
        {
            "annotation_key": str(row["annotation_key"]),
            "page_uid": str(row["page_uid"]),
            "text_bbox": _json(row["text_bbox_json"]),
            "printed_text": str(row["printed_text"] or ""),
            "status": str(row["status"] or ""),
            "evidence_json": row["evidence_json"],
            "termination_json": row["termination_json"],
        }
        for row in rows
    ]


def page_count(conn: sqlite3.Connection, run_id: str) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM run_pages WHERE run_id = ?", (run_id,)
    ).fetchone()
    return int(row[0]) if row else 0


def _inventory_entries(path: Path) -> dict[str, dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return {str(entry.get("family")): dict(entry) for entry in payload.get("families", [])}


def _box(value: Any) -> list[float] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    try:
        box = [float(item) for item in value]
    except (TypeError, ValueError):
        return None
    return box if box[2] > box[0] and box[3] > box[1] else None


def _distance(left: Sequence[float], right: Sequence[float]) -> float:
    dx = max(right[0] - left[2], 0.0, left[0] - right[2])
    dy = max(right[1] - left[3], 0.0, left[1] - right[3])
    return (dx * dx + dy * dy) ** 0.5


def near_annotation(
    rows: Sequence[Mapping[str, Any]],
    page_uid: str,
    new_text: str,
    box: Sequence[float],
) -> Mapping[str, Any] | None:
    best: tuple[float, Mapping[str, Any]] | None = None
    for row in rows:
        if str(row.get("page_uid")) != page_uid:
            continue
        candidate = _box(row.get("text_bbox"))
        if candidate is None:
            continue
        distance = _distance(candidate, [float(value) for value in box])
        if distance > _NEAR_PT:
            continue
        exact = str(row.get("printed_text") or "").strip() == str(new_text).strip()
        score = distance if not exact else -1.0
        if best is None or score < best[0]:
            best = (score, row)
    return best[1] if best else None


# ---------------------------------------------------------------------------
# Counting
# ---------------------------------------------------------------------------


def unmutated_counts(inventory_path: Path) -> dict[str, Any]:
    inventory = _inventory_entries(inventory_path)
    families: list[dict[str, Any]] = []
    totals = Counter()
    status_totals: Counter[str] = Counter()
    for family, entry in sorted(inventory.items()):
        data_root = entry.get("data_root")
        if not entry.get("indexed") or not data_root:
            continue
        database_path = Path(str(data_root)) / DB_FILENAME
        if not database_path.exists():
            continue
        conn = _open_ro(database_path)
        try:
            run_id = _latest_run(conn)
            if run_id is None:
                continue
            rows = annotation_rows(conn, run_id)
            pages = page_count(conn, run_id)
        finally:
            conn.close()
        if not rows:
            continue
        statuses = Counter(str(row.get("status") or "unknown") for row in rows)
        signature = sum(1 for row in rows if carries_signature(row))
        refused_contradicted = sum(
            1
            for row in rows
            if str(row.get("status")) == "refused"
            and str(
                (_json(row.get("evidence_json")) or {}).get(
                    "measurement_corroboration", {}
                ).get("status")
            )
            == "contradicted"
        )
        block = {
            "family": family,
            "pages": pages,
            "annotations": len(rows),
            "ambiguous": int(statuses.get("ambiguous", 0)),
            "observed": int(statuses.get("observed", 0)),
            "signature": signature,
            "signature_per_100_sheets": round(signature / pages * 100.0, 3)
            if pages
            else None,
            "refused_contradicted_not_in_signature": refused_contradicted,
        }
        families.append(block)
        totals["pages"] += pages
        totals["annotations"] += len(rows)
        totals["ambiguous"] += int(statuses.get("ambiguous", 0))
        totals["observed"] += int(statuses.get("observed", 0))
        totals["signature"] += signature
        totals["refused_contradicted_not_in_signature"] += refused_contradicted
        status_totals.update(statuses)
    return {
        "definition": signature_definition(),
        "families": families,
        "totals": {
            "families": len(families),
            "pages": int(totals["pages"]),
            "annotations": int(totals["annotations"]),
            "ambiguous": int(totals["ambiguous"]),
            "observed": int(totals["observed"]),
            "signature": int(totals["signature"]),
            "signature_per_100_sheets": round(
                totals["signature"] / totals["pages"] * 100.0, 3
            )
            if totals["pages"]
            else None,
            "refused_contradicted_not_in_signature": int(
                totals["refused_contradicted_not_in_signature"]
            ),
            "by_status": {key: int(value) for key, value in sorted(status_totals.items())},
        },
    }


def _private_labels(path: Path) -> list[dict[str, Any]]:
    return list(json.loads(Path(path).read_text(encoding="utf-8")).get("labels", []))


def _plans(path: Path) -> dict[str, dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return {
        str(plan.get("mutation_id")): dict(plan)
        for family in payload.get("families", [])
        for plan in family.get("plans", [])
    }


def _page_map(conn: sqlite3.Connection, run_id: str) -> dict[tuple[str, int], str]:
    rows = conn.execute(
        "SELECT rp.page_uid, rp.page_index, rf.rel_path "
        "FROM run_pages rp JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.run_id = ?",
        (run_id,),
    ).fetchall()
    return {
        (str(row["rel_path"]), int(row["page_index"])): str(row["page_uid"])
        for row in rows
    }


def mutated_counts(
    index_path: Path, ledger_path: Path, private_path: Path
) -> dict[str, Any]:
    index = json.loads(Path(index_path).read_text(encoding="utf-8"))["index"]
    plans = _plans(ledger_path)
    labels = {item["mutation_id"]: item for item in _private_labels(private_path)}
    applicable = 0
    signature = 0
    no_signature = 0
    not_applicable = 0
    by_class: dict[str, Counter[str]] = defaultdict(Counter)
    by_measurement: Counter[str] = Counter()
    by_signature_status: Counter[str] = Counter()
    noise_signature = 0
    noise_pages = 0
    mutated_keys_total = 0

    for batch in index:
        if batch.get("error"):
            continue
        data_root = Path(str(batch["mutated_data"]))
        if not (data_root / DB_FILENAME).exists():
            continue
        conn = _open_ro(data_root / DB_FILENAME)
        try:
            run_id = batch.get("mutated_run") or _latest_run(conn)
            if not run_id:
                continue
            page_map = _page_map(conn, str(run_id))
            rows = annotation_rows(conn, str(run_id))
            pages = page_count(conn, str(run_id))
            noise_pages += pages
            mutated_keys: set[str] = set()
            for mutation_id in batch.get("selected", []):
                label = labels.get(str(mutation_id)) or {}
                if not label.get("outside_tolerance") or label.get("ev1b_status") != "MISSED":
                    continue
                plan = plans.get(str(mutation_id))
                if plan is None:
                    continue
                applicable += 1
                page_uid = page_map.get((str(plan["rel_path"]), int(plan["page_index"])))
                nearby = (
                    near_annotation(rows, page_uid, str(plan.get("new_text")), plan["bbox"])
                    if page_uid
                    else None
                )
                if nearby is None:
                    not_applicable += 1
                    by_class[str(plan.get("class_name"))]["no_dimension_annotation"] += 1
                    continue
                mutated_keys.add(str(nearby["annotation_key"]))
                evidence = _json(nearby.get("evidence_json")) or {}
                corroboration = evidence.get("measurement_corroboration") or {}
                measurement = str(corroboration.get("status") or "absent")
                by_measurement[measurement] += 1
                if carries_signature(nearby):
                    signature += 1
                    by_class[str(plan.get("class_name"))]["signature"] += 1
                else:
                    no_signature += 1
                    by_class[str(plan.get("class_name"))]["no_signature"] += 1
                by_signature_status[str(nearby.get("status") or "unknown")] += 1
            mutated_keys_total += len(mutated_keys)
            noise_signature += sum(
                1
                for row in rows
                if str(row["annotation_key"]) not in mutated_keys
                and carries_signature(row)
            )
        finally:
            conn.close()

    return {
        "applicable_outside_tolerance_misses": applicable,
        "signature": signature,
        "no_signature": no_signature,
        "not_applicable_no_dimension_annotation": not_applicable,
        "signature_recall": round(signature / applicable, 3) if applicable else None,
        "by_class": {
            name: {key: int(value) for key, value in sorted(counter.items())}
            for name, counter in sorted(by_class.items())
        },
        "mutated_annotation_measurement_status": {
            key: int(value) for key, value in sorted(by_measurement.items())
        },
        "mutated_annotation_status": {
            key: int(value) for key, value in sorted(by_signature_status.items())
        },
        "mutated_annotations_examined": mutated_keys_total,
        "noise_in_mutated_runs": {
            "signature": noise_signature,
            "pages": noise_pages,
            "signature_per_100_sheets": round(noise_signature / noise_pages * 100.0, 3)
            if noise_pages
            else None,
        },
    }


def combine(
    inventory_path: Path,
    out_path: Path,
    index_path: Path | None = None,
    ledger_path: Path | None = None,
    private_path: Path | None = None,
) -> dict[str, Any]:
    unmutated = unmutated_counts(inventory_path)
    payload: dict[str, Any] = {
        "step": "4_contradiction_shadow",
        "note": "Counts only.",
        "definition": unmutated["definition"],
        "unmutated": {
            "families": unmutated["families"],
            "totals": unmutated["totals"],
        },
    }
    if index_path and ledger_path and private_path:
        payload["mutated"] = mutated_counts(index_path, ledger_path, private_path)
        noise_per_100 = payload["mutated"]["noise_in_mutated_runs"]["signature_per_100_sheets"]
        payload["separable_from_natural_ambiguity"] = bool(
            unmutated["totals"]["signature"] == 0
        )
        payload["separability_basis"] = {
            "unmutated_signature": unmutated["totals"]["signature"],
            "unmutated_pages": unmutated["totals"]["pages"],
            "unmutated_signature_per_100_sheets": unmutated["totals"][
                "signature_per_100_sheets"
            ],
            "mutated_run_noise_per_100_sheets": noise_per_100,
            "rule": "separable only if the signature never occurs on unmutated sheets",
        }
    payload["privacy"] = privacy_scan(payload)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8"
    )
    return payload




def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    shadow = sub.add_parser("shadow", help="Count the signature on unmutated and mutated runs.")
    shadow.add_argument("--inventory", required=True)
    shadow.add_argument("--index", default=None)
    shadow.add_argument("--ledger", default=None)
    shadow.add_argument("--private", default=None)
    shadow.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.command != "shadow":
        return 2
    payload = combine(
        Path(args.inventory),
        Path(args.out),
        Path(args.index) if args.index else None,
        Path(args.ledger) if args.ledger else None,
        Path(args.private) if args.private else None,
    )
    print(
        json.dumps(
            {
                "unmutated_signature": payload["unmutated"]["totals"]["signature"],
                "unmutated_pages": payload["unmutated"]["totals"]["pages"],
                "mutated": payload.get("mutated", {}).get("signature"),
                "separable": payload.get("separable_from_natural_ambiguity"),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
