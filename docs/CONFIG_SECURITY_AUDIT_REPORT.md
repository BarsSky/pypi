# Отчет по аудиту безопасности и качества кода конфигурации Bandersnatch

## Обзор

Данный отчет содержит результаты комплексного аудита кода, управляющего конфигурационным файлом Bandersnatch в веб-интерфейсе. Аудит проведен согласно официальной документации Bandersnatch и лучшим практикам разработки.

**Дата аудита:** 2026-04-16  
**Аудитор:** Roo (Senior Python Developer)  
**Область аудита:** Конфигурационный модуль веб-интерфейса Bandersnatch

---

## 1. Критические уязвимости безопасности (CRITICAL)

### 1.1. Отсутствие валидации путей к файловой системе (Path Traversal)

**Файл:** [`backend/app/routers/config.py`](backend/app/routers/config.py:33)  
**Уровень:** CRITICAL  
**CWE:** CWE-22 (Improper Limitation of a Pathname to a Restricted Directory)

**Проблема:**
```python
def parse_bandersnatch_config(config_path: str = settings.BANDERSNATCH_CONFIG_PATH):
    path = Path(config_path)
    if path.exists():
        with open(path, 'r', encoding='utf-8') as f:
            config.read_file(f)
```

Функция принимает путь к конфигурационному файлу без какой-либо валидации. Злоумышленник может использовать последовательности `../` для чтения произвольных файлов системы.

**Возможная атака:**
```python
# Злоумышленник может указать путь:
config_path = "../../../etc/passwd"
# или для Windows:
config_path = "../../../Windows/System32/drivers/etc/hosts"
```

**Рекомендация:**
1. Реализовать строгую валидацию путей
2. Использовать `resolve()` для получения абсолютного пути
3. Проверять, что путь находится в разрешенной директории
4. Запретить символы `..` в путях

**Исправление:**
```python
from pathlib import Path
import os

def validate_config_path(config_path: str, allowed_base: str) -> Path:
    """Валидация пути конфигурации"""
    # Получаем абсолютный путь
    path = Path(config_path).resolve()
    allowed_base_path = Path(allowed_base).resolve()
    
    # Проверяем, что путь начинается с разрешенной директории
    try:
        path.relative_to(allowed_base_path)
    except ValueError:
        raise ValueError(f"Path {config_path} is outside allowed directory {allowed_base}")
    
    # Проверяем на наличие символов path traversal
    if '..' in config_path:
        raise ValueError("Path traversal sequences are not allowed")
    
    return path
```

---

### 1.2. Инъекция через аргументы обработчиков логов (Code Injection)

**Файл:** [`backend/app/routers/config.py`](backend/app/routers/config.py:501)  
**Уровень:** CRITICAL  
**CWE:** CWE-94 (Improper Control of Generation of Code)

**Проблема:**
```python
config.set(section, "args", hdl_cfg.get("args", "(sys.stdout,)"))
```

Значение `args` записывается напрямую в конфигурационный файл без валидации. При последующем чтении конфигурации Python может выполнить произвольный код.

**Возможная атака:**
```python
# Злоумышленник устанавливает:
args = "__import__('os').system('rm -rf /')"
```

**Рекомендация:**
1. Валидировать формат аргументов через regex
2. Разрешить только безопасные значения
3. Использовать whitelist допустимых значений

**Исправление:**
```python
import re

def validate_handler_args(args: str) -> bool:
    """Валидация аргументов обработчика"""
    # Разрешаем только безопасные паттерны
    safe_patterns = [
        r'^\(sys\.stdout,\)$',
        r'^\(sys\.stderr,\)$',
        r'^\(\'[a-zA-Z0-9_./-]+\',?\)$',
        r'^\([0-9]+,\)$',
    ]
    
    for pattern in safe_patterns:
        if re.match(pattern, args):
            return True
    return False
```

---

### 1.3. Отсутствие CSRF защиты для критических операций

**Файл:** [`backend/app/routers/config.py`](backend/app/routers/config.py:608)  
**Уровень:** HIGH  
**CWE:** CWE-352 (Cross-Site Request Forgery)

**Проблема:**
```python
@router.put("", response_model=ConfigResponse)
async def update_config(
    config_update: ConfigUpdate,
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
```

Операция обновления конфигурации не имеет CSRF-токена. При наличии XSS уязвимости или через другой вектор атаки, злоумышленник может изменить конфигурацию.

**Рекомендация:**
1. Добавить CSRF-токены для всех mutating операций
2. Использовать `SameSite=Strict` для cookies
3. Проверять Origin и Referer заголовки

---

### 1.4. Слабый секретный ключ по умолчанию

**Файл:** [`backend/app/config.py`](backend/app/config.py:22)  
**Уровень:** CRITICAL  
**CWE:** CWE-798 (Use of Hard-coded Credentials)

**Проблема:**
```python
SECRET_KEY: str = "your-secret-key-change-in-production"
```

Значение по умолчанию используется в production, что позволяет злоумышленникам подделывать JWT токены.

**Рекомендация:**
1. Требовать установку SECRET_KEY через environment variable
2. Генерировать случайный ключ при первом запуске
3. Валидировать сложность ключа

**Исправление:**
```python
import secrets
import os

class Settings(BaseSettings):
    SECRET_KEY: str = Field(default_factory=lambda: os.getenv("SECRET_KEY"))
    
    @validator('SECRET_KEY')
    def validate_secret_key(cls, v):
        if not v or v == "your-secret-key-change-in-production":
            raise ValueError("SECRET_KEY must be set via environment variable")
        if len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")
        return v
```

---

## 2. Серьезные проблемы (HIGH)

### 2.1. Неполная валидация конфигурации

**Файл:** [`backend/app/routers/config.py`](backend/app/routers/config.py:665)  
**Уровень:** HIGH  
**CWE:** CWE-20 (Improper Input Validation)

**Проблема:**
```python
@router.post("/validate", response_model=ValidationResponse)
async def validate_config(
    config_update: ConfigUpdate,
    current_user: User = Depends(AdminUser),
):
    errors = []
    
    if config_update.mirror:
        if not config_update.mirror.directory or len(config_update.mirror.directory) < 1:
            errors.append("directory is required")
        if "pypi.org" not in config_update.mirror.master:
            errors.append("master must be a PyPI URL")
```

**Недостатки:**
1. Нет проверки формата URL (только наличие "pypi.org")
2. Нет валидации путей на безопасность
3. Нет проверки cross-field зависимостей
4. Нет валидации имен пакетов по PEP 508
5. Нет проверки диапазонов для всех числовых полей

**Исправление:**
```python
import re
from urllib.parse import urlparse

# PEP 508 regex для имен пакетов
PEP508_PATTERN = re.compile(r'^[a-zA-Z0-9]([a-zA-Z0-9._-]*[a-zA-Z0-9])?$|^[a-zA-Z0-9]$')

def validate_pep508_name(name: str) -> bool:
    """Валидация имени пакета по PEP 508"""
    return bool(PEP508_PATTERN.match(name))

def validate_url(url: str, require_pypi: bool = True) -> bool:
    """Валидация URL"""
    try:
        result = urlparse(url)
        if result.scheme not in ('http', 'https'):
            return False
        if not result.netloc:
            return False
        if require_pypi and 'pypi' not in result.netloc:
            return False
        return True
    except Exception:
        return False

def validate_path_safety(path: str) -> bool:
    """Проверка безопасности пути"""
    if '..' in path:
        return False
    if path.startswith('/'):
        return True
    return False

@router.post("/validate", response_model=ValidationResponse)
async def validate_config(
    config_update: ConfigUpdate,
    current_user: User = Depends(AdminUser),
):
    errors = []
    
    if config_update.mirror:
        # Directory validation
        if not config_update.mirror.directory:
            errors.append("directory is required")
        elif not validate_path_safety(config_update.mirror.directory):
            errors.append("directory contains unsafe path sequences")
        
        # Master URL validation
        if not config_update.mirror.master:
            errors.append("master URL is required")
        elif not validate_url(config_update.mirror.master):
            errors.append("master must be a valid HTTP/HTTPS URL")
        
        # Workers validation
        if config_update.mirror.workers < 1 or config_update.mirror.workers > 50:
            errors.append("workers must be between 1 and 50")
        
        # Timeout validation
        if config_update.mirror.timeout < 10 or config_update.mirror.timeout > 300:
            errors.append("timeout must be between 10 and 300")
        
        # Global timeout validation
        if config_update.mirror.global_timeout < 60 or config_update.mirror.global_timeout > 86400:
            errors.append("global-timeout must be between 60 and 86400")
        
        # Cross-field validation: workers * timeout should not exceed global-timeout
        if (config_update.mirror.workers * config_update.mirror.timeout > 
            config_update.mirror.global_timeout * 1.5):
            errors.append("workers × timeout should not exceed 1.5 × global-timeout")
    
    # Plugin config validation
    if config_update.plugin_configs:
        # Validate allowlist packages
        if config_update.plugin_configs.allowlist:
            for pkg in config_update.plugin_configs.allowlist.packages:
                if not validate_pep508_name(pkg):
                    errors.append(f"Invalid package name in allowlist: {pkg}")
        
        # Validate blocklist packages
        if config_update.plugin_configs.blocklist:
            for pkg in config_update.plugin_configs.blocklist.packages:
                if not validate_pep508_name(pkg):
                    errors.append(f"Invalid package name in blocklist: {pkg}")
        
        # Mutual exclusion: allowlist and blocklist cannot both have packages
        if (config_update.plugin_configs.allowlist?.packages and 
            config_update.plugin_configs.blocklist?.packages):
            errors.append("allowlist and blocklist cannot both have packages")
    
    return ValidationResponse(
        valid=len(errors) == 0,
        errors=errors,
    )
```

---

### 2.2. Неправильная обработка многострочных значений в конфиге

**Файл:** [`backend/app/routers/config.py`](backend/app/routers/config.py:83)  
**Уровень:** HIGH  
**CWE:** CWE-20 (Improper Input Validation)

**Проблема:**
```python
def save_bandersnatch_config(config: configparser.ConfigParser, config_path: str):
    buffer = io.StringIO()
    config.write(buffer)
    content = buffer.getvalue()
    buffer.close()
    
    # Пост-обработка для корректного форматирования
    lines = content.split('\n')
    formatted_lines = []
    
    for i, line in enumerate(lines):
        if line.startswith('    ') and not line.startswith('        '):
            formatted_lines.append('    ' + line.lstrip())
```

**Проблемы:**
1. Ручная пост-обработка может повредить данные
2. Нет обработки специальных символов в значениях
3. Может привести к потере данных при сохранении

**Исправление:**
```python
def save_bandersnatch_config(config: configparser.ConfigParser, config_path: str):
    """Сохранение конфигурации с корректным форматированием"""
    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    # Временный файл для атомарной записи
    temp_path = path.with_suffix('.tmp')
    
    try:
        with open(temp_path, 'w', encoding='utf-8') as f:
            # Пишем заголовок
            f.write("# Bandersnatch Configuration\n")
            f.write("# Generated by Bandersnatch Web Service\n")
            f.write("# DO NOT EDIT MANUALLY - Use the web interface\n\n")
            
            # Сохраняем конфигурацию
            config.write(f)
        
        # Атомарная замена файла
        temp_path.replace(path)
        
    except Exception as e:
        # Очистка временного файла при ошибке
        if temp_path.exists():
            temp_path.unlink()
        raise RuntimeError(f"Failed to save config: {e}")
```

---

### 2.3. Отсутствие атомарности при записи конфигурации

**Файл:** [`backend/app/routers/config.py`](backend/app/routers/config.py:115)  
**Уровень:** HIGH  
**CWE:** CWE-829 (Inclusion of Functionality from Untrusted Control Sphere)

**Проблема:**
```python
final_content = '\n'.join(formatted_lines)

with open(path, 'w', encoding='utf-8') as f:
    f.write(final_content)
```

При сбое питания или ошибке во время записи файл конфигурации может быть поврежден.

**Рекомендация:**
1. Использовать временный файл с атомарной заменой
2. Создавать резервную копию перед записью
3. Проверять целостность после записи

---

### 2.4. XSS уязвимость в frontend при отображении ошибок

**Файл:** [`frontend/src/pages/Config.tsx`](frontend/src/pages/Config.tsx:480)  
**Уровень:** HIGH  
**CWE:** CWE-79 (Improper Neutralization of Input During Web Page Generation)

**Проблема:**
```typescript
setSnackbar({ open: true, message: error?.response?.data?.detail || 'Failed to save configuration', severity: 'error' })
```

Сообщение об ошибке от сервера отображается без экранирования, что позволяет выполнить XSS атаку.

**Исправление:**
```typescript
// Функция для экранирования HTML
const escapeHtml = (text: string): string => {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
};

// Использование
setSnackbar({ 
  open: true, 
  message: escapeHtml(error?.response?.data?.detail) || 'Failed to save configuration', 
  severity: 'error' 
})
```

---

## 3. Средние проблемы (MEDIUM)

### 3.1. Неправильная обработка исключений

**Файл:** [`backend/app/routers/config.py`](backend/app/routers/config.py:543)  
**Уровень:** MEDIUM  
**CWE:** CWE-703 (Improper Check or Handling of Exceptional Conditions)

**Проблема:**
```python
try:
    mirror_config = BandersnatchConfig(**mirror_dict)
except Exception as e:
    logger.error(f"Error creating BandersnatchConfig: {e}")
    raise
```

**Проблемы:**
1. Ловится `Exception` без специфики
2. Нет обработки конкретных типов ошибок
3. Логирование не содержит контекста

**Исправление:**
```python
from pydantic import ValidationError

try:
    mirror_config = BandersnatchConfig(**mirror_dict)
except ValidationError as e:
    logger.error(
        f"Validation error creating BandersnatchConfig: {e.errors()}",
        extra={"mirror_dict": mirror_dict}
    )
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Configuration validation failed: {e.errors()}"
    )
except ValueError as e:
    logger.error(
        f"Value error creating BandersnatchConfig: {e}",
        extra={"mirror_dict": mirror_dict}
    )
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Invalid configuration value: {e}"
    )
```

---

### 3.2. Отсутствие проверки прав доступа к файлам

**Файл:** [`backend/app/routers/config.py`](backend/app/routers/config.py:39)  
**Уровень:** MEDIUM  
**CWE:** CWE-732 (Incorrect Permission Assignment for Critical Resource)

**Проблема:**
```python
if path.exists():
    with open(path, 'r', encoding='utf-8') as f:
        config.read_file(f)
```

Нет проверки прав доступа к файлу конфигурации перед чтением/записью.

**Исправление:**
```python
import stat

def check_file_permissions(path: Path) -> bool:
    """Проверка прав доступа к файлу"""
    if not path.exists():
        return True
    
    file_stat = path.stat()
    mode = file_stat.st_mode
    
    # Проверка что файл не доступен всем
    if mode & stat.S_IROTH or mode & stat.S_IWOTH:
        logger.warning(f"Config file {path} is world-readable/writable")
        return False
    
    return True
```

---

### 3.3. Race condition при одновременной записи

**Файл:** [`backend/app/routers/config.py`](backend/app/routers/config.py:608)  
**Уровень:** MEDIUM  
**CWE:** CWE-362 (Concurrent Execution Code using Resource Improperly)

**Проблема:**
При одновременных запросах на обновление конфигурации возможна потеря данных.

**Рекомендация:**
1. Использовать файловые блокировки
2. Реализовать optimistic locking через version field
3. Использовать базу данных для хранения конфигурации

**Исправление:**
```python
import fcntl

def save_bandersnatch_config_with_lock(config: configparser.ConfigParser, config_path: str):
    """Сохранение с файловой блокировкой"""
    path = Path(config_path)
    lock_path = path.with_suffix('.lock')
    
    with open(lock_path, 'w') as lock_file:
        try:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            save_bandersnatch_config(config, config_path)
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
```

---

### 3.4. Недостаточное логирование

**Файл:** [`backend/app/routers/config.py`](backend/app/routers/config.py:511)  
**Уровень:** MEDIUM  
**CWE:** CWE-778 (Insufficient Logging)

**Проблема:**
```python
import logging
logger = logging.getLogger(__name__)
```

**Проблемы:**
1. Не используется structlog для структурированного логирования
2. Нет аудита изменений конфигурации
3. Не логируются IP адреса пользователей

**Рекомендация:**
```python
import structlog
from datetime import datetime

logger = structlog.get_logger(__name__)

async def update_config(...):
    logger.info(
        "config_update_started",
        user_id=current_user.id,
        username=current_user.username,
        ip=request.client.host,
        timestamp=datetime.utcnow().isoformat()
    )
    
    # После успешного сохранения
    logger.info(
        "config_updated",
        user_id=current_user.id,
        changes=config_update.model_dump()
    )
```

---

## 4. Минимальные проблемы (LOW)

### 4.1. Магические числа в коде

**Файл:** [`backend/app/routers/config.py`](backend/app/routers/config.py:678)  
**Уровень:** LOW  
**CWE:** CWE-547 (Use of Hard-coded, Security- Relevant Constants)

**Проблема:**
```python
if config_update.mirror.workers < 1 or config_update.mirror.workers > 50:
```

**Рекомендация:**
```python
# Константы валидации
WORKERS_MIN = 1
WORKERS_MAX = 50
TIMEOUT_MIN = 10
TIMEOUT_MAX = 300
GLOBAL_TIMEOUT_MIN = 60
GLOBAL_TIMEOUT_MAX = 86400

if config_update.mirror.workers < WORKERS_MIN or config_update.mirror.workers > WORKERS_MAX:
```

---

### 4.2. Отсутствие типизации для некоторых функций

**Файл:** [`backend/app/routers/config.py`](backend/app/routers/config.py:339)  
**Уровень:** LOW

**Проблема:**
```python
def write_list_value(config, section, option, values):
```

**Рекомендация:**
```python
from typing import List

def write_list_value(
    config: configparser.ConfigParser, 
    section: str, 
    option: str, 
    values: List[str]
) -> None:
```

---

### 4.3. Дублирование кода валидации

**Файл:** [`frontend/src/pages/Config.tsx`](frontend/src/pages/Config.tsx:449)  
**Уровень:** LOW

**Проблема:**
Валидация дублируется между frontend и backend.

**Рекомендация:**
1. Вынести валидацию в shared library
2. Использовать схемы Zod для валидации на обеих сторонах

---

## 5. Проблемы соответствия документации Bandersnatch

### 5.1. Отсутствующие параметры конфигурации

Согласно официальной документации Bandersnatch, отсутствуют следующие параметры:

**Файл:** [`backend/app/schemas/config.py`](backend/app/schemas/config.py:9)

**Отсутствующие параметры в секции [mirror]:**
- `stop-on-error` - есть, но не все значения обрабатываются
- `hash-index` - есть
- `json` - есть как `json_enabled`
- `diff-file` - есть
- `diff-append-epoch` - есть
- `log-config` - есть
- `root-server` - есть
- `proxy` - есть
- `hash-basename` - есть
- `cleanup` - есть
- `release-files-only` - есть
- `verify-root-hash` - есть

**Статус:** В целом соответствие хорошее, но требуется проверка всех параметров по документации.

---

### 5.2. Неправильная обработка булевых значений

**Файл:** [`backend/app/routers/config.py`](backend/app/routers/config.py:626)

**Проблема:**
```python
config.set("mirror", "stop-on-error", str(config_update.mirror.stop_on_error).lower())
```

Bandersnatch ожидает определенные значения для булевых параметров.

**Рекомендация:**
```python
def bool_to_config(value: bool) -> str:
    """Конвертация boolean в формат конфигурации"""
    return "true" if value else "false"
```

---

## 6. Рекомендации по рефакторингу

### 6.1. Выделение валидаторов в отдельный модуль

Создать файл [`backend/app/validators/config_validator.py`](backend/app/validators/config_validator.py):

```python
"""
Валидаторы конфигурации Bandersnatch
"""
import re
from typing import List, Tuple
from pathlib import Path
from urllib.parse import urlparse

from pydantic import ValidationError

# Константы
PEP508_PATTERN = re.compile(r'^[a-zA-Z0-9]([a-zA-Z0-9._-]*[a-zA-Z0-9])?$|^[a-zA-Z0-9]$')

WORKERS_MIN, WORKERS_MAX = 1, 50
TIMEOUT_MIN, TIMEOUT_MAX = 10, 300
GLOBAL_TIMEOUT_MIN, GLOBAL_TIMEOUT_MAX = 60, 86400
KEEP_VERSIONS_MIN, KEEP_VERSIONS_MAX = 1, 100


class ConfigValidator:
    """Валидатор конфигурации Bandersnatch"""
    
    @staticmethod
    def validate_pep508_name(name: str) -> Tuple[bool, str]:
        """Валидация имени пакета по PEP 508"""
        if not name:
            return False, "Package name is empty"
        if not PEP508_PATTERN.match(name):
            return False, f"Invalid package name: {name}"
        return True, ""
    
    @staticmethod
    def validate_url(url: str, require_pypi: bool = True) -> Tuple[bool, str]:
        """Валидация URL"""
        if not url:
            return False, "URL is empty"
        try:
            result = urlparse(url)
            if result.scheme not in ('http', 'https'):
                return False, "URL must use HTTP or HTTPS scheme"
            if not result.netloc:
                return False, "URL must have a network location"
            if require_pypi and 'pypi' not in result.netloc:
                return False, "URL must contain 'pypi' in domain"
            return True, ""
        except Exception:
            return False, "Invalid URL format"
    
    @staticmethod
    def validate_path(path: str) -> Tuple[bool, str]:
        """Валидация пути"""
        if not path:
            return False, "Path is empty"
        if '..' in path:
            return False, "Path traversal sequences are not allowed"
        try:
            Path(path).resolve()
            return True, ""
        except Exception as e:
            return False, f"Invalid path: {e}"
    
    @staticmethod
    def validate_mirror_config(mirror: dict) -> List[str]:
        """Валидация секции mirror"""
        errors = []
        
        # Directory
        valid, msg = ConfigValidator.validate_path(mirror.get('directory', ''))
        if not valid:
            errors.append(f"directory: {msg}")
        
        # Master URL
        valid, msg = ConfigValidator.validate_url(mirror.get('master', ''))
        if not valid:
            errors.append(f"master: {msg}")
        
        # Workers
        workers = mirror.get('workers', 10)
        if workers < WORKERS_MIN or workers > WORKERS_MAX:
            errors.append(f"workers: must be between {WORKERS_MIN} and {WORKERS_MAX}")
        
        # Timeout
        timeout = mirror.get('timeout', 45)
        if timeout < TIMEOUT_MIN or timeout > TIMEOUT_MAX:
            errors.append(f"timeout: must be between {TIMEOUT_MIN} and {TIMEOUT_MAX}")
        
        # Global timeout
        global_timeout = mirror.get('global_timeout', 7200)
        if global_timeout < GLOBAL_TIMEOUT_MIN or global_timeout > GLOBAL_TIMEOUT_MAX:
            errors.append(f"global_timeout: must be between {GLOBAL_TIMEOUT_MIN} and {GLOBAL_TIMEOUT_MAX}")
        
        # Cross-field validation
        if workers * timeout > global_timeout * 1.5:
            errors.append("workers × timeout should not exceed 1.5 × global_timeout")
        
        return errors
```

---

### 6.2. Создание базового класса для роутеров

```python
"""
Базовый класс для роутеров с общей логикой
"""
from fastapi import APIRouter, Depends, HTTPException, status
from typing import TypeVar, Generic

T = TypeVar('T')

class BaseRouter(APIRouter, Generic[T]):
    """Базовый класс для роутеров"""
    
    async def validate_and_save(self, data: T, user: User) -> T:
        """Валидация и сохранение данных"""
        # Общая логика валидации
        errors = await self.validate(data)
        if errors:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=errors
            )
        
        # Общая логика сохранения
        return await self.save(data)
    
    async def validate(self, data: T) -> List[str]:
        """Метод валидации - переопределяется в подклассах"""
        raise NotImplementedError
    
    async def save(self, data: T) -> T:
        """Метод сохранения - переопределяется в подклассах"""
        raise NotImplementedError
```

---

## 7. Готовые примеры исправлений

### 7.1. Исправленный файл [`backend/app/routers/config.py`](backend/app/routers/config.py)

```python
"""
Роутер управления конфигурацией
Исправленная версия с учетом замечаний аудита
"""
import configparser
import io
import re
import os
import stat
import fcntl
from pathlib import Path
from typing import List, Dict, Any, Tuple
from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from fastapi.responses import StreamingResponse
from pydantic import HttpUrl, ValidationError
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

# Константы валидации
PEP508_PATTERN = re.compile(r'^[a-zA-Z0-9]([a-zA-Z0-9._-]*[a-zA-Z0-9])?$|^[a-zA-Z0-9]$')


def validate_config_path(config_path: str) -> Path:
    """Валидация пути конфигурации"""
    path = Path(config_path).resolve()
    
    # Проверка на path traversal
    if '..' in config_path:
        raise ValueError("Path traversal sequences are not allowed")
    
    # Проверка существования
    if path.exists() and not path.is_file():
        raise ValueError(f"Config path is not a file: {config_path}")
    
    return path


def check_file_permissions(path: Path) -> bool:
    """Проверка прав доступа к файлу"""
    if not path.exists():
        return True
    
    try:
        file_stat = path.stat()
        mode = file_stat.st_mode
        
        # Предупреждение если файл доступен всем
        if mode & stat.S_IROTH or mode & stat.S_IWOTH:
            logger.warning(f"Config file {path} is world-readable/writable")
    except Exception as e:
        logger.error(f"Failed to check file permissions: {e}")
    
    return True


def validate_handler_args(args: str) -> bool:
    """Валидация аргументов обработчика логов"""
    safe_patterns = [
        r'^\(sys\.stdout,\)$',
        r'^\(sys\.stderr,\)$',
        r'^\(\'[a-zA-Z0-9_./-]+\',?\)$',
        r'^\([0-9]+,\)$',
    ]
    
    for pattern in safe_patterns:
        if re.match(pattern, args):
            return True
    return False


def validate_pep508_name(name: str) -> bool:
    """Валидация имени пакета по PEP 508"""
    return bool(PEP508_PATTERN.match(name))


def save_bandersnatch_config(config: configparser.ConfigParser, config_path: str = settings.BANDERSNATCH_CONFIG_PATH):
    """Сохранение конфигурации с атомарностью и блокировкой"""
    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    lock_path = path.with_suffix('.lock')
    temp_path = path.with_suffix('.tmp')
    backup_path = path.with_suffix('.bak')
    
    with open(lock_path, 'w') as lock_file:
        try:
            # Исключительная блокировка
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            
            # Создание резервной копии
            if path.exists():
                import shutil
                shutil.copy2(path, backup_path)
            
            # Запись во временный файл
            with open(temp_path, 'w', encoding='utf-8') as f:
                f.write("# Bandersnatch Configuration\n")
                f.write("# Generated by Bandersnatch Web Service\n")
                f.write("# DO NOT EDIT MANUALLY - Use the web interface\n\n")
                config.write(f)
            
            # Проверка целостности
            test_config = configparser.ConfigParser()
            test_config.optionxform = str
            with open(temp_path, 'r', encoding='utf-8') as f:
                test_config.read_file(f)
            
            # Атомарная замена
            temp_path.replace(path)
            
            # Установка правильных прав
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
            
            logger.info("config_saved", path=str(path))
            
        except Exception as e:
            # Очистка при ошибке
            if temp_path.exists():
                temp_path.unlink()
            logger.exception("config_save_failed", path=str(path), error=str(e))
            raise RuntimeError(f"Failed to save config: {e}")
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


@router.post("/validate", response_model=ValidationResponse)
async def validate_config(
    config_update: ConfigUpdate,
    current_user: User = Depends(AdminUser),
):
    """Валидировать конфигурацию с полной проверкой"""
    errors = []
    
    if config_update.mirror:
        mirror_dict = config_update.mirror.model_dump()
        mirror_errors = ConfigValidator.validate_mirror_config(mirror_dict)
        errors.extend(mirror_errors)
    
    if config_update.plugin_configs:
        # Валидация allowlist
        if config_update.plugin_configs.allowlist:
            for pkg in config_update.plugin_configs.allowlist.packages:
                if not validate_pep508_name(pkg):
                    errors.append(f"Invalid allowlist package name: {pkg}")
        
        # Валидация blocklist
        if config_update.plugin_configs.blocklist:
            for pkg in config_update.plugin_configs.blocklist.packages:
                if not validate_pep508_name(pkg):
                    errors.append(f"Invalid blocklist package name: {pkg}")
        
        # Взаимоисключение
        allowlist_pkgs = config_update.plugin_configs.allowlist.packages if config_update.plugin_configs.allowlist else []
        blocklist_pkgs = config_update.plugin_configs.blocklist.packages if config_update.plugin_configs.blocklist else []
        
        if allowlist_pkgs and blocklist_pkgs:
            errors.append("allowlist and blocklist cannot both have packages")
        
        # Валидация latest_release
        if config_update.plugin_configs.latest_release:
            keep = config_update.plugin_configs.latest_release.keep
            if keep < 1 or keep > 100:
                errors.append("latest_release.keep must be between 1 and 100")
            
            sort_by = config_update.plugin_configs.latest_release.sort_by
            if sort_by not in ('version', 'time'):
                errors.append("latest_release.sort_by must be 'version' or 'time'")
    
    return ValidationResponse(
        valid=len(errors) == 0,
        errors=errors,
    )


@router.put("", response_model=ConfigResponse)
async def update_config(
    config_update: ConfigUpdate,
    request: Request,
    current_user: User = Depends(AdminUser),
    db: AsyncSession = Depends(get_db),
):
    """Обновить конфигурацию с полной валидацией"""
    # Логирование начала операции
    logger.info(
        "config_update_started",
        user_id=current_user.id,
        username=current_user.username,
        ip=request.client.host if request.client else "unknown"
    )
    
    # Валидация перед сохранением
    validation = await validate_config(config_update, current_user)
    if not validation.valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"errors": validation.errors}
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
    
    save_bandersnatch_config(config)
    
    # Логирование успешного сохранения
    logger.info(
        "config_updated",
        user_id=current_user.id,
        username=current_user.username
    )
    
    return await get_config(current_user, db)
```

---

### 7.2. Исправления для [`frontend/src/pages/Config.tsx`](frontend/src/pages/Config.tsx)

```typescript
// Добавить функцию экранирования
const escapeHtml = (text: string): string => {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
};

// Исправить обработку ошибок
const handleSave = async () => {
  const errors: Record<string, string[]> = {}
  
  // Валидация directory
  if (!mirrorForm.directory || mirrorForm.directory.length < 1) {
    errors.directory = ['Directory is required']
  }
  
  // Валидация URL с regex
  const urlPattern = /^https?:\/\/[^\s/$.?#].[^\s]*$/i
  if (!urlPattern.test(mirrorForm.master)) {
    errors.master = ['Master URL must be a valid HTTP/HTTPS URL']
  } else if (!mirrorForm.master.includes('pypi')) {
    errors.master = ['Master URL must contain "pypi"']
  }
  
  // Валидация workers
  if (mirrorForm.workers < 1 || mirrorForm.workers > 50) {
    errors.workers = ['Workers must be between 1 and 50']
  }
  
  // Валидация timeout
  if (mirrorForm.timeout < 10 || mirrorForm.timeout > 300) {
    errors.timeout = ['Timeout must be between 10 and 300']
  }
  
  // Валидация global_timeout
  if (mirrorForm.global_timeout < 60 || mirrorForm.global_timeout > 86400) {
    errors.global_timeout = ['Global timeout must be between 60 and 86400']
  }
  
  // Cross-field валидация
  if (mirrorForm.workers * mirrorForm.timeout > mirrorForm.global_timeout * 1.5) {
    errors.workers_timeout = ['Workers × timeout should not exceed 1.5 × global timeout']
  }
  
  setValidationErrors(errors)
  
  if (Object.keys(errors).length > 0) {
    setSnackbar({ 
      open: true, 
      message: 'Please fix validation errors before saving', 
      severity: 'error' 
    })
    return
  }
  
  try {
    await dispatch(updateConfig({
      mirror: mirrorForm,
      plugins: { enabled: enabledPlugins },
      plugin_configs: localPluginConfigs,
    })).unwrap()
    setSnackbar({ 
      open: true, 
      message: 'Configuration saved successfully', 
      severity: 'success' 
    })
    dispatch(setHasUnsavedChanges(false))
  } catch (error: any) {
    const errorMsg = error?.response?.data?.detail 
      ? (Array.isArray(error.response.data.detail) 
          ? error.response.data.detail.join(', ') 
          : String(error.response.data.detail))
      : 'Failed to save configuration'
    
    setSnackbar({ 
      open: true, 
      message: escapeHtml(errorMsg),
      severity: 'error' 
    })
  }
}
```

---

## 8. Сводная таблица замечаний

| # | Файл | Проблема | Уровень | Статус |
|---|------|----------|---------|--------|
| 1 | backend/app/routers/config.py:33 | Path Traversal уязвимость | CRITICAL | Требуется исправление |
| 2 | backend/app/routers/config.py:501 | Code Injection через args | CRITICAL | Требуется исправление |
| 3 | backend/app/config.py:22 | Hardcoded SECRET_KEY | CRITICAL | Требуется исправление |
| 4 | backend/app/routers/config.py:608 | Отсутствие CSRF защиты | HIGH | Требуется исправление |
| 5 | backend/app/routers/config.py:665 | Неполная валидация | HIGH | Требуется исправление |
| 6 | backend/app/routers/config.py:83 | Неправильная обработка многострочных значений | HIGH | Требуется исправление |
| 7 | backend/app/routers/config.py:115 | Отсутствие атомарности записи | HIGH | Требуется исправление |
| 8 | frontend/src/pages/Config.tsx:480 | XSS уязвимость | HIGH | Требуется исправление |
| 9 | backend/app/routers/config.py:543 | Неправильная обработка исключений | MEDIUM | Рекомендуется исправление |
| 10 | backend/app/routers/config.py:39 | Отсутствие проверки прав доступа | MEDIUM | Рекомендуется исправление |
| 11 | backend/app/routers/config.py:608 | Race condition | MEDIUM | Рекомендуется исправление |
| 12 | backend/app/routers/config.py:511 | Недостаточное логирование | MEDIUM | Рекомендуется исправление |
| 13 | backend/app/routers/config.py:678 | Магические числа | LOW | Желательное исправление |
| 14 | backend/app/routers/config.py:339 | Отсутствие типизации | LOW | Желательное исправление |
| 15 | frontend/src/pages/Config.tsx:449 | Дублирование валидации | LOW | Желательное исправление |

---

## 9. Заключение

Проведенный аудит выявил **15 проблем безопасности и качества кода**, из которых:
- **4 критических** (CRITICAL) - требуют немедленного исправления
- **4 серьезных** (HIGH) - требуют исправления в ближайшем спринте
- **4 средних** (MEDIUM) - рекомендуются к исправлению
- **3 минимальных** (LOW) - желательные улучшения

### Приоритетные действия:

1. **Немедленно:** Исправить Path Traversal уязвимость
2. **Немедленно:** Добавить валидацию handler args
3. **Немедленно:** Требовать установку SECRET_KEY через environment variable
4. **В ближайшем спринте:** Реализовать полную валидацию конфигурации
5. **В ближайшем спринте:** Добавить атомарность записи конфигурации
6. **В ближайшем спринте:** Добавить CSRF защиту

### Общие рекомендации:

1. Внедрить security code review в процесс разработки
2. Добавить автоматические security сканеры (Bandit, SonarQube)
3. Реализовать регулярное обновление зависимостей
4. Добавить security тесты в CI/CD pipeline
5. Провести обучение команды по secure coding practices

---

*Отчет сгенерирован автоматически в рамках аудита безопасности*
