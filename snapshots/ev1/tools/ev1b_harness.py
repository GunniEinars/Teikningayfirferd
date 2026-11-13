"""EV-1B harness: plant printed-value mutations, run production, classify.

For each batch:
- apply the selected mutations to a disposable copy (EV-1A ``replace_native_text``);
- also apply the same pipeline with ``new_text == old_text`` (IDENTITY control);
- run the production native full-review equivalent into fresh isolated roots;
- classify every planted mutation against the identity run;
- keep the unmutated EV-0A root only for the noise-per-100-sheets figure.

Counts only are written to ``snapshots/ev1/results.json``. The mutation ledger
under ``%TEMP%`` is read here but never printed or copied into the result.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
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

from mutate_pdf import replace_native_text  # noqa: E402
import ev1b_classifier as classifier  # noqa: E402

DB_FILENAME = "bim_review.sqlite3"
BRIDGE = REPO_ROOT / "desktop" / "bridge" / "bim_bridge.py"
CLASSES = (
    "element_mark_dimension",
    "named_level",
    "property_statement_value",
    "schedule_table_value",
    "chain_member",
    "unlabelled_dimension",
)


def _copy_tree_hardlink(source: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    for root, dirs, files in os.walk(source):
        root_path = Path(root)
        relative = root_path.relative_to(source)
        destination_dir = target / relative
        destination_dir.mkdir(parents=True, exist_ok=True)
        for name in files:
            src = root_path / name
            dst = destination_dir / name
            if dst.exists():
                continue
            try:
                os.link(src, dst)
            except OSError:
                shutil.copy2(src, dst)


def _copy_one(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


def _bridge(args: Sequence[str], timeout: int) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.pop("BIM_V2_DEV", None)
    env.pop("BIM_V2_QUALIFICATION_ROOT", None)
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
    )


def _last_json(stdout: str) -> dict[str, Any] | None:
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            return payload
    return None


def run_production(source_root: Path, data_dir: Path, timeout: int) -> tuple[str | None, str | None]:
    data_dir.mkdir(parents=True, exist_ok=True)
    scan = _bridge(
        ["scan", "--data-dir", str(data_dir), "--source", str(source_root)],
        timeout=timeout,
    )
    if scan.returncode != 0:
        return None, f"scan_exit_{scan.returncode}"
    payload = _last_json(scan.stdout)
    run_id = None
    if payload and payload.get("ok"):
        data = payload.get("data") or {}
        run_id = data.get("run_id")
    if not run_id:
        return None, "scan_no_run_id"
    steps = [
        ["pipeline", "--data-dir", str(data_dir), "--run-id", str(run_id), "--step", "extract"],
        ["pipeline", "--data-dir", str(data_dir), "--run-id", str(run_id), "--step", "index"],
        [
            "pipeline",
            "--data-dir",
            str(data_dir),
            "--run-id",
            str(run_id),
            "--step",
            "detect",
            "--native-dimension-comparison",
        ],
    ]
    for step in steps:
        completed = _bridge(step, timeout=timeout)
        if completed.returncode != 0:
            return str(run_id), f"step_{step[step.index('--step') + 1]}_exit_{completed.returncode}"
    return str(run_id), None


def _page_uids(conn: sqlite3.Connection, run_id: str) -> set[str]:
    rows = conn.execute(
        "SELECT page_uid FROM run_pages WHERE run_id = ?", (run_id,)
    ).fetchall()
    return {str(row[0]) for row in rows}


def _page_map(
    conn: sqlite3.Connection, run_id: str
) -> dict[tuple[str, int], str]:
    """Map ``(rel_path, page_index)`` to this run's page UID.

    Page UIDs are run-scoped: a mutated copy re-indexed into a fresh run has
    different UIDs, so a mutation recorded against the EV-0A run must be
    translated by its stable source-page coordinates.
    """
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


def _page_count(conn: sqlite3.Connection, run_id: str) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM run_pages WHERE run_id = ?", (run_id,)
    ).fetchone()
    return int(row[0]) if row else 0


def _baseline_counts(data_root: Path) -> dict[str, Any]:
    db_path = data_root / DB_FILENAME
    if not db_path.exists():
        return {"available": False}
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT run_id FROM runs ORDER BY created_at DESC, rowid DESC LIMIT 1"
        ).fetchone()
        if not row:
            return {"available": False}
        run_id = str(row["run_id"])
        pages = _page_uids(conn, run_id)
        findings = classifier.current_findings(conn, run_id, pages)
        comparisons = classifier.current_comparisons(conn, run_id, pages)
        return {
            "available": True,
            "pages": _page_count(conn, run_id),
            "findings": len(findings),
            "comparisons": len(comparisons),
        }
    finally:
        conn.close()


def _apply_mutations(
    source_root: Path,
    target_root: Path,
    plans: Sequence[Mapping[str, Any]],
    work_dir: Path,
    identity: bool,
) -> list[dict[str, Any]]:
    """Copy the source tree, apply plans in order, return per-plan edit records."""
    _copy_tree_hardlink(source_root, target_root)
    records: list[dict[str, Any]] = []
    font_dir = work_dir / "fonts"
    for plan in plans:
        target = target_root / str(plan["rel_path"])
        if not target.exists():
            records.append({"mutation_id": plan["mutation_id"], "planted": False, "failure": "source_missing"})
            continue
        new_text = str(plan["old_text"]) if identity else str(plan["new_text"])
        tmp = work_dir / f"tmp_{plan['mutation_id'].replace(':', '_')}.pdf"
        result = replace_native_text(
            target,
            tmp,
            int(plan["page_index"]),
            plan["bbox"],
            str(plan["old_text"]),
            new_text,
            font_dir=font_dir,
        )
        record = {
            "mutation_id": plan["mutation_id"],
            "edit_saved": result.edit_saved,
            "engine_text_found": result.engine_text_found,
            "bbox_close": result.bbox_close,
            "pixels_only_in_region": result.pixels_only_in_region,
            "font_source": result.font_source,
            "failure": result.failure_reason,
            "planted": False,
        }
        if identity:
            # The identity control always keeps the text; a failed edit is a
            # failed control, not a failed mutation.
            if result.edit_saved and result.engine_text_found:
                os.replace(tmp, target)
            elif tmp.exists():
                tmp.unlink()
            record["identity_applied"] = bool(result.edit_saved and result.engine_text_found)
            records.append(record)
            continue

        clean = bool(
            result.edit_saved
            and result.engine_text_found
            and result.bbox_close
            and result.pixels_only_in_region is True
        )
        planted = bool(result.edit_saved and result.engine_text_found and result.bbox_close)
        if planted:
            os.replace(tmp, target)
        elif tmp.exists():
            tmp.unlink()
        record["planted"] = planted
        record["edit_unclean"] = bool(planted and not clean)
        records.append(record)
    return records


def _open_ro(data_root: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{data_root / DB_FILENAME}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def classify_batch(
    plans: Sequence[Mapping[str, Any]],
    edit_records: Sequence[Mapping[str, Any]],
    mutated_data: Path,
    identity_data: Path,
) -> dict[str, Any]:
    records = {record["mutation_id"]: dict(record) for record in edit_records}
    planted = [
        plan
        for plan in plans
        if (record := records.get(plan["mutation_id"])) and record.get("planted")
    ]
    result: dict[str, Any] = {
        "planted": len(planted),
        "unclean": 0,
        "classification": [],
        "noise_findings": 0,
        "identity": {},
        "errors": [],
    }
    if not planted:
        return result
    try:
        identity_conn = _open_ro(identity_data)
        mutated_conn = _open_ro(mutated_data)
    except sqlite3.Error as exc:
        result["errors"].append(f"db_open:{type(exc).__name__}")
        return result
    try:
        identity_run = identity_conn.execute(
            "SELECT run_id FROM runs ORDER BY created_at DESC, rowid DESC LIMIT 1"
        ).fetchone()
        mutated_run = mutated_conn.execute(
            "SELECT run_id FROM runs ORDER BY created_at DESC, rowid DESC LIMIT 1"
        ).fetchone()
        if not identity_run or not mutated_run:
            result["errors"].append("run_missing")
            return result
        identity_run_id = str(identity_run[0])
        mutated_run_id = str(mutated_run[0])
        identity_pages = _page_uids(identity_conn, identity_run_id)
        mutated_pages = _page_uids(mutated_conn, mutated_run_id)
        mutated_page_map = _page_map(mutated_conn, mutated_run_id)
        translated: list[dict[str, Any]] = []
        for plan in planted:
            page_uid = mutated_page_map.get(
                (str(plan["rel_path"]), int(plan["page_index"]))
            )
            if page_uid is None:
                result["errors"].append("mutated_page_not_found")
                return result
            translated.append(dict(plan, page_uid=page_uid))
        translated_by_id = {item["mutation_id"]: item for item in translated}
        identity_findings = classifier.current_findings(
            identity_conn, identity_run_id, identity_pages
        )
        mutated_findings = classifier.current_findings(
            mutated_conn, mutated_run_id, mutated_pages
        )
        identity_comparisons = classifier.current_comparisons(
            identity_conn, identity_run_id, identity_pages
        )
        mutated_comparisons = classifier.current_comparisons(
            mutated_conn, mutated_run_id, mutated_pages
        )
        result["identity"] = {
            "findings": len(identity_findings),
            "comparisons": len(identity_comparisons),
        }
        classifications = classifier.classify_batch(
            translated,
            identity_findings,
            identity_comparisons,
            mutated_findings,
            mutated_comparisons,
        )
        by_id = {item["mutation_id"]: item for item in classifications}
        for plan in planted:
            translated_plan = translated_by_id[plan["mutation_id"]]
            record = records[plan["mutation_id"]]
            if record.get("edit_unclean"):
                result["unclean"] += 1
                result["classification"].append(
                    {
                        "mutation_id": plan["mutation_id"],
                        "status": "edit_unclean",
                        "reason": "pixels_or_bbox_unclean",
                        "font_source": record.get("font_source"),
                        "magnitude": plan.get("magnitude"),
                    }
                )
                continue
            classification = by_id.get(plan["mutation_id"]) or {
                "status": "MISSED",
                "caught_by": None,
                "question_by": None,
            }
            reason = None
            if classification["status"] == "MISSED":
                reason = classifier.missed_reason(
                    mutated_conn,
                    mutated_run_id,
                    translated_plan,
                    mutated_comparisons,
                )
            result["classification"].append(
                {
                    "mutation_id": plan["mutation_id"],
                    "status": classification["status"],
                    "reason": reason,
                    "caught_by": classification.get("caught_by"),
                    "question_by": classification.get("question_by"),
                    "font_source": record.get("font_source"),
                    "magnitude": plan.get("magnitude"),
                }
            )
        result["noise_findings"] = classifier.unattributed_new_findings(
            identity_findings, mutated_findings, translated
        )
        result["mutated_findings"] = len(mutated_findings)
        result["mutated_comparisons"] = len(mutated_comparisons)
    finally:
        identity_conn.close()
        mutated_conn.close()
    return result


def run_ledger(
    ledger_path: Path,
    work_root: Path,
    out_path: Path,
    inventory_path: Path,
    family_filter: set[str] | None,
    batch_limit: int | None,
    step_timeout: int,
) -> dict[str, Any]:
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    inventory = json.loads(inventory_path.read_text(encoding="utf-8-sig"))
    entries = {str(item.get("family")): item for item in inventory.get("families", [])}
    run_root = work_root / f"run-{time.strftime('%Y%m%d-%H%M%S')}"
    run_root.mkdir(parents=True, exist_ok=True)

    results: dict[str, Any] = {
        "phase": "EV-1B",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": "Counts only. The mutation ledger is under %TEMP% and was not read into this file.",
        "method": {
            "identity_control": "replace_native_text with new_text == old_text on the same spans",
            "caught": "new current finding, or comparison changed to different/open, citing the mutated page within 30 pt",
            "shown_as_question": "new open question/inquiry/limitation citing the page, not a finding",
            "missed": "neither; persisted engine reason recorded",
            "noise": "new current findings in the mutated run not attributable to any mutation",
            "tolerances": {
                "dimension_admission_relative": 0.02,
                "level_tolerance_mm": 5.0,
                "opening_property_exact": True,
            },
        },
        "families": [],
        "totals": {},
        "not_established": [
            "sample size is small and the sets are known (non-blind)",
            "no human adjudication of any finding or mutation",
            "mutation realism: the replacement font is not always the original",
            "the planted population is not a statistical sample of real drafting errors",
        ],
    }
    by_class_totals: dict[str, Counter[str]] = {
        name: Counter() for name in CLASSES
    }
    magnitude_totals: dict[str, Counter[str]] = defaultdict(Counter)
    font_totals: dict[str, Counter[str]] = defaultdict(Counter)
    baseline_pages_total = 0
    baseline_findings_total = 0
    baseline_comparisons_total = 0
    identity_delta_findings = 0
    identity_delta_comparisons = 0
    noise_total = 0
    pages_total = 0

    for family_block in ledger.get("families", []):
        family = str(family_block.get("family"))
        if family_filter and family not in family_filter:
            continue
        entry = entries.get(family)
        if not entry or not entry.get("data_root"):
            continue
        source_root = Path(entry["data_root"]).parent / "src"
        if not source_root.is_dir():
            results["families"].append({"family": family, "included": False, "skip_reason": "source_copy_missing"})
            continue
        plans_by_id = {
            str(plan["mutation_id"]): plan for plan in family_block.get("plans", [])
        }
        batches = family_block.get("batches") or []
        if batch_limit is not None:
            batches = batches[:batch_limit]

        baseline = _baseline_counts(Path(entry["data_root"]))
        family_result: dict[str, Any] = {
            "family": family,
            "included": True,
            "pages": int(baseline.get("pages") or 0),
            "native_pages": int((entry.get("pdf") or {}).get("native_pages") or 0),
            "baseline": baseline,
            "batches": [],
            "classes": {
                name: {
                    "planted": 0,
                    "detectable_in_principle": 0,
                    "detectable_clean": 0,
                    "undetectable_by_design": 0,
                    "undetectable_clean": 0,
                    "edit_failed": 0,
                    "edit_unclean": 0,
                    "caught": 0,
                    "shown_as_question": 0,
                    "missed": 0,
                    "missed_reasons": Counter(),
                    "by_magnitude": Counter(),
                    "by_font": Counter(),
                }
                for name in CLASSES
            },
            "noise_findings": 0,
            "identity_delta": {"findings": 0, "comparisons": 0},
        }
        if baseline.get("available"):
            baseline_pages_total += int(baseline["pages"])
            baseline_findings_total += int(baseline["findings"])
            baseline_comparisons_total += int(baseline["comparisons"])

        for batch_index, batch_descriptor in enumerate(batches):
            plan_ids = batch_descriptor.get("plans") or batch_descriptor
            plans = [plans_by_id[str(plan_id)] for plan_id in plan_ids if str(plan_id) in plans_by_id]
            if not plans:
                continue
            batch_root = run_root / family / f"batch-{batch_index:02d}"
            batch_root.mkdir(parents=True, exist_ok=True)
            mutated_src = batch_root / "mutated_src"
            identity_src = batch_root / "identity_src"
            mutated_data = batch_root / "mutated_data"
            identity_data = batch_root / "identity_data"
            edit_records = _apply_mutations(
                source_root, mutated_src, plans, batch_root / "edit", identity=False
            )
            identity_records = _apply_mutations(
                source_root, identity_src, plans, batch_root / "identity_edit", identity=True
            )
            mutated_run, mutated_error = run_production(mutated_src, mutated_data, step_timeout)
            identity_run, identity_error = run_production(identity_src, identity_data, step_timeout)
            batch_result: dict[str, Any] = {
                "batch_index": batch_index,
                "plans": len(plans),
                "mutated_run_error": mutated_error,
                "identity_run_error": identity_error,
                "identity_edits": sum(1 for item in identity_records if item.get("identity_applied")),
            }
            if mutated_error or identity_error:
                batch_result["classification"] = [
                    {"mutation_id": plan["mutation_id"], "status": "batch_error", "reason": mutated_error or identity_error}
                    for plan in plans
                ]
            else:
                batch_result.update(
                    classify_batch(plans, edit_records, mutated_data, identity_data)
                )
            identity_block = batch_result.get("identity") or {}
            # The identity run is a control for edit side effects; its count
            # difference from the unmutated baseline is reported, not hidden.
            family_result["identity_delta"]["findings"] += int(identity_block.get("findings") or 0) - int(baseline.get("findings") or 0)
            family_result["identity_delta"]["comparisons"] += int(identity_block.get("comparisons") or 0) - int(baseline.get("comparisons") or 0)
            family_result["noise_findings"] += int(batch_result.get("noise_findings") or 0)
            family_result["batches"].append(batch_result)

            records = {item["mutation_id"]: item for item in edit_records}
            for plan in plans:
                record = records.get(plan["mutation_id"])
                if record is None or not record.get("planted"):
                    family_result["classes"][str(plan["class_name"])]["edit_failed"] += 1
            for item in batch_result.get("classification", []):
                plan = plans_by_id.get(item["mutation_id"])
                if plan is None:
                    continue
                class_name = str(plan["class_name"])
                counter = family_result["classes"][class_name]
                if item["status"] == "batch_error":
                    continue
                counter["planted"] += 1
                if plan.get("detectable_in_principle"):
                    counter["detectable_in_principle"] += 1
                else:
                    counter["undetectable_by_design"] += 1
                if item["status"] == "edit_unclean":
                    counter["edit_unclean"] += 1
                    continue
                if plan.get("detectable_in_principle"):
                    counter["detectable_clean"] += 1
                else:
                    counter["undetectable_clean"] += 1
                magnitude = str(item.get("magnitude") or "unknown")
                font = str(item.get("font_source") or "unknown")
                counter["by_magnitude"][f"{magnitude}:{item['status']}"] += 1
                counter["by_font"][f"{font}:{item['status']}"] += 1
                magnitude_totals[class_name][f"{magnitude}:{item['status']}"] += 1
                font_totals[class_name][f"{font}:{item['status']}"] += 1
                if item["status"] == "CAUGHT":
                    counter["caught"] += 1
                elif item["status"] == "SHOWN_AS_QUESTION":
                    counter["shown_as_question"] += 1
                elif item["status"] == "MISSED":
                    counter["missed"] += 1
                    counter["missed_reasons"][str(item.get("reason") or "unknown")] += 1
        # Serialize Counters and aggregate totals.
        for class_name, counter in family_result["classes"].items():
            counter["missed_reasons"] = dict(sorted(counter["missed_reasons"].items()))
            counter["by_magnitude"] = dict(sorted(counter["by_magnitude"].items()))
            counter["by_font"] = dict(sorted(counter["by_font"].items()))
            by_class_totals[class_name].update(
                {
                    "planted": counter["planted"],
                    "detectable_in_principle": counter["detectable_in_principle"],
                    "detectable_clean": counter["detectable_clean"],
                    "undetectable_by_design": counter["undetectable_by_design"],
                    "undetectable_clean": counter["undetectable_clean"],
                    "edit_failed": counter["edit_failed"],
                    "edit_unclean": counter["edit_unclean"],
                    "caught": counter["caught"],
                    "shown_as_question": counter["shown_as_question"],
                    "missed": counter["missed"],
                }
            )
            for reason, amount in counter["missed_reasons"].items():
                by_class_totals[class_name][f"missed:{reason}"] += amount
        noise_total += family_result["noise_findings"]
        pages_total += family_result["pages"]
        results["families"].append(family_result)

    # Totals and derived measures.
    totals: dict[str, Any] = {
        "families_included": len([item for item in results["families"] if item.get("included")]),
        "batches": sum(len(item.get("batches") or []) for item in results["families"]),
        "pages": pages_total,
        "baseline": {
            "pages": baseline_pages_total,
            "findings": baseline_findings_total,
            "comparisons": baseline_comparisons_total,
            "findings_per_100_sheets": round(
                (baseline_findings_total / baseline_pages_total * 100.0), 3
            )
            if baseline_pages_total
            else None,
        },
        "identity_vs_baseline": {
            "findings_delta": identity_delta_findings,
            "comparisons_delta": identity_delta_comparisons,
        },
        "noise": {
            "unattributed_new_findings": noise_total,
            "per_100_sheets": round(noise_total / pages_total * 100.0, 3) if pages_total else None,
        },
        "by_class": {},
    }
    for class_name in CLASSES:
        counter = by_class_totals[class_name]
        planted = counter["planted"]
        detectable = counter["detectable_in_principle"]
        caught = counter["caught"]
        totals["by_class"][class_name] = {
            "planted": planted,
            "detectable_in_principle": detectable,
            "detectable_clean": counter["detectable_clean"],
            "undetectable_by_design": counter["undetectable_by_design"],
            "undetectable_clean": counter["undetectable_clean"],
            "edit_failed": counter["edit_failed"],
            "edit_unclean": counter["edit_unclean"],
            "caught": caught,
            "shown_as_question": counter["shown_as_question"],
            "missed": counter["missed"],
            "recall": {"numerator": caught, "denominator": counter["detectable_clean"]},
            "blindness": {
                "numerator": counter["undetectable_by_design"],
                "denominator": planted,
            },
            "missed_reasons": {
                key.split("missed:", 1)[1]: value
                for key, value in counter.items()
                if key.startswith("missed:")
            },
            "by_magnitude": dict(sorted(magnitude_totals[class_name].items())),
            "by_font": dict(sorted(font_totals[class_name].items())),
        }
    results["totals"] = totals
    results["gate"] = _gate(totals)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    return results


def _gate(totals: Mapping[str, Any]) -> dict[str, Any]:
    by_class = totals.get("by_class") or {}
    gaps = []
    for class_name, values in by_class.items():
        numerator = values["recall"]["numerator"]
        denominator = values["recall"]["denominator"]
        if denominator:
            gaps.append((class_name, denominator - numerator, numerator, denominator))
    gaps.sort(key=lambda item: item[1], reverse=True)
    largest = gaps[0][0] if gaps else None
    return {
        "largest_recall_gap_class": largest,
        "largest_recall_gap": {
            "missed": gaps[0][1],
            "caught": gaps[0][2],
            "detectable": gaps[0][3],
        }
        if gaps
        else None,
        "note": "Counts only; the reviewer chooses the next pillar at EV-G1.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="Run the mutation batches and write results.json.")
    run.add_argument("--ledger", required=True)
    run.add_argument("--inventory", default=str(REPO_ROOT / "snapshots" / "ev0" / "inventory.json"))
    run.add_argument("--work-root", required=True)
    run.add_argument("--out", required=True)
    run.add_argument("--families", default=None)
    run.add_argument("--batch-limit", type=int, default=None)
    run.add_argument("--step-timeout", type=int, default=1800)
    args = parser.parse_args(argv)
    if args.command != "run":
        return 2
    family_filter = (
        {item.strip() for item in args.families.split(",") if item.strip()}
        if args.families
        else None
    )
    results = run_ledger(
        Path(args.ledger),
        Path(args.work_root),
        Path(args.out),
        Path(args.inventory),
        family_filter,
        args.batch_limit,
        args.step_timeout,
    )
    print(json.dumps(results["totals"], sort_keys=True, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
