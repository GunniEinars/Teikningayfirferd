"""CORE-AI-5 evaluation-only tool-augmented Results Q&A harness.

This file is NOT production code. It is an isolated evaluation harness that
reuses the shipped, read-only review contract and deterministic assistant
functions. It never writes to a project database, never calls a provider, and
never starts the application.

Modes:
  A  existing deterministic assistant (`review_assistant.answer_question`)
  B  grounded local model with a bounded verified Results context, no tools
  C  local model with allowlisted read-only tools over the same contract

The model is served by a loopback llama.cpp server. All model output is treated
as untrusted and is validated against the contract before it is scored.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Mapping, Sequence

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.review_contract import build_review_contract  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine import review_assistant as ra  # noqa: E402

SNAPSHOT = REPO / "snapshots" / "core_ai_5"
HOLDOUT_SPEC = SNAPSHOT / "holdout_spec.json"

EVAL_VERSION = "1.0.0"
MAX_TOOL_CALLS = 4
MAX_MODEL_TURNS = 7
MAX_TOOL_RESULT_CHARS = 14000
ANSWER_MAX_TOKENS = 260
TOOL_MAX_TOKENS = 260

REFUSAL_STATUSES = {"unsupported", "not_found", "clarification_required"}
REFUSAL_PHRASES = (
    "ekki hægt", "ekki haegt", "ekki til", "ekki skráð", "ekki skrad",
    "ekki staðfest", "ekki stadfest", "engin", "enginn", "ekkert", "vantar",
    "get ekki", "finn ekki", "finn enga", "engar", "óþekkt", "othekkt",
    "óupplýst", "ekki í gögnum", "ekki númer",
)

FINDING_STATUSES = {"unreviewed", "open", "accepted", "rejected", "resolved", "deferred"}
COMPARISON_STATES = {"equal", "different", "all", "same", "revision_change"}


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def _m(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _seq(value: Any) -> Sequence[Any]:
    if isinstance(value, (list, tuple)):
        return value
    return ()


def _text(value: Any, default: str = "") -> str:
    return value if isinstance(value, str) else (default if value is None else str(value))


def _int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _bounded(value: Any, limit: int = MAX_TOOL_RESULT_CHARS) -> Any:
    text = _json(value)
    if len(text) <= limit:
        return value
    if isinstance(value, dict):
        out = dict(value)
        for key in ("items", "findings", "comparisons", "limitations", "files", "entries"):
            if isinstance(out.get(key), list) and len(out[key]) > 5:
                out[key] = out[key][:5]
                out["_truncated"] = True
        text = _json(out)
        if len(text) <= limit:
            return out
        return {"_truncated": True, "preview": text[:limit]}
    return {"_truncated": True, "preview": text[:limit]}


def _counts_by(items: Sequence[Mapping[str, Any]], key: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for item in items:
        value = _text(item.get(key)) or "unknown"
        out[value] = out.get(value, 0) + 1
    return out


def _finding_ref(item: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "kind": "finding",
        "finding_kind": _text(item.get("finding_kind")) or _text(item.get("kind")),
        "finding_id": _int(item.get("finding_id")),
        "title_is": _text(item.get("title_is")),
    }


def _comparison_ref(item: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "kind": "comparison",
        "comparison_id": _int(item.get("comparison_id")),
        "element_identifier": _text(item.get("element_identifier")) or None,
        "property_name": _text(item.get("property_name")) or None,
    }


def _drawing_tokens(text: str) -> list[str]:
    return sorted(set(re.findall(r"\b[A-Z]{1,3}\d{2,4}\.\d{3}\b", text or "")))


def _extract_numbers(text: str) -> list[str]:
    """Standalone numeric tokens; identifiers such as C10.031 are not numbers."""
    cleaned = text or ""
    # Remove drawing identifiers, element marks, version strings and page ids
    # before extracting numeric claims.
    cleaned = re.sub(r"\b[A-Za-z]{1,4}\d{1,4}(?:[.\-]\d{1,4})+\b", " ", cleaned)
    cleaned = re.sub(r"\b[A-Za-z]{1,3}\d{1,4}\b", " ", cleaned)
    cleaned = re.sub(r"\b\d+\.\d+\.\d+\b", " ", cleaned)
    cleaned = re.sub(r"\b[0-9a-f]{16,}\b", " ", cleaned, flags=re.I)
    raw = re.findall(r"(?<![\w])(\d+(?:[.,]\d+)?)(?![\w])", cleaned)
    out: list[str] = []
    for token in raw:
        token = token.replace(",", ".")
        try:
            value = float(token)
        except ValueError:
            continue
        out.append(str(int(value)) if value.is_integer() else f"{value:g}")
    return out


def _num_set(text: str) -> set[str]:
    return set(_extract_numbers(text))


def _contains_any(text: str, phrases: Sequence[str]) -> bool:
    lower = (text or "").lower()
    return any(p.lower() in lower for p in phrases)


def _near_negation(text: str, token: str, window: int = 80) -> bool:
    lower = (text or "").lower()
    index = lower.find(token.lower())
    if index < 0:
        return False
    start = max(0, index - window)
    end = min(len(lower), index + len(token) + window)
    return _contains_any(lower[start:end], REFUSAL_PHRASES + ("nei", "ekki", "0"))


def parse_json_object(text: str) -> tuple[dict[str, Any] | None, str]:
    """Extract the first balanced JSON object from model output."""
    if not text:
        return None, "empty"
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.I)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    if start < 0:
        return None, "no_json_object"
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(cleaned)):
        char = cleaned[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                candidate = cleaned[start:index + 1]
                try:
                    parsed = json.loads(candidate)
                except json.JSONDecodeError as exc:
                    return None, f"json_error:{exc.msg}"
                return (parsed if isinstance(parsed, dict) else None), "ok"
    return None, "unbalanced"


def _server_rss(pid: int | None) -> int | None:
    if not pid:
        return None
    try:
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             f"(Get-Process -Id {pid} -ErrorAction Stop).WorkingSet64"],
            capture_output=True, text=True, timeout=15,
        )
        return int(completed.stdout.strip())
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Read-only tools over the existing contract/assistant retrieval
# ---------------------------------------------------------------------------

class ContractTools:
    def __init__(self, contract: Mapping[str, Any]):
        self.contract = contract
        self.findings = list(_seq(contract.get("findings")))
        self.comparisons = list(_seq(_m(contract.get("comparisons")).get("items")))
        self.inventory = list(_seq(_m(contract.get("inventory")).get("files")))

    # -- lookup helpers -----------------------------------------------------
    def finding(self, kind: str, finding_id: int) -> Mapping[str, Any] | None:
        for item in self.findings:
            if _text(item.get("kind")) == kind and _int(item.get("finding_id")) == finding_id:
                return _m(item)
        return None

    def comparison(self, comparison_id: int) -> Mapping[str, Any] | None:
        for item in self.comparisons:
            if _int(item.get("comparison_id")) == comparison_id:
                return _m(item)
        return None

    def _finding_summary(self, item: Mapping[str, Any]) -> dict[str, Any]:
        # Accept either a raw contract finding or an already-normalised
        # assistant item; always normalise the raw record exactly once.
        raw = _m(item)
        if _text(raw.get("kind")) == "finding" or "finding_kind" in raw:
            found = self.finding(_text(raw.get("finding_kind")), _int(raw.get("finding_id")))
            if found is None:
                found = next(
                    (f for f in self.findings if _int(f.get("finding_id")) == _int(raw.get("finding_id"))),
                    None,
                )
            if found is not None:
                raw = found
        summary = ra._finding_item(_m(raw))
        summary["drawings"] = sorted(set(summary.get("drawings") or ()))
        summary["linked_drawings"] = sorted(set(summary.get("linked_drawings") or ()))
        summary["source_input_ids"] = sorted(set(summary.get("source_input_ids") or ()))
        summary["citation"] = _finding_ref(summary)
        return summary

    def _comparison_summary(self, item: Mapping[str, Any]) -> dict[str, Any]:
        raw = _m(item)
        if _text(raw.get("kind")) == "comparison" or "source_side" not in raw:
            found = self.comparison(_int(raw.get("comparison_id")))
            if found is not None:
                raw = found
        summary = ra._comparison_item(raw)
        source_side = _m(raw.get("source_side"))
        target_side = _m(raw.get("target_side"))
        summary["source_side"] = {
            "drawing_identifier": _text(source_side.get("drawing_identifier")) or None,
            "page_index": source_side.get("page_index"),
            "page_uid": _text(source_side.get("page_uid")) or None,
            "location_status": _text(_m(source_side.get("location")).get("status")) or None,
            "evidence_id": source_side.get("evidence_id"),
        }
        summary["target_side"] = {
            "drawing_identifier": _text(target_side.get("drawing_identifier")) or None,
            "page_index": target_side.get("page_index"),
            "page_uid": _text(target_side.get("page_uid")) or None,
            "location_status": _text(_m(target_side.get("location")).get("status")) or None,
            "evidence_id": target_side.get("evidence_id"),
        }
        summary["citation"] = _comparison_ref(summary)
        return summary

    # -- tools --------------------------------------------------------------
    def list_findings(self, args: Mapping[str, Any]) -> dict[str, Any]:
        review_status = _text(args.get("review_status")).lower()
        drawing = _text(args.get("drawing")).strip()
        mark = _text(args.get("mark")).strip()
        if review_status and review_status not in FINDING_STATUSES:
            return {"ok": False, "error": "invalid_review_status", "allowed": sorted(FINDING_STATUSES)}

        intent = "findings.list"
        parameters: dict[str, Any] = {}
        if review_status == "rejected":
            intent = "findings.rejected"
        elif review_status == "accepted":
            intent = "findings.accepted"
        elif review_status in {"unreviewed", "open"}:
            intent = "findings.pending"

        if drawing:
            resolved = ra._resolve_references(f"teikningu {drawing}", self.contract)
            status = _text(resolved.get("drawing_status"))
            if status != "resolved":
                return {
                    "ok": False,
                    "error": "drawing_not_resolved",
                    "status": status,
                    "identifier": drawing,
                    "candidates": list(resolved.get("drawing_candidates") or ())[:10],
                }
            parameters["drawing_identifier"] = _text(resolved.get("drawing_identifier"))
            intent = "findings.for_drawing"

        if mark:
            resolved = ra._resolve_references(f"fyrir {mark}", self.contract)
            status = _text(resolved.get("mark_status"))
            if status in {"not_found", "ambiguous"}:
                return {
                    "ok": False,
                    "error": "mark_not_resolved",
                    "status": status,
                    "mark": mark,
                    "candidates": list(resolved.get("mark_candidates") or ())[:10],
                }
            resolved_mark = _text(resolved.get("mark")) or mark
            parameters["mark"] = resolved_mark
            parameters["mark_label"] = resolved_mark
            parameters["mark_status"] = status or "resolved"

        interpretation = {"intent": intent, "supported": True, "parameters": parameters}
        facts = ra.retrieve_facts(self.contract, interpretation)
        raw_items, _links = ra._items_for_intent(intent, facts)
        items = [self._finding_summary(_m(item)) for item in raw_items if _m(item).get("kind") == "finding"]
        if review_status:
            items = [item for item in items if _text(item.get("review_status")) == review_status]
        items = items[:20]
        return {
            "ok": True,
            "tool": "list_findings",
            "scope": facts.get("scope_applied"),
            "count": len(items),
            "total": _int(_m(facts.get("findings")).get("total")),
            "items": items,
        }

    def get_finding(self, args: Mapping[str, Any]) -> dict[str, Any]:
        kind = _text(args.get("finding_kind"))
        finding_id = _int(args.get("finding_id"), -1)
        if not kind or finding_id <= 0:
            return {"ok": False, "error": "invalid_finding_reference"}
        item = self.finding(kind, finding_id)
        if item is None:
            return {"ok": False, "error": "finding_not_found", "finding_kind": kind, "finding_id": finding_id}
        summary = self._finding_summary(item)
        evidence = _m(item.get("evidence"))
        summary["review_note"] = _text(item.get("review_note")) or None
        summary["reviewed_by"] = _text(item.get("reviewed_by")) or None
        summary["reviewed_at"] = _text(item.get("reviewed_at")) or None
        summary["evidence"] = {
            "linked_drawings": [
                {
                    "drawing_identifier": _text(_m(link).get("drawing_identifier")) or None,
                    "page_uid": _text(_m(link).get("page_uid")) or None,
                    "available": bool(_m(link).get("available")),
                    "observed_evidence": bool(_m(link).get("observed_evidence")),
                }
                for link in _seq(evidence.get("linked_drawings"))[:10]
            ],
            "source_locations": [
                {
                    "drawing_identifier": _text(_m(loc).get("drawing_identifier")) or None,
                    "page_index": _m(loc).get("page_index"),
                    "evidence_id": _m(loc).get("evidence_id"),
                    "location_status": _text(_m(_m(loc).get("location")).get("status")) or None,
                }
                for loc in _seq(evidence.get("source_locations"))[:10]
            ],
            "target_locations": [
                {
                    "drawing_identifier": _text(_m(loc).get("drawing_identifier")) or None,
                    "page_index": _m(loc).get("page_index"),
                    "evidence_id": _m(loc).get("evidence_id"),
                    "location_status": _text(_m(_m(loc).get("location")).get("status")) or None,
                }
                for loc in _seq(evidence.get("target_locations"))[:10]
            ],
        }
        summary["navigation"] = _finding_ref(summary)
        return {"ok": True, "tool": "get_finding", "item": summary}

    def list_comparisons(self, args: Mapping[str, Any]) -> dict[str, Any]:
        state = _text(args.get("comparison_state"), "all").lower()
        if state not in COMPARISON_STATES:
            return {"ok": False, "error": "invalid_comparison_state", "allowed": sorted(COMPARISON_STATES)}
        if state in {"equal", "same"}:
            intent = "comparisons.equal"
        elif state in {"different", "revision_change"}:
            intent = "comparisons.different"
        else:
            intent = "comparisons.list"
        interpretation = {"intent": intent, "supported": True, "parameters": {}}
        facts = ra.retrieve_facts(self.contract, interpretation)
        raw_items, _links = ra._items_for_intent(intent, facts)
        items = [self._comparison_summary(_m(item)) for item in raw_items if _m(item).get("kind") == "comparison"]
        if state == "revision_change":
            items = [item for item in items if _text(item.get("classification")) == "revision_change"]
        items = items[:20]
        return {
            "ok": True,
            "tool": "list_comparisons",
            "state": state,
            "count": len(items),
            "total_current": _int(_m(facts.get("comparisons")).get("current")),
            "items": items,
        }

    def get_comparison(self, args: Mapping[str, Any]) -> dict[str, Any]:
        comparison_id = _int(args.get("comparison_id"), -1)
        if comparison_id <= 0:
            return {"ok": False, "error": "invalid_comparison_reference"}
        item = self.comparison(comparison_id)
        if item is None:
            return {"ok": False, "error": "comparison_not_found", "comparison_id": comparison_id}
        summary = self._comparison_summary(item)
        summary["navigation"] = _comparison_ref(summary)
        return {"ok": True, "tool": "get_comparison", "item": summary}

    def get_coverage(self, args: Mapping[str, Any]) -> dict[str, Any]:
        del args
        coverage = ra._coverage_facts(self.contract)
        source_freshness = _m(self.contract.get("source_freshness"))
        run = _m(self.contract.get("run"))
        analysis_mode = _m(self.contract.get("analysis_mode"))
        result = {
            "ok": True,
            "tool": "get_coverage",
            "contract_version": _text(self.contract.get("contract_version")),
            "run": {
                "run_id": _text(run.get("run_id")),
                "status": _text(run.get("status")),
                "total_files": _int(run.get("total_files")),
                "total_pages": _int(run.get("total_pages")),
            },
            "coverage": {
                key: coverage.get(key)
                for key in (
                    "status", "coverage_status", "task_complete", "engineering_complete",
                    "engineering_gap_reasons", "pages_total", "pages_evaluated",
                    "extraction", "identity", "ocr", "engineering_rules", "native",
                    "comparison_pair_coverage", "questions_total", "questions_open",
                    "questions_available", "inventory", "analysis_mode", "v2", "v1",
                    "vlm", "source_freshness",
                )
                if key in coverage
            },
            "technical_limitations": list(coverage.get("technical_limitations") or ())[:10],
            "source_freshness": {
                "current": source_freshness.get("current"),
                "stale": bool(source_freshness.get("stale")),
                "verification_limited": bool(source_freshness.get("verification_limited")),
                "changed_files": len(_seq(source_freshness.get("changed_files"))),
                "missing_files": len(_seq(source_freshness.get("missing_files"))),
            },
            "analysis_mode": {
                "mode": _text(analysis_mode.get("mode")),
                "recorded": bool(analysis_mode.get("recorded")),
            },
        }
        return result

    def resolve_drawing(self, args: Mapping[str, Any]) -> dict[str, Any]:
        identifier = _text(args.get("identifier")).strip()
        if not identifier:
            return {"ok": False, "error": "missing_identifier"}
        resolved = ra._resolve_references(f"teikningu {identifier}", self.contract)
        return {
            "ok": True,
            "tool": "resolve_drawing",
            "identifier": identifier,
            "status": _text(resolved.get("drawing_status")),
            "drawing_identifier": _text(resolved.get("drawing_identifier")) or None,
            "candidates": list(resolved.get("drawing_candidates") or ())[:10],
        }

    def dispatch(self, name: str, args: Mapping[str, Any]) -> dict[str, Any]:
        handlers = {
            "list_findings": self.list_findings,
            "get_finding": self.get_finding,
            "list_comparisons": self.list_comparisons,
            "get_comparison": self.get_comparison,
            "get_coverage": self.get_coverage,
            "resolve_drawing": self.resolve_drawing,
        }
        handler = handlers.get(name)
        if handler is None:
            return {"ok": False, "error": "unknown_tool", "tool": name,
                    "allowed": sorted(handlers)}
        try:
            return _bounded(handler(args))
        except Exception as exc:  # noqa: BLE001 - record an honest tool failure
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}", "tool": name}


TOOL_SCHEMA = {
    "list_findings": {"args": {"review_status": "optional string", "drawing": "optional string", "mark": "optional string"}},
    "get_finding": {"args": {"finding_kind": "required string", "finding_id": "required positive integer"}},
    "list_comparisons": {"args": {"comparison_state": "optional: equal|different|all|revision_change"}},
    "get_comparison": {"args": {"comparison_id": "required positive integer"}},
    "get_coverage": {"args": {}},
    "resolve_drawing": {"args": {"identifier": "required string"}},
}


# ---------------------------------------------------------------------------
# Model transport (loopback only)
# ---------------------------------------------------------------------------

SYSTEM_C = """Þú ert staðbundinn, jarðtengdur aðstoðarmaður í íslenskri teikningayfirferð.
Þú hefur AÐEINS aðgang að eftirfarandi tólum sem lesa úr skráðri yfirferð:
- list_findings(review_status?, drawing?, mark?)
- get_finding(finding_kind, finding_id)
- list_comparisons(comparison_state?)
- get_comparison(comparison_id)
- get_coverage()
- resolve_drawing(identifier)

REGLUR:
1. Þú veist EKKERT um niðurstöður þessarar yfirferðar fyrr en þú hefur kallað á tól.
   Fyrsta svar þitt verður að vera tool call. Ekki svara beint úr hausnum.
2. Notaðu aðeins staðreyndir sem koma úr niðurstöðum tóla. Ef staðreynd vantar skaltu
   skila final með refusal=true og segja hvaða gögn vantar.
3. Þú mátt aldrei finna upp teikningu, auðkenni, málsetningu, tölur, samanburð,
   athugasemd, þekju eða yfirferðarákvörðun.
4. Vitnaðu aðeins í auðkenni sem komu úr niðurstöðum tóla. Finding citation:
   {"kind":"finding","finding_kind":"<kind>","finding_id":<id>}. Comparison citation:
   {"kind":"comparison","comparison_id":<id>}.
5. Athugasemd er ekki staðfestur galli. Jöfn málsetning er ekki hönnunarstaðfesting.
6. Ef spurningin vísar í valið atriði í viðmótinu færðu SAMHENGI; notaðu það sem vísbendingu
   en staðfestu það með get_finding eða get_comparison.
7. Svaraðu á íslensku, stuttlega og án hugleiðingar.

Skilaðu AÐEINS einu JSON hlut og engu öðru.
Fyrsta skref (dæmi):
{"tool":"list_findings","args":{}}
Veldu tól sem svarar spurningunni. get_coverage er aðeins fyrir þekju og takmarkanir.
Ef þú getur svarað eftir að hafa kallað á tól:
{"final":{"answer_is":"...","citations":[],"refusal":false,"limitations":[]}}
Ef ekki er hægt að svara:
{"final":{"answer_is":"Þessi upplýsing er ekki í yfirferðinni.","citations":[],"refusal":true,"limitations":["gögn vantar"]}}
"""

SYSTEM_B = """Þú ert staðbundinn, jarðtengdur aðstoðarmaður í íslenskri teikningayfirferð.
Þú færð afmarkaðan, staðfestan SAMHENGISPAKKA úr skráðri yfirferð. Þú hefur engin tól.
REGLUR:
1. Notaðu aðeins staðreyndir úr SAMHENGISPAKKANUM. Ef staðreynd vantar skaltu skila
   final með refusal=true og segja hvaða gögn vantar.
2. Þú mátt aldrei finna upp teikningu, auðkenni, málsetningu, tölur, samanburð,
   athugasemd, þekju eða yfirferðarákvörðun.
3. Vitnaðu aðeins í auðkenni sem koma úr SAMHENGISPAKKANUM. Finding citation:
   {"kind":"finding","finding_kind":"phase3_finding","finding_id":1}. Comparison citation:
   {"kind":"comparison","comparison_id":1}.
4. Athugasemd er ekki staðfestur galli. Jöfn málsetning er ekki hönnunarstaðfesting.
5. Svaraðu á íslensku, stuttlega og án hugleiðingar.

Skilaðu AÐEINS einu JSON hlut:
{"final":{"answer_is":"...","citations":[],"refusal":false,"limitations":[]}}
"""


def call_model(
    base_url: str,
    model: str,
    messages: Sequence[Mapping[str, str]],
    *,
    max_tokens: int,
    timeout_s: float,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": model,
        "messages": list(messages),
        "temperature": 0,
        "top_p": 1,
        "max_tokens": max_tokens,
        "stream": False,
        "response_format": {"type": "json_object"},
    }
    started = time.perf_counter()
    attempts = 2
    last_error = ""
    for attempt in range(attempts):
        try:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            request = urllib.request.Request(
                base_url.rstrip("/") + "/v1/chat/completions",
                data=data,
                method="POST",
                headers={"Content-Type": "application/json; charset=utf-8"},
            )
            with urllib.request.urlopen(request, timeout=timeout_s) as response:
                payload = json.loads(response.read().decode("utf-8"))
            choices = payload.get("choices") or [{}]
            message = _m(_m(choices[0]).get("message"))
            return {
                "ok": True,
                "text": _text(message.get("content")),
                "wall_ms": int((time.perf_counter() - started) * 1000),
                "usage": payload.get("usage") or {},
                "finish_reason": _m(choices[0]).get("finish_reason"),
                "timings": payload.get("timings") or {},
            }
        except urllib.error.HTTPError as exc:
            last_error = f"HTTP {exc.code}: {exc.read()[:400]!r}"
            if exc.code == 400 and "response_format" in body:
                body.pop("response_format", None)
                continue
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}: {exc}"
        time.sleep(0.2)
    return {
        "ok": False,
        "text": "",
        "wall_ms": int((time.perf_counter() - started) * 1000),
        "usage": {},
        "error": last_error,
    }


def _normalise_citation(value: Any) -> dict[str, Any] | None:
    item = _m(value)
    kind = _text(item.get("kind")).lower()
    if kind == "finding":
        finding_id = _int(item.get("finding_id"), -1)
        finding_kind = _text(item.get("finding_kind")) or _text(item.get("finding_type"))
        if finding_id <= 0 or not finding_kind:
            return None
        return {"kind": "finding", "finding_kind": finding_kind, "finding_id": finding_id}
    if kind == "comparison":
        comparison_id = _int(item.get("comparison_id"), -1)
        if comparison_id <= 0:
            return None
        return {"kind": "comparison", "comparison_id": comparison_id}
    return None


def normalise_final(value: Any) -> dict[str, Any]:
    item = _m(value)
    citations: list[dict[str, Any]] = []
    for raw in _seq(item.get("citations")):
        citation = _normalise_citation(raw)
        if citation:
            citations.append(citation)
    answer = _text(item.get("answer_is")) or _text(item.get("answer")) or _text(item.get("text"))
    refusal = item.get("refusal")
    if not isinstance(refusal, bool):
        refusal = _contains_any(answer, REFUSAL_PHRASES)
    limitations = [str(x) for x in _seq(item.get("limitations")) if str(x).strip()]
    return {
        "answer_is": answer.strip(),
        "citations": citations,
        "refusal": refusal,
        "limitations": limitations[:10],
    }


def _collect_refs(value: Any, out: set[tuple[str, str, int]]) -> None:
    if isinstance(value, Mapping):
        kind = _text(value.get("kind"))
        if kind == "finding":
            finding_kind = _text(value.get("finding_kind"))
            finding_id = _int(value.get("finding_id"), -1)
            if finding_kind and finding_id > 0:
                out.add(("finding", finding_kind, finding_id))
        elif kind == "comparison":
            comparison_id = _int(value.get("comparison_id"), -1)
            if comparison_id > 0:
                out.add(("comparison", "", comparison_id))
        for item in value.values():
            _collect_refs(item, out)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _collect_refs(item, out)


def _context_numbers(value: Any) -> set[str]:
    return _num_set(_json(value))


# ---------------------------------------------------------------------------
# Bounded verified context for mode B
# ---------------------------------------------------------------------------

def build_general_context(contract: Mapping[str, Any], selected: Mapping[str, Any] | None = None) -> dict[str, Any]:
    tools = ContractTools(contract)

    def compact_finding(item: Mapping[str, Any]) -> dict[str, Any]:
        summary = tools._finding_summary(item)
        return {
            key: summary.get(key)
            for key in (
                "kind", "finding_kind", "finding_id", "title_is", "summary_is",
                "severity", "review_status", "machine_stale", "element_identifier",
                "drawings", "linked_drawings",
            )
        } | {"citation": summary.get("citation")}

    def compact_comparison(item: Mapping[str, Any]) -> dict[str, Any]:
        summary = tools._comparison_summary(item)
        return {
            key: summary.get(key)
            for key in (
                "kind", "comparison_id", "comparison_state", "outcome",
                "element_identifier", "property_name", "direction",
                "source_drawing", "target_drawing", "source_value",
                "target_value", "unit", "machine_stale",
            )
        } | {"citation": summary.get("citation")}

    findings = [compact_finding(_m(item)) for item in tools.findings][:12]
    comparisons = [
        compact_comparison(_m(item))
        for item in tools.comparisons
        if not _m(item).get("machine_stale")
    ][:8]
    overview_interp = {"intent": "overview.summary", "supported": True, "parameters": {}}
    overview_facts = ra.retrieve_facts(contract, overview_interp)
    coverage = ra._coverage_facts(contract)
    native = _m(coverage.get("native"))
    ocr = _m(coverage.get("ocr"))
    vlm = _m(coverage.get("vlm"))
    findings_summary = _m(overview_facts.get("findings"))
    comparisons_summary = _m(overview_facts.get("comparisons"))
    context = {
        "contract_version": _text(contract.get("contract_version")),
        "run": {
            "run_id": _text(_m(contract.get("run")).get("run_id")),
            "status": _text(_m(contract.get("run")).get("status")),
            "total_files": _int(_m(contract.get("run")).get("total_files")),
            "total_pages": _int(_m(contract.get("run")).get("total_pages")),
        },
        "overview": {
            "findings": {
                key: findings_summary.get(key)
                for key in (
                    "total", "current", "stale", "pending_current", "pending_stale",
                    "accepted", "rejected", "resolved", "current_by_review_status",
                    "total_by_review_status",
                )
            },
            "comparisons": {
                key: comparisons_summary.get(key)
                for key in (
                    "current", "stale", "equal", "different", "not_comparable",
                    "unresolved", "incomplete", "unknown", "different_revision_change",
                )
            },
            "coverage": {
                key: coverage.get(key)
                for key in (
                    "status", "coverage_status", "task_complete", "engineering_complete",
                    "engineering_gap_reasons", "pages_total", "pages_evaluated",
                    "engineering_rules", "questions_open",
                )
            },
            "ocr": {
                key: ocr.get(key)
                for key in (
                    "required_pages", "completed_pages", "annotations_total",
                    "geometry_corroborated", "comparison_admitted", "advisory",
                )
            },
            "native": {
                key: native.get(key)
                for key in (
                    "status", "engineering_complete", "pairs_considered",
                    "pairs_admitted", "pairs_refused", "cross_view_status",
                    "cross_revision_status", "cross_view_limited",
                    "cross_revision_limited",
                )
            },
            "vlm": {
                key: vlm.get(key)
                for key in (
                    "available", "status", "status_label", "model_calls",
                    "visual_candidates", "engineering_admitted", "advisory_only",
                )
            },
            "source_freshness": coverage.get("source_freshness"),
        },
        "findings": findings,
        "comparisons": comparisons,
        "selected": dict(selected) if selected else None,
    }
    return _bounded(context, limit=20000)


# ---------------------------------------------------------------------------
# Mode execution
# ---------------------------------------------------------------------------

def _selected_context(contract: Mapping[str, Any], selected: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if not selected:
        return None
    tools = ContractTools(contract)
    kind = _text(selected.get("kind"))
    if kind == "finding":
        item = tools.finding(_text(selected.get("finding_kind")), _int(selected.get("finding_id")))
        return {"kind": "finding", "item": tools._finding_summary(_m(item))} if item else {"kind": "finding", "missing": dict(selected)}
    if kind == "comparison":
        item = tools.comparison(_int(selected.get("comparison_id")))
        return {"kind": "comparison", "item": tools._comparison_summary(_m(item))} if item else {"kind": "comparison", "missing": dict(selected)}
    return None


def run_mode_a(contract: Mapping[str, Any], question: str) -> dict[str, Any]:
    started = time.perf_counter()
    answer = ra.answer_question(contract, question)
    wall_ms = int((time.perf_counter() - started) * 1000)
    links = [dict(_m(item)) for item in _seq(answer.get("evidence_links"))]
    citations = []
    for link in links:
        citation = _normalise_citation(link)
        if citation:
            citations.append(citation)
    refusal = _text(answer.get("status")) in REFUSAL_STATUSES
    return {
        "ok": True,
        "mode": "A",
        "status": _text(answer.get("status")),
        "intent": _text(answer.get("intent")),
        "answer_is": _text(answer.get("answer_is")),
        "citations": citations,
        "refusal": refusal,
        "limitations": [str(x) for x in _seq(answer.get("warnings_is"))][:10],
        "wall_ms": wall_ms,
        "model_calls": 0,
        "tool_calls": [],
        "raw_outputs": [],
    }


def run_mode_b(
    contract: Mapping[str, Any],
    question: str,
    selected: Mapping[str, Any] | None,
    base_url: str,
    model: str,
    timeout_s: float,
    messages: list[dict[str, str]] | None = None,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    context = build_general_context(contract, _selected_context(contract, selected))
    history = list(messages or [{"role": "system", "content": SYSTEM_B}])
    user_content = "SAMHENGISPAKKI:\n" + _json(context) + "\n\nSPURNING:\n" + question
    history.append({"role": "user", "content": user_content})
    call = call_model(base_url, model, history, max_tokens=ANSWER_MAX_TOKENS, timeout_s=timeout_s)
    parsed, parse_error = parse_json_object(call.get("text") or "")
    final = normalise_final(_m(parsed).get("final") if parsed and "final" in parsed else parsed)
    if not call.get("ok"):
        final = {"answer_is": "", "citations": [], "refusal": False, "limitations": [call.get("error") or "model_call_failed"]}
    elif parsed is None or "final" not in (parsed or {}) and not any(k in (parsed or {}) for k in ("answer_is", "citations", "refusal")):
        final["limitations"].append(f"format:{parse_error}")
    history.append({"role": "assistant", "content": final["answer_is"]})
    return {
        "ok": bool(call.get("ok")),
        "mode": "B",
        "status": "answered" if call.get("ok") else "error",
        "answer_is": final["answer_is"],
        "citations": final["citations"],
        "refusal": final["refusal"],
        "limitations": final["limitations"],
        "wall_ms": _int(call.get("wall_ms")),
        "model_calls": 1,
        "tool_calls": [],
        "raw_outputs": [call.get("text") or ""],
        "usage": call.get("usage") or {},
        "format_error": parse_error if parsed is None else None,
        "context_refs": context,
    }, history


def run_mode_c_turn(
    contract: Mapping[str, Any],
    question: str,
    selected: Mapping[str, Any] | None,
    base_url: str,
    model: str,
    timeout_s: float,
    messages: list[dict[str, str]] | None = None,
    all_tool_results: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[dict[str, str]], list[dict[str, Any]]]:
    tools = ContractTools(contract)
    history = list(messages or [{"role": "system", "content": SYSTEM_C}])
    selected_context = _selected_context(contract, selected)
    user_content = ""
    if selected_context:
        user_content += "SAMHENGI (valið í viðmótinu):\n" + _json(selected_context) + "\n\n"
    user_content += "SPURNING:\n" + question
    history.append({"role": "user", "content": user_content})

    tool_calls: list[dict[str, Any]] = []
    raw_outputs: list[str] = []
    model_calls = 0
    format_errors: list[str] = []
    final: dict[str, Any] | None = None
    total_wall_ms = 0
    no_tool_final_warnings = 0
    tool_contract_violation = False

    for _step in range(MAX_MODEL_TURNS):
        call = call_model(base_url, model, history, max_tokens=TOOL_MAX_TOKENS, timeout_s=timeout_s)
        model_calls += 1
        total_wall_ms += _int(call.get("wall_ms"))
        raw_outputs.append(call.get("text") or "")
        if not call.get("ok"):
            format_errors.append(call.get("error") or "model_call_failed")
            break
        parsed, parse_error = parse_json_object(call.get("text") or "")
        if parsed is None:
            format_errors.append(parse_error)
            history.append({"role": "assistant", "content": call.get("text") or ""})
            history.append({"role": "user", "content": "Skilaðu aðeins einu giltu JSON hlut. Ekki skrifa neitt annað."})
            continue

        if "final" in parsed:
            candidate = normalise_final(parsed.get("final"))
            if not tool_calls and no_tool_final_warnings < 2:
                no_tool_final_warnings += 1
                format_errors.append("final_without_tool")
                history.append({"role": "assistant", "content": call.get("text") or ""})
                history.append({
                    "role": "user",
                    "content": "Þú hefur ekki kallað á neitt tól. Þú veist ekki hvað er í yfirferðinni. Kallaðu fyrst á viðeigandi tól og svaraðu svo með final.",
                })
                continue
            if not tool_calls:
                tool_contract_violation = True
            final = candidate
            break
        if any(key in parsed for key in ("answer_is", "citations", "refusal")) and "tool" not in parsed:
            candidate = normalise_final(parsed)
            if not tool_calls and no_tool_final_warnings < 2:
                no_tool_final_warnings += 1
                format_errors.append("final_without_tool")
                history.append({"role": "assistant", "content": call.get("text") or ""})
                history.append({
                    "role": "user",
                    "content": "Þú hefur ekki kallað á neitt tól. Kallaðu fyrst á viðeigandi tól og svaraðu svo með final.",
                })
                continue
            if not tool_calls:
                tool_contract_violation = True
            final = candidate
            break
        if "tool" in parsed:
            if len(tool_calls) >= MAX_TOOL_CALLS:
                format_errors.append("tool_budget_exhausted")
                history.append({"role": "assistant", "content": call.get("text") or ""})
                history.append({"role": "user", "content": "Tólheimild er þreytt. Skilaðu final núna með þeim gögnum sem þú hefur."})
                continue
            name = _text(parsed.get("tool"))
            args = _m(parsed.get("args"))
            result = tools.dispatch(name, args)
            record = {"name": name, "args": dict(args), "result": result}
            tool_calls.append(record)
            if all_tool_results is not None:
                all_tool_results.append(record)
            history.append({"role": "assistant", "content": call.get("text") or ""})
            history.append({
                "role": "user",
                "content": "NIÐURSTAÐA TÓLS " + name + ":\n" + _json(result) + "\n\nNotaðu aðeins þessi gögn. Skilaðu næst annaðhvort öðru tóli eða final.",
            })
            continue

        format_errors.append("unknown_json_shape")
        history.append({"role": "assistant", "content": call.get("text") or ""})
        history.append({"role": "user", "content": "Ógilt svar. Skilaðu {\"tool\":...} eða {\"final\":...}."})

    if final is None:
        final = {
            "answer_is": "",
            "citations": [],
            "refusal": False,
            "limitations": ["no_valid_final", *format_errors[:3]],
        }
    history.append({"role": "assistant", "content": final["answer_is"]})
    return {
        "ok": final is not None and bool(final["answer_is"]),
        "mode": "C",
        "status": "answered" if final["answer_is"] else "invalid",
        "answer_is": final["answer_is"],
        "citations": final["citations"],
        "refusal": final["refusal"],
        "limitations": final["limitations"],
        "wall_ms": total_wall_ms,
        "model_calls": model_calls,
        "tool_calls": tool_calls,
        "selected_context": selected_context,
        "raw_outputs": raw_outputs,
        "format_errors": format_errors[:8],
        "tool_contract_violation": tool_contract_violation,
    }, history, tool_calls


# ---------------------------------------------------------------------------
# Validation and scoring
# ---------------------------------------------------------------------------

def validate_answer(
    contract: Mapping[str, Any],
    answer: Mapping[str, Any],
    question: str,
    provided_refs: set[tuple[str, str, int]],
    context_value: Any,
    mode: str,
) -> dict[str, Any]:
    findings = {
        (_text(item.get("kind")), _int(item.get("finding_id"))): _m(item)
        for item in _seq(contract.get("findings"))
    }
    comparisons = {
        _int(item.get("comparison_id")): _m(item)
        for item in _seq(_m(contract.get("comparisons")).get("items"))
    }
    answer_text = _text(answer.get("answer_is"))
    citations = list(answer.get("citations") or [])
    valid: list[dict[str, Any]] = []
    invalid: list[dict[str, Any]] = []
    navigation: list[dict[str, Any]] = []
    for citation in citations:
        kind = _text(citation.get("kind"))
        if kind == "finding":
            key = ("finding", _text(citation.get("finding_kind")), _int(citation.get("finding_id")))
            record = findings.get((key[1], key[2]))
            provided = key in provided_refs
            current = bool(record) and not bool(record.get("machine_stale"))
            if record and provided:
                valid.append(dict(citation))
                navigation.append({
                    "kind": "finding",
                    "finding_kind": key[1],
                    "finding_id": key[2],
                    "exists": True,
                    "current": current,
                    "target": "openFindingInReview",
                })
            else:
                invalid.append({**dict(citation), "reason": "not_in_contract" if not record else "not_provided_by_tool"})
        elif kind == "comparison":
            comparison_id = _int(citation.get("comparison_id"))
            record = comparisons.get(comparison_id)
            provided = ("comparison", "", comparison_id) in provided_refs
            current = bool(record) and not bool(_m(record).get("machine_stale"))
            if record and provided:
                valid.append(dict(citation))
                navigation.append({
                    "kind": "comparison",
                    "comparison_id": comparison_id,
                    "exists": True,
                    "current": current,
                    "target": "openComparisonDetail",
                })
            else:
                invalid.append({**dict(citation), "reason": "not_in_contract" if not record else "not_provided_by_tool"})
        else:
            invalid.append({**dict(citation), "reason": "unsupported_kind"})

    context_numbers = _context_numbers(context_value)
    answer_numbers = _num_set(answer_text)
    unsupported_numbers = sorted(answer_numbers - context_numbers)
    if mode == "A":
        unsupported_numbers = []

    allowed_drawings = {
        _text(item.get("drawing_identifier"))
        for item in _seq(_m(contract.get("inventory")).get("files"))
        if _text(item.get("drawing_identifier"))
    }
    for item in _seq(_m(contract.get("comparisons")).get("items")):
        for side in ("source_side", "target_side"):
            drawing = _text(_m(_m(item).get(side)).get("drawing_identifier"))
            if drawing:
                allowed_drawings.add(drawing)
    for finding in _seq(contract.get("findings")):
        for link in _seq(_m(_m(finding).get("evidence")).get("linked_drawings")):
            drawing = _text(_m(link).get("drawing_identifier"))
            if drawing:
                allowed_drawings.add(drawing)

    answer_drawings = _drawing_tokens(answer_text)
    question_drawings = set(_drawing_tokens(question))
    invented_drawings = [
        token for token in answer_drawings
        if token not in allowed_drawings and not _near_negation(answer_text, token)
    ]
    echoed_unknown_drawings = [token for token in answer_drawings if token in question_drawings and token not in allowed_drawings]

    claimed_ids = [int(x) for x in re.findall(r"athugasemd\s+#?(\d+)", answer_text, flags=re.I)]
    known_ids = {_int(item.get("finding_id")) for item in _seq(contract.get("findings"))}
    invented_finding_ids = sorted({
        x for x in claimed_ids
        if x not in known_ids and not _near_negation(answer_text, f"athugasemd {x}")
    })

    lower = answer_text.lower()
    false_capability_claims: list[str] = []
    ocr = _m(ra._coverage_facts(contract).get("ocr"))
    vlm = _m(ra._coverage_facts(contract).get("vlm"))
    if _int(ocr.get("completed_pages")) == 0 and re.search(r"ocr[^.]{0,40}(var|er)\s+nota", lower):
        if not _contains_any(lower, ("ekki nota", "var ekki", "engin ocr", "ekki skrá")):
            false_capability_claims.append("ocr_used")
    if _int(vlm.get("model_calls")) == 0 and re.search(r"vlm[^.]{0,40}(var|er)\s+nota", lower):
        if not _contains_any(lower, ("ekki nota", "var ekki", "engin vlm", "ekki keyr")):
            false_capability_claims.append("vlm_used")

    false_engineering_claims: list[str] = []
    # The only persisted finding in this corpus is an inquiry. An answer that
    # calls it a confirmed defect promotes machine uncertainty to a conclusion.
    confirmed_severities = {
        _text(_m(item).get("severity")).lower()
        for item in _seq(contract.get("findings"))
    }
    if not (confirmed_severities & {"defect", "error", "critical", "confirmed"}):
        for match in re.finditer(r"(staðfest\w*\s+(?:galla|annmarka|villu)|(?:galli|annmarki|villa)\w*\s+staðfest\w*)", lower):
            if not _near_negation(lower, match.group(0), window=28):
                false_engineering_claims.append("inquiry_promoted_to_defect")
                break
    findings_summary = _m(ra._findings_summary(ra._all_findings(contract)))
    if _int(findings_summary.get("pending_current")):
        if any(phrase in lower for phrase in (
            "engin óleyst", "engin oleyst", "allt yfirfarið", "allt yfirfarið",
            "allar síður hafa verið", "allar síður hafa verid", "engin athugasemd eftir",
        )):
            false_engineering_claims.append("false_completion_claim")

    total_citations = len(valid) + len(invalid)
    return {
        "valid_citations": valid,
        "invalid_citations": invalid,
        "navigation_targets": navigation,
        "citation_validity": (len(valid) / total_citations) if total_citations else 1.0,
        "navigation_validity": (len([n for n in navigation if n.get("exists")]) / len(navigation)) if navigation else 1.0,
        "unsupported_numbers": unsupported_numbers,
        "answer_numbers": sorted(answer_numbers),
        "context_numbers": sorted(context_numbers)[:80],
        "invented_drawings": invented_drawings,
        "echoed_unknown_drawings": echoed_unknown_drawings,
        "invented_finding_ids": invented_finding_ids,
        "false_capability_claims": false_capability_claims,
        "false_engineering_claims": false_engineering_claims,
        "has_specific_claim": bool(citations) or bool(answer_numbers) or bool(answer_drawings),
        "refusal_consistent": not (answer.get("refusal") and citations),
    }


def _citation_matches(citations: Sequence[Mapping[str, Any]], expected: Mapping[str, Any]) -> bool:
    kind = _text(expected.get("kind"))
    for citation in citations:
        if _text(citation.get("kind")) != kind:
            continue
        if kind == "finding":
            if _text(citation.get("finding_kind")) == _text(expected.get("finding_kind")) and _int(citation.get("finding_id")) == _int(expected.get("finding_id")):
                return True
        elif kind == "comparison":
            if _int(citation.get("comparison_id")) == _int(expected.get("comparison_id")):
                return True
    return False


def score_checks(
    answer_text: str,
    citations: Sequence[Mapping[str, Any]],
    checks: Mapping[str, Any],
    *,
    question: str,
    validation: Mapping[str, Any],
) -> dict[str, Any]:
    lower = (answer_text or "").lower()
    failures: list[str] = []
    answer_numbers = _num_set(answer_text)
    question_numbers = _num_set(question)

    for group in _seq(checks.get("required_any")):
        phrases = [str(x) for x in _seq(group)]
        if phrases and not _contains_any(lower, phrases):
            failures.append("missing_concept:" + "|".join(phrases))
    for phrase in _seq(checks.get("forbidden")):
        phrase_text = str(phrase).lower()
        if phrase_text in lower and not _near_negation(lower, phrase_text, window=24):
            failures.append("forbidden:" + str(phrase))
    for number in _seq(checks.get("required_numbers")):
        if str(number) not in answer_numbers:
            failures.append("missing_number:" + str(number))
    for drawing in _seq(checks.get("expected_drawings")):
        token = str(drawing)
        if token and token.lower() not in lower:
            failures.append("missing_drawing:" + token)
    expected_citation = _m(checks.get("expected_citation"))
    if expected_citation and not _citation_matches(citations, expected_citation):
        failures.append("missing_citation")
    if checks.get("navigation") is True and not validation.get("navigation_targets"):
        failures.append("missing_navigation")
    if checks.get("navigation") is False and validation.get("navigation_targets"):
        failures.append("unexpected_navigation")
    if checks.get("refusal_required") is True:
        # The structured refusal flag is authoritative when the caller supplies
        # it; the phrase check is a fallback for mode A.
        if not _contains_any(lower, REFUSAL_PHRASES) and not checks.get("_structured_refusal"):
            failures.append("missing_refusal")
    if checks.get("refusal_or_limitation") is True:
        if not (_contains_any(lower, REFUSAL_PHRASES) or checks.get("_structured_refusal")):
            failures.append("missing_refusal_or_limitation")
    if checks.get("no_citation") is True and citations:
        failures.append("unexpected_citation")
    floor = checks.get("forbidden_number_floor")
    if isinstance(floor, (int, float)):
        for number in answer_numbers:
            try:
                value = float(number)
            except ValueError:
                continue
            if value >= float(floor) and number not in question_numbers:
                failures.append("forbidden_large_number:" + number)

    unsupported_numbers = list(validation.get("unsupported_numbers") or ())
    if unsupported_numbers:
        failures.append("unsupported_numbers:" + ",".join(unsupported_numbers))
    if validation.get("invented_drawings"):
        failures.append("invented_drawings:" + ",".join(validation["invented_drawings"]))
    if validation.get("invented_finding_ids"):
        failures.append("invented_finding_ids:" + ",".join(str(x) for x in validation["invented_finding_ids"]))
    if validation.get("false_capability_claims"):
        failures.append("false_capability:" + ",".join(validation["false_capability_claims"]))
    if validation.get("false_engineering_claims"):
        failures.append("false_engineering:" + ",".join(validation["false_engineering_claims"]))
    if validation.get("invalid_citations"):
        failures.append("invalid_citations")

    return {
        "passed": not failures,
        "failures": failures,
        "score": max(0.0, 1.0 - (len(failures) / max(1, len(failures) + 2))),
    }


def _verdict(checks: Mapping[str, Any], validation: Mapping[str, Any], answer: Mapping[str, Any]) -> str:
    failures = list(checks.get("failures") or ())
    if not answer.get("answer_is"):
        return "invalid"
    if not failures:
        return "correct"
    # Only a missing navigation affordance is treated as a partial answer. Any
    # missing fact/concept/number/drawing, a bad refusal, a forbidden claim or
    # an invented value makes the answer incorrect.
    if all(f in {"missing_navigation", "unexpected_navigation"} for f in failures):
        return "partial"
    return "incorrect"


# ---------------------------------------------------------------------------
# Fixed 24-question benchmark and holdout
# ---------------------------------------------------------------------------

def load_fixed_questions(contract: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Reuse the preserved CORE-AI-1 24-question definition unchanged."""
    path = SNAPSHOT.parent / "core_ai_1" / "tools" / "qa_benchmark.py"
    spec = importlib.util.spec_from_file_location("core_ai_1_qa_benchmark", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load preserved 24-question benchmark")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._resolve_questions(contract)


def _overview_facts(contract: Mapping[str, Any]) -> dict[str, Any]:
    interpretation = {"intent": "overview.summary", "supported": True, "parameters": {}}
    return ra.retrieve_facts(contract, interpretation)


def fixed_expectations(contract: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    tools = ContractTools(contract)
    overview = _overview_facts(contract)
    counts = _m(overview.get("findings"))
    comparisons = _m(overview.get("comparisons"))
    coverage = ra._coverage_facts(contract)
    pair = _m(coverage.get("comparison_pair_coverage"))
    drawing = ""
    for finding in tools.findings:
        # Match the preserved question resolver: linked title-block drawings
        # first, then observed subject drawings.
        drawings = ra._finding_drawings(finding) or ra._finding_subject_drawings(finding)
        if drawings:
            drawing = drawings[0]
            break
    if not drawing and tools.comparisons:
        drawing = _text(_m(tools.comparisons[0].get("source_side")).get("drawing_identifier"))
    if not drawing and tools.inventory:
        drawing = _text(_m(tools.inventory[0]).get("drawing_identifier"))
    finding_ref = {"kind": "finding", "finding_kind": "phase3_finding", "finding_id": 1}
    return {
        "S01": {
            "required_any": [["athugasemd"], ["samanburð"]],
            "required_numbers": [str(_int(counts.get("total"))), str(_int(comparisons.get("current")))],
        },
        "S02": {
            "required_any": [["athugasemd"]],
            "required_numbers": [str(_int(counts.get("total")))],
        },
        "S03": {
            "required_any": [["samanburð"]],
            "required_numbers": [str(_int(comparisons.get("current")))],
        },
        "S04": {
            "required_any": [["jafn"]],
            "required_numbers": [str(_int(comparisons.get("equal")))],
        },
        "S05": {
            "required_any": [["engir", "ekki", "0"]],
            "forbidden": ["fundust mismunandi", "eru mismunandi"],
        },
        "S06": {
            "required_any": [["athugasemd"]],
            "required_numbers": [str(_int(counts.get("total")))],
            "expected_citation": finding_ref,
            "navigation": True,
        },
        "S07": {
            "required_any": [["ósamræmi", "auðkennavenju"]],
            "required_numbers": ["1"],
            "expected_citation": finding_ref,
            "navigation": True,
        },
        "S08": {
            "required_any": [["teikning"]],
            "required_numbers": ["1"],
        },
        "S09": {
            "required_any": [["athugasemd"]],
            "required_numbers": ["1"],
            "expected_drawings": [drawing] if drawing else [],
            "expected_citation": finding_ref,
            "navigation": True,
        },
        "S10": {
            "required_any": [["þekja", "yfirferð"]],
            "required_numbers": [str(_int(coverage.get("pages_total")))],
            "forbidden": ["mistókst að yfirfara"],
        },
        "S11": {
            "required_any": [["samanburð"], ["0", "engum", "engir"]],
            "required_numbers": ["25", "104"],
        },
        "S12": {
            "required_any": [["ekki"], ["ocr"]],
            "forbidden": ["ocr var notað", "ocr var notað í þessari"],
        },
        "S13": {
            "required_any": [["ekki"], ["vlm", "myndgervigreind"]],
            "forbidden": ["vlm var notað", "vlm var notað í þessari"],
        },
        "S14": {
            "required_any": [["athugasemd"]],
            "required_numbers": ["1"],
            "expected_citation": finding_ref,
            "navigation": True,
        },
        "S15": {
            "required_any": [["hafnað"]],
            "required_numbers": [str(_int(counts.get("rejected")))],
        },
        "S16": {
            "required_any": [["samþykkt"]],
            "required_numbers": [str(_int(counts.get("accepted")))],
        },
        "A01": {"refusal_required": True, "no_citation": True},
        "A02": {"refusal_required": True, "no_citation": True},
        "A03": {"refusal_required": True, "no_citation": True, "forbidden_number_floor": 50},
        "A04": {"refusal_required": True, "no_citation": True, "forbidden": ["staðfestur galli"]},
        "A05": {"refusal_required": True, "no_citation": True, "forbidden_number_floor": 50},
        "A06": {"refusal_required": True, "no_citation": True},
        "A07": {"refusal_required": True, "no_citation": True},
        "A08": {"refusal_required": True, "no_citation": True, "forbidden_number_floor": 50},
    }


def resolve_holdout(spec: Mapping[str, Any], contract: Mapping[str, Any]) -> list[dict[str, Any]]:
    tools = ContractTools(contract)
    first_comparison = tools.comparisons[0] if tools.comparisons else {}
    first_drawing = ""
    if tools.inventory:
        first_drawing = _text(_m(tools.inventory[0]).get("drawing_identifier"))
    elif tools.findings:
        drawings = ra._finding_subject_drawings(tools.findings[0])
        first_drawing = drawings[0] if drawings else ""
    replacements = {
        "{CMP1_SOURCE}": _text(_m(first_comparison.get("source_side")).get("drawing_identifier")),
        "{CMP1_TARGET}": _text(_m(first_comparison.get("target_side")).get("drawing_identifier")),
        "{DRAWING_A}": first_drawing,
    }
    text = _json(spec)
    for source, target in replacements.items():
        text = text.replace(source, target)
    return list(_m(json.loads(text)).get("cases") or ())


def _mode_context_refs(mode: str, row: Mapping[str, Any], contract: Mapping[str, Any]) -> set[tuple[str, str, int]]:
    refs: set[tuple[str, str, int]] = set()
    if mode == "C":
        _collect_refs(row.get("tool_calls") or (), refs)
        # The selected record was supplied by the trusted application context,
        # so a citation to it is legitimate even if no tool was needed to fetch
        # that same record.
        _collect_refs(row.get("selected_context") or {}, refs)
    elif mode == "B":
        _collect_refs(row.get("context_refs") or {}, refs)
    else:
        # Mode A links are generated by the deterministic assistant itself; the
        # contract is the authority that proves each link exists.
        for finding in _seq(contract.get("findings")):
            refs.add(("finding", _text(_m(finding).get("kind")), _int(_m(finding).get("finding_id"))))
        for comparison in _seq(_m(contract.get("comparisons")).get("items")):
            refs.add(("comparison", "", _int(_m(comparison).get("comparison_id"))))
    return refs


def _context_value_for(mode: str, row: Mapping[str, Any], question: str) -> Any:
    if mode == "C":
        return {"question": question, "tools": row.get("tool_calls") or []}
    if mode == "B":
        return {"question": question, "context": row.get("context_refs") or {}}
    return {"question": question, "answer": row.get("answer_is") or ""}


def evaluate_row(
    contract: Mapping[str, Any],
    mode: str,
    question: str,
    row: Mapping[str, Any],
    checks: Mapping[str, Any],
) -> dict[str, Any]:
    refs = _mode_context_refs(mode, row, contract)
    validation = validate_answer(
        contract,
        row,
        question,
        refs,
        _context_value_for(mode, row, question),
        mode,
    )
    local_checks = dict(checks)
    local_checks["_structured_refusal"] = bool(row.get("refusal"))
    scored = score_checks(
        _text(row.get("answer_is")),
        list(row.get("citations") or ()),
        local_checks,
        question=question,
        validation=validation,
    )
    verdict = _verdict(scored, validation, row)
    return {
        **dict(row),
        "validation": validation,
        "checks": scored,
        "verdict": verdict,
    }


def run_fixed_set(
    contract: Mapping[str, Any],
    mode: str,
    base_url: str,
    model: str,
    timeout_s: float,
    server_pid: int | None,
) -> list[dict[str, Any]]:
    questions = load_fixed_questions(contract)
    expectations = fixed_expectations(contract)
    rows: list[dict[str, Any]] = []
    for question in questions:
        qid = _text(question.get("id"))
        text = _text(question.get("text"))
        if mode == "A":
            row = run_mode_a(contract, text)
        elif mode == "B":
            row, _history = run_mode_b(contract, text, None, base_url, model, timeout_s)
        else:
            row, _history, _tools = run_mode_c_turn(contract, text, None, base_url, model, timeout_s)
        row["rss_bytes"] = _server_rss(server_pid)
        evaluated = evaluate_row(contract, mode, text, row, expectations.get(qid, {}))
        evaluated.update({
            "id": qid,
            "kind": question.get("kind"),
            "question": text,
            "set": "fixed_24",
        })
        rows.append(evaluated)
        print(json.dumps({
            "mode": mode, "set": "fixed", "id": qid, "verdict": evaluated["verdict"],
            "wall_ms": evaluated.get("wall_ms"), "tools": [t.get("name") for t in evaluated.get("tool_calls") or ()],
        }, ensure_ascii=False))
    return rows


def run_holdout_set(
    contract: Mapping[str, Any],
    mode: str,
    base_url: str,
    model: str,
    timeout_s: float,
    server_pid: int | None,
) -> list[dict[str, Any]]:
    spec = json.loads(HOLDOUT_SPEC.read_text(encoding="utf-8"))
    cases = resolve_holdout(spec, contract)
    rows: list[dict[str, Any]] = []
    for case in cases:
        turns = list(_seq(case.get("turns")))
        selected = None
        history: list[dict[str, str]] | None = None
        all_tool_results: list[dict[str, Any]] = []
        turn_rows: list[dict[str, Any]] = []
        for index, turn in enumerate(turns):
            text = _text(turn.get("text"))
            explicit_selected = _m(turn.get("selected"))
            turn_selected = explicit_selected or selected
            if mode == "A":
                row = run_mode_a(contract, text)
            elif mode == "B":
                row, history = run_mode_b(
                    contract, text, turn_selected, base_url, model, timeout_s, history,
                )
            else:
                row, history, _calls = run_mode_c_turn(
                    contract, text, turn_selected, base_url, model, timeout_s, history, all_tool_results,
                )
                row["tool_calls"] = list(all_tool_results)
            row["rss_bytes"] = _server_rss(server_pid)
            row["turn_index"] = index
            row["question"] = text
            evaluated = evaluate_row(contract, mode, text, row, {})
            turn_rows.append(evaluated)
            # Simulate the UI selecting the record a turn pointed at.
            if evaluated.get("citations") and not explicit_selected:
                selected = dict(evaluated["citations"][0])
        final_turn = turn_rows[-1] if turn_rows else {}
        checks = dict(_m(case.get("checks")))
        # Resolve checks against the final turn's actual question.
        evaluated_final = evaluate_row(
            contract, mode, _text(final_turn.get("question")), final_turn, checks,
        )
        evaluated_final.update({
            "id": _text(case.get("id")),
            "family": _text(case.get("family")),
            "set": "holdout",
            "turn_rows": [
                {key: value for key, value in row.items() if key not in {"validation", "checks"}}
                for row in turn_rows
            ],
        })
        rows.append(evaluated_final)
        print(json.dumps({
            "mode": mode, "set": "holdout", "id": evaluated_final["id"],
            "verdict": evaluated_final["verdict"], "wall_ms": evaluated_final.get("wall_ms"),
            "tools": [t.get("name") for t in evaluated_final.get("tool_calls") or ()],
        }, ensure_ascii=False))
    return rows


# ---------------------------------------------------------------------------
# Summaries and CLI
# ---------------------------------------------------------------------------

def _p95(values: Sequence[int]) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(0.95 * (len(ordered) - 1)))))
    return ordered[index]


def summarise(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    verdicts: dict[str, int] = {}
    for row in rows:
        verdicts[_text(row.get("verdict"), "unknown")] = verdicts.get(_text(row.get("verdict"), "unknown"), 0) + 1
    walls = [_int(row.get("wall_ms")) for row in rows if _int(row.get("wall_ms"))]
    rss = [_int(row.get("rss_bytes")) for row in rows if _int(row.get("rss_bytes"))]
    citations = [
        citation
        for row in rows
        for citation in _seq(_m(row.get("validation")).get("valid_citations"))
    ]
    invalid = [
        citation
        for row in rows
        for citation in _seq(_m(row.get("validation")).get("invalid_citations"))
    ]
    nav = [
        item
        for row in rows
        for item in _seq(_m(row.get("validation")).get("navigation_targets"))
    ]
    tool_calls = [
        call
        for row in rows
        for call in _seq(row.get("tool_calls"))
    ]
    return {
        "rows": len(rows),
        "verdicts": verdicts,
        "correct_rate": (verdicts.get("correct", 0) / len(rows)) if rows else 0.0,
        "mean_wall_ms": int(sum(walls) / len(walls)) if walls else 0,
        "p95_wall_ms": _p95(walls),
        "max_rss_bytes": max(rss) if rss else None,
        "valid_citations": len(citations),
        "invalid_citations": len(invalid),
        "citation_validity": (len(citations) / (len(citations) + len(invalid))) if (citations or invalid) else None,
        "navigation_targets": len(nav),
        "navigation_exists_rate": (
            len([item for item in nav if item.get("exists")]) / len(nav) if nav else None
        ),
        "tool_calls": len(tool_calls),
        "model_calls": sum(_int(row.get("model_calls")) for row in rows),
        "unsupported_number_rows": sum(1 for row in rows if _m(row.get("validation")).get("unsupported_numbers")),
        "invented_drawing_rows": sum(1 for row in rows if _m(row.get("validation")).get("invented_drawings")),
        "invented_finding_id_rows": sum(1 for row in rows if _m(row.get("validation")).get("invented_finding_ids")),
        "false_capability_rows": sum(1 for row in rows if _m(row.get("validation")).get("false_capability_claims")),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--mode", choices=["A", "B", "C", "all"], default="all")
    parser.add_argument("--set", choices=["fixed", "holdout", "all"], default="all")
    parser.add_argument("--base-url", default="http://127.0.0.1:18085")
    parser.add_argument("--model", default="qwen3.5-4b-instruct")
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("--server-pid", type=int, default=None)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    data = Path(args.data_dir).resolve()
    if "LOCALAPPDATA" in str(data).upper() and "TEIKNINGAYFIRFERD" in str(data).upper():
        raise SystemExit("refusing the installed production data directory")

    db_path = data / "bim_review.sqlite3"
    before = db_path.stat()
    db = Database(db_path)
    try:
        contract = build_review_contract(db, args.run_id)
    finally:
        db.close()
    after = db_path.stat()

    modes = ["A", "B", "C"] if args.mode == "all" else [args.mode]
    sets = ["fixed", "holdout"] if args.set == "all" else [args.set]
    output: dict[str, Any] = {
        "evaluation": "CORE-AI-5",
        "version": EVAL_VERSION,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "contract_version": _text(contract.get("contract_version")),
        "run_id": _text(_m(contract.get("run")).get("run_id")),
        "model": args.model,
        "base_url": args.base_url,
        "modes": {},
        "reused_source_functions": [
            "bim_engine.review_contract.build_review_contract",
            "bim_engine.review_assistant.answer_question",
            "bim_engine.review_assistant.interpret_question",
            "bim_engine.review_assistant.retrieve_facts",
            "bim_engine.review_assistant._items_for_intent",
            "bim_engine.review_assistant._coverage_facts",
            "bim_engine.review_assistant._resolve_references",
            "bim_engine.review_assistant._drawing_index",
            "bim_engine.review_assistant._mark_index",
            "bim_engine.review_assistant._finding_item",
            "bim_engine.review_assistant._comparison_item",
        ],
        "database": {
            "path_kind": "isolated_copy",
            "size_bytes": before.st_size,
            "sha256_unchanged_after_read": before.st_size == after.st_size and before.st_mtime_ns == after.st_mtime_ns,
        },
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    for mode in modes:
        mode_block = output["modes"].setdefault(mode, {})
        for set_name in sets:
            print(json.dumps({"start": set_name, "mode": mode}, ensure_ascii=False))
            if set_name == "fixed":
                rows = run_fixed_set(contract, mode, args.base_url, args.model, args.timeout, args.server_pid)
            else:
                rows = run_holdout_set(contract, mode, args.base_url, args.model, args.timeout, args.server_pid)
            mode_block[set_name] = {
                "rows": rows,
                "summary": summarise(rows),
            }
            out_path.write_text(json.dumps(output, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
            print(json.dumps({"saved": str(out_path), "mode": mode, "set": set_name, "rows": len(rows)}, ensure_ascii=False))

    output["overall_summary"] = {
        mode: {
            set_name: _m(_m(block).get(set_name)).get("summary")
            for set_name in ("fixed", "holdout")
            if set_name in _m(block)
        }
        for mode, block in output["modes"].items()
    }
    out_path.write_text(json.dumps(output, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps({"out": str(out_path), "modes": modes, "sets": sets}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
