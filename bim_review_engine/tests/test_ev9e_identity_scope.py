"""EV-9E: project/discipline scoping of R-E1 and R-H1.

All tests use the production seed -> index -> detect path. They prove that a
family folder holding more than one printed project does not create duplicate-
sheet or convention findings across those projects, while a real duplicate or
convention break inside one project is still reported.
"""

from __future__ import annotations

import json

from bim_engine.detection import DetectionController
from bim_engine.findings_store import FindingsStore
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from tests._seed import seed_run, title_block_spans


def _page(rel_path, number, project, disc="ARK"):
    return {
        "rel_path": rel_path,
        "spans": title_block_spans(number, project=project, disc=disc),
    }


def _prepare(cfg, db, pages, run_id="run-ev9e"):
    run_id, _mapping = seed_run(db, pages, run_id=run_id, source_root="C:/ev9e")
    IndexingController(db, cfg).index_run(run_id)
    return run_id


def _findings(db, run_id, rule_id):
    return [
        f
        for f in FindingsStore(db).list_findings(run_id)
        if f["rule_id"] == rule_id
    ]


def test_re1_same_number_in_two_projects_is_not_a_duplicate(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _prepare(
            cfg,
            db,
            [
                _page("p1.pdf", "A-101", "P1"),
                _page("p2.pdf", "A-101", "P2"),
            ],
        )
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-E1"])
        assert _findings(db, run_id, "R-E1") == []


def test_re1_duplicate_inside_one_project_is_still_reported(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _prepare(
            cfg,
            db,
            [
                _page("p1a.pdf", "A-101", "P1"),
                _page("p1b.pdf", "A-101", "P1"),
                _page("p2a.pdf", "A-101", "P2"),
            ],
        )
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-E1"])
        findings = _findings(db, run_id, "R-E1")
        assert len(findings) == 1
        comparison = json.loads(findings[0]["comparison_json"] or "{}")
        assert comparison.get("project_scope") == "P1"
        assert len(comparison.get("pages") or []) == 2


def test_rh1_convention_is_scoped_by_project(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _prepare(
            cfg,
            db,
            [
                _page("a1.pdf", "A-101", "P1"),
                _page("a2.pdf", "A-102", "P1"),
                _page("b1.pdf", "B-01", "P2"),
                _page("b2.pdf", "B-02", "P2"),
            ],
        )
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-H1"])
        # A single global convention would have to choose between the A and B
        # prefixes; each project is internally uniform, so neither is a break.
        assert _findings(db, run_id, "R-H1") == []


def test_rh1_convention_is_scoped_by_discipline_inside_one_project(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _prepare(
            cfg,
            db,
            [
                _page("ark1.pdf", "A-101", "P1", disc="ARK"),
                _page("ark2.pdf", "A-102", "P1", disc="ARK"),
                _page("ark3.pdf", "A-103", "P1", disc="ARK"),
                _page("ark4.pdf", "A-104", "P1", disc="ARK"),
                _page("str1.pdf", "S-01", "P1", disc="STR"),
                _page("str2.pdf", "S-02", "P1", disc="STR"),
            ],
        )
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-H1"])
        # Four A pages would make A a two-thirds prefix convention globally and
        # wrongly flag the two S pages; each discipline is internally uniform.
        assert _findings(db, run_id, "R-H1") == []


def test_rh1_break_inside_one_project_is_still_reported(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _prepare(
            cfg,
            db,
            [
                _page("a1.pdf", "A-101", "P1"),
                _page("a2.pdf", "A-102", "P1"),
                _page("a3.pdf", "A-103-X", "P1"),
                _page("b1.pdf", "B-01", "P2"),
                _page("b2.pdf", "B-02", "P2"),
            ],
        )
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-H1"])
        findings = _findings(db, run_id, "R-H1")
        assert len(findings) == 1
        comparison = json.loads(findings[0]["comparison_json"] or "{}")
        assert comparison.get("identity_scope") == "project:P1"
        assert comparison.get("full_identifier") == "A-103-X"


# --- EV-9E-R1: a page with no project/discipline reading is a wildcard -------


def _no_project(rel_path, number, disc="ARK"):
    spans = title_block_spans(number, project="PX", disc=disc)
    spans = [s for s in spans if s["text"] not in ("Verkefni:", "PX")]
    return {"rel_path": rel_path, "spans": spans}


def test_re1_page_without_project_still_joins_the_duplicate(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _prepare(
            cfg,
            db,
            [
                _page("p1.pdf", "A-101", "P1"),
                _page("p2.pdf", "A-101", "P2"),
                _no_project("u.pdf", "A-101"),
            ],
        )
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-E1"])
        findings = _findings(db, run_id, "R-E1")
        # The unread page may belong to either project, so it is compared with
        # each; neither project's finding is lost and each says it was unread.
        assert len(findings) == 2
        for finding in findings:
            comparison = json.loads(finding["comparison_json"] or "{}")
            assert comparison.get("unknown_project_pages") == 1
            assert len(comparison.get("pages") or []) == 2


def test_re1_two_projects_without_a_third_page_stay_clean(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _prepare(
            cfg,
            db,
            [_page("p1.pdf", "A-101", "P1"), _page("p2.pdf", "A-101", "P2")],
        )
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-E1"])
        assert _findings(db, run_id, "R-E1") == []


def test_rh1_pages_without_project_are_still_judged_among_themselves(make_config):
    # EV-9E-R1 census: judging unread pages against the known projects'
    # conventions added false inquiries on real sets where the unread pages are
    # a coherent set of their own, so R-H1 keeps them as one group.
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _prepare(
            cfg,
            db,
            [
                _page("a1.pdf", "A-101", "P1"),
                _page("a2.pdf", "A-102", "P1"),
                _page("b1.pdf", "B-01", "P2"),
                _page("b2.pdf", "B-02", "P2"),
                _no_project("u1.pdf", "C-01"),
                _no_project("u2.pdf", "C-02"),
                _no_project("u3.pdf", "C-03-9-9"),
            ],
        )
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-H1"])
        findings = _findings(db, run_id, "R-H1")
        assert len(findings) == 1
        comparison = json.loads(findings[0]["comparison_json"] or "{}")
        assert comparison.get("full_identifier") == "C-03-9-9"
