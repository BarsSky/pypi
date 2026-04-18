"""
Схемы заданий синхронизации.

Предоставляет Pydantic модели для валидации данных о задачах
синхронизации пакетов.
"""
import uuid
from datetime import datetime
from typing import Optional, List
from enum import Enum

from pydantic import BaseModel, Field, ConfigDict, field_validator


class SyncStatusEnum(str, Enum):
    """Статусы синхронизации"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SyncJobCreate(BaseModel):
    """Запрос на создание задания синхронизации"""
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "total_packages": 100,
            }
        }
    )
    
    total_packages: int = Field(
        default=0,
        ge=0,
        description="Общее количество пакетов для синхронизации",
    )


class SyncJobUpdate(BaseModel):
    """Запрос на обновление задания синхронизации"""
    
    status: Optional[SyncStatusEnum] = Field(
        None,
        description="Новый статус задания",
    )
    downloaded_packages: Optional[int] = Field(
        None,
        ge=0,
        description="Количество загруженных пакетов",
    )
    current_package: Optional[str] = Field(
        None,
        description="Текущий синхронизируемый пакет",
    )
    error_message: Optional[str] = Field(
        None,
        description="Сообщение об ошибке",
    )
    
    @field_validator("downloaded_packages")
    @classmethod
    def validate_downloaded_packages(cls, v: Optional[int]) -> Optional[int]:
        """Валидация количества загруженных пакетов"""
        if v is not None and v < 0:
            raise ValueError("Количество загруженных пакетов не может быть отрицательным")
        return v


class SyncJobStatusSchema(BaseModel):
    """Схема статуса синхронизации"""
    
    model_config = ConfigDict(from_attributes=True)
    
    status: SyncStatusEnum = Field(..., description="Текущий статус")
    started_at: Optional[datetime] = Field(None, description="Дата начала")
    completed_at: Optional[datetime] = Field(None, description="Дата завершения")
    total_packages: int = Field(..., description="Общее количество пакетов", ge=0)
    downloaded_packages: int = Field(..., description="Загружено пакетов", ge=0)
    current_package: Optional[str] = Field(None, description="Текущий пакет")
    error_message: Optional[str] = Field(None, description="Сообщение об ошибке")
    progress: float = Field(..., description="Прогресс в процентах", ge=0, le=100)
    
    @field_validator("progress")
    @classmethod
    def validate_progress(cls, v: float) -> float:
        """Валидация прогресса"""
        return round(v, 2)


class SyncJobResponse(BaseModel):
    """Ответ с информацией о задании синхронизации"""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID = Field(..., description="ID задания")
    status: SyncStatusEnum = Field(..., description="Статус задания")
    started_at: Optional[datetime] = Field(None, description="Дата начала")
    completed_at: Optional[datetime] = Field(None, description="Дата завершения")
    total_packages: int = Field(..., description="Общее количество пакетов", ge=0)
    downloaded_packages: int = Field(..., description="Загружено пакетов", ge=0)
    current_package: Optional[str] = Field(None, description="Текущий пакет")
    error_message: Optional[str] = Field(None, description="Сообщение об ошибке")
    created_by: Optional[uuid.UUID] = Field(None, description="ID создателя")
    created_at: datetime = Field(..., description="Дата создания")
    progress: float = Field(..., description="Прогресс в процентах", ge=0, le=100)


class SyncJobListResponse(BaseModel):
    """Ответ со списком заданий синхронизации"""
    
    jobs: List[SyncJobResponse] = Field(..., description="Список заданий")
    total: int = Field(..., description="Общее количество заданий", ge=0)
