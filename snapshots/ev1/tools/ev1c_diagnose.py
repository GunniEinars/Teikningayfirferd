"""EV-1C diagnosis: engine-confirmed labels, miss reasons, and two new classes.

This is a snapshot measurement tool, not production code. It reuses the EV-1B
harness and classifier unchanged (import, not copy) and writes counts only.

Privacy: the mutation ledger, the derived ledgers and the disposable mutated
roots contain drawing text. They live under ``%TEMP%`` and are never printed or
copied into ``snapshots/ev1/results_1c.json``. Standard output is counts and
bounded class/category names only.

Subcommands
-----------
labels    Step 1: label every EV-1B plan with the engine's completed checks on
          the unmutated disposable run (persisted comparison, R-J6 level check,
          R-J1 chain, R-I1 duplicate extent) and derive the honest denominator.
rerun     Step 2a: re-run only the mutated side (no identity run needed; the
          EV-1B classification is already known) for the batches that contain a
          phase-strict miss or an outside-tolerance miss.
diagnose  Step 2b: replace fallback miss labels with the engine's own persisted
          reason / bounded category.
plant     Step 3: plant R-J1 segment and R-J6 level mutations where the engine
          completed a check unmutated, run the unchanged EV-1B pipeline
          (identity control, two magnitudes) and classify.
assemble  Merge the counts-only step files into ``results_1c.json``.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import ev1b_harness as harness  # noqa: E402
import ev1b_ledger as ledger_tool  # noqa: E402
from bim_engine.dimension_annotations import (  # noqa: E402
    SCALE_AGREEMENT_TOLERANCE,
)
from bim_engine.dimension_chain import (  # noqa: E402
    OUTCOME_CONSISTENT_EXACT,
    _printed_precision_mm as _production_precision_mm,
    _rounding_allowance_mm as _production_rounding_allowance_mm,
    detect_dimension_chains,
)
from bim_engine.duplicate_dimension import detect_duplicate_dimensions  # noqa: E402
from bim_engine.level_consistency import (  # noqa: E402
    LEVEL_CONSISTENCY_RULE_ID,
    detect_level_consistency,
)
from bim_engine.storage import Database  # noqa: E402

DB_FILENAME = "bim_review.sqlite3"
CLASSES = (
    "element_mark_dimension",
    "named_level",
    "property_statement_value",
    "schedule_table_value",
    "chain_member",
    "unlabelled_dimension",
)

#: EV-1B's run-time ``detectable_in_principle`` was phase-strict: a counterpart
#: on ANOTHER sheet. The ledger also labels same-page duplicate structure as
#: detectable; the run used the stricter subset. The reason string lets us
#: reconstruct the 11 strict plans from the preserved ledger without re-guessing.
STRICT_DETECTABILITY_REASONS = frozenset(
    {
        "same_subject_on_another_sheet",
        "same_value_blind_geometry_on_another_sheet",
        "same_chain_identity_on_another_sheet",
        "rank_aligned_level_set_on_another_sheet",
        "same_printed_property_on_another_sheet",
        "same_schedule_property_on_another_sheet",
    }
)

#: The engine's own admission tolerance for "the drawn span agrees with the
#: printed value at the declared scale" (production constant, imported read-only).
#: A one-segment change is admitted only while it stays inside this relative band.
_DIMENSION_TOLERANCE = SCALE_AGREEMENT_TOLERANCE
_LEVEL_TOLERANCE_MM = 5.0
_NEAR_PT = 20.0
_NUMBER_RE = re.compile(r"[+\-]?\d+(?:[.,]\d+)?")

#: EV-1C-F: the three R-J1 magnitudes are derived from the engine's own
#: rounding allowance, not from a hand-picked 1 mm / 3 % pair.
RJ1_WINDOW_LOW_FACTOR = 1.2
RJ1_WINDOW_HIGH_FRACTION = 0.9  # of the admission tolerance -> 1.8 %
RJ1_ABOVE_ADMISSION_FRACTION = 0.04  # 4 % of the segment (inside 3-5 %)


# ---------------------------------------------------------------------------
# Pure helpers (unit-tested on synthetic data)
# ---------------------------------------------------------------------------


def strict_detectable(plan: Mapping[str, Any]) -> bool:
    """Phase-strict detectability: a value-blind counterpart on another sheet."""

    return str(plan.get("detectability_reason") or "") in STRICT_DETECTABILITY_REASONS


def normalise_identity(value: Any) -> str:
    return "".join(str(value or "").split()).upper()


def identity_matches_comparison(identity: Any, tokens: Iterable[str]) -> bool:
    """True when a plan identity names a persisted comparison subject.

    ``TYPELEVEL:<mark>`` is the ledger's spelling; the comparison payload may
    store either ``TYPELEVEL:<mark>`` or the bare mark. An empty identity never
    matches (that was the EV-1B ledger's unlabelled fallback).
    """

    ident = normalise_identity(identity)
    if not ident:
        return False
    token_set = {normalise_identity(token) for token in tokens if token}
    if ident in token_set:
        return True
    if ident.startswith("TYPELEVEL:"):
        core = ident.split(":", 1)[1]
        return bool(core) and core in token_set
    return False


def _json(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return None


def _is_box(value: Any) -> bool:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return False
    try:
        box = [float(item) for item in value]
    except (TypeError, ValueError):
        return False
    return box[2] > box[0] and box[3] > box[1]


def box_distance(left: Sequence[float], right: Sequence[float]) -> float:
    dx = max(right[0] - left[2], 0.0, left[0] - right[2])
    dy = max(right[1] - left[3], 0.0, left[1] - right[3])
    return (dx * dx + dy * dy) ** 0.5


def comparison_tokens(payloads: Iterable[Mapping[str, Any]]) -> set[str]:
    tokens: set[str] = set()
    for payload in payloads:
        for key in ("element_identifier", "subject_key"):
            value = payload.get(key)
            if isinstance(value, str):
                tokens.add(value)
        for side in ("source", "target"):
            side_payload = payload.get(side)
            if isinstance(side_payload, Mapping):
                value = side_payload.get("element_identifier")
                if isinstance(value, str):
                    tokens.add(value)
        relationship = payload.get("relationship")
        if isinstance(relationship, Mapping):
            value = relationship.get("element_mark")
            if isinstance(value, str):
                tokens.add(value)
    return tokens


def engine_confirmed(
    plan: Mapping[str, Any],
    *,
    tokens: Iterable[str],
    chain_keys: Iterable[str],
    duplicate_keys: Iterable[str],
    level_ranks: Mapping[str, Iterable[int]],
    annotations: Sequence[Mapping[str, Any]],
) -> tuple[bool, tuple[str, ...]]:
    """Did the engine complete a check that involves this plan's identity?

    The four allowed checks are the phase's list: a persisted current
    comparison record, an R-J6 level check, an R-J1 chain, or an R-I1
    duplicate-extent check. Membership is value-independent: the printed value
    is never used to decide whether a check exists.
    """

    checks: list[str] = []
    if identity_matches_comparison(plan.get("identity"), tokens):
        checks.append("persisted_comparison")

    annotation = annotation_for_plan(annotations, plan)
    if annotation is not None:
        key = str(annotation.get("annotation_key") or "")
        if key and key in set(chain_keys):
            checks.append("rj1_chain")
        if key and key in set(duplicate_keys):
            checks.append("ri1_duplicate_extent")

    if str(plan.get("class_name")) == "named_level":
        rank = level_rank(plan.get("identity"))
        covered = level_ranks.get(str(plan.get("page_uid"))) or ()
        if rank is not None and rank in set(covered):
            checks.append("rj6_level")
    return bool(checks), tuple(checks)


def level_rank(identity: Any) -> int | None:
    text = str(identity or "")
    if not text.startswith("LEVEL_RANK:"):
        return None
    try:
        return int(text.split(":", 1)[1])
    except (TypeError, ValueError):
        return None


def annotation_for_plan(
    annotations: Sequence[Mapping[str, Any]], plan: Mapping[str, Any]
) -> Mapping[str, Any] | None:
    """Nearest dimension annotation at the plan's printed-value bbox."""

    box = plan.get("bbox")
    if not _is_box(box):
        return None
    page_uid = str(plan.get("page_uid") or "")
    best: tuple[float, Mapping[str, Any]] | None = None
    for annotation in annotations:
        if str(annotation.get("page_uid") or "") != page_uid:
            continue
        candidate = annotation.get("text_bbox")
        if not _is_box(candidate):
            continue
        distance = box_distance([float(v) for v in candidate], [float(v) for v in box])
        if distance > _NEAR_PT:
            continue
        if best is None or distance < best[0]:
            best = (distance, annotation)
    return best[1] if best else None


def annotation_reason_category(row: Mapping[str, Any]) -> str:
    """Bounded category from the engine's own persisted annotation fields."""

    status = str(row.get("status") or "unknown")
    evidence = _json(row.get("evidence_json"))
    if not isinstance(evidence, Mapping):
        evidence = {}
    corroboration = evidence.get("measurement_corroboration")
    corroboration = corroboration if isinstance(corroboration, Mapping) else {}
    selection = evidence.get("candidate_selection")
    selection = selection if isinstance(selection, Mapping) else {}
    view = evidence.get("view")
    view = view if isinstance(view, Mapping) else {}
    subject = evidence.get("geometric_subject")
    subject = subject if isinstance(subject, Mapping) else {}
    mark = evidence.get("mark_association")
    mark = mark if isinstance(mark, Mapping) else {}
    mc_status = str(corroboration.get("status") or "")
    unique_line = selection.get("plausible_geometry_count") == 1
    stable = selection.get("geometry_stable") is True
    view_status = str(view.get("status") or "")

    if status == "ambiguous":
        if mc_status == "contradicted":
            return "ambiguous_value_contradicts_span_scale"
        if mc_status == "no_declared_scale" or view_status in {
            "unknown",
            "unresolved",
            "ambiguous",
        }:
            return "ambiguous_scale_or_view_unresolved"
        if not unique_line or not stable:
            return "ambiguous_competing_or_unstable_geometry"
        return "ambiguous_other"
    if status == "observed":
        if selection.get("plausible_geometry_count") in (None, 0):
            return "observed_no_plausible_dimension_line"
        return "observed_other"
    if status == "refused":
        if mc_status == "contradicted":
            return "refused_value_contradicts_span_scale"
        if mc_status == "no_declared_scale":
            return "refused_no_declared_scale"
        if str(mark.get("status") or "") and str(mark.get("status")) != "associated":
            return "refused_mark_or_subject"
        return "refused_other"
    if status == "supported":
        admission = str(subject.get("admission") or "")
        if admission and admission not in {"admitted", "qualified"}:
            return f"supported_subject_not_admitted:{admission}"
        if str(mark.get("status") or "") and str(mark.get("status")) != "associated":
            return f"supported_mark_not_associated:{mark.get('status')}"
        return "supported_but_no_comparison_emitted"
    if status == "partial":
        return "annotation_partial"
    return f"annotation_status:{status}"


def level_diagnosis(
    result: Any,
    *,
    page_uid: str,
    original_rank: int | None,
    new_text: str,
) -> dict[str, Any]:
    """Bounded R-J6 diagnosis for one mutated page."""

    page_sets = {page_set.page_uid: page_set for page_set in result.page_sets}
    page_set = page_sets.get(page_uid)
    formed = page_set is not None
    authority = str(getattr(page_set, "project_authority", "") or "") if page_set else ""
    marker_rank: int | None = None
    marker_count = 0
    if page_set is not None:
        marker_count = len(page_set.markers)
        for index, marker in enumerate(page_set.markers):
            if str(marker.text or "") == new_text:
                marker_rank = index
                break
    covered: set[int] = set()
    for comparison in result.comparisons:
        for side_role in ("source", "target"):
            side = getattr(comparison, side_role)
            if str(side.page_uid) == page_uid:
                covered.add(int(comparison.rank))
                covered.update(int(rank) for rank in comparison.agreeing_ranks)
    refusals = {
        str(key): int(value)
        for key, value in (result.refused_by_page.get(page_uid) or {}).items()
    }
    outcome = "page_set_formed"
    if not formed:
        outcome = "page_set_not_formed"
    elif marker_rank is None:
        outcome = "mutated_marker_not_found_after_change"
    elif marker_rank != original_rank:
        outcome = "rank_order_changed"
    elif original_rank not in covered:
        outcome = "rank_not_covered_by_a_completed_check"
    else:
        outcome = "completed_check_covers_rank_without_a_new_finding"
    return {
        "page_set_formed": formed,
        "project_authority": authority,
        "marker_count": marker_count,
        "original_rank": original_rank,
        "mutated_rank": marker_rank,
        "rank_order_changed": marker_rank is not None
        and original_rank is not None
        and marker_rank != original_rank,
        "rank_covered_by_check": original_rank is not None and original_rank in covered,
        "refusals": refusals,
        "outcome": outcome,
    }


def chain_diagnosis(
    result: Any,
    *,
    annotation_key: str,
    page_uid: str,
    db: Any,
    run_id: str,
    new_text: str,
) -> dict[str, Any]:
    """Bounded R-J1 / tagged-chain diagnosis for one mutated annotation."""

    in_chain = False
    outcomes: set[str] = set()
    for chain in result.chains:
        keys = {segment.annotation_key for segment in chain.segments}
        keys.add(chain.overall.annotation_key)
        if annotation_key in keys:
            in_chain = True
            outcomes.add(str(chain.outcome))
    tagged_statuses: Counter[str] = Counter()
    tagged_same_value = 0
    tagged_old_value = 0
    new_value = _signed_numeric(new_text)
    try:
        rows = db.conn.execute(
            "SELECT validation_status, value FROM dimension_chains "
            "WHERE run_id = ? AND page_uid = ?",
            (run_id, page_uid),
        ).fetchall()
    except sqlite3.Error:
        rows = []
    for row in rows:
        tagged_statuses[str(row["validation_status"] or "unknown")] += 1
        try:
            value = float(row["value"])
        except (TypeError, ValueError):
            continue
        if new_value is not None and abs(value - new_value) < 1e-6:
            tagged_same_value += 1
    return {
        "rj1_chain_member": in_chain,
        "rj1_outcomes": sorted(outcomes),
        "tagged_chain_rows_on_page": sum(tagged_statuses.values()),
        "tagged_chain_statuses": dict(sorted(tagged_statuses.items())),
        "tagged_chain_rows_with_new_value": tagged_same_value,
    }


# ---------------------------------------------------------------------------
# Database reads
# ---------------------------------------------------------------------------


def _open_ro(data_root: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{Path(data_root) / DB_FILENAME}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _latest_run(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        "SELECT run_id FROM runs ORDER BY created_at DESC, rowid DESC LIMIT 1"
    ).fetchone()
    return str(row[0]) if row else None


def _annotations(conn: sqlite3.Connection, run_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT annotation_key, page_uid, text_bbox_json, printed_text, status, reason, "
        "comparison_eligible, property_name, evidence_json, termination_json "
        "FROM dimension_annotations WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    result: list[dict[str, Any]] = []
    for row in rows:
        result.append(
            {
                "annotation_key": str(row["annotation_key"]),
                "page_uid": str(row["page_uid"]),
                "text_bbox": _json(row["text_bbox_json"]),
                "printed_text": str(row["printed_text"] or ""),
                "status": str(row["status"] or ""),
                "reason": str(row["reason"] or ""),
                "comparison_eligible": row["comparison_eligible"],
                "property_name": str(row["property_name"] or ""),
                "evidence_json": row["evidence_json"],
                "termination_json": row["termination_json"],
            }
        )
    return result


def _comparisons(conn: sqlite3.Connection, run_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT deterministic_json FROM visual_comparisons WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    payloads: list[dict[str, Any]] = []
    for row in rows:
        payload = _json(row["deterministic_json"])
        if isinstance(payload, Mapping):
            payloads.append(dict(payload))
    return payloads


def _level_ranks(result: Any) -> dict[str, set[int]]:
    ranks: dict[str, set[int]] = defaultdict(set)
    for comparison in result.comparisons:
        for side in (comparison.source, comparison.target):
            ranks[str(side.page_uid)].add(int(comparison.rank))
            ranks[str(side.page_uid)].update(int(rank) for rank in comparison.agreeing_ranks)
    return ranks


def check_context(db: Any, run_id: str) -> dict[str, Any]:
    """Every completed-check source the phase names, read-only."""

    comparisons = _comparisons(db.conn, run_id)
    chain_result = detect_dimension_chains(db, run_id)
    duplicate_result = detect_duplicate_dimensions(db, run_id)
    level_result = detect_level_consistency(db, run_id)
    chain_keys = {segment.annotation_key for chain in chain_result.chains for segment in chain.segments}
    chain_keys |= {chain.overall.annotation_key for chain in chain_result.chains}
    duplicate_keys = {
        reading.annotation_key
        for group in duplicate_result.groups
        for reading in group.readings
    }
    return {
        "tokens": comparison_tokens(comparisons),
        "chain_keys": chain_keys,
        "duplicate_keys": duplicate_keys,
        "level_ranks": _level_ranks(level_result),
        "level_result": level_result,
        "chain_result": chain_result,
        "annotations": _annotations(db.conn, run_id),
    }


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------


def _counts(counter: Mapping[str, int]) -> dict[str, int]:
    return {str(key): int(value) for key, value in sorted(counter.items())}


def _write(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def _load(path: Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _inventory_entries(path: Path) -> dict[str, dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return {str(entry.get("family")): dict(entry) for entry in payload.get("families", [])}


def _ev1b_status(path: Path) -> dict[str, dict[str, Any]]:
    payload = _load(path)
    status: dict[str, dict[str, Any]] = {}
    for family in payload.get("families", []):
        for batch in family.get("batches", []):
            for item in batch.get("classification", []):
                status[str(item.get("mutation_id"))] = {
                    "status": str(item.get("status") or ""),
                    "reason": str(item.get("reason") or ""),
                    "magnitude": str(item.get("magnitude") or ""),
                }
    return status


def _plan_index(ledger: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(plan.get("mutation_id")): dict(plan)
        for family in ledger.get("families", [])
        for plan in family.get("plans", [])
    }


def privacy_scan(
    payload: Any, forbidden: Sequence[str] = (), *, max_string: int = 300
) -> dict[str, int]:
    """Count string values that look like raw content rather than a count key.

    The results files must carry counts, class names and bounded category names.
    A long free string or an explicit canary means the payload is not counts-only.
    """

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
# Step 1 - engine-confirmed labelling
# ---------------------------------------------------------------------------


def label_plans(
    ledger_path: Path,
    inventory_path: Path,
    ev1b_results_path: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    ledger = _load(ledger_path)
    inventory = _inventory_entries(inventory_path)
    ev1b = _ev1b_status(ev1b_results_path)
    labels: list[dict[str, Any]] = []
    by_class: dict[str, Counter[str]] = {name: Counter() for name in CLASSES}

    for family_block in ledger.get("families", []):
        family = str(family_block.get("family"))
        entry = inventory.get(family)
        if not entry or not entry.get("data_root"):
            continue
        database_path = Path(str(entry["data_root"])) / DB_FILENAME
        if not database_path.exists():
            continue
        db = Database.open_readonly(database_path)
        try:
            run_id = _latest_run(db.conn)
            if run_id is None:
                continue
            context = check_context(db, run_id)
        finally:
            db.close()
        for plan in family_block.get("plans", []):
            mutation_id = str(plan.get("mutation_id"))
            confirmed, checks = engine_confirmed(
                plan,
                tokens=context["tokens"],
                chain_keys=context["chain_keys"],
                duplicate_keys=context["duplicate_keys"],
                level_ranks=context["level_ranks"],
                annotations=context["annotations"],
            )
            strict = strict_detectable(plan)
            class_name = str(plan.get("class_name"))
            by_class.setdefault(class_name, Counter())
            by_class[class_name]["planned"] += 1
            if strict:
                by_class[class_name]["census_detectable"] += 1
                if confirmed:
                    by_class[class_name]["engine_confirmed_detectable"] += 1
                else:
                    by_class[class_name]["census_only"] += 1
            if confirmed:
                by_class[class_name]["engine_confirmed_any"] += 1
            status = ev1b.get(mutation_id) or {}
            labels.append(
                {
                    "mutation_id": mutation_id,
                    "family": family,
                    "class_name": class_name,
                    "magnitude": str(plan.get("magnitude") or ""),
                    "strict_detectable": strict,
                    "engine_confirmed": confirmed,
                    "checks": list(checks),
                    "outside_tolerance": str(plan.get("magnitude")) == "outside",
                    "ev1b_status": status.get("status"),
                }
            )

    totals: Counter[str] = Counter()
    for counter in by_class.values():
        totals.update(counter)
    step = {
        "step": "1_engine_confirmed_labels",
        "note": "Counts only.",
        "strict_rule": "detectability_reason names a counterpart on another sheet",
        "by_class": {name: _counts(counter) for name, counter in sorted(by_class.items())},
        "totals": _counts(totals),
        "recall_denominator": int(totals.get("engine_confirmed_detectable", 0)),
        "census_detectable": int(totals.get("census_detectable", 0)),
        "census_only": int(totals.get("census_only", 0)),
    }
    return step, labels


# ---------------------------------------------------------------------------
# Step 2a - re-run the mutated side of the relevant batches
# ---------------------------------------------------------------------------


def _selection(labels: Sequence[Mapping[str, Any]]) -> set[str]:
    selected: set[str] = set()
    for label in labels:
        if label.get("strict_detectable"):
            selected.add(str(label["mutation_id"]))
        elif label.get("outside_tolerance") and label.get("ev1b_status") == "MISSED":
            selected.add(str(label["mutation_id"]))
    return selected


def rerun_selected(
    ledger_path: Path,
    inventory_path: Path,
    labels_path: Path,
    work_root: Path,
    index_path: Path,
    step_timeout: int,
) -> dict[str, Any]:
    ledger = _load(ledger_path)
    inventory = _inventory_entries(inventory_path)
    labels = _load(labels_path)["labels"]
    selected = _selection(labels)
    index: list[dict[str, Any]] = []
    batches_run = 0
    planted_total = 0

    for family_block in ledger.get("families", []):
        family = str(family_block.get("family"))
        entry = inventory.get(family)
        if not entry or not entry.get("data_root"):
            continue
        plans_by_id = {
            str(plan.get("mutation_id")): dict(plan)
            for plan in family_block.get("plans", [])
        }
        chosen = [
            batch
            for batch in family_block.get("batches", [])
            if set(str(item) for item in batch.get("plans", [])) & selected
        ]
        if not chosen:
            continue
        source_root = Path(str(entry["data_root"])).parent / "src"
        if not source_root.is_dir():
            continue
        for batch in chosen:
            plan_ids = [str(item) for item in batch.get("plans", [])]
            plans = [plans_by_id[item] for item in plan_ids if item in plans_by_id]
            if not plans:
                continue
            batch_index = int(batch.get("batch_index"))
            batch_root = Path(work_root) / family / f"batch-{batch_index:02d}"
            batch_root.mkdir(parents=True, exist_ok=True)
            mutated_src = batch_root / "mutated_src"
            mutated_data = batch_root / "mutated_data"
            records = harness._apply_mutations(
                source_root, mutated_src, plans, batch_root / "edit", identity=False
            )
            planted = sum(1 for record in records if record.get("planted"))
            planted_total += planted
            run_id, error = harness.run_production(mutated_src, mutated_data, step_timeout)
            index.append(
                {
                    "family": family,
                    "batch_index": batch_index,
                    "plans": plan_ids,
                    "selected": sorted(set(plan_ids) & selected),
                    "mutated_data": str(mutated_data),
                    "mutated_run": run_id,
                    "error": error,
                    "planted": planted,
                }
            )
            batches_run += 1
    payload = {
        "step": "2a_rerun",
        "note": "Counts only; mutated roots are under %TEMP%.",
        "batches": batches_run,
        "planted_edits": planted_total,
        "errors": sum(1 for item in index if item.get("error")),
        "index": index,
    }
    _write(index_path, payload)
    return payload


# ---------------------------------------------------------------------------
# Step 2b - engine diagnosis of the misses
# ---------------------------------------------------------------------------




def r_j6_findings(db: Any, run_id: str) -> list[dict[str, Any]]:
    """Current R-J6 findings with their page/rank/marker evidence."""

    try:
        rows = db.conn.execute(
            "SELECT finding_fingerprint, comparison_json FROM findings "
            "WHERE run_id = ? AND rule_id = ?",
            (run_id, LEVEL_CONSISTENCY_RULE_ID),
        ).fetchall()
    except sqlite3.Error:
        return []
    out: list[dict[str, Any]] = []
    for row in rows:
        payload = _json(row["comparison_json"])
        if not isinstance(payload, Mapping):
            continue
        source_marker = payload.get("source_marker")
        source_marker = source_marker if isinstance(source_marker, Mapping) else {}
        target_marker = payload.get("target_marker")
        target_marker = target_marker if isinstance(target_marker, Mapping) else {}
        try:
            difference = float(payload.get("difference_mm") or 0.0)
        except (TypeError, ValueError):
            difference = 0.0
        out.append(
            {
                "fingerprint": str(row["finding_fingerprint"] or ""),
                "source_page_uid": str(payload.get("source_page_uid") or ""),
                "target_page_uid": str(payload.get("target_page_uid") or ""),
                "rank": payload.get("rank"),
                "difference_mm": difference,
                "source_bbox": source_marker.get("bbox"),
                "target_bbox": target_marker.get("bbox"),
            }
        )
    return out


def r_j6_finding_at(
    findings: Iterable[Mapping[str, Any]],
    page_uid: str,
    bbox: Sequence[float],
    rank: int | None,
    tolerance: float = 30.0,
    *,
    allow_rank: bool = True,
) -> Mapping[str, Any] | None:
    """A differing R-J6 finding that cites the mutated marker on its page.

    ``allow_rank=False`` is the strict attribution: only the finding's own
    source/target marker bbox may cite the mutation. The rank fallback is kept
    separate because it accepts a finding that does not cite the mutated marker.
    """

    for finding in findings:
        if str(page_uid) not in (
            str(finding.get("source_page_uid")),
            str(finding.get("target_page_uid")),
        ):
            continue
        if abs(float(finding.get("difference_mm") or 0.0)) <= _LEVEL_TOLERANCE_MM:
            continue
        boxes = [
            box
            for box in (finding.get("source_bbox"), finding.get("target_bbox"))
            if _is_box(box)
        ]
        near = any(
            box_distance([float(value) for value in box], [float(value) for value in bbox])
            <= tolerance
            for box in boxes
        )
        if near or (allow_rank and rank is not None and finding.get("rank") == rank):
            return finding
    return None


def value_reached_in_check(
    db: Any,
    run_id: str,
    plan: Mapping[str, Any],
    page_uid: str,
    *,
    comparisons: Sequence[Mapping[str, Any]] = (),
    chain_result: Any = None,
    duplicate_result: Any = None,
    level_result: Any = None,
) -> tuple[bool, tuple[str, ...]]:
    """Did the mutated value itself reach an input of a completed check?

    Identity-level confirmation (step 1) can overstate the denominator when the
    planted occurrence is not the occurrence the check consumes. This is the
    stricter, value-level diagnostic.
    """

    new_value = _signed_numeric(str(plan.get("new_text") or ""))
    if new_value is None:
        return False, ()
    checks: list[str] = []
    if str(plan.get("class_name")) == "named_level":
        if level_result is not None:
            for comparison in level_result.comparisons:
                pairs = (
                    (comparison.source.page_uid, comparison.source_mm),
                    (comparison.target.page_uid, comparison.target_mm),
                )
                if any(
                    str(page) == page_uid and abs(mm / 1000.0 - new_value) < 1e-6
                    for page, mm in pairs
                ):
                    checks.append("rj6_level")
                    break
        return bool(checks), tuple(sorted(set(checks)))
    for payload in comparisons:
        if not identity_matches_comparison(
            plan.get("identity"), comparison_tokens([payload])
        ):
            continue
        for side in ("source", "target"):
            side_payload = payload.get(side)
            if not isinstance(side_payload, Mapping):
                continue
            try:
                value = float(side_payload.get("value"))
            except (TypeError, ValueError):
                continue
            if abs(value - new_value) < 1e-6:
                checks.append("persisted_comparison")
                break
    if chain_result is not None:
        for chain in chain_result.chains:
            if str(chain.page_uid) != page_uid:
                continue
            values = [segment.printed_value for segment in chain.segments]
            values.append(chain.overall.printed_value)
            if any(abs(value - new_value) < 1e-6 for value in values):
                checks.append("rj1_chain")
                break
    if duplicate_result is not None:
        for group in duplicate_result.groups:
            if str(group.page_uid) != page_uid:
                continue
            if any(abs(reading.printed_value - new_value) < 1e-6 for reading in group.readings):
                checks.append("ri1_duplicate_extent")
                break
    return bool(checks), tuple(sorted(set(checks)))


def diagnose_misses(
    index_path: Path,
    ledger_path: Path,
    labels_path: Path,
    inventory_path: Path,
    out_path: Path,
) -> dict[str, Any]:
    ledger = _load(ledger_path)
    plans_by_id = _plan_index(ledger)
    labels = {item["mutation_id"]: item for item in _load(labels_path)["labels"]}
    index = _load(index_path)["index"]
    inventory = _inventory_entries(inventory_path)
    baseline_r_j6: dict[str, set[str]] = {}
    strict_reasons: Counter[str] = Counter()
    outside_reasons: Counter[str] = Counter()
    strict_by_class: dict[str, Counter[str]] = defaultdict(Counter)
    outside_by_class: dict[str, Counter[str]] = defaultdict(Counter)
    strict_total = 0
    outside_total = 0
    replaced = 0
    unexplained = 0
    class_path_absent = 0
    level_rows: list[dict[str, Any]] = []
    chain_rows: list[dict[str, Any]] = []
    linkage_by_class: dict[str, Counter[str]] = defaultdict(Counter)
    linkage_strict = Counter()

    for batch in index:
        data_root = Path(str(batch["mutated_data"]))
        if not data_root.exists() or batch.get("error"):
            continue
        family = str(batch["family"])
        db = Database.open_readonly(data_root / DB_FILENAME)
        try:
            run_id = batch.get("mutated_run") or _latest_run(db.conn)
            if not run_id:
                continue
            page_map = harness._page_map(db.conn, str(run_id))
            if family not in baseline_r_j6:
                entry = inventory.get(family) or {}
                fingerprints: set[str] = set()
                if entry.get("data_root"):
                    baseline_path = Path(str(entry["data_root"])) / DB_FILENAME
                    if baseline_path.exists():
                        baseline_db = Database.open_readonly(baseline_path)
                        try:
                            baseline_run = _latest_run(baseline_db.conn)
                            if baseline_run:
                                fingerprints = {
                                    finding["fingerprint"]
                                    for finding in r_j6_findings(baseline_db, baseline_run)
                                }
                        finally:
                            baseline_db.close()
                baseline_r_j6[family] = fingerprints
            annotations = _annotations(db.conn, str(run_id))
            comparisons = _comparisons(db.conn, str(run_id))
            level_result = None
            chain_result = None
            duplicate_result = None
            for mutation_id in batch.get("selected", []):
                plan = plans_by_id.get(str(mutation_id))
                label = labels.get(str(mutation_id))
                if plan is None or label is None:
                    continue
                translated = dict(plan)
                page_uid = page_map.get(
                    (str(plan["rel_path"]), int(plan["page_index"]))
                )
                if page_uid is None:
                    category = "mutated_page_not_found"
                    translated["page_uid"] = ""
                else:
                    translated["page_uid"] = page_uid
                    category = "engine_reason_not_recorded"
                    class_name = str(plan.get("class_name"))
                    if class_name == "named_level":
                        if level_result is None:
                            level_result = detect_level_consistency(db, str(run_id))
                        diagnosis = level_diagnosis(
                            level_result,
                            page_uid=page_uid,
                            original_rank=plan.get("level_rank")
                            if plan.get("level_rank") is not None
                            else level_rank(plan.get("identity")),
                            new_text=str(plan.get("new_text")),
                        )
                        mutated_r_j6 = r_j6_findings(db, str(run_id))
                        new_r_j6 = [
                            finding
                            for finding in mutated_r_j6
                            if finding["fingerprint"] not in baseline_r_j6.get(family, set())
                        ]
                        hit = r_j6_finding_at(
                            new_r_j6,
                            page_uid,
                            plan["bbox"],
                            plan.get("level_rank")
                            if plan.get("level_rank") is not None
                            else level_rank(plan.get("identity")),
                        )
                        diagnosis["new_r_j6_findings"] = len(new_r_j6)
                        diagnosis["new_finding_at_mutated_marker"] = hit is not None
                        level_rows.append({"family": family, **diagnosis})
                        category = diagnosis["outcome"]
                    else:
                        nearby = _near_annotation(
                            annotations, page_uid, str(plan.get("new_text")), plan["bbox"]
                        )
                        if nearby is None:
                            category = (
                                "printed_value_is_not_a_dimension_annotation"
                                if class_name
                                in {"property_statement_value", "schedule_table_value"}
                                else "no_annotation_near_mutated_value"
                            )
                        else:
                            category = annotation_reason_category(nearby)
                            if class_name == "chain_member":
                                if chain_result is None:
                                    chain_result = detect_dimension_chains(db, str(run_id))
                                detail = chain_diagnosis(
                                    chain_result,
                                    annotation_key=str(nearby["annotation_key"]),
                                    page_uid=page_uid,
                                    db=db,
                                    run_id=str(run_id),
                                    new_text=str(plan.get("new_text")),
                                )
                                chain_rows.append({"family": family, **detail})
                if page_uid is not None:
                    if str(plan.get("class_name")) == "named_level" and level_result is None:
                        level_result = detect_level_consistency(db, str(run_id))
                    if str(plan.get("class_name")) == "chain_member" and chain_result is None:
                        chain_result = detect_dimension_chains(db, str(run_id))
                    if duplicate_result is None:
                        duplicate_result = detect_duplicate_dimensions(db, str(run_id))
                    reached, reached_by = value_reached_in_check(
                        db,
                        str(run_id),
                        plan,
                        page_uid,
                        comparisons=comparisons,
                        chain_result=chain_result,
                        duplicate_result=duplicate_result,
                        level_result=level_result,
                    )
                    reason = "value_reached"
                    if not reached:
                        if category == "rank_order_changed":
                            reason = "rank_order_changed"
                        elif category.startswith(("ambiguous_", "refused_")):
                            reason = "excluded_by_admission"
                        elif class_name == "chain_member" and chain_rows:
                            last = chain_rows[-1]
                            reason = (
                                "tagged_chain_kept_old_value"
                                if last.get("tagged_chain_statuses")
                                and not last.get("tagged_chain_rows_with_new_value")
                                else "value_not_in_check_input"
                            )
                        else:
                            reason = "value_not_in_check_input"
                    linkage_by_class[str(plan.get("class_name"))][reason] += 1
                    if bool(label.get("strict_detectable")):
                        linkage_strict[reason] += 1
                is_strict = bool(label.get("strict_detectable"))
                is_outside = bool(label.get("outside_tolerance"))
                if is_strict:
                    strict_total += 1
                    strict_reasons[category] += 1
                    strict_by_class[str(plan.get("class_name"))][category] += 1
                if is_outside:
                    outside_total += 1
                    outside_reasons[category] += 1
                    outside_by_class[str(plan.get("class_name"))][category] += 1
                if category == "printed_value_is_not_a_dimension_annotation":
                    class_path_absent += 1
                elif category in {
                    "engine_reason_not_recorded",
                    "no_annotation_near_mutated_value",
                    "mutated_page_not_found",
                }:
                    unexplained += 1
                else:
                    replaced += 1
        finally:
            db.close()

    payload = {
        "step": "2_miss_diagnosis",
        "note": "Counts only; bounded engine categories, never engine reason text.",
        "strict": {
            "plans": strict_total,
            "reason_histogram": _counts(strict_reasons),
            "by_class": {
                name: _counts(counter) for name, counter in sorted(strict_by_class.items())
            },
        },
        "outside_tolerance": {
            "plans": outside_total,
            "reason_histogram": _counts(outside_reasons),
            "by_class": {
                name: _counts(counter) for name, counter in sorted(outside_by_class.items())
            },
        },
        "fallback_replaced_by_persisted_reason": replaced,
        "class_path_absent": class_path_absent,
        "unexplained_fallback": unexplained,
        "level": {
            "rows": len(level_rows),
            "page_set_formed": sum(1 for row in level_rows if row["page_set_formed"]),
            "project_authority": _counts(
                Counter(row["project_authority"] for row in level_rows)
            ),
            "rank_order_changed": sum(1 for row in level_rows if row["rank_order_changed"]),
            "rank_covered_by_check": sum(
                1 for row in level_rows if row["rank_covered_by_check"]
            ),
            "outcomes": _counts(Counter(row["outcome"] for row in level_rows)),
            "new_r_j6_findings": sum(
                int(row.get("new_r_j6_findings", 0)) for row in level_rows
            ),
            "new_finding_at_mutated_marker": sum(
                1 for row in level_rows if row.get("new_finding_at_mutated_marker")
            ),
            "refusals": _counts(
                Counter(
                    key for row in level_rows for key in row["refusals"]
                )
            ),
        },
        "value_linkage": {
            "note": "Stricter than step 1: did the mutated value itself reach a completed-check input?",
            "strict_plans": strict_total,
            "strict_value_reached": int(linkage_strict.get("value_reached", 0)),
            "strict_reasons": _counts(linkage_strict),
            "by_class": {
                name: _counts(counter)
                for name, counter in sorted(linkage_by_class.items())
            },
        },
        "chain": {
            "rows": len(chain_rows),
            "rj1_chain_member": sum(1 for row in chain_rows if row["rj1_chain_member"]),
            "rj1_outcomes": _counts(
                Counter(
                    outcome for row in chain_rows for outcome in row["rj1_outcomes"]
                )
            ),
            "tagged_chain_rows_with_new_value": sum(
                1 for row in chain_rows if row["tagged_chain_rows_with_new_value"]
            ),
            "tagged_chain_statuses": _counts(
                Counter(
                    status
                    for row in chain_rows
                    for status in row["tagged_chain_statuses"]
                )
            ),
        },
    }
    _write(out_path, payload)
    return payload


def _near_annotation(
    annotations: Sequence[Mapping[str, Any]],
    page_uid: str,
    new_text: str,
    box: Sequence[float],
) -> Mapping[str, Any] | None:
    best: tuple[float, Mapping[str, Any]] | None = None
    for annotation in annotations:
        if str(annotation.get("page_uid")) != page_uid:
            continue
        candidate = annotation.get("text_bbox")
        if not _is_box(candidate):
            continue
        distance = box_distance(
            [float(value) for value in candidate], [float(value) for value in box]
        )
        if distance > _NEAR_PT:
            continue
        exact = str(annotation.get("printed_text") or "").strip() == new_text.strip()
        score = distance if not exact else -1.0
        if best is None or score < best[0]:
            best = (score, annotation)
    return best[1] if best else None


# ---------------------------------------------------------------------------
# Step 3 - two new mutation classes on engine-confirmed checks
# ---------------------------------------------------------------------------


def _rounding_allowance_mm(segment_count: int, precision_mm: float) -> float:
    """The engine's R-J1 rounding allowance (production function, imported)."""

    return _production_rounding_allowance_mm(segment_count, precision_mm)


def _precision_mm(texts: Sequence[str]) -> float:
    """The engine's printed-precision inference (production function, imported)."""

    return _production_precision_mm(texts)


def rj1_admissible_window(value_mm: float, allowance_mm: float) -> tuple[float, float] | None:
    """The engine-visible firing window ``(allowance, 2 % of the segment]``."""

    if value_mm <= 0:
        return None
    low = allowance_mm
    high = _DIMENSION_TOLERANCE * value_mm
    if high <= low:
        return None
    return (low, high)


def rj1_window(value_mm: float, allowance_mm: float) -> tuple[float, float] | None:
    """Admissible one-segment change window in mm, or None when empty.

    The engine refuses a dimension annotation whose printed value disagrees with
    its drawn span by more than ``SCALE_AGREEMENT_TOLERANCE`` (2 %), so a change
    above the allowance but still inside that band reaches R-J1; a change above
    the band is excluded at admission by design. The window is therefore
    ``(allowance, 2 % of the segment]``; this helper returns the narrower
    ``(1.2 x allowance, 1.8 % of the segment)`` band used for planting.
    """

    if value_mm <= 0:
        return None
    low = RJ1_WINDOW_LOW_FACTOR * allowance_mm
    high = RJ1_WINDOW_HIGH_FRACTION * _DIMENSION_TOLERANCE * value_mm
    if high <= low:
        return None
    return (low, high)


def rj1_magnitudes(
    value_mm: float, allowance_mm: float, precision_mm: float
) -> list[tuple[str, float]]:
    """The three planting magnitudes for one chain segment, in mm.

    ``within_allowance`` keeps the formatted change strictly inside the
    allowance (half a printed step of headroom is kept for the text rounding);
    ``above_admission`` is 4 % of the segment.
    """

    within = max(precision_mm, allowance_mm - 0.5 * precision_mm)
    magnitudes: list[tuple[str, float]] = [("within_allowance", within)]
    window = rj1_window(value_mm, allowance_mm)
    if window is not None:
        magnitudes.append(("admissible_window", 0.5 * (window[0] + window[1])))
    magnitudes.append(("above_admission", RJ1_ABOVE_ADMISSION_FRACTION * value_mm))
    return magnitudes


def _text_step(token: str) -> float:
    """Smallest printed increment of a numeric token, in the token's own unit."""

    body = token[1:] if token[:1] in "+-" else token
    if "." in body:
        return 10.0 ** -len(body.split(".", 1)[1])
    if "," in body:
        return 10.0 ** -len(body.split(",", 1)[1])
    return 1.0


def _changed_token(old_text: str, new_text: str) -> tuple[float, float, float] | None:
    """(old value, new value, printed step) of the single changed numeric token."""

    old_tokens = _NUMBER_RE.findall(str(old_text or ""))
    new_tokens = _NUMBER_RE.findall(str(new_text or ""))
    if not old_tokens or len(old_tokens) != len(new_tokens):
        return None
    changed = [index for index, pair in enumerate(zip(old_tokens, new_tokens)) if pair[0] != pair[1]]
    if len(changed) != 1:
        return None
    index = changed[0]
    try:
        old_value = abs(float(old_tokens[index].replace(",", ".")))
        new_value = abs(float(new_tokens[index].replace(",", ".")))
    except ValueError:
        return None
    return old_value, new_value, _text_step(old_tokens[index])


def plan_realised_delta_ok(plan: Mapping[str, Any]) -> bool:
    """Does the planted text realise the plan's declared delta (within rounding)?

    EV-1C's R-J1 plans were wrong because the planner reused a stale loop-local
    value, so the planted text differed by 40-98 % while the plan claimed
    0.17 % / 3.1 %. A plan that cannot reproduce its own declared delta is never
    planted. Dimension/relative plans are checked relatively; level plans (text
    in metres) are checked as an absolute millimetre delta.
    """

    pair = _changed_token(str(plan.get("old_text") or ""), str(plan.get("new_text") or ""))
    if pair is None:
        return False
    old_value, new_value, step = pair
    if old_value <= 0:
        return False
    if str(plan.get("class_name")) == "named_level":
        planned = plan.get("delta")
        if planned is None:
            return False
        realised = abs(new_value - old_value) * 1000.0
        return abs(realised - float(planned)) <= 0.5 * step * 1000.0 + 1e-6
    planned = plan.get("relative_delta")
    if planned is None:
        return False
    realised = abs(new_value - old_value) / old_value
    return abs(realised - float(planned)) <= 0.5 * step / old_value + 1e-9


def apply_realised_delta_guard(
    plans: Iterable[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split plans into accepted and rejected-by-realised-delta (never planted)."""

    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for plan in plans:
        item = dict(plan)
        if plan_realised_delta_ok(item):
            accepted.append(item)
        else:
            rejected.append(item)
    return accepted, rejected



def _numeric(text: str) -> float | None:
    match = _NUMBER_RE.search(str(text or ""))
    if not match:
        return None
    try:
        return abs(float(match.group(0).replace(",", ".")))
    except ValueError:
        return None


def _signed_numeric(text: str) -> float | None:
    match = _NUMBER_RE.search(str(text or ""))
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", "."))
    except ValueError:
        return None


def _format_like(text: str, value: float) -> str | None:
    return ledger_tool._format_like(text, value)



def _replace_number_matching(text: str, target: float, new_value: float) -> str | None:
    """Replace the numeric occurrence whose value is ``target`` (not the first)."""

    chosen = None
    for match in _NUMBER_RE.finditer(str(text or "")):
        try:
            value = float(match.group(0).replace(",", "."))
        except ValueError:
            continue
        if abs(abs(value) - abs(target)) <= 0.5:
            chosen = match
            break
    if chosen is None:
        chosen = _NUMBER_RE.search(str(text or ""))
    if chosen is None:
        return None
    new_token = _format_like(chosen.group(0), new_value)
    if not new_token:
        return None
    output = str(text)[: chosen.start()] + new_token + str(text)[chosen.end() :]
    return output if output != text else None


def build_rj1_plans(
    inventory: Mapping[str, Mapping[str, Any]],
    families: Sequence[str],
    *,
    max_chains: int = 2,
) -> list[dict[str, Any]]:
    """Plan one-segment R-J1 changes at the three window-derived magnitudes.

    EV-1C-F: the magnitude of each planted change is measured against the
    SEGMENT and derived from the engine's own rounding allowance and admission
    tolerance (see ``rj1_magnitudes``). Only a chain the engine completed
    unmutated (exact/within rounding, not already a disagreement) is used.
    """

    plans: list[dict[str, Any]] = []
    for family in families:
        entry = inventory.get(family)
        if not entry or not entry.get("data_root"):
            continue
        database_path = Path(str(entry["data_root"])) / DB_FILENAME
        if not database_path.exists():
            continue
        db = Database.open_readonly(database_path)
        try:
            run_id = _latest_run(db.conn)
            if run_id is None:
                continue
            result = detect_dimension_chains(db, run_id)
            candidates = []
            for chain in result.chains:
                # Only an exactly consistent chain has zero existing difference,
                # so each planted change maps one-to-one onto the chain outcome
                # (a within-allowance change stays inside the allowance, a window
                # change exceeds it, an above-admission change is refused).
                if chain.outcome != OUTCOME_CONSISTENT_EXACT:
                    continue
                for index, segment in enumerate(chain.segments):
                    if segment.text_bbox is None or segment.evidence_authority != "native":
                        continue
                    value = _numeric(segment.printed_text)
                    if value is None or value <= 0:
                        continue
                    if len(_NUMBER_RE.findall(str(segment.printed_text or ""))) != 1:
                        continue
                    candidates.append((chain, index, segment))
            candidates.sort(
                key=lambda item: (
                    str(item[0].page_uid),
                    str(item[0].view_key),
                    str(item[0].orientation),
                    item[1],
                )
            )
            seen_pages: set[str] = set()
            picked = 0
            for chain, index, segment in candidates:
                if str(chain.page_uid) in seen_pages:
                    continue
                if picked >= max_chains:
                    break
                # EV-1C-F root-cause fix: ``value`` must belong to THIS segment.
                # EV-1C reused the loop-local value left over from candidate
                # enumeration, so the planted text was built from another
                # segment's number (realised change 40-98 %).
                value = _numeric(segment.printed_text)
                if value is None or value <= 0:
                    continue
                row = db.conn.execute(
                    "SELECT rp.page_index, rf.rel_path FROM run_pages rp "
                    "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
                    "WHERE rp.run_id = ? AND rp.page_uid = ?",
                    (run_id, chain.page_uid),
                ).fetchone()
                if not row:
                    continue
                precision = _precision_mm(
                    [item.printed_text for item in chain.segments] + [chain.overall.printed_text]
                )
                allowance = _rounding_allowance_mm(len(chain.segments), precision)
                texts: list[tuple[str, float, str]] = []
                for magnitude, delta in rj1_magnitudes(value, allowance, precision):
                    new_text = _replace_number_matching(
                        segment.printed_text, value, value + delta
                    )
                    if not new_text:
                        texts = []
                        break
                    texts.append((magnitude, delta, new_text))
                if not texts:
                    continue
                identity = f"RJ1:{chain.page_uid}:{chain.view_key}:{chain.orientation}:{index}"
                base = {
                    "family": family,
                    "page_uid": str(chain.page_uid),
                    "rel_path": str(row["rel_path"]),
                    "page_index": int(row["page_index"]),
                    "bbox": [float(item) for item in segment.text_bbox],
                    "old_text": str(segment.printed_text),
                    "identity": identity,
                    "identity_scope": "rj1_chain_segment",
                    "detectable_in_principle": True,
                    "detectability_reason": "rj1_chain_completed_unmutated",
                    "source_kind": "dimension_chain_segment",
                    "segment_value_mm": round(value, 6),
                    "rounding_allowance_mm": round(allowance, 6),
                }
                window = rj1_window(value, allowance)
                for magnitude, delta, new_text in texts:
                    plans.append(
                        dict(
                            base,
                            class_name="chain_member",
                            mutation_id=f"{family}:rj1:{picked}:{magnitude}",
                            new_text=new_text,
                            magnitude=magnitude,
                            delta=round(delta, 6),
                            relative_delta=round(delta / value, 6),
                            tolerance=round(allowance, 4),
                            window_mm=(
                                None
                                if window is None
                                else [round(window[0], 6), round(window[1], 6)]
                            ),
                        )
                    )
                seen_pages.add(str(chain.page_uid))
                picked += 1
        finally:
            db.close()
    return plans


def rj1_window_census(
    inventory: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Per-family count of persisted R-J1 chains with a non-empty window.

    Counts only. Uses the engine's own printed precision, rounding allowance and
    admission tolerance (imported read-only from the production modules).
    """

    families: list[dict[str, Any]] = []
    total_chains = total_non_empty = total_segments = segments_non_empty = 0
    for family, entry in sorted(inventory.items()):
        if not entry.get("data_root"):
            continue
        database_path = Path(str(entry["data_root"])) / DB_FILENAME
        if not database_path.exists():
            continue
        db = Database.open_readonly(database_path)
        try:
            run_id = _latest_run(db.conn)
            if run_id is None:
                continue
            result = detect_dimension_chains(db, run_id)
        finally:
            db.close()
        chains = non_empty = 0
        for chain in result.chains:
            chains += 1
            precision = _precision_mm(
                [item.printed_text for item in chain.segments] + [chain.overall.printed_text]
            )
            allowance = _rounding_allowance_mm(len(chain.segments), precision)
            has_window = False
            for segment in chain.segments:
                total_segments += 1
                if segment.printed_value <= 0:
                    continue
                if rj1_admissible_window(segment.printed_value, allowance) is not None:
                    segments_non_empty += 1
                    has_window = True
            if has_window:
                non_empty += 1
        total_chains += chains
        total_non_empty += non_empty
        if chains:
            families.append(
                {
                    "family": family,
                    "chains": chains,
                    "non_empty": non_empty,
                    "empty": chains - non_empty,
                }
            )
    return {
        "method": (
            "persisted R-J1 chains on the unmutated disposable runs; window = "
            "(rounding allowance, admission tolerance x segment]; production "
            "precision/allowance/tolerance imported read-only"
        ),
        "admission_tolerance_relative": _DIMENSION_TOLERANCE,
        "families": families,
        "totals": {
            "families": len(families),
            "chains": total_chains,
            "non_empty": total_non_empty,
            "empty": total_chains - total_non_empty,
            "segments": total_segments,
            "segments_non_empty": segments_non_empty,
        },
    }




def _level_value_occurrences(db: Any, run_id: str, page_uid: str, value_mm: float) -> int:
    """How many single-label GK spans on the page carry this value?"""

    count = 0
    try:
        rows = db.conn.execute(
            "SELECT ts.text FROM text_spans ts JOIN run_pages rp "
            "ON rp.page_uid = ts.page_uid WHERE rp.run_id = ? AND ts.page_uid = ?",
            (run_id, page_uid),
        ).fetchall()
    except sqlite3.Error:
        return 0
    for row in rows:
        text = str(row["text"] or "")
        if "GK" not in text.upper():
            continue
        numbers = _NUMBER_RE.findall(text)
        if len(numbers) != 1:
            continue
        value = _signed_numeric(numbers[0])
        if value is not None and abs(value * 1000.0 - value_mm) <= 0.5:
            count += 1
    return count


def build_rj6_plans(inventory: Mapping[str, Mapping[str, Any]], family: str) -> list[dict[str, Any]]:
    entry = inventory.get(family)
    if not entry or not entry.get("data_root"):
        return []
    database_path = Path(str(entry["data_root"])) / DB_FILENAME
    if not database_path.exists():
        return []
    plans: list[dict[str, Any]] = []
    db = Database.open_readonly(database_path)
    try:
        run_id = _latest_run(db.conn)
        if run_id is None:
            return []
        result = detect_level_consistency(db, run_id)
        covered: dict[str, set[int]] = defaultdict(set)
        for comparison in result.comparisons:
            for side in (comparison.source, comparison.target):
                covered[str(side.page_uid)].add(int(comparison.rank))
                covered[str(side.page_uid)].update(int(rank) for rank in comparison.agreeing_ranks)
        page_sets = {page_set.page_uid: page_set for page_set in result.page_sets}
        selected_pages: set[str] = set()
        all_ranks = sorted({rank for ranks in covered.values() for rank in ranks}, reverse=True)
        for rank in all_ranks:
            for page_uid in sorted(covered):
                if page_uid in selected_pages or rank not in covered[page_uid]:
                    continue
                page_set = page_sets.get(page_uid)
                if page_set is None or rank >= len(page_set.markers):
                    continue
                if rank == 0:
                    # A datum change breaks the lowest-level agreement gate by
                    # construction; only use rank 0 when no non-datum rank exists.
                    continue
                marker = page_set.markers[rank]
                if len(_NUMBER_RE.findall(str(marker.text or ""))) != 1:
                    # A shared span carrying several labels cannot be mutated
                    # without splitting the extractor's deduplicated markers.
                    continue
                if _level_value_occurrences(db, run_id, page_uid, marker.value_mm) != 1:
                    # A value printed twice was deduplicated into one marker;
                    # changing one occurrence would create an extra marker.
                    continue
                row = db.conn.execute(
                    "SELECT rp.page_index, rf.rel_path FROM run_pages rp "
                    "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
                    "WHERE rp.run_id = ? AND rp.page_uid = ?",
                    (run_id, page_uid),
                ).fetchone()
                if not row:
                    continue
                gaps = []
                if rank > 0:
                    gaps.append(abs(marker.value_mm - page_set.markers[rank - 1].value_mm))
                if rank + 1 < len(page_set.markers):
                    gaps.append(abs(page_set.markers[rank + 1].value_mm - marker.value_mm))
                smallest_gap = min(gaps) if gaps else 0.0
                for magnitude, delta_mm in (("inside_20mm", 20.0), ("outside_100mm", 100.0)):
                    new_text = _replace_number_matching(
                        marker.text,
                        marker.value_mm / 1000.0,
                        marker.value_mm / 1000.0 + delta_mm / 1000.0,
                    )
                    if not new_text:
                        continue
                    plans.append(
                        {
                            "family": family,
                            "class_name": "named_level",
                            "mutation_id": f"{family}:rj6:{page_uid[-6:]}:{rank}:{magnitude}",
                            "page_uid": page_uid,
                            "rel_path": str(row["rel_path"]),
                            "page_index": int(row["page_index"]),
                            "bbox": [float(item) for item in marker.bbox],
                            "old_text": str(marker.text),
                            "new_text": new_text,
                            "identity": f"RJ6:{page_uid}:{rank}",
                            "level_rank": rank,
                            "rank_role": "datum" if rank == 0 else "non_datum",
                            "identity_scope": "rank_correlated_level",
                            "detectable_in_principle": True,
                            "detectability_reason": "rj6_level_check_completed_unmutated",
                            "source_kind": "level_marker",
                            "magnitude": "inside" if delta_mm == 20.0 else "outside",
                            "delta": delta_mm,
                            "relative_delta": round(delta_mm / max(marker.value_mm, 1.0), 6),
                            "tolerance": _LEVEL_TOLERANCE_MM,
                            "rank_gap_mm": round(smallest_gap, 3),
                            "rank_expected_to_change": smallest_gap < delta_mm,
                        }
                    )
                selected_pages.add(page_uid)
                if len(selected_pages) >= 2:
                    return plans
    finally:
        db.close()
    return plans


def plant_new_classes(
    inventory_path: Path,
    work_root: Path,
    ledger_out: Path,
    out_path: Path,
    step_timeout: int,
) -> dict[str, Any]:
    inventory = _inventory_entries(inventory_path)
    rj1_raw = build_rj1_plans(inventory, ["set-a"], max_chains=4)
    rj6_raw = build_rj6_plans(inventory, "case-USK23070155")
    rj1, rj1_rejected = apply_realised_delta_guard(rj1_raw)
    rj6, rj6_rejected = apply_realised_delta_guard(rj6_raw)
    plans: list[dict[str, Any]] = []
    plans.extend(rj1)
    plans.extend(rj6)
    windows = rj1_window_census(inventory)

    families: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for plan in plans:
        families[str(plan["family"])].append(plan)
    ledger = {"phase": "EV-1C", "note": "Private derived ledger under %TEMP%.", "families": []}
    for family, family_plans in sorted(families.items()):
        batches = ledger_tool._batches(family_plans)
        ledger["families"].append(
            {
                "family": family,
                "plans": family_plans,
                "batches": [
                    {
                        "batch_index": index,
                        "plans": [plan["mutation_id"] for plan in batch],
                    }
                    for index, batch in enumerate(batches)
                ],
            }
        )
    _write(ledger_out, ledger)

    results: dict[str, Any] = {
        "step": "3_new_mutation_classes",
        "note": "Counts only; derived ledger and mutated roots are under %TEMP%.",
        "by_rule": {
            "R-J1": Counter(),
            "R-J6": Counter(),
        },
        "by_magnitude": {
            "R-J1": Counter(),
            "R-J6": Counter(),
        },
        "rank": {
            "plans": 0,
            "rank_expected_to_change": 0,
            "rank_actually_changed": 0,
        },
        "engine_reasons": Counter(),
        "batches": 0,
        "batch_errors": 0,
        "planted": 0,
        "identity_delta": {"findings": 0, "comparisons": 0},
        "plan_rejected_realised_delta": len(rj1_rejected) + len(rj6_rejected),
        "plan_rejected_by_rule": {
            "R-J1": len(rj1_rejected),
            "R-J6": len(rj6_rejected),
        },
        "plan_rejected_realised_delta_ids": sorted(
            str(plan["mutation_id"]) for plan in rj1_rejected + rj6_rejected
        ),
        "plans_built": {"R-J1": len(rj1_raw), "R-J6": len(rj6_raw)},
        "windows": windows,
        "strict_by_magnitude": {
            "R-J6": Counter(),
        },
    }
    rank_changed = 0
    for family_block in ledger["families"]:
        family = str(family_block["family"])
        entry = inventory.get(family)
        if not entry or not entry.get("data_root"):
            continue
        source_root = Path(str(entry["data_root"])).parent / "src"
        if not source_root.is_dir():
            continue
        plans_by_id = {str(plan["mutation_id"]): plan for plan in family_block["plans"]}
        baseline = harness._baseline_counts(Path(str(entry["data_root"])))
        for batch in family_block["batches"]:
            family_plans = [plans_by_id[str(item)] for item in batch["plans"]]
            batch_root = Path(work_root) / family / f"batch-{int(batch['batch_index']):02d}"
            batch_root.mkdir(parents=True, exist_ok=True)
            mutated_src = batch_root / "mutated_src"
            identity_src = batch_root / "identity_src"
            mutated_data = batch_root / "mutated_data"
            identity_data = batch_root / "identity_data"
            edit_records = harness._apply_mutations(
                source_root, mutated_src, family_plans, batch_root / "edit", identity=False
            )
            identity_records = harness._apply_mutations(
                source_root, identity_src, family_plans, batch_root / "identity_edit", identity=True
            )
            mutated_run, mutated_error = harness.run_production(
                mutated_src, mutated_data, step_timeout
            )
            identity_run, identity_error = harness.run_production(
                identity_src, identity_data, step_timeout
            )
            results["batches"] += 1
            if mutated_error or identity_error:
                results["batch_errors"] += 1
                continue
            classification = harness.classify_batch(
                family_plans, edit_records, mutated_data, identity_data
            )
            results["planted"] += int(classification.get("planted") or 0)
            identity_block = classification.get("identity") or {}
            results["identity_delta"]["findings"] += int(identity_block.get("findings") or 0) - int(baseline.get("findings") or 0)
            results["identity_delta"]["comparisons"] += int(identity_block.get("comparisons") or 0) - int(baseline.get("comparisons") or 0)
            records = {record["mutation_id"]: record for record in edit_records}
            identity_db = Database.open_readonly(identity_data / DB_FILENAME)
            try:
                identity_run_id = _latest_run(identity_db.conn)
                identity_r_j6 = (
                    {
                        finding["fingerprint"]
                        for finding in r_j6_findings(identity_db, identity_run_id)
                    }
                    if identity_run_id
                    else set()
                )
            finally:
                identity_db.close()
            db = Database.open_readonly(mutated_data / DB_FILENAME)
            try:
                mutated_run_id = _latest_run(db.conn)
                annotations = _annotations(db.conn, mutated_run_id) if mutated_run_id else []
                page_map = harness._page_map(db.conn, mutated_run_id) if mutated_run_id else {}
                mutated_r_j6 = r_j6_findings(db, mutated_run_id) if mutated_run_id else []
                level_result = None
                for item in classification.get("classification", []):
                    plan = plans_by_id.get(str(item.get("mutation_id")))
                    if plan is None or item.get("status") == "batch_error":
                        continue
                    rule = "R-J1" if plan["class_name"] == "chain_member" else "R-J6"
                    record = records.get(str(plan["mutation_id"])) or {}
                    if not record.get("planted"):
                        continue
                    results["by_rule"][rule]["planted"] += 1
                    status = str(item.get("status"))
                    if status == "edit_unclean":
                        results["by_rule"][rule]["edit_unclean"] += 1
                        continue
                    results["by_rule"][rule]["clean"] += 1
                    page_uid = page_map.get((str(plan["rel_path"]), int(plan["page_index"])))
                    engine_hit = None
                    strict_hit = None
                    if rule == "R-J6" and page_uid and mutated_run_id:
                        new_r_j6 = [
                            finding
                            for finding in mutated_r_j6
                            if finding["fingerprint"] not in identity_r_j6
                        ]
                        plan_rank = (
                            plan.get("level_rank")
                            if plan.get("level_rank") is not None
                            else level_rank(plan["identity"])
                        )
                        strict_hit = r_j6_finding_at(
                            new_r_j6,
                            page_uid,
                            plan["bbox"],
                            plan_rank,
                            allow_rank=False,
                        )
                        engine_hit = r_j6_finding_at(
                            new_r_j6,
                            page_uid,
                            plan["bbox"],
                            plan_rank,
                            allow_rank=True,
                        )
                        if strict_hit is not None:
                            results["by_rule"][rule]["strict_caught"] += 1
                            results["strict_by_magnitude"][rule][
                                f"{plan['magnitude']}:strict_CAUGHT"
                            ] += 1
                        elif engine_hit is not None:
                            results["by_rule"][rule]["rank_fallback_only_caught"] += 1
                            results["strict_by_magnitude"][rule][
                                f"{plan['magnitude']}:rank_fallback_only"
                            ] += 1
                        else:
                            results["strict_by_magnitude"][rule][
                                f"{plan['magnitude']}:strict_no_finding"
                            ] += 1
                    effective = status
                    if status == "MISSED" and engine_hit is not None:
                        effective = "CAUGHT"
                        results["by_rule"][rule]["engine_attribution_rescued"] += 1
                    results["by_rule"][rule][f"classifier_{status.lower()}"] += 1
                    results["by_magnitude"][rule][f"{plan['magnitude']}:{effective}"] += 1
                    if effective == "CAUGHT":
                        results["by_rule"][rule]["caught"] += 1
                    elif effective == "MISSED":
                        results["by_rule"][rule]["missed"] += 1
                    elif effective == "SHOWN_AS_QUESTION":
                        results["by_rule"][rule]["shown_as_question"] += 1
                    if rule == "R-J6" and page_uid and mutated_run_id:
                        if level_result is None:
                            level_result = detect_level_consistency(db, mutated_run_id)
                        diagnosis = level_diagnosis(
                            level_result,
                            page_uid=page_uid,
                            original_rank=plan.get("level_rank")
                            if plan.get("level_rank") is not None
                            else level_rank(plan["identity"]),
                            new_text=str(plan["new_text"]),
                        )
                        results["engine_reasons"][f"R-J6:{diagnosis['outcome']}"] += 1
                        results["rank"]["plans"] += 1
                        if plan.get("rank_expected_to_change"):
                            results["rank"]["rank_expected_to_change"] += 1
                        if diagnosis["rank_order_changed"]:
                            rank_changed += 1
                    elif rule == "R-J1" and page_uid and mutated_run_id:
                        nearby = _near_annotation(
                            annotations, page_uid, str(plan["new_text"]), plan["bbox"]
                        )
                        category = (
                            annotation_reason_category(nearby)
                            if nearby is not None
                            else "no_annotation_near_mutated_value"
                        )
                        results["engine_reasons"][f"R-J1:{category}"] += 1
            finally:
                db.close()
    results["rank"]["rank_actually_changed"] = rank_changed
    for rule in results["by_rule"]:
        results["by_rule"][rule] = _counts(results["by_rule"][rule])
    for rule in results["by_magnitude"]:
        results["by_magnitude"][rule] = _counts(results["by_magnitude"][rule])
    for rule in results["strict_by_magnitude"]:
        results["strict_by_magnitude"][rule] = _counts(results["strict_by_magnitude"][rule])
    results["engine_reasons"] = _counts(results["engine_reasons"])
    _write(out_path, results)
    return results


# ---------------------------------------------------------------------------
# Assemble
# ---------------------------------------------------------------------------


def assemble(
    step1_path: Path,
    step2_path: Path,
    step3_path: Path,
    shadow_path: Path,
    out_path: Path,
) -> dict[str, Any]:
    payload = {
        "phase": "EV-1C",
        "correction": "EV-1C-F (R-J1 realised-delta fix, window-derived magnitudes, strict R-J6)",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": "Counts only. No drawing text, title, identifier, file name or page content.",
        "method": {
            "engine_confirmed": "persisted comparison / R-J6 level check / R-J1 chain / R-I1 duplicate extent on the unmutated EV-0A run",
            "strict_detectable": "EV-1B phase-strict label: a value-blind counterpart on ANOTHER sheet",
            "diagnosis": "the mutated run's own persisted annotation/level/chain fields, reduced to bounded categories",
            "new_classes": "EV-1B pipeline unchanged (identity control, EV-1A edit, pixel-clean stratum); R-J1 magnitudes are measured against the SEGMENT and derived from the engine's rounding allowance and admission tolerance (within allowance / admissible window / above admission)",
            "realised_delta_guard": "a plan is planted only when |new/old - 1| equals its declared relative delta within half a printed step (levels: the mm delta)",
            "rj6_attribution": "strict = finding marker bbox within 30 pt; rank fallback = same page pair and rank, reported separately",
            "shadow_signature": "ambiguous/observed + unique stable line + two terminations + one explicit scale + mm + value contradicts span x scale (persisted measurement_corroboration.status=contradicted)",
        },
        "step1_engine_confirmed": _load(step1_path),
        "step2_miss_diagnosis": _load(step2_path),
        "step3_new_mutation_classes": _load(step3_path),
        "step4_contradiction_shadow": _load(shadow_path),
        "not_established": [
            "sample size is small and the sets are known (non-blind)",
            "no human adjudication of any miss or mutation",
            "the planted population is not a statistical sample of real drafting errors",
            "R-J1 fires only inside the (rounding allowance, admission tolerance] window; a larger change is refused at admission by design and is not a recall miss",
            "the persisted R-J6 finding payload carries no marker bbox, so strict marker attribution cannot be earned from it",
            "the contradiction signature is a single-run state, not a proof that the value is wrong",
        ],
    }
    payload["privacy"] = privacy_scan(payload)
    _write(out_path, payload)
    return payload


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    labels = sub.add_parser("labels", help="Step 1: engine-confirmed labels.")
    labels.add_argument("--ledger", required=True)
    labels.add_argument("--inventory", required=True)
    labels.add_argument("--ev1b-results", required=True)
    labels.add_argument("--out", required=True)
    labels.add_argument("--private", required=True)

    rerun = sub.add_parser("rerun", help="Step 2a: re-run selected mutated batches.")
    rerun.add_argument("--ledger", required=True)
    rerun.add_argument("--inventory", required=True)
    rerun.add_argument("--private", required=True)
    rerun.add_argument("--work-root", required=True)
    rerun.add_argument("--index", required=True)
    rerun.add_argument("--timeout", type=int, default=1800)

    diagnose = sub.add_parser("diagnose", help="Step 2b: engine reasons for misses.")
    diagnose.add_argument("--index", required=True)
    diagnose.add_argument("--ledger", required=True)
    diagnose.add_argument("--private", required=True)
    diagnose.add_argument("--inventory", required=True)
    diagnose.add_argument("--out", required=True)

    plant = sub.add_parser("plant", help="Step 3: R-J1 and R-J6 mutations.")
    plant.add_argument("--inventory", required=True)
    plant.add_argument("--work-root", required=True)
    plant.add_argument("--ledger-out", required=True)
    plant.add_argument("--out", required=True)
    plant.add_argument("--timeout", type=int, default=1800)

    merge = sub.add_parser("assemble", help="Merge counts-only step files.")
    merge.add_argument("--step1", required=True)
    merge.add_argument("--step2", required=True)
    merge.add_argument("--step3", required=True)
    merge.add_argument("--shadow", required=True)
    merge.add_argument("--out", required=True)

    args = parser.parse_args(argv)
    if args.command == "labels":
        step, labels_payload = label_plans(
            Path(args.ledger), Path(args.inventory), Path(args.ev1b_results)
        )
        _write(Path(args.out), step)
        _write(Path(args.private), {"step": "1_private_labels", "labels": labels_payload})
        print(json.dumps({"totals": step["totals"], "denominator": step["recall_denominator"]}, sort_keys=True))
    elif args.command == "rerun":
        payload = rerun_selected(
            Path(args.ledger),
            Path(args.inventory),
            Path(args.private),
            Path(args.work_root),
            Path(args.index),
            args.timeout,
        )
        print(json.dumps({"batches": payload["batches"], "planted": payload["planted_edits"], "errors": payload["errors"]}, sort_keys=True))
    elif args.command == "diagnose":
        payload = diagnose_misses(
            Path(args.index),
            Path(args.ledger),
            Path(args.private),
            Path(args.inventory),
            Path(args.out),
        )
        print(json.dumps({"strict": payload["strict"], "outside": payload["outside_tolerance"]["plans"]}, sort_keys=True))
    elif args.command == "plant":
        payload = plant_new_classes(
            Path(args.inventory),
            Path(args.work_root),
            Path(args.ledger_out),
            Path(args.out),
            args.timeout,
        )
        print(json.dumps({"by_rule": payload["by_rule"], "batches": payload["batches"]}, sort_keys=True))
    elif args.command == "assemble":
        payload = assemble(
            Path(args.step1), Path(args.step2), Path(args.step3), Path(args.shadow), Path(args.out)
        )
        print(json.dumps({"phase": payload["phase"], "out": str(args.out)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
