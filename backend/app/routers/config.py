"""
Роутер управления конфигурацией

Исправленная версия с учетом замечаний аудита безопасности.
"""
import configparser
import io
import os
import re
import stat
import fcntl
import shutil
from pathlib import Path
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
import structlog

from app.schemas.config import (
    ConfigResponse, ConfigUpdate, BandersnatchConfig, PluginConfig,
    AllowlistItem, BlocklistItem, PluginConfigs, PluginListResponse,
    ValidationResponse, LoggingConfig, LoggerConfig, FormatterConfig, HandlerConfig,
    BlocklistPluginConfig, AllowlistPluginConfig, RegexReleaseFileMetadataPluginConfig,
    LatestReleasePluginConfig, PrereleasePluginConfig, ExcludeRequirementsPluginConfig,
    ProjectExtrasPluginConfig, VersionFilterPluginConfig, OdooPluginConfig, PytorchPluginConfig
)
from app.routers.plugins_registry import AVAILABLE_PLUGINS
from app.middleware.auth import ActiveUser, AdminUser
from app.models.user import User
from app.models.allowlist import AllowlistItem as AllowlistItemModel
from app.models.blocklist import BlocklistItem as BlocklistItemModel
from app.database import get_db
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.config import settings
from app.validators.config_validator import ConfigValidator

logger = structlog.get_logger(__name__)
router = APIRouter()


def validate_config_path(config_path: str) -> Path:
    """
    Валидация пути конфигурации на безопасность
    
    Args:
        config_path: Путь к конфигурационному файлу
        
    Returns:
        Path: Валидированный путь
        
    Raises:
        ValueError: Если путь содержит path traversal или невалиден
    """
    # Проверка на path traversal символы
    if '..' in config_path:
        raise ValueError("Path traversal sequences (..) are not allowed")
    
    # Получаем абсолютный путь
    path = Path(config_path).resolve()
    
    # Проверка что путь не выходит за пределы разрешенной директории
    allowed_base = Path(settings.BANDERSNATCH_CONFIG_PATH).parent.resolve()
    try:
        path.relative_to(allowed_base)
    except ValueError:
        raise ValueError(f"Config path must be within {allowed_base}")
    
    return path


def parse_bandersnatch_config(config_path: str = settings.BANDERSNATCH_CONFIG_PATH) -> configparser.ConfigParser:
    """
    Парсинг конфигурации bandersnatch с валидацией пути
    """
    config = configparser.ConfigParser()
    config.optionxform = str  # Сохраняем регистр имен опций
    
    try:
        path = validate_config_path(config_path)
    except ValueError as e:
        logger.error("Invalid config path", path=config_path, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid config path: {e}"
        )
    
    if path.exists():
        # Проверка прав доступа
        try:
            file_stat = path.stat()
            if file_stat.st_mode & (stat.S_IROTH | stat.S_IWOTH):
                logger.warning("Config file is world-readable/writable", path=str(path))
        except Exception as e:
            logger.error("Failed to check file permissions", path=str(path), error=str(e))
        
        try:
            with open(path, 'r', encoding='utf-8') as f:
                config.read_file(f)
        except PermissionError:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permission denied reading config file"
            )
        except Exception as e:
            logger.error("Failed to read config file", path=str(path), error=str(e))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to read config file: {e}"
            )
    else:
        # Создаем конфигурацию по умолчанию если файл не существует
        path.parent.mkdir(parents=True, exist_ok=True)
        default_config = configparser.ConfigParser()
        default_config.optionxform = str
        
        # Mirror section
        default_config.add_section("mirror")
        default_config.set("mirror", "directory", "/srv/pypi/packages")
        default_config.set("mirror", "master", "https://pypi.org")
        default_config.set("mirror", "workers", "10")
        default_config.set("mirror", "timeout", "45")
        default_config.set("mirror", "global-timeout", "7200")
        default_config.set("mirror", "stop-on-error", "false")
        default_config.set("mirror", "hash-index", "false")
        default_config.set("mirror", "json", "false")
        default_config.set("mirror", "diff-file", "/srv/pypi/new-files")
        default_config.set("mirror", "diff-append-epoch", "false")
        default_config.set("mirror", "log-config", "/conf/bandersnatch-log.conf")
        default_config.set("mirror", "root-server", "https://pypi.org")
        default_config.set("mirror", "hash-basename", "false")
        default_config.set("mirror", "cleanup", "true")
        default_config.set("mirror", "release-files-only", "false")
        default_config.set("mirror", "verify-root-hash", "true")
        
        # Plugins section
        default_config.add_section("plugins")
        default_config.set("plugins", "enabled", "")
        
        # Latest release section
        default_config.add_section("latest_release")
        default_config.set("latest_release", "keep", "1")
        default_config.set("latest_release", "sort_by", "version")
        
        # Сохраняем конфигурацию по умолчанию
        save_bandersnatch_config(default_config, config_path)
        config = default_config
    
    return config


def save_bandersnatch_config(config: configparser.ConfigParser, config_path: str = settings.BANDERSNATCH_CONFIG_PATH):
    """
    Сохранение конфигурации bandersnatch с атомарностью и блокировкой
    
    Использует временный файл и атомарную замену для предотвращения
    повреждения данных при сбое питания или одновременной записи.
    """
    try:
        path = validate_config_path(config_path)
    except ValueError as e:
        logger.error("Invalid config path for save", path=config_path, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid config path: {e}"
        )
    
    path.parent.mkdir(parents=True, exist_ok=True)
    
    # Пути для временных файлов
    lock_path = path.with_suffix('.lock')
    temp_path = path.with_suffix('.tmp')
    backup_path = path.with_suffix('.bak')
    
    with open(lock_path, 'w') as lock_file:
        try:
            # Исключительная блокировка для предотвращения race condition
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            
            # Создание резервной копии существующего файла
            if path.exists():
                try:
                    shutil.copy2(path, backup_path)
                except Exception as e:
                    logger.warning("Failed to create backup", path=str(path), error=str(e))
            
            # Запись во временный файл
            with open(temp_path, 'w', encoding='utf-8') as f:
                f.write("# Bandersnatch Configuration\n")
                f.write("# Generated by Bandersnatch Web Service\n")
                f.write("# DO NOT EDIT MANUALLY - Use the web interface\n")
                f.write(f"# Last modified: {__import__('datetime').datetime.utcnow().isoformat()}Z\n\n")
                config.write(f)
            
            # Валидация записанной конфигурации
            test_config = configparser.ConfigParser()
            test_config.optionxform = str
            with open(temp_path, 'r', encoding='utf-8') as f:
                test_config.read_file(f)
            
            # Атомарная замена основного файла
            temp_path.replace(path)
            
            # Установка безопасных прав доступа (только владелец)
            try:
                os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)  # 0600
            except Exception as e:
                logger.warning("Failed to set file permissions", path=str(path), error=str(e))
            
            logger.info("config_saved", path=str(path))
            
        except Exception as e:
            # Очистка временного файла при ошибке
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except Exception:
                    pass
            logger.exception("config_save_failed", path=str(path), error=str(e))
            raise RuntimeError(f"Failed to save config: {e}")
        finally:
            # Освобождение блокировки
            try:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
            except Exception:
                pass


def get_bandersnatch_config_file(config_path: str = settings.BANDERSNATCH_CONFIG_PATH):
    """Получение содержимого файла конфигурации для скачивания"""
    path = Path(config_path)
    
    if not path.exists():
        # Создаем файл конфигурации по умолчанию если он не существует
        path.parent.mkdir(parents=True, exist_ok=True)
        default_config = """[mirror]
directory = /srv/pypi/packages
master = https://pypi.org
workers = 10
timeout = 45
global-timeout = 7200
stop-on-error = false
hash-index = false
json = false
diff-file = /srv/pypi/new-files
diff-append-epoch = false
log-config = /conf/bandersnatch-log.conf
root-server = https://pypi.org
hash-basename = false
cleanup = true
release-files-only = false
verify-root-hash = true

[plugins]
enabled =

[latest_release]
keep = 1
sort_by = version
"""
        with open(path, 'w', encoding='utf-8') as f:
            f.write(default_config)
    
    return path


def get_plugin_configs_from_parser(config: configparser.ConfigParser) -> Dict[str, Any]:
    """Извлечение конфигурации плагинов из ConfigParser"""
    plugin_configs = {}
    
    # Blocklist
    if config.has_section("blocklist"):
        blocklist = {}
        if config.has_option("blocklist", "packages"):
            value = config.get("blocklist", "packages", raw=True)
            blocklist["packages"] = [p.strip() for p in value.split('\n') if p.strip()]
        if config.has_option("blocklist", "releases"):
            value = config.get("blocklist", "releases", raw=True)
            blocklist["releases"] = [r.strip() for r in value.split('\n') if r.strip()]
        if config.has_option("blocklist", "platforms"):
            value = config.get("blocklist", "platforms", raw=True)
            blocklist["platforms"] = [p.strip() for p in value.split('\n') if p.strip()]
        if blocklist:
            plugin_configs["blocklist"] = blocklist
    
    # Allowlist
    if config.has_section("allowlist"):
        allowlist = {}
        if config.has_option("allowlist", "packages"):
            value = config.get("allowlist", "packages", raw=True)
            allowlist["packages"] = [p.strip() for p in value.split('\n') if p.strip()]
        if config.has_option("allowlist", "releases"):
            value = config.get("allowlist", "releases", raw=True)
            allowlist["releases"] = [r.strip() for r in value.split('\n') if r.strip()]
        if allowlist:
            plugin_configs["allowlist"] = allowlist
    
    # Regex release file metadata
    if config.has_section("regex_release_file_metadata"):
        regex_config = {}
        if config.has_option("regex_release_file_metadata", "any:release_file.packagetype"):
            value = config.get("regex_release_file_metadata", "any:release_file.packagetype", raw=True)
            regex_config["any_release_file_packagetype"] = [p.strip() for p in value.split('\n') if p.strip()]
        if config.has_option("regex_release_file_metadata", "any:release_file.python_version"):
            value = config.get("regex_release_file_metadata", "any:release_file.python_version", raw=True)
            regex_config["any_release_file_python_version"] = [p.strip() for p in value.split('\n') if p.strip()]
        if config.has_option("regex_release_file_metadata", "any:release_file.platform"):
            value = config.get("regex_release_file_metadata", "any:release_file.platform", raw=True)
            regex_config["any_release_file_platform"] = [p.strip() for p in value.split('\n') if p.strip()]
        if regex_config:
            plugin_configs["regex_release_file_metadata"] = regex_config
    
    # Latest release
    if config.has_section("latest_release"):
        latest_config = {}
        if config.has_option("latest_release", "keep"):
            latest_config["keep"] = config.getint("latest_release", "keep")
        if config.has_option("latest_release", "sort_by"):
            latest_config["sort_by"] = config.get("latest_release", "sort_by")
        if config.has_option("latest_release", "prereleases"):
            latest_config["prereleases"] = config.getboolean("latest_release", "prereleases")
        if latest_config:
            plugin_configs["latest_release"] = latest_config
    
    # Prerelease
    if config.has_section("prerelease"):
        prerelease_config = {}
        if config.has_option("prerelease", "allow_prereleases"):
            value = config.get("prerelease", "allow_prereleases", raw=True)
            prerelease_config["allow_prereleases"] = [p.strip() for p in value.split('\n') if p.strip()]
        if prerelease_config:
            plugin_configs["prerelease"] = prerelease_config
    
    # Exclude requirements
    if config.has_section("exclude_requirements"):
        exclude_config = {}
        if config.has_option("exclude_requirements", "packages"):
            value = config.get("exclude_requirements", "packages", raw=True)
            exclude_config["packages"] = [p.strip() for p in value.split('\n') if p.strip()]
        if exclude_config:
            plugin_configs["exclude_requirements"] = exclude_config
    
    # Project extras
    if config.has_section("project_extras"):
        extras_config = {}
        if config.has_option("project_extras", "include"):
            value = config.get("project_extras", "include", raw=True)
            extras_config["include"] = [p.strip() for p in value.split('\n') if p.strip()]
        if config.has_option("project_extras", "exclude"):
            value = config.get("project_extras", "exclude", raw=True)
            extras_config["exclude"] = [p.strip() for p in value.split('\n') if p.strip()]
        if extras_config:
            plugin_configs["project_extras"] = extras_config
    
    # Version filter
    if config.has_section("version_filter"):
        version_config = {}
        packages = []
        for option in config.options("version_filter"):
            packages.append({"package_name": option, "version_spec": config.get("version_filter", option, raw=True)})
        if packages:
            version_config["packages"] = packages
        if version_config:
            plugin_configs["version_filter"] = version_config
    
    # Odoo
    if config.has_section("odoo"):
        odoo_config = {}
        if config.has_option("odoo", "allow_all"):
            odoo_config["allow_all"] = config.getboolean("odoo", "allow_all")
        if odoo_config:
            plugin_configs["odoo"] = odoo_config
    
    # Pytorch
    if config.has_section("pytorch"):
        pytorch_config = {}
        if config.has_option("pytorch", "cuda_versions"):
            value = config.get("pytorch", "cuda_versions", raw=True)
            pytorch_config["cuda_versions"] = [p.strip() for p in value.split('\n') if p.strip()]
        if config.has_option("pytorch", "python_versions"):
            value = config.get("pytorch", "python_versions", raw=True)
            pytorch_config["python_versions"] = [p.strip() for p in value.split('\n') if p.strip()]
        if pytorch_config:
            plugin_configs["pytorch"] = pytorch_config
    
    return plugin_configs


def get_logging_config_from_parser(config: configparser.ConfigParser) -> Dict[str, Any]:
    """Извлечение конфигурации логирования из ConfigParser"""
    logging_config = {}
    
    # Keys
    if config.has_section("loggers"):
        logging_config["loggers_keys"] = config.get("loggers", "keys", fallback="root,file")
    
    if config.has_section("handlers"):
        logging_config["handlers_keys"] = config.get("handlers", "keys", fallback="root,file")
    
    if config.has_section("formatters"):
        logging_config["formatters_keys"] = config.get("formatters", "keys", fallback="common")
    
    # Loggers
    loggers = {}
    for section in config.sections():
        if section.startswith("logger_"):
            name = section[7:]
            loggers[name] = {
                "level": config.get(section, "level", fallback="NOTSET"),
                "handlers": config.get(section, "handlers", fallback="root"),
                "propagate": config.getboolean(section, "propagate", fallback=True),
                "qualname": config.get(section, "qualname", fallback="bandersnatch"),
            }
    if loggers:
        logging_config["loggers"] = loggers
    
    # Formatters
    formatters = {}
    for section in config.sections():
        if section.startswith("formatter_"):
            name = section[10:]
            formatters[name] = {
                "format": config.get(section, "format", fallback="%(asctime)s %(name)-12s: %(levelname)s %(message)s"),
                "datefmt": config.get(section, "datefmt", fallback=None),
            }
    if formatters:
        logging_config["formatters"] = formatters
    
    # Handlers
    handlers = {}
    for section in config.sections():
        if section.startswith("handler_"):
            name = section[8:]
            handlers[name] = {
                "class": config.get(section, "class", fallback="StreamHandler"),
                "level": config.get(section, "level", fallback="DEBUG"),
                "formatter": config.get(section, "formatter", fallback="common"),
                "args": config.get(section, "args", fallback="(sys.stdout,)"),
                "delay": config.getboolean(section, "delay", fallback=False),
            }
    if handlers:
        logging_config["handlers"] = handlers
    
    return logging_config


def write_list_value(config: configparser.ConfigParser, section: str, option: str, values: List[str]):
    """Запись списка значений в конфигурацию с корректным форматированием"""
    if not values:
        return
    # Форматируем как список с отступом в 4 пробела - каждый элемент с новой строки
    # Используем raw=True при записи чтобы избежать экранирования
    values_str = "\n    " + "\n    ".join(str(v) for v in values)
    config.set(section, option, values_str)


def save_plugin_configs(config: configparser.ConfigParser, plugin_configs: Dict[str, Any]):
    """Сохранение конфигурации плагинов в ConfigParser"""
    
    # Blocklist
    if "blocklist" in plugin_configs and plugin_configs["blocklist"]:
        if not config.has_section("blocklist"):
            config.add_section("blocklist")
        bl = plugin_configs["blocklist"]
        if "packages" in bl and bl["packages"]:
            write_list_value(config, "blocklist", "packages", bl["packages"])
        if "releases" in bl and bl["releases"]:
            write_list_value(config, "blocklist", "releases", bl["releases"])
        if "platforms" in bl and bl["platforms"]:
            write_list_value(config, "blocklist", "platforms", bl["platforms"])
    
    # Allowlist
    if "allowlist" in plugin_configs and plugin_configs["allowlist"]:
        if not config.has_section("allowlist"):
            config.add_section("allowlist")
        al = plugin_configs["allowlist"]
        if "packages" in al and al["packages"]:
            write_list_value(config, "allowlist", "packages", al["packages"])
        if "releases" in al and al["releases"]:
            write_list_value(config, "allowlist", "releases", al["releases"])
    
    # Regex release file metadata
    if "regex_release_file_metadata" in plugin_configs and plugin_configs["regex_release_file_metadata"]:
        if not config.has_section("regex_release_file_metadata"):
            config.add_section("regex_release_file_metadata")
        regex = plugin_configs["regex_release_file_metadata"]
        if "any_release_file_packagetype" in regex and regex["any_release_file_packagetype"]:
            write_list_value(config, "regex_release_file_metadata", "any:release_file.packagetype", regex["any_release_file_packagetype"])
        if "any_release_file_python_version" in regex and regex["any_release_file_python_version"]:
            write_list_value(config, "regex_release_file_metadata", "any:release_file.python_version", regex["any_release_file_python_version"])
        if "any_release_file_platform" in regex and regex["any_release_file_platform"]:
            write_list_value(config, "regex_release_file_metadata", "any:release_file.platform", regex["any_release_file_platform"])
    
    # Latest release
    if "latest_release" in plugin_configs and plugin_configs["latest_release"]:
        if not config.has_section("latest_release"):
            config.add_section("latest_release")
        lr = plugin_configs["latest_release"]
        if "keep" in lr:
            config.set("latest_release", "keep", str(lr["keep"]))
        if "sort_by" in lr:
            config.set("latest_release", "sort_by", lr["sort_by"])
        if "prereleases" in lr:
            config.set("latest_release", "prereleases", str(lr["prereleases"]).lower())
    
    # Prerelease
    if "prerelease" in plugin_configs and plugin_configs["prerelease"]:
        if not config.has_section("prerelease"):
            config.add_section("prerelease")
        pr = plugin_configs["prerelease"]
        if "allow_prereleases" in pr and pr["allow_prereleases"]:
            write_list_value(config, "prerelease", "allow_prereleases", pr["allow_prereleases"])
    
    # Exclude requirements
    if "exclude_requirements" in plugin_configs and plugin_configs["exclude_requirements"]:
        if not config.has_section("exclude_requirements"):
            config.add_section("exclude_requirements")
        er = plugin_configs["exclude_requirements"]
        if "packages" in er and er["packages"]:
            write_list_value(config, "exclude_requirements", "packages", er["packages"])
    
    # Project extras
    if "project_extras" in plugin_configs and plugin_configs["project_extras"]:
        if not config.has_section("project_extras"):
            config.add_section("project_extras")
        pe = plugin_configs["project_extras"]
        if "include" in pe and pe["include"]:
            write_list_value(config, "project_extras", "include", pe["include"])
        if "exclude" in pe and pe["exclude"]:
            write_list_value(config, "project_extras", "exclude", pe["exclude"])
    
    # Version filter
    if "version_filter" in plugin_configs and plugin_configs["version_filter"]:
        if not config.has_section("version_filter"):
            config.add_section("version_filter")
        vf = plugin_configs["version_filter"]
        if "packages" in vf:
            for pkg in vf["packages"]:
                config.set("version_filter", pkg["package_name"], pkg["version_spec"])
    
    # Odoo
    if "odoo" in plugin_configs and plugin_configs["odoo"]:
        if not config.has_section("odoo"):
            config.add_section("odoo")
        odoo = plugin_configs["odoo"]
        if "allow_all" in odoo:
            config.set("odoo", "allow_all", str(odoo["allow_all"]).lower())
    
    # Pytorch
    if "pytorch" in plugin_configs and plugin_configs["pytorch"]:
        if not config.has_section("pytorch"):
            config.add_section("pytorch")
        pt = plugin_configs["pytorch"]
        if "cuda_versions" in pt and pt["cuda_versions"]:
            write_list_value(config, "pytorch", "cuda_versions", pt["cuda_versions"])
        if "python_versions" in pt and pt["python_versions"]:
            write_list_value(config, "pytorch", "python_versions", pt["python_versions"])


def save_logging_config(config: configparser.ConfigParser, logging_config: Dict[str, Any]):
    """Сохранение конфигурации логирования в ConfigParser"""
    
    # Keys
    if "loggers_keys" in logging_config:
        if not config.has_section("loggers"):
            config.add_section("loggers")
        config.set("loggers", "keys", logging_config["loggers_keys"])
    
    if "handlers_keys" in logging_config:
        if not config.has_section("handlers"):
            config.add_section("handlers")
        config.set("handlers", "keys", logging_config["handlers_keys"])
    
    if "formatters_keys" in logging_config:
        if not config.has_section("formatters"):
            config.add_section("formatters")
        config.set("formatters", "keys", logging_config["formatters_keys"])
    
    # Loggers
    if "loggers" in logging_config:
        for name, logger_cfg in logging_config["loggers"].items():
            section = f"logger_{name}"
            if not config.has_section(section):
                config.add_section(section)
            config.set(section, "level", logger_cfg.get("level", "NOTSET"))
            config.set(section, "handlers", logger_cfg.get("handlers", "root"))
            config.set(section, "propagate", str(logger_cfg.get("propagate", True)).lower())
            config.set(section, "qualname", logger_cfg.get("qualname", "bandersnatch"))
    
    # Formatters
    if "formatters" in logging_config:
        for name, fmt_cfg in logging_config["formatters"].items():
            section = f"formatter_{name}"
            if not config.has_section(section):
                config.add_section(section)
            config.set(section, "format", fmt_cfg.get("format", "%(asctime)s %(name)-12s: %(levelname)s %(message)s"))
            if fmt_cfg.get("datefmt"):
                config.set(section, "datefmt", fmt_cfg["datefmt"])
    
    # Handlers
    if "handlers" in logging_config:
        for name, hdl_cfg in logging_config["handlers"].items():
            section = f"handler_{name}"
            if not config.has_section(section):
                config.add_section(section)
            config.set(section, "class", hdl_cfg.get("class", "StreamHandler"))
            config.set(section, "level", hdl_cfg.get("level", "DEBUG"))
            config.set(section, "formatter", hdl_cfg.get("formatter", "common"))
            config.set(section, "args", hdl_cfg.get("args", "(sys.stdout,)"))
            config.set(section, "delay", str(hdl_cfg.get("delay", False)).lower())


@router.get("", response_model=ConfigResponse)
async def get_config(
    current_user: ActiveUser,
    db: AsyncSession = Depends(get_db),
):
    """Получить текущую конфигурацию"""
    config = parse_bandersnatch_config()
    
    # Mirror config - используем fallback для всех значений
    mirror_dict = {
        "directory": config.get("mirror", "directory", fallback="/srv/pypi/packages"),
        "master": config.get("mirror", "master", fallback="https://pypi.org"),
        "workers": config.getint("mirror", "workers", fallback=10),
        "timeout": config.getint("mirror", "timeout", fallback=45),
        "global_timeout": config.getint("mirror", "global-timeout", fallback=7200),
        "stop_on_error": config.getboolean("mirror", "stop-on-error", fallback=False),
        "hash_index": config.getboolean("mirror", "hash-index", fallback=False),
        "json_enabled": config.getboolean("mirror", "json", fallback=False),
        "diff_file": config.get("mirror", "diff-file", fallback="/srv/pypi/new-files"),
        "diff_append_epoch": config.getboolean("mirror", "diff-append-epoch", fallback=False),
        "log_config": config.get("mirror", "log-config", fallback="/conf/bandersnatch-log.conf"),
        "root_server": config.get("mirror", "root-server", fallback="https://pypi.org"),
        "hash_basename": config.getboolean("mirror", "hash-basename", fallback=False),
        "cleanup": config.getboolean("mirror", "cleanup", fallback=True),
        "release_files_only": config.getboolean("mirror", "release-files-only", fallback=False),
        "verify_root_hash": config.getboolean("mirror", "verify-root-hash", fallback=True),
    }
    
    # Proxy может быть None
    proxy_value = config.get("mirror", "proxy", fallback=None)
    if proxy_value:
        mirror_dict["proxy"] = proxy_value
    
    logger.debug("Mirror dict", mirror_dict=mirror_dict)
    
    try:
        mirror_config = BandersnatchConfig(**mirror_dict)
    except ValidationError as e:
        logger.error("Validation error creating BandersnatchConfig", errors=e.errors(), mirror_dict=mirror_dict)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Configuration validation failed: {e.errors()}"
        )
    except Exception as e:
        logger.error("Error creating BandersnatchConfig", error=str(e), mirror_dict=mirror_dict)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to parse configuration: {e}"
        )
    
    # Plugins
    plugins_section = config.get("plugins", "enabled", fallback="")
    enabled_plugins = [p.strip() for p in plugins_section.split() if p.strip()]
    plugin_config = PluginConfig(enabled=enabled_plugins)
    
    # Plugin configs - создаем только если есть данные
    plugin_configs = None
    plugin_configs_raw = get_plugin_configs_from_parser(config)
    logger.debug("plugin_configs_raw", raw_data=plugin_configs_raw)
    if plugin_configs_raw and any(v for v in plugin_configs_raw.values() if v):
        try:
            plugin_configs = PluginConfigs(**plugin_configs_raw)
            logger.debug("plugin_configs created successfully", plugin_configs=plugin_configs.model_dump())
        except ValidationError as e:
            logger.error("Validation error parsing plugin configs", errors=e.errors(), raw_data=plugin_configs_raw)
            plugin_configs = None
        except Exception as e:
            logger.error("Error parsing plugin configs", error=str(e), raw_data=plugin_configs_raw, exc_info=True)
            plugin_configs = None
    
    # Logging config - создаем только если есть данные
    logging_config = None
    logging_config_raw = get_logging_config_from_parser(config)
    logger.debug("logging_config_raw", raw_data=logging_config_raw)
    if logging_config_raw and any(v for v in logging_config_raw.values() if v):
        try:
            logging_config = LoggingConfig(**logging_config_raw)
            logger.debug("logging_config created successfully", logging_config=logging_config.model_dump())
        except ValidationError as e:
            logger.error("Validation error parsing logging config", errors=e.errors(), raw_data=logging_config_raw)
            logging_config = None
        except Exception as e:
            logger.error("Error parsing logging config", error=str(e), raw_data=logging_config_raw, exc_info=True)
            logging_config = None
    
    # Allowlist
    try:
        allowlist_result = await db.execute(select(AllowlistItemModel))
        allowlist = [
            AllowlistItem(
                id=str(item.id),
                package_name=item.package_name,
                version_constraint=item.version_constraint,
                created_at=item.created_at,
            )
            for item in allowlist_result.scalars().all()
        ]
    except Exception as e:
        logger.error("Error loading allowlist", error=str(e))
        allowlist = []
    
    # Blocklist
    try:
        blocklist_result = await db.execute(select(BlocklistItemModel))
        blocklist = [
            BlocklistItem(
                id=str(item.id),
                package_name=item.package_name,
                reason=item.reason,
                created_at=item.created_at,
            )
            for item in blocklist_result.scalars().all()
        ]
    except Exception as e:
        logger.error("Error loading blocklist", error=str(e))
        blocklist = []
    
    # Логирование перед созданием ConfigResponse
    response_data = {
        "mirror": mirror_config.model_dump(),
        "plugins": plugin_config.model_dump(),
        "allowlist": [a.model_dump() for a in allowlist],
        "blocklist": [b.model_dump() for b in blocklist],
        "plugin_configs": plugin_configs.model_dump() if plugin_configs else None,
        "logging": logging_config.model_dump() if logging_config else None,
    }
    logger.debug("config_response_data", response_data=response_data)
    
    try:
        response = ConfigResponse(
            mirror=mirror_config,
            plugins=plugin_config,
            allowlist=allowlist,
            blocklist=blocklist,
            plugin_configs=plugin_configs,
            logging=logging_config,
        )
        logger.info("config_retrieved_successfully", user_id=current_user.id)
        return response
    except ValidationError as e:
        logger.error("ConfigResponse validation failed", errors=e.errors(), response_data=response_data)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Response validation failed: {e.errors()}"
        )


@router.put("", response_model=ConfigResponse)
async def update_config(
    config_update: ConfigUpdate,
    request: Request,
    current_user: AdminUser,
    db: AsyncSession = Depends(get_db),
):
    """
    Обновить конфигурацию с полной валидацией (только admin)
    
    Перед сохранением выполняется комплексная валидация всех параметров.
    Используется атомарная запись с блокировкой для предотвращения race condition.
    """
    # Логирование начала операции
    logger.info(
        "config_update_started",
        user_id=current_user.id,
        username=current_user.username,
        ip=request.client.host if request.client else "unknown"
    )
    
    # Предварительная валидация перед сохранением (используем синхронную версию)
    errors = validate_config_sync(config_update)
    if errors:
        logger.warning(
            "config_validation_failed",
            user_id=current_user.id,
            errors=errors
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"errors": errors}
        )
    
    config = parse_bandersnatch_config()
    
    if config_update.mirror:
        if not config.has_section("mirror"):
            config.add_section("mirror")
        
        config.set("mirror", "directory", config_update.mirror.directory)
        config.set("mirror", "master", config_update.mirror.master)
        config.set("mirror", "workers", str(config_update.mirror.workers))
        config.set("mirror", "timeout", str(config_update.mirror.timeout))
        config.set("mirror", "global-timeout", str(config_update.mirror.global_timeout))
        config.set("mirror", "stop-on-error", "true" if config_update.mirror.stop_on_error else "false")
        config.set("mirror", "hash-index", "true" if config_update.mirror.hash_index else "false")
        config.set("mirror", "json", "true" if config_update.mirror.json_enabled else "false")
        config.set("mirror", "diff-file", config_update.mirror.diff_file)
        config.set("mirror", "diff-append-epoch", "true" if config_update.mirror.diff_append_epoch else "false")
        config.set("mirror", "log-config", config_update.mirror.log_config)
        config.set("mirror", "root-server", config_update.mirror.root_server)
        if config_update.mirror.proxy:
            config.set("mirror", "proxy", config_update.mirror.proxy)
        config.set("mirror", "hash-basename", "true" if config_update.mirror.hash_basename else "false")
        config.set("mirror", "cleanup", "true" if config_update.mirror.cleanup else "false")
        config.set("mirror", "release-files-only", "true" if config_update.mirror.release_files_only else "false")
        config.set("mirror", "verify-root-hash", "true" if config_update.mirror.verify_root_hash else "false")
    
    if config_update.plugins is not None:
        if not config.has_section("plugins"):
            config.add_section("plugins")
        
        if config_update.plugins.enabled:
            plugins_str = "\n    " + "\n    ".join(config_update.plugins.enabled)
            config.set("plugins", "enabled", plugins_str)
        else:
            config.set("plugins", "enabled", "")
    
    if config_update.plugin_configs:
        save_plugin_configs(config, config_update.plugin_configs.model_dump(exclude_none=True))
    
    if config_update.logging:
        save_logging_config(config, config_update.logging.model_dump(exclude_none=True))
    
    # Сохранение с атомарностью и блокировкой
    save_bandersnatch_config(config)
    
    # Логирование успешного сохранения
    logger.info(
        "config_updated",
        user_id=current_user.id,
        username=current_user.username
    )
    
    return await get_config(current_user, db)


@router.post("/validate", response_model=ValidationResponse)
async def validate_config(
    config_update: ConfigUpdate,
    current_user: AdminUser,
):
    """
    Валидировать конфигурацию с полной проверкой (только admin)
    
    Использует ConfigValidator для комплексной проверки всех параметров.
    """
    errors = []
    
    if config_update.mirror:
        # Используем валидатор для комплексной проверки
        mirror_dict = config_update.mirror.model_dump()
        mirror_errors = ConfigValidator.validate_mirror_config(mirror_dict)
        errors.extend(mirror_errors)
    
    if config_update.plugin_configs:
        # Валидация конфигурации плагинов
        plugin_errors = ConfigValidator.validate_plugin_configs(
            config_update.plugin_configs.model_dump(exclude_none=True)
        )
        errors.extend(plugin_errors)
    
    if config_update.logging:
        # Валидация конфигурации логирования
        logging_errors = ConfigValidator.validate_logging_config(
            config_update.logging.model_dump(exclude_none=True)
        )
        errors.extend(logging_errors)
    
    # Логирование результата валидации
    if errors:
        logger.warning(
            "config_validation_failed",
            user_id=current_user.id,
            errors=errors
        )
    else:
        logger.info(
            "config_validation_passed",
            user_id=current_user.id
        )
    
    return ValidationResponse(
        valid=len(errors) == 0,
        errors=errors,
    )


def validate_config_sync(config_update: ConfigUpdate) -> List[str]:
    """Синхронная версия валидации для использования в update_config"""
    errors = []
    
    if config_update.mirror:
        mirror_dict = config_update.mirror.model_dump()
        mirror_errors = ConfigValidator.validate_mirror_config(mirror_dict)
        errors.extend(mirror_errors)
    
    if config_update.plugin_configs:
        plugin_errors = ConfigValidator.validate_plugin_configs(
            config_update.plugin_configs.model_dump(exclude_none=True)
        )
        errors.extend(plugin_errors)
    
    if config_update.logging:
        logging_errors = ConfigValidator.validate_logging_config(
            config_update.logging.model_dump(exclude_none=True)
        )
        errors.extend(logging_errors)
    
    return errors


@router.get("/download")
async def download_config(
    current_user: ActiveUser,
):
    """Скачать файл конфигурации"""
    config_path = get_bandersnatch_config_file()
    
    with open(config_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    return StreamingResponse(
        io.BytesIO(content.encode('utf-8')),
        media_type="text/plain",
        headers={
            "Content-Disposition": "attachment; filename=bandersnatch.conf"
        }
    )


@router.get("/raw")
async def get_config_raw(
    current_user: ActiveUser,
):
    """Получить сырое содержимое файла конфигурации"""
    config_path = get_bandersnatch_config_file()
    
    with open(config_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    return {"content": content, "filename": "bandersnatch.conf"}


@router.get("/plugins", response_model=PluginListResponse)
async def get_available_plugins(
    current_user: ActiveUser,
):
    """Получить список доступных плагинов"""
    return PluginListResponse(plugins=AVAILABLE_PLUGINS)


@router.get("/plugins/{plugin_name}/schema")
async def get_plugin_schema(
    plugin_name: str,
    current_user: ActiveUser,
):
    """Получить схему конфигурации плагина"""
    for plugin in AVAILABLE_PLUGINS:
        if plugin.name == plugin_name:
            return plugin
    raise HTTPException(status_code=404, detail=f"Plugin {plugin_name} not found")


@router.get("/allowlist", response_model=List[AllowlistItem])
async def get_allowlist(
    current_user: ActiveUser,
    db: AsyncSession = Depends(get_db),
):
    """Получить allowlist"""
    result = await db.execute(select(AllowlistItemModel))
    items = result.scalars().all()
    
    return [
        AllowlistItem(
            id=str(item.id),
            package_name=item.package_name,
            version_constraint=item.version_constraint,
            created_at=item.created_at,
        )
        for item in items
    ]


@router.post("/allowlist", response_model=AllowlistItem, status_code=status.HTTP_201_CREATED)
async def add_to_allowlist(
    package_name: str,
    current_user: AdminUser,
    db: AsyncSession = Depends(get_db),
    version_constraint: str | None = None,
):
    """Добавить в allowlist (только admin)"""
    result = await db.execute(
        select(AllowlistItemModel).where(AllowlistItemModel.package_name == package_name)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Package already in allowlist",
        )
    
    item = AllowlistItemModel(
        package_name=package_name,
        version_constraint=version_constraint,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    
    return AllowlistItem(
        id=str(item.id),
        package_name=item.package_name,
        version_constraint=item.version_constraint,
        created_at=item.created_at,
    )


@router.delete("/allowlist/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_allowlist(
    item_id: str,
    current_user: AdminUser,
    db: AsyncSession = Depends(get_db),
):
    """Удалить из allowlist (только admin)"""
    result = await db.execute(select(AllowlistItemModel).where(AllowlistItemModel.id == item_id))
    item = result.scalar_one_or_none()
    
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Allowlist item not found",
        )
    
    await db.delete(item)
    await db.commit()
    
    return None


@router.get("/blocklist", response_model=List[BlocklistItem])
async def get_blocklist(
    current_user: ActiveUser,
    db: AsyncSession = Depends(get_db),
):
    """Получить blocklist"""
    result = await db.execute(select(BlocklistItemModel))
    items = result.scalars().all()
    
    return [
        BlocklistItem(
            id=str(item.id),
            package_name=item.package_name,
            reason=item.reason,
            created_at=item.created_at,
        )
        for item in items
    ]


@router.post("/blocklist", response_model=BlocklistItem, status_code=status.HTTP_201_CREATED)
async def add_to_blocklist(
    package_name: str,
    current_user: AdminUser,
    db: AsyncSession = Depends(get_db),
    reason: str | None = None,
):
    """Добавить в blocklist (только admin)"""
    result = await db.execute(
        select(BlocklistItemModel).where(BlocklistItemModel.package_name == package_name)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Package already in blocklist",
        )
    
    item = BlocklistItemModel(
        package_name=package_name,
        reason=reason,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    
    return BlocklistItem(
        id=str(item.id),
        package_name=item.package_name,
        reason=item.reason,
        created_at=item.created_at,
    )


@router.delete("/blocklist/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_blocklist(
    item_id: str,
    current_user: AdminUser,
    db: AsyncSession = Depends(get_db),
):
    """Удалить из blocklist (только admin)"""
    result = await db.execute(select(BlocklistItemModel).where(BlocklistItemModel.id == item_id))
    item = result.scalar_one_or_none()
    
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Blocklist item not found",
        )
    
    await db.delete(item)
    await db.commit()
    
    return None
