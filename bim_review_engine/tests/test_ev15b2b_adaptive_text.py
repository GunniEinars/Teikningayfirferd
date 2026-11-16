"""EV-15B-2b: adaptive-control coverage sentences in English, and one term fix.

The golden was captured from the un-converted producer in
``tests/_ev15b2b_cases.py``; every Icelandic string must stay byte-identical while
``locale="en"`` renders the same coverage claims in English. Synthetic data only.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine import messages as m
from bim_engine.adaptive_analysis import (
    PLAN_STATE_PLANNED,
    _plan_limitations,
    plan_limitations_for_contract,
)
from bim_engine.messages import cat_adaptive as ADM
from bim_engine.messages import cat_coverage as CVM
from bim_engine.messages import glossary as GLM
from tests._ev15b2b_cases import NAMES, _profile, run_case
from tests._msg_golden import ICELANDIC_ONLY, assert_matches_golden

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = "ev15b2b_text_is.json"


@pytest.mark.parametrize("name", NAMES)
def test_icelandic_matches_the_pre_conversion_golden(name):
    assert_matches_golden(GOLDEN, name, run_case(name))


def _dummy_params(template: str) -> dict:
    import string

    return {
        field: "X"
        for _lit, field, _spec, _conv in string.Formatter().parse(template)
        if field
    }


def test_adaptive_templates_render_english_without_icelandic_letters():
    for key in m.registry_keys():
        if not key.startswith("ad."):
            continue
        pair = m.template_pair(key)
        assert pair is not None, key
        rendered = m.Msg(key, _dummy_params(pair[1])).render("en")
        assert rendered.strip() and not ICELANDIC_ONLY.search(rendered), key


def test_plan_limitation_english_keeps_every_caveat():
    english = {
        "raster": ADM.PLAN_RASTER(n=2).render("en"),
        "unassociated": ADM.PLAN_UNASSOCIATED(n=1).render("en"),
        "discipline": ADM.PLAN_UNKNOWN_DISCIPLINE(n=1).render("en"),
        "unsupported": ADM.PLAN_UNSUPPORTED().render("en"),
        "summary": ADM.SUMMARY_PLAN(
            pages=1,
            native=1,
            documentary=0,
            raster=0,
            mixed=0,
            unsupported=2,
        ).render("en"),
        "duplicate": ADM.SUMMARY_DUPLICATE(
            corroborated=2, conflicting=1, pages=2
        ).render("en"),
        "fail_plan": ADM.FAIL_PLAN(name="RuntimeError").render("en"),
        "fail_outcome": ADM.FAIL_OUTCOME(name="RuntimeError").render("en"),
    }
    for name, text in english.items():
        assert text.strip() and not ICELANDIC_ONLY.search(text), name
    assert "not supported in this version" in english["unsupported"]
    assert "not as acceptance" in english["summary"]
    assert "not asserted" in english["fail_plan"]
    assert "not asserted" in english["fail_outcome"]
    assert "could not be carried out" in english["unassociated"]


def test_plan_limitation_text_is_registered_for_persistence():
    lines = _plan_limitations(
        [
            _profile(strategy="raster_ocr"),
            _profile(annotation_supported=2, annotation_associated=1),
            _profile(discipline=None),
            _profile(reference_count=1, marker_count=1),
        ]
    )
    assert len(lines) == 4
    pending = dict(m.core.take_pending())
    for line in lines:
        doc = pending.get(m.text_sha256(line))
        assert doc is not None, line[:60]
        message = m.from_json(json.loads(doc))
        assert message.render("is") == line
        english = message.render("en")
        assert english and not ICELANDIC_ONLY.search(english), line[:60]


def test_contract_plan_english_renders_a_stored_limitation():
    line = ADM.PLAN_UNKNOWN_DISCIPLINE(n=1).icelandic()
    plan = {
        "selection": {
            "pages_total": 1,
            "strategies": {"native_geometry": 1},
            "unsupported_checks": ["R-C1", "R-G1"],
        },
        "limitations": [line],
    }
    english = plan_limitations_for_contract(plan, locale="en")
    assert any("no recognised discipline" in value for value in english), english
    assert not ICELANDIC_ONLY.search("\n".join(english)), english
    assert plan_limitations_for_contract(plan, locale="is")[-1] == line
    # An unknown locale is Icelandic.
    assert plan_limitations_for_contract(plan, locale="xx") == (
        plan_limitations_for_contract(plan, locale="is")
    )


def test_stored_limitation_without_a_message_is_not_guessed():
    plan = {
        "selection": {"pages_total": 1, "strategies": {"native_geometry": 1}},
        "limitations": ["one arbitrary stored sentence"],
    }
    english = plan_limitations_for_contract(plan, locale="en")
    assert english[-1] == "one arbitrary stored sentence"


def _analysed_plan(tmp_path):
    from bim_engine.adaptive_analysis import (
        build_adaptive_plan,
        record_adaptive_plan,
    )
    from tests._pdf_fixture import run_pdf_run
    from tests.test_duplicate_dimension import _sheet

    db, _cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "plan.pdf": lambda path: _sheet(
                path,
                number="EV15B2B-PLAN-02",
                values=("2000", "2100"),
                second_y=30.0,
            )
        },
    )
    plan = build_adaptive_plan(db, run_id, engine_version="test")
    assert plan.limitations, "the fixture must produce a stored plan limitation"
    record_adaptive_plan(db, plan, state=PLAN_STATE_PLANNED)
    return db, run_id


def test_contract_coverage_limitations_are_english(tmp_path):
    from bim_engine.review_contract import build_review_contract

    db, run_id = _analysed_plan(tmp_path)
    try:
        contract = build_review_contract(db, run_id, locale="en")
        limitations = contract["analysis_coverage"]["limitations"]
        joined = "\n".join(str(line) for line in limitations)
        assert "Adaptive control:" in joined, limitations
        assert "no recognised discipline" in joined, limitations
        assert not ICELANDIC_ONLY.search(joined), limitations
    finally:
        db.close()


def test_english_resolves_in_a_fresh_process_against_the_message_index(tmp_path):
    db, run_id = _analysed_plan(tmp_path)
    db_path = str(db.db_path)
    db.close()
    script = (
        "import sys, json; sys.path.insert(0, sys.argv[1]);"
        "from bim_engine.storage import Database;"
        "from bim_engine.review_contract import build_review_contract;"
        "db = Database(sys.argv[2]); db.init_schema();"
        "c = build_review_contract(db, sys.argv[3], locale='en');"
        "print(json.dumps(c['analysis_coverage']['limitations']))"
    )
    done = subprocess.run(
        [sys.executable, "-c", script, str(ROOT), db_path, run_id],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
    )
    assert done.returncode == 0, done.stderr[-800:]
    limitations = json.loads(done.stdout.strip().splitlines()[-1])
    joined = "\n".join(limitations)
    assert "no recognised discipline" in joined, limitations
    assert "Adaptive control:" in joined, limitations
    assert not ICELANDIC_ONLY.search(joined), limitations


def test_ev15b2_contract_fixtures_render_adaptive_lines_in_english():
    """The two EV-15B-2 contract fixtures carry a detected adaptive plan."""
    from tests._ev15b2_cases import _contract_case

    for mode in ("normal", "stale"):
        payload = _contract_case(mode, "en")
        joined = payload["analysis_limitations"]
        assert "Adaptive control:" in joined, (mode, joined)
        assert not ICELANDIC_ONLY.search(joined), (mode, joined)


def test_detection_run_contract_coverage_is_english(tmp_path):
    """The full production path (planning -> detection -> contract) renders English."""
    from bim_engine.detection import DetectionController
    from bim_engine.review_contract import build_review_contract
    from tests._pdf_fixture import run_pdf_run
    from tests.test_duplicate_dimension import _sheet

    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "run.pdf": lambda path: _sheet(
                path,
                number="EV15B2B-PLAN-03",
                values=("2000", "2100"),
                second_y=30.0,
            )
        },
    )
    try:
        DetectionController(db, cfg).detect(run_id)
        contract = build_review_contract(db, run_id, locale="en")
        limitations = contract["analysis_coverage"]["limitations"]
        joined = "\n".join(str(line) for line in limitations)
        assert "Adaptive control:" in joined, limitations
        assert "no recognised discipline" in joined, limitations
        assert not ICELANDIC_ONLY.search(joined), limitations
        # The stored projection itself is unchanged (a read-only mirror of the plan).
        assert contract["adaptive_analysis"]["available"] is True
    finally:
        db.close()


def test_detection_planning_failure_uses_the_catalogue_message(tmp_path, monkeypatch):
    from bim_engine.detection import DetectionController
    from tests._pdf_fixture import run_pdf_run
    from tests.test_duplicate_dimension import _sheet

    def _boom(*_args, **_kwargs):
        raise RuntimeError("planning failed")

    monkeypatch.setattr("bim_engine.detection.build_adaptive_plan", _boom)
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "fail.pdf": lambda path: _sheet(
                path, number="EV15B2B-FAIL-01", values=("2000", "2100"), second_y=30.0
            )
        },
    )
    try:
        outcome = DetectionController(db, cfg).detect(run_id)
        expected = ADM.FAIL_PLAN(name="RuntimeError").render("is")
        limitations = outcome.analysis_coverage["limitations"]
        assert expected in limitations, limitations
        english = m.known(expected).render("en")
        assert "could not interpret the evidence" in english
        assert not ICELANDIC_ONLY.search(english)
    finally:
        db.close()


def test_detection_outcome_failure_uses_the_catalogue_message(tmp_path, monkeypatch):
    from bim_engine.detection import DetectionController
    from tests._pdf_fixture import run_pdf_run
    from tests.test_duplicate_dimension import _sheet

    original = __import__(
        "bim_engine.detection", fromlist=["record_adaptive_plan"]
    ).record_adaptive_plan
    calls = {"n": 0}

    def _fail_on_outcome(db, plan, **kwargs):
        calls["n"] += 1
        if calls["n"] >= 2:
            raise RuntimeError("outcome failed")
        return original(db, plan, **kwargs)

    monkeypatch.setattr("bim_engine.detection.record_adaptive_plan", _fail_on_outcome)
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "fail2.pdf": lambda path: _sheet(
                path, number="EV15B2B-FAIL-02", values=("2000", "2100"), second_y=30.0
            )
        },
    )
    try:
        outcome = DetectionController(db, cfg).detect(run_id)
        expected = ADM.FAIL_OUTCOME(name="RuntimeError").render("is")
        limitations = outcome.analysis_coverage["limitations"]
        assert expected in limitations, limitations
        english = m.known(expected).render("en")
        assert "could not record its results" in english
        assert not ICELANDIC_ONLY.search(english)
    finally:
        db.close()


def test_segment_dimension_term_is_consistent_in_english():
    advisory_en = CVM.CHAIN_MEMBER_ADVISORY(n=2).render("en")
    assert "2 segment dimension(s) in a dimension chain" in advisory_en
    assert "partial dimension" not in advisory_en
    examined_en = CVM.CHAIN_MEMBER_EXAMINED(n=2).render("en")
    assert "a single segment dimension" in examined_en
    assert "partial dimension" not in examined_en
    advisory_is = CVM.CHAIN_MEMBER_ADVISORY(n=2).render("is")
    assert advisory_is.startswith("2 hlutmál í víddarkeðju")
    # The glossary entry fixes the same English term for later catalogue work.
    assert GLM.SEGMENT_DIMENSION().render("en") == "segment dimension"
    assert GLM.SEGMENT_DIMENSION().render("is") == "hlutmál"
