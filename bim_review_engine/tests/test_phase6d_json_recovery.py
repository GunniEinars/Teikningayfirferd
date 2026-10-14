"""Phase 6D review correction — recovery of a single object closed early.

The installed 0.5.9 live run failed two tasks with
``SchemaError: invalid JSON: JSONDecodeError: Extra data`` (tasks ``tile`` and
``region_discovery``). The stored raw responses were complete, useful readings
of a single object whose only defect was a **spurious extra top-level closing
brace** after a nested value, e.g.::

    {"sheet_summary": {..}},"markers": [..],"observations": [..],...}

``json.loads`` stops at the first ``}`` and reports ``Extra data``, so the whole
reading was discarded and the page was reported only partially covered.

These tests use the production parser/controller directly:

* :func:`extract_json_detailed` recovers the complete object (no observation is
  dropped);
* the recovery is *conservative*: two genuinely different documents, trailing
  prose, or a duplicate top-level key are refused, so an ambiguous or fabricated
  payload is never silently accepted;
* at controller level a recovered discovery response persists every observation
  and records a non-silent ``visual_json_recovered`` audit event.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.config import Config
from bim_engine.constants import VIS_PHASE_DISCOVERY
from bim_engine.indexing import IndexingController
from bim_engine.storage import Database
from bim_engine.vision import ScriptedVisionProvider, VisionConfig
from bim_engine.visual_controller import VisualController
from bim_engine.visual_schema import SchemaError, extract_json, extract_json_detailed
from tests._seed import title_block_spans
from tests._visualseed import seed_renderable_run

A41 = "99999-TC-902-20000-1-10-A41"


def _obs(text):
    return {
        "observation_type": "visible_text",
        "text_seen": text,
        "target_identifier": None,
        "image_x": 120,
        "image_y": 120,
        "evidence_text": f"verbatim label '{text}' printed on the sheet",
        "confidence": "high",
        "requires_further_inspection": False,
    }


# The exact malformation shape seen live: the object is closed after a nested
# value and its remaining top-level keys follow (an "Extra data" parse error).
def _malformed_after_sheet_summary():
    return (
        '{"sheet_summary":{"drawing_views":[],"readable_text_notes":[]}}'
        ',"markers":[]'
        f',"observations":[{json.dumps(_obs("A1"))},{json.dumps(_obs("A2"))}]'
        ',"potential_inconsistencies":[]'
        ',"regions_requiring_deeper_inspection":[]}'
    )


def _malformed_after_markers():
    return (
        '{"sheet_summary":{"drawing_views":[],"readable_text_notes":[]},"markers":[]}'
        f',"observations":[{json.dumps(_obs("B1"))},{json.dumps(_obs("B2"))}]'
        ',"potential_inconsistencies":[]'
        ',"regions_requiring_deeper_inspection":[]}'
    )


# -- parser-level -----------------------------------------------------------


@pytest.mark.parametrize("text", [_malformed_after_sheet_summary(), _malformed_after_markers()])
def test_recovers_object_closed_early(text):
    # The complete object is recovered without dropping any sibling key, and the
    # detailed parser reports that it repaired the payload.
    obj, method = extract_json_detailed(text)
    assert method == "recovered"
    assert set(obj) == {
        "sheet_summary", "markers", "observations",
        "potential_inconsistencies", "regions_requiring_deeper_inspection",
    }
    assert len(obj["observations"]) == 2
    # The plain parser delegates to the same conservative recovery.
    assert extract_json(text) == obj


def test_recovery_is_deterministic_and_content_preserving():
    obj, method = extract_json_detailed(_malformed_after_sheet_summary())
    assert method == "recovered"
    assert [o["text_seen"] for o in obj["observations"]] == ["A1", "A2"]


def test_two_distinct_documents_are_refused():
    # Never merge two genuinely different objects into one.
    with pytest.raises(SchemaError):
        extract_json('{"a": 1}{"b": 2}')
    with pytest.raises(SchemaError):
        extract_json('{"a": 1} trailing {"b": 2}')


def test_duplicate_top_level_key_is_refused():
    # A repeated key is ambiguous: the recovery must not choose one silently.
    with pytest.raises(SchemaError):
        extract_json('{"a": 1},"a": 2}')


def test_wellformed_and_fenced_paths_are_unchanged():
    assert extract_json('{"a": 1}') == {"a": 1}
    assert extract_json_detailed('{"a": 1}')[1] == "whole"
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    obj, method = extract_json_detailed('here you go: {"a": [1, 2]} thanks')
    assert obj == {"a": [1, 2]} and method == "slice"


def test_truncated_payload_is_still_rejected():
    for text in ("", "not json at all", '{"a": ', '{"partial": '):
        with pytest.raises(SchemaError):
            extract_json(text)


# -- controller-level -------------------------------------------------------


def _setup(tmp_path):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping, src = seed_renderable_run(
        db, tmp_path,
        [{"rel_path": "plan.pdf", "spans": title_block_spans(A41)}],
        run_id="run-json-recovery",
    )
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    return db, cfg, run_id, mapping


def test_recovered_discovery_response_completes_and_persists(tmp_path):
    db, cfg, run_id, mapping = _setup(tmp_path)
    plan_uid = mapping["plan.pdf"]
    responses = {"page_overview": _malformed_after_sheet_summary()}
    vcfg = VisionConfig(
        provider="scripted_fixture", dpi=72.0, max_pixels=20_000_000,
        authorized=True, adaptive_tiling=False,
    )
    vc = VisualController(
        db, cfg, vision_config=vcfg,
        provider=ScriptedVisionProvider(responses=responses),
    )
    outcome = vc.run(run_id, phase=VIS_PHASE_DISCOVERY)

    # The task is completed, not failed: no useful reading is lost.
    assert outcome.status == "completed"
    assert outcome.tasks_failed == 0
    assert outcome.tasks_completed >= 1
    vrid = outcome.visual_run_id
    assert vc.store.task_counts(vrid).get("failed", 0) == 0

    # Both observations from the recovered object were persisted.
    texts = {
        r["text_seen"]
        for r in db.conn.execute(
            "SELECT text_seen FROM visual_observations WHERE visual_run_id = ?",
            (vrid,),
        )
    }
    assert {"A1", "A2"} <= texts

    # The recovery is recorded non-silently in the audit trail.
    events = [e for e in db.get_events(run_id) if e["kind"] == "visual_json_recovered"]
    assert events, "expected a visual_json_recovered audit event"
    assert "spurious extra top-level closing brace" in events[0]["detail"]
    db.close()
