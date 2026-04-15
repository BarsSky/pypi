# Bandersnatch Web Service

Веб-сервис для управления зеркалом Python-пакетов на базе утилиты bandersnatch.

## 🚀 Возможности

- **Веб-интерфейс** для конфигурирования параметров синхронизации bandersnatch
- **Автоматизированная генерация патчей** для обновления локальных репозиториев
- **Выборочная загрузка пакетов** с автоматическим разрешением зависимостей
- **Экспорт данных** в архив
- **REST API** для интеграции с другими системами
- **Ролевая модель** (admin, user, readonly)
- **Аудит действий** пользователей

## 📋 Требования

- Docker 20.10+
- Docker Compose 2.0+
- 4GB+ RAM
- 10GB+ свободного места на диске

## 🏗️ Архитектура

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   Nginx     │────▶│   Frontend   │     │   Backend   │
│   (80/443)  │     │  (React SPA) │     │  (FastAPI)  │
└─────────────┘     └──────────────┘     └──────┬──────┘
                                                │
                    ┌───────────────────────────┼───────────────────────────┐
                    │                           │                           │
              ┌─────▼─────┐             ┌──────▼──────┐             ┌──────▼──────┐
              │ PostgreSQL│             │    Redis    │             │   Celery    │
              │  (5432)   │             │   (6379)    │             │   Worker    │
              └───────────┘             └─────────────┘             └─────────────┘
```

## 🛠️ Стек технологий

| Компонент | Технология |
|-----------|------------|
| Frontend | React 18 + TypeScript + MUI v5 |
| State Management | Redux Toolkit + RTK Query |
| Backend | FastAPI + Python 3.11 |
| Database | PostgreSQL 15 |
| Cache | Redis 7 |
| Task Queue | Celery 5 |
| Web Server | Nginx |
| Container | Docker + Docker Compose |

## 📦 Быстрый старт

### 1. Клонирование и настройка

```bash
# Перейдите в директорию проекта
cd c:/Ollama/pypi

# Скопируйте файл окружения
cp backend/.env.example backend/.env

# Отредактируйте backend/.env и установите SECRET_KEY
# openssl rand -hex 32
```

### 2. Запуск сервисов

```bash
# Запуск всех сервисов
docker compose -f docker-compose.web.yaml up -d

# Проверка статуса
docker compose -f docker-compose.web.yaml ps

# Просмотр логов
docker compose -f docker-compose.web.yaml logs -f backend
```

### 3. Первый вход

- URL: http://localhost
- Логин: `admin`
- Пароль: `admin123`

**Важно:** Смените пароль после первого входа!

## 📁 Структура проекта

```
.
├── backend/                    # FastAPI backend
│   ├── app/
│   │   ├── main.py            # Точка входа
│   │   ├── config.py          # Конфигурация
│   │   ├── database.py        # Подключение к БД
│   │   ├── models/            # SQLAlchemy модели
│   │   ├── schemas/           # Pydantic схемы
│   │   ├── routers/           # API endpoints
│   │   ├── services/          # Бизнес-логика
│   │   ├── tasks/             # Celery задачи
│   │   ├── middleware/        # Middleware
│   │   └── utils/             # Утилиты
│   ├── alembic/               # Миграции БД
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                   # React frontend
│   ├── src/
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   ├── api/               # API клиент
│   │   ├── components/        # React компоненты
│   │   ├── pages/             # Страницы
│   │   ├── store/             # Redux store
│   │   └── types/             # TypeScript типы
│   ├── package.json
│   ├── tsconfig.json
│   └── Dockerfile
├── bandersnatch/              # Конфигурация bandersnatch
│   └── bandersnatch.conf
├── packages/                  # Зеркало ��акетов
├── patches/                   # Сгенерированные патчи
├── logs/                      # Логи
├── docker-compose.web.yaml    # Основная compose конфигурация
└── WEB_SERVICE_README.md      # Эта документация
```

## 🔌 API Endpoints

### Authentication
- `POST /api/auth/login` - Вход
- `POST /api/auth/logout` - Выход
- `POST /api/auth/refresh` - Обновление токена
- `GET /api/auth/me` - Текущий пользователь

### Configuration
- `GET /api/config` - Получить конфигурацию
- `PUT /api/config` - Обновить конфигурацию
- `POST /api/config/validate` - Валидировать конфигурацию
- `GET /api/config/allowlist` - Получить allowlist
- `POST /api/config/allowlist` - Добавить в allowlist
- `DELETE /api/config/allowlist/{id}` - Удалить из allowlist
- `GET /api/config/blocklist` - Получить blocklist
- `POST /api/config/blocklist` - Добавить в blocklist
- `DELETE /api/config/blocklist/{id}` - Удалить из blocklist

### Synchronization
- `GET /api/sync/status` - Статус синхронизации
- `POST /api/sync/start` - Запустить синхронизацию
- `POST /api/sync/stop` - Остановить синхронизацию
- `GET /api/sync/jobs` - История заданий

### Packages
- `GET /api/packages` - Список пакетов
- `GET /api/packages/{name}` - Детали пакета
- `GET /api/packages/{name}/versions` - Версии пакета
- `GET /api/packages/search` - Поиск пакетов

### Patches
- `GET /api/patches` - Список патчей
- `GET /api/patches/{id}` - Детали патча
- `POST /api/patches/create` - Создать патч
- `GET /api/patches/{id}/download` - Скачать патч
- `GET /api/patches/{id}/manifest` - Манифест патча

### System
- `GET /api/system/health` - Health check
- `GET /api/system/metrics` - Метрики системы
- `GET /api/system/logs` - Логи
- `GET /api/users` - Список пользователей (admin)
- `POST /api/users` - Создать пользователя (admin)

## 🔐 Безопасность

### Роли пользователей

| Роль | Права |
|------|-------|
| `admin` | Полный доступ ко всем функциям |
| `user` | Просмотр, запуск синхронизации |
| `readonly` | Только просмотр |

### JWT токены

- Access token: 15 минут
- Refresh token: 7 дней
- Хранение: localStorage + HttpOnly cookies (в production)

### Рекомендации по безопасности

1. Измените `SECRET_KEY` в production
2. Используйте HTTPS
3. Ограничьте доступ к API по IP
4. Регулярно обновляйте зависимости
5. Включите rate limiting

## 📊 Мониторинг

### Health Check

```bash
curl http://localhost/health
```

### Метрики (для admin)

```bash
curl -H "Authorization: Bearer <token>" http://localhost/api/system/metrics
```

### Логи

```bash
# Backend логи
docker compose -f docker-compose.web.yaml logs -f backend

# Celery worker логи
docker compose -f docker-compose.web.yaml logs -f celery_worker

# Nginx логи
docker compose -f docker-compose.web.yaml logs -f nginx
```

## 🔧 Конфигурация bandersnatch

Основной конфигурационный файл: `bandersnatch/bandersnatch.conf`

### Пример конфигурации

```ini
[mirror]
directory = /srv/pypi/packages
master = https://pypi.org
workers = 10
timeout = 45
global-timeout = 7200

[plugins]
enabled =
    blocklist_project
    blocklist_release
    allowlist_project
    allowlist_release

[allowlist]
packages =
    requests
    numpy
    pandas

[blocklist]
platforms =
    macos
    win32
```

## 🐛 Отладка

### Проверка состояния сервисов

```bash
# Проверка контейнеров
docker compose -f docker-compose.web.yaml ps

# Перезапуск backend
docker compose -f docker-compose.web.yaml restart backend

# Просмотр логов
docker compose -f docker-compose.web.yaml logs backend

# Вход в контейнер backend
docker compose -f docker-compose.web.yaml exec backend sh
```

### Миграции БД

```bash
# Применить миграции
docker compose -f docker-compose.web.yaml exec backend alembic upgrade head

# Откатить миграцию
docker compose -f docker-compose.web.yaml exec backend alembic downgrade -1
```

## 📝 Разработка

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate  # или venv\Scripts\activate на Windows
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## 📄 Лицензия

MIT

## 🤝 Вклад

Pull requests приветствуются!
