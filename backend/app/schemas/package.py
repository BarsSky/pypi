"""
Схемы пакетов
"""
import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class PackageVersionResponse(BaseModel):
    """Ответ версии пакета"""
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID
    version: str
    filename: str
    file_type: str
    file_size: int
    sha256: str | None
    uploaded_at: datetime | None


class PackageResponse(BaseModel):
    """Ответ пакета"""
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID
    name: str
    description: str | None
    last_sync: datetime | None
    is_active: bool
    versions_count: int = 0
    versions: list[PackageVersionResponse] = []


class PackageSearchResponse(BaseModel):
    """Ответ поиска пакетов"""
    name: str
    description: str | None
    versions_count: int
    last_sync: datetime | None
