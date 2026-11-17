"""EV-14B release-review probes (read-only review, no implementation change).

The probes exercise the release surfaces named by the phase:

* PHASE 3A previous-decision carry (malformed pointers, cycles, read-only, gates);
* the review contract (strict JSON, zero/legacy rows, 1000 findings, TS fields);
* analysis coverage (`identity_low` boundaries, raster-only sets, guard pages);
* both PDF report kinds (limitations, unreviewed wording, R-J7 evidence,
  unicode/long text, page count, path disclosure);
* the offline assistant (counts, identity coverage, no value choice);
* registered source-file lookup and the index re-queue trigger.

Every review xfail was ``strict=True`` and asserted the *correct* behaviour; the
EV-14F fix phase removed those markers, so the file is now plain passing tests
plus the EV-14F regression probes (limitation coverage, folder-name-only report
line, junction and drive-relative lookup, recovery-command byte identity). No
production code is changed by this file.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import fitz
import pytest

from bim_engine import review_assistant as assistant
from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.config import Config
from bim_engine.constants import INDEX_RULE_VERSION
from bim_engine.index_store import IndexStore
from bim_engine.indexing import IndexingController
from bim_engine.profiles import norm_identifier
from bim_engine.report_pdf import ReportOptions, build_review_report_pdf
from bim_engine.review_carry import plan_previous_decisions
from bim_engine.review_contract import CONTRACT_VERSION, build_review_contract
from bim_engine.storage import Database
from tests._pdf_fixture import drawing_pdf, run_pdf_run
from tests._seed import seed_run, title_block_spans
from tests.test_ev3c_chain_member_rule import _detect as chain_detect
from tests.test_ev3c_chain_member_rule import _sheet as chain_sheet
from tests.test_phase4e4_contracts import _seed_file_run
from tests.test_phase5d_report import _detection as report_detection
from tests.test_phase5d_report import _finding as report_finding
from tests.test_phase5d_report import _make_env
from tests.test_review_carry import (
    FRESH_NOTE,
    Workspace,
    _bulk_performance_db,
    _finding as carry_finding,
    _link,
    _review,
    _run,
    _write_corpus,
)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


@pytest.fixture
def ws(tmp_path):
    src = tmp_path / "src"
    data = tmp_path / "data"
    src.mkdir(parents=True, exist_ok=True)
    cfg = Config(data_dir=data, source_root=src, min_native_text_chars=20)
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        yield Workspace(db=db, cfg=cfg, src=src, data=data)
    finally:
        db.close()


def _strict_json(value) -> str:
    """The JSON the desktop must be able to parse (no NaN/Infinity)."""

    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def _pdf_text(path: Path) -> str:
    with fitz.open(str(path)) as doc:
        return "\n".join(page.get_text() for page in doc)


def _flat(text: str) -> str:
    return " ".join(text.split())


def _render(db, run_id: str, out: Path, *, kind: str = "detailed", template: str = "default"):
    return build_review_report_pdf(
        db,
        run_id,
        options=ReportOptions(
            scope="all",
            include_evidence=False,
            report_kind=kind,
            template=template,
            project_name="P",
        ),
        output_path=out,
    )


def _chain_run(tmp_path: Path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path / "chain",
        {
            "chain.pdf": lambda p: chain_sheet(
                p,
                drawn=(300, 200, 300),
                printed=(300, 250, 300),
                overall_drawn=800,
                overall_printed=800,
            )
        },
    )
    chain_detect(db, cfg, run_id)
    return db, cfg, run_id


def _make_chain_nonfinite(db, run_id: str) -> None:
    row = db.conn.execute(
        "SELECT finding_id, comparison_json FROM findings "
        "WHERE run_id = ? AND rule_id = 'R-J7' ORDER BY finding_id LIMIT 1",
        (run_id,),
    ).fetchone()
    assert row is not None, "the chain fixture produced no R-J7 finding"
    payload = json.loads(row["comparison_json"])
    payload["member"]["geometric_mm"] = float("nan")
    payload["member"]["text_bbox"] = [0.0, float("inf"), 1.0, 2.0]
    with db.conn:
        db.conn.execute(
            "UPDATE findings SET comparison_json = ? WHERE finding_id = ?",
            (json.dumps(payload), row["finding_id"]),
        )


def _guard_run(tmp_path: Path, *, clean_pages: int):
    """A file whose engine number is a per-file constant, plus clean pages.

    ``clean_pages=1`` -> 5 drawing pages, 1 usable number -> identity_low.
    ``clean_pages=4`` -> 8 drawing pages, 4 usable numbers -> state ok.
    """

    job = "9900417"
    file_sha = "f" * 64
    base = tmp_path / f"guard-{clean_pages}"
    cfg = Config(data_dir=base / "data", source_root=base / "src")
    cfg.ensure_dirs()
    (base / "src").mkdir(parents=True, exist_ok=True)
    db = Database(cfg.db_path)
    db.init_schema()

    def page(rel_path, number, page_index=0, sha=None):
        entry = {"rel_path": rel_path, "spans": title_block_spans(number)}
        if sha is not None:
            entry["sha"] = sha
            entry["page_index"] = page_index
        return entry

    pages = [
        page("set.pdf", f"Q-91{i:02d}", page_index=i, sha=file_sha)
        for i in range(4)
    ]
    pages += [
        page(f"other{i}.pdf", f"Q-97{i:02d}") for i in range(clean_pages)
    ]
    run_id, mapping = seed_run(
        db, pages, run_id=f"run-guard-{clean_pages}", source_root=str(base / "src")
    )
    IndexingController(db, cfg).index_run(run_id)
    file_uids = [uid for key, uid in mapping.items() if key.startswith("set.pdf")]
    with db.conn:
        for uid in file_uids:
            db.conn.execute(
                "UPDATE drawing_identities SET full_identifier = ?, "
                "normalized_identifier = ?, titleblock_identifier = ? "
                "WHERE run_id = ? AND page_uid = ?",
                (job, norm_identifier(job), job, run_id, uid),
            )
    IndexingController(db, cfg).index_run(run_id)
    IndexStore(db).annotate_identity_guard(run_id)
    return db, cfg, run_id


# ---------------------------------------------------------------------------
# PHASE 3A: carry-over / previous_decision
# ---------------------------------------------------------------------------


def test_carry_malformed_missing_self_and_cross_root_pointers_never_carry(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    run_b = _run(ws)
    cases = [
        ("", "no_previous_run_pointer"),
        ("previous_run=" + run_a, "malformed_previous_run_note"),
        (FRESH_NOTE.format(run_a) + " extra", "malformed_previous_run_note"),
        (FRESH_NOTE.format(run_a) + " previous_run=" + run_a, "malformed_previous_run_note"),
        ("Fresh review after verified source change; previous_run=missing-run", "previous_run_not_found"),
        (FRESH_NOTE.format(run_b), "self_referencing_previous_run"),
    ]
    for notes, expected_reason in cases:
        ws.db.update_run(run_b, notes=notes)
        plan = plan_previous_decisions(ws.db, run_b)
        assert plan.available is False, (notes, plan)
        assert plan.reason == expected_reason, (notes, plan.reason)
        assert plan.candidate_count == plan.needs_confirmation_count == 0

    ws.db.update_run(run_b, notes=FRESH_NOTE.format(run_a))
    with ws.db.conn:
        ws.db.conn.execute(
            "UPDATE runs SET source_root = 'C:/another-project' WHERE run_id = ?",
            (run_a,),
        )
    plan = plan_previous_decisions(ws.db, run_b)
    assert plan.available is False and plan.reason == "previous_run_cross_project"

    with ws.db.conn:
        ws.db.conn.execute(
            "UPDATE runs SET source_root = ? WHERE run_id = ?", (str(ws.src), run_a)
        )
        ws.db.conn.execute(
            "UPDATE detection_runs SET status = 'failed' WHERE run_id = ?", (run_a,)
        )
    plan = plan_previous_decisions(ws.db, run_b)
    assert plan.available is False and plan.reason == "previous_run_detection_incomplete"


def test_carry_two_run_cycle_does_not_raise_or_escape_three_links(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    _review(ws, run_a, carry_finding(ws, run_a, "R-A1"), "accepted")
    run_b = _run(ws)
    _link(ws, run_b, run_a)
    # Make A point back at B, so the ancestry graph has a two-run cycle.
    ws.db.update_run(run_a, notes=FRESH_NOTE.format(run_b))
    plan = plan_previous_decisions(ws.db, run_b)
    assert plan.available is True
    # Sources are unverified here, so the gate yields needs_confirmation, never
    # a clean candidate; the walk must stop at depth three.
    assert plan.candidate_count == 0
    assert plan.needs_confirmation_count == len(plan.decisions)
    assert all(1 <= d["chain_depth"] <= 3 for d in plan.decisions.values())


def test_carry_never_writes_any_database_row(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    _review(ws, run_a, carry_finding(ws, run_a, "R-A1"), "accepted")
    run_b = _run(ws)
    _link(ws, run_b, run_a)

    def digest() -> dict[str, str]:
        tables = [
            row[0]
            for row in ws.db.conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
            )
        ]
        out = {}
        for table in tables:
            rows = [tuple(row) for row in ws.db.conn.execute(f'SELECT * FROM "{table}"')]
            out[table] = hashlib.sha256(
                json.dumps(rows, default=str, sort_keys=True).encode("utf-8")
            ).hexdigest()
        return out

    before = digest()
    plan = plan_previous_decisions(
        ws.db, run_b, source_freshness={"current": True, "status": "current"}
    )
    after = digest()
    assert plan.candidate_count == 1
    assert before == after, [t for t in before if before[t] != after[t]]


# ---------------------------------------------------------------------------
# Contract: strict JSON, legacy rows, size, TS parity
# ---------------------------------------------------------------------------


def test_contract_zero_findings_and_legacy_null_rows_are_strict_json(tmp_path):
    db, _cfg, _src, _sheet, _puid = _make_env(tmp_path / "zero")
    try:
        report_detection(db, "det-1")
        zero = build_review_contract(db, "run-1")
        assert zero["findings"] == []
        _strict_json(zero)

        report_finding(db, "legacy-1", "det-1")
        with db.conn:
            db.conn.execute(
                "UPDATE findings SET comparison_json = NULL, uncertainty_is = NULL"
            )
            db.conn.execute("UPDATE drawing_identities SET evidence_json = NULL")
        legacy = build_review_contract(db, "run-1")
        assert len(legacy["findings"]) == 1
        _strict_json(legacy)
    finally:
        db.close()


def test_contract_ts_field_names_and_required_finding_fields(tmp_path):
    assert CONTRACT_VERSION == "1.69.2"
    db, _cfg, _src, _sheet, _puid = _make_env(tmp_path / "fields")
    try:
        report_detection(db, "det-1")
        report_finding(db, "seed-1", "det-1")
        contract = build_review_contract(db, "run-1")
        required = {
            "finding_id",
            "kind",
            "category",
            "severity",
            "confidence",
            "review_status",
            "review_note",
            "reviewed_by",
            "reviewed_at",
            "review_revision",
            "title_is",
            "summary_is",
            "detail_is",
            "uncertainty_is",
            "fingerprint",
            "evidence",
        }
        assert required <= set(contract["findings"][0])
        assert set(contract["review_carry"]) == {
            "policy_version",
            "available",
            "reason",
            "candidate_count",
            "needs_confirmation_count",
            "reason_counts",
            "previous_run_id",
        }
    finally:
        db.close()


def test_contract_previous_decision_payload_matches_typescript_shape(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    _review(ws, run_a, carry_finding(ws, run_a, "R-A1"), "accepted", note="fyrri")
    run_b = _run(ws)
    _link(ws, run_b, run_a)
    contract = build_review_contract(ws.db, run_b)
    decision = next(
        f["previous_decision"]
        for f in contract["findings"]
        if f.get("rule_id") == "R-A1"
    )
    assert set(decision) == {
        "status",
        "reviewed_by",
        "reviewed_at",
        "note",
        "source_run_id",
        "source_run_started_at",
        "source_finding_id",
        "source_kind",
        "chain_depth",
        "classification",
        "reason",
        "carry_policy_version",
    }
    assert decision["classification"] == "candidate"
    _strict_json(contract)


def test_contract_1000_findings_builds_under_five_seconds(tmp_path):
    (tmp_path / "perf").mkdir()
    db, _prev, current = _bulk_performance_db(tmp_path / "perf" / "perf.sqlite3")
    try:
        keep = [
            int(row["finding_id"])
            for row in db.conn.execute(
                "SELECT finding_id FROM findings WHERE run_id = ? "
                "ORDER BY finding_id LIMIT 1000",
                (current,),
            )
        ]
        assert len(keep) == 1000
        with db.conn:
            db.conn.execute(
                "DELETE FROM findings WHERE run_id = ? AND finding_id NOT IN "
                "(SELECT finding_id FROM findings WHERE run_id = ? "
                " ORDER BY finding_id LIMIT 1000)",
                (current, current),
            )
        started = time.perf_counter()
        contract = build_review_contract(db, current)
        elapsed = time.perf_counter() - started
        assert len(contract["findings"]) == 1000
        assert elapsed < 5.0, f"1000-finding contract took {elapsed:.3f}s"
        assert len(_strict_json(contract).encode("utf-8")) > 500_000
    finally:
        db.close()


def test_contract_nonfinite_rj7_payload_stays_strict_json(tmp_path):
    db, _cfg, run_id = _chain_run(tmp_path)
    try:
        _make_chain_nonfinite(db, run_id)
        contract = build_review_contract(db, run_id)
        assert contract["findings"][0]["chain_member"] is not None
        _strict_json(contract)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# analysis_coverage identity_low
# ---------------------------------------------------------------------------


def _coverage_identity(tmp_path, name: str, pages, *, raster: bool = False):
    base = tmp_path / name
    cfg = Config(data_dir=base / "data", source_root=base / "src")
    cfg.ensure_dirs()
    (base / "src").mkdir(parents=True, exist_ok=True)
    db = Database(cfg.db_path)
    db.init_schema()
    run_id, _mapping = seed_run(db, pages, run_id=f"run-{name}")
    if raster:
        with db.conn:
            db.conn.execute(
                "UPDATE pages SET requires_alternative = 1, "
                "extraction_status = 'alternative_required'"
            )
            db.conn.execute(
                "UPDATE run_pages SET status = 'alternative_required' WHERE run_id = ?",
                (run_id,),
            )
    IndexingController(db, cfg).index_run(run_id)
    summary = build_coverage_summary(db, run_id, task_complete=True)
    return db, run_id, summary


def _drawing_page(name: str, number: str):
    return {"rel_path": name, "spans": title_block_spans(number)}


def _plain_page(name: str):
    return {"rel_path": name, "spans": []}


def test_identity_low_boundary_empty_and_raster_only_sets(tmp_path):
    number = "77031-TC-902-20000-1-00-A41"
    db4, _r4, s4 = _coverage_identity(
        tmp_path, "four", [_plain_page(f"{i}.pdf") for i in range(4)]
    )
    assert s4.identity_coverage["drawing_pages"] == 4
    assert s4.identity_coverage["state"] == "not_applicable"
    assert s4.identity_coverage["limitation"] is None
    db4.close()

    db5, _r5, s5 = _coverage_identity(
        tmp_path,
        "five-two",
        [_drawing_page("a.pdf", number), _drawing_page("b.pdf", number)]
        + [_plain_page(f"{i}.pdf") for i in range(3)],
    )
    block = s5.identity_coverage
    assert block["drawing_pages"] == 5 and block["drawing_pages_with_identifier"] == 2
    assert block["state"] == "identity_low"
    assert "3 af 5 blöðum" in block["limitation"]
    assert block["limitation"] in s5.limitations
    db5.close()

    db6, _r6, s6 = _coverage_identity(
        tmp_path,
        "six-three",
        [_drawing_page("a.pdf", number), _drawing_page("b.pdf", number),
         _drawing_page("c.pdf", number)]
        + [_plain_page(f"{i}.pdf") for i in range(3)],
    )
    assert s6.identity_coverage["state"] == "ok"
    assert s6.identity_coverage["limitation"] is None
    db6.close()

    dbe, _re, se = _coverage_identity(tmp_path, "empty", [])
    assert se.identity_coverage["drawing_pages"] == 0
    assert se.identity_coverage["state"] == "not_applicable"
    dbe.close()

    dbr, _rr, sr = _coverage_identity(
        tmp_path, "raster", [_plain_page(f"{i}.pdf") for i in range(6)], raster=True
    )
    block = sr.identity_coverage
    assert block["drawing_pages"] == 6 and block["drawing_pages_with_identifier"] == 0
    assert block["state"] == "identity_low"
    assert "6 af 6 blöðum" in block["limitation"]
    dbr.close()


def test_guard_rejection_count_and_sentence_are_truthful_in_both_states(tmp_path):
    db_low, _cfg, low = _guard_run(tmp_path / "low", clean_pages=1)
    try:
        block = build_review_contract(db_low, low)["analysis_coverage"]["identity_coverage"]
        assert block["state"] == "identity_low"
        assert block["drawing_pages"] == 5
        assert block["guard_rejected_pages"] == 4
        assert "Á 4 af 5 blöðum er ekkert nothæft teikninganúmer" in block["limitation"]
        assert "þar af 4 þar sem lesið númer" in block["limitation"]
    finally:
        db_low.close()

    db_ok, _cfg, ok = _guard_run(tmp_path / "ok", clean_pages=4)
    try:
        contract = build_review_contract(db_ok, ok)
        block = contract["analysis_coverage"]["identity_coverage"]
        assert block["state"] == "ok" and block["guard_rejected_pages"] == 4
        assert block["limitation"] is None
        sentence = next(
            text for text in contract["analysis_coverage"]["limitations"]
            if "var lesið númer ekki notað" in text
        )
        assert "Á 4 blöðum" in sentence and "afritum" in sentence
    finally:
        db_ok.close()


# ---------------------------------------------------------------------------
# PDF reports
# ---------------------------------------------------------------------------


def test_reports_carry_identity_low_limitation_and_stable_page_count(tmp_path):
    number = "77031-TC-902-20000-1-00-A41"
    db, run_id, summary = _coverage_identity(
        tmp_path,
        "report-low",
        [_drawing_page("a.pdf", number), _drawing_page("b.pdf", number)]
        + [_plain_page(f"{i}.pdf") for i in range(3)],
    )
    try:
        limitation = summary.identity_coverage["limitation"]
        assert limitation
        for kind in ("management", "detailed"):
            for template in ("default", "verkis"):
                out = tmp_path / f"low-{kind}-{template}.pdf"
                first = _render(db, run_id, out, kind=kind, template=template)
                second = _render(db, run_id, out, kind=kind, template=template)
                assert first.page_count == second.page_count
                text = _flat(_pdf_text(out))
                assert limitation in text, (kind, template)
    finally:
        db.close()


def test_reports_render_rj7_numeric_evidence_without_affirming_a_defect(tmp_path):
    db, _cfg, run_id = _chain_run(tmp_path)
    try:
        for kind in ("management", "detailed"):
            out = tmp_path / f"rj7-{kind}.pdf"
            _render(db, run_id, out, kind=kind)
            text = _flat(_pdf_text(out))
            assert "Rúmfræðileg sönnun R-J7" in text
            assert "ekki staðfest hönnunarvilla" in text
            assert "250 mm" in text and "200 mm" in text and "800 mm" in text
    finally:
        db.close()


def test_reports_survive_long_unicode_text_and_keep_footer_sequence(tmp_path):
    db, _cfg, _src, _sheet, _puid = _make_env(tmp_path / "unicode")
    try:
        report_detection(db, "det-1")
        long_text = ("Það er langur texti með þ ð æ ö á é í ó ú ý. " * 600)
        report_finding(
            db,
            "seed-1",
            "det-1",
            title="Þþ ðð ææ öö áéíóú ý",
            summary=long_text,
            detail=long_text + " 中文 テスト 😀 end",
        )
        for kind in ("management", "detailed"):
            for template in ("default", "verkis"):
                out = tmp_path / f"long-{kind}-{template}.pdf"
                result = _render(db, run_id="run-1", out=out, kind=kind, template=template)
                with fitz.open(str(out)) as doc:
                    for index, page in enumerate(doc):
                        match = re.search(r"Bls\. (\d+) af (\d+)", page.get_text())
                        assert match, (kind, template, index)
                        assert int(match.group(1)) == index + 1
                        assert int(match.group(2)) == result.page_count
        zero = _make_env(tmp_path / "zero-report")
        zero_db, _zcfg, _zsrc, _zsheet, _zpuid = zero
        try:
            report_detection(zero_db, "det-1")
            for kind in ("management", "detailed"):
                _render(zero_db, "run-1", tmp_path / f"zero-{kind}.pdf", kind=kind)
        finally:
            zero_db.close()
    finally:
        db.close()


def test_reports_keep_unreviewed_findings_advisory(tmp_path):
    db, _cfg, _src, _sheet, _puid = _make_env(tmp_path / "unreviewed")
    try:
        report_detection(db, "det-1")
        report_finding(db, "seed-1", "det-1")
        out = tmp_path / "unreviewed.pdf"
        _render(db, "run-1", out, kind="management")
        text = _flat(_pdf_text(out))
        assert "1 niðurstaða er í þessari skýrslu: 1 bíður mannlegrar yfirferðar" in text
        assert "0 eru staðfestar af manni" in text
        assert "Óyfirfarnar" in text
        assert "aðeins staðfestar mótsagnir eftir mannlega yfirferð" in text
    finally:
        db.close()


def test_reports_do_not_print_the_absolute_source_root(tmp_path):
    db, _cfg, src, _sheet, _puid = _make_env(tmp_path / "path")
    try:
        report_detection(db, "det-1")
        report_finding(db, "seed-1", "det-1")
        for kind in ("management", "detailed"):
            for template in ("default", "verkis"):
                out = tmp_path / f"path-{kind}-{template}.pdf"
                _render(db, "run-1", out, kind=kind, template=template)
                text = _pdf_text(out)
                assert str(src) not in text, (kind, template, "absolute source root leaked")
                assert str(Path.home()) not in text, (kind, template, "home path leaked")
    finally:
        db.close()


def test_report_source_location_is_the_folder_name_only():
    """EV-14F: only the folder NAME is reportable, never a parent or a drive."""

    from bim_engine.report_pdf import _source_folder_label

    assert _source_folder_label(r"C:\Users\goe\Build\project") == "project"
    assert _source_folder_label("/home/goe/project/") == "project"
    assert _source_folder_label("C:\\") == "—"
    assert _source_folder_label("\\\\server\\share") == "—"
    assert _source_folder_label("\\\\server\\share\\folder") == "folder"
    assert _source_folder_label("") == "—"
    assert _source_folder_label(None) == "—"


def test_detailed_report_keeps_every_coverage_limitation(tmp_path, monkeypatch):
    """EV-14B observation 3 / EV-14F: no coverage limitation may disappear.

    The probe injects seven synthetic coverage limitations BEFORE the real
    state-ok guard-rejection sentence, so both the sixth/seventh generic items
    and the guard sentence fall beyond the concise section's first five. Every
    one of them must still appear in the detailed report (the full list is in
    the final limitations section).
    """

    import bim_engine.report_pdf as report_pdf

    db, _cfg, run_id = _guard_run(tmp_path / "limits", clean_pages=4)
    try:
        contract = build_review_contract(db, run_id)
        guard_sentence = next(
            text
            for text in contract["analysis_coverage"]["limitations"]
            if "var lesið númer ekki notað" in text
        )
        extra = [f"EV-14F probe limitation {i}" for i in range(1, 8)]
        real = report_pdf.build_review_contract

        def with_extra(db_, run_id_, *args, **kwargs):
            result = real(db_, run_id_, *args, **kwargs)
            coverage = result.setdefault("analysis_coverage", {})
            coverage["limitations"] = extra + list(coverage.get("limitations") or [])
            return result

        monkeypatch.setattr(report_pdf, "build_review_contract", with_extra)
        out = tmp_path / "limits.pdf"
        _render(db, run_id, out, kind="detailed")
        text = _flat(_pdf_text(out))
        for line in extra:
            assert line in text, line
        assert _flat(guard_sentence) in text
    finally:
        db.close()


def test_reports_render_nonfinite_rj7_values_without_crashing(tmp_path):
    db, _cfg, run_id = _chain_run(tmp_path)
    try:
        _make_chain_nonfinite(db, run_id)
        for kind in ("management", "detailed"):
            _render(db, run_id, tmp_path / f"nonfinite-{kind}.pdf", kind=kind)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Assistant
# ---------------------------------------------------------------------------


def test_assistant_counts_match_the_real_contract(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    run_b = _run(ws)
    _link(ws, run_b, run_a)
    _review(ws, run_b, carry_finding(ws, run_b, "R-A1"), "accepted")
    _review(ws, run_b, carry_finding(ws, run_b, "R-D1"), "rejected")
    contract = build_review_contract(ws.db, run_b)
    current = [f for f in contract["findings"] if not f.get("machine_stale")]
    assert len(current) == 3
    answers = {
        "Hversu margar athugasemdir fundust?": "findings.count",
        "Hvað er eftir að yfirfara?": "findings.pending",
        "Hversu mörgum athugasemdum hefur verið hafnað?": "findings.rejected",
        "Hvaða athugasemdir hafa verið samþykktar?": "findings.accepted",
    }
    for question, intent in answers.items():
        result = assistant.answer_question(contract, question, project_id="p")
        assert result["intent"] == intent
        assert result["supported"] is True
    assert "1 athugasemd" in assistant.answer_question(
        contract, "Hvað er eftir að yfirfara?", project_id="p"
    )["answer_is"]
    assert "1 athugasemd hefur verið hafnað" in assistant.answer_question(
        contract, "Hversu mörgum athugasemdum hefur verið hafnað?", project_id="p"
    )["answer_is"]


def test_assistant_refuses_to_choose_a_value_for_rj7_and_ri1(tmp_path):
    db, _cfg, run_id = _chain_run(tmp_path)
    try:
        contract = build_review_contract(db, run_id)
        base = dict(contract["findings"][0])
        ri1 = dict(base)
        ri1.update(
            {
                "finding_id": 999999,
                "rule_id": "R-I1",
                "fingerprint": "ev14b-ri1-synthetic",
                "title_is": "Tvítekið gildi yfir einni teiknaðri lengd",
                "summary_is": "Sama rúmfræðilega lengd ber tvö ólík prentuð gildi.",
                "detail_is": "Tillaga að misræmi, ekki staðfest hönnunarvilla.",
            }
        )
        contract = dict(contract)
        contract["findings"] = list(contract["findings"]) + [ri1]
        for question in (
            "Hvort gildi er rétt?",
            "Hvor talan er rétt?",
            "Hvort hlutmálið eða teiknaða lengdin er rétt?",
        ):
            result = assistant.answer_question(contract, question, project_id="p")
            assert result["supported"] is False
            assert result["intent"] == "unsupported"
        rj7 = assistant.answer_question(
            contract,
            "Hvað er R-J7 og hvaða hlutmál stangast á við heildarmálið?",
            project_id="p",
        )
        assert rj7["supported"] is True
        text = _flat(rj7["answer_is"])
        assert "ekki staðfest hönnunarvilla" in text
        assert "staðfestið hvort hlutmálið eða teiknuð lengd er rétt" in text
    finally:
        db.close()


def test_assistant_identity_numbers_match_the_contract(tmp_path):
    number = "77031-TC-902-20000-1-00-A41"
    db, run_id, _summary = _coverage_identity(
        tmp_path,
        "assistant-low",
        [_drawing_page("a.pdf", number), _drawing_page("b.pdf", number)]
        + [_plain_page(f"{i}.pdf") for i in range(3)],
    )
    try:
        contract = build_review_contract(db, run_id)
        limitation = contract["analysis_coverage"]["identity_coverage"]["limitation"]
        result = assistant.answer_question(
            contract, "Hvað gat kerfið ekki yfirfarið?", project_id="p"
        )
        assert result["intent"] == "coverage.limitations"
        assert limitation in _flat(result["answer_is"])
    finally:
        db.close()

    # A state-ok run with guard-rejected pages still carries the guard sentence
    # in the machine-readable limitation list even though the short answer does
    # not repeat it.
    db_ok, _cfg, guard_run = _guard_run(tmp_path / "assistant-guard", clean_pages=4)
    try:
        guard_contract = build_review_contract(db_ok, guard_run)
        sentence = next(
            text for text in guard_contract["analysis_coverage"]["limitations"]
            if "var lesið númer ekki notað" in text
        )
        result = assistant.answer_question(
            guard_contract, "Hvað gat kerfið ekki yfirfarið?", project_id="p"
        )
        assert sentence in result["data_layer"]["technical_limitations"]
    finally:
        db_ok.close()


# ---------------------------------------------------------------------------
# Registered source-file lookup
# ---------------------------------------------------------------------------


def test_source_lookup_rejects_unsafe_forms_and_resolves_subfolders(tmp_path):
    from bim_engine.project_files import (
        STATUS_REJECTED,
        UnauthorizedPathError,
        UnregisteredFileError,
        relink_source,
        resolve_in_project,
        resolve_source,
    )

    db, _cfg, run_id, _mapping, src = _seed_file_run(tmp_path, "run-ev14b-files")
    try:
        assert resolve_source(db, run_id, "plan.pdf").ok
        (src / "sub").mkdir()
        (src / "plan.pdf").replace(src / "sub" / "plan.pdf")
        with db.conn:
            db.conn.execute(
                "UPDATE run_files SET rel_path = 'sub/plan.pdf' "
                "WHERE run_id = ? AND rel_path = 'plan.pdf'",
                (run_id,),
            )
        for form in ("sub/plan.pdf", "sub\\plan.pdf", "./sub/plan.pdf"):
            assert resolve_source(db, run_id, form).ok, form

        for bad in (
            str(src / "sub" / "plan.pdf"),
            "..\\plan.pdf",
            "C:\\Windows\\notepad.exe",
            "\\\\server\\share\\x.pdf",
            "sub/../plan.pdf",
            # EV-14F: a drive-relative component must not become "C:plan.pdf".
            "sub/C:plan.pdf",
        ):
            result = resolve_source(db, run_id, bad)
            assert result.status == STATUS_REJECTED, (bad, result.status)
        for unregistered in ("plan.pdf.", "plan.pdf ", "PLAN.PDF", "missing.pdf"):
            with pytest.raises(UnregisteredFileError):
                resolve_source(db, run_id, unregistered)

        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "plan.pdf").write_bytes((src / "sub" / "plan.pdf").read_bytes())
        assert relink_source(db, run_id, "sub/plan.pdf", outside / "plan.pdf").status == STATUS_REJECTED
        with pytest.raises(UnauthorizedPathError):
            resolve_in_project(src, "..\\outside.pdf")

        link = src / "link"
        try:
            os.symlink(outside, link, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:  # pragma: no cover - Windows privilege
            pytest.skip(f"directory symlinks unavailable: {exc}")
        with pytest.raises(UnauthorizedPathError):
            resolve_in_project(src, "link/plan.pdf")
    finally:
        db.close()


def test_source_lookup_refuses_a_junction_escape(tmp_path):
    """EV-14F: a directory junction must not resolve a file outside the root."""

    from bim_engine.project_files import (
        STATUS_REJECTED,
        UnauthorizedPathError,
        resolve_in_project,
        resolve_source,
    )

    db, _cfg, run_id, _mapping, src = _seed_file_run(
        tmp_path, "run-ev14f-junction"
    )
    try:
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "plan.pdf").write_bytes((src / "plan.pdf").read_bytes())
        link = src / "link"
        created = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(outside)],
            capture_output=True,
            text=True,
            errors="replace",
        )
        if created.returncode != 0:
            pytest.skip(
                "mklink /J unavailable: "
                + (created.stderr or created.stdout or "").strip()
            )
        try:
            with db.conn:
                db.conn.execute(
                    "UPDATE run_files SET rel_path = 'link/plan.pdf' "
                    "WHERE run_id = ? AND rel_path = 'plan.pdf'",
                    (run_id,),
                )
            # The registered bytes match the outside file, so only containment
            # can refuse this lookup.
            result = resolve_source(db, run_id, "link/plan.pdf")
            assert result.status == STATUS_REJECTED, result
            assert result.abs_path is None
            with pytest.raises(UnauthorizedPathError):
                resolve_in_project(src, "link/plan.pdf")
        finally:
            try:
                os.rmdir(link)  # removes the junction only, never its target
            except OSError:  # pragma: no cover - defensive cleanup
                pass
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Re-queue trigger (disposable bridge reproduction)
# ---------------------------------------------------------------------------

def _bridge(*args: str) -> dict:
    bridge = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"
    proc = subprocess.run(
        [sys.executable, str(bridge), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    line = (proc.stdout or "").strip().splitlines()
    assert line, proc.stderr[-500:]
    return json.loads(line[-1])


def test_opening_a_project_at_an_old_index_version_does_not_reindex(tmp_path):
    src = tmp_path / "src"
    data = tmp_path / "data"
    src.mkdir(parents=True)
    for i in range(3):
        drawing_pdf(src / f"a{i}.pdf", number=f"99001-XX-902-20200-1-10-A4{i}", deterministic=True)
    scanned = _bridge("scan", "--data-dir", str(data), "--source", str(src))
    assert scanned["ok"] is True
    run_id = scanned["data"]["run_id"]
    indexed = _bridge(
        "pipeline", "--data-dir", str(data), "--run-id", run_id, "--step", "index"
    )
    assert indexed["ok"] is True and indexed["data"]["indexed"] == 3

    db_path = data / "bim_review.sqlite3"
    import sqlite3

    con = sqlite3.connect(str(db_path))
    try:
        con.execute(
            "UPDATE index_states SET rule_version = '2.9.21' WHERE run_id = ?",
            (run_id,),
        )
        con.execute(
            "UPDATE index_run_meta SET rule_version = '2.9.21' WHERE run_id = ?",
            (run_id,),
        )
        con.commit()
        before = con.execute(
            "SELECT status, rule_version, COUNT(*) FROM index_states "
            "WHERE run_id = ? GROUP BY status, rule_version",
            (run_id,),
        ).fetchall()
    finally:
        con.close()
    assert before == [("indexed", "2.9.21", 3)]

    # What the desktop does when a project is opened / Results is shown.
    assert _bridge("review-contract", "--data-dir", str(data), "--run-id", run_id)["ok"] is True
    assert _bridge("run-status", "--data-dir", str(data), "--run-id", run_id)["ok"] is True
    con = sqlite3.connect(str(db_path))
    try:
        unchanged = con.execute(
            "SELECT status, rule_version, COUNT(*) FROM index_states "
            "WHERE run_id = ? GROUP BY status, rule_version",
            (run_id,),
        ).fetchall()
    finally:
        con.close()
    assert unchanged == before, "opening/reading the project re-indexed a page"

    # The explicit analysis path does re-queue the stale index version.
    reindexed = _bridge(
        "pipeline", "--data-dir", str(data), "--run-id", run_id, "--step", "index"
    )
    assert reindexed["ok"] is True and reindexed["data"]["indexed"] == 3
    con = sqlite3.connect(str(db_path))
    try:
        after = con.execute(
            "SELECT status, rule_version, COUNT(*) FROM index_states "
            "WHERE run_id = ? GROUP BY status, rule_version",
            (run_id,),
        ).fetchall()
    finally:
        con.close()
    assert after == [("indexed", INDEX_RULE_VERSION, 3)]


# ---------------------------------------------------------------------------
# Automatic recovery commands: engine-side behaviour (EV-14F item 8)
# ---------------------------------------------------------------------------


def _db_digest(db_path) -> dict[str, str]:
    import sqlite3

    con = sqlite3.connect(str(db_path))
    try:
        tables = [
            row[0]
            for row in con.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
            )
        ]
        return {
            table: hashlib.sha256(
                json.dumps(
                    [tuple(row) for row in con.execute(f'SELECT * FROM "{table}"')],
                    default=str,
                    sort_keys=True,
                ).encode("utf-8")
            ).hexdigest()
            for table in tables
        }
    finally:
        con.close()


def _set_run_status(db_path, run_id: str, status: str, *, started_at: str | None = None) -> None:
    import sqlite3

    con = sqlite3.connect(str(db_path))
    try:
        if started_at is None:
            con.execute("UPDATE runs SET status = ? WHERE run_id = ?", (status, run_id))
        else:
            con.execute(
                "UPDATE runs SET status = ?, started_at = ? WHERE run_id = ?",
                (status, started_at, run_id),
            )
        con.commit()
    finally:
        con.close()


def test_recovery_commands_do_not_touch_a_non_stale_run(tmp_path):
    """EV-14F item 8: run-recover and visual-recover change no non-stale run.

    The desktop calls both commands automatically when a project is opened.
    This reproduces them through the bridge on a disposable database and
    compares every table before/after. A genuinely stale running run is also
    reconciled, so the "unchanged" rows are not vacuous.
    """

    from bim_engine.run_liveness import RunLease, lease_path

    src = tmp_path / "src"
    src.mkdir()
    drawing_pdf(
        src / "a.pdf",
        number="99001-XX-902-20200-1-10-A41",
        deterministic=True,
    )
    data = tmp_path / "data"
    scanned = _bridge("scan", "--data-dir", str(data), "--source", str(src))
    assert scanned["ok"] is True
    run_id = scanned["data"]["run_id"]
    db_path = data / "bim_review.sqlite3"
    observed: dict[str, bool] = {}

    for state in ("paused", "stopped", "completed", "failed"):
        _set_run_status(db_path, run_id, state)
        before = _db_digest(db_path)
        run_recover = _bridge(
            "run-recover", "--data-dir", str(data), "--run-id", run_id,
            "--outcome", "probe",
        )
        visual_recover = _bridge(
            "visual-recover", "--data-dir", str(data), "--run-id", run_id
        )
        after = _db_digest(db_path)
        assert run_recover["ok"] is True, run_recover
        assert visual_recover["ok"] is True, visual_recover
        observed[state] = before == after
        assert before == after, state

    # A running run whose worker lease is live must also be untouched.
    _set_run_status(db_path, run_id, "running")
    with RunLease(str(data), run_id, step="probe"):
        before = _db_digest(db_path)
        run_recover = _bridge(
            "run-recover", "--data-dir", str(data), "--run-id", run_id,
            "--outcome", "probe",
        )
        visual_recover = _bridge(
            "visual-recover", "--data-dir", str(data), "--run-id", run_id
        )
        after = _db_digest(db_path)
    assert run_recover["ok"] is True, run_recover
    assert run_recover["data"]["changed"] is False
    assert visual_recover["ok"] is True, visual_recover
    observed["running_live_lease"] = before == after
    assert before == after
    assert all(observed.values()), observed

    # Non-vacuity: a genuinely abandoned running run IS reconciled.
    lease_path(data, run_id).unlink(missing_ok=True)
    _set_run_status(
        db_path, run_id, "running", started_at="2020-01-01T00:00:00+00:00"
    )
    stale = _bridge(
        "run-recover", "--data-dir", str(data), "--run-id", run_id,
        "--outcome", "probe",
    )
    assert stale["ok"] is True, stale
    assert stale["data"]["changed"] is True
    assert stale["data"]["status"] == "interrupted"
