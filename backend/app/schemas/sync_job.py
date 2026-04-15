"""
Схемы заданий синхронизации
"""
import uuid
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict
from enum import Enum


class SyncStatusEnum(str, Enum):
    """Статусы синхронизации"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SyncJobCreate(BaseModel):
    """Создание задания синхронизации"""
    pass


class SyncJobStatus(BaseModel):
    """Статус синхронизации"""
    job_id: uuid.UUID | None = None
    status: SyncStatusEnum = SyncStatusEnum.PENDING
    progress_percent: float = 0.0
    total_packages: int = 0
    downloaded_packages: int = 0
    current_package: str | None = None
    started_at: datetime | None = None
    estimated_completion: datetime | None = None


class SyncJobResponse(BaseModel):
    """Ответ задания синхронизации"""
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID
    status: SyncStatusEnum
    started_at: datetime | None
    completed_at: datetime | None
    total_packages: int
    downloaded_packages: int
    current_package: str | None
    error_message: str | None
    created_by: uuid.UUID | None
    created_at: datetime
