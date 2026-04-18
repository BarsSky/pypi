# PyPI Mirror Manager с веб-интерфейсом

[English](#pypi-mirror-manager-with-web-ui) | [Русский](#pypi-mirror-manager-с-веб-интерфейсом-русский)

---

<a name="pypi-mirror-manager-with-web-ui"></a>
## PyPI Mirror Manager with Web UI

This project provides a comprehensive solution for managing a local PyPI mirror using `bandersnatch` with a modern web interface. The system includes tools for generating incremental "patches" of Python packages designed for air-gapped (offline) environments.

### 🔥 НОВОЕ: Единая интеграция сервисов

Проект теперь использует **единую конфигурацию Docker Compose** с централизованным управлением путями:

- **`PYPI_MIRROR_PATH`** - одна переменная для всех сервисов
- **Согласованная структура томов** - bandersnatch, backend, patch используют одни данные
- **Профили запуска** - выбирайте нужные сервисы для вашего сценария

📖 Подробное руководство: [`docs/INTEGRATION_GUIDE.md`](docs/INTEGRATION_GUIDE.md)

## 🚀 Key Features

### Web Interface (NEW!)
- **React 18 + TypeScript** SPA with Material-UI
- **Real-time sync status** monitoring
- **Configuration management** for bandersnatch
- **Package browsing** with search and filtering
- **Patch creation** with dependency resolution
- **User authentication** with JWT tokens
- **Role-based access** (admin, user, readonly)

### Patch Generation
The existing `patch/main.py` script automates identification and collection of recently updated Python packages:

#### Package Discovery Mechanisms
1. **Bandersnatch Log Parsing (Primary):** Scans log files for `Downloading:` entries
2. **Simple API Index Scanning:** Analyzes `index.html` and JSON index files
3. **Filesystem MTime Scan (Fallback):** Recursive search for modified files

#### Patch Output
- Compressed Archive (`.tar.gz`)
- JSON Manifest with metadata
- Requirements File (`_requirements.txt`)
- Details CSV (`_details.csv`)

## 🏗️ Architecture

```
┌─────────────────────────┐
│      Frontend           │  Nginx встроен в Docker-образ
│   (React + Nginx)       │  Порты: 80, 443
│      :80, :443          │
└───────────┬─────────────┘
            │
            ▼
┌─────────────────────────┐
│       Backend           │
│      (FastAPI)          │  Порт: 8000 (внутренний)
│      :8000              │
└───────────┬─────────────┘
            │
    ┌───────┼───────────────────────────────┐
    │       │                               │
    ▼       ▼                               ▼
┌─────────┐ ┌─────────┐             ┌──────────────┐
│PostgreSQL│ │  Redis  │             │   Celery     │
│  :5432   │ │  :6379  │             │Worker :8000  │
└─────────┘ └─────────┘             └──────────────┘
```

**Сервисы Docker Compose (6 контейнеров):**
- `frontend` - React SPA + Nginx (reverse proxy)
- `backend` - FastAPI REST API
- `postgres` - PostgreSQL 15 (основная БД)
- `redis` - Redis 7 (кэш + брокер для Celery)
- `celery_worker` - Celery worker (фоновые задачи)
- `celery_beat` - Celery beat (планировщик задач)

## 📋 Technology Stack

| Component | Technology |
|-----------|------------|
| Frontend | React 18 + TypeScript + MUI v5 |
| State Management | Redux Toolkit + RTK Query |
| Backend | FastAPI + Python 3.11 |
| Database | PostgreSQL 15 |
| Cache | Redis 7 |
| Task Queue | Celery 5 |
| Web Server | Nginx (встроен в frontend) |
| Container | Docker + Docker Compose |

## 📦 Quick Start

### 1. Setup Environment

```bash
# Copy global environment file
cp .env.example .env

# Edit PYPI_MIRROR_PATH in .env
# Windows: PYPI_MIRROR_PATH=C:/Ollama/pypi/packages
# Linux/Mac: PYPI_MIRROR_PATH=/home/user/pypi/packages

# Copy backend environment file
cp backend/.env.example backend/.env

# Edit SECRET_KEY in backend/.env
# Generate with: openssl rand -hex 32
```

### 2. Start All Services

```bash
# Start web service with all components (default profile)
docker compose up -d

# Check status
docker compose ps
```

**Expected output:**
```
NAME                        STATUS
bandersnatch-frontend       Up (healthy)
bandersnatch-backend        Up (healthy)
bandersnatch-postgres       Up (healthy)
bandersnatch-redis          Up (healthy)
bandersnatch-celery-worker  Up
bandersnatch-celery-beat    Up
```

### 3. Access Web Interface

- **URL:** http://localhost
- **Login:** `admin`
- **Password:** `admin123`

**Important:** Change the default password after first login!

### 4. Start Bandersnatch Mirror

```bash
# Start bandersnatch service (mirror profile)
docker compose --profile mirror up -d bandersnatch

# Check logs
docker compose --profile mirror logs -f bandersnatch
```

### 5. Generate Patch

```bash
# Run patch generator (patch profile)
docker compose --profile patch run --rm patch_generator

# Or full reindex (reindex profile)
docker compose --profile reindex run --rm reindex
```

## 📁 Project Structure

```
.
├── .env                        # 🆕 Глобальная конфигурация (PYPI_MIRROR_PATH)
├── .env.example                # 🆕 Шаблон глобальной конфигурации
├── compose.yaml                # 🆕 Единая конфигурация Docker Compose
├── backend/                    # FastAPI backend
│   ├── app/
│   │   ├── main.py            # Entry point
│   │   ├── config.py          # Configuration (+ PYPI_MIRROR_PATH)
│   │   ├── database.py        # Database connection
│   │   ├── models/            # SQLAlchemy models (8 tables)
│   │   ├── schemas/           # Pydantic schemas
│   │   ├── routers/           # API endpoints (6 routers)
│   │   ├── services/          # Business logic
│   │   │   ├── bandersnatch.py    # Bandersnatch service
│   │   │   ├── patch_generator.py # Patch generation
│   │   │   └── package_resolver.py # Dependency resolution
│   │   ├── tasks/             # Celery tasks
│   │   ├── middleware/        # Middleware (auth, logging)
│   │   └── utils/             # Utilities
│   ├── alembic/               # Database migrations
│   ├── requirements.txt
│   ├── .env                   # Backend environment variables
│   └── Dockerfile
├── frontend/                   # React frontend + Nginx
│   ├── src/
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   ├── api/               # API client (axios)
│   │   ├── components/        # React components
│   │   │   └── common/
│   │   │       └── Layout.tsx
│   │   ├── pages/             # Pages (6 pages)
│   │   │   ├── Login.tsx
│   │   │   ├── Dashboard.tsx
│   │   │   ├── Config.tsx
│   │   │   ├── Sync.tsx
│   │   │   ├── Packages.tsx
│   │   │   └── Patches.tsx
│   │   └── store/             # Redux store
│   │       ├── authSlice.ts
│   │       ├── configSlice.ts
│   │       └── syncSlice.ts
│   ├── package.json
│   ├── nginx.conf             # Nginx config for SPA
│   └── Dockerfile
├── patch/                      # Legacy patch generator (интегрирован)
│   ├── main.py                # Main patch generator
│   ├── reindex.py             # Full reindexer
│   ├── integrity_check.py     # Integrity validation
│   ├── state_manager.py       # State persistence
│   ├── Dockerfile             # 🆕 Образ для Docker Compose
│   └── requirements.txt
├── bandersnatch/              # Bandersnatch configuration
│   ├── bandersnatch.conf      # Main config (обновлена)
│   └── bandersnatch-log.conf  # Logging configuration
├── packages/                   # 📦 PYPI_MIRROR_PATH - Mirror storage
│   └── web/
│       ├── packages/          # Downloaded packages
│       └── simple/            # Simple API indexes
├── patches/                   # Generated patches
├── logs/                      # Log files
│   └── banderlogfile.log      # Bandersnatch log
├── docs/
│   └── INTEGRATION_GUIDE.md   # 🆕 Полное руководство по интеграции
├── WEB_SERVICE_README.md      # Web service documentation
├── IMPLEMENTATION_STATUS.md   # Implementation status
└── plans/
    └── web_service_architecture_plan.md  # Architecture plan
```

## 🔌 API Endpoints

### Authentication
- `POST /api/auth/login` - Login (returns JWT tokens)
- `POST /api/auth/logout` - Logout
- `POST /api/auth/refresh` - Refresh token
- `GET /api/auth/me` - Current user info

### Configuration
- `GET /api/config` - Get bandersnatch configuration
- `PUT /api/config` - Update configuration
- `GET /api/config/allowlist` - Get allowlist items
- `POST /api/config/allowlist` - Add to allowlist
- `DELETE /api/config/allowlist/{id}` - Remove from allowlist
- `GET /api/config/blocklist` - Get blocklist items
- `POST /api/config/blocklist` - Add to blocklist
- `DELETE /api/config/blocklist/{id}` - Remove from blocklist

### Synchronization
- `GET /api/sync/status` - Current sync status
- `POST /api/sync/start` - Start synchronization
- `POST /api/sync/stop` - Stop synchronization
- `GET /api/sync/jobs` - Sync job history

### Packages
- `GET /api/packages` - List all packages
- `GET /api/packages/{name}` - Package details with versions
- `GET /api/packages/search?q={query}` - Search packages
- `GET /api/packages/{name}/versions` - Package versions

### Patches
- `GET /api/patches` - List generated patches
- `POST /api/patches/create` - Create new patch
- `GET /api/patches/{id}` - Patch details
- `GET /api/patches/{id}/download` - Download patch archive
- `DELETE /api/patches/{id}` - Delete patch

### System
- `GET /api/system/health` - Health check (DB, Redis, Celery)
- `GET /api/system/metrics` - System metrics
- `GET /api/users` - User list (admin only)
- `POST /api/users` - Create user (admin only)
- `DELETE /api/users/{id}` - Delete user (admin only)

## 🔐 Security

### User Roles

| Role | Permissions |
|------|-------------|
| `admin` | Full access to all features including user management |
| `user` | View, start sync, create patches, manage config |
| `readonly` | View only (dashboard, packages, patches list) |

### JWT Tokens
- Access token: 15 minutes expiration
- Refresh token: 7 days expiration
- Tokens stored in localStorage (frontend)
- Bearer token authentication for all API requests

### Default Credentials
- **Username:** `admin`
- **Password:** `admin123`

**⚠️ IMPORTANT:** Change the default password immediately after first login!

## 📊 Monitoring

### Health Check
```bash
curl http://localhost/health
```

Response example:
```json
{
  "status": "healthy",
  "services": {
    "database": "connected",
    "redis": "connected",
    "celery": "running"
  }
}
```

### Logs
```bash
# All services
docker compose logs -f

# Backend logs
docker compose logs -f backend

# Celery worker logs
docker compose logs -f celery_worker

# Frontend logs
docker compose logs -f frontend

# Bandersnatch logs (mirror profile)
docker compose --profile mirror logs -f bandersnatch

# Patch generator logs (patch profile)
docker compose --profile patch logs -f patch_generator
```

### Database Access
```bash
# Connect to PostgreSQL
docker compose exec postgres psql -U bandersnatch -d bandersnatch

# View tables
\dt

# View users
SELECT id, username, role, created_at FROM users;
```

## 🛠️ Patch Generator

The patch generation functionality is now integrated into the main compose.yaml:

### Package Discovery
- **Log Parser:** Extracts URLs from bandersnatch logs
- **Index Scanner:** Scans Simple API indexes
- **MTime Scan:** Fallback filesystem scanning

### Usage
```bash
# Full reindex (reindex profile)
docker compose --profile reindex run --rm reindex

# Integrity check
docker compose --profile patch run --rm patch_generator python integrity_check.py

# Generate patch (patch profile)
docker compose --profile patch run --rm patch_generator
```

### Legacy Standalone Mode
The original `docker-compose-patch.yaml` is still available for standalone usage:
```bash
cd patch
docker compose -f docker-compose-patch.yaml up
```

## 📚 Documentation

| File | Description |
|------|-------------|
| [`docs/INTEGRATION_GUIDE.md`](docs/INTEGRATION_GUIDE.md) | 🆕 Полное руководство по интеграции сервисов |
| [`WEB_SERVICE_README.md`](WEB_SERVICE_README.md) | Web service detailed documentation |
| [`IMPLEMENTATION_STATUS.md`](IMPLEMENTATION_STATUS.md) | Implementation status tracker |
| [`plans/web_service_architecture_plan.md`](plans/web_service_architecture_plan.md) | Complete architecture plan |
| [`patches/QUICKSTART.md`](patches/QUICKSTART.md) | Quick start guide for patch generator |
| [`patches/complete_indexing_guide.md`](patches/complete_indexing_guide.md) | Complete indexing guide |

## 🎯 Implementation Status

| Phase | Description | Status |
|-------|-------------|--------|
| 1 | Basic Infrastructure | ✅ Completed |
| 2 | Bandersnatch Integration | ✅ Completed |
| 3 | Frontend Basic | ✅ Completed |
| 4 | Package Management | ✅ Completed |
| 5 | Patch Generation | ✅ Completed |
| 6 | Security & Monitoring | 🔄 In Progress |
| 7 | Testing & Documentation | ⏳ Pending |

---

<a name="pypi-mirror-manager-с-веб-интерфейсом-русский"></a>
# PyPI Mirror Manager с веб-интерфейсом (Русский)

Этот проект предоставляет комплексное решение для управления локальным зеркалом PyPI с использованием `bandersnatch` и современным веб-интерфейсом. Система включает инструменты для создания инкрементальных «патчей» Python-пакетов, предназначенных для изолированных (оффлайн) сред.

## 🚀 Ключевые возможности

### Веб-интерфейс (НОВОЕ!)
- **React 18 + TypeScript** SPA с Material-UI
- **Мониторинг статуса синхронизации** в реальном времени
- **Управление конфигурацией** bandersnatch
- **Просмотр пакетов** с поиском и фильтрацией
- **Создание патчей** с разрешением зависимостей
- **Аутентификация пользователей** с JWT токенами
- **Ролевая модель** (admin, user, readonly)

### Генерация патчей
Существующий скрипт `patch/main.py` автоматизирует поиск и сбор недавно обновленных Python-пакетов.

## 🏗️ Архитектура

**Сервисы Docker Compose (6 контейнеров):**
- `frontend` - React SPA + Nginx (reverse proxy)
- `backend` - FastAPI REST API
- `postgres` - PostgreSQL 15 (основная БД)
- `redis` - Redis 7 (кэш + брокер для Celery)
- `celery_worker` - Celery worker (фоновые задачи)
- `celery_beat` - Celery beat (планировщик задач)

## 📋 Стек технологий

| Компонент | Технология |
|-----------|------------|
| Frontend | React 18 + TypeScript + MUI v5 |
| State Management | Redux Toolkit + RTK Query |
| Backend | FastAPI + Python 3.11 |
| Database | PostgreSQL 15 |
| Cache | Redis 7 |
| Task Queue | Celery 5 |
| Web Server | Nginx (встроен во frontend) |
| Container | Docker + Docker Compose |

## 📦 Быстрый старт

### 1. Настройка окружения

```bash
# Скопируйте глобальный файл окружения
cp .env.example .env

# Отредактируйте PYPI_MIRROR_PATH в .env
# Windows: PYPI_MIRROR_PATH=C:/Ollama/pypi/packages
# Linux/Mac: PYPI_MIRROR_PATH=/home/user/pypi/packages

# Скопируйте файл окружения backend
cp backend/.env.example backend/.env

# Отредактируйте SECRET_KEY в backend/.env
# Сгенерируйте: openssl rand -hex 32
```

### 2. Запуск всех сервисов

```bash
# Запуск веб-сервиса со всеми компонентами (профиль по умолчанию)
docker compose up -d

# Проверка статуса
docker compose ps
```

**Ожидаемый результат:**
```
NAME                        STATUS
bandersnatch-frontend       Up (healthy)
bandersnatch-backend        Up (healthy)
bandersnatch-postgres       Up (healthy)
bandersnatch-redis          Up (healthy)
bandersnatch-celery-worker  Up
bandersnatch-celery-beat    Up
```

### 3. Доступ к веб-интерфейсу

- **URL:** http://localhost
- **Логин:** `admin`
- **Пароль:** `admin123`

**Важно:** Смените пароль после первого входа!

### 4. Запуск зеркала Bandersnatch

```bash
# Запуск сервиса bandersnatch (профиль mirror)
docker compose --profile mirror up -d bandersnatch

# Просмотр логов
docker compose --profile mirror logs -f bandersnatch
```

### 5. Генерация патча

```bash
# Запуск генератора патчей (профиль patch)
docker compose --profile patch run --rm patch_generator

# Или полное переиндексирование (профиль reindex)
docker compose --profile reindex run --rm reindex
```

## 🔌 API Endpoints

### Аутентификация
- `POST /api/auth/login` - Вход (возвращает JWT токены)
- `POST /api/auth/logout` - Выход
- `POST /api/auth/refresh` - Обновление токена
- `GET /api/auth/me` - Информация о текущем пользователе

### Конфигурация
- `GET /api/config` - Получить конфигурацию bandersnatch
- `PUT /api/config` - Обновить конфигурацию
- `GET /api/config/allowlist` - Получить элементы allowlist
- `POST /api/config/allowlist` - Добавить в allowlist
- `DELETE /api/config/allowlist/{id}` - Удалить из allowlist
- `GET /api/config/blocklist` - Получить элементы blocklist
- `POST /api/config/blocklist` - Добавить в blocklist
- `DELETE /api/config/blocklist/{id}` - Удалить из blocklist

### Синхронизация
- `GET /api/sync/status` - Текущий статус синхронизации
- `POST /api/sync/start` - Запустить синхронизацию
- `POST /api/sync/stop` - Остановить синхронизацию
- `GET /api/sync/jobs` - История заданий синхронизации

### Пакеты
- `GET /api/packages` - Список всех пакетов
- `GET /api/packages/{name}` - Детали пакета с версиями
- `GET /api/packages/search?q={query}` - Поиск пакетов
- `GET /api/packages/{name}/versions` - Версии пакета

### Патчи
- `GET /api/patches` - Список сгенерированных патчей
- `POST /api/patches/create` - Создать новый патч
- `GET /api/patches/{id}` - Детали патча
- `GET /api/patches/{id}/download` - Скачать архив патча
- `DELETE /api/patches/{id}` - Удалить патч

### Система
- `GET /api/system/health` - Проверка здоровья (БД, Redis, Celery)
- `GET /api/system/metrics` - Метрики системы
- `GET /api/users` - Список пользователей (только admin)
- `POST /api/users` - Создать пользователя (только admin)
- `DELETE /api/users/{id}` - Удалить пользователя (только admin)

## 🔐 Безопасность

### Роли пользователей

| Роль | Права доступа |
|------|---------------|
| `admin` | Полный доступ ко всем функциям, включая управление пользователями |
| `user` | Просмотр, запуск синхронизации, создание патчей, управление конфигурацией |
| `readonly` | Только просмотр (дашборд, пакеты, список патчей) |

### JWT токены
- Access token: 15 минут
- Refresh token: 7 дней
- Токены хранятся в localStorage (frontend)
- Bearer token аутентификация для всех API запросов

### Учетные данные по умолчанию
- **Имя пользователя:** `admin`
- **Пароль:** `admin123`

**⚠️ ВАЖНО:** Немедленно смените пароль по умолчанию после первого входа!

## 📊 Мониторинг

### Health Check
```bash
curl http://localhost/health
```

Пример ответа:
```json
{
  "status": "healthy",
  "services": {
    "database": "connected",
    "redis": "connected",
    "celery": "running"
  }
}
```

### Логи
```bash
# Все сервисы
docker compose logs -f

# Логи backend
docker compose logs -f backend

# Логи Celery worker
docker compose logs -f celery_worker

# Логи frontend
docker compose logs -f frontend

# Логи bandersnatch (профиль mirror)
docker compose --profile mirror logs -f bandersnatch

# Логи генератора патчей (профиль patch)
docker compose --profile patch logs -f patch_generator
```

### Доступ к базе данных
```bash
# Подключение к PostgreSQL
docker compose exec postgres psql -U bandersnatch -d bandersnatch

# Просмотр таблиц
\dt

# Просмотр пользователей
SELECT id, username, role, created_at FROM users;
```

## 🛠️ Генератор патчей

Функциональность генерации патчей теперь интегрирована в основной compose.yaml:

### Использование
```bash
# Полное переиндексирование (профиль reindex)
docker compose --profile reindex run --rm reindex

# Проверка целостности
docker compose --profile patch run --rm patch_generator python integrity_check.py

# Генерация патча (профиль patch)
docker compose --profile patch run --rm patch_generator
```

### Legacy автономный режим
Оригинальный `docker-compose-patch.yaml` все еще доступен для автономного использования:
```bash
cd patch
docker compose -f docker-compose-patch.yaml up
```

## 📚 Документация

| Файл | Описание |
|------|----------|
| [`docs/INTEGRATION_GUIDE.md`](docs/INTEGRATION_GUIDE.md) | 🆕 Полное руководство по интеграции сервисов |
| [`WEB_SERVICE_README.md`](WEB_SERVICE_README.md) | Подробная документация веб-сервиса |
| [`IMPLEMENTATION_STATUS.md`](IMPLEMENTATION_STATUS.md) | Трекер статуса реализации |
| [`plans/web_service_architecture_plan.md`](plans/web_service_architecture_plan.md) | Полный план архитектуры |
| [`patches/QUICKSTART.md`](patches/QUICKSTART.md) | Быстрый старт для генератора патчей |
| [`patches/complete_indexing_guide.md`](patches/complete_indexing_guide.md) | Полное руководство по индексации |

## 🎯 Статус реализации

| Фаза | Описание | Статус |
|------|----------|--------|
| 1 | Базовая инфраструктура | ✅ Завершено |
| 2 | Интеграция с bandersnatch | ✅ Завершено |
| 3 | Frontend базовый | ✅ Завершено |
| 4 | Управление пакетами | ✅ Завершено |
| 5 | Генерация патчей | ✅ Завершено |
| 6 | Безопасность и мониторинг | 🔄 В процессе |
| 7 | Тестирование и документация | ⏳ Ожидает |
