# Руководство по интеграции сервисов PyPI Mirror Manager

Этот документ описывает архитектуру интеграции между старым вариантом запуска bandersnatch через `compose.yaml` и новым веб-сервисом с правильным взаимодействием всех сервисов.

## 📋 Содержание

1. [Обзор архитектуры](#обзор-архитектуры)
2. [Схема взаимодействия сервисов](#схема-взаимодействия-сервисов)
3. [Конфигурация путей](#конфигурация-путей)
4. [Модули и их взаимодействие](#модули-и-их-взаимодействие)
5. [Шаги реализации](#шаги-реализации)
6. [Запуск сервисов](#запуск-сервисов)
7. [Устранение неполадок](#устранение-неполадок)

---

## 🏗️ Обзор архитектуры

### Проблема предыдущей реализации

До интеграции существовало две отдельные конфигурации:

1. **`compose.yaml`** - Legacy конфигурация только для bandersnatch
2. **`docker-compose.web.yaml`** - Веб-сервис с собственными томами

**Проблемы:**
- Разные пути к данным для разных сервисов
- Невозможность задать локальный путь один раз для всех
- Конфликты монтирования томов
- Дублирование конфигурации

### Решение

Единый `compose.yaml` с:
- **Централизованной конфигурацией путей** через переменную `PYPI_MIRROR_PATH`
- **Согласованной структурой томов** для всех сервисов
- **Профилями запуска** для разных сценариев использования

---

## 🔄 Схема взаимодействия сервисов

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           PYPI MIRROR MANAGER                                │
│                                                                             │
│  Локальный путь: ${PYPI_MIRROR_PATH} (например, C:/Ollama/pypi/packages)   │
│  ─────────────────────────────────────────────────────────────────────────  │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                     FRONTEND NETWORK (bridge)                        │   │
│  │                                                                      │   │
│  │  ┌──────────────────┐                                               │   │
│  │  │    FRONTEND      │ :80, :443                                    │   │
│  │  │  (React + Nginx) │ ← Веб-интерфейс                               │   │
│  │  └────────┬─────────┘                                               │   │
│  │           │                                                          │   │
│  │           ▼                                                          │   │
│  │  ┌──────────────────┐                                               │   │
│  │  │     BACKEND      │ :8000 (внутренний)                           │   │
│  │  │    (FastAPI)     │ ← REST API для frontend                       │   │
│  │  └────────┬─────────┘                                               │   │
│  └───────────┼──────────────────────────────────────────────────────────┘   │
│              │                                                               │
│  ┌───────────┼──────────────────────────────────────────────────────────┐   │
│  │           ▼              BACKEND NETWORK (internal)                   │   │
│  │  ┌──────────────────┐                                               │   │
│  │  │    BANDERSNATCH  │ ← Синхронизация с PyPI.org                   │   │
│  │  │   (pypa/image)   │   Пишет в: /srv/pypi/packages                 │   │
│  │  └────────┬─────────┘                                               │   │
│  │           │                                                          │   │
│  │  ┌────────▼─────────┐                                               │   │
│  │  │    POSTGRES      │ ← Хранение метаданных                        │   │
│  │  │   (database)     │   users, packages, sync_jobs, patches         │   │
│  │  └──────────────────┘                                               │   │
│  │                                                                      │   │
│  │  ┌──────────────────┐                                               │   │
│  │  │      REDIS       │ ← Кэш + брокер Celery                        │   │
│  │  │    (cache/broker)│                                               │   │
│  │  └──────────────────┘                                               │   │
│  │                                                                      │   │
│  │  ┌──────────────────┐                                               │   │
│  │  │  CELERY_WORKER   │ ← Фоновые задачи                             │   │
│  │  │   (task queue)   │   - Синхронизация                             │   │
│  │  │                  │   - Генерация патчей                          │   │
│  │  └──────────────────┘                                               │   │
│  │                                                                      │   │
│  │  ┌──────────────────┐                                               │   │
│  │  │   CELERY_BEAT    │ ← Планировщик задач                          │   │
│  │  │   (scheduler)    │                                               │   │
│  │  └──────────────────┘                                               │   │
│  │                                                                      │   │
│  │  ┌──────────────────┐                                               │   │
│  │  │ PATCH_GENERATOR  │ ← Генерация патчей (профиль: patch)          │   │
│  │  │   (legacy +)     │   Чтение логов bandersnatch                   │   │
│  │  │                  │   Создание архивов                            │   │
│  │  └──────────────────┘                                               │   │
│  │                                                                      │   │
│  │  ┌──────────────────┐                                               │   │
│  │  │     REINDEX      │ ← Полное переиндексирование (профиль: reindex)│  │
│  │  │   (full scan)    │                                               │   │
│  │  └──────────────────┘                                               │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ─────────────────────────────────────────────────────────────────────────  │
│  ТОМЫ (Volumes):                                                           │
│                                                                             │
│  ${PYPI_MIRROR_PATH} → /srv/pypi/packages (bandersnatch)                   │
│                     → /opt/packages (backend, celery, patch)               │
│                                                                             │
│  ./logs          → /repo/bandersnatch/ (bandersnatch)                      │
│                     → /opt/logs (backend, celery, patch)                   │
│                                                                             │
│  ./patches       → /opt/patches (backend, celery, patch)                   │
│                                                                             │
│  ./bandersnatch  → /conf/ (bandersnatch)                                   │
│                     → /opt/bandersnatch (backend, celery)                  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 📁 Конфигурация путей

### Иерархия конфигурации

```
┌─────────────────────────────────────────────────────────────┐
│                    КОРЕНЬ ПРОЕКТА                            │
│                                                              │
│  .env                    ← Глобальная конфигурация          │
│    PYPI_MIRROR_PATH=C:/Ollama/pypi/packages                 │
│    PATCH_HOURS_WINDOW=24                                    │
│                                                              │
│  compose.yaml            ← Использует ${PYPI_MIRROR_PATH}   │
│    services:                                                  │
│      bandersnatch:                                            │
│        volumes:                                               │
│          - ${PYPI_MIRROR_PATH}:/srv/pypi/packages           │
│      backend:                                                 │
│        volumes:                                               │
│          - ${PYPI_MIRROR_PATH}:/opt/packages                │
│      patch_generator:                                         │
│        volumes:                                               │
│          - ${PYPI_MIRROR_PATH}:/opt/packages                │
│                                                              │
│  backend/.env            ← Конфигурация backend             │
│    MIRROR_PATH=/opt/packages  (путь внутри контейнера)      │
│    PYPI_MIRROR_PATH=./packages      (для интеграции)        │
└─────────────────────────────────────────────────────────────┘
```

### Структура директорий

```
c:/Ollama/pypi/                    # Корень проекта
├── .env                           # Глобальная конфигурация
├── compose.yaml                   # Основная конфигурация Docker
├── packages/                      # PYPI_MIRROR_PATH
│   └── web/
│       ├── packages/              # Скачанные пакеты
│       │   └── ab/cd/ef/          # Структура hash-index
│       │       └── package-1.0.whl
│       └── simple/                # Simple API индексы
│           └── package/
│               └── index.html
├── logs/                          # Логи bandersnatch
│   └── banderlogfile.log
├── patches/                       # Сгенерированные патчи
│   └── pypi_patch_20240101_120000.tar.gz
├── bandersnatch/                  # Конфигурация bandersnatch
│   └── bandersnatch.conf
├── backend/
│   ├── .env                       # Конфигурация backend
│   └── app/
│       ├── config.py              # Настройки приложения
│       └── services/
│           ├── bandersnatch.py    # Управление bandersnatch
│           └── patch_generator.py # Генерация патчей
└── patch/
    ├── main.py                    # Legacy patch generator
    ├── reindex.py                 # Полное переиндексирование
    └── integrity_check.py         # Проверка целостности
```

---

## 🔧 Модули и их взаимодействие

### 1. Bandersnatch Service

**Файл:** [`backend/app/services/bandersnatch.py`](../backend/app/services/bandersnatch.py)

**Ответственность:**
- Запуск синхронизации с PyPI
- Парсинг конфигурации
- Мониторинг процесса

**Взаимодействие:**
```
┌──────────────────┐      ┌──────────────────┐
│  Bandersnatch    │─────▶│  Docker Volume   │
│  Service (Python)│      │  /srv/pypi/packages
└──────────────────┘      └──────────────────┘
         │                         │
         ▼                         ▼
┌──────────────────┐      ┌──────────────────┐
│  PostgreSQL      │      │  Лог-файлы       │
│  (SyncJob status)│      │  (для парсинга)  │
└──────────────────┘      └───────────────��──┘
```

**Методы:**
- [`parse_config()`](../backend/app/services/bandersnatch.py:26) - Чтение конфигурации
- [`save_config()`](../backend/app/services/bandersnatch.py:60) - Сохранение конфигурации
- [`run_sync()`](../backend/app/services/bandersnatch.py:98) - Запуск синхронизации
- [`stop_sync()`](../backend/app/services/bandersnatch.py:204) - Остановка синхронизации

### 2. Patch Generator Service

**Файл:** [`backend/app/services/patch_generator.py`](../backend/app/services/patch_generator.py)

**Ответственность:**
- Поиск пакетов в зеркале
- Создание архивов
- Генерация манифестов

**Взаимодействие:**
```
┌──────────────────┐      ┌──────────────────┐
│  Patch Generator │─────▶│  Mirror Volume   │
│  Service         │      │  /opt/packages   │
└──────────────────┘      └──────────────────┘
         │                         │
         ▼                         ▼
┌──────────────────┐      ┌──────────────────┐
│  PostgreSQL      │      │  Output Archive  │
│  (Patch metadata)│      │  /opt/patches    │
└──────────────────┘      └──────────────────┘
```

**Методы:**
- [`generate_patch()`](../backend/app/services/patch_generator.py:36) - Основная генерация
- [`_find_package_files()`](../backend/app/services/patch_generator.py:144) - Поиск файлов
- [`_create_archive()`](../backend/app/services/patch_generator.py:196) - Создание архива
- [`_generate_manifest()`](../backend/app/services/patch_generator.py:221) - Манифест

### 3. Package Resolver Service

**Файл:** [`backend/app/services/package_resolver.py`](../backend/app/services/package_resolver.py)

**Ответственность:**
- Разрешение зависимостей через PyPI API
- Кэширование информации о пакетах

**Взаимодействие:**
```
┌──────────────────┐      ┌──────────────────┐
│  Package Resolver│─────▶│  PyPI.org API    │
│  Service         │      │  (https://pypi.org)
└──────────────────┘      └──────────────────┘
         │
         ▼
┌──────────────────┐
│  Local Cache     │
│  (in-memory)     │
└──────────────────┘
```

### 4. Legacy Patch Generator

**Файл:** [`patch/main.py`](../patch/main.py)

**Ответственность:**
- Парсинг логов bandersnatch
- Сканирование индексных файлов
- Создание архивов с манифестами

**Взаимодействие:**
```
┌──────────────────┐      ┌──────────────────┐
│  Legacy Patch    │─────▶│  Log Parser      │
│  Generator       │      │  (banderlogfile) │
└──────────────────┘      └──────────────────┘
         │                         │
         ▼                         ▼
┌──────────────────┐      ┌──────────────────┐
│  Index Scanner   │      │  Filesystem Scan │
│  (Simple API)    │      │  (mtime fallback)│
└──────────────────┘      └──────────────────┘
         │
         ▼
┌──────────────────┐
│  Archive Creator │
│  + Manifest      │
└──────────────────┘
```

**Ключевые функции:**
- [`parse_bandersnatch_log()`](../patch/main.py:84) - Парсинг логов
- [`scan_index_files()`](../patch/main.py:267) - Сканирование индексов
- [`find_package_files_in_mirror()`](../patch/main.py:389) - Поиск пакетов
- [`create_archive_with_manifest()`](../patch/main.py:640) - Архивация

### 5. State Manager

**Файл:** [`patch/state_manager.py`](../patch/state_manager.py)

**Ответственность:**
- Отслеживание состояния индексации
- Инкрементальное обновление

**Взаимодействие:**
```
┌──────────────────┐      ┌──────────────────┐
│  State Manager   │─────▶│  state.json      │
│                  │      │  (persistent)    │
└──────────────────┘      └──────────────────┘
         │
         ▼
┌──────────────────┐
│  MTime Cache     │
│  (per package)   │
└──────────────────┘
```

---

## 📝 Шаги реализации

### Шаг 1: Настройка глобальной конфигурации

1. Скопируйте `.env.example` в `.env` в корне проекта:
```bash
cp .env.example .env
```

2. Отредактируйте `.env`, установив `PYPI_MIRROR_PATH`:
```env
# Windows
PYPI_MIRROR_PATH=C:/Ollama/pypi/packages

# Linux/Mac
PYPI_MIRROR_PATH=/home/user/pypi/packages
```

### Шаг 2: Проверка структуры директорий

Убедитесь, что все необходимые директории существуют:
```bash
mkdir -p packages logs patches bandersnatch
```

### Шаг 3: Настройка конфигурации bandersnatch

Конфигурация [`bandersnatch/bandersnatch.conf`](../bandersnatch/bandersnatch.conf) уже настроена правильно:
- `directory = /srv/pypi/packages` - путь внутри контейнера
- Томы в `compose.yaml` монтируют локальный путь в эту директорию

### Шаг 4: Настройка backend

1. Скопируйте конфигурацию:
```bash
cp backend/.env.example backend/.env
```

2. Отредактируйте `SECRET_KEY` для безопасности.

### Шаг 5: Запуск сервисов

#### Полный запуск всех сервисов:
```bash
docker compose --profile all up -d
```

#### Запуск только веб-сервиса (без bandersnatch):
```bash
docker compose up -d
```

#### Запуск bandersnatch для синхронизации:
```bash
docker compose --profile mirror up -d bandersnatch
```

#### Запуск patch generator:
```bash
docker compose --profile patch run --rm patch_generator
```

#### Полное переиндексирование:
```bash
docker compose --profile reindex run --rm reindex
```

---

## 🚀 Запуск сервисов

### Профили Docker Compose

| Профиль | Сервисы | Описание |
|---------|---------|----------|
| (по умолчанию) | frontend, backend, postgres, redis, celery_worker, celery_beat | Веб-интерфейс и инфраструктура |
| `mirror` | bandersnatch | Синхронизация с PyPI |
| `patch` | patch_generator | Генерация патчей |
| `reindex` | reindex | Полное переиндексирование |
| `all` | Все сервисы | Полный запуск |

### Команды управления

```bash
# Запуск всех сервисов
docker compose --profile all up -d

# Остановка всех сервисов
docker compose --profile all down

# Перезапуск bandersnatch
docker compose --profile mirror restart bandersnatch

# Запуск генерации патчей
docker compose --profile patch run --rm patch_generator

# Просмотр логов
docker compose logs -f bandersnatch
docker compose logs -f backend
docker compose logs -f patch_generator

# Масштабирование celery worker
docker compose up -d --scale celery_worker=3
```

---

## 🔍 Устранение неполадок

### Проблема: Bandersnatch не видит пакеты

**Симптомы:**
- Backend показывает пустой список пакетов
- Patch generator не находит файлы

**Решение:**
1. Проверьте монтирование томов:
```bash
docker compose --profile mirror exec bandersnatch ls -la /srv/pypi/packages
```

2. Убедитесь, что `PYPI_MIRROR_PATH` установлен правильно:
```bash
docker compose --profile mirror config | grep PYPI_MIRROR_PATH
```

### Проблема: Patch generator создает пустые архивы

**Симптомы:**
- Архив создан, но содержит 0 пакетов

**Решение:**
1. Проверьте логи bandersnatch:
```bash
docker compose --profile mirror logs bandersnatch | grep "Downloading:"
```

2. Увеличьте временное окно:
```env
PATCH_HOURS_WINDOW=72  # вместо 24
```

3. Запустите с отладкой:
```env
PATCH_DEBUG_MODE=true
```

### Проблема: Конфликты доступа к файлам

**Симптомы:**
- Ошибки записи в логи
- Backend не может читать пакеты

**Решение:**
1. Проверьте права доступа на Windows:
```powershell
icacls C:\Ollama\pypi\packages
```

2. Убедитесь, что тома смонтированы с правильными правами:
```yaml
volumes:
  - ${PYPI_MIRROR_PATH}:/srv/pypi/packages:rw  # read-write для bandersnatch
  - ${PYPI_MIRROR_PATH}:/opt/packages:ro       # read-only для backend
```

### Проблема: Celery worker не выполняет задачи

**Симптомы:**
- Задачи синхронизации остаются в статусе PENDING

**Решение:**
1. Проверьте подключение к Redis:
```bash
docker compose exec redis redis-cli ping
```

2. Проверьте логи celery:
```bash
docker compose logs -f celery_worker
```

3. Перезапустите celery:
```bash
docker compose restart celery_worker
```

---

## 📊 Мониторинг

### Проверка здоровья сервисов

```bash
# Health check backend
curl http://localhost/health

# Проверка статуса bandersnatch
docker compose --profile mirror exec bandersnatch bandersnatch status

# Просмотр активных задач Celery
docker compose exec celery_worker celery -A app.tasks.celery_app inspect active
```

### Метрики

| Сервис | Метрика | Endpoint |
|--------|---------|----------|
| Backend | Health | `GET /health` |
| Backend | Metrics | `GET /api/system/metrics` |
| Sync | Status | `GET /api/sync/status` |
| Packages | List | `GET /api/packages` |
| Patches | List | `GET /api/patches` |

---

## 📚 Дополнительные ресурсы

- [Основная документация](../README.MD)
- [Веб-сервис документация](../WEB_SERVICE_README.md)
- [Конфигурация bandersnatch](../bandersnatch/bandersnatch.conf)
- [Patch generator](../patch/main.py)
