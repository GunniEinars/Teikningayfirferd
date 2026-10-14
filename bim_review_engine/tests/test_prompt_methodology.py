"""Phase 5B C — shared specialist methodology prompt checks.

The specialist role must be a *shared*, compact, versioned system instruction
combined with task-specific user prompts. The structured output contracts and
the task-specific instructions must remain intact.
"""

from __future__ import annotations

from bim_engine.constants import PROMPT_VERSION
from bim_engine.visual_schema import (
    COMPARISON_SYSTEM,
    DISCOVERY_SYSTEM,
    OBSERVATION_SYSTEM,
    VERIFICATION_SYSTEM,
    comparison_user_prompt,
    discovery_user_prompt,
    observation_extraction_user_prompt,
    prompts,
    verification_user_prompt,
)


def test_all_tasks_share_one_system_instruction():
    systems = {DISCOVERY_SYSTEM, VERIFICATION_SYSTEM, COMPARISON_SYSTEM, OBSERVATION_SYSTEM}
    assert len(systems) == 1, "every task must reuse the single shared system instruction"


def test_shared_instruction_is_a_specialist_methodology():
    text = DISCOVERY_SYSTEM
    assert "Senior Structural & Construction Drawing Review Specialist" in text
    # Observation vs inference and uncertainty preservation are explicit.
    assert "OBSERVATION" in text and "INFERENCE" in text
    assert "Preserve uncertainty" in text
    # Untrusted-content and no-invention guards must remain.
    assert "UNTRUSTED DATA" in text
    assert "Do not invent" in text
    # Compact: a shared instruction must not balloon into a long persona essay.
    assert len(text) < 1800, "shared instruction should stay compact"


def test_task_specific_user_prompts_still_present_and_distinct():
    users = {
        discovery_user_prompt({}),
        verification_user_prompt({}),
        comparison_user_prompt({}),
        observation_extraction_user_prompt({}),
    }
    assert len(users) == 4
    for prompt in users:
        assert "Return JSON" in prompt


def test_prompts_registry_exposes_version_and_schema():
    bundle = prompts()
    assert bundle["prompt_version"] == PROMPT_VERSION
    assert set(bundle) >= {
        "prompt_version",
        "response_schema_version",
        "discovery",
        "verification",
        "comparison",
        "observation_extraction",
    }
    # Each task entry pairs the shared system instruction with its own user prompt.
    for key in ("discovery", "verification", "comparison", "observation_extraction"):
        assert callable(bundle[key]["user"])
        assert bundle[key]["system"] == DISCOVERY_SYSTEM
