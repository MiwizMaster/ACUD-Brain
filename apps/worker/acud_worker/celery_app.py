"""Celery: Redis chỉ là hàng đợi/tín hiệu; trạng thái bền vững nằm trong PostgreSQL (tasks + lease).
Mất Redis hay worker restart không mất việc: tick định kỳ quét DB, reaper thu hồi lease hết hạn."""
from __future__ import annotations

import logging

from celery import Celery

from acud_api.config import get_settings

app = Celery("acud", broker=get_settings().redis_url)
app.conf.update(
    task_acks_late=True, worker_prefetch_multiplier=1, task_reject_on_worker_lost=True,
    broker_connection_retry_on_startup=True, timezone="UTC",
    beat_schedule={
        "tick": {"task": "acud.tick", "schedule": 3.0},
        "outbox": {"task": "acud.outbox", "schedule": 30.0},
    },
)
log = logging.getLogger("acud.worker")


@app.task(name="acud.tick", ignore_result=True)
def tick(max_tasks: int = 10):
    from acud_api.services.workflow import run_available
    n = run_available(max_tasks=max_tasks)
    if n:
        log.info("Đã chạy %s tác vụ", n)
    return n


@app.task(name="acud.outbox", ignore_result=True)
def outbox():
    from acud_api.db import session_scope
    from acud_api.services.connectors import process_outbox
    with session_scope() as db:
        return process_outbox(db)


def kick():
    tick.apply_async(kwargs={"max_tasks": 10}, ignore_result=True, expires=60, retry=False)
