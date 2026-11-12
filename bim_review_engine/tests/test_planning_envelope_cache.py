"""Bounded per-plan envelope projection must not change the planner result."""

from __future__ import annotations

from bim_engine.drawing_model import CollectionModel, build_collection_model
from bim_engine.orchestrator import plan_follow_ups_v3
from bim_engine.specialist_planning import plan_specialist_work, propose_follow_up
from tests._v2_phase9_qualification import build_qualification_collection


def test_planner_projects_envelopes_a_bounded_number_of_times(tmp_path, monkeypatch):
    collection_fixture = build_qualification_collection(tmp_path)
    try:
        collection = build_collection_model(
            collection_fixture.db, collection_fixture.run_id
        )
        original = CollectionModel.envelope_list
        calls = {"count": 0}

        def counted(self):
            calls["count"] += 1
            return original(self)

        monkeypatch.setattr(CollectionModel, "envelope_list", counted)
        first = plan_specialist_work(
            collection_fixture.db, collection_fixture.run_id, collection=collection
        )
        # One projection for the per-plan cache and one for the canonical
        # evidence index. Without the cache this grows with every question.
        assert calls["count"] <= 3
        monkeypatch.setattr(CollectionModel, "envelope_list", original)
        second = plan_specialist_work(
            collection_fixture.db, collection_fixture.run_id, collection=collection
        )
        assert first.fingerprint() == second.fingerprint()
    finally:
        collection_fixture.db.close()


def test_cached_and_uncached_follow_up_are_identical(tmp_path):
    collection_fixture = build_qualification_collection(tmp_path)
    try:
        collection = build_collection_model(
            collection_fixture.db, collection_fixture.run_id
        )
        plan = plan_specialist_work(
            collection_fixture.db,
            collection_fixture.run_id,
            collection=collection,
        )
        question = plan.questions[0]
        uncached = propose_follow_up(
            collection_fixture.db, collection, question
        )
        by_page = {
            drawing.page_uid: tuple(
                envelope
                for envelope in collection.envelope_list()
                if envelope.page_uid == drawing.page_uid
            )
            for drawing in collection.drawings
        }
        cached = propose_follow_up(
            collection_fixture.db,
            collection,
            question,
            page_envelopes=by_page,
        )
        assert cached.to_dict() == uncached.to_dict()
    finally:
        collection_fixture.db.close()


def test_orchestrator_follow_up_projects_envelopes_once(tmp_path, monkeypatch):
    """The V3 follow-up planner must not rebuild the collection per question."""
    collection_fixture = build_qualification_collection(tmp_path)
    try:
        collection = build_collection_model(
            collection_fixture.db, collection_fixture.run_id
        )
        plan = plan_specialist_work(
            collection_fixture.db,
            collection_fixture.run_id,
            collection=collection,
        )
        assert plan.questions, "fixture must expose at least one open question"
        original = CollectionModel.envelope_list
        calls = {"count": 0}

        def counted(self):
            calls["count"] += 1
            return original(self)

        monkeypatch.setattr(CollectionModel, "envelope_list", counted)
        plan_follow_ups_v3(
            collection_fixture.db, collection, plan.questions
        )
        assert calls["count"] == 1
    finally:
        collection_fixture.db.close()
