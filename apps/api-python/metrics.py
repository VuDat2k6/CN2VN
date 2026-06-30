from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Iterator


@dataclass
class MetricsRegistry:
    job_duration: list[float] = field(default_factory=list)
    job_success_total: int = 0
    job_failure_total: int = 0
    tts_calls_per_minute: int = 0

    @property
    def job_success_rate(self) -> float:
        total = self.job_success_total + self.job_failure_total
        return 0.0 if total == 0 else self.job_success_total / total


registry = MetricsRegistry()


@contextmanager
def record_job_duration() -> Iterator[None]:
    started = time.perf_counter()
    try:
        yield
        registry.job_success_total += 1
    except Exception:
        registry.job_failure_total += 1
        raise
    finally:
        registry.job_duration.append(time.perf_counter() - started)


def prometheus_text() -> str:
    avg_duration = sum(registry.job_duration) / len(registry.job_duration) if registry.job_duration else 0.0
    return "\n".join(
        [
            f"job_duration_seconds_avg {avg_duration:.6f}",
            f"job_success_rate {registry.job_success_rate:.6f}",
            f"tts_calls_per_minute {registry.tts_calls_per_minute}",
        ]
    )
