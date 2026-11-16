"""EV-15B-2-0: the interface language reaches the contract, the assistant and the PDF report
options (engine and bridge). Text conversion of those surfaces follows in later slices; this
proves the language is carried, validated and defaults to Icelandic."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine import messages as m
from bim_engine.report_pdf import ReportOptions
from bim_engine.review_assistant import answer_question
from bim_engine.review_contract import build_review_contract
from tests.test_core3b_cross_revision import _detect, _run

BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "bridge" / "bim_bridge.py"


def _bridge(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), *args], capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=300,
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, proc.stderr[-600:]
    return json.loads(lines[-1])


@pytest.fixture()
def analysed(tmp_path):
    db, cfg, run_id, _ = _run(tmp_path, a={"size": 500}, b={"issue": "B", "size": 550})
    _detect(db, cfg, run_id)
    data_dir = str(Path(db.db_path).parent)
    return db, run_id, data_dir


def test_normalize_locale_accepts_only_the_two_languages():
    assert [m.normalize_locale(v) for v in ("is", "en", " EN ", "", None, "de", "isl")] == [
        "is", "en", "en", "is", "is", "is", "is"]


def test_contract_carries_the_locale_and_defaults_to_icelandic(analysed):
    db, run_id, _ = analysed
    assert build_review_contract(db, run_id)["locale"] == "is"
    assert build_review_contract(db, run_id, locale="en")["locale"] == "en"
    assert build_review_contract(db, run_id, locale="xx")["locale"] == "is"


def test_assistant_answer_carries_the_locale(analysed):
    db, run_id, _ = analysed
    contract = build_review_contract(db, run_id, locale="en")
    assert answer_question(contract, "Hvað fannst í yfirferðinni?", locale="en")["locale"] == "en"
    assert answer_question(contract, "Hvað fannst í yfirferðinni?")["locale"] == "is"


def test_report_options_carry_a_validated_locale():
    assert ReportOptions().to_dict()["locale"] == "is"
    assert ReportOptions(locale="en").to_dict()["locale"] == "en"
    assert ReportOptions(locale="fr").to_dict()["locale"] == "is"


def test_bridge_passes_the_locale_to_the_contract_and_the_assistant(analysed):
    _db, run_id, data_dir = analysed
    base = ["--data-dir", data_dir, "--run-id", run_id]
    assert _bridge("review-contract", *base)["data"]["locale"] == "is"
    assert _bridge("review-contract", *base, "--locale", "en")["data"]["locale"] == "en"
    answer = _bridge("review-assistant", *base, "--question", "Hvað fannst í yfirferðinni?",
                     "--locale", "en")
    assert answer["data"]["locale"] == "en"


def test_bridge_rejects_an_unknown_locale(analysed):
    _db, run_id, data_dir = analysed
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), "review-contract", "--data-dir", data_dir,
         "--run-id", run_id, "--locale", "de"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    assert proc.returncode != 0


def test_bridge_project_metadata_carries_the_locale(tmp_path):
    from tests._ev15b2_cases import _make_sheet

    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(
        src / "a.pdf",
        project="PROJECT_A",
        number="77031",
        discipline="Burddarvirki",
        drawing_number="77031-TC-902-20000-1-10-A41",
    )
    english = _bridge("project-metadata", "--source", str(src), "--limit", "2",
                      "--locale", "en")["data"]
    assert english["locale"] == "en"
    assert any(field["label_en"] == "Project name" for field in english["fields"])
    assert english["ocr"]["note_en"] == "Local OCR was not requested."
    default = _bridge("project-metadata", "--source", str(src), "--limit", "2")["data"]
    assert default["locale"] == "is"
    assert any(field["label_is"] == "Heiti verkefnis" for field in default["fields"])

    proc = subprocess.run(
        [sys.executable, str(BRIDGE), "project-metadata", "--source", str(src),
         "--locale", "de"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    assert proc.returncode != 0
