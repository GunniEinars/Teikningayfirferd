"""Build sanitized coverage and assistant summaries from case evidence.

Only counts, states and boolean flags are emitted. Drawing text, filenames,
identifiers, coordinates, measurement values and assistant answer text are
never copied into the repository.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "cases"


def main() -> int:
    coverage = []
    assistant = []
    for path in sorted(CASES.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        contract = payload.get("contract") or {}
        cov = contract.get("coverage") or {}
        mode = (cov.get("analysis_mode") or {}).get("v2") or {}
        ocr = contract.get("ocr") or {}
        funnel = payload.get("funnel") or {}
        subjects = sum(
            int(value or 0)
            for value in (funnel.get("subject_associations") or {}).values()
        )
        coverage.append(
            {
                "case": payload.get("case"),
                "pages": contract.get("pages"),
                "annotations": (contract.get("engineering_evidence") or {}).get(
                    "annotations_total"
                ),
                "ocr_annotations": (contract.get("engineering_evidence") or {}).get(
                    "annotations_ocr"
                ),
                "subjects": subjects,
                "comparisons": (contract.get("comparisons") or {}).get("total"),
                "comparisons_current": (contract.get("comparisons") or {}).get("current"),
                "findings": (contract.get("counts") or {}).get("findings_total"),
                "engineering_rules": cov.get("engineering_rules"),
                "overall_status": cov.get("overall_status"),
                "v2_partial_coverage": mode.get("partial_coverage"),
                "v2_engineering_complete": mode.get("engineering_complete"),
                "ocr_required_pages": ocr.get("required_pages"),
                "ocr_completed_pages": ocr.get("completed_pages"),
                "ocr_geometry_corroborated": ocr.get("geometry_corroborated"),
                "ocr_comparison_admitted": ocr.get("comparison_admitted"),
                "provider_responses": 0,
            }
        )
        questions = payload.get("assistant") or {}
        assistant.append(
            {
                "case": payload.get("case"),
                "intents": {
                    label: {
                        "intent": value.get("intent"),
                        "status": value.get("status"),
                    }
                    for label, value in questions.items()
                },
                "answered": sum(
                    1 for value in questions.values() if value.get("status") == "answered"
                ),
                "unsupported": sum(
                    1
                    for value in questions.values()
                    if value.get("status") == "unsupported"
                ),
                "assistant_version": (payload.get("assistant_info") or {}).get(
                    "version"
                ),
                "model_used": False,
                "network_used": False,
            }
        )

    (ROOT / "coverage-summary.json").write_text(
        json.dumps(
            {
                "record": "sanitized-corpus-coverage",
                "generated_from": "snapshots/full_integration/cases",
                "cases": coverage,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (ROOT / "assistant-verification.json").write_text(
        json.dumps(
            {
                "record": "sanitized-assistant-intent-verification",
                "generated_from": "snapshots/full_integration/cases",
                "cases": assistant,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps({"cases": len(coverage)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
