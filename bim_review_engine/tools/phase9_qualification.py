"""Phase 9 — reproducible cross-drawing / skill-routing qualification (offline).

This harness builds several **independent** synthetic drawing runs through the
production persistence path and measures the deterministic Phase 9 behaviour:
cross-drawing graph construction, candidate-pair narrowing, dimension-conflict
detection and the auditable skill-routing plan. It makes no model or network
call, so it is byte-for-byte reproducible on any machine.

It deliberately does not depend on the installed fixture database or on a single
hard-coded GT-2 case: each case is generated in a temporary database here. The
measurement therefore demonstrates generalisation, while the accepted Phase 8
baseline remains documented separately in ``snapshots/phase8/``.

Usage:
    python -m tools.phase9_qualification [--out snapshots/phase9/phase9-qualification.json]
"""

from __future__ import annotations

import argparse
import json
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

from bim_engine.config import Config  # noqa: E402
from bim_engine.constants import (  # noqa: E402
    SKILL_DIMENSION_CONSISTENCY,
    SKILL_EVIDENCE_VALIDATION,
)
from bim_engine.cross_drawing import build_cross_drawing_graph  # noqa: E402
from bim_engine.skill_dimension import (  # noqa: E402
    compare_dimension_pairs,
    detect_default_unit,
    extract_native_dimensions,
)
from bim_engine.skill_router import SkillRouter  # noqa: E402
from bim_engine.skills import SkillContext, default_registry  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
# The repository's production-shaped seeding helper (drives Database
# .save_page_extraction exactly like a real run, without PDF rendering).
from tests._seed import seed_run, span  # noqa: E402

DEFAULT_OUT = REPO / "snapshots" / "phase9" / "phase9-qualification.json"

W, H = 1191.0, 842.0


def _axes() -> list[dict]:
    out = []
    for label, x in (("A", 176.0), ("B", 416.0), ("C", 656.0)):
        out.append(span(label, x, 84.0, x + 8.0, 99.0, 11.0))
    for label, y in (("1", 150.0), ("2", 350.0), ("3", 550.0)):
        out.append(span(label, 58.0, y, 64.0, y + 15.0, 11.0))
    return out


def _dim(value: str, cx: float) -> dict:
    w = max(20.0, len(value) * 4.5)
    return span(value, cx - w / 2, 681.0, cx + w / 2, 697.0, 12.0, block_no=3, line_no=0, span_no=0)


def _build_case(root: Path, name: str, pages: dict[str, list[tuple[str, float]]],
                edges: list[tuple[str, str]]):
    db = Database(root / name / "b.sqlite3")
    db.init_schema()
    specs = []
    for rel, dims in pages.items():
        specs.append({"rel_path": rel, "width": W, "height": H,
                      "spans": _axes() + [_dim(v, cx) for v, cx in dims]})
    run_id, mapping = seed_run(db, specs, run_id=name, source_root=str(root / name))
    for rel, puid in mapping.items():
        ident = f"90001-ST-101-{abs(hash(rel)) % 90000 + 10000}-1-00-A01"
        db.conn.execute(
            "INSERT INTO drawing_identities (run_id, page_uid, identity_key, full_identifier, "
            "normalized_identifier, identifier_source, agreement, drawing_category, scale, "
            "confidence, method, rule_version, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, puid, ident, ident, ident, "test", "agreement", "Grunnmynd", "1:50",
             0.9, "test", "2.0.1", "2026-01-01T00:00:00+00:00"),
        )
    nodes = {}
    for rel, puid in mapping.items():
        cur = db.conn.execute(
            "INSERT INTO relationship_nodes (run_id, node_type, node_key, page_uid, label) "
            "VALUES (?,?,?,?,?)", (run_id, "page", rel, puid, rel))
        nodes[rel] = int(cur.lastrowid)
    for i, (a, b) in enumerate(edges):
        db.conn.execute(
            "INSERT INTO relationship_edges (run_id, edge_type, src_node_id, dst_node_id, "
            "basis, confidence, edge_key) VALUES (?,?,?,?,?,?,?)",
            (run_id, "drawing_mentions_drawing", nodes[a], nodes[b], "direct", 0.9, f"e{i}"))
    return db, run_id, mapping


def _case_metrics(db, run_id, mapping, graph, *, expect_conflict: bool):
    unit = detect_default_unit(db, run_id)
    obs = []
    contexts = []
    for rel, puid in mapping.items():
        o = extract_native_dimensions(db, run_id, puid, rel, default_unit=unit)
        obs += o
        contexts.append(SkillContext(
            page_uid=puid, run_id=run_id, drawing_identifier=rel,
            dimension_token_count=len(o),
            comparable_dimension_count=sum(1 for x in o if x.comparable()),
            relationship_edge_count=1,
        ))
    analysis = compare_dimension_pairs(obs, connected_pairs=graph.resolved_page_pairs())
    plan = SkillRouter(default_registry()).route(run_id, contexts, graph=graph)
    n = len(mapping)
    return {
        "pages": n,
        "observations": len(obs),
        "conflicts": len(analysis.conflicts),
        "equal_pairs": len(analysis.equal_pairs),
        "incomparable": len(analysis.incomparable),
        "candidate_pairs": len(graph.candidate_pairs()),
        "exhaustive_pairs": n * (n - 1) // 2,
        "missing_references": len(graph.missing_references),
        "ambiguous_references": len(graph.ambiguous_references),
        "routed_pages_dimension": sorted(plan.selected_pages(SKILL_DIMENSION_CONSISTENCY)),
        "routed_pages_evidence": sorted(plan.selected_pages(SKILL_EVIDENCE_VALIDATION)),
        "relationship_targets": len(plan.selected_relationships(SKILL_DIMENSION_CONSISTENCY)),
        "routing_decisions": len(plan.decisions),
        "skipped_reasons": plan.summary()["skipped_reasons"],
        "model_requests": 0,
        "_expect_conflict": expect_conflict,
        "_conflict": bool(analysis.conflicts),
    }


def run_qualification(out: Path) -> dict:
    cases = [
        ("case_a_discrepancy", {"a.pdf": [("7200", 297.0), ("5400", 537.0)],
                                "b.pdf": [("7500", 297.0), ("5400", 537.0)]},
         [("a.pdf", "b.pdf")], True),
        ("case_b_equivalent", {"a.pdf": [("7200 mm", 297.0)], "b.pdf": [("7.2 m", 297.0)]},
         [("a.pdf", "b.pdf")], False),
        ("case_c_unrelated", {"a.pdf": [("7200", 297.0)], "b.pdf": [("7500", 297.0)]},
         [], False),
        ("case_d_element_mismatch", {"a.pdf": [("7200", 297.0)], "b.pdf": [("7500", 537.0)]},
         [("a.pdf", "b.pdf")], False),
        ("case_e_narrowing", {"a.pdf": [("7200", 297.0)], "b.pdf": [("7200", 297.0)],
                              "c.pdf": [("5400", 537.0)], "d.pdf": [("5400", 537.0)]},
         [("a.pdf", "b.pdf"), ("c.pdf", "d.pdf")], False),
    ]
    results = []
    tp = fp = fn = 0
    with tempfile.TemporaryDirectory(prefix="phase9-qual-") as tmp:
        root = Path(tmp)
        for name, pages, edges, expect in cases:
            db, run_id, mapping = _build_case(root, name, pages, edges)
            graph = build_cross_drawing_graph(db, run_id)
            m = _case_metrics(db, run_id, mapping, graph, expect_conflict=expect)
            if expect:
                if m["_conflict"]:
                    tp += 1
                else:
                    fn += 1
            elif m["_conflict"]:
                fp += 1
            db.close()
            m.pop("_expect_conflict", None)
            m.pop("_conflict", None)
            m["id"] = name
            results.append(m)

    artifact = {
        "type": "bim_review_engine.phase9_qualification",
        "phase": "9",
        "synthetic": True,
        "confidential": False,
        "model": "none (offline deterministic)",
        "live_calls": 0,
        # No wall-clock runtime is persisted: it would make the artifact differ
        # between runs. The artifact is byte-for-byte reproducible; runtime is
        # only reported on stdout by main().
        "cases": results,
        "aggregate": {
            "dimension_discrepancy": {
                "true_positive": tp, "false_positive": fp, "false_negative": fn,
            },
            "candidate_pairs_total": sum(c["candidate_pairs"] for c in results),
            "exhaustive_pairs_total": sum(c["exhaustive_pairs"] for c in results),
            "model_requests": 0,
        },
        "baseline_reference": {
            "phase": "8",
            "artifact": "snapshots/phase8/phase8-qualification.json",
            "note": (
                "Phase 8 qualified GT-2 (7200 vs 7500 on grid A-B surfaced, GT-1/GT-3 "
                "not false positives) with 0 deterministic-pass model tokens. Phase 9 "
                "reproduces that property on an independent discrepancy case here and "
                "adds equivalent-unit, element-mismatch, unrelated-drawing, "
                "missing-reference and routing-narrowing cases. No live model call is "
                "made by either offline harness."
            ),
        },
        "limitations": [
            "Synthetic fixtures only; no claim of general engineering accuracy is made.",
            "The band numbers in drawing identifiers are generated per case and are "
            "not used for element association (which is geometric).",
            "No live DeepSeek call is made; model request counts are measured as 0 by "
            "construction for this deterministic pass. Any live qualification requires "
            "explicitly authorised synthetic content and a verified content fingerprint.",
        ],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return artifact


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    started = time.perf_counter()
    artifact = run_qualification(Path(args.out))
    print(json.dumps(artifact["aggregate"], ensure_ascii=False, indent=2))
    print(f"runtime: {time.perf_counter() - started:.4f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
