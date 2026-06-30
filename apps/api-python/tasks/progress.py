from __future__ import annotations

import json
import os


def set_job_progress(job_id: str, step: str, percent: int) -> None:
    try:
        import redis

        client = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"))
        payload = json.dumps({"job_id": job_id, "step": step, "percent": percent})
        client.set(f"job_progress:{job_id}", payload)
        client.publish(f"job_progress:{job_id}", payload)
    except Exception:
        return


def get_job_progress(job_id: str) -> dict:
    try:
        import redis

        client = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"))
        raw = client.get(f"job_progress:{job_id}")
        return json.loads(raw) if raw else {"step": "pending", "percent": 0}
    except Exception:
        return {"step": "pending", "percent": 0}
