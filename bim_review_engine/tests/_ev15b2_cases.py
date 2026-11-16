"""Deterministic branch cases for EV-15B-2 (coverage, contract, evidence, metadata).

Each case calls the real producer and returns the Icelandic texts it emits. The
golden captured BEFORE the conversion proves that the default locale reproduces
them byte for byte. No real drawing, no installed database and no network is
used: every input is synthetic and deterministic.
"""
from __future__ import annotations

import json
import tempfile
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

NUMBER = "77031-TC-902-20000-1-00-A41"
REJECTED_NUMBER = "77031-TC-902-20000-1-00-A42"


def _tmp() -> Path:
    return Path(tempfile.mkdtemp(prefix="ev15b2-"))


# -- analysis coverage -------------------------------------------------------
def _coverage_db(prefix: str):
    from bim_engine.config import Config
    from bim_engine.storage import Database

    root = _tmp()
    cfg = Config(
        data_dir=root / "data",
        source_root="C:/ev15b2",
        min_native_text_chars=20,
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    return db, cfg, prefix


def _drawing(rel_path, number=None):
    from tests._seed import title_block_spans

    return {"rel_path": rel_path, "spans": title_block_spans(number or NUMBER)}


def _plain(rel_path):
    return {"rel_path": rel_path, "spans": []}


def _seeded_identity_db(prefix: str, pages):
    from bim_engine.indexing import IndexingController
    from tests._seed import seed_run

    db, cfg, _ = _coverage_db(prefix)
    run_id, _mapping = seed_run(db, pages, run_id=prefix, source_root="C:/ev15b2")
    IndexingController(db, cfg).index_run(run_id)
    return db, run_id


@contextmanager
def _patched(module, name, value):
    original = getattr(module, name)
    setattr(module, name, value)
    try:
        yield
    finally:
        setattr(module, name, original)


@contextmanager
def _coverage_payloads():
    import bim_engine.dimension_chain as dimension_chain
    import bim_engine.dimension_chain_member as chain_member
    import bim_engine.foundation_pads as foundation_pads
    import bim_engine.level_consistency as level_consistency
    import bim_engine.opening_property_consistency as opening_property
    import bim_engine.opening_schedule as opening_schedule

    payloads = (
        (
            dimension_chain,
            "summarise_for_coverage",
            {
                "qualified_chains": 2,
                "arithmetic_disagreements": 1,
                "refused_candidates": {"a": 1},
            },
        ),
        (
            foundation_pads,
            "summarise_for_coverage",
            {
                "completed_checks": 2,
                "inconsistent": 1,
                "refused_candidates": {"a": 1},
            },
        ),
        (
            opening_schedule,
            "summarise_for_coverage",
            {"completed_checks": 2, "inconsistent": 1, "excluded_pages": 3},
        ),
        (
            opening_property,
            "summarise_for_coverage",
            {
                "completed_checks": 2,
                "distinct_claims": 3,
                "consistent": 1,
                "inconsistent": 1,
                "incompatible_basis_pairs": 1,
                "incompatible_basis_claims": 2,
                "refused_counts": {"a": 1},
            },
        ),
        (
            level_consistency,
            "summarise_for_coverage",
            {
                "completed_checks": 2,
                "consistent": 1,
                "inconsistent": 1,
                "refused_counts": {"a": 1},
            },
        ),
        (
            chain_member,
            "summarise_for_coverage",
            {
                "qualified_chains": 1,
                "advisory_inquiries": 1,
                "members_skipped_by_gate": 1,
                "members_without_usable_ends": 1,
                "members_lost_millimetre_qualification": 1,
                "gated_out": 1,
            },
        ),
    )
    with _patched(
        dimension_chain,
        "summarise_for_coverage",
        lambda db, run_id: payloads[0][2],
    ), _patched(
        foundation_pads, "summarise_for_coverage", lambda db, run_id: payloads[1][2]
    ), _patched(
        opening_schedule, "summarise_for_coverage", lambda db, run_id: payloads[2][2]
    ), _patched(
        opening_property, "summarise_for_coverage", lambda db, run_id: payloads[3][2]
    ), _patched(
        level_consistency, "summarise_for_coverage", lambda db, run_id: payloads[4][2]
    ), _patched(
        chain_member, "summarise_for_coverage", lambda db, run_id: payloads[5][2]
    ):
        yield


def _coverage_texts(db, run_id, **kwargs) -> dict[str, str]:
    from bim_engine.analysis_coverage import build_coverage_summary

    summary = build_coverage_summary(db, run_id, task_complete=True, **kwargs)
    return {
        "limitations": "\n".join(summary.limitations),
        "identity_limitation": str(
            summary.identity_coverage.get("limitation") or ""
        ),
    }


def _coverage_quantitative() -> dict[str, str]:
    db, _cfg, _prefix = _coverage_db("ev15b2-quant")
    with _coverage_payloads():
        return _coverage_texts(db, "ev15b2-quant")


def _coverage_identity_low() -> dict[str, str]:
    db, run_id = _seeded_identity_db(
        "ev15b2-low",
        [_drawing("a.pdf")] + [_plain(f"{c}.pdf") for c in "bcdef"],
    )
    return _coverage_texts(db, run_id)


def _coverage_identity_low_with_guard() -> dict[str, str]:
    import bim_engine.identity_guard as identity_guard

    db, run_id = _seeded_identity_db(
        "ev15b2-lowguard",
        [_drawing("a.pdf", REJECTED_NUMBER), _drawing("b.pdf", REJECTED_NUMBER)]
        + [_plain(f"{c}.pdf") for c in "cdef"],
    )
    with _patched(
        identity_guard,
        "guard_reason",
        lambda row: "per_file_constant"
        if str(row["full_identifier"] or "") == REJECTED_NUMBER
        else None,
    ):
        return _coverage_texts(db, run_id)


def _coverage_identity_guard_only() -> dict[str, str]:
    import bim_engine.identity_guard as identity_guard

    db, run_id = _seeded_identity_db(
        "ev15b2-guard",
        [
            _drawing("a.pdf", NUMBER),
            _drawing("b.pdf", NUMBER),
            _drawing("c.pdf", NUMBER),
            _drawing("d.pdf", NUMBER),
            _drawing("e.pdf", REJECTED_NUMBER),
            _drawing("f.pdf", REJECTED_NUMBER),
        ],
    )
    with _patched(
        identity_guard,
        "guard_reason",
        lambda row: "per_file_constant"
        if str(row["full_identifier"] or "") == REJECTED_NUMBER
        else None,
    ):
        return _coverage_texts(db, run_id)


# -- review contract --------------------------------------------------------
def _contract_case(mode: str, locale: str = "is") -> dict[str, str]:
    from tests._core3b_revision_fixture import build_revision_column_pdf
    from tests._pdf_fixture import run_pdf_run
    from tests.test_core3b_cross_revision import _detect

    root = _tmp()
    db, cfg, run_id, _mapping = run_pdf_run(
        root,
        {
            "a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "b.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
        },
    )
    _detect(db, cfg, run_id)
    src = root / "src"
    if mode == "stale":
        (src / "a.pdf").write_bytes((src / "a.pdf").read_bytes() + b"\n%")
    elif mode == "missing":
        (src / "a.pdf").unlink()
    elif mode == "unreadable":
        (src / "a.pdf").unlink()
        (src / "a.pdf").mkdir()
    elif mode == "unavailable":
        db.conn.execute(
            "UPDATE runs SET source_root = ? WHERE run_id = ?",
            (str(root / "no-such-src"), run_id),
        )
    elif mode == "missing_hash":
        db.conn.execute(
            "UPDATE run_files SET sha256 = NULL WHERE rel_path = 'a.pdf'"
        )

    from bim_engine.review_contract import build_review_contract

    contract = build_review_contract(db, run_id, locale=locale)
    return {
        "notes": "\n".join(contract["notes"]),
        "analysis_limitations": "\n".join(
            contract["analysis_coverage"]["limitations"]
        ),
        "identity_limitation": str(
            contract["analysis_coverage"]["identity_coverage"].get("limitation")
            or ""
        ),
    }


# -- drawing evidence -------------------------------------------------------
def _evidence_entry(resolution_status: str, finding_class=None, resolved=False):
    from bim_engine.drawing_evidence import _resolve_entry

    index = {}
    page_uid = "p1"
    if resolved:
        index = {
            page_uid: {
                "rel_path": "target.pdf",
                "sha256": "abc",
                "size_bytes": 10,
                "page_index": 0,
            }
        }
    entry = _resolve_entry(
        reference_identifier="77031-TC-902-20000-1-00-A41",
        page_uid=page_uid,
        rel_path="target.pdf",
        resolution_status=resolution_status,
        finding_class=finding_class,
        index=index,
        identities=None,
    )
    return {
        "status": entry["resolution_status"],
        "label": entry["resolution_label_is"],
        "note": entry["evidence_note_is"],
    }


def _evidence_case(kind: str) -> dict[str, str]:
    if kind == "resolved":
        return _evidence_entry("resolved_unique", resolved=True)
    if kind == "self":
        return _evidence_entry("resolved_self")
    if kind == "missing":
        return _evidence_entry("target_absent")
    if kind == "ambiguous":
        return _evidence_entry("ambiguous")
    if kind == "malformed":
        return _evidence_entry("ambiguous", finding_class="malformed")
    if kind == "foreign":
        return _evidence_entry("ambiguous", finding_class="foreign_typo")
    if kind == "unresolved":
        return _evidence_entry("")
    raise KeyError(kind)


# -- visual assessment labels ----------------------------------------------
def _visual_assessment_case() -> dict[str, str]:
    from bim_engine import visual_reporting

    mapping = getattr(visual_reporting, "_ASSESSMENT_IS")
    return {str(key): str(value) for key, value in mapping.items()}


# -- project metadata -------------------------------------------------------
def _make_sheet(path: Path, *, project: str, number: str, discipline: str,
                drawing_number: str) -> None:
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=600, height=900)
    y = 60.0
    for label, value in (
        ("Verkefni:", project),
        ("Verknúmer:", number),
        ("Fagsvið/AD:", discipline),
        ("Nr. teikningar:", drawing_number),
    ):
        page.insert_text((40, y), label, fontsize=12)
        page.insert_text((40, y + 26), value, fontsize=12)
        y += 90.0
    doc.save(str(path))
    doc.close()


def _metadata_draft(conflict: bool) -> dict[str, str]:
    from bim_engine.project_metadata import build_project_draft

    src = _tmp() / "src"
    src.mkdir()
    _make_sheet(
        src / "77031-TC-902-20000-1-10-A41.pdf",
        project="PROJECT_A",
        number="77031",
        discipline="Burddarvirki",
        drawing_number="77031-TC-902-20000-1-10-A41",
    )
    _make_sheet(
        src / "77031-TC-902-20000-1-10-A42.pdf",
        project="PROJECT_B" if conflict else "PROJECT_A",
        number="77031",
        discipline="Burddarvirki",
        drawing_number="77031-TC-902-20000-1-10-A42",
    )
    draft = build_project_draft(src, limit=8)
    payload = draft.to_dict()
    return {
        "labels": "\n".join(field["label_is"] for field in payload["fields"]),
        "warnings": "\n".join(payload["warnings"]),
        "ocr_note": str(payload["ocr"].get("note_is") or ""),
    }


def _ocr_note_case(kind: str) -> dict[str, str]:
    import bim_engine.project_metadata as pm

    class FakeSession:
        available = True
        reason = "no_model"
        pages_attempted = 1
        pages_completed = 2
        pages_with_fields = 1
        filled: list = []

        def summary(self):
            return {"requested": True, "available": self.available}

        def close(self):
            return None

    fields = []
    if kind == "not_requested":
        session = None
    else:
        session = FakeSession()
        if kind == "unavailable":
            session.available = False
        elif kind == "not_needed":
            session.pages_attempted = 0
        elif kind == "no_values":
            session.pages_with_fields = 0
        elif kind == "only_number":
            session.pages_with_fields = 1
        elif kind == "filled":
            fields = [
                pm.DraftField(
                    key="project",
                    label_is="Heiti verkefnis",
                    value="X",
                    confidence=0.8,
                    sources=[],
                    conflicts=[],
                    complete=True,
                    source_kind="ocr",
                )
            ]
    payload = pm._ocr_summary_for_draft(session, fields)
    return {"note": str(payload.get("note_is") or "")}


def _ocr_warning_cases() -> dict[str, str]:
    """The two warning branches of ``build_project_draft`` (OCR unavailable / no values)."""
    import bim_engine.project_metadata as pm

    src = _tmp() / "src"
    src.mkdir()
    _make_sheet(
        src / "77031-TC-902-20000-1-10-A41.pdf",
        project="PROJECT_A",
        number="77031",
        discipline="Burddarvirki",
        drawing_number="77031-TC-902-20000-1-10-A41",
    )

    unavailable = pm._OcrSession(requested=True, available=False, reason="no_model")
    with _patched(pm, "_open_ocr_session", lambda model_dir=None: unavailable):
        draft_unavailable = pm.build_project_draft(src, ocr=True)

    empty = pm._OcrSession(requested=True, available=True)
    empty.pages_attempted = 1
    with _patched(pm, "_open_ocr_session", lambda model_dir=None: empty), _patched(
        pm,
        "_extract_page_titleblock",
        lambda *args, **kwargs: SimpleNamespace(
            fields={}, drawing_number=None, ocr_meta={}
        ),
    ):
        draft_empty = pm.build_project_draft(src, ocr=True)

    return {
        "unavailable": "\n".join(draft_unavailable.warnings),
        "no_values": "\n".join(draft_empty.warnings),
    }


CASES = {
    "coverage_quantitative": _coverage_quantitative,
    "coverage_identity_low": _coverage_identity_low,
    "coverage_identity_low_with_guard": _coverage_identity_low_with_guard,
    "coverage_identity_guard_only": _coverage_identity_guard_only,
    "contract_normal": lambda: _contract_case("normal"),
    "contract_stale": lambda: _contract_case("stale"),
    "contract_missing": lambda: _contract_case("missing"),
    "contract_unreadable": lambda: _contract_case("unreadable"),
    "contract_unavailable": lambda: _contract_case("unavailable"),
    "contract_missing_hash": lambda: _contract_case("missing_hash"),
    "evidence_resolved": lambda: _evidence_case("resolved"),
    "evidence_self": lambda: _evidence_case("self"),
    "evidence_missing": lambda: _evidence_case("missing"),
    "evidence_ambiguous": lambda: _evidence_case("ambiguous"),
    "evidence_malformed": lambda: _evidence_case("malformed"),
    "evidence_foreign": lambda: _evidence_case("foreign"),
    "evidence_unresolved": lambda: _evidence_case("unresolved"),
    "visual_assessment": _visual_assessment_case,
    "metadata_clean": lambda: _metadata_draft(False),
    "metadata_conflict": lambda: _metadata_draft(True),
    "ocr_note_not_requested": lambda: _ocr_note_case("not_requested"),
    "ocr_note_unavailable": lambda: _ocr_note_case("unavailable"),
    "ocr_note_not_needed": lambda: _ocr_note_case("not_needed"),
    "ocr_note_no_values": lambda: _ocr_note_case("no_values"),
    "ocr_note_only_number": lambda: _ocr_note_case("only_number"),
    "ocr_note_filled": lambda: _ocr_note_case("filled"),
    "ocr_warnings": _ocr_warning_cases,
}

NAMES = list(CASES)


def run_case(name: str) -> dict[str, str]:
    return dict(CASES[name]())
