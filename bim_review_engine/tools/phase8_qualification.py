"""Phase 8 — reproducible Engineering Skills qualification (offline).

Compares the persisted skills-disabled 0.6.3 baseline analysis of the synthetic GT
fixture against the new skill-enabled *deterministic* dimension-consistency
analysis, from the same persisted Phase-1/2 evidence.

The baseline half reads the already-persisted 0.6.3 (``skills_enabled = 0``) runs
(findings + comparisons + token usage) read-only; skill-enabled runs are excluded
so the skill's own finding can never count as a baseline hit. The skill half
re-runs the deterministic native dimension extractor and comparator over the same
evidence (no model, no network). The comparison therefore isolates the analytical
value the skill adds without requiring a second live (paid) model run.

IMPORTANT — this offline harness measures only the *deterministic* skill pass,
which uses 0 model tokens. The complete live skill-enabled workflow is NOT always
0-token: skills schedule model ``observation_extract`` fallback tasks (for example,
the dimension skill for pages whose native text does not resolve comparable
dimensions). ``live_skill_enabled_fallback`` sums every skill-bound task of the
source run (all skills), so a future skill's fallback is counted too.

``live_skill_enabled_fallback`` reports that fallback with an explicit ``status``:

* ``measured`` — counted and summed from the persisted ``visual_tasks`` /
  ``visual_usage`` rows of the source run (read-only); a genuine zero is a valid
  measurement.
* ``recorded_historical_baseline`` — the accepted constants, used only when the
  source run cannot be measured; never presented as newly measured data.
* ``unavailable`` — neither a measurement nor a recorded baseline is available.

The recorded baseline is retained for reproducibility and is never silently
substituted for a measured value (including when the measurement is zero or
differs from the recorded numbers).

Usage:
    python -m tools.phase8_qualification \
        --fixture-db <bim_review.sqlite3> \
        [--manifest .kilo/live-acceptance-061/ground_truth_manifest.json] \
        [--out snapshots/phase8/phase8-qualification.json]
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

from bim_engine.constants import (  # noqa: E402
    CSTATE_COMPARABLE_DIFFERENT,
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_DIMENSION_CONSISTENCY_VERSION,
    VCAT_DIMENSION_CONFLICT,
)
from bim_engine.skill_dimension import (  # noqa: E402
    compare_dimension_pairs,
    detect_default_unit,
    extract_native_dimensions,
)

DEFAULT_MANIFEST = REPO / ".kilo" / "live-acceptance-061" / "ground_truth_manifest.json"
DEFAULT_OUT = REPO / "snapshots" / "phase8" / "phase8-qualification.json"

# Measured on the accepted Phase-8 live skill-enabled run
# (`vis-20261013-082236-1142a3d5`) and verified from the persisted `visual_tasks`
# and `visual_usage` rows: the dimension skill's model fallback added 2
# `observation_extract` tasks, 3,910 tokens and $0.001300. Recorded as the
# Engineering Skills baseline for the next expansion. The *deterministic* skill
# pass itself remains 0-token; only the live fallback adds model workload.
LIVE_FALLBACK_MODEL_TASKS = 2
LIVE_FALLBACK_TOTAL_TOKENS = 3910
LIVE_FALLBACK_COST_USD = 0.0013
LIVE_FALLBACK_SOURCE_RUN = "vis-20261013-082236-1142a3d5"


class _RO:
    """A read-only sqlite3 wrapper exposing the ``.conn`` the engine expects."""

    def __init__(self, path: Path):
        self.conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        self.conn.row_factory = sqlite3.Row

    def close(self):
        self.conn.close()


def _page_map(conn, run_id: str) -> dict[str, str]:
    return {
        r["full_identifier"]: r["page_uid"]
        for r in conn.execute(
            "SELECT page_uid, full_identifier FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        )
    }


def _connected_pairs(conn, run_id: str) -> frozenset:
    node = {r["node_id"]: r for r in conn.execute(
        "SELECT * FROM relationship_nodes WHERE run_id = ?", (run_id,))}
    pairs = set()
    for e in conn.execute("SELECT * FROM relationship_edges WHERE run_id = ?", (run_id,)):
        if e["edge_type"] not in ("drawing_mentions_drawing", "drawing_references_drawing"):
            continue
        s, d = node.get(e["src_node_id"]), node.get(e["dst_node_id"])
        if not s or not d:
            continue
        a, b = s["page_uid"], d["page_uid"]
        if a and b and a != b:
            pairs.add(frozenset((a, b)))
    return frozenset(pairs)


def _mentions(text: str | None, *needles: str) -> bool:
    t = (text or "").lower()
    return all(n.lower() in t for n in needles)


def _baseline_gt2_surfaced(findings, comparisons, plan_uid, sect_uid) -> bool:
    """Did the baseline surface the 7200-vs-7500 plan/section discrepancy?"""
    for f in findings:
        blob = " ".join(str(f[k] or "") for k in
                        ("title_is", "summary_is", "detail_is", "comparison_json"))
        if _mentions(blob, "7200", "7500"):
            return True
    for c in comparisons:
        pair = {c["source_page_uid"], c["target_page_uid"]}
        if pair == {plan_uid, sect_uid} and c["comparison_state"] == CSTATE_COMPARABLE_DIFFERENT:
            return True
    return False


def _baseline_false_positive(findings, comparisons, needles: tuple[str, ...]) -> bool:
    for f in findings:
        blob = " ".join(str(f[k] or "") for k in ("title_is", "summary_is", "detail_is"))
        if _mentions(blob, *needles):
            return True
    return False


def _recorded_baseline() -> dict:
    """The accepted live measurement, kept as a recorded (not re-measured) baseline."""
    return {
        "source_run": LIVE_FALLBACK_SOURCE_RUN,
        "model_tasks": LIVE_FALLBACK_MODEL_TASKS,
        "total_tokens": LIVE_FALLBACK_TOTAL_TOKENS,
        "cost_estimate_usd": LIVE_FALLBACK_COST_USD,
        "note": (
            "Recorded from the accepted Phase-8 live skill-enabled run "
            f"({LIVE_FALLBACK_SOURCE_RUN}); kept for reproducibility and NOT a "
            "per-run measurement."
        ),
    }


def measure_live_fallback(conn, source_run: str) -> dict | None:
    """Measure the live skill-bound model fallback from persisted rows (read-only).

    Correlates skill-bound ``visual_tasks`` with their ``visual_usage`` records for
    the given run on both ``visual_run_id`` and ``task_id``. Returns a dict when the
    run exists and its skill-bound tasks have usable usage rows (a genuine zero is a
    valid measurement); returns ``None`` when the run is absent or when skill-bound
    tasks exist but have no usage records to measure.
    """
    if conn.execute(
        "SELECT 1 FROM visual_runs WHERE visual_run_id = ?", (source_run,)
    ).fetchone() is None:
        return None
    task_ids = [
        r["task_id"]
        for r in conn.execute(
            "SELECT task_id FROM visual_tasks WHERE visual_run_id = ? AND skill_id IS NOT NULL",
            (source_run,),
        )
    ]
    model_tasks = len(task_ids)
    if model_tasks == 0:
        return {
            "source_run": source_run,
            "model_tasks": 0,
            "tasks_with_usage": 0,
            "total_tokens": 0,
            "cost_estimate_usd": 0.0,
            "usage_complete": True,
        }
    marks = ",".join("?" * len(task_ids))
    usage = conn.execute(
        "SELECT task_id, total_tokens, cost_estimate "
        f"FROM visual_usage WHERE visual_run_id = ? AND task_id IN ({marks})",
        [source_run, *task_ids],
    ).fetchall()
    if not usage:
        return None
    tasks_with_usage = len({r["task_id"] for r in usage})
    # A NULL token/cost value is *unknown*, not a measured zero; treat it as
    # incomplete rather than silently coalescing it to 0. Multiple usage rows for
    # one task (retries) are summed deliberately -- that is the actual spend.
    has_unknown = any(r["total_tokens"] is None or r["cost_estimate"] is None for r in usage)
    return {
        "source_run": source_run,
        "model_tasks": model_tasks,
        "tasks_with_usage": tasks_with_usage,
        "total_tokens": sum(r["total_tokens"] or 0 for r in usage),
        # Reported to the benchmark's 4-decimal (sub-cent) precision.
        "cost_estimate_usd": round(sum(r["cost_estimate"] or 0 for r in usage), 4),
        "usage_complete": tasks_with_usage == model_tasks and not has_unknown,
    }


def _live_fallback_status(measured, recorded):
    """Resolve ``(status, model_tasks, total_tokens, cost, note)`` from a measurement."""
    if measured is not None:
        return (
            "measured",
            measured["model_tasks"],
            measured["total_tokens"],
            measured["cost_estimate_usd"],
            "Values measured from persisted visual_tasks/visual_usage for the source run.",
        )
    if recorded:
        return (
            "recorded_historical_baseline",
            recorded["model_tasks"],
            recorded["total_tokens"],
            recorded["cost_estimate_usd"],
            "Measurement unavailable for the source run (run absent, or skill-bound "
            "tasks have no usage records); using the recorded historical baseline, "
            "which is not newly measured.",
        )
    return (
        "unavailable",
        None,
        None,
        None,
        "No measurement and no recorded baseline available.",
    )


def build_live_fallback(conn, source_run: str = LIVE_FALLBACK_SOURCE_RUN, recorded=None) -> dict:
    """Build the ``live_skill_enabled_fallback`` block.

    Distinguishes ``measured`` / ``recorded_historical_baseline`` / ``unavailable``
    and never presents the recorded constants as newly measured data.
    """
    if recorded is None:
        recorded = _recorded_baseline()
    measured = measure_live_fallback(conn, source_run)
    if measured is not None:
        measured = dict(measured)
        measured["matches_recorded_baseline"] = bool(recorded) and (
            measured["model_tasks"] == recorded["model_tasks"]
            and measured["total_tokens"] == recorded["total_tokens"]
            and round(measured["cost_estimate_usd"], 4)
            == round(recorded["cost_estimate_usd"], 4)
        )
    status, model_tasks, total_tokens, cost, note = _live_fallback_status(measured, recorded)
    block = {
        "status": status,
        "model_tasks": model_tasks,
        "tasks_with_usage": measured["tasks_with_usage"] if measured else None,
        "usage_complete": measured["usage_complete"] if measured else None,
        "total_tokens": total_tokens,
        "cost_estimate_usd": cost,
        "source_run": source_run,
        "measured": measured,
        "recorded_historical_baseline": recorded or None,
        "note": note + (
            " The complete skill-enabled workflow therefore does NOT always use zero "
            "additional model tasks/tokens."
        ),
    }
    if measured is not None and not measured["usage_complete"]:
        block["note"] = (
            "PARTIAL measurement: some skill-bound tasks have no usable usage records, "
            "so the reported totals under-report the live fallback and are NOT complete. "
            + block["note"]
        )
    return block


def run_qualification(fixture_db: Path, manifest_path: Path) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    db = _RO(fixture_db)
    try:
        conn = db.conn
        run_row = conn.execute("SELECT run_id FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()
        run_id = run_row["run_id"]
        vrun = conn.execute(
            "SELECT * FROM visual_runs WHERE run_id = ? ORDER BY started_at DESC LIMIT 1",
            (run_id,),
        ).fetchone()
        vrid = vrun["visual_run_id"] if vrun else None
        # The baseline is every persisted *skills-disabled* 0.6.3 visual analysis of
        # this fixture: a dimension discrepancy is only "surfaced" if a skills-off
        # run surfaced it. Skill-enabled runs are compared separately and must never
        # be folded into the baseline, or the skill's own finding would count as a
        # baseline hit.
        baseline_ids = [
            r["visual_run_id"]
            for r in conn.execute(
                "SELECT visual_run_id FROM visual_runs WHERE run_id = ? AND skills_enabled = 0",
                (run_id,),
            )
        ]
        vrun_count = len(baseline_ids)
        if baseline_ids:
            marks = ",".join("?" * len(baseline_ids))
            findings = conn.execute(
                f"SELECT * FROM visual_findings WHERE visual_run_id IN ({marks})",
                baseline_ids,
            ).fetchall()
            comparisons = conn.execute(
                f"SELECT * FROM visual_comparisons WHERE visual_run_id IN ({marks})",
                baseline_ids,
            ).fetchall()
        else:
            findings = []
            comparisons = []

        pages = _page_map(conn, run_id)
        plan_uid = pages.get("90001-ST-101-00001-1-00-A01")
        sect_uid = pages.get("90001-ST-101-00003-1-00-A01")
        elev_uid = pages.get("90001-ST-101-00002-1-00-A01")
        notes_uid = pages.get("90001-ST-101-00006-1-00-A01")

        # --- baseline (0.6.3 live) -------------------------------------------------
        baseline = {
            "visual_runs_analyzed": vrun_count,
            "findings": len(findings),
            "comparisons": len(comparisons),
            "gt2_surfaced": _baseline_gt2_surfaced(findings, comparisons, plan_uid, sect_uid),
            "gt3_false_positive": _baseline_false_positive(findings, comparisons, ("7.2",)),
            "gt1_false_positive": _baseline_false_positive(findings, comparisons, ("5400",)),
            "gt7_false_positive": _baseline_false_positive(findings, comparisons, ("7200",)),
        }
        if baseline_ids:
            marks = ",".join("?" * len(baseline_ids))
            usage = conn.execute(
                "SELECT COALESCE(SUM(input_tokens),0) i, COALESCE(SUM(output_tokens),0) o, "
                "COALESCE(SUM(total_tokens),0) t, COALESCE(SUM(cost_estimate),0) c, COUNT(*) n "
                f"FROM visual_usage WHERE visual_run_id IN ({marks})",
                baseline_ids,
            ).fetchone()
        else:
            usage = {"i": 0, "o": 0, "t": 0, "c": 0.0, "n": 0}
        baseline["usage"] = {
            "calls": usage["n"], "input_tokens": usage["i"],
            "output_tokens": usage["o"], "total_tokens": usage["t"],
            "cost_estimate": round(usage["c"], 6),
        }

        # --- skill-enabled (deterministic native path) -----------------------------
        started = time.perf_counter()
        default_unit = detect_default_unit(db, run_id)
        per_page = {}
        for ident, puid in pages.items():
            per_page[puid] = extract_native_dimensions(db, run_id, puid, ident,
                                                      default_unit=default_unit)
        connected = _connected_pairs(conn, run_id)
        all_obs = [o for v in per_page.values() for o in v]
        analysis = compare_dimension_pairs(all_obs, connected_pairs=connected)
        runtime_s = time.perf_counter() - started

        conflicts_by_elem = {}
        for c in analysis.conflicts:
            conflicts_by_elem.setdefault(c.element_identifier, []).append(c)

        gt2_conflicts = [
            c for c in analysis.conflicts
            if c.element_identifier == "GRID A-B"
            and {c.source.raw_value, c.target.raw_value} == {"7200", "7500"}
            and {c.source.page_uid, c.target.page_uid} == {plan_uid, sect_uid}
        ]
        gt3_equal = [
            (a, b) for a, b in analysis.equal_pairs
            if a.element_identifier == "GRID A-B"
            and {a.raw_value, b.raw_value} == {"7200", "7.2 m"}
        ]
        gt1_false_positive = any(
            c.element_identifier == "GRID B-C" for c in analysis.conflicts
        )
        notes_observations = [o for o in per_page.get(notes_uid, [])]

        skill = {
            "dimension_observations": len(all_obs),
            "comparable_observations": len(analysis.comparable_observations),
            "incomparable_observations": len(analysis.incomparable),
            "conflicts": len(analysis.conflicts),
            "equal_pairs": len(analysis.equal_pairs),
            "pairs_compared": len(connected),
            "gt2_surfaced": bool(gt2_conflicts),
            "gt2_evidence": (
                {
                    "element": gt2_conflicts[0].element_identifier,
                    "property": gt2_conflicts[0].property_name,
                    "direction": gt2_conflicts[0].direction,
                    "source": {
                        "drawing": "90001-ST-101-00001-1-00-A01",
                        "value": gt2_conflicts[0].source.raw_value,
                        "pdf_x": gt2_conflicts[0].source.pdf_x,
                        "pdf_y": gt2_conflicts[0].source.pdf_y,
                    },
                    "target": {
                        "drawing": "90001-ST-101-00003-1-00-A01",
                        "value": gt2_conflicts[0].target.raw_value,
                        "pdf_x": gt2_conflicts[0].target.pdf_x,
                        "pdf_y": gt2_conflicts[0].target.pdf_y,
                    },
                    "delta": gt2_conflicts[0].delta,
                }
                if gt2_conflicts else None
            ),
            "gt3_equivalent_recognized": bool(gt3_equal),
            "gt1_false_positive": gt1_false_positive,
            "gt7_false_positive": bool(notes_observations),
            "unit_normalization": {
                "7.2 m -> mm": elev_uid in per_page
                and any(o.raw_value == "7.2 m" and o.value == 7200.0 for o in per_page[elev_uid]),
            },
            "runtime_s": round(runtime_s, 4),
            "deterministic_pass": {
                "model_tokens": 0,
                "added_model_tasks": 0,
                "note": (
                    "Offline deterministic skill pass over native text + axis geometry; "
                    "no model or network call. This measures the deterministic half only "
                    "and must not be read as the whole skill-enabled workflow."
                ),
            },
            # Derived read-only from persisted visual_tasks/visual_usage for the
            # recorded source run; never silently substitutes the recorded constants.
            "live_skill_enabled_fallback": build_live_fallback(conn, LIVE_FALLBACK_SOURCE_RUN),
        }

        metrics = {
            "dimension_discrepancy": {
                "true_positive": 1 if skill["gt2_surfaced"] else 0,
                "false_positive": int(skill["gt1_false_positive"])
                + int(skill["gt7_false_positive"]),
                "false_negative": 0 if skill["gt2_surfaced"] else 1,
            },
            "equivalent_units_correct": bool(skill["gt3_equivalent_recognized"]),
            "baseline_dimension_discrepancy": {
                "true_positive": 1 if baseline["gt2_surfaced"] else 0,
                "false_positive": int(baseline["gt1_false_positive"])
                + int(baseline["gt3_false_positive"])
                + int(baseline["gt7_false_positive"]),
                "false_negative": 0 if baseline["gt2_surfaced"] else 1,
            },
        }
        return {
            "fixture_id": manifest.get("fixture_id"),
            "synthetic": manifest.get("synthetic"),
            "confidential": manifest.get("confidential"),
            "baseline_0_6_3": baseline,
            "skill_enabled": skill,
            "skill": {
                "skill_id": SKILL_DIMENSION_CONSISTENCY,
                "skill_version": SKILL_DIMENSION_CONSISTENCY_VERSION,
                "category": VCAT_DIMENSION_CONFLICT,
            },
            "metrics": metrics,
            "limitations": [
                "The skill half measured here is deterministic (native text + axis "
                "geometry) and makes no live model call, so it uses 0 model tokens; the "
                "model-assisted extraction contract is validated by unit tests, not by "
                "this offline run.",
                "The baseline is the persisted skills-disabled 0.6.3 run(s) only; "
                "skill-enabled runs are excluded from the baseline.",
                "The complete live skill-enabled workflow is NOT 0-token: the dimension "
                "skill adds model observation_extract fallback tasks for pages whose "
                "native text does not resolve comparable dimensions. The fallback is "
                "reported in live_skill_enabled_fallback as measured (from persisted "
                "visual_tasks/visual_usage) or as the recorded historical baseline when "
                "the source run cannot be measured -- never as a universal zero.",
            ],
        }
    finally:
        db.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fixture-db", required=True)
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    result = run_qualification(Path(args.fixture_db), Path(args.manifest))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
