"""
Celery задачи
"""
from app.tasks.celery_app import celery_app
from app.tasks.sync_tasks import run_bandersnatch_sync

__all__ = [
    "celery_app",
    "run_bandersnatch_sync",
]
