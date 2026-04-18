"""
Схемы пакетов.

Предоставляет Pydantic модели для валидации данных о пакетах
и их версиях.
"""
import uuid
from datetime import datetime
from typing import Optional, List, Dict

from pydantic import BaseModel, Field, ConfigDict


class PackageVersionResponse(BaseModel):
    """Ответ с информацией о версии пакета"""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID = Field(..., description="ID версии")
    version: str = Field(..., description="Версия пакета", examples=["1.0.0"])
    filename: str = Field(..., description="Имя файла")
    file_type: str = Field(..., description="Тип файла", examples=["sdist", "bdist_wheel"])
    file_size: int = Field(..., description="Размер файла в байтах", ge=0)
    sha256: Optional[str] = Field(None, description="SHA256 хеш", pattern=r"^[a-fA-F0-9]{64}$")
    uploaded_at: Optional[datetime] = Field(None, description="Дата загрузки")
    created_at: datetime = Field(..., description="Дата создания записи")


class PackageResponse(BaseModel):
    """Ответ с информацией о пакете"""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID = Field(..., description="ID пакета")
    name: str = Field(..., description="Имя пакета", examples=["requests"])
    description: Optional[str] = Field(None, description="Описание пакета")
    is_active: bool = Field(..., description="Активен ли пакет")
    last_sync: Optional[datetime] = Field(None, description="Дата последней синхронизации")
    created_at: datetime = Field(..., description="Дата создания записи")
    versions: List[PackageVersionResponse] = Field(default_factory=list, description="Список версий")
    version_count: int = Field(..., description="Количество версий", ge=0)


class PackageSearchResponse(BaseModel):
    """Ответ с информацией о пакете для поиска"""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: uuid.UUID = Field(..., description="ID пакета")
    name: str = Field(..., description="Имя пакета", examples=["requests"])
    description: Optional[str] = Field(None, description="Описание пакета")
    is_active: bool = Field(..., description="Активен ли пакет")
    last_sync: Optional[datetime] = Field(None, description="Дата последней синхронизации")
    version_count: int = Field(..., description="Количество версий", ge=0)


class PackageCreate(BaseModel):
    """Запрос на создание пакета"""
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "new-package",
                "description": "A new package",
            }
        }
    )
    
    name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Имя пакета",
        examples=["new-package"],
    )
    description: Optional[str] = Field(
        None,
        description="Описание пакета",
    )


class SimpleAPIFile(BaseModel):
    """Файл в Simple API"""
    
    model_config = ConfigDict(from_attributes=True)
    
    filename: str = Field(..., description="Имя файла")
    url: Optional[str] = Field(None, description="URL файла")
    sha256: Optional[str] = Field(None, description="SHA256 хеш")
    hashes: Optional[Dict[str, str]] = Field(None, description="Хеши файла")
    requires_python: Optional[str] = Field(None, description="Требуемая версия Python")
    size: Optional[int] = Field(None, description="Размер файла", ge=0)
    upload_time: Optional[datetime] = Field(None, description="Время загрузки")
    yanked: Optional[bool] = Field(False, description="Помечен как отменённый")


class SimpleAPIPackage(BaseModel):
    """Пакет в Simple API"""
    
    model_config = ConfigDict(from_attributes=True)
    
    name: str = Field(..., description="Имя пакета")
    files: List[SimpleAPIFile] = Field(default_factory=list, description="Список файлов")


class RepositoryPackage(BaseModel):
    """Пакет в репозитории (для Simple API)"""
    
    model_config = ConfigDict(from_attributes=True)
    
    name: str = Field(..., description="Имя пакета")
    path: str = Field(..., description="Путь к пакету")
    type: str = Field(..., description="Тип элемента", examples=["package", "directory", "file"])
    versions: Optional[List[str]] = Field(default=None, description="Список версий")
    files_count: int = Field(default=0, description="Количество файлов", ge=0)
    total_size: int = Field(default=0, description="Общий размер файлов", ge=0)
    last_serial: Optional[int] = Field(None, description="Последний серийный номер")


class RepositoryItem(BaseModel):
    """Элемент репозитория для API"""
    
    model_config = ConfigDict(from_attributes=True)
    
    name: str = Field(..., description="Имя")
    type: str = Field(..., description="Тип", examples=["file", "directory", "package"])
    size: int = Field(default=0, description="Размер", ge=0)
    path: str = Field(..., description="Путь")
    modified: Optional[datetime] = Field(None, description="Дата изменения")
    # Дополнительные поля для Simple API
    versions: Optional[List[str]] = Field(default=None, description="Список версий")
    files_count: int = Field(default=0, description="Количество файлов", ge=0)
    total_size: int = Field(default=0, description="Общий размер файлов", ge=0)
    last_serial: Optional[int] = Field(None, description="Последний серийный номер")
