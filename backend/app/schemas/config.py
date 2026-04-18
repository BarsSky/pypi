"""
Схемы конфигурации bandersnatch.

Предоставляет Pydantic модели для валидации и сериализации
конфигурации bandersnatch и связанных компонентов.
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict, field_validator


class BandersnatchConfig(BaseModel):
    """
    Конфигурация секции [mirror] для bandersnatch.
    
    Attributes:
        directory: Путь к директории с пакетами
        master: URL основного сервера PyPI
        workers: Количество рабочих процессов (1-50)
        timeout: Таймаут запроса в секундах (10-300)
        global_timeout: Глобальный таймаут в секундах (60-86400)
        stop_on_error: Останавливать ли при ошибке
        hash_index: Использовать ли хеширование индексов
        json_enabled: Включить ли JSON API
        diff_file: Путь к файлу различий
        diff_append_epoch: Добавлять ли epoch к diff файлу
        log_config: Путь к конфигурации логирования
        root_server: URL корневого сервера
        proxy: Прокси для подключений
        hash_basename: Хешировать ли имена файлов
        cleanup: Очищать ли старые файлы
        release_files_only: Синхронизировать только файлы релизов
        verify_root_hash: Проверять ли хеш корневого файла
    """
    
    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "example": {
                "directory": "/srv/pypi/packages",
                "master": "https://pypi.org",
                "workers": 10,
                "timeout": 45,
            }
        }
    )
    
    directory: str = Field(
        default="/srv/pypi/packages",
        description="Путь к директории с пакетами",
    )
    master: str = Field(
        default="https://pypi.org",
        description="URL основного сервера PyPI",
    )
    workers: int = Field(
        default=10,
        ge=1,
        le=50,
        description="Количество рабочих проце��сов",
    )
    timeout: int = Field(
        default=45,
        ge=10,
        le=300,
        description="Таймаут запроса в секундах",
    )
    global_timeout: int = Field(
        default=7200,
        ge=60,
        le=86400,
        description="Глобальный таймаут в секундах",
    )
    stop_on_error: bool = Field(
        default=False,
        description="Останавливать ли при ошибке",
    )
    hash_index: bool = Field(
        default=False,
        description="Использовать ли хеширование индексов",
    )
    json_enabled: bool = Field(
        default=False,
        alias="json",
        description="Включить ли JSON API",
    )
    diff_file: str = Field(
        default="/srv/pypi/new-files",
        description="Путь к файлу различий",
    )
    diff_append_epoch: bool = Field(
        default=False,
        description="Добавлять ли epoch к diff файлу",
    )
    log_config: str = Field(
        default="/conf/bandersnatch-log.conf",
        description="Путь к конфигурации логирования",
    )
    root_server: str = Field(
        default="https://pypi.org",
        description="URL корневого сервера",
    )
    proxy: Optional[str] = Field(
        default=None,
        description="Прокси для подключений",
    )
    hash_basename: bool = Field(
        default=False,
        description="Хешировать ли имена файлов",
    )
    cleanup: bool = Field(
        default=True,
        description="Очищать ли старые файлы",
    )
    release_files_only: bool = Field(
        default=False,
        description="Синхронизировать только файлы релизов",
    )
    verify_root_hash: bool = Field(
        default=True,
        description="Проверять ли хеш корневого файла",
    )
    
    @field_validator("master", "root_server")
    @classmethod
    def validate_url(cls, v: str) -> str:
        """Валидация URL"""
        if not v.startswith(("http://", "https://")):
            raise ValueError("URL должен начинаться с http:// или https://")
        return v


class PluginConfig(BaseModel):
    """
    Конфигурация секции [plugins].
    
    Attributes:
        enabled: Список включенных плагинов
    """
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "enabled": ["blocklist", "allowlist"]
            }
        }
    )
    
    enabled: List[str] = Field(
        default_factory=list,
        description="Список включенных плагинов",
    )


class BlocklistPluginConfig(BaseModel):
    """Конфигурация плагина blocklist"""
    
    packages: List[str] = Field(
        default_factory=list,
        description="Список заблокированных пакетов",
    )
    releases: List[str] = Field(
        default_factory=list,
        description="Заблокированные релизы",
    )
    platforms: List[str] = Field(
        default_factory=list,
        description="Заблокированные платформы",
    )


class AllowlistPluginConfig(BaseModel):
    """Конфигурация плагина allowlist"""
    
    packages: List[str] = Field(
        default_factory=list,
        description="Список разрешенных пакетов",
    )
    releases: List[str] = Field(
        default_factory=list,
        description="Разрешенные релизы",
    )


class RegexReleaseFileMetadataPluginConfig(BaseModel):
    """Конфигурация плагина regex_release_file_metadata"""
    
    any_release_file_packagetype: List[str] = Field(
        default=["sdist", "bdist_wheel"],
        description="Типы пакетов",
    )
    any_release_file_python_version: List[str] = Field(
        default_factory=list,
        description="Версии Python",
    )
    any_release_file_platform: List[str] = Field(
        default_factory=list,
        description="Платформы",
    )


class LatestReleasePluginConfig(BaseModel):
    """Конфигурация плагина latest_release"""
    
    keep: int = Field(
        default=1,
        ge=1,
        le=100,
        description="Количество последних релизов",
    )
    sort_by: str = Field(
        default="version",
        pattern="^(version|time)$",
        description="Сортировка по версии или времени",
    )
    prereleases: bool = Field(
        default=False,
        description="Включать предрелизы",
    )


class PrereleasePluginConfig(BaseModel):
    """Конфигурация плагина prerelease"""
    
    allow_prereleases: List[str] = Field(
        default_factory=list,
        description="Разрешенные предрелизы",
    )


class ExcludeRequirementsPluginConfig(BaseModel):
    """Конфигурация пл��гина exclude_requirements"""
    
    packages: List[str] = Field(
        default_factory=list,
        description="Пакеты для исключения зависимостей",
    )


class ProjectExtrasPluginConfig(BaseModel):
    """Конфигурация плагина project_extras"""
    
    include: List[str] = Field(
        default_factory=list,
        description="Включаемые extras",
    )
    exclude: List[str] = Field(
        default_factory=list,
        description="Исключаемые extras",
    )


class VersionFilterItem(BaseModel):
    """Элемент фильтра версий"""
    
    package_name: str = Field(..., description="Имя пакета")
    version_spec: str = Field(..., description="Спецификация версии")


class VersionFilterPluginConfig(BaseModel):
    """Конфигурация плагина version_filter"""
    
    packages: List[VersionFilterItem] = Field(
        default_factory=list,
        description="Фильтры версий",
    )


class OdooPluginConfig(BaseModel):
    """Конфигурация плагина odoo"""
    
    allow_all: bool = Field(
        default=False,
        description="Разрешить все пакеты Odoo",
    )


class PytorchPluginConfig(BaseModel):
    """Конфигурация плагина pytorch"""
    
    cuda_versions: List[str] = Field(
        default_factory=list,
        description="Версии CUDA",
    )
    python_versions: List[str] = Field(
        default_factory=list,
        description="Версии Python",
    )


class PluginConfigs(BaseModel):
    """Все конфигурации плагинов"""
    
    blocklist: Optional[BlocklistPluginConfig] = None
    allowlist: Optional[AllowlistPluginConfig] = None
    regex_release_file_metadata: Optional[RegexReleaseFileMetadataPluginConfig] = None
    latest_release: Optional[LatestReleasePluginConfig] = None
    prerelease: Optional[PrereleasePluginConfig] = None
    exclude_requirements: Optional[ExcludeRequirementsPluginConfig] = None
    project_extras: Optional[ProjectExtrasPluginConfig] = None
    version_filter: Optional[VersionFilterPluginConfig] = None
    odoo: Optional[OdooPluginConfig] = None
    pytorch: Optional[PytorchPluginConfig] = None


class LoggerConfig(BaseModel):
    """Конфигурация логгера"""
    
    level: str = Field(
        default="NOTSET",
        pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL|NOTSET)$",
        description="Уровень логирования",
    )
    handlers: str = Field(default="root", description="Обработчики")
    propagate: bool = Field(default=True, description="Распространение ло��ов")
    qualname: str = Field(default="bandersnatch", description="Имя логгера")


class FormatterConfig(BaseModel):
    """Конфигурация форматтера"""
    
    format: str = Field(
        default="%(asctime)s %(name)-12s: %(levelname)s %(message)s",
        description="Формат сообщения",
    )
    datefmt: Optional[str] = Field(default=None, description="Формат даты")


class HandlerConfig(BaseModel):
    """Конфигурация обработчика"""
    
    model_config = ConfigDict(populate_by_name=True)
    
    class_: str = Field(
        default="StreamHandler",
        alias="class",
        description="Класс обработчика",
    )
    level: str = Field(
        default="DEBUG",
        pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL|NOTSET)$",
        description="Уровень логирования",
    )
    formatter: str = Field(default="common", description="Форматтер")
    args: str = Field(default="(sys.stdout,)", description="Аргументы")
    delay: bool = Field(default=False, description="Отложенная инициализация")


class LoggingConfig(BaseModel):
    """Конфигурация логирования"""
    
    loggers_keys: str = Field(default="root,file", description="Ключи логгеров")
    handlers_keys: str = Field(default="root,file", description="Ключи обработчиков")
    formatters_keys: str = Field(default="common", description="Ключи форматтеров")
    loggers: Dict[str, LoggerConfig] = Field(default_factory=dict)
    formatters: Dict[str, FormatterConfig] = Field(default_factory=dict)
    handlers: Dict[str, HandlerConfig] = Field(default_factory=dict)


class AllowlistItem(BaseModel):
    """Элемент allowlist"""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: Optional[UUID] = None
    package_name: str = Field(..., description="Имя пакета")
    version_constraint: Optional[str] = Field(None, description="Ограничение версии")
    created_at: Optional[datetime] = None


class BlocklistItem(BaseModel):
    """Элемент blocklist"""
    
    model_config = ConfigDict(from_attributes=True)
    
    id: Optional[UUID] = None
    package_name: str = Field(..., description="Имя пакета")
    reason: Optional[str] = Field(None, description="Причина блокировки")
    created_at: Optional[datetime] = None


class ConfigResponse(BaseModel):
    """Ответ конфигурации"""
    
    mirror: BandersnatchConfig
    plugins: PluginConfig
    allowlist: List[AllowlistItem] = Field(default_factory=list)
    blocklist: List[BlocklistItem] = Field(default_factory=list)
    plugin_configs: Optional[PluginConfigs] = None
    logging: Optional[LoggingConfig] = None


class ConfigUpdate(BaseModel):
    """Обновление конфигурации"""
    
    mirror: Optional[BandersnatchConfig] = None
    plugins: Optional[PluginConfig] = None
    plugin_configs: Optional[PluginConfigs] = None
    logging: Optional[LoggingConfig] = None


class PluginInfo(BaseModel):
    """Информация о плагине"""
    
    name: str = Field(..., description="Имя плагина")
    description: str = Field(..., description="Описание")
    section: str = Field(..., description="Секция конфигурации")
    parameters: List[Dict[str, Any]] = Field(default_factory=list, description="Параметры")


class PluginListResponse(BaseModel):
    """Ответ списка плагинов"""
    
    plugins: List[PluginInfo] = Field(default_factory=list)


class ValidationResponse(BaseModel):
    """Ответ валидации"""
    
    valid: bool = Field(..., description="Результат валидации")
    errors: List[str] = Field(default_factory=list, description="Список ошибок")
