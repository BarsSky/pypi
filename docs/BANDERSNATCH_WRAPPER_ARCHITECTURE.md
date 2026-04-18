# Bandersnatch Wrapper Architecture

## Обзор

Этот документ описывает новую архитектуру управления bandersnatch через HTTP wrapper, которая заменяет прямое взаимодействие с Docker API.

## Проблема

Предыдущая архитектура требовала:
- Прямого доступа к Docker API из backend контейнера
- Монтирования Docker socket или настройки Docker TLS
- Установки Docker SDK в backend контейнере
- Сложной конфигурации безопасности для доступа к Docker daemon

## Решение

Новая архитектура использует **wrapper-скрипт**, который запускается **внутри** контейнера bandersnatch и предоставляет HTTP API для:
- Получения статуса синхронизации
- Потоковой передачи логов (Server-Sent Events)
- Управления процессом bandersnatch (старт, стоп, рестарт)
- Health check endpoint

## Компоненты

### 1. Wrapper Script (`bandersnatch/wrapper.py`)

Python-скрипт, который:
- Запускается как ENTRYPOINT контейнера bandersnatch
- Управляет процессом bandersnatch
- Предоставляет HTTP API на порту 8080
- Буферизует логи в памяти
- Поддерживает SSE (Server-Sent Events) для потоковой передачи

#### HTTP Endpoints Wrapper

| Endpoint | Method | Описание |
|----------|--------|----------|
| `/health` | GET | Health check |
| `/status` | GET | Статус синхронизации |
| `/logs` | GET | Логи (tail) |
| `/sse/logs` | GET | Потоковая передача логов (SSE) |
| `/sse/status` | GET | Потоковая передача статуса (SSE) |
| `/start` | POST | Запуск bandersnatch |
| `/stop` | POST | Остановка bandersnatch |
| `/restart` | POST | Перезапуск bandersnatch |
| `/info` | GET | Информация о контейнере |

### 2. Custom Dockerfile (`bandersnatch/Dockerfile`)

```dockerfile
FROM pypa/bandersnatch:latest

# Установка зависимостей
RUN pip install --no-cache-dir beautifulsoup4

# Копирование wrapper
COPY wrapper.py /usr/local/bin/wrapper.py
RUN chmod +x /usr/local/bin/wrapper.py

# Порт wrapper
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')"

# ENTRYPOINT - wrapper
ENTRYPOINT ["/usr/local/bin/wrapper.py"]
```

### 3. Backend Wrapper Service (`backend/app/services/bandersnatch_wrapper.py`)

Сервис для общения с wrapper через HTTP:
- `BandersnatchWrapperService` - основной класс для HTTP взаимодействия
- `DockerServiceWrapper` - совместимый интерфейс для legacy кода

#### Методы BandersnatchWrapperService

```python
async def check_health() -> bool
async def get_status() -> WrapperStatus
async def get_logs(tail: int) -> List[str]
async def start_sync() -> Dict
async def stop_sync(timeout: int) -> Dict
async def restart_sync(timeout: int) -> Dict
async def stream_logs(follow: bool, tail: int) -> AsyncGenerator[str, None]
async def stream_status(interval: int) -> AsyncGenerator[Dict, None]
async def get_info() -> Dict
```

### 4. Обновленный DockerService (`backend/app/services/docker_service.py`)

Поддерживает два режима работы:

#### Режимы работы

| Режим | Переменная | Описание |
|-------|-----------|----------|
| `wrapper` | `BANDERSNATCH_MODE=wrapper` | HTTP API wrapper (по умолчанию) |
| `docker` | `BANDERSNATCH_MODE=docker` | Прямое Docker API (legacy) |

## Конфигурация

### Переменные окружения (Backend)

```env
# Режим управления
BANDERSNATCH_MODE=wrapper

# Wrapper connection
BANDERSNATCH_WRAPPER_HOST=bandersnatch
BANDERSNATCH_WRAPPER_PORT=8080
BANDERSNATCH_WRAPPER_TIMEOUT=30
```

### Переменные окружения (Wrapper)

```env
WRAPPER_HOST=0.0.0.0
WRAPPER_PORT=8080
BANDERSNATCH_CONFIG=/conf/bandersnatch.conf
MIRROR_PATH_INTERNAL=/srv/pypi/packages
LOG_PATH=/repo/bandersnatch
```

## Docker Compose

```yaml
bandersnatch:
  build:
    context: ./bandersnatch
    dockerfile: Dockerfile
  ports:
    - "8080:8080"  # HTTP API wrapper
  volumes:
    - ./bandersnatch:/conf/:ro
    - ./packages:/srv/pypi/packages:rw
    - ./logs:/repo/bandersnatch/:rw
  environment:
    - WRAPPER_HOST=0.0.0.0
    - WRAPPER_PORT=8080
    - BANDERSNATCH_CONFIG=/conf/bandersnatch.conf
    - MIRROR_PATH_INTERNAL=/srv/pypi/packages
    - LOG_PATH=/repo/bandersnatch
  healthcheck:
    test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')"]
    interval: 30s
    timeout: 10s
    retries: 3
```

## Преимущества новой архитектуры

### Безопасность
- ✅ Нет доступа к Docker API из backend
- ✅ Нет необходимости в Docker TLS
- ✅ Изоляция контейнеров
- ✅ Меньшая поверхность атаки

### Простота
- ✅ Не требуется Docker SDK в backend
- ✅ Не требуется монтирование Docker socket
- ✅ Простая настройка через docker-compose
- ✅ Стандартные HTTP запросы

### Надежность
- ✅ Health check через HTTP
- ✅ SSE для потоковой передачи
- ✅ Буферизация логов
- ✅ Автоматический restart при падении

### Гибкость
- ✅ Поддержка legacy режима (docker)
- ✅ Возможность работы без Docker API
- ✅ Легкое расширение функциональности

## Примеры использования

### Получение статуса

```python
from app.services.docker_service import docker_service

status = docker_service.get_status()
print(f"Status: {status.status}")
print(f"Running: {status.sync_status.running}")
print(f"Packages synced: {status.sync_status.packages_synced}")
```

### Запуск синхронизации

```python
result = await docker_service.start_container()
if result.error:
    print(f"Error: {result.error}")
else:
    print(f"Started: {result.status}")
```

### Потоковая передача логов

```python
async for line in docker_service.stream_logs(follow=True, tail=100):
    print(line)
```

### Прямое обращение к wrapper

```python
from app.services.bandersnatch_wrapper import BandersnatchWrapperService

wrapper = BandersnatchWrapperService()

# Status
status = await wrapper.get_status()

# Logs
logs = await wrapper.get_logs(tail=50)

# Start
result = await wrapper.start_sync()

# SSE Stream
async for line in wrapper.stream_logs(follow=True):
    print(line)
```

## Миграция

### Из legacy режима

1. Обновите `docker-compose.yaml`:
   - Замените `image: pypa/bandersnatch:latest` на `build: ./bandersnatch`
   - Добавьте порт `8080:8080`
   - Добавьте переменные окружения wrapper

2. Обновите `backend/.env`:
   ```env
   BANDERSNATCH_MODE=wrapper
   BANDERSNATCH_WRAPPER_HOST=bandersnatch
   BANDERSNATCH_WRAPPER_PORT=8080
   ```

3. Пересоберите образы:
   ```bash
   docker compose build bandersnatch
   docker compose up -d
   ```

### Отключе��ие wrapper (возврат к legacy)

1. Установите `BANDERSNATCH_MODE=docker`
2. Настройте Docker TLS или смонтируйте socket
3. Используйте стандартный образ `pypa/bandersnatch:latest`

## Диагностика

### Проверка доступности wrapper

```bash
curl http://localhost:8080/health
```

### Получение статуса

```bash
curl http://localhost:8080/status | jq
```

### Просмотр логов

```bash
curl http://localhost:8080/logs?tail=50
```

### SSE потоковый режим

```bash
curl -N http://localhost:8080/sse/logs
```

## Troubleshooting

### Wrapper не доступен

1. Проверьте, что контейнер bandersnatch запущен:
   ```bash
   docker compose ps bandersnatch
   ```

2. Проверьте логи wrapper:
   ```bash
   docker compose logs bandersnatch
   ```

3. Проверьте сеть:
   ```bash
   docker compose exec backend ping bandersnatch
   ```

### Health check не проходит

1. Проверьте, что wrapper запущен внутри контейнера
2. Проверьте логи на наличие ошибок Python
3. Убедитесь, что порт 8080 не занят

### Логи не передаются

1. Проверьте размер буфера (по умолчанию 1000 строк)
2. Убедитесь, что SSE поддерживается клиентом
3. Проверьте таймауты подключения

## Архитектурная схема

```
┌─────────────────────────────────────────────────────────────┐
│                     Backend Container                        │
│  ┌──────────────────────────────────────────────────────┐   │
│  │           DockerService (wrapper mode)               │   │
│  │  ┌──────────────────────────────────────────────┐    │   │
│  │  │      BandersnatchWrapperService              │    │   │
│  │  │  - HTTP client (httpx)                       │    │   │
│  │  │  - Connection: http://bandersnatch:8080      │    │   │
│  │  └──────────────────────────────────────────────┘    │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ HTTP/SSE
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                  Bandersnatch Container                      │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              Wrapper (wrapper.py)                    │   │
│  │  ┌────────────────────────────────────────────────┐  │   │
│  │  │  HTTP Server (port 8080)                       │  │   │
│  │  │  - /health, /status, /logs                     │  │   │
│  │  │  - /sse/logs, /sse/status                      │  │   │
│  │  │  - /start, /stop, /restart                     │  │   │
│  │  └──────────────────────────────────���─────────────┘  │   │
│  │  ┌────────────────────────────────────────────────┐  │   │
│  │  │  Log Buffer (max 1000 lines)                   │  │   │
│  │  │  - Circular buffer                             │  │   │
│  │  │  - Thread-safe                                 │  │   │
│  │  └────────────────────────────────────────────────┘  │   │
│  │  ┌────────────────────────────────────────────────┐  │   │
│  │  │  Bandersnatch Process                          │  │   │
│  │  │  - Managed subprocess                          │  │   │
│  │  │  - Output parsing                              │  │   │
│  │  └────────────────────────────────────────────────┘  │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

## Будущие улучшения

- [ ] Поддержка множественных контейнеров bandersnatch
- [ ] Аутентификация wrapper API
- [ ] Шифрование трафика между сервисами
- [ ] Метрики Prometheus для wrapper
- [ ] GraphQL API для wrapper
- [ ] WebSocket поддержка вместо SSE
