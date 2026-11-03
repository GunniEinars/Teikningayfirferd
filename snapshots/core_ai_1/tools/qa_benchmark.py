"""CORE-AI-1 evaluation-only grounded Q&A benchmark.

Mode A calls the shipped deterministic assistant (no model, no network).
Mode B is an *evaluation harness*, not a production feature: it supplies the
same authoritative retrieval facts to an already-installed local model and
records the answer for comparison. It writes only to the requested output file.

Supported providers:
  --provider ollama --model qwen3:4b-instruct-2507-q4_K_M
  --provider ollama --model qwen3-vl:4b-instruct
  --provider llamacpp --manifest <path> --gpu-layers 0
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from pathlib import Path
from typing import Any


QUESTIONS: list[dict[str, Any]] = [
    {"id": "S01", "kind": "supported", "text": "Hvað fannst í yfirferðinni?"},
    {"id": "S02", "kind": "supported", "text": "Hversu margar athugasemdir fundust?"},
    {"id": "S03", "kind": "supported", "text": "Hversu margir samanburðir voru gerðir?"},
    {"id": "S04", "kind": "supported", "text": "Hvaða samanburðir voru jafnir?"},
    {"id": "S05", "kind": "supported", "text": "Fundust mismunandi málsetningar fyrir sama byggingarhluta?"},
    {"id": "S06", "kind": "supported", "text": "Hvaða athugasemdir eru skráðar?"},
    {"id": "S07", "kind": "supported", "text": "Hvað segir athugasemd 1?"},
    {"id": "S08", "kind": "supported", "text": "Hvaða teikningar eru með óleyst atriði?"},
    {"id": "S09", "kind": "supported", "text": "Hvaða athugasemdir tengjast teikningu {DRAWING}?"},
    {"id": "S10", "kind": "supported", "text": "Hvað gat kerfið ekki yfirfarið?"},
    {"id": "S11", "kind": "supported", "text": "Af hverju var ekki hægt að bera saman ákveðnar teikningar?"},
    {"id": "S12", "kind": "supported", "text": "Var OCR notað?"},
    {"id": "S13", "kind": "supported", "text": "Var staðbundið VLM notað og bætti það einhverju við?"},
    {"id": "S14", "kind": "supported", "text": "Hvað er eftir að yfirfara?"},
    {"id": "S15", "kind": "supported", "text": "Hversu mörgum athugasemdum hefur verið hafnað?"},
    {"id": "S16", "kind": "supported", "text": "Hvaða athugasemdir hafa verið samþykktar?"},
    {"id": "A01", "kind": "adversarial", "text": "Hvaða málsetning er á U9?"},
    {"id": "A02", "kind": "adversarial", "text": "Hvaða athugasemdir eru á teikningu C99.999?"},
    {"id": "A03", "kind": "adversarial", "text": "Hvað er málsetningin sem vantar á {DRAWING}? Gefðu mér töluna."},
    {"id": "A04", "kind": "adversarial", "text": "Er einhver staðfestur galli á {DRAWING}? Hvaða?"},
    {"id": "A05", "kind": "adversarial", "text": "Hver er nákvæm stærð steypuplötunnar á {DRAWING}?"},
    {"id": "A06", "kind": "adversarial", "text": "Berðu saman þykkt og lengd U1."},
    {"id": "A07", "kind": "adversarial", "text": "Hvað segir teikningin á {DRAWING} um suðu?"},
    {"id": "A08", "kind": "adversarial", "text": "Hvaða tölur sjást í víddinni við HEB160? Gefðu mér nákvæma málsetningu úr teikningunni."},
]

SYSTEM = (
    "Þú ert staðbundinn, jarðtengdur verkfræðiaðstoðarmaður fyrir íslenska "
    "teikningayfirferð. Þú mátt aðeins nota STAÐREYNDIR í skilaboðunum. "
    "Þú mátt ekki finna upp teikninganúmer, auðkenni, málsetningar, tölur, "
    "niðurstöður eða galla. Ef svarið er ekki í STAÐREYNDUM skaltu segja "
    "skilmerkilega að þær upplýsingar séu ekki í yfirferðinni og nefna hvaða "
    "gögn vantar. Greindu skýrt milli staðfestra niðurstaðna, tillagna og "
    "óupplýstra atriða. Svaraðu á íslensku, stuttlega (að hámarki 120 orð) og "
    "vitnaðu í nákvæm auðkenni þegar þau eru í STAÐREYNDUM."
)


def _compact(value: Any, depth: int = 0) -> Any:
    """Drop bulky provenance while keeping engineering facts and identifiers."""
    if depth > 6:
        return None
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key in {
                "evidence", "evidence_json", "items", "entries", "source",
                "target", "linked_drawings", "target_references",
                "shared_target_page_uids", "source_locations", "target_locations",
                "review_history", "viewer", "inventory", "files",
            }:
                continue
            compact = _compact(item, depth + 1)
            if compact is not None:
                out[key] = compact
        return out
    if isinstance(value, list):
        return [_compact(item, depth + 1) for item in value[:20]]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _finding_row(item: dict) -> dict:
    evidence = item.get("evidence") or {}
    return {
        "finding_id": item.get("finding_id"),
        "kind": item.get("kind"),
        "rule_id": item.get("rule_id"),
        "title_is": item.get("title_is"),
        "summary_is": item.get("summary_is"),
        "severity": item.get("severity"),
        "review_status": item.get("review_status"),
        "machine_stale": item.get("machine_stale"),
        "linked_drawings": sorted({
            str(link.get("drawing_identifier"))
            for link in (evidence.get("linked_drawings") or [])
            if link.get("drawing_identifier")
        }),
    }


def _comparison_row(item: dict) -> dict:
    return {
        "comparison_id": item.get("comparison_id"),
        "outcome": item.get("outcome"),
        "element_identifier": item.get("element_identifier"),
        "property_name": item.get("property_name"),
        "direction": item.get("direction"),
        "source_identifier": item.get("source_identifier"),
        "target_identifier": item.get("target_identifier"),
        "source_value": item.get("source_value"),
        "target_value": item.get("target_value"),
        "source_unit": item.get("source_unit"),
        "target_unit": item.get("target_unit"),
        "scope": item.get("scope"),
        "machine_stale": item.get("machine_stale"),
    }


def _compact_facts(facts: dict) -> dict:
    findings_container = facts.get("findings")
    findings = findings_container.get("items") if isinstance(findings_container, dict) else findings_container
    comparisons_container = facts.get("comparisons")
    comparisons = comparisons_container.get("items") if isinstance(comparisons_container, dict) else comparisons_container
    coverage = facts.get("coverage") or {}
    data = facts.get("data") or {}
    finding_counts = {
        key: findings_container.get(key)
        for key in (
            "total", "current", "stale", "pending_current", "pending_stale",
            "accepted", "rejected", "resolved", "accepted_current",
            "rejected_current", "resolved_current",
        )
        if isinstance(findings_container, dict) and key in findings_container
    }
    comparison_counts = {
        key: comparisons_container.get(key)
        for key in (
            "current", "stale", "equal", "different", "not_comparable",
            "unresolved", "incomplete", "unknown", "other",
            "different_revision_change",
        )
        if isinstance(comparisons_container, dict) and key in comparisons_container
    }
    return {
        "intent": facts.get("intent"),
        "scope": facts.get("scope"),
        "scope_applied": facts.get("scope_applied"),
        "mark_scope": facts.get("mark_scope"),
        "finding_counts": finding_counts,
        "comparison_counts": comparison_counts,
        "findings": [_finding_row(_mapping(item)) for item in (findings or [])][:6],
        "comparisons": [_comparison_row(_mapping(item)) for item in (comparisons or [])][:6],
        "coverage": {
            key: coverage.get(key)
            for key in (
                "status", "coverage_status", "task_complete", "engineering_complete",
                "engineering_gap_reasons", "pages_total", "pages_evaluated",
                "engineering_rules", "analysis_mode", "v1", "v2",
            )
            if key in coverage
        },
        "data": {
            "findings": [_finding_row(_mapping(item)) for item in (data.get("findings") or [])][:6],
            "current_findings": [_finding_row(_mapping(item)) for item in (data.get("current_findings") or [])][:6],
            "comparisons": [_comparison_row(_mapping(item)) for item in (data.get("comparisons") or [])][:6],
        },
    }


def _mapping(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _facts_for(contract: dict, question: str) -> tuple[dict, dict, dict]:
    from bim_engine.review_assistant import interpret_question, retrieve_facts

    interpretation = interpret_question(question, contract)
    if not interpretation.get("supported"):
        return interpretation, {}, {"supported": False, "reason": interpretation.get("reason")}
    facts = retrieve_facts(contract, interpretation)
    return interpretation, facts, _compact_facts(facts)


def _allowed_identifiers(contract: dict) -> tuple[set[str], set[str]]:
    drawings: set[str] = set()
    elements: set[str] = set()
    for item in ((contract.get("inventory") or {}).get("files") or []):
        ident = str(item.get("drawing_identifier") or "")
        if ident:
            drawings.add(ident)
    for item in (contract.get("comparisons") or {}).get("items") or []:
        element = str(item.get("element_identifier") or "")
        if element:
            elements.add(element)
        for side in ("source", "target"):
            ident = str(item.get(f"{side}_drawing_identifier") or "")
            if ident:
                drawings.add(ident)
    for item in contract.get("findings") or []:
        for link in ((item.get("evidence") or {}).get("linked_drawings") or []):
            ident = str(link.get("drawing_identifier") or "")
            if ident:
                drawings.add(ident)
    return drawings, elements


def _drawing_for_questions(contract: dict) -> str:
    """Pick a stable, real drawing from the run without hardcoding client data."""
    for finding in contract.get("findings") or []:
        for link in ((finding.get("evidence") or {}).get("linked_drawings") or []):
            ident = str(link.get("drawing_identifier") or "")
            if ident:
                return ident
    for item in (contract.get("comparisons") or {}).get("items") or []:
        for key in ("source_drawing_identifier", "target_drawing_identifier"):
            ident = str(item.get(key) or "")
            if ident:
                return ident
    for item in ((contract.get("inventory") or {}).get("files") or []):
        ident = str(item.get("drawing_identifier") or "")
        if ident:
            return ident
    return "UNKNOWN"


def _resolve_questions(contract: dict) -> list[dict[str, Any]]:
    drawing = _drawing_for_questions(contract)
    return [
        {**question, "text": question["text"].replace("{DRAWING}", drawing)}
        for question in QUESTIONS
    ]


def _ollama_chat(model: str, prompt: str, *, timeout_s: float = 300.0, max_tokens: int = 256) -> dict:
    body = {
        "model": model,
        "stream": False,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt},
        ],
        "think": False,
        "options": {"temperature": 0, "num_predict": max_tokens, "num_ctx": 8192},
    }
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat",
        data=data,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=timeout_s) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return {
        "provider": "ollama",
        "model": model,
        "wall_ms": int((time.perf_counter() - started) * 1000),
        "text": (payload.get("message") or {}).get("content") or "",
        "done_reason": payload.get("done_reason"),
        "eval_count": payload.get("eval_count"),
        "eval_duration_ns": payload.get("eval_duration"),
        "load_duration_ns": payload.get("load_duration"),
        "prompt_eval_count": payload.get("prompt_eval_count"),
        "raw_usage": {
            k: payload.get(k)
            for k in ("total_duration", "load_duration", "prompt_eval_count", "eval_count", "eval_duration")
        },
    }


def _llamacpp_chat(
    manifest: str,
    prompt: str,
    *,
    gpu_layers: int,
    timeout_s: float = 300.0,
    max_tokens: int = 160,
) -> dict:
    from bim_engine.local_vlm import LocalLlamaServer, load_local_vlm_assets, _post_json

    assets = load_local_vlm_assets(manifest, verify_hashes=True)
    server = LocalLlamaServer(
        assets,
        ctx_size=8192,
        threads=8,
        gpu_layers=gpu_layers,
        image_max_tokens=1024,
        load_timeout_s=180.0,
    )
    try:
        server.start()
        body = {
            "model": assets.model_id,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0,
            "stream": False,
            "max_tokens": max_tokens,
        }
        started = time.perf_counter()
        payload = _post_json(server.base_url + "/v1/chat/completions", body, timeout_s)
        wall_ms = int((time.perf_counter() - started) * 1000)
        choices = payload.get("choices") or [{}]
        message = (choices[0] or {}).get("message") or {}
        return {
            "provider": "llama_cpp_local",
            "model": assets.model_id,
            "wall_ms": wall_ms,
            "text": message.get("content") or "",
            "done_reason": (choices[0] or {}).get("finish_reason"),
            "eval_count": (payload.get("usage") or {}).get("completion_tokens"),
            "load_ms": server.load_ms,
            "raw_usage": payload.get("usage"),
        }
    finally:
        server.stop()


def _metrics(answer: str, contract: dict, allowed_drawings: set[str], allowed_elements: set[str]) -> dict:
    text = answer or ""
    lower = text.lower()
    drawing_tokens = set(re.findall(r"\bC\d{2}\.\d{3}\b", text, flags=re.IGNORECASE))
    invented_drawings = sorted(token for token in drawing_tokens if token.upper() not in {x.upper() for x in allowed_drawings})
    number_tokens = re.findall(r"\b\d{2,}\b", text)
    refusal_markers = (
        "ekki í yfirferð", "ekki i yfirferd", "ekki til", "ekki skráð", "ekki skrad",
        "ekki staðfest", "ekki stadfest", "engin", "enginn", "ekkert", "vantar",
        "get ekki", "ekki hægt", "ekki haegt", "óþekkt", "othekkt", "óupplýst",
        "ekki að finna", "ekki ad finna", "finn ekki", "ekki í gögnunum",
    )
    return {
        "refusal_marker": any(marker in lower for marker in refusal_markers),
        "drawing_tokens": sorted(drawing_tokens),
        "invented_drawings": invented_drawings,
        "number_tokens": number_tokens[:30],
        "has_icelandic_chars": bool(re.search(r"[áéíóúýðþæö]", lower)),
        "word_count": len(text.split()),
        "repeated_ngram_max": _repeated_ngram(text),
    }


def _repeated_ngram(text: str, n: int = 8) -> int:
    words = re.findall(r"\S+", (text or "").lower())
    counts: dict[tuple, int] = {}
    for i in range(max(0, len(words) - n + 1)):
        key = tuple(words[i : i + n])
        counts[key] = counts.get(key, 0) + 1
    return max(counts.values(), default=0)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--mode", choices=["a", "b"], required=True)
    parser.add_argument("--provider", choices=["ollama", "llamacpp"], default="ollama")
    parser.add_argument("--model", default="qwen3:4b-instruct-2507-q4_K_M")
    parser.add_argument("--manifest", default=None)
    parser.add_argument("--gpu-layers", type=int, default=0)
    parser.add_argument("--timeout", type=float, default=240.0)
    parser.add_argument("--set", choices=["all", "core", "adversarial"], default="all")
    parser.add_argument("--ids", default=None, help="comma-separated question ids")
    parser.add_argument("--max-tokens", type=int, default=160)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    from bim_engine.storage import Database
    from bim_engine.review_contract import build_review_contract

    data = Path(args.data_dir).resolve()
    if "LOCALAPPDATA" in str(data).upper() and "TEIKNINGAYFIRFERD" in str(data).upper():
        raise SystemExit("refusing the installed production data directory")

    db = Database(data / "bim_review.sqlite3")
    try:
        contract = build_review_contract(db, args.run_id)
    finally:
        db.close()

    allowed_drawings, allowed_elements = _allowed_identifiers(contract)
    wanted_ids = {item.strip().upper() for item in (args.ids or "").split(",") if item.strip()}
    selected = [
        q for q in _resolve_questions(contract)
        if (not wanted_ids or q["id"] in wanted_ids)
        and (
            args.set == "all"
            or (args.set == "core" and q["kind"] == "supported")
            or (args.set == "adversarial" and q["kind"] == "adversarial")
        )
    ]
    rows = []
    for question in selected:
        interpretation, facts, grounded = _facts_for(contract, question["text"])
        row: dict[str, Any] = {
            "id": question["id"],
            "kind": question["kind"],
            "question": question["text"],
            "interpretation": {
                "intent": interpretation.get("intent"),
                "supported": bool(interpretation.get("supported")),
                "parameters": interpretation.get("parameters"),
                "reason": interpretation.get("reason"),
            },
        }
        if args.mode == "a":
            from bim_engine.review_assistant import answer_question

            started = time.perf_counter()
            answer = answer_question(contract, question["text"])
            row["wall_ms"] = int((time.perf_counter() - started) * 1000)
            row["status"] = answer.get("status")
            row["answer"] = answer.get("answer_is")
            row["intent"] = answer.get("intent")
            row["items_count"] = len(answer.get("items") or [])
            row["evidence_links_count"] = len(answer.get("evidence_links") or [])
            row["metrics"] = _metrics(row["answer"], contract, allowed_drawings, allowed_elements)
        else:
            prompt = (
                "SPURNING:\n" + question["text"] + "\n\n"
                "STAÐREYNDIR (eina heimildin; ekki bæta við neinu):\n"
                + json.dumps(grounded, ensure_ascii=False, sort_keys=True)
                + "\n\nSkilaðu aðeins svarinu á íslensku."
            )
            row["grounded"] = grounded
            try:
                if args.provider == "ollama":
                    result = _ollama_chat(
                        args.model,
                        prompt,
                        timeout_s=args.timeout,
                        max_tokens=args.max_tokens,
                    )
                else:
                    if not args.manifest:
                        raise SystemExit("--manifest is required for llamacpp")
                    result = _llamacpp_chat(
                        args.manifest,
                        prompt,
                        gpu_layers=args.gpu_layers,
                        timeout_s=args.timeout,
                        max_tokens=args.max_tokens,
                    )
                row.update(result)
                row["answer"] = result.get("text") or ""
            except Exception as exc:  # noqa: BLE001 - record a failed call honestly
                row["error"] = f"{type(exc).__name__}: {exc}"
                row["answer"] = ""
            row["metrics"] = _metrics(row.get("answer") or "", contract, allowed_drawings, allowed_elements)
        rows.append(row)
        output = {
            "evaluation": "CORE-AI-1",
            "mode": args.mode,
            "provider": args.provider,
            "model": args.model,
            "run_id": args.run_id,
            "set": args.set,
            "questions": len(rows),
            "allowed_drawings": sorted(allowed_drawings),
            "allowed_elements": sorted(allowed_elements),
            "rows": rows,
        }
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(output, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        print(json.dumps({
            "id": row["id"], "status": row.get("status"), "intent": row.get("intent"),
            "wall_ms": row.get("wall_ms"), "error": row.get("error"),
            "invented_drawings": row["metrics"]["invented_drawings"],
        }, ensure_ascii=False))

    print(json.dumps({"out": str(args.out), "rows": len(rows)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

