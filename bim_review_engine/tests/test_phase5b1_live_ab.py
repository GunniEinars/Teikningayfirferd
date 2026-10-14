"""Phase 5B.1 — live specialist-prompt A/B qualification (opt-in, bounded).

Frozen, controlled comparison of two *system* prompts on identical
non-confidential synthetic engineering fixtures, with identical task schemas,
model, image settings and evaluation rules:

* A = a neutral extraction instruction with no persona.
* B = the current shared specialist methodology (``DISCOVERY_SYSTEM``).

The benchmark's expected answers are NEVER placed in either prompt; they exist
only in this file as hidden ground truth used for scoring.

This test performs live network calls, so it is skipped unless ``BIM_LIVE_AB=1``
is set. It is deliberately tiny (2 fixtures x 2 prompts = 4 requests) to respect
the qualification budget. It writes structured evidence next to the report
directory and prints a comparison summary.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import fitz
import pytest

from bim_engine import vision
from bim_engine.visual_schema import DISCOVERY_SYSTEM

pytestmark = pytest.mark.skipif(
    os.environ.get("BIM_LIVE_AB") != "1",
    reason="live A/B qualification is opt-in (set BIM_LIVE_AB=1)",
)

MODEL = "deepseek-flash"

# Neutral control system prompt (A): same output contract, no persona/method.
NEUTRAL_SYSTEM = (
    "You extract structured data from a single engineering drawing image. "
    "Report only what the image visibly shows; if a value is not present, "
    "leave the corresponding list empty. "
    "Respond with a single JSON object and nothing else."
)

USER_PROMPT = (
    "Read this engineering drawing and return JSON with exactly these keys: "
    '{"drawing_identifiers": ["string"], "dimensions": ["string"], '
    '"markers": ["string"], "notes": ["string"]}. '
    "drawing_identifiers: every full drawing/document number printed on the "
    "sheet, verbatim. dimensions: every printed dimension value, verbatim "
    "(include the unit if one is printed). markers: every section/detail/view "
    "marker label printed on the sheet (repeat a label if it appears more than "
    "once). notes: brief verbatim notes. Do not invent values."
)

# Hidden ground truth (never sent to the model).
FIXTURES = {
    "clean": {
        "lines": [
            ("Verkefni: DEMO21", 60),
            ("Teikning nr: 77031-TC-902-20000-1-10-A41", 110),
            ("Stærð: B = 300 mm", 170),
            ("Hæð: H = 450 mm", 210),
            ("Snið 1", 280),
        ],
        "identifiers": {"77031-TC-902-20000-1-10-A41"},
        "dimensions": {"300", "450"},
        "markers": {"1"},
    },
    "repeated_marker": {
        "lines": [
            ("Teikning nr: 77031-TC-902-20000-3-ZZ-014", 60),
            ("Snið 3", 120),
            ("Snið 3", 200),
            ("B = 250 mm", 260),
        ],
        "identifiers": {"77031-TC-902-20000-3-ZZ-014"},
        "dimensions": {"250"},
        "markers": {"3"},
    },
}


def _render_fixture(lines, path: Path) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=1200, height=900)
    for text, y in lines:
        page.insert_text((60, y), text, fontsize=22)
    pix = page.get_pixmap(dpi=150)
    png = pix.tobytes("png")
    path.write_bytes(png)
    doc.close()
    return png


def _extract_json(text: str) -> dict | None:
    if not text:
        return None
    s, e = text.find("{"), text.rfind("}")
    if s == -1 or e <= s:
        return None
    try:
        obj = json.loads(text[s : e + 1])
    except Exception:
        return None
    return obj if isinstance(obj, dict) else None


def _normalize_tokens(values) -> set[str]:
    out: set[str] = set()
    for v in values or []:
        if v is None:
            continue
        s = str(v).strip()
        if not s:
            continue
        out.add(s)
    return out


def _dimension_tokens(values) -> set[str]:
    """Digits found in each value, e.g. 'B = 300 mm' -> '300'."""
    out: set[str] = set()
    for v in values or []:
        digits = "".join(ch for ch in str(v) if ch.isdigit())
        if digits:
            out.add(digits)
    return out


def _score(parsed: dict | None, truth: dict) -> dict:
    if parsed is None:
        return {
            "schema_valid": False,
            "identifier_hit": False,
            "dimension_recall": 0.0,
            "marker_hit": False,
            "fabricated_identifiers": 0,
        }
    ids = _normalize_tokens(parsed.get("drawing_identifiers"))
    dims = _dimension_tokens(parsed.get("dimensions"))
    markers = _normalize_tokens(parsed.get("markers"))
    truth_dims = set(truth["dimensions"])
    known_ids = truth["identifiers"]
    fabricated = {
        i
        for i in ids
        if i not in known_ids
        # ignore obviously non-identifier tokens (very short strings)
        and len(i) >= 6
    }
    return {
        "schema_valid": all(
            k in parsed for k in ("drawing_identifiers", "dimensions", "markers")
        ),
        "identifier_hit": bool(ids & known_ids),
        "dimension_recall": (
            len(dims & truth_dims) / len(truth_dims) if truth_dims else 1.0
        ),
        "marker_hit": bool(markers & truth["markers"]),
        "fabricated_identifiers": len(fabricated),
    }


def _run(system_prompt: str, png: bytes, label: str):
    provider = vision.DeepSeekVisionProvider(
        api_key=os.environ.get("DEEPSEEK_API_KEY"),
        authorized=True,
        thinking=False,
        json_mode=True,
        max_output_tokens=512,
        image_detail="high",
        max_retries=1,
    )
    request = vision.VisionRequest(
        task_kind="discovery",
        request_fingerprint=f"ab-{label}",
        prompt_version="ab-5b.1",
        response_schema_version="ab-1",
        system_prompt=system_prompt,
        user_prompt=USER_PROMPT,
        images=[
            vision.ImageInput(
                media_type="image/png", data=png, label=label, page_uid=label
            )
        ],
        context={},
        max_output_tokens=512,
        timeout_s=90.0,
    )
    response = provider.analyze(request)
    return response


def test_live_ab_specialist_prompt(tmp_path):
    if not os.environ.get("DEEPSEEK_API_KEY"):
        pytest.skip("no credential configured")

    prompts = {"A_neutral": NEUTRAL_SYSTEM, "B_specialist": DISCOVERY_SYSTEM}
    evidence: dict = {"model": MODEL, "fixtures": {}, "totals": {}}
    totals = {
        k: {
            "requests": 0,
            "schema_valid": 0,
            "identifier_hit": 0,
            "dimension_recall_sum": 0.0,
            "marker_hit": 0,
            "fabricated_identifiers": 0,
            "network_errors": 0,
        }
        for k in prompts
    }

    for name, truth in FIXTURES.items():
        png = _render_fixture(truth["lines"], tmp_path / f"{name}.png")
        evidence["fixtures"][name] = {"expected": {
            "identifiers": sorted(truth["identifiers"]),
            "dimensions": sorted(truth["dimensions"]),
            "markers": sorted(truth["markers"]),
        }, "prompts": {}}
        for pkey, system in prompts.items():
            response = _run(system, png, f"{name}-{pkey}")
            totals[pkey]["requests"] += 1
            if not response.ok:
                totals[pkey]["network_errors"] += 1
            parsed = _extract_json(response.text or "")
            score = _score(parsed, truth)
            evidence["fixtures"][name]["prompts"][pkey] = {
                "ok": response.ok,
                "http_status": response.http_status,
                "finish_reason": response.finish_reason,
                "raw_text": (response.text or "")[:1000],
                "score": score,
            }
            if score["schema_valid"]:
                totals[pkey]["schema_valid"] += 1
            if score["identifier_hit"]:
                totals[pkey]["identifier_hit"] += 1
            totals[pkey]["dimension_recall_sum"] += score["dimension_recall"]
            if score["marker_hit"]:
                totals[pkey]["marker_hit"] += 1
            totals[pkey]["fabricated_identifiers"] += score["fabricated_identifiers"]

    for pkey in prompts:
        t = totals[pkey]
        n = max(1, t["requests"])
        evidence["totals"][pkey] = {
            **t,
            "dimension_recall_avg": t["dimension_recall_sum"] / n,
        }

    reports = Path(__file__).resolve().parents[1] / "data" / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "live_ab_prompt.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\n=== LIVE A/B RESULTS ===")
    print(json.dumps(evidence["totals"], ensure_ascii=False, indent=2))

    # Qualification gate: both prompts must produce schema-valid JSON, and the
    # specialist prompt must not fabricate identifiers. (A full accuracy
    # judgement is made from the printed metrics, not a brittle assertion.)
    for pkey in prompts:
        assert totals[pkey]["schema_valid"] == totals[pkey]["requests"]
    assert totals["B_specialist"]["fabricated_identifiers"] == 0
