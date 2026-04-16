"""
Валидаторы конфигурации Bandersnatch

Модуль содержит функции для комплексной валидации конфигурации
согласно официальной документации Bandersnatch.
"""
import re
from typing import List, Tuple, Dict, Any
from pathlib import Path
from urllib.parse import urlparse

# Константы валидации
WORKERS_MIN = 1
WORKERS_MAX = 50
TIMEOUT_MIN = 10
TIMEOUT_MAX = 300
GLOBAL_TIMEOUT_MIN = 60
GLOBAL_TIMEOUT_MAX = 86400
KEEP_VERSIONS_MIN = 1
KEEP_VERSIONS_MAX = 100

# PEP 508 regex для имен пакетов
# https://peps.python.org/pep-0508/
PEP508_PATTERN = re.compile(
    r'^[a-zA-Z0-9]'                    # Начинается с буквы или цифры
    r'(?:[a-zA-Z0-9._-]*[a-zA-Z0-9])?' # Содержит буквы, цифры, точки, подчеркивания, дефисы
    r'$|^[a-zA-Z0-9]$'                 # Или одиночный символ
)

# Regex для версий Python
PYTHON_VERSION_PATTERN = re.compile(r'^[0-9]+\.[0-9]+$')

# Regex для CUDA версий
CUDA_VERSION_PATTERN = re.compile(r'^[0-9]+\.[0-9]+$')

# Regex для packagetype
VALID_PACKAGETYPES = {'sdist', 'bdist_wheel', 'bdist_egg', 'bdist_dumb', 'bdist_msi', 'bdist_wininst'}

# Regex для платформ
VALID_PLATFORMS = {'any', 'linux', 'linux_x86_64', 'linux_aarch64', 'win32', 'win_amd64', 
                   'macosx_10_9', 'macosx_11_0', 'macosx_12_0'}


class ConfigValidator:
    """
    Валидатор конфигурации Bandersnatch
    
    Предоставляет статические методы для валидации различных секций
    конфигурационного файла согласно официальной документации.
    """
    
    @staticmethod
    def validate_pep508_name(name: str) -> Tuple[bool, str]:
        """
        Валидация имени пакета по PEP 508
        
        Args:
            name: Имя пакета для валидации
            
        Returns:
            Tuple[bool, str]: (успех, сообщение об ошибке)
            
        Examples:
            >>> ConfigValidator.validate_pep508_name("requests")
            (True, "")
            >>> ConfigValidator.validate_pep508_name("invalid name")
            (False, "Invalid package name: invalid name")
        """
        if not name:
            return False, "Package name is empty"
        if not name.strip():
            return False, "Package name contains only whitespace"
        if not PEP508_PATTERN.match(name.strip()):
            return False, f"Invalid package name: {name}"
        return True, ""
    
    @staticmethod
    def validate_url(url: str, require_pypi: bool = True) -> Tuple[bool, str]:
        """
        Валидация URL
        
        Args:
            url: URL для валидации
            require_pypi: Требовать наличие 'pypi' в домене
            
        Returns:
            Tuple[bool, str]: (успех, сообщение об ошибке)
        """
        if not url:
            return False, "URL is empty"
        if not url.strip():
            return False, "URL contains only whitespace"
        
        try:
            result = urlparse(url.strip())
            
            # Проверка схемы
            if result.scheme not in ('http', 'https'):
                return False, "URL must use HTTP or HTTPS scheme"
            
            # Проверка наличия домена
            if not result.netloc:
                return False, "URL must have a network location (domain)"
            
            # Проверка наличия pypi в домене (если требуется)
            if require_pypi and 'pypi' not in result.netloc.lower():
                return False, "URL must contain 'pypi' in domain"
            
            return True, ""
        except Exception as e:
            return False, f"Invalid URL format: {e}"
    
    @staticmethod
    def validate_path(path: str, allow_relative: bool = False) -> Tuple[bool, str]:
        """
        Валидация пути к файлу или директории
        
        Args:
            path: Путь для валидации
            allow_relative: Разрешить относительные пути
            
        Returns:
            Tuple[bool, str]: (успех, сообщение об ошибке)
        """
        if not path:
            return False, "Path is empty"
        if not path.strip():
            return False, "Path contains only whitespace"
        
        path_stripped = path.strip()
        
        # Проверка на path traversal
        if '..' in path_stripped:
            return False, "Path traversal sequences (..) are not allowed"
        
        # Проверка на абсолютный путь (если требуется)
        if not allow_relative and not path_stripped.startswith('/'):
            # Для Windows путей
            if not (len(path_stripped) > 1 and path_stripped[1] == ':'):
                return False, "Path must be absolute"
        
        try:
            Path(path_stripped).resolve()
            return True, ""
        except Exception as e:
            return False, f"Invalid path: {e}"
    
    @staticmethod
    def validate_integer(value: int, min_val: int, max_val: int, field_name: str) -> Tuple[bool, str]:
        """
        Валидация целочисленного значения в диапазоне
        
        Args:
            value: Значение для валидации
            min_val: Минимальное допустимое значение
            max_val: Максимальное допустимое значение
            field_name: Имя поля для сообщения об ошибке
            
        Returns:
            Tuple[bool, str]: (успех, сообщение об ошибке)
        """
        if value < min_val or value > max_val:
            return False, f"{field_name} must be between {min_val} and {max_val} (got {value})"
        return True, ""
    
    @staticmethod
    def validate_boolean(value: Any, field_name: str) -> Tuple[bool, str]:
        """
        Валидация булевого значения
        
        Args:
            value: Значение для валидации
            field_name: Имя поля для сообщения об ошибке
            
        Returns:
            Tuple[bool, str]: (успех, сообщение об ошибке)
        """
        if not isinstance(value, bool):
            return False, f"{field_name} must be a boolean value"
        return True, ""
    
    @staticmethod
    def validate_handler_args(args: str) -> Tuple[bool, str]:
        """
        Валидация аргументов обработчика логов
        
        Args:
            args: Строка аргументов в Python синтаксисе
            
        Returns:
            Tuple[bool, str]: (успех, сообщение об ошибке)
        """
        if not args:
            return False, "Handler args is empty"
        
        args_stripped = args.strip()
        
        # Безопасные паттерны для аргументов
        safe_patterns = [
            r'^\(sys\.stdout,\)$',
            r'^\(sys\.stderr,\)$',
            r'^\(\'[a-zA-Z0-9_./\\-]+\',?\)$',
            r'^\([0-9]+,\)$',
            r'^\(\)$',
            r'^\(\'[a-zA-Z0-9_./\\-]+\', *[\'a-z]+\)$',  # mode аргумент
        ]
        
        for pattern in safe_patterns:
            if re.match(pattern, args_stripped):
                return True, ""
        
        return False, f"Invalid handler args format: {args}"
    
    @staticmethod
    def validate_log_level(level: str) -> Tuple[bool, str]:
        """
        Валидация уровня логирования
        
        Args:
            level: Уровень логирования
            
        Returns:
            Tuple[bool, str]: (успех, сообщение об ошибке)
        """
        valid_levels = {'DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL', 'NOTSET'}
        
        if not level:
            return False, "Log level is empty"
        
        level_upper = level.strip().upper()
        
        if level_upper not in valid_levels:
            return False, f"Invalid log level: {level}. Must be one of: {', '.join(valid_levels)}"
        
        return True, ""
    
    @staticmethod
    def validate_handler_class(class_name: str) -> Tuple[bool, str]:
        """
        Валидация класса обработчика логов
        
        Args:
            class_name: Имя класса обработчика
            
        Returns:
            Tuple[bool, str]: (успех, сообщение об ошибке)
        """
        valid_classes = {
            'StreamHandler',
            'FileHandler',
            'RotatingFileHandler',
            'TimedRotatingFileHandler',
            'WatchedFileHandler',
            'NullHandler',
        }
        
        if not class_name:
            return False, "Handler class is empty"
        
        if class_name.strip() not in valid_classes:
            return False, f"Invalid handler class: {class_name}. Must be one of: {', '.join(valid_classes)}"
        
        return True, ""
    
    @staticmethod
    def validate_packagetype(packagetype: str) -> Tuple[bool, str]:
        """
        Валидация типа пакета
        
        Args:
            packagetype: Тип пакета (sdist, bdist_wheel, etc.)
            
        Returns:
            Tuple[bool, str]: (успех, сообщение об ошибке)
        """
        if not packagetype:
            return False, "Packagetype is empty"
        
        if packagetype.strip() not in VALID_PACKAGETYPES:
            return False, f"Invalid packagetype: {packagetype}. Must be one of: {', '.join(VALID_PACKAGETYPES)}"
        
        return True, ""
    
    @staticmethod
    def validate_python_version(version: str) -> Tuple[bool, str]:
        """
        Валидация версии Python
        
        Args:
            version: Версия Python (например, "3.9")
            
        Returns:
            Tuple[bool, str]: (успех, сообщение об ошибке)
        """
        if not version:
            return False, "Python version is empty"
        
        if not PYTHON_VERSION_PATTERN.match(version.strip()):
            return False, f"Invalid Python version format: {version}. Expected format: X.Y (e.g., 3.9)"
        
        return True, ""
    
    @staticmethod
    def validate_cuda_version(version: str) -> Tuple[bool, str]:
        """
        Валидация версии CUDA
        
        Args:
            version: Версия CUDA (например, "11.8")
            
        Returns:
            Tuple[bool, str]: (успех, сообщение об ошибке)
        """
        if not version:
            return False, "CUDA version is empty"
        
        if not CUDA_VERSION_PATTERN.match(version.strip()):
            return False, f"Invalid CUDA version format: {version}. Expected format: X.Y (e.g., 11.8)"
        
        return True, ""
    
    @staticmethod
    def validate_sort_by(sort_by: str) -> Tuple[bool, str]:
        """
        Валидация критерия сортировки для latest_release
        
        Args:
            sort_by: Критерий сортировки ('version' или 'time')
            
        Returns:
            Tuple[bool, str]: (успех, сообщение об ошибке)
        """
        valid_sort_options = {'version', 'time'}
        
        if not sort_by:
            return False, "Sort by is empty"
        
        if sort_by.strip() not in valid_sort_options:
            return False, f"Invalid sort_by value: {sort_by}. Must be 'version' or 'time'"
        
        return True, ""
    
    @staticmethod
    def validate_mirror_config(mirror: Dict[str, Any]) -> List[str]:
        """
        Комплексная валидация секции mirror
        
        Args:
            mirror: Словарь с параметрами секции mirror
            
        Returns:
            List[str]: Список ошибок валидации
        """
        errors = []
        
        # Directory validation
        valid, msg = ConfigValidator.validate_path(mirror.get('directory', ''))
        if not valid:
            errors.append(f"directory: {msg}")
        
        # Master URL validation
        valid, msg = ConfigValidator.validate_url(mirror.get('master', ''), require_pypi=True)
        if not valid:
            errors.append(f"master: {msg}")
        
        # Workers validation
        workers = mirror.get('workers', 10)
        valid, msg = ConfigValidator.validate_integer(workers, WORKERS_MIN, WORKERS_MAX, "workers")
        if not valid:
            errors.append(msg)
        
        # Timeout validation
        timeout = mirror.get('timeout', 45)
        valid, msg = ConfigValidator.validate_integer(timeout, TIMEOUT_MIN, TIMEOUT_MAX, "timeout")
        if not valid:
            errors.append(msg)
        
        # Global timeout validation
        global_timeout = mirror.get('global_timeout', 7200)
        valid, msg = ConfigValidator.validate_integer(global_timeout, GLOBAL_TIMEOUT_MIN, GLOBAL_TIMEOUT_MAX, "global_timeout")
        if not valid:
            errors.append(msg)
        
        # Cross-field validation: workers * timeout should not exceed global-timeout
        if workers * timeout > global_timeout * 1.5:
            errors.append(
                f"workers × timeout ({workers} × {timeout} = {workers * timeout}) "
                f"should not exceed 1.5 × global-timeout ({int(global_timeout * 1.5)})"
            )
        
        # Root server validation (optional, не требуем pypi)
        root_server = mirror.get('root_server', '')
        if root_server:
            valid, msg = ConfigValidator.validate_url(root_server, require_pypi=False)
            if not valid:
                errors.append(f"root-server: {msg}")
        
        # Proxy validation (optional)
        proxy = mirror.get('proxy', '')
        if proxy:
            valid, msg = ConfigValidator.validate_url(proxy, require_pypi=False)
            if not valid:
                errors.append(f"proxy: {msg}")
        
        # Boolean fields validation
        for field in ['stop_on_error', 'hash_index', 'json_enabled', 'diff_append_epoch',
                      'hash_basename', 'cleanup', 'release_files_only', 'verify_root_hash']:
            value = mirror.get(field)
            if value is not None and not isinstance(value, bool):
                errors.append(f"{field}: must be a boolean value")
        
        return errors
    
    @staticmethod
    def validate_plugin_configs(plugin_configs: Dict[str, Any]) -> List[str]:
        """
        Комплексная валидация конфигурации плагинов
        
        Args:
            plugin_configs: Словарь с конфигурацией плагинов
            
        Returns:
            List[str]: Список ошибок валидации
        """
        errors = []
        
        # Валидация allowlist
        if 'allowlist' in plugin_configs and plugin_configs['allowlist']:
            allowlist = plugin_configs['allowlist']
            if 'packages' in allowlist:
                for pkg in allowlist['packages']:
                    valid, msg = ConfigValidator.validate_pep508_name(pkg)
                    if not valid:
                        errors.append(f"allowlist.packages: {msg}")
        
        # Валидация blocklist
        if 'blocklist' in plugin_configs and plugin_configs['blocklist']:
            blocklist = plugin_configs['blocklist']
            if 'packages' in blocklist:
                for pkg in blocklist['packages']:
                    valid, msg = ConfigValidator.validate_pep508_name(pkg)
                    if not valid:
                        errors.append(f"blocklist.packages: {msg}")
        
        # Взаимоисключение: allowlist и blocklist не могут быть одновременно заполнены
        allowlist_pkgs = plugin_configs.get('allowlist', {}).get('packages', []) if plugin_configs.get('allowlist') else []
        blocklist_pkgs = plugin_configs.get('blocklist', {}).get('packages', []) if plugin_configs.get('blocklist') else []
        
        if allowlist_pkgs and blocklist_pkgs:
            errors.append("allowlist.packages and blocklist.packages cannot both have values (mutually exclusive)")
        
        # Валидация latest_release
        if 'latest_release' in plugin_configs and plugin_configs['latest_release']:
            latest = plugin_configs['latest_release']
            
            keep = latest.get('keep', 1)
            valid, msg = ConfigValidator.validate_integer(keep, KEEP_VERSIONS_MIN, KEEP_VERSIONS_MAX, "latest_release.keep")
            if not valid:
                errors.append(msg)
            
            sort_by = latest.get('sort_by', 'version')
            valid, msg = ConfigValidator.validate_sort_by(sort_by)
            if not valid:
                errors.append(msg)
        
        # Валидация regex_release_file_metadata
        if 'regex_release_file_metadata' in plugin_configs and plugin_configs['regex_release_file_metadata']:
            regex = plugin_configs['regex_release_file_metadata']
            
            if 'any_release_file_packagetype' in regex:
                for pt in regex['any_release_file_packagetype']:
                    valid, msg = ConfigValidator.validate_packagetype(pt)
                    if not valid:
                        errors.append(f"regex_release_file_metadata.packagetype: {msg}")
            
            if 'any_release_file_python_version' in regex:
                for ver in regex['any_release_file_python_version']:
                    valid, msg = ConfigValidator.validate_python_version(ver)
                    if not valid:
                        errors.append(f"regex_release_file_metadata.python_version: {msg}")
        
        # Валидация pytorch
        if 'pytorch' in plugin_configs and plugin_configs['pytorch']:
            pytorch = plugin_configs['pytorch']
            
            if 'cuda_versions' in pytorch:
                for ver in pytorch['cuda_versions']:
                    valid, msg = ConfigValidator.validate_cuda_version(ver)
                    if not valid:
                        errors.append(f"pytorch.cuda_versions: {msg}")
            
            if 'python_versions' in pytorch:
                for ver in pytorch['python_versions']:
                    valid, msg = ConfigValidator.validate_python_version(ver)
                    if not valid:
                        errors.append(f"pytorch.python_versions: {msg}")
        
        # Валидация version_filter
        if 'version_filter' in plugin_configs and plugin_configs['version_filter']:
            vf = plugin_configs['version_filter']
            
            if 'packages' in vf:
                for pkg_item in vf['packages']:
                    pkg_name = pkg_item.get('package_name', '')
                    valid, msg = ConfigValidator.validate_pep508_name(pkg_name)
                    if not valid:
                        errors.append(f"version_filter.package_name: {msg}")
                    
                    version_spec = pkg_item.get('version_spec', '')
                    if not version_spec:
                        errors.append("version_filter.version_spec: cannot be empty")
        
        return errors
    
    @staticmethod
    def validate_logging_config(logging_config: Dict[str, Any]) -> List[str]:
        """
        Комплексная валидация конфигурации логирования
        
        Args:
            logging_config: Словарь с конфигурацией логирования
            
        Returns:
            List[str]: Список ошибок валидации
        """
        errors = []
        
        # Валидация keys
        for key_field in ['loggers_keys', 'handlers_keys', 'formatters_keys']:
            value = logging_config.get(key_field, '')
            if not value or not value.strip():
                errors.append(f"{key_field}: cannot be empty")
        
        # Валидация логгеров
        if 'loggers' in logging_config:
            for name, logger_cfg in logging_config['loggers'].items():
                if 'level' in logger_cfg:
                    valid, msg = ConfigValidator.validate_log_level(logger_cfg['level'])
                    if not valid:
                        errors.append(f"logger.{name}.level: {msg}")
        
        # Валидация хендлеров
        if 'handlers' in logging_config:
            for name, handler_cfg in logging_config['handlers'].items():
                if 'class' in handler_cfg:
                    valid, msg = ConfigValidator.validate_handler_class(handler_cfg['class'])
                    if not valid:
                        errors.append(f"handler.{name}.class: {msg}")
                
                if 'level' in handler_cfg:
                    valid, msg = ConfigValidator.validate_log_level(handler_cfg['level'])
                    if not valid:
                        errors.append(f"handler.{name}.level: {msg}")
                
                if 'args' in handler_cfg:
                    valid, msg = ConfigValidator.validate_handler_args(handler_cfg['args'])
                    if not valid:
                        errors.append(f"handler.{name}.args: {msg}")
        
        return errors
    
    @staticmethod
    def validate_full_config(
        mirror: Dict[str, Any] = None,
        plugin_configs: Dict[str, Any] = None,
        logging_config: Dict[str, Any] = None
    ) -> List[str]:
        """
        Комплексная валидация полной конфигурации
        
        Args:
            mirror: Конфигурация секции mirror
            plugin_configs: Конфигурация плагинов
            logging_config: Конфигурация логирования
            
        Returns:
            List[str]: Список всех ошибок валидации
        """
        all_errors = []
        
        if mirror:
            all_errors.extend(ConfigValidator.validate_mirror_config(mirror))
        
        if plugin_configs:
            all_errors.extend(ConfigValidator.validate_plugin_configs(plugin_configs))
        
        if logging_config:
            all_errors.extend(ConfigValidator.validate_logging_config(logging_config))
        
        return all_errors
