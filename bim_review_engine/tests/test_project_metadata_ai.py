"""Offline tests for conditional DeepSeek visual refinement (Checkpoint B).

Uses the deterministic ``ScriptedVisionProvider`` (``is_live=False``); no network
call is made. These prove the safety rules: verified PDF text is never
overridden, evidence is required, crops are bounded and an unauthorized live
provider is refused.
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz

from bim_engine.project_metadata import (
    DraftField,
    ProjectMetadataDraft,
    SourceRef,
    build_project_draft,
)
from bim_engine.project_metadata_ai import (
    fields_needing_refinement,
    refine_project_draft,
)
from bim_engine.vision import VisionResponse, VRESP_OK, ScriptedVisionProvider


def _make_sheet(path: Path, *, project: str | None, discipline: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=600, height=900)
    y = 60.0
    pairs = [("Fagsvið/AD:", discipline)]
    if project is not None:
        pairs.insert(0, ("Verkefni:", project))
    for label, value in pairs:
        page.insert_text((400, y), label, fontsize=12)
        page.insert_text((400, y + 26), value, fontsize=12)
        y += 90.0
    doc.save(str(path))
    doc.close()


def _responder(payload: dict):
    def respond(_request) -> str:
        return json.dumps(payload)

    return respond


def _provider(payload: dict, *, authorized: bool = True) -> ScriptedVisionProvider:
    return ScriptedVisionProvider(responder=_responder(payload), authorized=authorized)


class _FakeLiveProvider:
    """A live-looking provider that must never be called without authorization."""

    is_live = True
    authorized = False
    name = "fake-live"

    def __init__(self) -> None:
        self.calls = 0

    def analyze(self, request):  # pragma: no cover - must not be reached
        self.calls += 1
        return VisionResponse(ok=False, transport_status=VRESP_OK, error="called")


def test_missing_field_is_filled_from_evidence_backed_visual_reading(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(src / "a.pdf", project=None, discipline="Burðarvirki")
    draft = build_project_draft(src, limit=4)
    assert draft.field_map()["project"] is None

    provider = _provider(
        {
            "fields": {
                "project": {"value": "DEMO21", "confidence": 0.8, "evidence": "Verkefni: DEMO21"}
            }
        }
    )
    refined = refine_project_draft(draft, src, provider, max_crops=1)
    project = next(f for f in refined.fields if f.key == "project")
    assert project.value == "DEMO21"
    assert project.visually_inferred is True
    assert project.complete is False
    assert any(s.source_kind == "visual" for s in project.sources)
    assert refined.ai_used is True


def test_visual_value_never_overrides_verified_pdf_text(tmp_path):
    # Two sheets disagree, so `discipline` is conflicting (not complete): the
    # visual reading may be surfaced as a hint but must not replace the PDF
    # value or erase the recorded conflict.
    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(src / "a.pdf", project=None, discipline="Burðarvirki")
    _make_sheet(src / "b.pdf", project=None, discipline="Rafmagn")
    draft = build_project_draft(src, limit=4)
    before = next(f for f in draft.fields if f.key == "discipline")
    assert before.complete is False
    assert before.conflicts

    provider = _provider(
        {
            "fields": {
                "discipline": {
                    "value": "Búnaður",
                    "confidence": 0.9,
                    "evidence": "Fagsvið: Búnaður",
                }
            }
        }
    )
    refined = refine_project_draft(draft, src, provider, max_crops=1)
    field = next(f for f in refined.fields if f.key == "discipline")
    # Verified PDF text is authoritative; the visual reading is only a hint.
    assert field.value == before.value
    assert field.visually_inferred is False
    assert field.conflicts == before.conflicts
    assert field.visual_value == "Búnaður"
    assert field.visual_status == "conflicting_source"


def test_model_quoted_value_without_native_confirmation_is_provisional(tmp_path):
    # The proposed project value appears nowhere in the page's native text, so
    # only the model's own quotation supports it: it must be provisional.
    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(src / "a.pdf", project=None, discipline="Burðarvirki")
    draft = build_project_draft(src, limit=4)
    provider = _provider(
        {
            "fields": {
                "project": {"value": "DEMO21", "confidence": 0.8, "evidence": "Verkefni: DEMO21"}
            }
        }
    )
    refined = refine_project_draft(draft, src, provider, max_crops=1)
    project = next(f for f in refined.fields if f.key == "project")
    assert project.value == "DEMO21"
    assert project.visual_status == "provisional_model_quote"
    assert all(s.verification != "native_verified" for s in project.sources)
    assert "staðfesta" in (refined.ai_note or "")


def test_model_value_confirmed_by_native_text_is_verified_native(tmp_path):
    # The identifier occurs as native text elsewhere on the page even though the
    # local parser did not map it to the field. The model's proposal is then
    # independently confirmed and marked verified_native.
    src = tmp_path / "src"
    src.mkdir()
    doc = fitz.open()
    page = doc.new_page(width=600, height=900)
    page.insert_text((400, 60), "Fagsvið/AD:", fontsize=12)
    page.insert_text((400, 86), "Burðarvirki", fontsize=12)
    page.insert_text((60, 500), "DEMO21 - Phase 1", fontsize=12)
    doc.save(str(src / "a.pdf"))
    doc.close()

    draft = build_project_draft(src, limit=4)
    assert draft.field_map()["project"] is None
    provider = _provider(
        {
            "fields": {
                "project": {"value": "DEMO21", "confidence": 0.8, "evidence": "Verkefni: DEMO21"}
            }
        }
    )
    refined = refine_project_draft(draft, src, provider, max_crops=1)
    project = next(f for f in refined.fields if f.key == "project")
    assert project.value == "DEMO21"
    assert project.visual_status == "verified_native"
    assert any(s.verification == "native_verified" for s in project.sources)



def test_value_without_supporting_evidence_is_rejected(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(src / "a.pdf", project=None, discipline="Burðarvirki")
    draft = build_project_draft(src, limit=4)

    provider = _provider(
        {
            "fields": {
                "project": {
                    "value": "INVENTED",
                    "confidence": 0.9,
                    "evidence": "something unrelated",
                }
            }
        }
    )
    refined = refine_project_draft(draft, src, provider, max_crops=1)
    project = next(f for f in refined.fields if f.key == "project")
    assert project.value is None
    assert project.visually_inferred is False


def test_low_confidence_is_rejected(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(src / "a.pdf", project=None, discipline="Burðarvirki")
    draft = build_project_draft(src, limit=4)
    provider = _provider(
        {
            "fields": {
                "project": {"value": "DEMO21", "confidence": 0.1, "evidence": "Verkefni: DEMO21"}
            }
        }
    )
    refined = refine_project_draft(draft, src, provider, max_crops=1)
    assert next(f for f in refined.fields if f.key == "project").value is None


def test_unauthorized_live_provider_is_refused(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    _make_sheet(src / "a.pdf", project=None, discipline="Burðarvirki")
    draft = build_project_draft(src, limit=4)
    provider = _FakeLiveProvider()
    refined = refine_project_draft(draft, src, provider, max_crops=2)
    assert provider.calls == 0
    assert refined.ai_used is False
    assert "heimild" in (refined.ai_note or "").lower()


def test_crops_are_bounded(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    for i in range(5):
        _make_sheet(src / f"sheet-{i}.pdf", project=None, discipline="Burðarvirki")
    draft = build_project_draft(src, limit=8)

    calls = {"n": 0}

    def responder(_request):
        calls["n"] += 1
        return json.dumps({"fields": {}})

    provider = ScriptedVisionProvider(responder=responder)
    refine_project_draft(draft, src, provider, max_crops=1)
    assert calls["n"] <= 1


def test_no_refinement_when_local_evidence_is_sufficient(tmp_path):
    # A fully-populated draft has nothing to refine; the provider must not run.
    fields = [
        DraftField(
            key=k,
            label_is=k,
            value="x",
            confidence=0.9,
            sources=[SourceRef("a.pdf", 0, "x", 0, 0, 1, 1)],
            conflicts=[],
            complete=True,
        )
        for k in (
            "project",
            "project_number",
            "discipline",
            "project_stage",
            "drawing_type",
            "company",
            "designer",
            "owner",
            "issue",
        )
    ]
    draft = ProjectMetadataDraft(
        source_root=str(tmp_path),
        sampled=[],
        pdf_count=0,
        total_bytes=0,
        fields=fields,
        drawing_numbers=[],
        warnings=[],
    )
    assert fields_needing_refinement(draft) == []

    calls = {"n": 0}

    def responder(_request):
        calls["n"] += 1
        return "{}"

    provider = ScriptedVisionProvider(responder=responder)
    refined = refine_project_draft(draft, tmp_path, provider, max_crops=2)
    assert calls["n"] == 0
    assert refined.ai_used is False
