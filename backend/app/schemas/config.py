"""
Схемы конфигурации
"""
from datetime import datetime
from typing import Optional, List, Dict, Any, Union
from pydantic import BaseModel, Field


class BandersnatchConfig(BaseModel):
    """Конфигурация bandersnatch [mirror]"""
    directory: str = "/srv/pypi/packages"
    master: str = "https://pypi.org"
    workers: int = Field(default=10, ge=1, le=50)
    timeout: int = Field(default=45, ge=10, le=300)
    global_timeout: int = Field(default=7200, ge=60, le=86400)
    stop_on_error: bool = False
    hash_index: bool = False
    json_enabled: bool = Field(default=False, alias="json")
    diff_file: str = "/srv/pypi/new-files"
    diff_append_epoch: bool = False
    log_config: str = "/conf/bandersnatch-log.conf"
    root_server: str = "https://pypi.org"
    proxy: Optional[str] = None
    hash_basename: bool = False
    cleanup: bool = True
    release_files_only: bool = False
    verify_root_hash: bool = True
    
    model_config = {"populate_by_name": True}


class PluginConfig(BaseModel):
    """Конфигурация плагинов [plugins]"""
    enabled: List[str] = []


class BlocklistPluginConfig(BaseModel):
    """Конфигурация плагина blocklist"""
    packages: List[str] = []
    releases: List[str] = []
    platforms: List[str] = []


class AllowlistPluginConfig(BaseModel):
    """Конфигурация плагина allowlist"""
    packages: List[str] = []
    releases: List[str] = []


class RegexReleaseFileMetadataPluginConfig(BaseModel):
    """Конфигурация плагина regex_release_file_metadata"""
    any_release_file_packagetype: List[str] = ["sdist", "bdist_wheel"]
    any_release_file_python_version: List[str] = []
    any_release_file_platform: List[str] = []


class LatestReleasePluginConfig(BaseModel):
    """Конфигурация плагина latest_release"""
    keep: int = Field(default=1, ge=1, le=100)
    sort_by: str = Field(default="version", pattern="^(version|time)$")
    prereleases: bool = False


class PrereleasePluginConfig(BaseModel):
    """Конфигурация плагина prerelease"""
    allow_prereleases: List[str] = []


class ExcludeRequirementsPluginConfig(BaseModel):
    """Конфигурация плагина exclude_requirements"""
    packages: List[str] = []


class ProjectExtrasPluginConfig(BaseModel):
    """Конфигурация плагина project_extras"""
    include: List[str] = []
    exclude: List[str] = []


class VersionFilterItem(BaseModel):
    """Элемент фильтра версий"""
    package_name: str
    version_spec: str


class VersionFilterPluginConfig(BaseModel):
    """Конфигурация плагина version_filter"""
    packages: List[VersionFilterItem] = []


class OdooPluginConfig(BaseModel):
    """Конфигурация плагина odoo"""
    allow_all: bool = False


class PytorchPluginConfig(BaseModel):
    """Конфигурация плагина pytorch"""
    cuda_versions: List[str] = []
    python_versions: List[str] = []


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
    level: str = Field(default="NOTSET", pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL|NOTSET)$")
    handlers: str = "root"
    propagate: bool = True
    qualname: str = "bandersnatch"


class FormatterConfig(BaseModel):
    """Конфигурация форматтера"""
    format: str = "%(asctime)s %(name)-12s: %(levelname)s %(message)s"
    datefmt: Optional[str] = None


class HandlerConfig(BaseModel):
    """Конфигурация обработчика"""
    class_: str = Field(default="StreamHandler", alias="class")
    level: str = Field(default="DEBUG", pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL|NOTSET)$")
    formatter: str = "common"
    args: str = "(sys.stdout,)"
    delay: bool = False


class LoggingConfig(BaseModel):
    """Конфигурация логирования"""
    loggers_keys: str = "root,file"
    handlers_keys: str = "root,file"
    formatters_keys: str = "common"
    loggers: Dict[str, LoggerConfig] = {}
    formatters: Dict[str, FormatterConfig] = {}
    handlers: Dict[str, HandlerConfig] = {}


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
    name: str
    description: str
    section: str
    parameters: List[Dict[str, Any]] = []


class PluginListResponse(BaseModel):
    """Ответ списка плагинов"""
    plugins: List[PluginInfo] = []


class ValidationResponse(BaseModel):
    """Ответ валидации"""
    valid: bool
    errors: List[str] = []
