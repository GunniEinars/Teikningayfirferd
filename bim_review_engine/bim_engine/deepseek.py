"""DeepSeek V4.1 Flash (``deepseek-flash``) cloud integration constants and pricing.

This module is deliberately provider-specific and holds *only* deterministic
facts that were verified against the official DeepSeek documentation on the
effective date below. Nothing here performs network I/O or reads secrets.

Verified sources (2026-10-08):

* ``https://api-docs.deepseek.com/en/``            – base URL, model ids, auth
* ``https://api-docs.deepseek.com/guides/vision/`` – image input, detail, limits
* ``https://api-docs.deepseek.com/guides/json_mode/`` – ``response_format``
* ``https://api-docs.deepseek.com/guides/thinking_mode/`` – ``thinking`` / effort
* ``https://api-docs.deepseek.com/quick_start/pricing/`` – price schedule
* ``https://api-docs.deepseek.com/api/create-chat-completion`` – usage fields
* ``https://api-docs.deepseek.com/quick_start/error_codes`` – retryable errors

Pricing is *time-dependent*: DeepSeek charges peak rates during
01:00–04:00 and 06:00–10:00 UTC, Monday–Friday (excluding Chinese public
holidays); all other hours are billed at half the peak rate. Chinese public
holidays are NOT modelled here, so a weekday inside a peak window is always
treated as peak. That can only ever *over*-estimate cost, never under-estimate
it, which is the correct direction for a spending guard.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Endpoint / model identity (verified)
# ---------------------------------------------------------------------------

DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_CHAT_PATH = "/chat/completions"
DEEPSEEK_MODEL_ID = "deepseek-flash"
DEEPSEEK_MODEL_VERSION = "DeepSeek-V4.1-Flash"
DEEPSEEK_MODEL_PRO = "deepseek-v4-pro"
DEEPSEEK_API_KEY_ENV = "DEEPSEEK_API_KEY"

# Documented request limits for the ``deepseek-flash`` model (Vision guide).
DEEPSEEK_MAX_IMAGES_PER_REQUEST = 600
DEEPSEEK_MAX_REQUEST_BODY_BYTES = 48 * 1024 * 1024        # 48 MiB
DEEPSEEK_MAX_INLINE_IMAGE_BYTES = 32 * 1024 * 1024        # 32 MiB
DEEPSEEK_MAX_IMAGE_SIDE_PX = 8192                         # px per side
DEEPSEEK_MAX_IMAGE_SIDE_PX_MANY = 4096                    # px when >=15 images
DEEPSEEK_MANY_IMAGES_THRESHOLD = 15
DEEPSEEK_MAX_IMAGE_TOKENS = 1024                          # per image (upper bound)
DEEPSEEK_CONTEXT_TOKENS = 1_000_000
DEEPSEEK_MAX_OUTPUT_TOKENS = 393_216                      # 384K

# Documented structured-output / reasoning controls.
DEEPSEEK_RESPONSE_FORMAT_JSON = {"type": "json_object"}
DEEPSEEK_REASONING_EFFORTS = ("none", "low", "high", "max")
DEEPSEEK_DEFAULT_REASONING_EFFORT = "high"
DEEPSEEK_DETAIL_LEVELS = ("low", "high", "original", "auto")

# Error codes documented as "retry after a brief wait".
DEEPSEEK_RETRYABLE_HTTP = (408, 409, 429, 500, 502, 503, 504)
DEEPSEEK_AUTH_ERROR = 401
DEEPSEEK_INSUFFICIENT_BALANCE = 402
DEEPSEEK_RATE_LIMIT = 429

# Peak windows (UTC), Monday–Friday. Weekday numbering: Mon=0 … Sun=6.
PEAK_WINDOWS_UTC = ((1, 4), (6, 10))  # [01:00,04:00) and [06:00,10:00)


@dataclass(frozen=True)
class DeepSeekPricing:
    """Verified price schedule for one DeepSeek model.

    Prices are stored per **1,000,000** tokens exactly as the official pricing
    page publishes them; helper methods convert to the per-1k unit the rest of
    the engine uses.
    """

    model: str
    effective_date: str
    source_url: str
    peak_input_cache_hit_per_1m: float
    peak_input_cache_miss_per_1m: float
    peak_output_per_1m: float
    offpeak_multiplier: float = 0.5

    # -- schedule helpers ---------------------------------------------------
    def is_peak(self, when: datetime | None = None) -> bool:
        """True during a documented peak window (holidays deliberately ignored)."""
        dt = _as_utc(when)
        if dt.weekday() >= 5:  # Saturday / Sunday are always off-peak
            return False
        minutes = dt.hour * 60 + dt.minute
        return any(start * 60 <= minutes < end * 60 for start, end in PEAK_WINDOWS_UTC)

    def multiplier(self, when: datetime | None = None) -> float:
        return 1.0 if self.is_peak(when) else self.offpeak_multiplier

    def rates_per_1m(self, when: datetime | None = None) -> dict:
        m = self.multiplier(when)
        return {
            "input_cache_hit": self.peak_input_cache_hit_per_1m * m,
            "input_cache_miss": self.peak_input_cache_miss_per_1m * m,
            "output": self.peak_output_per_1m * m,
        }

    def rates_per_1k(self, when: datetime | None = None) -> dict:
        return {k: v / 1000.0 for k, v in self.rates_per_1m(when).items()}

    def cost(
        self,
        *,
        input_cache_hit: int = 0,
        input_cache_miss: int = 0,
        output: int = 0,
        when: datetime | None = None,
    ) -> tuple[float, dict]:
        """Return ``(usd, breakdown)`` for the given token counts."""
        dt = _as_utc(when)
        r = self.rates_per_1m(dt)
        hit_cost = input_cache_hit / 1_000_000.0 * r["input_cache_hit"]
        miss_cost = input_cache_miss / 1_000_000.0 * r["input_cache_miss"]
        out_cost = output / 1_000_000.0 * r["output"]
        total = round(hit_cost + miss_cost + out_cost, 9)
        breakdown = {
            "peak": self.is_peak(dt),
            "multiplier": self.multiplier(dt),
            "rates_per_1m": r,
            "input_cache_hit_tokens": input_cache_hit,
            "input_cache_miss_tokens": input_cache_miss,
            "output_tokens": output,
            "input_cache_hit_cost": round(hit_cost, 9),
            "input_cache_miss_cost": round(miss_cost, 9),
            "output_cost": round(out_cost, 9),
            "total_cost": total,
            "currency": "USD",
        }
        return total, breakdown

    def conservative_prices_per_1k(self) -> dict:
        """Peak, all-cache-miss upper-bound prices for budgeting/estimation."""
        return {
            "pricing_input_per_1k": self.peak_input_cache_miss_per_1m / 1000.0,
            "pricing_output_per_1k": self.peak_output_per_1m / 1000.0,
            "pricing_input_cache_hit_per_1k": self.peak_input_cache_hit_per_1m / 1000.0,
            "pricing_input_cache_miss_per_1k": self.peak_input_cache_miss_per_1m / 1000.0,
            "currency": "USD",
        }

    def snapshot(self, when: datetime | None = None) -> dict:
        """Safe-for-storage pricing provenance (no secrets)."""
        dt = _as_utc(when)
        return {
            "model": self.model,
            "effective_date": self.effective_date,
            "source_url": self.source_url,
            "at": dt.isoformat(),
            "peak": self.is_peak(dt),
            "offpeak_multiplier": self.offpeak_multiplier,
            "rates_per_1m": self.rates_per_1m(dt),
            "note": (
                "DeepSeek prices are time-dependent; Chinese public holidays are "
                "not modelled, so weekday peak windows are treated conservatively."
            ),
        }


# Price schedule for deepseek-flash, verified 2026-10-08 from the official
# "Models & Pricing" page. Peak: input cache-hit $0.006/1M, cache-miss
# $0.3/1M, output $1.2/1M. Off-peak is exactly half.
DEEPSEEK_FLASH_PRICING = DeepSeekPricing(
    model=DEEPSEEK_MODEL_ID,
    effective_date="2026-10-08",
    source_url="https://api-docs.deepseek.com/quick_start/pricing/",
    peak_input_cache_hit_per_1m=0.006,
    peak_input_cache_miss_per_1m=0.30,
    peak_output_per_1m=1.20,
    offpeak_multiplier=0.5,
)


def pricing_for(model: str | None) -> DeepSeekPricing | None:
    """Return the verified schedule for a DeepSeek model id, or None."""
    if model in (DEEPSEEK_MODEL_ID, DEEPSEEK_MODEL_VERSION, "deepseek-v4-flash",
                 "deepseek-v4-flash-vision-exp"):
        return DEEPSEEK_FLASH_PRICING
    return None


def estimate_image_tokens(width: int, height: int, *, max_tokens: int = DEEPSEEK_MAX_IMAGE_TOKENS) -> int:
    """Conservative per-image token estimate for ``deepseek-flash``.

    DeepSeek resizes every image to roughly a 1300x1300 pixel budget and caps
    each image at 1024 tokens, so large engineering-drawing renders all collapse
    to the same upper bound. This is an *estimate*; the API's reported usage is
    authoritative.
    """
    if width <= 0 or height <= 0:
        return 0
    scaled = (width * height) / (1300.0 * 1300.0) * max_tokens
    return int(max(1, min(max_tokens, round(scaled))))


def _as_utc(when: datetime | None) -> datetime:
    if when is None:
        return datetime.now(timezone.utc)
    if when.tzinfo is None:
        return when.replace(tzinfo=timezone.utc)
    return when.astimezone(timezone.utc)


__all__ = [
    "DEEPSEEK_BASE_URL",
    "DEEPSEEK_CHAT_PATH",
    "DEEPSEEK_MODEL_ID",
    "DEEPSEEK_MODEL_VERSION",
    "DEEPSEEK_MODEL_PRO",
    "DEEPSEEK_API_KEY_ENV",
    "DEEPSEEK_MAX_IMAGES_PER_REQUEST",
    "DEEPSEEK_MAX_REQUEST_BODY_BYTES",
    "DEEPSEEK_MAX_INLINE_IMAGE_BYTES",
    "DEEPSEEK_MAX_IMAGE_SIDE_PX",
    "DEEPSEEK_MAX_IMAGE_SIDE_PX_MANY",
    "DEEPSEEK_MANY_IMAGES_THRESHOLD",
    "DEEPSEEK_MAX_IMAGE_TOKENS",
    "DEEPSEEK_CONTEXT_TOKENS",
    "DEEPSEEK_MAX_OUTPUT_TOKENS",
    "DEEPSEEK_RESPONSE_FORMAT_JSON",
    "DEEPSEEK_REASONING_EFFORTS",
    "DEEPSEEK_DEFAULT_REASONING_EFFORT",
    "DEEPSEEK_DETAIL_LEVELS",
    "DEEPSEEK_RETRYABLE_HTTP",
    "DEEPSEEK_AUTH_ERROR",
    "DEEPSEEK_INSUFFICIENT_BALANCE",
    "DEEPSEEK_RATE_LIMIT",
    "PEAK_WINDOWS_UTC",
    "DeepSeekPricing",
    "DEEPSEEK_FLASH_PRICING",
    "pricing_for",
    "estimate_image_tokens",
]
