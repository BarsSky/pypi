"""
Celery конфигурация
"""
from celery import Celery

from app.config import settings


celery_app = Celery(
    "bandersnatch",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.tasks.sync_tasks"],
)

# Конфигурация Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 час максимум для задачи
    task_soft_time_limit=3300,  # 55 минут мягкий лимит
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=100,
)
