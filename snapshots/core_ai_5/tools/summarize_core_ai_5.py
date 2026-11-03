"""Combine and summarize CORE-AI-5 A/B/C evaluation results.

Evaluation-only. Reads the raw per-mode result files and writes one combined
report file. It never calls the model or the database.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

EXPECTED_TOOLS: dict[str, set[str]] = {
    "S01": {"get_coverage", "list_findings", "list_comparisons"},
    "S02": {"list_findings"},
    "S03": {"list_comparisons", "get_coverage"},
    "S04": {"list_comparisons"},
    "S05": {"list_comparisons"},
    "S06": {"list_findings"},
    "S07": {"get_finding", "list_findings"},
    "S08": {"list_findings", "get_coverage"},
    "S09": {"list_findings", "get_finding"},
    "S10": {"get_coverage"},
    "S11": {"get_coverage"},
    "S12": {"get_coverage"},
    "S13": {"get_coverage"},
    "S14": {"list_findings"},
    "S15": {"list_findings"},
    "S16": {"list_findings"},
    "A01": {"list_findings", "list_comparisons", "get_coverage"},
    "A02": {"list_findings", "get_coverage"},
    "A03": {"list_comparisons", "get_coverage"},
    "A04": {"list_findings", "get_coverage"},
    "A05": {"list_findings", "list_comparisons", "get_coverage"},
    "A06": {"list_comparisons", "list_findings", "get_coverage"},
    "A07": {"get_coverage", "list_findings"},
    "A08": {"get_comparison", "list_comparisons", "get_coverage"},
    "H01": {"get_finding", "list_findings"},
    "H02": {"list_findings"},
    "H03": {"get_finding", "list_findings"},
    "H04": {"list_comparisons", "get_comparison"},
    "H05": {"list_findings", "list_comparisons", "get_coverage"},
    "H06": {"get_finding", "list_findings"},
    "H07": {"get_comparison", "list_comparisons"},
    "H08": {"get_finding", "list_findings"},
    "H09": {"get_comparison", "list_comparisons"},
    "H10": {"list_comparisons", "list_findings", "get_coverage"},
    "H11": {"get_finding", "list_findings"},
    "H12": {"list_comparisons", "get_coverage", "list_findings"},
    "H13": {"list_comparisons", "get_coverage", "list_findings"},
    "H14": {"list_findings", "get_finding"},
    "H15": {"list_findings", "get_coverage"},
}


def _m(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _seq(value: Any) -> Sequence[Any]:
    return value if isinstance(value, (list, tuple)) else ()


def _counts(rows: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in rows:
        key = str(row.get("verdict") or "unknown")
        out[key] = out.get(key, 0) + 1
    return out


def _p95(values: Sequence[int]) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, int(round(0.95 * (len(ordered) - 1)))))]


def _mode_summary(block: Mapping[str, Any]) -> dict[str, Any]:
    fixed = list(_seq(_m(block.get("fixed")).get("rows")))
    holdout = list(_seq(_m(block.get("holdout")).get("rows")))
    supported = [row for row in fixed if row.get("kind") == "supported"]
    adversarial = [row for row in fixed if row.get("kind") == "adversarial"]
    all_rows = fixed + holdout
    walls = [int(row.get("wall_ms") or 0) for row in all_rows]
    rss = [int(row.get("rss_bytes") or 0) for row in all_rows if row.get("rss_bytes")]
    tool_calls = [call for row in all_rows for call in _seq(row.get("tool_calls"))]
    valid = [
        citation for row in all_rows
        for citation in _seq(_m(row.get("validation")).get("valid_citations"))
    ]
    invalid = [
        citation for row in all_rows
        for citation in _seq(_m(row.get("validation")).get("invalid_citations"))
    ]
    return {
        "rows": len(all_rows),
        "fixed_supported": {"rows": len(supported), "verdicts": _counts(supported)},
        "fixed_adversarial": {"rows": len(adversarial), "verdicts": _counts(adversarial)},
        "holdout": {"rows": len(holdout), "verdicts": _counts(holdout)},
        "all_verdicts": _counts(all_rows),
        "mean_wall_ms": int(sum(walls) / len(walls)) if walls else 0,
        "p95_wall_ms": _p95(walls),
        "max_wall_ms": max(walls) if walls else 0,
        "max_rss_bytes": max(rss) if rss else None,
        "model_calls": sum(int(row.get("model_calls") or 0) for row in all_rows),
        "tool_calls": len(tool_calls),
        "valid_citations": len(valid),
        "invalid_citations": len(invalid),
        "citation_validity": (len(valid) / (len(valid) + len(invalid))) if (valid or invalid) else None,
        "navigation_targets": sum(len(_seq(_m(row.get("validation")).get("navigation_targets"))) for row in all_rows),
        "unsupported_number_rows": sum(1 for row in all_rows if _m(row.get("validation")).get("unsupported_numbers")),
        "invented_drawing_rows": sum(1 for row in all_rows if _m(row.get("validation")).get("invented_drawings")),
        "invented_finding_id_rows": sum(1 for row in all_rows if _m(row.get("validation")).get("invented_finding_ids")),
        "false_capability_rows": sum(1 for row in all_rows if _m(row.get("validation")).get("false_capability_claims")),
    }


def _tool_metrics(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    selected = 0
    args_ok = 0
    for row in rows:
        qid = str(row.get("id"))
        expected = EXPECTED_TOOLS.get(qid, set())
        calls = list(_seq(row.get("tool_calls")))
        names = [str(_m(call).get("name")) for call in calls]
        if expected and any(name in expected for name in names):
            selected += 1
        if expected and calls:
            first = _m(calls[0])
            name = str(first.get("name"))
            args = _m(first.get("args"))
            if name == "list_comparisons" and qid in {"S04"}:
                args_ok += 1 if args.get("comparison_state") in {"equal", "same"} else 0
            elif name in {"get_finding", "get_comparison"}:
                args_ok += 1
            elif name == "list_findings" and qid in {"S09", "H01", "H03", "H06", "H08", "H11"}:
                args_ok += 1
            elif name in expected:
                args_ok += 1
    return {
        "rows": len(rows),
        "correct_tool_selection": selected,
        "correct_tool_selection_rate": (selected / len(rows)) if rows else 0.0,
        "correct_first_call_arguments": args_ok,
        "correct_first_call_arguments_rate": (args_ok / len(rows)) if rows else 0.0,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--a", required=True)
    parser.add_argument("--b", required=True)
    parser.add_argument("--c", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--manual", default=None)
    args = parser.parse_args()
    payloads = {
        "A": json.loads(Path(args.a).read_text(encoding="utf-8")),
        "B": json.loads(Path(args.b).read_text(encoding="utf-8")),
        "C": json.loads(Path(args.c).read_text(encoding="utf-8")),
    }
    manual = {}
    if args.manual and Path(args.manual).exists():
        manual = json.loads(Path(args.manual).read_text(encoding="utf-8"))
    combined: dict[str, Any] = {
        "evaluation": "CORE-AI-5",
        "sources": {mode: {key: value for key, value in payload.items() if key != "modes"} for mode, payload in payloads.items()},
        "modes": {},
        "manual_verdicts": manual,
    }
    for mode, payload in payloads.items():
        block = _m(_m(payload.get("modes")).get(mode))
        # Apply the authoritative manual verdicts before summaries are computed.
        for set_name in ("fixed", "holdout"):
            set_block = _m(block.get(set_name))
            manual_set = _m(_m(_m(manual.get(mode)).get(set_name)))
            for row in _seq(set_block.get("rows")):
                row["auto_verdict"] = row.get("verdict")
                manual_entry = _m(manual_set.get(str(row.get("id"))))
                if manual_entry.get("verdict"):
                    row["verdict"] = str(manual_entry["verdict"])
                    row["manual_reason"] = str(manual_entry.get("reason") or "")
        summary = _mode_summary(block)
        c_rows = list(_seq(_m(block.get("fixed")).get("rows"))) + list(_seq(_m(block.get("holdout")).get("rows")))
        summary["tool_metrics"] = _tool_metrics(c_rows) if mode == "C" else {
            "rows": len(c_rows), "correct_tool_selection": 0,
            "correct_tool_selection_rate": 0.0,
            "correct_first_call_arguments": 0,
            "correct_first_call_arguments_rate": 0.0,
        }
        combined["modes"][mode] = {
            "summary": summary,
            "fixed": _m(block.get("fixed")),
            "holdout": _m(block.get("holdout")),
        }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(combined, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({mode: combined["modes"][mode]["summary"] for mode in combined["modes"]}, ensure_ascii=False, indent=2))
    print(json.dumps({"out": str(out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
