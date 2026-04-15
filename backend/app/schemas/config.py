"""
Схемы конфигурации
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, HttpUrl


class BandersnatchConfig(BaseModel):
    """Конфигурация bandersnatch"""
    directory: str = "/srv/pypi/packages"
    master: HttpUrl = "https://pypi.org"
    workers: int = Field(default=10, ge=1, le=50)
    timeout: int = Field(default=45, ge=10, le=300)
    global_timeout: int = Field(default=7200, ge=60, le=86400)
    stop_on_error: bool = False
    hash_index: bool = False
    json: bool = False


class PluginConfig(BaseModel):
    """Конфигурация плагинов"""
    enabled: List[str] = []


class AllowlistItem(BaseModel):
    """Элемент allowlist"""
    id: str | None = None
    package_name: str
    version_constraint: str | None = None
    created_at: datetime | None = None


class BlocklistItem(BaseModel):
    """Элемент blocklist"""
    id: str | None = None
    package_name: str
    reason: str | None = None
    created_at: datetime | None = None


class ConfigResponse(BaseModel):
    """Ответ конфигурации"""
    mirror: BandersnatchConfig
    plugins: PluginConfig
    allowlist: List[AllowlistItem] = []
    blocklist: List[BlocklistItem] = []


class ConfigUpdate(BaseModel):
    """Обновление конфигурации"""
    mirror: BandersnatchConfig | None = None
    plugins: PluginConfig | None = None
