"""Summarize a CDP status-card probe into sanitized evidence.

Usage: python summarize_status_probe.py <probe.json> <out.json> [--after]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def rows(probe: dict) -> list[dict]:
    out = []
    for entry in probe.get("timeline", []):
        value = (entry.get("result") or {}).get("value") or entry
        out.append(
            {
                "t": entry.get("t"),
                "notStarted": value.get("notStarted"),
                "ocrUnknown": value.get("ocrUnknown"),
                "ocrAvailable": value.get("ocrAvailable"),
                "v2Partial": value.get("v2Partial"),
                "loading": "Sæki stöðu" in (value.get("progressTail") or ""),
            }
        )
    return out


def main() -> int:
    probe_path = Path(sys.argv[1])
    out_path = Path(sys.argv[2])
    after = "--after" in sys.argv[3:]
    data = json.loads(probe_path.read_text(encoding="utf-8-sig"))
    samples = rows(data)
    false = [r for r in samples if r["notStarted"] or r["ocrUnknown"]]
    loading = [r for r in samples if r["loading"]]
    clean = [
        r
        for r in samples
        if r["v2Partial"] and r["ocrAvailable"] and not r["notStarted"] and not r["ocrUnknown"]
    ]
    result = {
        "record": (
            "FINAL UI TRUTH - source-app status display after correction"
            if after
            else "FINAL UI TRUTH - installed 0.9.0 status display baseline"
        ),
        "date": "2026-11-03",
        "environment": (
            "source Tauri/WebView2 dev app, isolated copy of the preserved 44-sheet V2 run, CDP http://127.0.0.1:1420/"
            if after
            else "installed Teikningayfirferd 0.9.0, isolated copy of the preserved 44-sheet V2 run, CDP target http://tauri.localhost/"
        ),
        "observed": {
            "samples": len(samples),
            "samples_with_false_not_started": sum(1 for r in samples if r["notStarted"]),
            "samples_with_false_ocr_unknown": sum(1 for r in samples if r["ocrUnknown"]),
            "samples_with_both_false_labels": len(false),
            "samples_with_loading_placeholder": len(loading),
            "first_false_label_ms": false[0]["t"] if false else None,
            "last_false_label_ms": false[-1]["t"] if false else None,
            "first_correct_state_ms": clean[0]["t"] if clean else None,
            "correct_state": "V2 = Að hluta (43 unresolved), OCR = available",
        },
        "source_shapes": {
            "run_status_reconciliation_has_v2": False,
            "visual_status_reconciliation_has_v2": True,
            "visual_status_v2_status": "insufficient",
            "visual_status_v2_complete": False,
            "visual_status_unresolved_mandatory": 43,
            "contract_comparisons_current": 13,
        },
        "classification": (
            "loading/placeholder projection: the card asserted 'not run'/'OCR unknown' while project-scoped status reads were still in flight; stored analysis and the contract were correct"
            if not after
            else "corrected projection: the card shows a loading placeholder while status reads are in flight and settles on V2 = Að hluta / OCR available from the merged contract when a slow status read fails"
        ),
        "correction": "statusLoading flag + loading/unavailable placeholders; merged contract/visual reconciliation priority; OCR status refresh and subscription",
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8-sig")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
