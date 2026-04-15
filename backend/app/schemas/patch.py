"""
Схемы патчей
"""
import uuid
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from enum import Enum


class PatchStatusEnum(str, Enum):
    """Статусы патча"""
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


class PatchCreate(BaseModel):
    """Создание патча"""
    name: str = Field(..., min_length=1, max_length=255)
    time_window: int = Field(default=24, ge=1, le=720)  # hours
    include_dependencies: bool = True
    packages: list[str] = []  # список имен пакетов


class PatchPackageResponse(BaseModel):
    """Ответ пакета в патче"""
    package_name: str
    version: str
    source: str


class PatchResponse(BaseModel):
    """Ответ патча"""
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID
    name: str
    status: PatchStatusEnum
    time_window: int
    include_dependencies: bool
    created_at: datetime
    completed_at: datetime | None
    metadata_: Optional[Dict[str, Any]] = Field(None, alias="metadata")
    archive_path: str | None
    archive_size: int | None
    error_message: str | None
    packages_count: int = 0
