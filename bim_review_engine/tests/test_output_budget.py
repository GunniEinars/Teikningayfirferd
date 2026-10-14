"""Reasoning-aware output-budget resolution (Phase 5B.2, Checkpoint D).

A prior phase found that DeepSeek reasoning tokens are counted *inside*
``max_tokens``; a deliberately low configured budget (1024) was consumed by the
reasoning trace and the structured answer truncated. ``resolve_max_output_tokens``
must therefore add an explicit reasoning headroom on top of the answer budget
when thinking is enabled, and reserve nothing when it is disabled.
"""

from __future__ import annotations

from bim_engine.constants import (
    DEFAULT_MAX_OUTPUT_TOKENS,
    OUTPUT_TOKENS_BY_TASK,
    REASONING_OUTPUT_HEADROOM_BY_EFFORT,
    VTASK_CROSS_COMPARE,
    VTASK_PAGE_OVERVIEW,
)
from bim_engine.deepseek import DEEPSEEK_MAX_OUTPUT_TOKENS
from bim_engine.vision import reasoning_output_headroom, resolve_max_output_tokens


def test_thinking_disabled_reserves_no_headroom() -> None:
    assert reasoning_output_headroom(thinking=False) == 0
    assert resolve_max_output_tokens("page_overview", 1024, thinking=False) == 1024


def test_none_effort_reserves_no_headroom() -> None:
    assert reasoning_output_headroom(thinking=True, reasoning_effort="none") == 0
    assert (
        resolve_max_output_tokens(
            "page_overview", 1024, thinking=True, reasoning_effort="none"
        )
        == 1024
    )


def test_thinking_adds_default_effort_headroom() -> None:
    # thinking=True with no named effort uses the provider default ("high").
    assert (
        reasoning_output_headroom(thinking=True)
        == REASONING_OUTPUT_HEADROOM_BY_EFFORT["high"]
    )
    assert (
        resolve_max_output_tokens("page_overview", 1024, thinking=True)
        == 1024 + REASONING_OUTPUT_HEADROOM_BY_EFFORT["high"]
    )


def test_named_effort_scales_headroom() -> None:
    low = resolve_max_output_tokens("cross_compare", 1024, reasoning_effort="low")
    high = resolve_max_output_tokens("cross_compare", 1024, reasoning_effort="high")
    assert low == 1024 + REASONING_OUTPUT_HEADROOM_BY_EFFORT["low"]
    assert high == 1024 + REASONING_OUTPUT_HEADROOM_BY_EFFORT["high"]
    assert low < high


def test_task_kind_default_is_used_without_configuration() -> None:
    assert (
        resolve_max_output_tokens(VTASK_PAGE_OVERVIEW)
        == OUTPUT_TOKENS_BY_TASK[VTASK_PAGE_OVERVIEW]
    )
    assert (
        resolve_max_output_tokens(VTASK_CROSS_COMPARE)
        == OUTPUT_TOKENS_BY_TASK[VTASK_CROSS_COMPARE]
    )
    assert resolve_max_output_tokens("unknown_kind") == DEFAULT_MAX_OUTPUT_TOKENS


def test_budget_never_exceeds_provider_maximum() -> None:
    resolved = resolve_max_output_tokens(
        "page_overview",
        DEEPSEEK_MAX_OUTPUT_TOKENS,
        thinking=True,
        reasoning_effort="max",
    )
    assert resolved == DEEPSEEK_MAX_OUTPUT_TOKENS


def test_connection_check_key_is_present() -> None:
    # The connection probe is invoked as ``connection_check``; the map must not
    # be silently bypassed by the old ``connectivity_check`` spelling.
    assert (
        OUTPUT_TOKENS_BY_TASK["connection_check"]
        == OUTPUT_TOKENS_BY_TASK["connectivity_check"]
    )
