"""DeepSeek pricing-schedule tests (deterministic, offline)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from bim_engine.deepseek import (
    DEEPSEEK_FLASH_PRICING,
    DEEPSEEK_MAX_IMAGE_TOKENS,
    estimate_image_tokens,
    pricing_for,
)

UTC = timezone.utc


def _dt(y, m, d, hh, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=UTC)


def test_peak_windows_match_documented_schedule():
    # Monday 2026-10-05: peak 01:00-04:00 and 06:00-10:00 UTC.
    assert DEEPSEEK_FLASH_PRICING.is_peak(_dt(2026, 10, 5, 0, 59)) is False
    assert DEEPSEEK_FLASH_PRICING.is_peak(_dt(2026, 10, 5, 1, 0)) is True
    assert DEEPSEEK_FLASH_PRICING.is_peak(_dt(2026, 10, 5, 3, 59)) is True
    assert DEEPSEEK_FLASH_PRICING.is_peak(_dt(2026, 10, 5, 4, 0)) is False
    assert DEEPSEEK_FLASH_PRICING.is_peak(_dt(2026, 10, 5, 6, 0)) is True
    assert DEEPSEEK_FLASH_PRICING.is_peak(_dt(2026, 10, 5, 10, 0)) is False
    assert DEEPSEEK_FLASH_PRICING.is_peak(_dt(2026, 10, 5, 22, 0)) is False


def test_weekends_are_always_offpeak():
    # Saturday 2026-10-10 02:00 would be peak on a weekday.
    assert DEEPSEEK_FLASH_PRICING.is_peak(_dt(2026, 10, 10, 2, 0)) is False
    assert DEEPSEEK_FLASH_PRICING.is_peak(_dt(2026, 10, 11, 7, 0)) is False


def test_naive_datetime_is_treated_as_utc():
    assert DEEPSEEK_FLASH_PRICING.is_peak(datetime(2026, 10, 5, 2, 0)) is True


def test_cost_exact_peak_and_offpeak():
    peak = _dt(2026, 10, 5, 2, 0)
    offpeak = _dt(2026, 10, 5, 0, 30)
    cost_peak, b_peak = DEEPSEEK_FLASH_PRICING.cost(
        input_cache_hit=1_000_000, input_cache_miss=1_000_000, output=1_000_000, when=peak
    )
    # 0.006 + 0.30 + 1.20
    assert cost_peak == pytest.approx(1.506)
    assert b_peak["peak"] is True
    cost_off, b_off = DEEPSEEK_FLASH_PRICING.cost(
        input_cache_hit=1_000_000, input_cache_miss=1_000_000, output=1_000_000, when=offpeak
    )
    assert cost_off == pytest.approx(0.753)
    assert b_off["peak"] is False


def test_conservative_prices_are_peak_cache_miss():
    caps = DEEPSEEK_FLASH_PRICING.conservative_prices_per_1k()
    assert caps["pricing_input_per_1k"] == pytest.approx(0.0003)
    assert caps["pricing_output_per_1k"] == pytest.approx(0.0012)
    assert caps["pricing_input_cache_hit_per_1k"] == pytest.approx(0.000006)


def test_pricing_for_aliases():
    assert pricing_for("deepseek-flash") is DEEPSEEK_FLASH_PRICING
    assert pricing_for("deepseek-v4-flash") is DEEPSEEK_FLASH_PRICING
    assert pricing_for("deepseek-v4-flash-vision-exp") is DEEPSEEK_FLASH_PRICING
    assert pricing_for("deepseek-v4-pro") is None  # no verified vision pricing
    assert pricing_for(None) is None


def test_snapshot_has_source_and_effective_date():
    snap = DEEPSEEK_FLASH_PRICING.snapshot(_dt(2026, 10, 5, 2, 0))
    assert snap["effective_date"] == "2026-10-08"
    assert "deepseek.com" in snap["source_url"]
    assert snap["peak"] is True


def test_image_token_estimate_is_capped():
    assert estimate_image_tokens(4768, 3368) == DEEPSEEK_MAX_IMAGE_TOKENS
    assert estimate_image_tokens(0, 100) == 0
    small = estimate_image_tokens(200, 200)
    assert 1 <= small <= DEEPSEEK_MAX_IMAGE_TOKENS
