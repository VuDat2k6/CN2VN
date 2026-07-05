from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
except ImportError:
    pass

try:
    from celery import Celery
    from celery.schedules import crontab
except ImportError:
    class _Task:
        def __init__(self, func):
            self.func = func

        def __call__(self, *args, **kwargs):
            return self.func(*args, **kwargs)

        def delay(self, *args, **kwargs):
            return self.func(*args, **kwargs)

        def s(self, *args, **kwargs):
            return lambda previous=None: self.func(previous, *args, **kwargs)

    class _Conf:
        def update(self, **kwargs):
            self.values = kwargs

    class _Control:
        def revoke(self, *args, **kwargs):
            return None

    class Celery:
        def __init__(self, *args, **kwargs):
            self.conf = _Conf()
            self.control = _Control()

        def task(self, *decorator_args, **decorator_kwargs):
            if decorator_args and callable(decorator_args[0]) and len(decorator_args) == 1 and not decorator_kwargs:
                return _Task(decorator_args[0])

            def wrap(func):
                return _Task(func)

            return wrap

    def crontab(**kwargs):
        return kwargs

celery_app = Celery(
    "cn2vn",
    broker=os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/1"),
    backend=os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/2"),
    include=[
        "tasks.dubbing_tasks",
        "tasks.risk_tasks",
        "tasks.beat_schedule",
        "tasks.cleanup_tasks",
    ],
)

celery_app.conf.update(
    task_always_eager=os.getenv("CELERY_TASK_ALWAYS_EAGER", "False").lower() in ("true", "1", "yes"),
    task_track_started=True,
    worker_prefetch_multiplier=1,
    timezone="Asia/Bangkok",
    beat_schedule={
        "cleanup-processing-files-daily": {
            "task": "tasks.cleanup_tasks.cleanup_storage",
            "schedule": crontab(hour=3, minute=0),
        },
        "check-active-series": {
            "task": "tasks.beat_schedule.check_active_series",
            "schedule": 60 * 60,
        },
    },
)
