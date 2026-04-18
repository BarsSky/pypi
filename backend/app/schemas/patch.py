"""
Схемы патчей.

Предоставляет Pydantic модели для валидации данных о патчах
обновлений пакетов.
"""
from enum import Enum
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List

from pydantic import BaseModel, Field, ConfigDict, field_validator


class PatchStatusEnum(str, Enum):
    """
    Статусы патча.
    
    Attributes:
        PENDING: Ожидает генерации
        GENERATING: Генерируется
        COMPLETED: Завершен успешно
        FAILED: Завершен с ошибкой
    """
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


class PatchCreate(BaseModel):
    """
    Запрос на создание патча.
    
    Attributes:
        name: Имя патча
        time_window: Временное окно в часах (1-720)
        include_dependencies: Включать ли зависимости
        packages: Список имен пакетов для включения
    """
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "weekly-update-2024-01",
                "time_window": 24,
                "include_dependencies": True,
                "packages": ["requests", "numpy"],
            }
        }
    )
    
    name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Имя патча",
        examples=["weekly-update-2024-01"],
    )
    time_window: int = Field(
        default=24,
        ge=1,
        le=720,
        description="Временное окно в часах",
    )
    include_dependencies: bool = Field(
        default=True,
        description="Включать ли зависимости",
    )
    packages: List[str] = Field(
        default_factory=list,
        description="Список имен пакетов",
    )
    
    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Валидация имени патча"""
        if not v.strip():
            raise ValueError("Имя патча не может быть пустым")
        return v.strip()


class PatchPackageResponse(BaseModel):
    """
    Ответ с информацией о пакете в патче.
    
    Attributes:
        package_name: Имя пакета
        version: Версия пакета
        source: Источник добавления (direct, dependency)
    """
    
    model_config = ConfigDict(from_attributes=True)
    
    package_name: str = Field(..., description="Имя пакета")
    version: str = Field(..., description="Версия")
    source: str = Field(..., description="Источник", examples=["direct", "dependency"])


class PatchUpdate(BaseModel):
    """Запрос на обновление патча"""
    
    name: Optional[str] = Field(
        None,
        min_length=1,
        max_length=255,
        description="Новое имя патча",
    )
    time_window: Optional[int] = Field(
        None,
        ge=1,
        le=720,
        description="Новое временное окно",
    )
    include_dependencies: Optional[bool] = Field(
        None,
        description="Включать ли зависимости",
    )


class PatchResponse(BaseModel):
    """
    Ответ с информацией о патче.
    
    Attributes:
        id: ID патча
        name: Имя патча
        status: Текущий статус
        time_window: Временное окно в часах
        include_dependencies: Включать ли зависимости
        created_at: Дата создания
        completed_at: Дата завершения
        metadata: Дополнительные метаданные
        archive_path: Путь к архиву
        archive_size: Размер архива в байтах
        error_message: Сообщение об ошибке
        packages_count: Количество пакетов в патче
    """
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "name": "weekly-update-2024-01",
                "status": "completed",
                "time_window": 24,
                "include_dependencies": True,
                "archive_path": "/opt/patches/weekly-update-2024-01.tar.gz",
                "archive_size": 1048576,
                "packages_count": 42,
            }
        }
    )
    
    id: uuid.UUID = Field(..., description="ID патча")
    name: str = Field(..., description="Имя патча")
    status: PatchStatusEnum = Field(..., description="Статус патча")
    time_window: int = Field(..., description="Вр��менное окно в часах", ge=1)
    include_dependencies: bool = Field(..., description="Включать ли зависимости")
    created_at: datetime = Field(..., description="Дата создания")
    completed_at: Optional[datetime] = Field(None, description="Дата завершения")
    metadata_: Optional[Dict[str, Any]] = Field(None, alias="metadata", description="Метаданные")
    archive_path: Optional[str] = Field(None, description="Путь к архиву")
    archive_size: Optional[int] = Field(None, description="Размер архива", ge=0)
    error_message: Optional[str] = Field(None, description="Сообщение об ошибке")
    packages_count: int = Field(default=0, description="Количество пакетов", ge=0)


class PatchListResponse(BaseModel):
    """Ответ со списком патчей"""
    
    patches: List[PatchResponse] = Field(..., description="Список патчей")
    total: int = Field(..., description="Общее количество", ge=0)


class PatchGenerateRequest(BaseModel):
    """Запрос на генерацию патча"""
    
    package_names: List[str] = Field(
        default_factory=list,
        description="Список имен пакетов для генерации",
    )
