from __future__ import annotations

import os
from dataclasses import dataclass


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass
class DeepSeekUsage:
    total_input_tokens: int = 0
    total_cache_hit_tokens: int = 0
    total_output_tokens: int = 0
    total_batches: int = 0

    @property
    def cache_miss_tokens(self) -> int:
        return max(0, self.total_input_tokens - self.total_cache_hit_tokens)

    @property
    def estimated_cost_usd(self) -> float:
        input_cache_miss_price = _env_float("DEEPSEEK_PRICE_INPUT_CACHE_MISS_PER_1M", 0.14)
        input_cache_hit_price = _env_float("DEEPSEEK_PRICE_INPUT_CACHE_HIT_PER_1M", 0.0028)
        output_price = _env_float("DEEPSEEK_PRICE_OUTPUT_PER_1M", 0.28)
        return (
            self.cache_miss_tokens / 1_000_000 * input_cache_miss_price
            + self.total_cache_hit_tokens / 1_000_000 * input_cache_hit_price
            + self.total_output_tokens / 1_000_000 * output_price
        )

    @property
    def estimated_cost_vnd(self) -> float:
        return self.estimated_cost_usd * _env_float("CN2VN_USD_TO_VND", 26300.0)

    def summary(self) -> str:
        return (
            "[cost] DeepSeek usage: "
            f"input={self.total_input_tokens} "
            f"(cache_hit={self.total_cache_hit_tokens}, miss={self.cache_miss_tokens}) "
            f"output={self.total_output_tokens} "
            f"batches={self.total_batches} "
            f"~ ${self.estimated_cost_usd:.5f} "
            f"(~{self.estimated_cost_vnd:.0f} VND)"
        )


_session_usage = DeepSeekUsage()


def record_usage(input_tokens: int, cache_hit_tokens: int, output_tokens: int) -> None:
    _session_usage.total_input_tokens += max(0, int(input_tokens or 0))
    _session_usage.total_cache_hit_tokens += max(0, int(cache_hit_tokens or 0))
    _session_usage.total_output_tokens += max(0, int(output_tokens or 0))
    _session_usage.total_batches += 1


def get_session_usage() -> DeepSeekUsage:
    return _session_usage


def log_session_cost() -> None:
    if _session_usage.total_batches:
        print(_session_usage.summary())


def reset_session() -> None:
    global _session_usage
    _session_usage = DeepSeekUsage()
